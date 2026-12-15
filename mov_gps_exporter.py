# -*- coding: utf-8 -*-
"""DJI MOV-TO-PIC EXPORT

MOV 播放 + 当前帧导出 JPG/PNG + 从同名 SRT 读取 GPS/拍摄参数写入 EXIF。

高分辨率(4K/5.3K)播放优化:
  * 解码放在独立 QThread, GUI 主线程只负责显示小图
  * 解码线程内直接按显示尺寸降采样, 避免主线程做全分辨率拷贝/平滑缩放
  * 顺序解码 + 按墙钟跳帧, 掉帧不累积延迟, 不随机 seek(H.264 长 GOP 关键)
  * 导出时用独立 VideoCapture 重新读取该帧的原始分辨率画面
"""
import os
import re
import struct
import sys
import zlib
from dataclasses import dataclass, field, replace

import cv2
import numpy as np
import piexif
from PySide6.QtCore import (Qt, QSettings, QThread, Signal, QUrl, QProcess,
                            QMutex, QMutexLocker, QElapsedTimer, QEvent,
                            QPoint, QRect, QTimer, QItemSelectionModel)
from PySide6.QtGui import (QBrush, QColor, QImage, QPixmap, QShortcut,
                           QKeySequence, QIcon, QFont, QActionGroup,
                           QDesktopServices)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QLineEdit,
    QComboBox, QSlider, QFileDialog, QMessageBox, QGridLayout, QVBoxLayout,
    QHBoxLayout, QGroupBox, QSizePolicy, QStatusBar, QListWidget,
    QListWidgetItem, QAbstractItemView, QMenu, QDialog, QCheckBox,
    QProgressBar,
)
from i18n import (T, LANGS, LANGUAGE_NAMES, set_language, current_language,
                  DEFAULT_LANG, DEFAULT_COPYRIGHT)
from dialogs import (AuthorDialog, LanguageDialog, DonateDialog,
                     SrtHelpDialog, SoftwareInfoDialog)
from track_export import (collect_points, write_track, write_tracks,
                          format_tc, valid_latlon)
from map_view import TrackMapDialog, MIME_MAP_TRACKS, BASE_MODES
from menu_icons import menu_icon
from menubar_style import MenuBarIconTextStyle

ORG_NAME = "WorkBuddy"
APP_NAME = "DJI MOV-TO-PIC EXPORT"
VIDEO_EXTS = {'.mov', '.mp4', '.m4v', '.avi', '.mkv'}
PNG_SIG = b'\x89PNG\r\n\x1a\n'


def resource_path(rel):
    """兼容源码运行与 PyInstaller 单文件运行。"""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def app_icon():
    for name in ('app.ico', 'app_icon.png'):
        p = resource_path(name)
        if os.path.isfile(p):
            return QIcon(p)
    return QIcon()


# ---------------------------------------------------------------------------
# SRT 解析 (兼容 DJI 各代 SRT 遥测格式)
# ---------------------------------------------------------------------------
SRT_TIME_RE = re.compile(
    r'(?P<h1>\d{1,3}):(?P<m1>\d{2}):(?P<s1>\d{2})[,.](?P<ms1>\d{1,3})'
    r'\s*-->\s*'
    r'(?P<h2>\d{1,3}):(?P<m2>\d{2}):(?P<s2>\d{2})[,.](?P<ms2>\d{1,3})'
)
# DJI 老固件把 longitude 拼成 longtitude；新格式支持小数 fnum/focal_len
LAT_PAT = r'\blatitude'
LON_PAT = r'\blong(?:i|ti)?tude'
NUM = r'([-+]?\d+(?:\.\d+)?)'
LAT_RE = re.compile(LAT_PAT + r'\s*[:：=]?\s*' + NUM, re.IGNORECASE)
LON_RE = re.compile(LON_PAT + r'\s*[:：=]?\s*' + NUM, re.IGNORECASE)
# 拍摄时间行: 2024-01-15 14:30:22,123 / 2024-01-15 14:30:22.911 / 2019-01-01 00:11:17,163,151
SHOOT_DT_RE = re.compile(
    r'(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})[ T](\d{1,2}):(\d{2}):(\d{2})'
    r'(?:[.,](\d{1,3}))?')


def _to_ms(h, m, s, ms):
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)


def format_ms(ms):
    ms = max(0, int(ms))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{milli:03d}"


def output_name(stem, t_ms, ext='jpg'):
    """{原始文件名}_{mm}{ss}{tt}.{ext} — mm 分钟, ss 秒, tt 毫秒(两位/10ms)。"""
    ms = max(0, int(t_ms))
    mm, rem = divmod(ms, 60000)
    ss, milli = divmod(rem, 1000)
    tt = milli // 10
    stem = re.sub(r'[\\/:*?"<>|]', '_', stem) or 'frame'
    return f'{stem}_{mm:02d}{ss:02d}{tt:02d}.{ext}'


def _kv(body, pattern):
    """取 [key : value] / key: value 里的 value。"""
    # 要求 key 与 value 之间有冒号/等号或空白, 避免 "ev" 命中 "every" 之类
    m = re.search(pattern + r'\s*(?:[:：=]\s*|\s+)([^\]\s,，]+)', body, re.IGNORECASE)
    return m.group(1) if m else None


def _to_float(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def parse_shutter(s):
    """'1/1000.0' / '1/60.0' / '2.0' -> EXIF ExposureTime 有理数 (num, den)。"""
    if not s:
        return None
    try:
        if '/' in s:
            a, b = s.split('/', 1)
            sec = float(a) / float(b)
        else:
            sec = float(s)
    except (ValueError, ZeroDivisionError):
        return None
    if sec <= 0 or sec > 10000:
        return None
    if sec >= 1:
        return (int(round(sec * 1000)), 1000)
    return (1, max(1, int(round(1 / sec))))


def _rational(value, den=1000):
    return (int(round(abs(value) * den)), den)


@dataclass
class Cue:
    start: int                       # 毫秒
    end: int
    body: str
    lat: float | None = None
    lon: float | None = None
    bad_gps: bool = False             # 字幕写了经纬度但为 (0,0)/越界等异常值(仅用于加载提示)
    shoot_dt: str | None = None      # EXIF 格式 "YYYY:MM:DD HH:MM:SS"
    subsec: str | None = None        # 毫秒 "123"
    exposure_time: tuple | None = None
    fnumber: float | None = None
    iso: int | None = None
    exposure_bias: float | None = None
    focal_length: float | None = None
    altitude: float | None = None
    params: dict = field(default_factory=dict)

    @property
    def time_text(self):
        return f"{format_ms(self.start)} --> {format_ms(self.end)}"

    @property
    def param_text(self):
        keys = ('iso', 'shutter', 'fnum', 'ev', 'focal_len', 'ct', 'altitude')
        parts = [f'{k}={self.params[k]}' for k in keys if k in self.params]
        return ' '.join(parts)


def parse_srt(path):
    with open(path, 'r', encoding='utf-8-sig', errors='replace') as f:
        content = f.read().replace('\r\n', '\n').replace('\r', '\n')
    cues = []
    for block in re.split(r'\n{2,}', content.strip()):
        lines = block.split('\n')
        match, time_line = None, -1
        for i, line in enumerate(lines):
            match = SRT_TIME_RE.search(line)
            if match:
                time_line = i
                break
        if match is None:
            continue
        start = _to_ms(match.group('h1'), match.group('m1'),
                       match.group('s1'), match.group('ms1'))
        end = _to_ms(match.group('h2'), match.group('m2'),
                     match.group('s2'), match.group('ms2'))
        body = '\n'.join(lines[time_line + 1:]).strip()

        lat_m = LAT_RE.search(body)
        lon_m = LON_RE.search(body)
        cue_lat = float(lat_m.group(1)) if lat_m else None
        cue_lon = float(lon_m.group(1)) if lon_m else None
        # DJI 未定位时写 0.000000/0.000000: 当作无有效 GPS, 避免地图跑到非洲西海岸、
        # 也避免把 (0,0) 写进导出图片的 EXIF GPS; 另外记录异常标记, 加载完成后提示用户
        bad_gps = False
        if cue_lat is not None and cue_lon is not None and not valid_latlon(cue_lat, cue_lon):
            cue_lat = cue_lon = None
            bad_gps = True
        elif (cue_lat is not None and not (-90.0 <= cue_lat <= 90.0)
              or cue_lon is not None and not (-180.0 <= cue_lon <= 180.0)):
            bad_gps = True
            if cue_lat is not None and not (-90.0 <= cue_lat <= 90.0):
                cue_lat = None
            if cue_lon is not None and not (-180.0 <= cue_lon <= 180.0):
                cue_lon = None
        cue = Cue(
            start=start, end=end, body=body,
            lat=cue_lat, lon=cue_lon, bad_gps=bad_gps,
        )

        dt = SHOOT_DT_RE.search(body)
        if dt:
            y, mo, d, h, mi, s, frac = dt.groups()
            cue.shoot_dt = f"{int(y):04d}:{int(mo):02d}:{int(d):02d} " \
                           f"{int(h):02d}:{int(mi):02d}:{int(s):02d}"
            cue.subsec = (frac or '').ljust(3, '0')[:3]

        raw = {
            'iso': _kv(body, r'\biso'),
            'shutter': _kv(body, r'\bshutter'),
            'fnum': _kv(body, r'\bfnum'),
            'ev': _kv(body, r'\bev'),
            'focal_len': _kv(body, r'\bfocal_len'),
            'ct': _kv(body, r'\bct'),
        }
        for key in ('altitude', 'abs_alt', 'rel_alt'):
            v = _kv(body, r'\b' + key)
            if v is not None:
                raw['altitude'] = v
                break
        cue.params = {k: v for k, v in raw.items() if v is not None}

        cue.exposure_time = parse_shutter(raw['shutter'])
        fnum = _to_float(raw['fnum'])
        if fnum is not None:
            cue.fnumber = fnum / 100.0 if fnum > 50 else fnum   # 280 -> f/2.8
        f_len = _to_float(raw['focal_len'])
        if f_len is not None:
            cue.focal_length = f_len / 10.0 if f_len > 200 else f_len  # 240 -> 24mm
        iso = _to_float(raw['iso'])
        if iso is not None:
            cue.iso = int(iso)
        cue.exposure_bias = _to_float(raw['ev'])
        cue.altitude = _to_float(raw.get('altitude'))
        cues.append(cue)
    cues.sort(key=lambda c: c.start)
    return cues


def find_cue(cues, t_ms):
    """找到覆盖 t_ms 的字幕区段; 若落在空隙, 取之前最近的一条。"""
    if not cues:
        return None
    for cue in cues:
        # 左闭右开, 避免正好落在边界的帧取到上一条字幕
        if cue.start <= t_ms < cue.end:
            return cue
    best = None
    for cue in cues:
        if cue.start <= t_ms:
            best = cue
        else:
            break
    return best if best is not None else cues[0]


# ---------------------------------------------------------------------------
# EXIF 写入 (JPEG: APP1 / PNG: eXIf chunk)
# ---------------------------------------------------------------------------
def deg_to_dms(value):
    """十进制度 -> EXIF GPS 用的 ((度,1),(分,1),(秒*10000,10000)) 有理数。"""
    v = abs(float(value))
    d = int(v)
    mf = (v - d) * 60
    m = int(mf)
    sec = (mf - m) * 60
    return ((d, 1), (m, 1), (int(round(sec * 10000)), 10000))


def build_exif_bytes(cue, ns, ew, copyright=''):
    zeroth = {}
    exif = {}
    # EXIF Copyright 是 ASCII 类型字段; 中文用 UTF-8 字节写入, piexif 接受 bytes 原样
    if copyright:
        zeroth[piexif.ImageIFD.Copyright] = copyright.strip().encode('utf-8')
    gps = {piexif.GPSIFD.GPSVersionID: (2, 3, 0, 0)}
    if cue is not None and cue.lat is not None and cue.lon is not None:
        gps[piexif.GPSIFD.GPSLatitudeRef] = ns.encode('ascii')
        gps[piexif.GPSIFD.GPSLatitude] = deg_to_dms(cue.lat)
        gps[piexif.GPSIFD.GPSLongitudeRef] = ew.encode('ascii')
        gps[piexif.GPSIFD.GPSLongitude] = deg_to_dms(cue.lon)

    if cue is not None:
        # 拍摄时间
        if cue.shoot_dt:
            zeroth[piexif.ImageIFD.DateTime] = cue.shoot_dt
            exif[piexif.ExifIFD.DateTimeOriginal] = cue.shoot_dt
            exif[piexif.ExifIFD.DateTimeDigitized] = cue.shoot_dt
            if cue.subsec:
                exif[piexif.ExifIFD.SubSecTimeOriginal] = cue.subsec
        # 拍摄参数
        if cue.exposure_time:
            exif[piexif.ExifIFD.ExposureTime] = cue.exposure_time
        if cue.fnumber is not None:
            exif[piexif.ExifIFD.FNumber] = _rational(cue.fnumber, 100)
        if cue.iso is not None:
            exif[piexif.ExifIFD.ISOSpeedRatings] = cue.iso
        if cue.exposure_bias is not None:
            num = int(round(abs(cue.exposure_bias) * 100))
            if cue.exposure_bias < 0:
                num = -num
            exif[piexif.ExifIFD.ExposureBiasValue] = (num, 100)
        if cue.focal_length is not None:
            exif[piexif.ExifIFD.FocalLength] = _rational(cue.focal_length, 100)
        if cue.altitude is not None:
            gps[piexif.GPSIFD.GPSAltitudeRef] = 1 if cue.altitude < 0 else 0
            gps[piexif.GPSIFD.GPSAltitude] = _rational(cue.altitude, 100)
        # 原始遥测整段保留在 UserComment, 其它参数(ct/color_md/FrameCnt 等)不丢失
        comment = cue.body.encode('ascii', 'replace')
        exif[piexif.ExifIFD.UserComment] = b'ASCII\x00\x00\x00' + comment
    zeroth[piexif.ImageIFD.Software] = APP_NAME
    return piexif.dump({'0th': zeroth, 'Exif': exif, 'GPS': gps,
                        '1st': {}, 'thumbnail': None})


def _png_chunks(raw):
    """迭代 PNG chunk: (起始偏移, 类型, 数据, 结束偏移)。"""
    pos = 8
    while pos + 8 <= len(raw):
        (length,) = struct.unpack('>I', raw[pos:pos + 4])
        ctype = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + length]
        end = pos + 12 + length
        yield pos, ctype, data, end
        pos = end
        if ctype == b'IEND' or end > len(raw):
            break


def insert_exif_png(path, exif_bytes):
    """按 PNG 扩展规范写入 eXIf chunk (数据为纯 TIFF, 不带 Exif\\0\\0 前缀)。"""
    tiff = exif_bytes[6:] if exif_bytes.startswith(b'Exif\x00\x00') else exif_bytes
    with open(path, 'rb') as f:
        raw = f.read()
    if not raw.startswith(PNG_SIG):
        raise ValueError('Not a PNG file')
    chunk = (struct.pack('>I', len(tiff)) + b'eXIf' + tiff +
             struct.pack('>I', zlib.crc32(b'eXIf' + tiff) & 0xffffffff))
    chunks = list(_png_chunks(raw))
    has_exif = any(ctype == b'eXIf' for _p, ctype, _d, _e in chunks)
    out = bytearray(raw[:8])
    inserted = False
    for pos, ctype, _data, end in chunks:
        if ctype == b'eXIf':
            out += chunk          # 替换已有 EXIF
            inserted = True
            continue
        out += raw[pos:end]
        if ctype == b'IHDR' and not has_exif and not inserted:
            out += chunk          # 紧跟 IHDR, 且必在 IDAT 之前
            inserted = True
    if not inserted:
        raise ValueError('PNG missing IHDR, cannot write EXIF')
    with open(path, 'wb') as f:
        f.write(out)


def write_exif(path, cue, ns, ew, fmt='jpg', copyright=''):
    data = build_exif_bytes(cue, ns, ew, copyright)
    if fmt == 'png':
        insert_exif_png(path, data)
    else:
        piexif.insert(data, path)


def _exif_dict(path):
    with open(path, 'rb') as f:
        head = f.read(8)
    if head == PNG_SIG:
        with open(path, 'rb') as f:
            raw = f.read()
        for _pos, ctype, data, _end in _png_chunks(raw):
            if ctype == b'eXIf':
                return piexif.load(data)
        return {'0th': {}, 'Exif': {}, 'GPS': {}}
    return piexif.load(path)


def read_exif_summary(path):
    """调试/校验用, 同时支持 JPEG(APP1) 与 PNG(eXIf)。"""
    exif = _exif_dict(path)
    gps = exif.get('GPS', {})
    e = exif.get('Exif', {})
    z = exif.get('0th', {})

    def dms_to_deg(t):
        if not t:
            return None
        return sum(float(n) / float(d) / (60.0 ** i) for i, (n, d) in enumerate(t))

    def rat(v):
        return v[0] / v[1] if v is not None and v[1] else None

    return {
        'lat': dms_to_deg(gps.get(piexif.GPSIFD.GPSLatitude)),
        'lon': dms_to_deg(gps.get(piexif.GPSIFD.GPSLongitude)),
        'ns': gps.get(piexif.GPSIFD.GPSLatitudeRef, b'').decode('ascii', 'replace'),
        'ew': gps.get(piexif.GPSIFD.GPSLongitudeRef, b'').decode('ascii', 'replace'),
        'datetime': z.get(piexif.ImageIFD.DateTime, b'').decode('ascii', 'replace'),
        'datetime_original': e.get(piexif.ExifIFD.DateTimeOriginal, b'').decode('ascii', 'replace'),
        'subsec': e.get(piexif.ExifIFD.SubSecTimeOriginal, b'').decode('ascii', 'replace'),
        'exposure_time': rat(e.get(piexif.ExifIFD.ExposureTime)),
        'fnumber': rat(e.get(piexif.ExifIFD.FNumber)),
        'iso': e.get(piexif.ExifIFD.ISOSpeedRatings),
        'ev': rat(e.get(piexif.ExifIFD.ExposureBiasValue)),
        'focal_length': rat(e.get(piexif.ExifIFD.FocalLength)),
        'altitude': rat(gps.get(piexif.GPSIFD.GPSAltitude)),
        'copyright': z.get(piexif.ImageIFD.Copyright, b'').decode('utf-8', 'replace'),
        'user_comment': e.get(piexif.ExifIFD.UserComment, b''),
    }


def imwrite_unicode(path, bgr_frame, fmt='jpg', quality=95):
    """cv2.imwrite 在中文路径会失败, 用 imencode + 原生 open 写字节。

    JPG: quality -> IMWRITE_JPEG_QUALITY (画质, 越高越清晰)
    PNG: 画质无损, quality -> IMWRITE_PNG_COMPRESSION (0-9, 越高文件越小/越慢)
    """
    quality = max(1, min(100, int(quality)))
    if fmt == 'png':
        comp = int(round((100 - quality) / 100.0 * 9))
        ok, buf = cv2.imencode('.png', bgr_frame,
                               [int(cv2.IMWRITE_PNG_COMPRESSION), comp])
    else:
        ok, buf = cv2.imencode('.jpg', bgr_frame,
                               [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise RuntimeError(f'{fmt.upper()} encoding failed')
    with open(path, 'wb') as f:
        f.write(buf.tobytes())


DECODE_MODES = ('auto', 'gpu', 'cpu')
# CAP_PROP_HW_ACCELERATION 回读值 -> 人可读名称
HW_ACCEL_NAMES = {0: 'Software', 1: 'ANY', 2: 'D3D11VA', 3: 'VAAPI',
                  4: 'MFX/QuickSync', 5: 'DRM'}


def _open_backend(path, backend, accel):
    """打开一个后端并验证它真能读出一帧(MSMF 常出现 isOpened=True 却读不出帧)。"""
    try:
        cap = cv2.VideoCapture(path, backend,
                               [cv2.CAP_PROP_HW_ACCELERATION, accel])
        if cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None and frame.size:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                return cap
        cap.release()
    except cv2.error:
        pass
    return None


def _capture_info(cap, fallback=False):
    try:
        hw = int(cap.get(cv2.CAP_PROP_HW_ACCELERATION) or 0)
        backend = cap.getBackendName() or ''
    except (cv2.error, ValueError, TypeError):
        hw, backend = 0, ''
    return {'backend': backend, 'hw': hw, 'fallback': fallback}


def open_capture(path, mode='auto'):
    """按解码模式打开视频 -> (cap, info)。

    info: {'backend', 'hw', 'fallback'}; hw > 0 才是 GPU 硬件解码真实生效。
    auto/gpu 优先硬件后端(逐个验证 hw>0), 均不可用才回退软件解码;
    cpu 只用软件解码。导出取原始帧始终用 cpu 模式, 保证结果稳定。
    """
    # Media Foundation (MSMF) 在 5120x2700 这类对齐分辨率上会报
    # "unsupported media type" 且耗时约 2s 才失败, 故不作为默认候选。
    # FFmpeg + D3D11VA 对真实 DJI H.264/HEVC 素材可用且最稳定。
    hw_candidates = [
        (cv2.CAP_FFMPEG, cv2.VIDEO_ACCELERATION_D3D11),
        (cv2.CAP_FFMPEG, cv2.VIDEO_ACCELERATION_ANY),
    ]
    sw_candidates = [(cv2.CAP_FFMPEG, cv2.VIDEO_ACCELERATION_NONE)]
    candidates = sw_candidates if mode == 'cpu' else hw_candidates

    for backend, accel in candidates:
        cap = _open_backend(path, backend, accel)
        if cap is None:
            continue
        info = _capture_info(cap)
        if mode != 'cpu' and info['hw'] <= 0:
            cap.release()   # 名义上硬件、实则软件, 继续找真正的 GPU 后端
            continue
        return cap, info

    for backend, accel in sw_candidates:
        cap = _open_backend(path, backend, accel)
        if cap is not None:
            return cap, _capture_info(cap, fallback=(mode != 'cpu'))
    cap = cv2.VideoCapture(path)
    return cap, _capture_info(cap, fallback=(mode != 'cpu'))


# ---------------------------------------------------------------------------
# 解码线程
# ---------------------------------------------------------------------------
class Decoder(QThread):
    # (帧号, 显示尺寸的 RGB ndarray, seek 世代): 世代用于丢弃跳转前已排队的旧帧
    frame_ready = Signal(int, object, int)
    open_failed = Signal(str)
    playback_ended = Signal()
    capture_info = Signal(object)       # 实际生效的后端 / 硬件加速状态

    def __init__(self, path, fps, frame_count, display_size, mode='auto', parent=None):
        super().__init__(parent)
        self.path, self.fps, self.frame_count = path, fps, frame_count
        self.mode = mode
        self._mutex = QMutex()
        self._display_size = display_size
        self._playing = False
        self._stop = False
        self._seek = None
        self._start_clock = False
        self._base_index = 0
        self._next_index = 0
        self._in_flight = 0
        self._epoch = 0               # 每次 seek 递增, 用于让 GUI 丢弃过期帧

    def set_display_size(self, w, h):
        with QMutexLocker(self._mutex):
            self._display_size = (max(2, int(w)), max(2, int(h)))

    def set_playing(self, value):
        with QMutexLocker(self._mutex):
            if value and not self._playing:
                self._start_clock = True
                self._base_index = self._next_index
            self._playing = value

    def seek(self, idx):
        with QMutexLocker(self._mutex):
            self._seek = max(0, min(int(idx), self.frame_count - 1))
            self._next_index = self._seek
            self._base_index = self._seek
            self._start_clock = True
            self._epoch += 1

    def epoch(self):
        with QMutexLocker(self._mutex):
            return self._epoch

    def ack(self):
        with QMutexLocker(self._mutex):
            self._in_flight = max(0, self._in_flight - 1)

    def stop(self):
        with QMutexLocker(self._mutex):
            self._stop = True
            self._playing = False
        self.wait(4000)

    def _emit(self, idx, frame, display_size):
        w, h = display_size
        # 预览用 INTER_LINEAR: 5.3K 全分辨率 INTER_AREA 需 ~19ms, LINEAR 仅 ~1.6ms。
        # 仅影响屏幕预览, 导出仍读取原始分辨率帧, 画质不受影响。
        small = cv2.resize(frame, (w, h), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        with QMutexLocker(self._mutex):
            self._in_flight += 1
            epoch = self._epoch
        self.frame_ready.emit(idx, rgb, epoch)

    def run(self):
        clock = QElapsedTimer()
        clock.start()
        cap, info = open_capture(self.path, self.mode)
        if not cap.isOpened():
            self.open_failed.emit(self.path)
            return
        self.capture_info.emit(info)
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        try:
            while True:
                with QMutexLocker(self._mutex):
                    if self._stop:
                        break
                    playing = self._playing
                    seek = self._seek
                    disp = self._display_size
                    in_flight = self._in_flight
                    start_clock = self._start_clock
                    base = self._base_index
                    ni = self._next_index
                    self._seek = None
                    self._start_clock = False

                if seek is not None:
                    # 跳转后必须重置墙钟: 否则播放中的 target 仍按「从加载起累计的时间」
                    # 计算, 下一轮会把刚跳到的位置立刻拉回旧时钟对应的帧。
                    if start_clock:
                        clock.restart()
                    cap.set(cv2.CAP_PROP_POS_FRAMES, seek)
                    ok, frame = cap.read()
                    with QMutexLocker(self._mutex):
                        # 已读到第 seek 帧, 下一帧应从 seek+1 开始, 避免帧号与画面错位
                        self._next_index = seek + 1 if ok else seek
                    if ok:
                        self._emit(seek, frame, disp)
                    continue
                if not playing:
                    self.msleep(8)
                    continue
                if start_clock:
                    clock.restart()

                # 按墙钟计算目标帧, 落后时跳过而非堆积延迟
                target = base + int(clock.elapsed() / 1000.0 * self.fps)
                if ni < target:
                    gap = target - ni
                    # 随机 seek 在长 GOP 视频上要 170~300ms, 而顺序 grab() 仅 5~11ms/帧。
                    # 播放中优先顺序跳帧追墙钟, 只有落后极多时才用一次 seek 兜底。
                    if gap > 24:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, target)
                        ni = target
                    else:
                        while ni < target:
                            if not cap.grab():
                                break
                            ni += 1
                if in_flight > 2:
                    self.msleep(4)      # GUI 还没消费, 不继续堆积
                    continue

                ok, frame = cap.read()
                if not ok:
                    self.playback_ended.emit()
                    with QMutexLocker(self._mutex):
                        self._playing = False
                    continue
                idx = ni
                ni += 1
                with QMutexLocker(self._mutex):
                    self._next_index = ni
                self._emit(idx, frame, disp)

                # 按帧率节流, 不让解码跑在真实时间前面
                due_ms = (ni - base) * 1000.0 / self.fps
                wait_ms = due_ms - clock.elapsed()
                if wait_ms > 1:
                    self.msleep(min(int(wait_ms), 40))
        finally:
            cap.release()


# ---------------------------------------------------------------------------
# 可拖放的素材列表
# ---------------------------------------------------------------------------
class DropListWidget(QListWidget):
    files_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        # DragDrop: 既能接收外部文件拖入, 也能把选中素材拖到地图窗口的轨迹列表
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setDefaultDropAction(Qt.CopyAction)
        self.setDragDropOverwriteMode(False)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setAlternatingRowColors(True)

    def mimeData(self, items):
        """拖动时把选中素材的完整路径写进自定义 MIME, 供地图轨迹列表识别。"""
        md = super().mimeData(items)
        paths = [it.data(Qt.UserRole) for it in items if it.data(Qt.UserRole)]
        if paths:
            md.setData(MIME_MAP_TRACKS, '\n'.join(paths).encode('utf-8'))
        return md

    def _accept(self, event):
        data = event.mimeData()
        if data is not None and data.hasUrls():
            event.setDropAction(Qt.CopyAction)
            event.accept()
            return True
        event.ignore()
        return False

    def dragEnterEvent(self, event):
        self._accept(event)

    def dragMoveEvent(self, event):
        self._accept(event)

    def dropEvent(self, event):
        data = event.mimeData()
        if data is None or not data.hasUrls():
            event.ignore()
            return
        paths = [u.toLocalFile() for u in data.urls() if u.toLocalFile()]
        if paths:
            self.files_dropped.emit(paths)
        event.acceptProposedAction()


class TrackLoadDialog(QDialog):
    """加载多条地图轨迹时的进度提示框(带进度条, 逐条刷新事件循环防假死)。"""

    def __init__(self, total, parent=None):
        super().__init__(parent)
        self.total = max(1, int(total))
        self._finished = False
        self.setWindowTitle(T('map_loading_title'))
        self.setWindowModality(Qt.WindowModal)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setFixedWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        self.label = QLabel(T('map_loading_tracks', i=0, n=self.total, name=''))
        self.label.setWordWrap(True)
        self.bar = QProgressBar(self)
        self.bar.setRange(0, self.total + 1)
        self.bar.setValue(0)
        self.bar.setFormat('%v / %m')
        self.bar.setTextVisible(True)
        lay.addWidget(self.label)
        lay.addWidget(self.bar)

    def reject(self):
        # 加载中按 Esc 不关闭提示框, 由 finish() 统一关闭
        if self._finished:
            super().reject()

    def closeEvent(self, event):
        if self._finished:
            super().closeEvent(event)
        else:
            event.ignore()

    def show_loading(self):
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None:
            geo = parent.frameGeometry()
            self.move(geo.center().x() - self.width() // 2,
                      geo.center().y() - self.height() // 2)
        self.show()
        self.raise_()
        QApplication.processEvents()

    def set_progress(self, step, text=None):
        if text is not None and text != self.label.text():
            self.label.setText(text)
        v = max(0, min(int(step), self.bar.maximum()))
        if self.bar.value() != v:
            self.bar.setValue(v)
        QApplication.processEvents()

    def finish(self):
        if self._finished:
            return
        self._finished = True
        self.close()
        self.deleteLater()
        QApplication.processEvents()


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f'{APP_NAME}  ·  {T("title_suffix")}')
        self.setWindowIcon(app_icon())
        self.resize(1280, 860)
        self.settings = QSettings(ORG_NAME, APP_NAME)

        self.video_path = ''
        self.srt_path = ''
        self.cues = []
        self.fps = 25.0
        self.frame_count = 0
        self.frame_width = 0
        self.frame_height = 0
        self.frame_index = -1
        self.last_pixmap = None
        self.decoder = None
        self.playing = False
        self.slider_was_playing = False
        self._pending_seek = None     # 最近一次跳转的目标帧(用于忽略排队中的旧帧)
        self._map_dlg = None              # 非模态轨迹地图窗口(与播放器双向联动)
        self._map_tracks = []            # 地图窗口中正在显示的轨迹集合(内容与 _map_dlg._tracks 一致)
        self._map_follow_video = True    # 兼容标记: True=单轨迹; False=轨迹集合
        self._map_removed = set()        # 右键移除过的视频, 避免在按播放时立刻被自动追加回来
        self._map_scrub_was_playing = False  # 拖动地图进度条前是否在播放
        self._map_loading = False        # 正在加载多条地图轨迹(防重入)
        self._map_keep_view = False      # 地图选中轨迹切视频时保持缩放/中心不重置
        self._video_fullscreen = False   # 视频全屏播放模式
        self._fullscreen_was_maximized = False
        # 全屏播放时的极简地图: 记录进入全屏前的地图状态以便退出时恢复
        self._fs_map_saved = False
        self._fs_map_auto = False
        self._fs_map_prev_minimal = False
        self._fs_map_prev_size = None
        self._fs_map_prev_geo = None
        self.decode_mode = 'auto'
        self._track_path_custom = False   # 轨迹保存路径是否被用户手动改过
        self._capture_info = None
        self._translatables = []      # (widget, setter, i18n key)
        self._combo_specs = []        # (combo, [(text_key, data), ...])
        self._menu_texts = []         # (QMenu/QAction, i18n key)
        self._lang_actions = {}

        self._build_ui()
        self._build_menu()
        self._bind_shortcuts()
        self._load_settings()
        self._restore_file_list()

    # ---------------- 多语言 ----------------
    def _txt(self, widget, key, setter='setText'):
        self._translatables.append((widget, setter, key))
        getattr(widget, setter)(T(key))

    def _combo(self, combo, specs):
        self._combo_specs.append((combo, specs))
        for key, data in specs:
            combo.addItem(T(key), data)

    def apply_language(self, lang, quiet=False):
        if lang not in LANGS:
            return
        set_language(lang)
        QApplication.setLayoutDirection(
            Qt.RightToLeft if lang == 'ar' else Qt.LeftToRight)
        self.retranslate_ui()
        self.settings.setValue('lang', lang)
        if quiet:
            self.statusBar().showMessage(T('ready_status'))
        else:
            name = dict(zip(LANGS, LANGUAGE_NAMES))[lang]
            self.statusBar().showMessage(T('status_lang', name=name))

    def eventFilter(self, obj, event):
        """播放画面双击切换全屏(鼠标移到画面外不会触发)。"""
        if obj is self.video_label and event.type() == QEvent.MouseButtonDblClick:
            if event.button() == Qt.LeftButton:
                self.toggle_video_fullscreen()
                return True
        return super().eventFilter(obj, event)

    def retranslate_ui(self):
        for widget, setter, key in self._translatables:
            getattr(widget, setter)(T(key))
        for obj, key in self._menu_texts:
            if isinstance(obj, QMenu):
                obj.setTitle(T(key))
                obj.setIcon(menu_icon(key))   # 切换语言/RTL 后仍保留图标
            else:
                obj.setText(T(key))
                if key in getattr(self, '_menu_icons', {}):
                    obj.setIcon(menu_icon(self._menu_icons[key]))
        for code, act in self._lang_actions.items():
            act.setIcon(menu_icon('lang_' + code))
        for combo, specs in self._combo_specs:
            cur = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for key, data in specs:
                combo.addItem(T(key), data)
            combo.setCurrentIndex(max(0, combo.findData(cur)))
            combo.blockSignals(False)
        for code, act in self._lang_actions.items():
            act.setChecked(code == current_language())
        self.play_btn.setText(T('btn_pause') if self.playing else T('btn_play'))
        self.video_label.setToolTip(T('video_dblclick_tip'))
        self._update_fullscreen_btn()
        if self._map_dlg is not None:
            try:
                self._map_dlg.retranslate()
            except RuntimeError:
                self._map_dlg = None
        if self.last_pixmap is None:
            self.video_label.setText(T('video_idle'))
        else:
            self.video_label.setPixmap(self.last_pixmap)
        self.srt_edit.setPlaceholderText(
            T('ph_srt_missing') if self.video_path and not self.srt_path else T('ph_srt'))
        self.on_fmt_changed()
        self._update_hw_label()
        self.update_info()
        self._update_track_stat()
        self.setWindowTitle(f'{APP_NAME}  ·  {T("title_suffix")}')

    def show_language_dialog(self):
        dlg = LanguageDialog(self, current_language())
        if dlg.exec() == QDialog.Accepted:
            self.apply_language(dlg.selected_lang())

    def show_author_dialog(self):
        AuthorDialog(self).exec()

    def show_software_dialog(self):
        SoftwareInfoDialog(self).exec()

    def show_donate_dialog(self):
        DonateDialog(self).exec()

    def show_srt_help_dialog(self):
        SrtHelpDialog(self).exec()

    def add_folder(self):
        path = QFileDialog.getExistingDirectory(
            self, T('dlg_folder_title'), self.settings.value('last_mov_dir', ''))
        if path:
            self.settings.setValue('last_mov_dir', path)
            self.add_files([path])

    # ---------------- UI ----------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)
        self._central = central
        self._root_layout = root

        # --- 当前文件路径 ---
        file_box = QGroupBox()
        self._txt(file_box, 'group_file', 'setTitle')
        g = QGridLayout(file_box)
        self.mov_edit = QLineEdit()
        self.mov_edit.setReadOnly(True)
        self._txt(self.mov_edit, 'ph_mov', 'setPlaceholderText')
        btn_mov = QPushButton()
        self._txt(btn_mov, 'btn_open_mov')
        btn_mov.clicked.connect(self.choose_mov)
        self.srt_edit = QLineEdit()
        self.srt_edit.setReadOnly(True)
        self._txt(self.srt_edit, 'ph_srt', 'setPlaceholderText')
        btn_srt = QPushButton()
        self._txt(btn_srt, 'btn_srt')
        btn_srt.clicked.connect(self.choose_srt)
        g.addWidget(QLabel('MOV/MP4'), 0, 0)
        g.addWidget(self.mov_edit, 0, 1)
        g.addWidget(btn_mov, 0, 2)
        g.addWidget(QLabel('SRT'), 1, 0)
        g.addWidget(self.srt_edit, 1, 1)
        g.addWidget(btn_srt, 1, 2)
        g.setColumnStretch(1, 1)
        root.addWidget(file_box)

        # --- 主体: 左列表 + 右播放器 ---
        main_row = QHBoxLayout()
        list_box = QGroupBox()
        self._txt(list_box, 'group_list', 'setTitle')
        lv = QVBoxLayout(list_box)
        self.file_list = DropListWidget()
        self.file_list.files_dropped.connect(self.add_files)
        self.file_list.itemClicked.connect(self.on_list_item_clicked)
        self.file_list.itemDoubleClicked.connect(self.on_list_item_dblclicked)
        self.file_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.file_list.customContextMenuRequested.connect(self.list_menu)
        lv.addWidget(self.file_list, 1)
        hint = QLabel()
        self._txt(hint, 'list_hint')
        hint.setWordWrap(True)
        hint.setStyleSheet('color:#777; font-size:11px;')
        lv.addWidget(hint)
        hb = QHBoxLayout()
        btn_add = QPushButton()
        self._txt(btn_add, 'btn_add')
        btn_add.clicked.connect(self.choose_files)
        btn_clear = QPushButton()
        self._txt(btn_clear, 'btn_clear')
        btn_clear.clicked.connect(self.clear_files)
        hb.addWidget(btn_add)
        hb.addWidget(btn_clear)
        lv.addLayout(hb)
        self.track_map_btn = QPushButton()
        self._txt(self.track_map_btn, 'track_btn_map')
        self.track_map_btn.clicked.connect(self.open_track_map)
        lv.addWidget(self.track_map_btn)
        btn_loc = QPushButton()
        self._txt(btn_loc, 'btn_open_location')
        btn_loc.clicked.connect(self.open_file_location)
        lv.addWidget(btn_loc)
        list_box.setMinimumWidth(220)
        list_box.setMaximumWidth(320)
        main_row.addWidget(list_box)

        right = QVBoxLayout()
        self.video_label = QLabel()
        # 不注册到 _translatables: setText 会清掉 QLabel 的 pixmap, 由 retranslate_ui 单独处理
        self.video_label.setText(T('video_idle'))
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumSize(640, 360)
        self.video_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.video_label.setStyleSheet('background:#1b1b1b; color:#888; border:1px solid #444;')
        self.video_label.setToolTip(T('video_dblclick_tip'))
        # 双击播放画面: 进入/退出全屏播放(全屏下再次双击退出)
        self.video_label.installEventFilter(self)
        right.addWidget(self.video_label, 1)

        ctrl = QHBoxLayout()
        self.play_btn = QPushButton()
        self._txt(self.play_btn, 'btn_play')
        self.play_btn.setMinimumWidth(100)
        self.play_btn.clicked.connect(self.toggle_play)
        btn_prev = QPushButton()
        self._txt(btn_prev, 'btn_prev')
        btn_prev.clicked.connect(lambda: self.step_frame(-1))
        btn_next = QPushButton()
        self._txt(btn_next, 'btn_next')
        btn_next.clicked.connect(lambda: self.step_frame(1))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.sliderPressed.connect(self.on_slider_pressed)
        self.slider.sliderMoved.connect(self.on_slider_moved)
        self.slider.sliderReleased.connect(self.on_slider_released)
        self.slider.valueChanged.connect(self.on_slider_value_changed)
        self.time_label = QLabel('00:00:00.000 / 00:00:00.000')
        self.time_label.setMinimumWidth(200)
        self.fullscreen_btn = QPushButton()
        self._txt(self.fullscreen_btn, 'btn_fullscreen')
        self.fullscreen_btn.setMinimumWidth(110)
        self.fullscreen_btn.clicked.connect(self.toggle_video_fullscreen)
        ctrl.addWidget(self.play_btn)
        ctrl.addWidget(btn_prev)
        ctrl.addWidget(btn_next)
        ctrl.addWidget(self.slider, 1)
        ctrl.addWidget(self.time_label)
        ctrl.addWidget(self.fullscreen_btn)
        right.addLayout(ctrl)

        # --- 解码方式(软/硬解码) ---
        dec = QHBoxLayout()
        self._lbl_decode = QLabel()
        self._txt(self._lbl_decode, 'label_decode')
        self.decode_combo = QComboBox()
        self._combo(self.decode_combo,
                    [('decode_auto', 'auto'), ('decode_gpu', 'gpu'), ('decode_cpu', 'cpu')])
        self.decode_combo.currentIndexChanged.connect(self.on_decode_mode_changed)
        self.hw_label = QLabel('')
        self.hw_label.setStyleSheet('color:#0b6e8f; font-size:11px;')
        dec.addWidget(self._lbl_decode)
        dec.addWidget(self.decode_combo)
        dec.addWidget(self.hw_label, 1)
        right.addLayout(dec)

        self.info_label = QLabel()
        self._txt(self.info_label, 'info_none')
        self.info_label.setStyleSheet('color:#333; padding:2px;')
        self.info_label.setWordWrap(True)
        right.addWidget(self.info_label)
        main_row.addLayout(right, 1)
        root.addLayout(main_row, 1)

        # --- 导出设置 ---
        out_box = QGroupBox()
        self._txt(out_box, 'group_export', 'setTitle')
        g2 = QGridLayout(out_box)
        self.ns_combo = QComboBox()
        self._combo(self.ns_combo, [('ns_n', 'N'), ('ns_s', 'S')])
        self.ew_combo = QComboBox()
        self._combo(self.ew_combo, [('ew_e', 'E'), ('ew_w', 'W')])
        self.fmt_combo = QComboBox()
        self._combo(self.fmt_combo, [('fmt_jpg', 'jpg'), ('fmt_png', 'png')])
        self.fmt_combo.currentIndexChanged.connect(self.on_fmt_changed)
        self.out_dir_edit = QLineEdit()
        self._txt(self.out_dir_edit, 'ph_out_dir', 'setPlaceholderText')
        btn_dir = QPushButton()
        self._txt(btn_dir, 'btn_browse')
        btn_dir.clicked.connect(self.choose_out_dir)
        self.quality_slider = QSlider(Qt.Horizontal)
        self.quality_slider.setRange(1, 100)
        self.quality_slider.setValue(95)
        self.quality_slider.valueChanged.connect(self.on_quality_changed)
        self.quality_label = QLabel('')
        self.quality_label.setMinimumWidth(150)
        self.copyright_edit = QLineEdit()
        self.copyright_edit.setText(DEFAULT_COPYRIGHT)
        self._txt(self.copyright_edit, 'ph_copyright', 'setPlaceholderText')
        self.name_preview = QLabel('—')
        self.name_preview.setStyleSheet('color:#0b6e8f; font-family:Consolas, monospace;')
        # 两个 EXIF 开关默认都不勾选, 且不做设置记忆(每次启动保持默认)
        self.chk_no_exif = QCheckBox()
        self._txt(self.chk_no_exif, 'chk_no_exif')
        self.chk_no_gps = QCheckBox()
        self._txt(self.chk_no_gps, 'chk_no_gps')
        self.chk_no_exif.toggled.connect(self.on_exif_opts_changed)
        self.chk_no_gps.toggled.connect(self.on_exif_opts_changed)
        self.export_btn = QPushButton()
        self.export_btn.setMinimumHeight(38)
        self.export_btn.clicked.connect(self.export_frame)

        self._lbl_ns = QLabel(); self._txt(self._lbl_ns, 'label_ns')
        self._lbl_ew = QLabel(); self._txt(self._lbl_ew, 'label_ew')
        self._lbl_fmt = QLabel(); self._txt(self._lbl_fmt, 'label_fmt')
        self._lbl_out = QLabel(); self._txt(self._lbl_out, 'label_out_dir')
        self._lbl_q = QLabel(); self._txt(self._lbl_q, 'label_quality')
        self._lbl_cr = QLabel(); self._txt(self._lbl_cr, 'label_copyright')
        self._lbl_name = QLabel(); self._txt(self._lbl_name, 'label_name')
        self._lbl_exif_opts = QLabel(); self._txt(self._lbl_exif_opts, 'label_exif_opts')

        g2.addWidget(self._lbl_ns, 0, 0)
        g2.addWidget(self.ns_combo, 0, 1)
        g2.addWidget(self._lbl_ew, 0, 2)
        g2.addWidget(self.ew_combo, 0, 3)
        g2.addWidget(self._lbl_fmt, 0, 4)
        g2.addWidget(self.fmt_combo, 0, 5)
        g2.addWidget(self._lbl_out, 1, 0)
        g2.addWidget(self.out_dir_edit, 1, 1, 1, 4)
        g2.addWidget(btn_dir, 1, 5)
        g2.addWidget(self._lbl_q, 2, 0)
        g2.addWidget(self.quality_slider, 2, 1, 1, 4)
        g2.addWidget(self.quality_label, 2, 5)
        g2.addWidget(self._lbl_cr, 3, 0)
        g2.addWidget(self.copyright_edit, 3, 1, 1, 5)
        g2.addWidget(self._lbl_name, 4, 0)
        g2.addWidget(self.name_preview, 4, 1, 1, 5)
        g2.addWidget(self._lbl_exif_opts, 5, 0)
        g2.addWidget(self.chk_no_exif, 5, 1, 1, 2)
        g2.addWidget(self.chk_no_gps, 5, 3, 1, 3)
        g2.addWidget(self.export_btn, 6, 0, 1, 6)
        for c in (1, 2, 3, 4):
            g2.setColumnStretch(c, 1)
        root.addWidget(out_box)

        # --- 3. 导出 GPS 轨迹 (单独功能区块) ---
        track_box = QGroupBox()
        self._txt(track_box, 'group_track', 'setTitle')
        g3 = QGridLayout(track_box)
        self.track_fmt_combo = QComboBox()
        self._combo(self.track_fmt_combo,
                    [('track_fmt_kml', 'kml'), ('track_fmt_gpx', 'gpx')])
        self.track_path_edit = QLineEdit()
        self._txt(self.track_path_edit, 'track_path_ph', 'setPlaceholderText')
        self.track_path_edit.textEdited.connect(self._on_track_path_edited)
        btn_track_browse = QPushButton()
        self._txt(btn_track_browse, 'btn_browse')
        btn_track_browse.clicked.connect(self.choose_track_path)
        self.track_stat_label = QLabel('')
        self.track_stat_label.setStyleSheet('color:#0b6e8f; font-size:11px;')
        self.track_stat_label.setWordWrap(True)
        self.track_btn = QPushButton()
        self._txt(self.track_btn, 'track_btn_export')
        self.track_btn.clicked.connect(self.export_track)
        self.track_result_label = QLabel('')
        self.track_result_label.setStyleSheet('color:#2b7a55; font-size:11px;')
        self.track_result_label.setWordWrap(True)
        self._lbl_track_fmt = QLabel(); self._txt(self._lbl_track_fmt, 'track_fmt')
        self._lbl_track_out = QLabel(); self._txt(self._lbl_track_out, 'track_out')
        self._lbl_track_hemi = QLabel(); self._txt(self._lbl_track_hemi, 'track_hemi_hint')
        self._lbl_track_hemi.setStyleSheet('color:#777; font-size:11px;')
        self._lbl_track_hemi.setWordWrap(True)
        self._lbl_track_mode = QLabel(); self._txt(self._lbl_track_mode, 'track_mode')
        self.track_mode_combo = QComboBox()
        self._combo(self.track_mode_combo,
                    [('track_mode_merge', 'merge'), ('track_mode_separate', 'separate')])
        self.track_batch_label = QLabel()
        self._txt(self.track_batch_label, 'track_batch_hint')
        self.track_batch_label.setStyleSheet('color:#777; font-size:11px;')
        self.track_batch_label.setWordWrap(True)

        g3.addWidget(self._lbl_track_fmt, 0, 0)
        g3.addWidget(self.track_fmt_combo, 0, 1)
        g3.addWidget(self.track_stat_label, 0, 2, 1, 3)
        g3.addWidget(self._lbl_track_out, 1, 0)
        g3.addWidget(self.track_path_edit, 1, 1, 1, 3)
        g3.addWidget(btn_track_browse, 1, 4)
        g3.addWidget(self._lbl_track_hemi, 2, 0, 1, 2)
        g3.addWidget(self.track_btn, 2, 2)
        g3.addWidget(self.track_result_label, 3, 2, 1, 3)
        g3.addWidget(self._lbl_track_mode, 4, 0)
        g3.addWidget(self.track_mode_combo, 4, 1)
        g3.addWidget(self.track_batch_label, 4, 2, 1, 3)
        for c in (1, 2, 3, 4):
            g3.setColumnStretch(c, 1)
        root.addWidget(track_box)

        # 视频全屏播放模式(隐藏的界面区块): 只保留播放画面与播放控制条
        self._fs_hide_widgets = [
            file_box, list_box, out_box, track_box,
            self._lbl_decode, self.decode_combo, self.hw_label, self.info_label,
        ]
        self._fs_normal_margins = (12, 12, 12, 12)
        self._fs_normal_spacing = 10
        self._video_label_style = self.video_label.styleSheet()

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage(T('ready_status'))
        self.track_fmt_combo.currentIndexChanged.connect(self.on_track_fmt_changed)
        self.track_mode_combo.currentIndexChanged.connect(self._on_track_mode_changed)
        self.on_fmt_changed()
        self._update_track_stat()

    # ---------------- 菜单栏 ----------------
    def _build_menu(self):
        mb = self.menuBar()
        # 顶部菜单不要紧贴左边缘; QSS padding-left 会让 QMenuBar 从该偏移开始排项
        mb.setStyleSheet('QMenuBar { padding-left: 26px; }')
        m_file = mb.addMenu(T('menu_file'))
        m_file.setIcon(menu_icon('menu_file'))
        self._menu_texts.append((m_file, 'menu_file'))
        for key, slot in (('act_add_files', self.choose_files),
                          ('act_add_folder', self.add_folder)):
            act = m_file.addAction(T(key), slot)
            act.setIcon(menu_icon(key))
            self._menu_texts.append((act, key))
        act_track = m_file.addAction(T('act_export_track'), self.export_track)
        act_track.setIcon(menu_icon('act_export_track'))
        self._menu_texts.append((act_track, 'act_export_track'))
        act_view_map = m_file.addAction(T('act_view_map'), self.open_track_map)
        act_view_map.setIcon(menu_icon('act_view_map'))
        self._menu_texts.append((act_view_map, 'act_view_map'))
        m_file.addSeparator()
        act_exit = m_file.addAction(T('act_exit'), self.close)
        act_exit.setIcon(menu_icon('act_exit'))
        self._menu_texts.append((act_exit, 'act_exit'))

        m_lang = mb.addMenu(T('menu_language'))
        m_lang.setIcon(menu_icon('menu_language'))
        self._menu_texts.append((m_lang, 'menu_language'))
        group = QActionGroup(self)
        group.setExclusive(True)
        for code, name in zip(LANGS, LANGUAGE_NAMES):
            act = m_lang.addAction(name)
            act.setIcon(menu_icon('lang_' + code))
            act.setCheckable(True)
            act.setChecked(code == current_language())
            act.triggered.connect(lambda _checked, c=code: self.apply_language(c))
            group.addAction(act)
            self._lang_actions[code] = act
        m_lang.addSeparator()
        act_switch = m_lang.addAction(T('act_switch_lang'), self.show_language_dialog)
        act_switch.setIcon(menu_icon('act_switch_lang'))
        self._menu_texts.append((act_switch, 'act_switch_lang'))

        act_srt_help = mb.addAction(T('menu_srt_help'), self.show_srt_help_dialog)
        act_srt_help.setIcon(menu_icon('menu_srt_help'))
        self._menu_texts.append((act_srt_help, 'menu_srt_help'))

        act_donate = mb.addAction(T('menu_donate'), self.show_donate_dialog)
        act_donate.setIcon(menu_icon('menu_donate'))
        self._menu_texts.append((act_donate, 'menu_donate'))

        m_about = mb.addMenu(T('menu_about'))
        m_about.setIcon(menu_icon('menu_about'))
        self._menu_texts.append((m_about, 'menu_about'))
        act_author = m_about.addAction(T('act_author'), self.show_author_dialog)
        act_author.setIcon(menu_icon('act_author'))
        self._menu_texts.append((act_author, 'act_author'))
        act_software = m_about.addAction(T('act_software'), self.show_software_dialog)
        act_software.setIcon(menu_icon('act_software'))
        self._menu_texts.append((act_software, 'act_software'))

        self._menu_icons = {
            'menu_file': 'menu_file', 'menu_about': 'menu_about',
            'menu_srt_help': 'menu_srt_help',
            'menu_language': 'menu_language', 'menu_donate': 'menu_donate',
            'act_add_files': 'act_add_files', 'act_add_folder': 'act_add_folder',
            'act_exit': 'act_exit', 'act_author': 'act_author',
            'act_software': 'act_software', 'act_export_track': 'act_export_track',
            'act_view_map': 'act_view_map',
            'act_switch_lang': 'act_switch_lang',
        }

    def _bind_shortcuts(self):
        QShortcut(QKeySequence(Qt.Key_Space), self, self.toggle_play)
        QShortcut(QKeySequence(Qt.Key_Left), self, lambda: self.step_frame(-1))
        QShortcut(QKeySequence(Qt.Key_Right), self, lambda: self.step_frame(1))
        QShortcut(QKeySequence('E'), self, self.export_frame)
        QShortcut(QKeySequence(Qt.Key_Delete), self.file_list, self.remove_selected)
        QShortcut(QKeySequence(Qt.Key_F11), self, self.toggle_video_fullscreen)
        QShortcut(QKeySequence(Qt.Key_Escape), self, self.exit_video_fullscreen)

    def _load_settings(self):
        d = self.settings.value('out_dir', '')
        if d:
            self.out_dir_edit.setText(d)
        self.ns_combo.setCurrentIndex(max(0, self.ns_combo.findData(self.settings.value('ns', 'N'))))
        self.ew_combo.setCurrentIndex(max(0, self.ew_combo.findData(self.settings.value('ew', 'E'))))
        self.fmt_combo.setCurrentIndex(max(0, self.fmt_combo.findData(self.settings.value('fmt', 'jpg'))))
        self.quality_slider.setValue(int(self.settings.value('quality', 95)))
        self.copyright_edit.setText(self.settings.value('copyright', DEFAULT_COPYRIGHT))
        mode = self.settings.value('decode_mode', 'auto')
        self.decode_mode = mode if mode in DECODE_MODES else 'auto'
        self.decode_combo.setCurrentIndex(max(0, self.decode_combo.findData(self.decode_mode)))
        self.track_fmt_combo.setCurrentIndex(
            max(0, self.track_fmt_combo.findData(self.settings.value('track_fmt', 'kml'))))
        self.track_mode_combo.setCurrentIndex(
            max(0, self.track_mode_combo.findData(self.settings.value('track_mode', 'merge'))))
        self.apply_language(self.settings.value('lang', DEFAULT_LANG), quiet=True)
        self._update_track_default_path()

    def _save_settings(self):
        self.settings.setValue('out_dir', self.out_dir_edit.text())
        self.settings.setValue('ns', self.ns_combo.currentData())
        self.settings.setValue('ew', self.ew_combo.currentData())
        self.settings.setValue('fmt', self.fmt_combo.currentData())
        self.settings.setValue('quality', self.quality_slider.value())
        self.settings.setValue('copyright', self.copyright_edit.text())
        self.settings.setValue('lang', current_language())
        self.settings.setValue('decode_mode', self.decode_mode)
        self.settings.setValue('track_fmt', self.track_fmt_combo.currentData())
        self.settings.setValue('track_mode', self.track_mode_combo.currentData())
        self._save_file_list()

    def closeEvent(self, event):
        self._save_settings()
        self.pause()
        self._close_map_dialog()
        if self.decoder is not None:
            self.decoder.stop()
        super().closeEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        # 主界面最大化/全屏/还原时, 重新摆放地图窗口, 避免遮挡播放画面
        if event.type() == QEvent.Type.WindowStateChange:
            if not self.isMinimized() and self._map_dlg is not None:
                QTimer.singleShot(60, self._reposition_map_dialog)

    def _reposition_map_dialog(self):
        dlg = self._map_dialog_alive()
        if dlg is not None and dlg.isVisible():
            # 地图窗口处于全屏显示时不移动/缩放它
            if getattr(dlg, 'is_fullscreen_map', lambda: False)():
                return
            self._place_map_dialog(dlg)

    # ---------------- 视频全屏播放 ----------------
    def _update_fullscreen_btn(self):
        key = 'btn_fullscreen_exit' if self._video_fullscreen else 'btn_fullscreen'
        text = T(key)
        if self.fullscreen_btn.text() != text:
            self.fullscreen_btn.setText(text)

    def _set_video_fullscreen_ui(self, on):
        """全屏时只保留播放画面与控制条, 其余界面区块隐藏。"""
        if on:
            self.menuBar().hide()
            self.statusBar().hide()
            for wdg in self._fs_hide_widgets:
                wdg.hide()
            self._root_layout.setContentsMargins(0, 0, 0, 0)
            self._root_layout.setSpacing(0)
            self.video_label.setStyleSheet(
                'background:#000; color:#888; border:none;')
        else:
            self.menuBar().show()
            self.statusBar().show()
            for wdg in self._fs_hide_widgets:
                wdg.show()
            m = self._fs_normal_margins
            self._root_layout.setContentsMargins(*m)
            self._root_layout.setSpacing(self._fs_normal_spacing)
            self.video_label.setStyleSheet(self._video_label_style)

    def enter_video_fullscreen(self):
        if self._video_fullscreen:
            return
        if self.decoder is None:
            QMessageBox.information(self, T('title_info'), T('msg_no_video'))
            return
        self._fullscreen_was_maximized = self.isMaximized()
        self._video_fullscreen = True
        self._set_video_fullscreen_ui(True)
        self.showFullScreen()
        self._update_fullscreen_btn()
        if not self.playing:
            self.play()
        # 全屏播放: 自动打开轨迹窗口并进入极简模式(1/16 屏、右上角、适配当前轨迹)
        self._fs_map_saved = False
        self._prepare_fullscreen_map()
        self._reposition_map_dialog()
        QTimer.singleShot(0, self._reposition_map_dialog)
        QTimer.singleShot(80, self._reposition_map_dialog)

    def exit_video_fullscreen(self):
        if not self._video_fullscreen:
            return
        self._video_fullscreen = False
        self._set_video_fullscreen_ui(False)
        self._update_fullscreen_btn()
        if self._fullscreen_was_maximized:
            self.showMaximized()
        else:
            self.showNormal()
        self._restore_map_after_fullscreen()
        self._reposition_map_dialog()
        QTimer.singleShot(0, self._reposition_map_dialog)
        QTimer.singleShot(80, self._reposition_map_dialog)

    def toggle_video_fullscreen(self):
        if self._video_fullscreen:
            self.exit_video_fullscreen()
        else:
            self.enter_video_fullscreen()

    def _video_global_rect(self):
        """播放画面(视频实际显示区域)的全局矩形, 用于评估遮挡面积。"""
        lab = self.video_label
        lw, lh = max(1, lab.width()), max(1, lab.height())
        if self.last_pixmap is not None and not self.last_pixmap.isNull():
            dw, dh = self.fit_display()
        else:
            dw, dh = lw, lh
        origin = lab.mapToGlobal(QPoint(0, 0))
        return QRect(origin.x() + (lw - dw) // 2, origin.y() + (lh - dh) // 2,
                     max(1, dw), max(1, dh))

    def _ui_protected_rects(self):
        """地图窗口摆放时要避开的主界面交互区: (全局矩形, 重叠权重)。

        除了播放画面, 还必须避开「导出当前帧」按钮与导出设置区/播放控制条,
        否则地图窗口会压在导出按钮上, 看起来像按钮变灰/不可点。
        """
        out = [(self._video_global_rect(), 100.0)]
        try:
            r = QRect(self.export_btn.mapToGlobal(QPoint(0, 0)),
                       self.export_btn.size())
            out.append((r.adjusted(-8, -8, 8, 8), 140.0))
            box = self.export_btn.parentWidget()
            if box is not None:
                out.append((QRect(box.mapToGlobal(QPoint(0, 0)), box.size()), 30.0))
            # 播放/暂停 + 逐帧 + 进度条所在的整条控制栏
            a = self.play_btn.mapToGlobal(QPoint(0, 0))
            b = self.time_label.mapToGlobal(
                QPoint(self.time_label.width(), self.time_label.height()))
            out.append((QRect(a, b).normalized().adjusted(-4, -4, 4, 4), 25.0))
        except RuntimeError:
            pass
        return out

    # ---------------- 全屏播放时的极简地图 ----------------
    def _new_map_dialog(self, tracks, active=0):
        """按轨迹集合创建非模态地图窗口并连接全部联动信号(不显示)。"""
        base = self.settings.value('map_base', 'sat')
        if base not in BASE_MODES:
            base = 'sat'
        active = max(0, min(int(active), len(tracks) - 1))
        dlg = TrackMapDialog(tracks[active]['points'], name=tracks[active]['name'],
                             base=base, parent=self, tracks=tracks)
        dlg.set_active_track(active)
        dlg.setAttribute(Qt.WA_DeleteOnClose, True)
        # 明确非模态: 地图窗口打开时主界面(含导出按钮)保持可操作
        dlg.setWindowModality(Qt.NonModal)
        dlg.seekRequested.connect(self.seek_to_time)
        dlg.playRequested.connect(self.toggle_play)
        dlg.stepRequested.connect(self.step_frame)
        dlg.frameSeekRequested.connect(self._on_map_frame_seek)
        dlg.scrubStarted.connect(self._on_map_scrub_started)
        dlg.scrubMoved.connect(self._on_map_scrub_moved)
        dlg.scrubEnded.connect(self._on_map_scrub_ended)
        # 单轨迹窗口也可能被刷新/拖拽成多轨迹, 因此始终连接
        dlg.trackSelected.connect(self._on_map_track_selected)
        dlg.tracksRemoved.connect(self._on_map_tracks_removed)
        dlg.tracksDropped.connect(self._on_map_tracks_dropped)
        dlg.finished.connect(lambda _r, d=dlg: self._on_map_closed(d))
        return dlg

    def _current_fullscreen_tracks(self):
        """当前播放视频的轨迹(全屏自动开图用); 没有有效 GPS 时返回 None。"""
        pts = self._map_points_now() if self.cues else []
        if not pts:
            return None
        return [{'name': self._current_track_name(), 'points': pts,
                 'video': self.video_path, 'srt': self.srt_path}]

    def _focus_map_on_current_track(self, dlg):
        """全屏时让地图激活轨迹/内容对应当前播放视频(必要时追加, 不关窗不重建)。"""
        cur = self._map_video_key(self.video_path)
        pts = self._map_points_now() if self.cues else []
        tracks = list(self._map_tracks)
        idx = -1
        for i, t in enumerate(tracks):
            if cur and self._map_video_key(t.get('video')) == cur:
                idx = i
                break
        try:
            if idx >= 0:
                old = tracks[idx]
                if pts and (pts != old.get('points')
                            or self.srt_path != old.get('srt')):
                    tracks[idx] = {'name': self._current_track_name(),
                                   'points': pts, 'video': self.video_path,
                                   'srt': self.srt_path}
                    self._map_tracks = tracks
                    dlg.sync_tracks(tracks, idx, refit=False)
                elif old.get('points'):
                    dlg.set_active_track(idx, refit=False)
            elif pts:
                tracks.append({'name': self._current_track_name(), 'points': pts,
                               'video': self.video_path, 'srt': self.srt_path})
                self._map_tracks = tracks
                self._map_follow_video = len(tracks) >= 2
                dlg.sync_tracks(tracks, len(tracks) - 1, refit=False)
        except RuntimeError:
            self._map_dlg = None
            return
        self._refresh_map_highlight()
        self._sync_map_playback()
        self._sync_map_position()

    def _place_map_fullscreen_mini(self, dlg):
        """全屏极简地图: 显示面积约为屏幕的 1/16(宽高各约 1/4), 置于屏幕右上角。"""
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None:
            return
        avail = scr.availableGeometry()
        gap = 12
        try:
            fw = max(0, dlg.frameGeometry().width() - dlg.width())
            fh = max(0, dlg.frameGeometry().height() - dlg.height())
        except RuntimeError:
            self._map_dlg = None
            return
        tw = max(1, int(round(avail.width() / 4.0)))
        th = max(1, int(round(avail.height() / 4.0)))
        max_w = max(1, avail.width() - 2 * gap - fw)
        max_h = max(1, avail.height() - 2 * gap - fh)
        w = max(dlg.minimumWidth(), min(tw - fw, max_w))
        h = max(dlg.minimumHeight(), min(th - fh, max_h))
        dlg.resize(max(1, int(w)), max(1, int(h)))
        fg = dlg.frameGeometry()
        x = avail.left() + avail.width() - gap - fg.width()
        y = avail.top() + gap
        dlg.move(max(avail.left(), x), max(avail.top(), y))

    def _apply_fullscreen_mini(self, dlg):
        """切换到极简模式并把地图视野适配到当前轨迹, 再放到屏幕右上角。"""
        try:
            dlg.set_minimal(True)
            dlg.view.fit_track()
            dlg.view._fitted = True
        except RuntimeError:
            self._map_dlg = None
            return
        self._place_map_fullscreen_mini(dlg)

    def _prepare_fullscreen_map(self):
        """进入视频全屏: 自动打开轨迹窗口并进入极简模式(当前轨迹/1/16 屏/右上角)。"""
        dlg = self._map_dialog_alive()
        if dlg is not None:
            try:
                if getattr(dlg, 'is_fullscreen_map', lambda: False)():
                    # 地图正在全屏显示时进入视频全屏: 先退出地图全屏再记录原状态
                    dlg.set_fullscreen(False)
            except RuntimeError:
                self._map_dlg = None
                dlg = None
        if not self._fs_map_saved:
            self._fs_map_saved = True
            if dlg is None:
                self._fs_map_auto = True
                self._fs_map_prev_minimal = False
                self._fs_map_prev_size = None
                self._fs_map_prev_geo = None
            else:
                self._fs_map_auto = False
                self._fs_map_prev_minimal = dlg.is_minimal()
                self._fs_map_prev_size = dlg.size()
                self._fs_map_prev_geo = QRect(dlg.geometry())
        if dlg is None:
            tracks = self._current_fullscreen_tracks()
            if not tracks:
                return None
            dlg = self._new_map_dialog(tracks, 0)
            self._map_dlg = dlg
            self._map_tracks = tracks
            self._map_follow_video = False
            self._map_removed.clear()
            if self._fs_map_prev_size is None:
                self._fs_map_prev_size = dlg.size()
            dlg.set_minimal(True)
            dlg.view.fit_track()
            dlg.view._fitted = True
            dlg.show()
            self._refresh_map_highlight()
            self._sync_map_playback()
            if self.decoder is not None and self.frame_index >= 0:
                dlg.set_position(self.current_time_ms())
            else:
                dlg.set_position(None)
            self._place_map_fullscreen_mini(dlg)
        else:
            self._focus_map_on_current_track(dlg)
            self._apply_fullscreen_mini(dlg)
        return dlg

    def _restore_map_after_fullscreen(self):
        """退出视频全屏: 恢复进入全屏前的地图模式与尺寸(随后由摆放逻辑重新定位)。"""
        if not getattr(self, '_fs_map_saved', False):
            return
        prev_min = self._fs_map_prev_minimal
        prev_size = self._fs_map_prev_size
        self._fs_map_saved = False
        self._fs_map_auto = False
        self._fs_map_prev_geo = None
        dlg = self._map_dialog_alive()
        if dlg is None:
            return
        try:
            if not prev_min and dlg.is_minimal():
                dlg.set_minimal(False)
            if prev_size is not None:
                w = max(dlg.minimumWidth(), int(prev_size.width()))
                h = max(dlg.minimumHeight(), int(prev_size.height()))
                dlg.resize(w, h)
        except RuntimeError:
            self._map_dlg = None

    def _place_map_top_right(self, dlg):
        """视频全屏播放时：轨迹窗口自动移到屏幕右上角。"""
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None:
            return ''
        avail = scr.availableGeometry()
        gap = 12
        fw = max(0, dlg.frameGeometry().width() - dlg.width())
        fh = max(0, dlg.frameGeometry().height() - dlg.height())
        max_w = max(1, avail.width() - 2 * gap - fw)
        max_h = max(1, avail.height() - 2 * gap - fh)
        w = max(dlg.minimumWidth(), dlg.width())
        h = max(dlg.minimumHeight(), dlg.height())
        if w > max_w:
            w = min(max_w, avail.width())
        if h > max_h:
            h = min(max_h, avail.height())
        w = max(1, min(w, avail.width()))
        h = max(1, min(h, avail.height()))
        dlg.resize(w, h)
        fg = dlg.frameGeometry()
        x = avail.left() + avail.width() - gap - fg.width()
        y = avail.top() + gap
        x = max(avail.left(), x)
        y = max(avail.top(), y)
        dlg.move(x, y)
        return 'top_right'

    def _place_map_dialog(self, dlg):
        """摆放地图窗口: 主界面旁边有空位就贴着放(完全不遮挡);

        主界面最大化/全屏占满屏幕时, 在屏幕范围里挑选与播放画面、导出按钮、
        导出设置区、播放控制条重叠面积最小的尺寸与位置, 尽量不挡住交互控件。
        视频全屏播放模式下固定移到屏幕右上角。
        """
        if getattr(dlg, 'is_fullscreen_map', lambda: False)():
            return ''
        if getattr(self, '_video_fullscreen', False):
            return self._place_map_top_right(dlg)
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None:
            return ''
        avail = scr.availableGeometry()
        main_geo = self.frameGeometry()
        want = dlg.size()
        min_w = min(dlg.minimumWidth(), avail.width())
        min_h = min(dlg.minimumHeight(), avail.height())
        ww = max(min_w, min(want.width(), avail.width()))
        hh = max(min_h, min(want.height(), avail.height()))
        if ww > avail.width():
            ww = avail.width()
        if hh > avail.height():
            hh = avail.height()
        gap = 8

        # 1) 主窗口四周的空位: 右 / 左 / 下 / 上, 放得下就完全不遮挡主界面
        regions = [
            ('right', QRect(main_geo.right() + 1 + gap, avail.top(),
                            avail.right() + 1 - (main_geo.right() + 1 + gap), avail.height())),
            ('left', QRect(avail.left(), avail.top(),
                           main_geo.left() - gap - avail.left(), avail.height())),
            ('bottom', QRect(avail.left(), main_geo.bottom() + 1 + gap,
                             avail.width(), avail.bottom() + 1 - (main_geo.bottom() + 1 + gap))),
            ('top', QRect(avail.left(), avail.top(),
                          avail.width(), main_geo.top() - gap - avail.top())),
        ]
        for side, rg in regions:
            if rg.width() >= min_w and rg.height() >= min_h:
                w = min(ww, rg.width())
                h = min(hh, rg.height())
                if side in ('right', 'left'):
                    x = rg.left() if side == 'right' else rg.right() + 1 - w
                    y = max(rg.top(), min(main_geo.top(), rg.bottom() + 1 - h))
                else:
                    y = rg.top() if side == 'bottom' else rg.bottom() + 1 - h
                    x = max(rg.left(), min(main_geo.left(), rg.right() + 1 - w))
                dlg.resize(w, h)
                dlg.move(x, y)
                return 'side'

        # 2) 主窗口占满屏幕(最大化/全屏): 选与关键交互区重叠最少的尺寸和位置
        protected = self._ui_protected_rects()
        sizes = []
        for frac in (1.0, 0.62, 0.0):
            if frac == 1.0:
                w = ww
            elif frac == 0.0:
                w = min_w
            else:
                w = int(round(ww * frac))
            w = max(min_w, min(ww, w))
            h = int(round(w * hh / float(ww))) if ww > 0 else hh
            h = max(min_h, min(hh, h))
            w = min(w, avail.width())
            h = min(h, avail.height())
            if (w, h) not in sizes:
                sizes.append((w, h))
        # 再补几个不受原始比例约束的尺寸(最矮/最窄/最小), 更容易塞进
        # 「播放画面与导出按钮之间」的空档而完全不压住导出按钮
        for cand_size in ((min_w, min_h), (ww, min_h), (min_w, hh)):
            if cand_size not in sizes:
                sizes.append(cand_size)
        best = None
        for w, h in sizes:
            spanx = max(0, avail.width() - w)
            spany = max(0, avail.height() - h)
            xs = [avail.left() + int(round(spanx * f))
                  for f in (1.0, 0.0, 0.5, 0.25, 0.75)]
            ys = [avail.top() + int(round(spany * f))
                  for f in (0.5, 1.0, 0.0, 0.25, 0.75)]
            for y in ys:
                for x in xs:
                    cand = QRect(x, y, w, h)
                    score = 0.0
                    for rect, weight in protected:
                        ov = cand.intersected(rect)
                        if not ov.isEmpty():
                            score += ov.width() * ov.height() * weight
                    ov_m = cand.intersected(main_geo)
                    if not ov_m.isEmpty():
                        score += ov_m.width() * ov_m.height() * 0.35
                    score -= w * h * 0.02
                    if best is None or score < best[0]:
                        best = (score, cand)
        if best is not None:
            dlg.resize(best[1].width(), best[1].height())
            dlg.move(best[1].left(), best[1].top())
            return 'overlay'
        return ''

    def fit_display(self):
        """按视频宽高比算出实际显示尺寸, 且不超过源分辨率(不放大)。"""
        vw = self.frame_width or 16
        vh = self.frame_height or 9
        lw = max(2, self.video_label.width() - 2)
        lh = max(2, self.video_label.height() - 2)
        scale = min(lw / vw, lh / vh, 1.0)
        return max(2, int(vw * scale)), max(2, int(vh * scale))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.decoder is not None:
            self.decoder.set_display_size(*self.fit_display())
            if not self.playing and self.frame_index >= 0:
                self.decoder.seek(self.frame_index)
            elif self.last_pixmap is not None:
                self.video_label.setPixmap(self.last_pixmap.scaled(
                    self.video_label.size(), Qt.KeepAspectRatio, Qt.FastTransformation))

    # ---------------- 素材列表 ----------------
    def _find_item(self, path):
        key = os.path.normcase(os.path.abspath(path))
        for i in range(self.file_list.count()):
            it = self.file_list.item(i)
            if os.path.normcase(os.path.abspath(it.data(Qt.UserRole) or '')) == key:
                return it
        return None

    def add_files(self, paths):
        """拖入 / 按钮添加共用; 视频进列表, SRT 直接作为当前视频字幕加载。"""
        added, srt_loaded = 0, ''
        for p in paths:
            if os.path.isdir(p):
                try:
                    sub = [os.path.join(p, n) for n in sorted(os.listdir(p))]
                except OSError:
                    continue
                a, s = self.add_files(sub)
                added += a
                srt_loaded = s or srt_loaded
                continue
            if not os.path.isfile(p):
                continue
            ext = os.path.splitext(p)[1].lower()
            p = os.path.abspath(p)
            if ext in VIDEO_EXTS:
                if self._find_item(p) is None:
                    it = QListWidgetItem(os.path.basename(p))
                    it.setData(Qt.UserRole, p)
                    it.setToolTip(p)
                    self.file_list.addItem(it)
                    added += 1
            elif ext == '.srt' and self.video_path:
                self.load_srt(p)
                srt_loaded = p
        self._save_file_list()
        self._refresh_map_highlight()     # 新增项也要带上「已在地图中」高亮
        if added and not self.video_path:
            first = self.file_list.item(0)
            self.file_list.setCurrentItem(first)
            self.load_video(first.data(Qt.UserRole))
        if added or srt_loaded:
            extra = T('status_srt_from_drop', name=os.path.basename(srt_loaded)) if srt_loaded else ''
            self.statusBar().showMessage(T('status_added', n=added, srt=extra))
        return added, srt_loaded

    def on_list_item_clicked(self, item):
        if item is None:
            return
        # Ctrl / Shift 点击用于多选(批量导出/多轨迹地图), 此时不要切换当前视频
        if QApplication.keyboardModifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            return
        self.load_video(item.data(Qt.UserRole))

    def on_list_item_dblclicked(self, item):
        """双击素材: 打开轨迹地图窗口并开始播放该视频。

        双击只针对这一条素材: 把选择收敛为它, 保证地图内容对应双击的视频;
        若轨迹窗口已打开则原地刷新为这条轨迹。
        """
        if item is None:
            return
        path = item.data(Qt.UserRole) or ''
        if not path or not os.path.isfile(path):
            return
        sel = self.file_list.selectedItems()
        if len(sel) != 1 or sel[0] is not item or self.file_list.currentItem() is not item:
            self.file_list.blockSignals(True)
            self.file_list.clearSelection()
            self.file_list.setCurrentItem(item)
            item.setSelected(True)
            self.file_list.blockSignals(False)
        cur = os.path.normcase(os.path.abspath(self.video_path)) if self.video_path else ''
        if cur != os.path.normcase(os.path.abspath(path)):
            self.load_video(path)
        if self.decoder is None:
            return
        self.open_track_map()
        if self.decoder is not None:
            self.play()

    def choose_files(self):
        """显式使用 ExistingFiles 模式, 保证一次可框选/多选多个视频加入列表。"""
        dlg = QFileDialog(self, T('dlg_files_title'),
                          self.settings.value('last_mov_dir', ''),
                          T('filter_videos') + ';;' + T('filter_all'))
        dlg.setAcceptMode(QFileDialog.AcceptOpen)
        dlg.setFileMode(QFileDialog.ExistingFiles)
        dlg.setViewMode(QFileDialog.List)
        if dlg.exec() != QFileDialog.Accepted:
            return
        paths = dlg.selectedFiles()
        if paths:
            self.settings.setValue('last_mov_dir', os.path.dirname(paths[0]))
            self.add_files(paths)

    def remove_selected(self):
        for it in list(self.file_list.selectedItems()):
            self.file_list.takeItem(self.file_list.row(it))
        self._save_file_list()
        self._refresh_map_highlight()

    def clear_files(self):
        self.file_list.clear()
        self._save_file_list()
        self._clear_map_tracks()
        self._refresh_map_highlight()

    def _clear_map_tracks(self):
        """清空素材列表时同步清空地图窗口的地图轨迹列表(窗口保持打开)。"""
        self._map_tracks = []
        self._map_follow_video = False
        self._map_removed.clear()
        dlg = self._map_dialog_alive()
        if dlg is None:
            return
        try:
            dlg.sync_tracks([], 0)
        except RuntimeError:
            self._map_dlg = None
            return
        self._sync_map_playback()
        self._sync_map_position()

    def list_menu(self, pos):
        menu = QMenu(self)
        a = menu.addAction(T('list_remove'), self.remove_selected)
        a.setIcon(menu_icon('list_remove'))
        b = menu.addAction(T('btn_clear'), self.clear_files)
        b.setIcon(menu_icon('btn_clear'))
        menu.exec(self.file_list.mapToGlobal(pos))

    def open_file_location(self):
        """在资源管理器中打开选中素材所在的文件夹并定位到该文件。"""
        it = self.file_list.currentItem()
        if it is None:
            sel = self.file_list.selectedItems()
            it = sel[0] if sel else None
        path = (it.data(Qt.UserRole) if it is not None else '') or self.video_path
        if not path or not os.path.isfile(path):
            QMessageBox.information(self, T('title_info'), T('loc_no_file'))
            return
        path = os.path.normpath(os.path.abspath(path))
        folder = os.path.dirname(path)
        if sys.platform == 'win32':
            # Windows: 打开所在文件夹并选中该文件
            QProcess.startDetached('explorer', ['/select,', path])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        self.statusBar().showMessage(T('loc_opened', d=folder))

    def _save_file_list(self):
        paths = [self.file_list.item(i).data(Qt.UserRole)
                 for i in range(self.file_list.count())]
        self.settings.setValue('file_list', paths)

    def _restore_file_list(self):
        val = self.settings.value('file_list', [])
        if isinstance(val, str):
            val = [val]
        for p in val or []:
            if p and os.path.isfile(p) and os.path.splitext(p)[1].lower() in VIDEO_EXTS:
                it = QListWidgetItem(os.path.basename(p))
                it.setData(Qt.UserRole, p)
                it.setToolTip(p)
                self.file_list.addItem(it)

    def mark_current_item(self):
        cur = os.path.normcase(os.path.abspath(self.video_path)) if self.video_path else ''
        for i in range(self.file_list.count()):
            it = self.file_list.item(i)
            same = cur and os.path.normcase(os.path.abspath(it.data(Qt.UserRole) or '')) == cur
            f = QFont()
            f.setBold(bool(same))
            it.setFont(f)
            it.setForeground(Qt.darkCyan if same else Qt.black)
        it = self._find_item(cur) if cur else None
        if it is not None:
            # NoUpdate: 只移动当前项光标, 不清空/改变多选集合
            self.file_list.setCurrentItem(it, QItemSelectionModel.NoUpdate)
        self._refresh_map_highlight()

    def _refresh_map_highlight(self):
        """素材列表里高亮「已被添加到地图页面」的轨迹(底色)。

        与 mark_current_item() 的加粗/深青色文字(当前播放项)分用不同的视觉通道,
        因此两者可叠加而不互相覆盖; 当前视频对应的轨迹底色更深一些。
        """
        mapped = {os.path.normcase(os.path.abspath(t['video']))
                  for t in self._map_tracks if t.get('video')}
        # 更深底色 = 地图里当前激活的那条轨迹(单轨迹跟随模式即当前视频)
        active = ''
        dlg = self._map_dialog_alive()
        if dlg is not None and self._map_tracks:
            try:
                idx = dlg.current_track_index()
                if 0 <= idx < len(self._map_tracks):
                    v = self._map_tracks[idx].get('video')
                    active = os.path.normcase(os.path.abspath(v)) if v else ''
            except RuntimeError:
                pass
        cur = active or (os.path.normcase(os.path.abspath(self.video_path))
                         if self.video_path else '')
        for i in range(self.file_list.count()):
            it = self.file_list.item(i)
            p = it.data(Qt.UserRole) or ''
            key = os.path.normcase(os.path.abspath(p)) if p else ''
            if key and key in mapped:
                it.setBackground(QBrush(QColor('#a9d8ff' if key == cur else '#d8ecff')))
                it.setToolTip(p + T('map_added_tip'))
            else:
                it.setBackground(QBrush())
                it.setToolTip(p)

    # ---------------- 文件加载 ----------------
    def choose_mov(self):
        """打开视频同样支持多选: 全部进列表, 并加载第一个。"""
        paths, _ = QFileDialog.getOpenFileNames(
            self, T('dlg_mov_title'), self.settings.value('last_mov_dir', ''),
            T('filter_mov') + ';;' + T('filter_videos') + ';;' + T('filter_all'))
        if paths:
            self.settings.setValue('last_mov_dir', os.path.dirname(paths[0]))
            self.add_files(paths)
            if self.video_path != os.path.abspath(paths[0]):
                self.load_video(paths[0])

    def choose_srt(self):
        path, _ = QFileDialog.getOpenFileName(
            self, T('dlg_srt_title'), os.path.dirname(self.video_path) if self.video_path else '',
            T('filter_srt') + ';;' + T('filter_all'))
        if path:
            self.load_srt(path)

    def choose_out_dir(self):
        path = QFileDialog.getExistingDirectory(self, T('dlg_out_title'),
                                                self.out_dir_edit.text() or '')
        if path:
            self.out_dir_edit.setText(path)
            self._save_settings()

    @staticmethod
    def find_same_name_srt(mov_path):
        folder = os.path.dirname(mov_path)
        stem = os.path.splitext(os.path.basename(mov_path))[0]
        candidate = os.path.join(folder, stem + '.srt')
        if os.path.isfile(candidate):
            return candidate
        try:
            for name in os.listdir(folder):
                if name.lower() == (stem + '.srt').lower():
                    return os.path.join(folder, name)
        except OSError:
            pass
        return ''

    def load_video(self, path):
        self.pause()
        if self.decoder is not None:
            self.decoder.stop()
            self.decoder = None

        cap, info = open_capture(path, self.decode_mode)
        if not cap.isOpened():
            cap.release()
            QMessageBox.critical(self, T('title_error'), T('msg_open_fail', path=path))
            return
        fps = cap.get(cv2.CAP_PROP_FPS)
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        vw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        vh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        hw = info['hw']
        cap.release()
        if not fps or fps <= 0 or np.isnan(fps):
            fps = 25.0
            self.statusBar().showMessage(T('status_warn_fps'))
        if count <= 0:
            QMessageBox.warning(self, T('title_warning'), T('msg_no_frames'))

        # 手动打开的视频也纳入列表, 保持列表与播放器一致
        if self._find_item(path) is None:
            it = QListWidgetItem(os.path.basename(path))
            it.setData(Qt.UserRole, os.path.abspath(path))
            it.setToolTip(os.path.abspath(path))
            self.file_list.addItem(it)
            self._save_file_list()

        self.video_path = path
        # 切换视频后重新允许该素材的轨迹被自动追加(右键移除的暂缓只针对当次停留)
        self._map_removed.discard(self._map_video_key(path))
        self.fps = float(fps)
        self.frame_count = max(1, count)
        self.frame_width, self.frame_height = vw, vh
        self.frame_index = -1
        self._pending_seek = None
        self.last_pixmap = None
        self.slider.setRange(0, self.frame_count - 1)
        self.mov_edit.setText(path)
        # 输出位置始终跟随当前选中/加载文件所在的文件夹
        self.out_dir_edit.setText(os.path.dirname(os.path.abspath(path)))

        self.decoder = Decoder(path, self.fps, self.frame_count,
                               self.fit_display(), self.decode_mode)
        self.decoder.frame_ready.connect(self.on_frame_ready)
        self.decoder.open_failed.connect(self.on_open_failed)
        self.decoder.playback_ended.connect(self.on_playback_ended)
        self.decoder.capture_info.connect(self.on_capture_info)
        self.on_capture_info(info)
        self.decoder.start()
        self.request_seek(0)

        srt = self.find_same_name_srt(path)
        if srt:
            self.load_srt(srt)
        else:
            self.srt_path = ''
            self.cues = []
            self.srt_edit.setText('')
            self.srt_edit.setPlaceholderText(T('ph_srt_missing'))
            self._refresh_map_track()     # 已打开的地图窗口切到「无轨迹」状态
        self.mark_current_item()
        self.update_name_preview()
        self._update_track_default_path()
        self._update_track_stat()
        self._sync_map_playback()
        hw_text = T('hw_on') if hw and hw > 0 else T('hw_off')
        dw, dh = self.fit_display()
        self.statusBar().showMessage(T(
            'status_loaded', name=os.path.basename(path), w=vw, h=vh,
            fps=self.fps, n=self.frame_count, hw=hw_text, dw=dw, dh=dh,
            srt='' if srt else T('no_srt')))

    def load_srt(self, path):
        try:
            cues = parse_srt(path)
        except OSError as e:
            QMessageBox.critical(self, T('title_error'), T('msg_srt_fail', e=e))
            return
        self.srt_path = path
        self.cues = cues
        self.srt_edit.setText(path)
        with_coord = sum(1 for c in cues if c.lat is not None and c.lon is not None)
        with_param = sum(1 for c in cues if c.iso is not None or c.shoot_dt)
        self.statusBar().showMessage(T('status_srt', a=len(cues), b=with_coord, c=with_param))
        self.update_info()
        self._update_track_default_path()
        self._update_track_stat()
        self._refresh_map_track()         # 换字幕即换轨迹: 地图窗口原地同步, 不关闭

    # ---------------- 播放 ----------------
    def request_seek(self, frame):
        """所有跳转(主界面/地图进度条/轨迹点/逐帧)的统一入口。

        记录目标帧, 使 seek 之前已排队但尚未被 GUI 消费的旧帧不再回写
        frame_index / 进度条 / 地图蓝点, 避免「跳了又弹回去」。
        """
        if self.decoder is None or self.frame_count <= 0:
            return
        frame = max(0, min(int(frame), self.frame_count - 1))
        self._pending_seek = frame
        self.decoder.seek(frame)

    def toggle_play(self):
        if self.playing:
            self.pause()
        else:
            self.play()

    def play(self):
        if self.decoder is None:
            QMessageBox.information(self, T('title_info'), T('msg_no_video'))
            return
        # 播放的轨迹尚未加入地图时自动追加(右键移除过的会暂缓, 直到切换视频/显式刷新)
        if self._map_dialog_alive() is not None:
            self._auto_add_current_track()
        # 目标位置已由 request_seek 指定时, 不要用尚未刷新的旧 frame_index 再 seek(0)
        if self._pending_seek is None and self.frame_index >= self.frame_count - 1:
            self.request_seek(0)
        self.playing = True
        self.decoder.set_playing(True)
        self.play_btn.setText(T('btn_pause'))
        self._sync_map_playback()

    def pause(self):
        if self.decoder is not None:
            self.decoder.set_playing(False)
        self.playing = False
        self.play_btn.setText(T('btn_play'))
        self._sync_map_playback()

    def step_frame(self, delta):
        self.pause()
        self.request_seek(self.frame_index + delta)

    def on_slider_pressed(self):
        self.slider_was_playing = self.playing
        self.pause()

    def on_slider_moved(self, pos):
        # 拖动时的实际跳转统一由 valueChanged 处理; 这里不重复 seek,
        # 避免 sliderMoved/valueChanged 各发一次 seek 造成多余解码与抖动。
        pass

    def on_slider_value_changed(self, value):
        """进度条值变化即跳转: 覆盖拖动、点击滑轨、键盘等所有触发方式。

        程序回写进度条时已 blockSignals, 不会反向触发跳转。
        """
        value = int(value)
        if (self.decoder is None or self.frame_count <= 0 or self.frame_index < 0
                or value == self._pending_seek or (self._pending_seek is None
                                                   and value == self.frame_index)):
            return
        self.request_seek(value)

    def on_slider_released(self):
        if self.slider_was_playing:
            self.play()
        self.slider_was_playing = False

    def on_open_failed(self, path):
        QMessageBox.critical(self, T('title_error'), T('msg_decoder_fail', path=path))

    def on_playback_ended(self):
        self.pause()
        self.statusBar().showMessage(T('status_ended'))

    def on_frame_ready(self, idx, rgb, epoch=-1):
        if self.decoder is None:
            return
        # 跳转前已 emit 但还在事件队列里的旧帧: 直接丢弃, 否则会把 UI 拉回旧位置
        if epoch >= 0 and epoch != self.decoder.epoch():
            self.decoder.ack()
            return
        pending = self._pending_seek
        if pending is not None:
            if idx < pending:
                self.decoder.ack()
                return
            self._pending_seek = None
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy()
        self.last_pixmap = QPixmap.fromImage(qimg)
        self.video_label.setPixmap(self.last_pixmap)
        self.frame_index = idx
        self.update_position_ui()
        self._sync_map_position()
        self.decoder.ack()

    def current_time_ms(self):
        if self.fps <= 0:
            return 0
        return self.frame_index / self.fps * 1000.0

    def update_position_ui(self):
        t = self.current_time_ms()
        total = self.frame_count / self.fps * 1000.0
        self.time_label.setText(f'{format_ms(t)} / {format_ms(total)}')
        self.slider.blockSignals(True)
        self.slider.setValue(self.frame_index)
        self.slider.blockSignals(False)
        self.update_name_preview()
        self.update_info()
        self._sync_map_playback()

    def update_info(self):
        t = self.current_time_ms()
        cue = find_cue(self.cues, t)
        if cue is None:
            self.info_label.setText(T('info_none'))
            return
        lat = '—' if cue.lat is None else f'{cue.lat:.6f}'
        lon = '—' if cue.lon is None else f'{cue.lon:.6f}'
        self.info_label.setText(T(
            'info_fmt', t=format_ms(t), idx=self.frame_index, cue=cue.time_text,
            lat=lat, lon=lon, dt=cue.shoot_dt or '—', params=cue.param_text))

    # ---------------- 导出设置联动 ----------------
    def on_fmt_changed(self):
        ext = self.fmt_combo.currentData() or 'jpg'
        key = 'btn_export_no_exif' if self.chk_no_exif.isChecked() else 'btn_export'
        self.export_btn.setText(T(key, ext=ext.upper()))
        self.on_quality_changed()
        self.update_name_preview()

    def on_exif_opts_changed(self):
        # 开关只影响导出内容; 同步刷新按钮文案
        self.on_fmt_changed()

    # ---------------- 解码方式 ----------------
    def on_decode_mode_changed(self):
        mode = self.decode_combo.currentData() or 'auto'
        if mode == self.decode_mode:
            return
        self.decode_mode = mode
        self.settings.setValue('decode_mode', mode)
        name = self.decode_combo.currentText()
        self.statusBar().showMessage(T('decode_mode_changed', name=name))
        if self.video_path:
            self.load_video(self.video_path)   # 立即按新模式重建解码线程

    def on_capture_info(self, info):
        """显示实际生效的后端与硬件加速状态, 不再让用户猜是不是软件解码。"""
        self._capture_info = info
        self._update_hw_label()
        if info.get('fallback'):
            self.statusBar().showMessage(T('decode_fallback'))

    def _update_hw_label(self):
        info = self._capture_info
        if info is None:
            self.hw_label.setText(T('video_idle'))
            return
        hw = info.get('hw', 0)
        name = HW_ACCEL_NAMES.get(hw, str(hw))
        hw_text = (T('decode_hw_label', name=name) if hw > 0
                   else T('decode_sw_label'))
        self.hw_label.setText(T('decode_active',
                                backend=info.get('backend') or 'FFMPEG', hw=hw_text))

    def on_quality_changed(self):
        q = self.quality_slider.value()
        if (self.fmt_combo.currentData() or 'jpg') == 'png':
            comp = int(round((100 - q) / 100.0 * 9))
            self.quality_label.setText(T('quality_lossless', c=comp))
        else:
            self.quality_label.setText(T('quality_jpeg', q=q))

    def update_name_preview(self):
        if not self.video_path:
            self.name_preview.setText(T('name_preview_idle'))
            return
        stem = os.path.splitext(os.path.basename(self.video_path))[0]
        ext = self.fmt_combo.currentData() or 'jpg'
        self.name_preview.setText(output_name(stem, self.current_time_ms(), ext))

    # ---------------- GPS 轨迹导出 (主界面第 3 区块) ----------------
    def _update_track_default_path(self):
        """默认保存位置跟随当前文件; 用户手动改过路径后不再覆盖。"""
        if self._track_path_custom:
            return
        folder = self.out_dir_edit.text().strip()
        if not folder and self.video_path:
            folder = os.path.dirname(os.path.abspath(self.video_path))
        base = self.srt_path or self.video_path
        stem = os.path.splitext(os.path.basename(base))[0] if base else 'track'
        fmt = self.track_fmt_combo.currentData() or 'kml'
        self.track_path_edit.setText(
            os.path.join(folder, stem + '.' + fmt) if folder else stem + '.' + fmt)

    def _update_track_stat(self):
        pts = collect_points(self.cues, self.ns_combo.currentData() or 'N',
                             self.ew_combo.currentData() or 'E')
        if not self.cues:
            self.track_stat_label.setText(T('track_no_srt'))
            return
        bits = [T('track_stat', a=len(self.cues), b=len(pts)),
                T('track_range', s=format_tc(self.cues[0].start),
                  e=format_tc(self.cues[-1].end)),
                T('track_time_abs') if any(p['time'] for p in pts)
                else T('track_time_rel')]
        self.track_stat_label.setText('  ·  '.join(bits))

    def _on_track_path_edited(self, _text):
        self._track_path_custom = True

    def on_track_fmt_changed(self):
        self.settings.setValue('track_fmt', self.track_fmt_combo.currentData())
        self._update_track_default_path()

    def _on_track_mode_changed(self):
        self.settings.setValue('track_mode', self.track_mode_combo.currentData())

    def choose_track_path(self):
        path, _ = QFileDialog.getSaveFileName(
            self, T('dlg_track_title'), self.track_path_edit.text(),
            T('track_filter'))
        if path:
            self._track_path_custom = True
            self.track_path_edit.setText(path)

    def export_track(self):
        """导出 GPS 轨迹: 单素材走原逻辑, 多选素材按「合并/分别」批量导出。"""
        paths = self._selected_video_paths()
        if len(paths) >= 2:
            self._export_track_batch(paths)
        else:
            self._export_track_single()

    def _export_track_path(self, fmt):
        """取导出路径并确保扩展名与当前格式一致。"""
        path = self.track_path_edit.text().strip()
        if not path:
            self._track_path_custom = False
            self._update_track_default_path()
            path = self.track_path_edit.text().strip()
        stem, ext = os.path.splitext(path)
        if ext.lower() != '.' + fmt:
            path = (stem or path) + '.' + fmt
            self.track_path_edit.setText(path)
        return path

    def _export_track_batch(self, paths):
        segs = self._track_segments(paths)
        if not segs:
            QMessageBox.information(self, T('title_info'), T('track_no_points'))
            return
        fmt = self.track_fmt_combo.currentData() or 'kml'
        path = self._export_track_path(fmt)
        segments = [(s['name'], s['points']) for s in segs]
        try:
            if self.track_mode_combo.currentData() == 'separate':
                folder = os.path.dirname(os.path.abspath(path)) or os.getcwd()
                total = 0
                for nm, pts in segments:
                    total += write_track(os.path.join(folder, nm + '.' + fmt), pts, nm, fmt)
                msg = T('track_sep_ok', n=len(segments), p=total, d=folder)
            else:
                name = os.path.splitext(os.path.basename(path))[0] or 'DJI Flight Tracks'
                total = write_tracks(path, segments, name, fmt)
                msg = T('track_merge_ok', n=len(segments), p=total, path=path)
        except Exception as e:
            QMessageBox.critical(self, T('title_error'), T('track_fail', e=e))
            return
        self.track_result_label.setText(msg)
        self.statusBar().showMessage(msg)

    def _export_track_single(self):
        """从当前 SRT 的经纬度 + 时间码生成 KML / GPX (菜单与区块按钮共用)。"""
        if not self.cues:
            QMessageBox.information(self, T('title_info'), T('track_no_srt'))
            return
        ns = self.ns_combo.currentData() or 'N'
        ew = self.ew_combo.currentData() or 'E'
        pts = collect_points(self.cues, ns, ew)
        if not pts:
            QMessageBox.information(self, T('title_info'), T('track_no_points'))
            return
        fmt = self.track_fmt_combo.currentData() or 'kml'
        path = self._export_track_path(fmt)
        base = self.srt_path or self.video_path
        name = os.path.splitext(os.path.basename(base))[0] if base else 'DJI Flight Track'
        try:
            n = write_track(path, pts, name, fmt)
        except Exception as e:
            QMessageBox.critical(self, T('title_error'), T('track_fail', e=e))
            return
        msg = T('track_ok', n=n, path=path)
        self.track_result_label.setText(msg)
        self.statusBar().showMessage(msg)

    # ---------------- 轨迹地图 <-> 播放器 双向联动 ----------------
    def _close_map_dialog(self):
        dlg, self._map_dlg = self._map_dlg, None
        if dlg is not None:
            try:
                dlg.close()
            except RuntimeError:
                pass

    def _on_map_closed(self, dlg):
        try:
            self.settings.setValue('map_base', dlg.base_kind)
        except RuntimeError:
            pass
        if self._map_dlg is dlg:
            self._map_dlg = None
            self._map_tracks = []
            self._map_follow_video = True
            self._map_removed.clear()
            self._refresh_map_highlight()

    def _map_dialog_alive(self):
        """返回仍可用的地图窗口; 底层对象已销毁时清空引用并返回 None。"""
        dlg = self._map_dlg
        if dlg is None:
            return None
        try:
            dlg.isVisible()
            return dlg
        except RuntimeError:
            self._map_dlg = None
            return None

    def _map_points_now(self):
        if not self.cues:
            return []
        ns = self.ns_combo.currentData() or 'N'
        ew = self.ew_combo.currentData() or 'E'
        return collect_points(self.cues, ns, ew)

    def _current_track_name(self):
        src = self.srt_path or self.video_path
        return os.path.splitext(os.path.basename(src))[0] if src else ''

    def _selected_video_paths(self):
        """列表中选中的视频(可多选); 无选中时退回当前项/当前视频。"""
        sel = self.file_list.selectedItems()
        if sel:
            return [it.data(Qt.UserRole) for it in sel if it.data(Qt.UserRole)]
        cur = self.file_list.currentItem()
        if cur is not None and cur.data(Qt.UserRole):
            return [cur.data(Qt.UserRole)]
        return [self.video_path] if self.video_path else []

    def _track_segments(self, paths, progress=None, issues=None):
        """读取多个视频各自同名 SRT 的轨迹: [{'name','points','video','srt'}]。

        progress(index, total, name): 开始处理第 index 条时回调(用于进度提示框).
        issues: 可选列表, 逐条收集未能加载轨迹的文件与原因 {'name','path','reason'}:
          no_srt(未找到同名 SRT) / srt_unreadable(SRT 读取失败) /
          bad_gps(GPS 位置异常, 如经纬度为 0 或越界) / no_gps(SRT 无 GPS 坐标).
        """
        ns = self.ns_combo.currentData() or 'N'
        ew = self.ew_combo.currentData() or 'E'
        out = []
        total = len(paths)
        for i, p in enumerate(paths):
            if progress is not None:
                progress(i, total, os.path.splitext(os.path.basename(p))[0])
            srt = self.find_same_name_srt(p)
            if not srt:
                if issues is not None:
                    issues.append({'name': os.path.basename(p), 'path': p,
                                   'reason': 'no_srt'})
                continue
            try:
                cues = parse_srt(srt)
            except Exception:
                if issues is not None:
                    issues.append({'name': os.path.basename(p), 'path': p,
                                   'reason': 'srt_unreadable'})
                continue
            pts = collect_points(cues, ns, ew)
            if not pts:
                if issues is not None:
                    reason = ('bad_gps' if any(getattr(c, 'bad_gps', False)
                                               for c in cues) else 'no_gps')
                    issues.append({'name': os.path.basename(p), 'path': p,
                                   'reason': reason})
                continue
            out.append({'name': os.path.splitext(os.path.basename(srt))[0],
                        'points': pts, 'video': p, 'srt': srt})
        if progress is not None:
            progress(total, total, '')
        return out

    def _active_track_index(self, default=0):
        """多轨迹集合里与当前视频对应的索引; 未命中时返回地图当前的激活项。"""
        cur = os.path.normcase(os.path.abspath(self.video_path)) if self.video_path else ''
        for i, t in enumerate(self._map_tracks):
            if cur and os.path.normcase(os.path.abspath(t['video'])) == cur:
                return i
        return default

    @staticmethod
    def _map_video_key(path):
        return os.path.normcase(os.path.abspath(path)) if path else ''

    def _map_track_matches_video(self, dlg=None):
        """当前视频是否就是地图激活轨迹对应的视频(决定要不要显示蓝点)。"""
        cur = self._map_video_key(self.video_path)
        if not cur or not self._map_tracks:
            return False
        dlg = dlg if dlg is not None else self._map_dialog_alive()
        idx = dlg.current_track_index() if dlg is not None else 0
        if not (0 <= idx < len(self._map_tracks)):
            return False
        return self._map_video_key(self._map_tracks[idx].get('video')) == cur

    def _sync_map_position(self):
        """每显示一帧就把当前位置同步到地图窗口的蓝点; 视频与激活轨迹不符时清掉蓝点。"""
        dlg = self._map_dialog_alive()
        if dlg is None:
            return
        try:
            if not dlg.isVisible():
                return
            if (self.decoder is not None and self.frame_index >= 0
                    and self._map_track_matches_video(dlg)):
                dlg.set_position(self.current_time_ms())
            else:
                dlg.set_position(None)
        except RuntimeError:
            self._map_dlg = None

    def _auto_add_current_track(self, dlg=None):
        """自动追加: 播放尚未加入地图的轨迹时, 把该轨迹加到地图轨迹列表末尾。

        只追加、不替换、不删已有轨迹; 不改动当前视频与播放状态。右键移除过的
        视频会暂缓自动追加(_map_removed), 直到用户切换视频/显式刷新/重新拖入。
        """
        dlg = dlg if dlg is not None else self._map_dialog_alive()
        if dlg is None:
            return False
        cur = self._map_video_key(self.video_path)
        if not cur or cur in self._map_removed or self._active_track_index(-1) >= 0:
            return False
        pts = self._map_points_now() if self.cues else []
        if not pts:
            return False
        self._map_tracks.append({'name': self._current_track_name(), 'points': pts,
                                 'video': self.video_path, 'srt': self.srt_path})
        self._map_follow_video = len(self._map_tracks) >= 2
        try:
            dlg.sync_tracks(self._map_tracks, len(self._map_tracks) - 1)
        except RuntimeError:
            self._map_dlg = None
            return False
        self._refresh_map_highlight()
        self._sync_map_playback()
        self._sync_map_position()
        self.statusBar().showMessage(T('map_auto_added', n=len(self._map_tracks)))
        return True

    def _refresh_map_track(self):
        """切换视频/字幕时同步地图窗口(不关窗)。

        内容同步政策(唯一数据源 = _map_tracks, 与地图窗口 _tracks 一致):
          1. 首次打开 / 再次点「在地图中查看轨迹」: 按素材列表当前选择**替换**内容;
          2. 切换视频/字幕时: 当前视频已在列表中就用最新 SRT 更新该条并设为激活;
             不在列表中则**自动追加**到末尾(见 _auto_add_current_track), 绝不替换
             或清空已有轨迹; 无 GPS 数据的视频保持列表内容不变;
          3. 右键移除 / 从素材列表拖入: 显式的内容变更, 同样走 sync_tracks。
        刷新期间下拉框与列表信号均被屏蔽, 杜绝「刷新 -> trackSelected ->
        load_video -> 再刷新」的选择/刷新回环。
        """
        dlg = self._map_dialog_alive()
        if dlg is None:
            return
        keep = getattr(self, '_map_keep_view', False)
        try:
            idx = self._active_track_index(-1)
            if idx >= 0:
                pts = self._map_points_now() if self.cues else []
                old = self._map_tracks[idx]
                if pts and (pts != old['points'] or self.srt_path != old.get('srt')):
                    self._map_tracks[idx] = {'name': self._current_track_name(),
                                              'points': pts, 'video': self.video_path,
                                              'srt': self.srt_path}
                    if keep:
                        dlg.sync_tracks(self._map_tracks, idx, refit=False)
                    else:
                        dlg.sync_tracks(self._map_tracks, idx)
                else:
                    if keep:
                        dlg.set_active_track(idx, refit=False)
                    else:
                        dlg.set_active_track(idx)
            else:
                self._auto_add_current_track(dlg)
        except RuntimeError:
            self._map_dlg = None
            return
        self._refresh_map_highlight()
        self._sync_map_playback()
        self._sync_map_position()

    def _on_map_tracks_removed(self, rows):
        """地图轨迹列表右键移除: 从集合中删掉对应项并原地同步窗口。"""
        dlg = self._map_dialog_alive()
        if dlg is None or not self._map_tracks:
            return
        rows = sorted({int(r) for r in (rows or [])
                       if 0 <= int(r) < len(self._map_tracks)})
        if not rows:
            return
        removed = {self._map_video_key(self._map_tracks[r].get('video'))
                   for r in rows}
        removed.discard('')
        self._map_removed.update(removed)
        keep = [t for i, t in enumerate(self._map_tracks) if i not in set(rows)]
        self._map_tracks = keep
        self._map_follow_video = len(keep) >= 2
        active = self._map_active_for(keep) if keep else 0
        try:
            dlg.sync_tracks(keep, active)
        except RuntimeError:
            self._map_dlg = None
            return
        self._refresh_map_highlight()
        self._sync_map_playback()
        self._sync_map_position()
        self.statusBar().showMessage(T('map_tracks_removed', n=len(rows), m=len(keep)))

    def _on_map_tracks_dropped(self, paths):
        """从素材列表拖到地图轨迹列表: 读各视频同名 SRT, 追加未加入过的轨迹。"""
        dlg = self._map_dialog_alive()
        if dlg is None:
            return
        existing = {self._map_video_key(t.get('video')) for t in self._map_tracks}
        issues = []
        all_segs = self._track_segments(paths, issues=issues)
        segs = [s for s in all_segs
                if self._map_video_key(s.get('video')) not in existing]
        if not segs:
            if issues:
                self._report_track_load_issues(issues, 0)
            else:
                QMessageBox.information(self, T('title_info'), T('map_drop_no_track'))
            return
        self._map_tracks = self._map_tracks + segs
        self._map_follow_video = len(self._map_tracks) >= 2
        self._map_removed.difference_update(
            {self._map_video_key(s.get('video')) for s in segs})
        active = self._map_active_for(self._map_tracks)
        try:
            dlg.sync_tracks(self._map_tracks, active)
        except RuntimeError:
            self._map_dlg = None
            return
        self._refresh_map_highlight()
        self._sync_map_playback()
        self._sync_map_position()
        self.statusBar().showMessage(
            T('map_drop_added', n=len(segs), m=len(self._map_tracks)))
        self._report_track_load_issues(issues, len(segs))

    def _map_track_candidates(self, progress=None, issues=None):
        """按素材列表当前选择求取地图轨迹集合; 返回 (tracks, err_key)。

        选中的素材(可多选) -> 各自同名 SRT 的轨迹; 列表没有选中项时才退回当前视频
        已加载的字幕。这是唯一的内容求取入口, 首次打开与已打开时的刷新共用,
        保证「素材列表选择 -> 地图轨迹列表 -> _map_tracks -> 列表高亮」始终一致。
        progress: 可选进度回调(见 _track_segments), 多选加载时驱动进度提示框.
        issues: 可选列表, 收集未能加载轨迹的文件与原因(加载完成后弹窗告知用户).
        """
        sels = self._selected_video_paths()
        if sels:
            tracks = self._track_segments(sels, progress, issues)
            if not tracks:
                return None, 'track_no_points'
            return tracks, ''
        if not self.cues:
            if issues is not None and self.video_path:
                issues.append({'name': os.path.basename(self.video_path),
                               'path': self.video_path, 'reason': 'no_srt'})
            return None, 'track_no_srt'
        pts = self._map_points_now()
        if not pts:
            if issues is not None and self.video_path:
                reason = ('bad_gps' if any(getattr(c, 'bad_gps', False)
                                           for c in self.cues) else 'no_gps')
                issues.append({'name': os.path.basename(self.video_path),
                               'path': self.video_path, 'reason': reason})
            return None, 'track_no_points'
        return [{'name': self._current_track_name(), 'points': pts,
                 'video': self.video_path, 'srt': self.srt_path}], ''

    # ---------------- 多轨迹加载进度提示 ----------------
    def _track_loading_begin(self, total):
        """多选(>=2)素材加载地图轨迹时显示带进度条的提示框; 单条无需提示。"""
        if total < 2:
            return None
        try:
            prog = TrackLoadDialog(total, self)
            prog.show_loading()
            return prog
        except Exception:
            return None

    @staticmethod
    def _track_loading_callback(prog):
        if prog is None:
            return None

        def cb(index, total, name=''):
            if index < total:
                prog.set_progress(
                    index, T('map_loading_tracks', i=min(index + 1, total),
                             n=total, name=name or ''))
        return cb

    @staticmethod
    def _track_loading_build(prog):
        if prog is not None:
            try:
                prog.set_progress(prog.total + 1, T('map_loading_build'))
            except RuntimeError:
                pass

    @staticmethod
    def _track_loading_finish(prog):
        if prog is not None:
            try:
                prog.finish()
            except RuntimeError:
                pass

    def _report_track_load_issues(self, issues, loaded):
        """加载完成后弹出结果提示: 列出未能加载轨迹的文件及原因(无异常时不打扰)。"""
        if not issues:
            return
        lines = []
        for it in issues:
            reason_key = 'track_issue_' + str(it.get('reason') or 'no_points')
            reason = T(reason_key)
            if reason == reason_key:
                reason = T('track_issue_no_points')
            lines.append(T('track_issue_line', name=it.get('name') or '', reason=reason))
        text = (T('track_load_result', ok=int(loaded), fail=len(issues))
                + '\n' + '\n'.join(lines))
        QMessageBox.information(self, T('title_track_load'), text)

    def _map_active_for(self, tracks):
        """新内容里的激活项: 优先与当前视频对应的一条, 否则第 0 条(不改视频)。"""
        cur = os.path.normcase(os.path.abspath(self.video_path)) if self.video_path else ''
        for i, t in enumerate(tracks):
            if cur and os.path.normcase(os.path.abspath(t.get('video') or '')) == cur:
                return i
        return 0

    def _refresh_map_content(self, dlg):
        """地图窗口已打开时再次点「在地图中查看轨迹」: 原地按当前选择刷新内容。

        这是多选集合唯一的内容变更入口。刷新期间屏蔽地图里下拉框/列表的信号,
        因此不会误发 trackSelected 造成「刷新 -> 选中 -> load_video -> 再刷新」回环;
        也不改变主窗口当前视频与播放状态, 只同步地图内容/激活项/高亮/进度/蓝点。
        多选加载时显示进度提示框并逐条刷新事件循环, 避免界面假死。
        """
        if getattr(self, '_map_loading', False):
            return
        self._map_loading = True
        sels = self._selected_video_paths()
        issues = []
        prog = self._track_loading_begin(len(sels))
        try:
            tracks, err = self._map_track_candidates(
                self._track_loading_callback(prog), issues)
            if tracks is None:
                self._track_loading_finish(prog)
                prog = None
                try:
                    dlg.raise_()
                    dlg.activateWindow()
                except RuntimeError:
                    return
                # 新选择没有可用轨迹时保留原地图内容, 不把已有轨迹清空
                if issues:
                    self._report_track_load_issues(issues, 0)
                else:
                    QMessageBox.information(self, T('title_info'), T(err))
                return
            self._track_loading_build(prog)
            try:
                dlg.raise_()
                dlg.activateWindow()
            except RuntimeError:
                return
            self._map_tracks = tracks
            self._map_follow_video = len(sels) < 2
            self._map_removed.clear()      # 显式同步后恢复所有素材的自动追加资格
            active = self._map_active_for(tracks)
            try:
                dlg.sync_tracks(tracks, active)
            except RuntimeError:
                self._map_dlg = None
                return
            self._track_loading_finish(prog)
            prog = None
            try:
                dlg.raise_()
                dlg.activateWindow()
            except RuntimeError:
                pass
            self._refresh_map_highlight()
            self._sync_map_playback()
            self._sync_map_position()      # sync_tracks 已清掉旧蓝点, 这里按当前帧重新标注
            self.statusBar().showMessage(T('map_synced', n=len(tracks)))
            self._report_track_load_issues(issues, len(tracks))
        finally:
            self._map_loading = False
            self._track_loading_finish(prog)

    def _sync_map_playback(self):
        """把播放/暂停状态、帧进度同步到地图窗口的播放控制条。"""
        dlg = self._map_dialog_alive()
        if dlg is None or not dlg.isVisible():
            return
        total = (self.frame_count / self.fps * 1000.0
                 if (self.fps > 0 and self.frame_count > 0) else 0.0)
        ms = self.current_time_ms() if self.frame_index >= 0 else 0.0
        try:
            dlg.set_playback(self.frame_index, self.frame_count, self.playing, ms, total)
        except RuntimeError:
            self._map_dlg = None

    def _on_map_scrub_started(self):
        self._map_scrub_was_playing = self.playing
        self.pause()

    def _on_map_scrub_moved(self, frame):
        self.request_seek(int(frame))

    def _on_map_scrub_ended(self):
        if self._map_scrub_was_playing:
            self.play()
        self._map_scrub_was_playing = False

    def _on_map_frame_seek(self, frame):
        """地图窗口进度条直接跳转(点击滑轨/键盘): 视频跳到对应帧, 保持播放状态。"""
        self.request_seek(frame)

    def seek_to_time(self, ms):
        """地图上点击轨迹点位 -> 视频跳到对应帧(保持原来的播放/暂停状态)。"""
        if self.decoder is None or self.fps <= 0 or self.frame_count <= 0:
            self.statusBar().showMessage(T('msg_no_video'))
            return
        frame = int(round(ms / 1000.0 * self.fps))
        self.request_seek(frame)

    def open_track_map(self):
        """用当前 SRT(或多选素材的多条 SRT)的 GPS 坐标在内置地图窗口里显示轨迹。

        窗口为非模态: 打开后主界面仍可播放视频, 地图上的蓝点会实时跟随当前位置;
        地图窗口自带播放控制并与主界面联动; 点击轨迹上的点可让视频跳到对应帧;
        多选素材时同时显示多条轨迹, 从下拉框/底部列表/点击彩色轨迹选中某一条时
        主界面切换到对应视频, 但保持原有的播放/暂停状态(不自动播放);
        窗口默认放在主界面旁边(不遮挡), 主界面全屏时放在尽量不遮挡播放画面的位置。
        窗口已打开时再次点击 = 按素材列表当前选择原地刷新地图内容, 不重建窗口。
        """
        dlg = self._map_dialog_alive()
        if dlg is not None:
            self._refresh_map_content(dlg)
            return
        if getattr(self, '_map_loading', False):
            return
        sels = self._selected_video_paths()
        issues = []
        self._map_loading = True
        prog = self._track_loading_begin(len(sels))
        try:
            tracks, err = self._map_track_candidates(
                self._track_loading_callback(prog), issues)
            if tracks is None:
                self._track_loading_finish(prog)
                prog = None
                if issues:
                    self._report_track_load_issues(issues, 0)
                else:
                    QMessageBox.information(self, T('title_info'), T(err))
                return
            self._track_loading_build(prog)
            active = self._map_active_for(tracks)
            dlg = self._new_map_dialog(tracks, active)
            self._map_dlg = dlg
            self._map_tracks = tracks
            self._map_follow_video = len(sels) < 2
            self._map_removed.clear()
            self._track_loading_finish(prog)
            prog = None
            dlg.show()
            self._place_map_dialog(dlg)
            dlg.raise_()
            dlg.activateWindow()
            self._refresh_map_highlight()
            self._sync_map_playback()
            if self.decoder is not None and self.frame_index >= 0:
                dlg.set_position(self.current_time_ms())
            else:
                dlg.set_position(None)
            if getattr(self, '_video_fullscreen', False):
                # 全屏播放期间手动打开地图: 同样进入极简模式并适配当前轨迹
                self._apply_fullscreen_mini(dlg)
            self._report_track_load_issues(issues, len(tracks))
        finally:
            self._map_loading = False
            self._track_loading_finish(prog)

    def _on_map_track_selected(self, idx):
        """地图窗口选中另一条轨迹: 主界面切到该轨迹的视频, 但不自动播放。

        选中轨迹只是切换激活轨迹/对应视频, 保持地图当前缩放级别与中心不缩放.
        """
        idx = int(idx)
        if not (0 <= idx < len(self._map_tracks)):
            return
        path = self._map_tracks[idx]['video']
        if not path or not os.path.isfile(path):
            return
        cur = os.path.normcase(os.path.abspath(self.video_path)) if self.video_path else ''
        self._map_keep_view = True
        try:
            if os.path.normcase(os.path.abspath(path)) != cur:
                self.load_video(path)
            dlg = self._map_dialog_alive()
            if dlg is not None and dlg.current_track_index() != idx:
                dlg.set_active_track(idx, refit=False)
        finally:
            self._map_keep_view = False
        self._sync_map_playback()
        self._sync_map_position()


    # ---------------- 导出 ----------------
    def get_full_frame(self, idx):
        """导出专用: 用独立 cap 重新读取该帧的原始分辨率画面。"""
        # 导出读原始分辨率帧, 固定用软件解码保证像素稳定、可重复
        cap, _ = open_capture(self.video_path, 'cpu')
        if not cap.isOpened():
            cap.release()
            return None
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        cap.release()
        return frame if ok else None

    def export_frame(self):
        if self.frame_index < 0 or not self.video_path:
            QMessageBox.information(self, T('title_info'), T('msg_export_first'))
            return
        out_dir = self.out_dir_edit.text().strip()
        if not out_dir:
            QMessageBox.warning(self, T('title_warning'), T('msg_set_out_dir'))
            return
        try:
            os.makedirs(out_dir, exist_ok=True)
        except OSError as e:
            QMessageBox.critical(self, T('title_error'), T('msg_dir_fail', e=e))
            return

        t = self.current_time_ms()
        cue = find_cue(self.cues, t)
        ns = self.ns_combo.currentData() or 'N'
        ew = self.ew_combo.currentData() or 'E'
        ext = self.fmt_combo.currentData() or 'jpg'
        quality = self.quality_slider.value()
        copyright = self.copyright_edit.text().strip()
        no_exif = self.chk_no_exif.isChecked()      # 不写入EXIF信息: 全部拍摄参数/GPS/版权都不写
        no_gps = self.chk_no_gps.isChecked()        # 不写入位置信息: 只去掉经纬度
        has_gps = (not no_exif and not no_gps and cue is not None
                   and cue.lat is not None and cue.lon is not None)
        has_meta = (not no_exif and cue is not None
                    and (cue.shoot_dt or cue.iso is not None))

        if not has_gps and not has_meta and not no_exif and not no_gps:
            ret = QMessageBox.question(
                self, T('title_no_srt_info'), T('msg_no_srt_info', ext=ext.upper()),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ret != QMessageBox.Yes:
                return

        frame = self.get_full_frame(self.frame_index)
        if frame is None:
            QMessageBox.critical(self, T('title_error'), T('msg_full_frame_fail'))
            return

        stem = os.path.splitext(os.path.basename(self.video_path))[0] or 'frame'
        filename = output_name(stem, t, ext)
        out_path = os.path.join(out_dir, filename)

        try:
            imwrite_unicode(out_path, frame, ext, quality)
            write_cue = replace(cue, lat=None, lon=None) if no_gps and cue else cue
            if not no_exif and (has_gps or has_meta or copyright):
                write_exif(out_path, write_cue, ns, ew, ext, copyright)
        except Exception as e:
            QMessageBox.critical(self, T('title_error'), T('msg_export_fail', e=e))
            return
        finally:
            self._save_settings()

        bits = []
        if has_gps:
            bits.append(T('bits_gps', lat=f'{abs(cue.lat):.6f}', ns=ns,
                          lon=f'{abs(cue.lon):.6f}', ew=ew))
        if not no_exif and cue is not None and cue.shoot_dt:
            bits.append(T('bits_shot', dt=cue.shoot_dt))
        if not no_exif and cue is not None and cue.param_text:
            bits.append(cue.param_text)
        if not no_exif and copyright:
            bits.append(T('copy_label', c=copyright))
        if no_exif:
            bits.append(T('bits_no_exif'))
        elif no_gps:
            bits.append(T('bits_no_gps'))
        msg = T('status_exported', path=out_path, ext=ext.upper(), q=quality,
                bits='  ·  '.join(bits) if bits else T('no_exif_info'))
        self.statusBar().showMessage(msg)
        self.info_label.setText(msg)


def create_app():
    # Qt6 默认启用高 DPI 缩放与高分屏 pixmap, 无需 Qt5 的 AA_EnableHighDpiPixmaps
    app = QApplication(sys.argv)
    # Qt6 样式在 menubar action 带图标时会丢掉文字, 用代理样式补画;
    # 交给 QApplication 持有, 避免局部 setStyle 的所有权/析构顺序问题
    app.setStyle(MenuBarIconTextStyle())
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setWindowIcon(app_icon())
    win = MainWindow()
    win.show()
    return app, win


def main():
    app, _ = create_app()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
