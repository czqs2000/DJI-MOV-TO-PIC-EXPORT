# -*- coding: utf-8 -*-
"""GPS 轨迹地图窗口: 纯 Qt 自绘瓦片地图(不依赖 QtWebEngine / 浏览器 / 第三方库)。

实现要点:
  * Web 墨卡托投影 + 256px 瓦片, QPainter 直接绘制, 支持高德地图 / 高德卫星图 /
    OSM 地图 / OSM 卫星图
  * 瓦片通过 QNetworkAccessManager 异步下载(内存 LRU + 磁盘缓存); 高德/Esri/OSM 均无需 Key,
    OSM 瓦片按官方使用政策发送应用专属 User-Agent 并遵守缓存头
  * 轨迹位于中国境内 -> 高德瓦片(街道/卫星), 轨迹点做 WGS84->GCJ-02 纠偏
    轨迹位于境外     -> Esri 瓦片(街道/卫星), 直接使用 WGS84
  * 手动选择 OSM 地图 / OSM 卫星图: OSM 标准瓦片直接使用 WGS84(不纠偏);
    OSM 本身不提供卫星影像, OSM 卫星图使用 Esri World Imagery 影像
  * 高德卫星瓦片连续失败时自动回退 Esri 影像; 高缩放级别山区街道图返回空白瓦片时,
    用上一级瓦片放大覆盖并提示切换到卫星图
  * 鼠标: 滚轮缩放(以光标为锚点)、拖动平移、双击放大、点击轨迹查看点位信息,
    另有 "+ / -" 按钮与「适配轨迹」; 键盘 +/-/方向键/Home 同样可用
  * 与播放器双向联动: 播放时蓝点实时标注当前位置(按时间在相邻点间插值, 可跟随),
    点击轨迹上的点发出 seekRequested, 由主窗口把视频跳到对应帧;
    右上角同步显示当前点位、时间码与海拔(海拔同样按时间插值)
  * 窗口自带播放/暂停、上一帧/下一帧、进度条, 与主界面播放控制双向联动;
    主界面切换视频/字幕时原地切换到对应轨迹, 不关闭地图窗口
"""
import math
import os
from collections import OrderedDict

from PySide6.QtCore import (Qt, QPoint, QPointF, QRect, QRectF, QSize,
                            QStandardPaths, QTimer, QUrl, Signal)
from PySide6.QtGui import (QBrush, QColor, QCursor, QFont, QFontMetrics, QIcon,
                           QImage, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF, QShortcut, QKeySequence)
from PySide6.QtNetwork import (QNetworkAccessManager, QNetworkDiskCache,
                               QNetworkReply, QNetworkRequest)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox,
                               QDialog, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMenu,
                               QPushButton, QSizePolicy, QSlider, QVBoxLayout,
                               QWidget)

from i18n import T

# 素材列表 -> 地图轨迹列表拖拽用的自定义 MIME(载荷为 UTF-8 的视频路径, 以 \n 分隔)。
# 用自定义类型而不是 Qt 内部模型 MIME, 避免跨窗口拖拽时误触发列表内部移动。
MIME_MAP_TRACKS = 'application/x-dji-mov-to-pic-map-tracks'

# 底图模式: 'map' 高德地图 / 'sat' 高德卫星图 / 'osm' OSM 地图 / 'osm_sat' OSM 卫星图
BASE_MODES = ('map', 'sat', 'osm', 'osm_sat')

# OpenStreetMap 瓦片使用政策要求发送能明确标识本应用的 User-Agent(不得伪装浏览器)。
OSM_USER_AGENT = (b'DJI-MOV-TO-PIC-EXPORT/4.20 '
                  b'(+https://github.com/czqs2000/DJI-MOV-TO-PIC-EXPORT)')
DEFAULT_USER_AGENT = b'Mozilla/5.0 DJI-MOV-TO-PIC-EXPORT'


def tile_user_agent(provider):
    """按瓦片源返回请求 User-Agent(OSM 需应用专属标识)。"""
    return OSM_USER_AGENT if provider == 'osm' else DEFAULT_USER_AGENT


class TrackListWidget(QListWidget):
    """地图窗口底部的轨迹列表: 可多选、右键移除、接受素材列表拖入的视频。"""
    pathsDropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setDefaultDropAction(Qt.CopyAction)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)

    def _accept(self, event):
        md = event.mimeData()
        if md is not None and md.hasFormat(MIME_MAP_TRACKS):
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
        md = event.mimeData()
        if md is None or not md.hasFormat(MIME_MAP_TRACKS):
            event.ignore()
            return
        raw = bytes(md.data(MIME_MAP_TRACKS)).decode('utf-8', 'ignore')
        paths = [p for p in raw.split('\n') if p]
        if paths:
            self.pathsDropped.emit(paths)
        event.setDropAction(Qt.CopyAction)
        event.accept()

try:
    from shiboken6 import isValid as _is_valid
except Exception:                                     # pragma: no cover
    def _is_valid(obj):
        return True


# ---------------------------------------------------------------------------
# 数据整理
# ---------------------------------------------------------------------------
def _haversine(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def track_distance(points):
    """轨迹总长(米), points 为 collect_points 的返回结构。"""
    total = 0.0
    for a, b in zip(points, points[1:]):
        total += _haversine(a['lat'], a['lon'], b['lat'], b['lon'])
    return total


def format_distance(meters):
    if meters < 1000:
        return f'{meters:.0f} m'
    return f'{meters / 1000:.2f} km'


def parse_tc_ms(tc):
    """'HH:MM:SS.mmm' -> 毫秒; 无效返回 None。"""
    try:
        hms, _, ms = str(tc).strip().partition('.')
        h, m, s = hms.split(':')
        return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int((ms or '0').ljust(3, '0')[:3])
    except (ValueError, AttributeError):
        return None


def format_tc_ms(ms):
    ms = max(0, int(round(float(ms))))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f'{h:02d}:{m:02d}:{s:02d}.{milli:03d}'


def lean_points(points, max_points=4000):
    """抽稀(点数过多时等间隔采样并保留首尾)并压缩为 [lat, lon, ele, tc]。"""
    n = len(points)
    if n > max_points:
        step = (n - 1) / float(max_points - 1)
        idx = sorted({int(round(i * step)) for i in range(max_points)})
        src = [points[i] for i in idx]
    else:
        src = points
    out = []
    for p in src:
        ele = p.get('ele')
        try:
            ele = round(float(ele), 1)
        except (TypeError, ValueError):
            ele = None
        out.append([round(float(p['lat']), 6), round(float(p['lon']), 6),
                    ele, p.get('tc') or ''])
    return out


# ---------------------------------------------------------------------------
# 坐标工具: WGS84 -> GCJ-02, 墨卡托投影
# ---------------------------------------------------------------------------
_GCJ_A = 6378245.0
_GCJ_EE = 0.00669342162296594323


def out_of_china(lat, lon):
    return lon < 72.004 or lon > 137.8347 or lat < 0.8293 or lat > 55.8271


def _gcj_dlat(x, y):
    pi = math.pi
    r = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    r += (20.0 * math.sin(6.0 * x * pi) + 20.0 * math.sin(2.0 * x * pi)) * 2.0 / 3.0
    r += (20.0 * math.sin(y * pi) + 40.0 * math.sin(y / 3.0 * pi)) * 2.0 / 3.0
    r += (160.0 * math.sin(y / 12.0 * pi) + 320.0 * math.sin(y * pi / 30.0)) * 2.0 / 3.0
    return r


def _gcj_dlon(x, y):
    pi = math.pi
    r = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    r += (20.0 * math.sin(6.0 * x * pi) + 20.0 * math.sin(2.0 * x * pi)) * 2.0 / 3.0
    r += (20.0 * math.sin(x * pi) + 40.0 * math.sin(x / 3.0 * pi)) * 2.0 / 3.0
    r += (150.0 * math.sin(x / 12.0 * pi) + 300.0 * math.sin(x / 30.0 * pi)) * 2.0 / 3.0
    return r


def wgs2gcj(lat, lon):
    """WGS84 -> GCJ-02(高德底图坐标系); 境外原样返回。"""
    if out_of_china(lat, lon):
        return lat, lon
    dlat = _gcj_dlat(lon - 105.0, lat - 35.0)
    dlon = _gcj_dlon(lon - 105.0, lat - 35.0)
    rad_lat = lat / 180.0 * math.pi
    magic = math.sin(rad_lat)
    magic = 1 - _GCJ_EE * magic * magic
    sq = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_GCJ_A * (1 - _GCJ_EE)) / (magic * sq) * math.pi)
    dlon = (dlon * 180.0) / (_GCJ_A / sq * math.cos(rad_lat) * math.pi)
    return lat + dlat, lon + dlon


TILE = 256
MIN_ZOOM = 3
MAX_ZOOM = 18          # 高德瓦片最高 18 级
FIT_MAX_ZOOM = 17
MAX_LAT = 85.05112878


def lon_to_world(lon, zoom):
    """经度 -> 世界像素 X(该缩放级别下全球宽 TILE * 2^zoom)。"""
    return (lon + 180.0) / 360.0 * TILE * (1 << zoom)


def lat_to_world(lat, zoom):
    lat = max(-MAX_LAT, min(MAX_LAT, lat))
    s = math.sin(math.radians(lat))
    y = 0.5 - math.log((1 + s) / (1 - s)) / (4.0 * math.pi)
    return y * TILE * (1 << zoom)


def world_to_lon(x, zoom):
    return x / (TILE * (1 << zoom)) * 360.0 - 180.0


def world_to_lat(y, zoom):
    n = math.pi - 2.0 * math.pi * y / (TILE * (1 << zoom))
    return math.degrees(math.atan(math.sinh(n)))


def wrap_lon(lon):
    while lon > 180.0:
        lon -= 360.0
    while lon < -180.0:
        lon += 360.0
    return lon


def tile_url(provider, kind, z, x, y):
    """瓦片地址。provider: 'amap' | 'esri' | 'osm'; kind: 'sat' | 'map'。

    OSM 标准地图瓦片按官方使用政策使用唯一域名:
      https://tile.openstreetmap.org/{z}/{x}/{y}.png
    OSM 不提供自有卫星影像, 卫星图由 Esri World Imagery 提供(provider='esri')。
    """
    if provider == 'osm':
        return 'https://tile.openstreetmap.org/%d/%d/%d.png' % (int(z), int(x), int(y))
    if provider == 'amap':
        s = ((x + y) % 4) + 1
        if kind == 'sat':
            return ('https://webst0%d.is.autonavi.com/appmaptile?style=6&x=%d&y=%d&z=%d'
                    % (s, x, y, z))
        return ('https://webrd0%d.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1'
                '&style=8&x=%d&y=%d&z=%d' % (s, x, y, z))
    srv = 'World_Imagery' if kind == 'sat' else 'World_Street_Map'
    return ('https://server.arcgisonline.com/ArcGIS/rest/services/%s/MapServer/tile/%d/%d/%d'
            % (srv, z, y, x))


def image_is_blank(img):
    """判断瓦片是否为纯色空白(高德街道图在山区高缩放级别返回米白色空白瓦片)。"""
    try:
        small = img.scaled(32, 32, Qt.IgnoreAspectRatio, Qt.FastTransformation)
        small = small.convertToFormat(QImage.Format_RGBA8888)
        data = bytes(small.constBits())
        step = small.bytesPerLine()
        for row in range(0, min(len(data), step * 32), step):
            for i in range(row, row + 32 * 4, 4):
                if data[i + 3] < 10:
                    continue
                r, g, b = data[i], data[i + 1], data[i + 2]
                if min(r, g, b) < 225 or (max(r, g, b) - min(r, g, b)) > 16:
                    return False
        return True
    except Exception:
        return False


def nice_distance(meters):
    """取不超过给定米数的最大 1/2/5×10^n 整数档(比例尺用)。"""
    if meters <= 0:
        return 1.0
    base = 10 ** math.floor(math.log10(meters))
    for m in (5, 2, 1):
        if m * base <= meters * 1.0001 + 1e-9:
            return float(m * base)
    return float(base)


# ---------------------------------------------------------------------------
# 瓦片地图控件
# ---------------------------------------------------------------------------
class TileMapWidget(QWidget):
    """自绘瓦片地图控件: 瓦片底图 + 轨迹折线 + 起终点 + 点位信息卡片。"""

    ZOOM_IN_RECT = QRectF(12, 12, 32, 32)
    ZOOM_OUT_RECT = QRectF(12, 46, 32, 32)
    MAX_CACHE = 900
    DRAG_THRESHOLD = 5
    CLICK_TOLERANCE = 14.0

    tilePainted = Signal()
    pointClicked = Signal(int)       # 点击轨迹上的点(参数为点索引)
    trackSelected = Signal(int)      # 点击/选中另一条轨迹(参数为轨迹索引)

    def __init__(self, points, base='sat', parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        # 底部轨迹列表放大后, 地图控件的最小高度相应下调, 保证窗口整体仍能缩到
        # 最小尺寸(全屏摆放时让开播放画面), 正常尺寸下由布局 stretch 分配高度。
        self.setMinimumSize(320, 132)
        self.setFocusPolicy(Qt.StrongFocus)
        # 开启鼠标跟踪: 无按键移动也能收到 mouseMoveEvent, 用于轨迹悬停手型指针
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.OpenHandCursor))

        self.points = lean_points(points or [])
        self.n = len(self.points)
        # 多轨迹同时显示: [{'name','points','video','srt'}], track_idx 为当前激活轨迹
        self.tracks = []
        self.track_idx = 0
        self._track_dpts = []            # 每条轨迹在底图坐标系下的点
        # 与播放器同步用: 每个点的时间码(毫秒) + 按时间排序的 (时间, 点索引) 表
        self._times = [parse_tc_ms(p[3]) for p in self.points]
        self._tlist = sorted((t, i) for i, t in enumerate(self._times) if t is not None)
        self.marker = None               # 当前位置: {'lat','lon','idx','t','ms'} (WGS84)
        self.follow = True               # 播放时自动保持当前位置在视野内
        c_lat = sum(p[0] for p in self.points) / self.n if self.n else 0.0
        c_lon = sum(p[1] for p in self.points) / self.n if self.n else 0.0
        self.in_china = 17.5 < c_lat < 55.0 and 72.5 < c_lon < 136.5

        # base_mode: 'map'(高德地图) | 'sat'(高德卫星图) | 'osm'(OSM 地图) | 'osm_sat'(OSM 卫星图)
        self.base_mode = base if base in BASE_MODES else 'sat'
        self.base_kind = 'map' if self.base_mode in ('map', 'osm') else 'sat'
        self.provider = self._provider_for(self.base_mode)
        self.switched = False            # 高德卫星失败后是否已回退 Esri
        self._hover_hand = False         # 鼠标是否悬停在轨迹上(手型指针)
        self.zoom = 14
        self._clat, self._clon = c_lat, c_lon   # 当前底图坐标系下的中心点
        self._dpts = []                  # 底图坐标系下的轨迹点
        self._data_rev = 0
        self._tile_rev = 0
        self._base_cache = None
        self._base_key = None
        self._recompute_disp()

        # 瓦片状态缓存: key -> ('ok', QPixmap) | ('blank', None) | ('err', None)
        self._tiles = OrderedDict()
        self._pending = set()
        self._reply_objs = {}            # key -> QNetworkReply(未完成请求)
        self._closing = False
        self.loaded = 0
        self.errors = 0
        self.blank_hidden = 0
        self._layer_err = 0
        self._layer_detail = 0
        self._layer_blank = 0
        self._hint_shown = False
        self._fail_shown = False

        self.popup = None                # {'i': 索引, 'pt': 屏幕坐标 QPoint}
        self._press = None
        self._last = None
        self._dragging = False
        self._wheel_acc = 0
        self._fitted = False

        # 底图(瓦片 + 轨迹 + 比例尺/版权/缩放按钮)离屏缓存: 播放时蓝点每帧移动,
        # 只需把缓存位图贴一次再画蓝点, 不再每帧重绘全部瓦片与折线(否则会拖慢
        # 视频帧回调导致播放卡顿)。缩放/平移/换轨迹/瓦片到达都会改变 _base_key。

        # 顶部提示条(黄色=提示, 红色=错误)
        self._banner = QLabel(self)
        self._banner.hide()
        self._banner_timer = QTimer(self)
        self._banner_timer.setSingleShot(True)
        self._banner_timer.timeout.connect(self._banner.hide)

        # 网络
        self._net = QNetworkAccessManager(self)
        try:
            cache_dir = os.path.join(
                QStandardPaths.writableLocation(QStandardPaths.CacheLocation),
                'track_map_tiles')
            os.makedirs(cache_dir, exist_ok=True)
            disk = QNetworkDiskCache(self)
            disk.setCacheDirectory(cache_dir)
            disk.setMaximumCacheSize(64 * 1024 * 1024)
            self._net.setCache(disk)
        except Exception:
            pass

        self.fit_track()

    # ---------------- 坐标/底图 ----------------
    def _provider_for(self, mode):
        """底图选项 -> 瓦片源。高德: 中国境内用高德, 境外自动用 Esri;
        OSM 地图 -> OpenStreetMap 标准瓦片; OSM 卫星图 -> Esri World Imagery。"""
        if mode == 'osm':
            return 'osm'
        if mode == 'osm_sat':
            return 'esri'
        return 'amap' if self.in_china else 'esri'

    def _recompute_disp(self):
        conv = wgs2gcj if self.provider == 'amap' else (lambda lat, lon: (lat, lon))
        self._dpts = [conv(p[0], p[1]) for p in self.points]
        self._track_dpts = [[conv(p[0], p[1]) for p in tr['points']]
                            for tr in self.tracks]
        self._data_rev += 1

    def _reset_layer_counters(self):
        self._layer_err = 0
        self._layer_detail = 0
        self._layer_blank = 0
        self._fail_shown = False

    def set_points(self, points, refit=True):
        """原地切换轨迹数据(保留控件、瓦片缓存与网络管理器, 切换视频时不闪断)。

        refit=False: 切换轨迹数据但保持当前缩放级别与视野中心(选中另一条轨迹时).
        """
        prev_view = ((self._clat, self._clon, self.zoom, self._fitted)
                     if self.n else None)
        pts = points or []
        if pts and isinstance(pts[0], (list, tuple)):
            # 已是 lean_points 压缩过的 [lat, lon, ele, tc]
            self.points = [list(p) for p in pts]
        else:
            self.points = lean_points(pts) if pts else []
        self._data_rev += 1
        self.n = len(self.points)
        self._times = [parse_tc_ms(p[3]) for p in self.points]
        self._tlist = sorted((t, i) for i, t in enumerate(self._times) if t is not None)
        self.marker = None
        self.popup = None
        self._press = None
        self._last = None
        self._dragging = False
        self._wheel_acc = 0
        self.switched = False
        self._reset_layer_counters()
        self._hint_shown = False
        self._banner_timer.stop()
        self._banner.hide()
        if self.n:
            c_lat = sum(p[0] for p in self.points) / self.n
            c_lon = sum(p[1] for p in self.points) / self.n
            self.in_china = 17.5 < c_lat < 55.0 and 72.5 < c_lon < 136.5
            self._clat, self._clon = c_lat, c_lon
        else:
            self.in_china = False
            self._clat, self._clon = 0.0, 0.0
            self.zoom = 14
        self.provider = self._provider_for(self.base_mode)
        self.switched = False
        self._hover_hand = False
        self.setCursor(QCursor(Qt.OpenHandCursor))
        self._recompute_disp()
        self._fitted = False
        if self.n:
            self._fitted = True
            if refit or prev_view is None:
                self.fit_track()
            else:
                self._clat, self._clon, self.zoom, self._fitted = prev_view
        self.update()
        self.tilePainted.emit()

    def set_base(self, kind):
        """切换底图: 'map' 高德地图 / 'sat' 高德卫星图 / 'osm' OSM 地图 / 'osm_sat' OSM 卫星图。"""
        mode = kind if kind in BASE_MODES else 'map'
        if mode == self.base_mode:
            return True
        self.base_mode = mode
        self.base_kind = 'map' if mode in ('map', 'osm') else 'sat'
        self.switched = False
        old_gcj = self.provider == 'amap'
        self.provider = self._provider_for(mode)
        self._reset_layer_counters()
        self.popup = None
        self._hover_hand = False
        self.setCursor(QCursor(Qt.OpenHandCursor))
        # 高德(GCJ-02) 与 OSM/Esri(WGS84) 坐标体系不同: 切换后重算显示坐标并重新适配
        if old_gcj != (self.provider == 'amap'):
            self._recompute_disp()
            if self.n:
                self.fit_track()
        self.update()
        return True

    def _fallback_to_esri(self):
        self.switched = True
        self.provider = 'esri'
        self._recompute_disp()
        self._reset_layer_counters()
        self.popup = None
        self.fit_track()
        self.show_banner(T('map_fallback'), False, 7000)

    # ---------------- 视野 ----------------
    def fit_track(self):
        """缩放到刚好容纳当前激活轨迹。"""
        self._fit_dpts(self._dpts)

    def fit_tracks(self):
        """缩放到刚好容纳所有轨迹(多轨迹模式); 无多轨迹时退回单轨迹。"""
        dpts = [p for tr in self._track_dpts for p in tr] or self._dpts
        self._fit_dpts(dpts)

    def _fit_dpts(self, dpts):
        if not dpts:
            return
        lats = [p[0] for p in dpts]
        lons = [p[1] for p in dpts]
        min_lat, max_lat = min(lats), max(lats)
        min_lon, max_lon = min(lons), max(lons)
        self._clat = max(-MAX_LAT, min(MAX_LAT, (min_lat + max_lat) / 2.0))
        self._clon = wrap_lon((min_lon + max_lon) / 2.0)
        w = max(200, self.width())
        h = max(160, self.height())
        pad_x, pad_y = 44, 46
        best = MIN_ZOOM
        for z in range(FIT_MAX_ZOOM, MIN_ZOOM - 1, -1):
            dx = lon_to_world(max_lon, z) - lon_to_world(min_lon, z)
            dy = lat_to_world(min_lat, z) - lat_to_world(max_lat, z)
            if dx <= w - 2 * pad_x and dy <= h - 2 * pad_y:
                best = z
                break
        self.zoom = best
        self.popup = None
        self.update()

    def _pan_pixels(self, dx, dy):
        """把地图内容向右/向下移动 dx, dy 像素(视野中心反向移动)。"""
        z = self.zoom
        cx = lon_to_world(self._clon, z) - dx
        cy = lat_to_world(self._clat, z) - dy
        self._clon = wrap_lon(world_to_lon(cx, z))
        self._clat = max(-MAX_LAT, min(MAX_LAT, world_to_lat(cy, z)))
        self.update()

    def zoom_at(self, pos, delta):
        """以控件坐标 pos 为锚点缩放 delta 级, 保证光标下的地理位置不动。"""
        if not delta or not self.n:
            return
        nz = max(MIN_ZOOM, min(MAX_ZOOM, self.zoom + delta))
        if nz == self.zoom:
            return
        z0 = self.zoom
        w, h = self.width(), self.height()
        cx = lon_to_world(self._clon, z0)
        cy = lat_to_world(self._clat, z0)
        wx = cx - w / 2.0 + pos.x()
        wy = cy - h / 2.0 + pos.y()
        lon = world_to_lon(wx, z0)
        lat = world_to_lat(wy, z0)
        ncx = lon_to_world(lon, nz) + w / 2.0 - pos.x()
        ncy = lat_to_world(lat, nz) + h / 2.0 - pos.y()
        self.zoom = nz
        self._clon = wrap_lon(world_to_lon(ncx, nz))
        self._clat = max(-MAX_LAT, min(MAX_LAT, world_to_lat(ncy, nz)))
        self.popup = None
        self.update()

    def zoom_center(self, delta):
        self.zoom_at(QPoint(self.width() // 2, self.height() // 2), delta)

    # ---------------- 屏幕坐标 ----------------
    def _world_origin(self):
        """返回 (z, cx, cy, w, h): 缩放级别、视野中心的世界像素、控件尺寸。"""
        z = self.zoom
        return (z, lon_to_world(self._clon, z), lat_to_world(self._clat, z),
                self.width(), self.height())

    def screen_points(self):
        z, cx, cy, w, h = self._world_origin()
        ox = w / 2.0 - cx
        oy = h / 2.0 - cy
        return [(lon_to_world(lon, z) + ox, lat_to_world(lat, z) + oy)
                for lat, lon in self._dpts]

    # ---------------- 多轨迹 ----------------
    TRACK_COLORS = ('#7b61ff', '#00b894', '#f39c12', '#e84393',
                    '#0984e3', '#00cec9', '#636e72')

    def track_color(self, i):
        return self.TRACK_COLORS[i % len(self.TRACK_COLORS)]

    def set_tracks(self, tracks, active=0, refit=True):
        """原地加载/替换轨迹集合(不重建控件与网络管理器); active 为激活项索引。

        传入空列表时清空多轨迹状态(由调用方随后 set_points 决定单轨迹内容),
        这样「多选 -> 单选」的内容刷新不会残留旧的彩色轨迹。
        refit=False 时保持当前缩放与中心(切换轨迹不缩放).
        """
        self.tracks = [{'name': t.get('name', ''),
                        'points': lean_points(t.get('points') or []),
                        'video': t.get('video', ''), 'srt': t.get('srt', '')}
                       for t in (tracks or [])]
        self._data_rev += 1
        if not self.tracks:
            self.track_idx = 0
            self._track_dpts = []
            self.update()
            return
        self.track_idx = max(0, min(int(active), len(self.tracks) - 1))
        self.set_points(self.tracks[self.track_idx]['points'], refit=refit)
        if refit:
            self.fit_tracks()

    def set_active(self, idx, refit=True):
        """切换激活轨迹(原地刷新数据, 不重建控件)。refit=False 时保持当前缩放/中心。"""
        if not self.tracks:
            return
        idx = max(0, min(int(idx), len(self.tracks) - 1))
        if idx == self.track_idx and self.n == len(self.tracks[idx]['points']):
            return
        self.track_idx = idx
        self.set_points(self.tracks[idx]['points'], refit=refit)
        if refit:
            self.fit_tracks()

    def track_screen_points(self, i):
        """第 i 条轨迹的屏幕坐标点。"""
        if not (0 <= i < len(self._track_dpts)):
            return []
        z, cx, cy, w, h = self._world_origin()
        ox = w / 2.0 - cx
        oy = h / 2.0 - cy
        return [(lon_to_world(lon, z) + ox, lat_to_world(lat, z) + oy)
                for lat, lon in self._track_dpts[i]]

    def _all_track_screen_points(self):
        """全部轨迹当前屏幕坐标(按视野/数据/尺寸缓存, 供鼠标悬停命中检测, 避免每次移动重算投影)。"""
        z, cx, cy, w, h = self._world_origin()
        key = (self._data_rev, z, cx, cy, w, h)
        cached = getattr(self, '_track_sp_cache', None)
        if cached is not None and cached[0] == key:
            return cached[1]
        ox = w / 2.0 - cx
        oy = h / 2.0 - cy
        pts = [[(lon_to_world(lon, z) + ox, lat_to_world(lat, z) + oy)
                for lat, lon in tr] for tr in self._track_dpts]
        self._track_sp_cache = (key, pts)
        return pts

    def nearest_track_at(self, pos, tolerance=CLICK_TOLERANCE):
        """点击位置附近属于哪条轨迹: 返回 (轨迹索引, 点索引), 未命中 (-1, -1)。"""
        px, py = float(pos.x()), float(pos.y())
        best, best_d2 = (-1, -1), tolerance * tolerance
        all_pts = self._all_track_screen_points()
        for ti in range(len(all_pts)):
            for pi, (x, y) in enumerate(all_pts[ti]):
                d2 = (x - px) ** 2 + (y - py) ** 2
                # 距离相同时激活轨迹优先, 避免两条轨迹重叠处误切
                if d2 <= best_d2 and (d2 < best_d2 or ti == self.track_idx):
                    best, best_d2 = (ti, pi), d2
        return best

    def nearest_point_at(self, pos, tolerance=CLICK_TOLERANCE):
        """点击位置附近的轨迹点索引; 超出容差返回 -1。"""
        if not self.n:
            return -1
        px, py = float(pos.x()), float(pos.y())
        best_i, best_d2 = -1, tolerance * tolerance
        for i, (x, y) in enumerate(self.screen_points()):
            d2 = (x - px) ** 2 + (y - py) ** 2
            if d2 <= best_d2:
                best_i, best_d2 = i, d2
        return best_i

    # ---------------- 播放位置联动 ----------------
    def time_range_ms(self):
        """轨迹覆盖的时间范围 (首点, 末点); 无时间码时返回 None。"""
        if not self._tlist:
            return None
        return self._tlist[0][0], self._tlist[-1][0]

    def point_time_ms(self, idx):
        if 0 <= idx < len(self._times):
            return self._times[idx]
        return None

    def _to_disp(self, lat, lon):
        """WGS84 -> 当前底图坐标系(高德需 GCJ-02 纠偏)。"""
        return wgs2gcj(lat, lon) if self.provider == 'amap' else (lat, lon)

    def _locate_time(self, ms):
        """按时间在轨迹上定位: 返回 (lat, lon, 段起点索引, 海拔), 相邻点之间线性插值。"""
        tl = self._tlist
        if not tl:
            return None
        if ms <= tl[0][0]:
            i = tl[0][1]
            return self.points[i][0], self.points[i][1], i, self.points[i][2]
        if ms >= tl[-1][0]:
            i = tl[-1][1]
            return self.points[i][0], self.points[i][1], i, self.points[i][2]
        lo, hi = 0, len(tl) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if tl[mid][0] <= ms:
                lo = mid
            else:
                hi = mid
        t0, i0 = tl[lo]
        t1, i1 = tl[hi]
        f = (ms - t0) / float(t1 - t0) if t1 > t0 else 0.0
        p0, p1 = self.points[i0], self.points[i1]
        e0, e1 = p0[2], p1[2]
        if e0 is not None and e1 is not None:
            ele = e0 + (e1 - e0) * f
        else:
            ele = e0 if e0 is not None else e1
        return (p0[0] + (p1[0] - p0[0]) * f,
                p0[1] + (p1[1] - p0[1]) * f, i0, ele)

    def set_marker_time(self, ms):
        """同步视频播放位置(毫秒); None 表示不显示当前位置。返回 marker 或 None。"""
        if ms is None:
            if self.marker is not None:
                self.marker = None
                self.update()
            return None
        loc = self._locate_time(float(ms))
        if loc is None:
            return None
        lat, lon, idx, ele = loc
        new_marker = {'lat': lat, 'lon': lon, 'idx': idx, 'ele': ele,
                      't': self._times[idx], 'ms': float(ms)}
        changed = (self.marker != new_marker)
        self.marker = new_marker
        moved = self._keep_visible(lat, lon) if self.follow else False
        if changed or moved:
            self.update()
        return self.marker

    def clear_marker(self):
        self.set_marker_time(None)

    def marker_screen_pos(self):
        if not self.marker:
            return None
        lat, lon = self._to_disp(self.marker['lat'], self.marker['lon'])
        z, cx, cy, w, h = self._world_origin()
        return QPointF(lon_to_world(lon, z) - cx + w / 2.0,
                       lat_to_world(lat, z) - cy + h / 2.0)

    def _keep_visible(self, lat, lon, margin=40.0):
        """当前位置超出视野内边距时, 把地图中心移到当前位置; 返回是否移动过。"""
        dlat, dlon = self._to_disp(lat, lon)
        z, cx, cy, w, h = self._world_origin()
        px = lon_to_world(dlon, z) - cx + w / 2.0
        py = lat_to_world(dlat, z) - cy + h / 2.0
        if margin <= px <= w - margin and margin <= py <= h - margin:
            return False
        self._clon = wrap_lon(dlon)
        self._clat = max(-MAX_LAT, min(MAX_LAT, dlat))
        return True

    def set_follow(self, on):
        self.follow = bool(on)
        if self.follow and self.marker:
            self._keep_visible(self.marker['lat'], self.marker['lon'])
        self.update()

    def marker_state(self):
        m = self.marker
        if not m:
            return {'active': False, 'follow': self.follow}
        sp = self.marker_screen_pos()
        vis = bool(sp is not None and 0 <= sp.x() <= self.width() and 0 <= sp.y() <= self.height())
        return {'active': True, 'lat': m['lat'], 'lon': m['lon'], 'idx': m['idx'],
                'ele': m.get('ele'), 't': m['t'], 'ms': m['ms'], 'follow': self.follow,
                'screen': (sp.x(), sp.y()) if sp is not None else None, 'visible': vis}

    # ---------------- 瓦片请求 ----------------
    def _ensure_tile(self, tz, tx, ty):
        key = (self.provider, self.base_kind, tz, tx, ty)
        if key in self._tiles or key in self._pending:
            return
        url = tile_url(self.provider, self.base_kind, tz, tx, ty)
        if not url:
            return
        self._pending.add(key)
        req = QNetworkRequest(QUrl(url))
        req.setRawHeader(b'User-Agent', tile_user_agent(self.provider))
        req.setRawHeader(b'Accept', b'image/*,*/*;q=0.8')
        try:
            req.setAttribute(QNetworkRequest.Attribute.CacheLoadControlAttribute,
                             QNetworkRequest.CacheLoadControl.PreferCache)
            req.setAttribute(QNetworkRequest.Attribute.CacheSaveControlAttribute, True)
        except Exception:
            pass
        reply = self._net.get(req)
        reply.setProperty('tile_key', key)
        self._reply_objs[key] = reply
        reply.finished.connect(lambda: self._on_reply(reply))

    def _ensure_tiles(self, tz, tx0, tx1, ty0, ty1):
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                self._ensure_tile(tz, tx, ty)

    def _on_reply(self, reply):
        if not _is_valid(self) or self._closing:
            return
        key = reply.property('tile_key')
        if key is not None:
            self._reply_objs.pop(key, None)
        try:
            data = bytes(reply.readAll())
            err = reply.error()
        finally:
            reply.deleteLater()
        if key is None:
            return
        self._pending.discard(key)
        provider, kind, tz, tx, ty = key
        status, pm = 'err', None
        if err == QNetworkReply.NetworkError.NoError and data:
            img = QImage.fromData(data)
            if not img.isNull():
                if provider == 'amap' and image_is_blank(img):
                    # 高德街道图在乡村/山区高缩放级别会返回米白色空白瓦片
                    status = 'blank'
                else:
                    pm = QPixmap.fromImage(img)
                    status = 'ok'
        self._store_tile(key, status, pm)
        self._register_result(key, status)
        self.update()
        self.tilePainted.emit()

    def _register_result(self, key, status, pm=None):
        """登记一次瓦片结果: 计数、空白瓦片提示、高德卫星失败回退 Esri。"""
        provider, kind, tz, tx, ty = key
        if provider != self.provider or kind != self.base_kind:
            return
        if status == 'ok':
            self.loaded += 1
            if provider == 'amap' and kind == 'map' and tz >= 15:
                self._layer_detail += 1
        elif status == 'blank':
            self.blank_hidden += 1
            if provider == 'amap' and kind == 'map' and tz >= 15:
                self._layer_detail += 1
                self._layer_blank += 1
                if (not self._hint_shown and self._layer_detail >= 8
                        and self._layer_blank / float(self._layer_detail) >= 0.6):
                    self._hint_shown = True
                    self.show_banner(T('map_no_street'), False, 9000)
        else:
            self.errors += 1
            self._layer_err += 1
            if (provider == 'amap' and kind == 'sat' and not self.switched
                    and self._layer_err >= 6):
                self._fallback_to_esri()
            elif self._layer_err >= 8 and not self._fail_shown:
                self._fail_shown = True
                self.show_banner(T('map_tiles_failed'), True, 0)

    def _store_tile(self, key, status, pm):
        self._tiles[key] = (status, pm)
        self._tile_rev += 1
        self._tiles.move_to_end(key)
        while len(self._tiles) > self.MAX_CACHE:
            self._tiles.popitem(last=False)

    # ---------------- 提示条 ----------------
    def show_banner(self, text, is_error=False, msec=0):
        if is_error:
            style = 'color:#7a1f1f; background:#ffe3e3; border:1px solid #ef9a9a;'
        else:
            style = 'color:#5a3a00; background:#fff3d6; border:1px solid #f0c36d;'
        self._banner.setStyleSheet(
            'QLabel { %s border-radius:6px; padding:8px 16px; font-size:13px; }' % style)
        self._banner.setAlignment(Qt.AlignCenter)
        self._banner.setWordWrap(True)
        self._banner.setText(text)
        self._place_banner()
        self._banner.show()
        self._banner.raise_()
        self._banner_timer.stop()
        if msec and msec > 0:
            self._banner_timer.start(int(msec))

    def _place_banner(self):
        max_w = max(200, min(self.width() - 40, 560))
        self._banner.setFixedWidth(max_w)
        self._banner.adjustSize()
        x = (self.width() - self._banner.width()) // 2
        self._banner.move(max(0, x), 12)

    def banner_visible(self):
        return not self._banner.isHidden()

    def banner_text(self):
        return self._banner.text()

    # ---------------- 绘制 ----------------
    def _base_cache_key(self, w, h):
        """底图缓存的失效键: 尺寸/DPR/视野/底图/轨迹数据/瓦片任一变化都重建。"""
        return (w, h, self.devicePixelRatioF(), self.zoom, self._clon, self._clat,
                self.base_kind, self.provider, self.track_idx, self._data_rev,
                self._tile_rev)

    def _render_base(self, w, h):
        """把瓦片与轨迹画到离屏位图并缓存; 播放时蓝点移动不再重复渲染底图。"""
        key = self._base_cache_key(w, h)
        if self._base_cache is not None and self._base_key == key:
            return self._base_cache
        dpr = self.devicePixelRatioF()
        pm = QPixmap(max(1, int(round(w * dpr))), max(1, int(round(h * dpr))))
        pm.setDevicePixelRatio(dpr)
        pm.fill(QColor('#e9ecef'))
        if self.n:
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            z, cx, cy, ww, hh = self._world_origin()
            wx0 = cx - ww / 2.0
            wy0 = cy - hh / 2.0
            extra = 1 if (dpr >= 1.5 and z < MAX_ZOOM) else 0
            tz = z + extra
            nt = 1 << tz
            tsize = float(TILE >> (tz - z))   # tz 级瓦片在 z 级世界坐标(逻辑像素)中的边长
            tx0 = int(math.floor(wx0 / tsize))
            tx1 = int(math.floor((wx0 + ww) / tsize))
            ty0 = int(math.floor(wy0 / tsize))
            ty1 = int(math.floor((wy0 + hh) / tsize))
            tx0c, tx1c = max(0, tx0), min(nt - 1, tx1)
            ty0c, ty1c = max(0, ty0), min(nt - 1, ty1)
            self._ensure_tiles(tz, tx0c, tx1c, ty0c, ty1c)

            # 瓦片目标矩形对齐到设备像素, 避免相邻瓦片之间出现半像素接缝
            for ty in range(ty0c, ty1c + 1):
                dy0 = round((ty * tsize - wy0) * dpr)
                dy1 = round(((ty + 1) * tsize - wy0) * dpr)
                for tx in range(tx0c, tx1c + 1):
                    dx0 = round((tx * tsize - wx0) * dpr)
                    dx1 = round(((tx + 1) * tsize - wx0) * dpr)
                    rect = QRectF(dx0 / dpr, dy0 / dpr,
                                  (dx1 - dx0) / dpr, (dy1 - dy0) / dpr)
                    self._paint_tile(p, tz, tx, ty, rect, 7)

            self._paint_track(p)
            self._paint_scale(p)
            self._paint_attribution(p)
            self._paint_zoom_buttons(p)
            p.end()
        self._base_cache = pm
        self._base_key = key
        return pm

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        p = QPainter(self)
        p.drawPixmap(0, 0, self._render_base(w, h))
        if not self.n:
            return
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        self._paint_marker(p)
        self._paint_popup(p)

    def _paint_tile(self, p, tz, tx, ty, rect, depth):
        key = (self.provider, self.base_kind, tz, tx, ty)
        st = self._tiles.get(key)
        if st is not None:
            kind, pm = st
            if kind == 'ok' and pm is not None and not pm.isNull():
                dpr = self.devicePixelRatioF()
                if dpr == 1.0 and abs(rect.width() - pm.width()) < 0.01 \
                        and abs(rect.height() - pm.height()) < 0.01:
                    p.drawPixmap(int(round(rect.x())), int(round(rect.y())), pm)
                else:
                    p.drawPixmap(rect, pm, QRectF(pm.rect()))
                return
            if tz > MIN_ZOOM and depth > 0:
                self._paint_overzoom(p, tz, tx, ty, rect, depth)
            return

    def _paint_overzoom(self, p, tz, tx, ty, rect, depth):
        """当前瓦片缺失/空白/失败时, 用上一级(父)瓦片放大绘制该瓦片区域。"""
        ptz, ptx, pty = tz - 1, tx // 2, ty // 2
        prect = QRectF(rect.left() - (rect.width() if tx % 2 else 0.0),
                       rect.top() - (rect.height() if ty % 2 else 0.0),
                       rect.width() * 2.0, rect.height() * 2.0)
        self._ensure_tile(ptz, ptx, pty)
        p.save()
        p.setClipRect(rect, Qt.IntersectClip)
        self._paint_tile(p, ptz, ptx, pty, prect, depth - 1)
        p.restore()

    def _paint_track(self, p):
        # 其余轨迹: 每条一种颜色, 细线 + 白色描边, 便于区分与点击切换
        p.setBrush(Qt.NoBrush)
        for i in range(len(self.tracks)):
            if i == self.track_idx:
                continue
            tpts = self.track_screen_points(i)
            if len(tpts) < 2:
                continue
            poly = QPolygonF([QPointF(x, y) for x, y in tpts])
            p.setPen(QPen(QColor(255, 255, 255, 210), 7.0,
                          Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(poly)
            p.setPen(QPen(QColor(self.track_color(i)), 3.2,
                          Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(poly)
            p.setPen(QPen(QColor('#ffffff'), 2.0))
            p.setBrush(QColor(self.track_color(i)))
            p.drawEllipse(QPointF(tpts[0][0], tpts[0][1]), 5.5, 5.5)
            p.setBrush(Qt.NoBrush)
        # 激活轨迹: 红色粗线 + 绿起点/红终点
        pts = self.screen_points()
        if len(pts) >= 2:
            poly = QPolygonF([QPointF(x, y) for x, y in pts])
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 230), 9.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(poly)
            p.setPen(QPen(QColor('#ff3b30'), 4.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(poly)
        # 起点(绿) / 终点(红)
        for (x, y), color in ((pts[0], QColor('#2ecc71')), (pts[-1], QColor('#e74c3c'))):
            p.setPen(QPen(QColor('#ffffff'), 2.5))
            p.setBrush(color)
            p.drawEllipse(QPointF(x, y), 7.0, 7.0)

    def _paint_marker(self, p):
        """播放位置标记: 蓝色圆点 + 光晕 + 当前时间码小标签。"""
        sp = self.marker_screen_pos()
        if sp is None:
            return
        x, y = sp.x(), sp.y()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(30, 136, 255, 50))
        p.drawEllipse(QPointF(x, y), 20.0, 20.0)
        p.setBrush(QColor(30, 136, 255, 105))
        p.drawEllipse(QPointF(x, y), 13.5, 13.5)
        p.setPen(QPen(QColor('#ffffff'), 2.5))
        p.setBrush(QColor('#0a84ff'))
        p.drawEllipse(QPointF(x, y), 8.0, 8.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#ffffff'))
        p.drawEllipse(QPointF(x, y), 2.8, 2.8)

        if not self.marker or self.marker.get('ms') is None:
            return
        text = format_tc_ms(self.marker['ms'])
        f = QFont(self.font())
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        fm = QFontMetrics(f)
        bw, bh = fm.horizontalAdvance(text) + 14, 20
        bx = x + 15
        by = y - bh - 11
        if bx + bw > self.width() - 4:
            bx = x - bw - 15
        if by < 4:
            by = y + 14
        bx = max(4.0, min(bx, self.width() - bw - 4.0))
        by = max(4.0, min(by, self.height() - bh - 4.0))
        box = QRectF(bx, by, bw, bh)
        p.setPen(QPen(QColor(10, 132, 255), 1))
        p.setBrush(QColor(255, 255, 255, 242))
        p.drawRoundedRect(box, 5, 5)
        p.setPen(QColor('#0a5fd0'))
        p.drawText(box, int(Qt.AlignCenter), text)

    def _paint_scale(self, p):
        z, _, _, _, h = self._world_origin()
        # 当前纬度处每像素代表的距离(m)
        mpp = 156543.03392 * math.cos(math.radians(self._clat)) / float(1 << z)
        if mpp <= 0:
            return
        meters = nice_distance(mpp * 96.0)
        px = meters / mpp
        x, y = 14.0, float(h) - 16.0
        f = QFont(self.font())
        f.setPixelSize(11)
        p.setFont(f)
        fm = QFontMetrics(f)
        label = format_distance(meters)
        tw = fm.horizontalAdvance(label)
        box = QRectF(x - 6, y - 22, max(px, tw) + 18, 26)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 205))
        p.drawRoundedRect(box, 3, 3)
        p.setPen(QColor('#444444'))
        p.drawText(QRectF(x, y - 21, px + 4, 14), int(Qt.AlignLeft | Qt.AlignVCenter), label)
        bar = QRectF(x, y - 5, px, 5)
        p.setPen(QPen(QColor('#333333'), 1))
        p.setBrush(QColor(255, 255, 255))
        p.drawRect(bar)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#333333'))
        p.drawRect(QRectF(x, y - 5, px / 2.0, 5))

    def _attribution_text(self):
        if self.provider == 'amap':
            return '\u00a9 ' + T('map_attr_amap')
        if self.provider == 'osm':
            return '\u00a9 ' + T('map_attr_osm')
        if self.base_kind == 'sat':
            return '\u00a9 Esri \u2014 World Imagery'
        return '\u00a9 Esri \u2014 World Street Map'

    def attribution_text(self):
        return self._attribution_text()

    def scale_label(self):
        z = self.zoom
        mpp = 156543.03392 * math.cos(math.radians(self._clat)) / float(1 << z)
        return format_distance(nice_distance(mpp * 96.0))

    def _paint_attribution(self, p):
        f = QFont(self.font())
        f.setPixelSize(11)
        p.setFont(f)
        fm = QFontMetrics(f)
        text = self._attribution_text()
        tw = fm.horizontalAdvance(text)
        w, h = self.width(), self.height()
        box = QRectF(w - tw - 18, h - 24, tw + 12, 18)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 205))
        p.drawRoundedRect(box, 3, 3)
        p.setPen(QColor('#444444'))
        p.drawText(box.adjusted(6, 0, -6, 0), int(Qt.AlignVCenter | Qt.AlignLeft), text)

    def _paint_zoom_buttons(self, p):
        for rect, plus in ((self.ZOOM_IN_RECT, True), (self.ZOOM_OUT_RECT, False)):
            p.setPen(QPen(QColor(190, 190, 190), 1))
            p.setBrush(QColor(255, 255, 255, 240))
            p.drawRoundedRect(rect, 4, 4)
            p.setPen(QPen(QColor('#333333'), 2.0, Qt.SolidLine, Qt.RoundCap))
            cx, cy = rect.center().x(), rect.center().y()
            p.drawLine(QPointF(cx - 6, cy), QPointF(cx + 6, cy))
            if plus:
                p.drawLine(QPointF(cx, cy - 6), QPointF(cx, cy + 6))

    def _popup_lines(self, idx):
        lat, lon, ele, tc = self.points[idx]
        head = '#%d' % (idx + 1)
        if tc:
            head += ' \u00b7 ' + tc
        lines = [(head, True)]
        if ele is not None:
            lines.append(('%s: %s m' % (T('map_elev'), ('%g' % ele)), False))
        lines.append(('%s, %s' % (('%.6f' % lat), ('%.6f' % lon)), False))
        return lines

    def popup_lines(self):
        if not self.popup or self.popup.get('i', -1) < 0:
            return []
        return self._popup_lines(self.popup['i'])

    def _paint_popup(self, p):
        if not self.popup:
            return
        idx = self.popup.get('i', -1)
        if idx < 0 or idx >= self.n:
            return
        anchor = self.popup['pt']
        f = QFont(self.font())
        f.setPixelSize(12)
        fb = QFont(f)
        fb.setBold(True)
        fm = QFontMetrics(f)
        fmb = QFontMetrics(fb)
        lines = self._popup_lines(idx)
        tw = max((fmb if bold else fm).horizontalAdvance(text) for text, bold in lines)
        lh = fm.height() + 3
        cw = tw + 22
        ch = lh * len(lines) + 14
        w, h = self.width(), self.height()
        x = anchor.x() + 14.0
        y = anchor.y() - ch - 10.0
        if x + cw > w - 6:
            x = anchor.x() - cw - 14.0
        if y < 6:
            y = anchor.y() + 14.0
        x = max(6.0, min(x, w - cw - 6.0))
        y = max(6.0, min(y, h - ch - 6.0))
        card = QRectF(x, y, cw, ch)
        path = QPainterPath()
        path.addRoundedRect(card, 6, 6)
        p.setPen(QPen(QColor(150, 150, 150), 1))
        p.setBrush(QColor(255, 255, 255, 246))
        p.drawPath(path)
        ty = y + 6.0
        for text, bold in lines:
            p.setFont(fb if bold else f)
            p.setPen(QColor('#222222'))
            p.drawText(QRectF(x + 10.0, ty, cw - 20.0, lh),
                       int(Qt.AlignLeft | Qt.AlignVCenter), text)
            ty += lh

    # ---------------- 鼠标/键盘 ----------------
    def _handle_click(self, pos):
        ti, _pi = self.nearest_track_at(pos)
        if ti >= 0 and ti != self.track_idx:
            self.popup = None
            self.update()
            self.trackSelected.emit(ti)
            return
        idx = self.nearest_point_at(pos)
        self.popup = {'i': idx, 'pt': QPoint(pos)} if idx >= 0 else None
        self.update()
        if idx >= 0:
            self.pointClicked.emit(idx)

    def _update_hover_cursor(self, pos, force=False):
        """鼠标移到轨迹上时切换为「可点击」手型指针, 离开恢复抓手(拖拽手势)。"""
        over = bool(self.n) and self.nearest_track_at(pos)[0] >= 0
        if force or over != self._hover_hand:
            self._hover_hand = over
            self.setCursor(QCursor(Qt.PointingHandCursor if over
                                   else Qt.OpenHandCursor))

    def leaveEvent(self, e):
        if self._press is None and self._hover_hand:
            self._hover_hand = False
            self.setCursor(QCursor(Qt.OpenHandCursor))
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if not self.n:
            super().mousePressEvent(e)
            return
        pos = e.position().toPoint()
        if e.button() == Qt.LeftButton:
            if self.ZOOM_IN_RECT.contains(e.position()):
                self.zoom_center(1)
                e.accept()
                return
            if self.ZOOM_OUT_RECT.contains(e.position()):
                self.zoom_center(-1)
                e.accept()
                return
            self.setFocus(Qt.MouseFocusReason)
            self._press = QPoint(pos)
            self._last = QPoint(pos)
            self._dragging = False
            self._hover_hand = False
            self.setCursor(QCursor(Qt.ClosedHandCursor))
        e.accept()

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        if self._press is None:
            # 悬停轨迹点附近 -> 手型指针, 否则保持平移用的抓手
            self._update_hover_cursor(pos)
            return
        if not self._dragging and (pos - self._press).manhattanLength() >= self.DRAG_THRESHOLD:
            self._dragging = True
            if self.popup:
                self.popup = None
                self.update()
        if self._dragging:
            dx = pos.x() - self._last.x()
            dy = pos.y() - self._last.y()
            self._last = QPoint(pos)
            self._pan_pixels(dx, dy)
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._press is not None:
            was_drag = self._dragging
            self._press = None
            self._last = None
            self._dragging = False
            pos = e.position().toPoint()
            self.setCursor(QCursor(Qt.OpenHandCursor))
            self._hover_hand = False
            if not was_drag:
                self._handle_click(pos)
            # 松开后按光标当前是否仍在轨迹上刷新指针(刚点击的轨迹 -> 手型)
            self._update_hover_cursor(pos)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and self.n:
            self.zoom_at(e.position().toPoint(), 1)
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def wheelEvent(self, e):
        delta = e.angleDelta().y()
        if not delta or not self.n:
            return
        self._wheel_acc += delta
        steps = int(self._wheel_acc / 120)
        if steps == 0:
            e.accept()
            return
        self._wheel_acc -= steps * 120
        self.zoom_at(e.position().toPoint(), steps)
        e.accept()

    def keyPressEvent(self, e):
        k = e.key()
        if self.n and k in (Qt.Key_Plus, Qt.Key_Equal):
            self.zoom_center(1); e.accept(); return
        if self.n and k == Qt.Key_Minus:
            self.zoom_center(-1); e.accept(); return
        if self.n and k in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            step = 80
            dx = -step if k == Qt.Key_Left else (step if k == Qt.Key_Right else 0)
            dy = -step if k == Qt.Key_Up else (step if k == Qt.Key_Down else 0)
            if self.popup:
                self.popup = None
            self._pan_pixels(dx, dy)
            e.accept(); return
        if self.n and k in (Qt.Key_0, Qt.Key_Home):
            self.fit_track(); e.accept(); return
        super().keyPressEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        if not self._fitted and self.n and self.width() > 50:
            self._fitted = True
            self.fit_track()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_banner()
        if not self._fitted and self.isVisible() and self.n and self.width() > 50:
            self._fitted = True
            self.fit_track()

    def shutdown(self):
        """中止所有未完成请求(关闭窗口/销毁前调用, 避免回调落到已销毁的控件上)。"""
        self._closing = True
        self._banner_timer.stop()
        for reply in list(self._reply_objs.values()):
            try:
                reply.finished.disconnect()
                reply.abort()
                reply.deleteLater()
            except Exception:
                pass
        self._reply_objs.clear()
        self._pending.clear()
        self._base_cache = None
        self._base_key = None

    def closeEvent(self, e):
        self.shutdown()
        super().closeEvent(e)

    # ---------------- 状态 ----------------
    def map_state(self):
        return {
            'provider': self.provider, 'base': self.base_kind,
            'base_mode': self.base_mode, 'china': self.in_china,
            'gcj': self.provider == 'amap', 'switched': self.switched,
            'loaded': self.loaded, 'errors': self.errors, 'blank': self.blank_hidden,
            'zoom': self.zoom, 'points': self.n, 'tracks': len(self.tracks),
            'track': self.track_idx, 'pending': len(self._pending),
            'center': [self._clat, self._clon],
            'marker': self.marker_state(),
        }


# ---------------------------------------------------------------------------
# 对话框
# ---------------------------------------------------------------------------
class TrackMapDialog(QDialog):
    """显示 GPS 轨迹的交互式地图窗口: 拖拽/滚轮缩放/双击放大, 可切换地图与卫星图。

    与播放器双向联动:
      * set_position(ms) 实时标注播放位置(蓝点 + 时间码)
      * 点击轨迹上的点发出 seekRequested(ms), 由主窗口把视频跳到对应帧
      * set_playback(...) 同步主界面播放状态; 窗口内自带播放/暂停/上一帧/下一帧/进度条,
        通过信号请求主窗口执行, 两边控制完全联动
      * set_track(points, name) 在主界面切换视频/字幕时原地切换到新轨迹(不关闭窗口)
      * tracks=[...] 时同时显示多条轨迹(不同颜色); 点击/选中其它轨迹发出
        trackSelected(idx), 由主窗口切换对应视频(不自动播放)
      * 底部轨迹列表、上方下拉框、地图折线共用 _tracks 这一份数据;
        sync_tracks() 原地替换内容, set_track() 用于单轨迹跟随模式
      * 底部列表可多选并右键移除(发 tracksRemoved), 也可接收素材列表拖入的
        视频(发 tracksDropped); 内容变更由主窗口统一执行后再 sync_tracks 同步
    """

    seekRequested = Signal(int)       # 点击轨迹上的点 -> 该点时间(毫秒)
    playRequested = Signal()          # 点击播放/暂停
    stepRequested = Signal(int)       # 上一帧(-1) / 下一帧(+1)
    frameSeekRequested = Signal(int)  # 进度条直接跳转 -> 帧号
    scrubStarted = Signal()           # 开始拖动进度条
    scrubMoved = Signal(int)          # 拖动进度条 -> 帧号
    scrubEnded = Signal()             # 松开进度条
    trackSelected = Signal(int)       # 选中另一条轨迹 -> 轨迹索引
    tracksRemoved = Signal(list)      # 右键移除的轨迹索引列表
    tracksDropped = Signal(list)      # 从素材列表拖入的视频路径列表

    MIN_W, MIN_H = 560, 420

    def __init__(self, points, name='', base='sat', parent=None, tracks=None):
        super().__init__(parent)
        # _tracks 是本窗口「正在地图中显示的所有轨迹」的唯一数据源:
        # 底部轨迹列表、上方下拉框、地图里的彩色折线都由它派生, 单轨迹模式也用长度 1 的列表。
        self._tracks = [{'name': t.get('name', ''), 'points': t.get('points') or [],
                        'video': t.get('video', ''), 'srt': t.get('srt', '')}
                       for t in (tracks or [])]
        self._active = 0
        if self._tracks:
            for i, t in enumerate(self._tracks):
                if t.get('name') == name:
                    self._active = i
                    break
            points = self._tracks[self._active]['points']
            name = self._tracks[self._active]['name']
        self._name = name or ''
        self._update_title()
        if parent is not None:
            self.setWindowIcon(parent.windowIcon())
        self.resize(1180, 780)
        self.setMinimumSize(self.MIN_W, self.MIN_H)
        self.points = points or []
        base = base if base in BASE_MODES else 'sat'
        self.base_kind = base
        self._scrubbing = False
        self._playing = False
        self._fps = 0.0
        self._playback = {'frame': -1, 'count': 0, 'playing': False,
                          'ms': 0.0, 'total': 0.0}

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 8)
        root.setSpacing(8)
        self._root = root
        self._normal_margins = (10, 10, 10, 8)
        self._normal_spacing = 8
        self._minimal = False
        self._fullscreen = False

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self._lbl_base = QLabel(T('map_base_label'))
        self.base_combo = QComboBox()
        self.base_combo.addItem(T('map_base_map'), 'map')
        self.base_combo.addItem(T('map_base_sat'), 'sat')
        self.base_combo.addItem(T('map_base_osm'), 'osm')
        self.base_combo.addItem(T('map_base_osm_sat'), 'osm_sat')
        self.base_combo.setToolTip(T('map_base_tip'))
        self.base_combo.setCurrentIndex(max(0, self.base_combo.findData(self.base_kind)))
        self.base_combo.currentIndexChanged.connect(self._on_base_changed)
        self.fit_btn = QPushButton(T('map_fit'))
        self.fit_btn.clicked.connect(self._on_fit)
        self.follow_btn = QPushButton(T('map_follow'))
        self.follow_btn.setCheckable(True)
        self.follow_btn.setChecked(True)
        self.follow_btn.setToolTip(T('map_follow_tip'))
        self.follow_btn.toggled.connect(self._on_follow_toggled)
        self._lbl_tracks = QLabel(T('map_tracks'))
        self.track_combo = QComboBox()
        self.track_combo.setMinimumWidth(170)
        self.track_combo.currentIndexChanged.connect(self._on_track_combo)
        self.stat_label = QLabel(T('map_stat', n=len(self.points),
                                   dist=format_distance(track_distance(self.points))))
        self.stat_label.setStyleSheet('color:#5b6b7b; font-size:12px;')
        self.pos_label = QLabel(T('map_now', t='\u2014'))
        self.pos_label.setStyleSheet('color:#0a5fd0; font-size:12px; font-weight:600;'
                                     ' padding:0 2px;')
        # 宽度按当前语言/字体动态计算后固定 + 右对齐: 播放时字符串长短变化不晃动;
        # 单独占一行右对齐, 窗口缩小时不会与工具栏挤在一起导致右侧被裁切。
        self.pos_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._update_pos_width()
        bar.addWidget(self._lbl_base)
        bar.addWidget(self.base_combo)
        bar.addWidget(self.fit_btn)
        bar.addWidget(self.follow_btn)
        bar.addSpacing(10)
        bar.addWidget(self._lbl_tracks)
        bar.addWidget(self.track_combo)
        bar.addSpacing(10)
        bar.addWidget(self.stat_label)
        self.min_btn = QPushButton(T('map_minimal'))
        self.min_btn.clicked.connect(lambda: self.set_minimal(True))
        self.fs_btn = QPushButton(T('map_fullscreen'))
        self.fs_btn.setToolTip(T('map_fullscreen_tip'))
        self.fs_btn.clicked.connect(self._on_fullscreen_btn)
        bar.addSpacing(10)
        bar.addWidget(self.min_btn)
        bar.addSpacing(4)
        bar.addWidget(self.fs_btn)
        bar.addStretch(1)
        root.addLayout(bar)

        # 当前点位 · 时间码 · 海拔: 顶部右侧独立一行(窄窗口也完整显示)
        info_row = QHBoxLayout()
        info_row.setContentsMargins(0, 0, 0, 0)
        info_row.setSpacing(0)
        info_row.addStretch(1)
        info_row.addWidget(self.pos_label)
        root.addLayout(info_row)

        self.view = TileMapWidget(self.points, base=self.base_kind, parent=self)
        self.view.pointClicked.connect(self._on_point_clicked)
        self.view.trackSelected.connect(lambda i: self.trackSelected.emit(int(i)))
        if self._tracks:
            self.view.set_tracks(self._tracks, active=self._active)
        root.addWidget(self.view, 1)
        self._normal_view_min = self.view.minimumSize()
        # 极简模式浮在地图右上角的「返回正常模式」按钮(仅极简模式显示)
        self._restore_btn = QPushButton(T('map_normal_mode'), self.view)
        self._restore_btn.setCursor(Qt.PointingHandCursor)
        self._restore_btn.setStyleSheet(
            'QPushButton { background:rgba(255,255,255,238); color:#0a3d7c;'
            ' border:1px solid #8fb8e0; border-radius:5px; padding:4px 10px;'
            ' font-size:12px; font-weight:600; }'
            'QPushButton:hover { background:#ffffff; border-color:#4a90d9; }')
        self._restore_btn.clicked.connect(lambda: self.set_minimal(False))
        self._restore_btn.hide()
        # 全屏显示时浮在地图左上角的「退出全屏」按钮(仅全屏模式显示)
        self._fs_exit_btn = QPushButton(T('map_exit_fullscreen'), self.view)
        self._fs_exit_btn.setCursor(Qt.PointingHandCursor)
        self._fs_exit_btn.setStyleSheet(self._overlay_btn_style())
        self._fs_exit_btn.clicked.connect(lambda: self.set_fullscreen(False))
        self._fs_exit_btn.hide()
        if not self.points:
            self.view.show_banner(T('map_no_track'), False, 0)

        # 播放控制条(与主界面播放控制联动); 用独立容器包住,
        # 地图全屏显示时整个容器浮到地图右上角并继续同步视频播放状态
        self._pbar = QWidget(self)
        self._pbar.setObjectName('mapPlayPanel')
        self._pbar.setAttribute(Qt.WA_StyledBackground, True)
        pbar = QHBoxLayout(self._pbar)
        pbar.setSpacing(8)
        pbar.setContentsMargins(0, 0, 0, 0)
        self.play_btn = QPushButton(T('btn_play'))
        self.play_btn.setMinimumWidth(100)
        self.play_btn.clicked.connect(self._on_play_clicked)
        self.prev_btn = QPushButton(T('btn_prev'))
        self.prev_btn.clicked.connect(lambda: self.stepRequested.emit(-1))
        self.next_btn = QPushButton(T('btn_next'))
        self.next_btn.clicked.connect(lambda: self.stepRequested.emit(1))
        self.time_slider = QSlider(Qt.Horizontal)
        self.time_slider.setRange(0, 0)
        self.time_slider.sliderPressed.connect(self._on_slider_pressed)
        self.time_slider.sliderMoved.connect(self._on_slider_moved)
        self.time_slider.sliderReleased.connect(self._on_slider_released)
        self.time_slider.valueChanged.connect(self._on_slider_value)
        self.time_label = QLabel('00:00:00.000 / 00:00:00.000')
        self.time_label.setMinimumWidth(190)
        pbar.addWidget(self.play_btn)
        pbar.addWidget(self.prev_btn)
        pbar.addWidget(self.next_btn)
        pbar.addWidget(self.time_slider, 1)
        pbar.addWidget(self.time_label)
        root.addWidget(self._pbar)

        # 底部: 左侧操作提示 + 右侧「正在地图中显示的所有轨迹」列表
        # 列表放大: 固定 380x156、18px 颜色图标、13px 字体, 可多选/右键/拖入
        self._hint = QLabel(T('map_multi_hint') if len(self._tracks) > 1 else T('map_hint'))
        self._hint.setStyleSheet('color:#7a8998; font-size:11px;')
        self._hint.setWordWrap(True)
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        bottom.addWidget(self._hint, 1)
        list_box = QVBoxLayout()
        list_box.setSpacing(4)
        self._track_list_label = QLabel()
        self._track_list_label.setStyleSheet('color:#5b6b7b; font-size:12px; font-weight:600;')
        list_box.addWidget(self._track_list_label)
        self.track_list = TrackListWidget()
        self.track_list.setFixedHeight(156)
        self.track_list.setFixedWidth(380)
        self.track_list.setIconSize(QSize(18, 18))
        self.track_list.setSpacing(2)
        self.track_list.setStyleSheet(
            'QListWidget{font-size:13px; border:1px solid #c8d4e0; border-radius:5px;'
            ' background:#ffffff;} QListWidget::item{padding:3px 4px;}'
            ' QListWidget::item:selected{background:#d8ecff; color:#0a3d7c;}')
        self.track_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.track_list.setToolTip(T('map_track_list_tip'))
        self.track_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.track_list.customContextMenuRequested.connect(self._on_track_list_menu)
        self.track_list.itemSelectionChanged.connect(self._on_track_list_row)
        self.track_list.pathsDropped.connect(lambda paths: self.tracksDropped.emit(list(paths)))
        list_box.addWidget(self.track_list)
        bottom.addLayout(list_box, 0)
        root.addLayout(bottom)
        self._sync_track_controls(self._active)
        # 地图窗口获得焦点时, 空格同样可切换主界面播放/暂停
        QShortcut(QKeySequence(Qt.Key_Space), self, self._on_play_clicked)
        QShortcut(QKeySequence(Qt.Key_F11), self, self._on_fullscreen_btn)
        self._ready = True

    # ---------------- 极简模式 ----------------
    MINIMAL_MIN_W, MINIMAL_MIN_H = 200, 140

    def is_minimal(self):
        return self._minimal

    def _minimal_controls(self):
        return [self._lbl_base, self.base_combo, self.fit_btn, self.follow_btn,
                self._lbl_tracks, self.track_combo, self.stat_label, self.pos_label,
                self._pbar, self.play_btn, self.prev_btn, self.next_btn,
                self.time_slider, self.time_label, self._hint,
                self._track_list_label, self.track_list, self.min_btn,
                self.fs_btn]

    def set_minimal(self, on):
        """极简模式: 只显示地图控件(可通过窗口边框用鼠标缩放/移动), 隐藏其它控件;
        地图右上角浮出「返回正常模式」按钮, 点击后恢复完整界面。"""
        on = bool(on)
        if on and self._fullscreen:
            self.set_fullscreen(False)
        if not on and self._fullscreen:
            return
        if on == self._minimal:
            if on:
                self._place_restore_btn()
            return
        self._minimal = on
        if on:
            for wdg in self._minimal_controls():
                wdg.hide()
            self.setMinimumSize(self.MINIMAL_MIN_W, self.MINIMAL_MIN_H)
            self.view.setMinimumSize(80, 60)
            self._root.setContentsMargins(0, 0, 0, 0)
            self._root.setSpacing(0)
            self._restore_btn.show()
            self._restore_btn.raise_()
            self._place_restore_btn()
            QTimer.singleShot(0, self._place_restore_btn)
        else:
            self._restore_btn.hide()
            self.view.setMinimumSize(self._normal_view_min)
            self._root.setContentsMargins(*self._normal_margins)
            self._root.setSpacing(self._normal_spacing)
            self.setMinimumSize(self.MIN_W, self.MIN_H)
            for wdg in self._minimal_controls():
                wdg.show()
            self._pbar.show()
            multi = len(self._tracks) > 1
            self._lbl_tracks.setVisible(multi)
            self.track_combo.setVisible(multi)
            if self.width() < self.MIN_W or self.height() < self.MIN_H:
                self.resize(max(self.width(), self.MIN_W),
                            max(self.height(), self.MIN_H))
        self._root.activate()

    def _place_restore_btn(self):
        btn = getattr(self, '_restore_btn', None)
        if btn is None or not self._minimal:
            return
        btn.adjustSize()
        v = self.view
        btn.move(max(4, v.width() - btn.width() - 8), 8)
        btn.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if getattr(self, '_minimal', False):
            self._place_restore_btn()
        if getattr(self, '_fullscreen', False):
            self._place_fullscreen_overlays()

    # ---------------- 全屏显示 ----------------
    @staticmethod
    def _overlay_btn_style():
        return ('QPushButton { background:rgba(255,255,255,238); color:#0a3d7c;'
                ' border:1px solid #8fb8e0; border-radius:5px; padding:4px 10px;'
                ' font-size:12px; font-weight:600; }'
                'QPushButton:hover { background:#ffffff; border-color:#4a90d9; }')

    def is_fullscreen_map(self):
        return self._fullscreen

    def _on_fullscreen_btn(self):
        self.set_fullscreen(not self._fullscreen)

    def _fullscreen_hide_controls(self):
        return [self._lbl_base, self.base_combo, self.fit_btn, self.follow_btn,
                self._lbl_tracks, self.track_combo, self.stat_label, self.pos_label,
                self._hint, self._track_list_label, self.track_list, self.min_btn,
                self.fs_btn]

    def set_fullscreen(self, on):
        """地图全屏显示: 地图铺满屏幕, 视频播放控件独立浮在右上角并同步播放状态。

        全屏时隐藏工具栏/轨迹列表/提示等, 播放控制条(播放/暂停、逐帧、进度条、
        时间码)整体从底部移到地图控件上作为右上角浮层, 仍由主窗口 set_playback
        持续同步; 左上角浮出「退出全屏」按钮(也可按 Esc / F11 切换), 不关闭窗口。
        """
        on = bool(on)
        if on == self._fullscreen:
            if on:
                self._place_fullscreen_overlays()
            return
        if on:
            if self._minimal:
                self.set_minimal(False)
            self._fullscreen = True
            # 记录进入全屏前的窗口位置与尺寸, 退出全屏后严格恢复
            self._normal_geo = QRect(self.geometry())
            self._pbar_index = max(0, self._root.indexOf(self._pbar))
            self._pbar.hide()
            for wdg in self._fullscreen_hide_controls():
                wdg.hide()
            self._root.setContentsMargins(0, 0, 0, 0)
            self._root.setSpacing(0)
            # 播放控制条从底部布局移到地图控件上, 成为右上角浮层
            self._pbar.setParent(self.view)
            self._pbar.setStyleSheet(
                '#mapPlayPanel { background:rgba(255,255,255,238);'
                ' border:1px solid #8fb8e0; border-radius:8px; }')
            self._pbar.layout().setContentsMargins(10, 6, 10, 6)
            self._pbar.show()
            self._fs_exit_btn.show()
            self.showFullScreen()
            self._place_fullscreen_overlays()
            QTimer.singleShot(0, self._place_fullscreen_overlays)
        else:
            self._fullscreen = False
            self._fs_exit_btn.hide()
            self._pbar.hide()
            self._pbar.setParent(self)
            self._pbar.setStyleSheet('')
            self._pbar.layout().setContentsMargins(0, 0, 0, 0)
            self._root.insertWidget(self._pbar_index, self._pbar)
            self._pbar.show()
            self._root.setContentsMargins(*self._normal_margins)
            self._root.setSpacing(self._normal_spacing)
            for wdg in self._fullscreen_hide_controls():
                wdg.show()
            multi = len(self._tracks) > 1
            self._lbl_tracks.setVisible(multi)
            self.track_combo.setVisible(multi)
            self.showNormal()
            geo = getattr(self, '_normal_geo', None)
            if geo is not None and geo.isValid():
                self.setGeometry(geo)
            self._root.activate()

    def _place_fullscreen_overlays(self):
        """全屏时把播放控制面板放在右上角、退出全屏按钮放在左上角。"""
        if not self._fullscreen:
            return
        v = self.view
        btn = self._fs_exit_btn
        btn.adjustSize()
        btn.move(max(4, 12), 10)
        btn.raise_()
        panel = self._pbar
        hint = panel.sizeHint()
        vw = max(1, v.width())
        pw = max(320, min(int(hint.width()), max(260, vw - 24)))
        ph = max(int(hint.height()), panel.minimumSizeHint().height())
        panel.resize(pw, ph)
        panel.move(max(8, vw - pw - 12), 10)
        panel.raise_()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_F11:
            self.set_fullscreen(not self._fullscreen)
            event.accept()
            return
        if event.key() == Qt.Key_Escape and self._fullscreen:
            self.set_fullscreen(False)
            event.accept()
            return
        super().keyPressEvent(event)

    # ---------------- 标题/底图/跟随 ----------------
    def _update_title(self):
        title = T('dlg_map_title')
        if self._name:
            title = f'{title} · {self._name}'
        self.setWindowTitle(title)

    def _update_pos_width(self):
        """按当前语言/字体下最长的时间+海拔文案计算信息栏固定宽度, 避免显示不全。"""
        f = QFont(self.pos_label.font())
        f.setPixelSize(12)
        f.setWeight(QFont.DemiBold)
        fm = QFontMetrics(f)
        sample_t = '#8888 \u00b7 88:88:88.888'
        samples = (T('map_now', t=sample_t),
                   T('map_now_elev', t=sample_t, alt='8888.8'),
                   T('map_now_elev', t=sample_t, alt='\u2014'),
                   T('map_now', t='\u2014'))
        w = max(fm.horizontalAdvance(s) for s in samples) + 24
        self._pos_width = max(120, int(w))
        self.pos_label.setFixedWidth(self._pos_width)
        # 固定高度: 窗口压到最小时标签也不会被纵向压扁裁字
        self.pos_label.setFixedHeight(fm.height() + 6)

    def _set_pos_text(self, text):
        """只在文案变化时更新(QWidget 文本变更会触发重排/重绘, 播放时避免无谓刷新)。"""
        if text != self.pos_label.text():
            self.pos_label.setText(text)

    def _on_base_changed(self):
        kind = self.base_combo.currentData() or 'map'
        prev = self.base_kind
        if not self.view.set_base(kind):
            self.base_combo.blockSignals(True)
            self.base_combo.setCurrentIndex(max(0, self.base_combo.findData(prev)))
            self.base_combo.blockSignals(False)
            return
        self.base_kind = kind

    def _on_fit(self):
        if len(self._tracks) > 1:
            self.view.fit_tracks()
        else:
            self.view.fit_track()

    def _on_follow_toggled(self, on):
        self.view.set_follow(on)

    def _on_track_combo(self, idx):
        if 0 <= idx < len(self._tracks):
            self.trackSelected.emit(int(idx))

    def _on_track_list_row(self):
        """下方列表「恰好选中一条」才算选中轨迹(与下拉框/点击地图一致, 不自动播放)。

        Ctrl/Shift 多选(用于右键批量移除)时不能误发 trackSelected, 否则会在
        多选过程中反复切换主界面视频, 形成选择/刷新冲突。
        """
        # Ctrl/Shift 正在做多选时不发信号(避免多选过程反复切换主界面视频)
        if QApplication.keyboardModifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            return
        rows = [self.track_list.row(it) for it in self.track_list.selectedItems()]
        if (len(rows) == 1 and self.track_list.currentRow() == rows[0]
                and 0 <= rows[0] < len(self._tracks)):
            self.trackSelected.emit(int(rows[0]))

    def _on_track_list_menu(self, pos):
        """右键菜单: 移除光标下的轨迹, 或批量移除已多选的轨迹。"""
        rows = {self.track_list.row(it) for it in self.track_list.selectedItems()}
        hit = self.track_list.itemAt(pos)
        if hit is not None and self.track_list.row(hit) not in rows:
            rows = {self.track_list.row(hit)}
        rows = sorted(r for r in rows if 0 <= r < len(self._tracks))
        if not rows:
            return
        menu = QMenu(self.track_list)
        act = menu.addAction(T('map_remove_track' if len(rows) == 1
                                else 'map_remove_tracks', n=len(rows)))
        act.triggered.connect(lambda: self.tracksRemoved.emit(rows))
        menu.exec(self.track_list.mapToGlobal(pos))

    def _color_icon(self, i, active=False):
        """列表项左侧的颜色方块, 与地图上的轨迹颜色一致(激活轨迹为红色)。"""
        pm = QPixmap(18, 18)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        color = QColor('#ff3b30') if active else QColor(self.view.track_color(i))
        p.setPen(QPen(QColor('#666666'), 1))
        p.setBrush(color)
        p.drawRoundedRect(1, 1, 16, 16, 4, 4)
        p.end()
        return QIcon(pm)

    def _sync_track_controls(self, active=0):
        """按 _tracks 重建下拉框与底部列表, 并把当前项设为 active。

        重建期间必须屏蔽两个控件的信号: 清空/新增/设置当前项都会发
        currentIndexChanged / itemSelectionChanged, 否则一次「内容刷新」会被
        误当成用户选中轨迹, 回过头去 load_video 形成选择与刷新冲突。
        """
        active = max(0, min(int(active), max(0, len(self._tracks) - 1)))
        self.track_combo.blockSignals(True)
        self.track_list.blockSignals(True)
        self.track_combo.clear()
        self.track_list.clear()
        for i, t in enumerate(self._tracks):
            label = t.get('name') or ('#%d' % (i + 1))
            self.track_combo.addItem(label, i)
            it = QListWidgetItem(label)
            it.setIcon(self._color_icon(i, i == active))
            it.setToolTip(t.get('video') or label)
            if i == active:
                f = QFont(it.font())
                f.setBold(True)
                it.setFont(f)
                it.setBackground(QBrush(QColor('#e3f1ff')))
            self.track_list.addItem(it)
        if self._tracks:
            self.track_combo.setCurrentIndex(active)
            self.track_list.setCurrentRow(active)
        self.track_combo.blockSignals(False)
        self.track_list.blockSignals(False)
        self._track_list_label.setText(T('map_track_list', n=len(self._tracks)))
        self.track_list.setToolTip(T('map_track_list_tip'))
        multi = len(self._tracks) > 1 and not self._minimal
        self._lbl_tracks.setVisible(multi)
        self.track_combo.setVisible(multi)

    def current_track_index(self):
        return self._active

    def displayed_tracks(self):
        """供主窗口核对内容是否一致(只读快照)。"""
        return list(self._tracks)

    def sync_tracks(self, tracks, active=0, refit=True):
        """内容同步: 原地替换「正在地图中显示的所有轨迹」, 不重建窗口/控件。

        由主窗口在已打开地图窗口时再次点击「在地图中查看轨迹」调用。
        不发出 trackSelected、不改变主窗口当前视频、不触发播放;
        调用方随后负责同步播放进度与蓝点位置。
        refit=False: 选中轨迹切换视频时保持当前缩放与中心, 不重置视野。
        """
        self._tracks = [{'name': t.get('name', ''), 'points': t.get('points') or [],
                        'video': t.get('video', ''), 'srt': t.get('srt', '')}
                       for t in (tracks or [])]
        self._active = max(0, min(int(active), max(0, len(self._tracks) - 1)))
        self.points = (self._tracks[self._active]['points']
                       if self._tracks else [])
        self._name = self._tracks[self._active]['name'] if self._tracks else ''
        self._update_title()
        self.view.set_tracks(self._tracks, self._active, refit=refit)
        if not self.points:
            self.view.set_points([])
            self.view.show_banner(T('map_no_track'), False, 0)
        self._sync_track_controls(self._active)
        self.stat_label.setText(T('map_stat', n=len(self.points),
                                   dist=format_distance(track_distance(self.points))))
        self.pos_label.setText(T('map_now', t='\u2014'))
        self._hint.setText(T('map_multi_hint') if len(self._tracks) > 1 else T('map_hint'))
        if refit:
            QTimer.singleShot(0, self._refit_after_switch)

    def set_active_track(self, idx, refit=True):
        """多轨迹模式下, 主界面换视频时把激活轨迹同步到对应项(不关窗/不重建控件)。

        refit=False: 仅切换激活轨迹, 保持当前缩放与中心(点击地图/列表/下拉选轨迹时).
        """
        if not self._tracks:
            return
        idx = max(0, min(int(idx), len(self._tracks) - 1))
        self._active = idx
        self._name = self._tracks[idx]['name']
        self.points = self._tracks[idx]['points']
        self.view.set_active(idx, refit=refit)
        self._update_title()
        self.stat_label.setText(T('map_stat', n=len(self.points),
                                   dist=format_distance(track_distance(self.points))))
        self.pos_label.setText(T('map_now', t='\u2014'))
        self._sync_track_controls(idx)

    # ---------------- 切换轨迹(不关窗) ----------------
    def set_track(self, points, name='', video='', refit=True):
        """单轨迹跟随模式: 主界面切换视频/字幕时原地切到新轨迹。

        同步更新 _tracks 与底部列表(始终与地图显示内容一致), 空列表显示无轨迹提示。
        """
        points = points or []
        self._name = name or ''
        self.points = points
        self._tracks = ([{'name': self._name, 'points': points,
                          'video': video or '', 'srt': ''}] if points else [])
        self._active = 0
        self._update_title()
        self.view.set_tracks(self._tracks, 0, refit=refit)
        self.view.set_points(points, refit=refit)
        self._sync_track_controls(0)
        self.stat_label.setText(T('map_stat', n=len(points),
                                   dist=format_distance(track_distance(points))))
        self.pos_label.setText(T('map_now', t='\u2014'))
        self._hint.setText(T('map_hint'))
        if not points:
            self.view.show_banner(T('map_no_track'), False, 0)
        if refit:
            QTimer.singleShot(0, self._refit_after_switch)

    def _refit_after_switch(self):
        try:
            v = self.view
            if _is_valid(v) and v.n:
                v._fitted = True
                if len(self._tracks) > 1:
                    v.fit_tracks()
                else:
                    v.fit_track()
        except RuntimeError:
            pass

    # ---------------- 播放控制联动 ----------------
    def _on_play_clicked(self):
        self.playRequested.emit()

    def _on_slider_pressed(self):
        self._scrubbing = True
        self.scrubStarted.emit()

    def _on_slider_moved(self, value):
        # 跳转统一由 valueChanged 驱动(点击滑轨/键盘/拖动都会发),
        # 避免只发 sliderMoved 或只发 valueChanged 时漏掉跳转, 也避免重复 seek。
        value = int(value)
        self._show_slider_time(value)
        # 兼容值尚未同步、但只发 sliderMoved 的情形(如键盘/程序化发射)
        if self._scrubbing and self.time_slider.value() != value:
            self.scrubMoved.emit(value)

    def _on_slider_released(self):
        self._scrubbing = False
        self.scrubEnded.emit()

    def _on_slider_value(self, value):
        value = int(value)
        if self._scrubbing:
            self.scrubMoved.emit(value)
        else:
            self.frameSeekRequested.emit(value)
        self._show_slider_time(value)

    def _show_slider_time(self, frame):
        if self._fps > 0:
            ms = max(0, int(frame)) / self._fps * 1000.0
            pb = self._playback
            self.time_label.setText(f'{format_tc_ms(ms)} / {format_tc_ms(pb["total"])}')

    def _update_play_text(self):
        text = T('btn_pause') if self._playing else T('btn_play')
        if text != self.play_btn.text():
            self.play_btn.setText(text)

    def set_playback(self, frame_index, frame_count, playing, ms, total_ms):
        """同步主界面播放状态: 播放/暂停按钮、进度条、时间显示。"""
        frame_count = max(0, int(frame_count))
        state = {'frame': int(frame_index), 'count': frame_count,
                 'playing': bool(playing), 'ms': float(ms), 'total': float(total_ms)}
        self._playing = state['playing']
        self._fps = (frame_count / (total_ms / 1000.0)) if total_ms > 0 and frame_count > 0 else 0.0
        if state == self._playback:
            return
        self._playback = state
        self._update_play_text()
        if self._scrubbing:
            return
        # 每帧只更新真正变化的部分: setRange/重复 setText 会触发滑块与标签重排重绘
        hi = max(0, frame_count - 1)
        self.time_slider.blockSignals(True)
        if self.time_slider.minimum() != 0 or self.time_slider.maximum() != hi:
            self.time_slider.setRange(0, hi)
        val = max(0, min(int(frame_index), hi)) if frame_count > 0 else 0
        if self.time_slider.value() != val:
            self.time_slider.setValue(val)
        self.time_slider.blockSignals(False)
        ttext = (f'{format_tc_ms(max(0.0, state["ms"]))} / '
                 f'{format_tc_ms(max(0.0, state["total"]))}')
        if self.time_label.text() != ttext:
            self.time_label.setText(ttext)

    def playback_state(self):
        st = dict(self._playback)
        st['fps'] = self._fps
        return st

    # ---------------- 轨迹点点击 -> 跳帧 ----------------
    def _on_point_clicked(self, idx):
        """点击轨迹上的点: 先把标记移到该点, 再请求播放器跳到对应帧。"""
        ms = self.view.point_time_ms(idx)
        if ms is None:
            return
        self.set_position(ms)
        self.seekRequested.emit(int(ms))

    def set_position(self, ms):
        """同步视频播放位置(毫秒); None 表示未加载视频/不显示。返回 marker 或 None。

        右上角同时显示当前时间码与海拔(按时间在相邻轨迹点之间插值)。
        """
        m = self.view.set_marker_time(ms)
        if m is None:
            self._set_pos_text(T('map_now', t='\u2014'))
        else:
            t = '#%d \u00b7 %s' % (m['idx'] + 1, format_tc_ms(m['ms']))
            ele = m.get('ele')
            if ele is None:
                self._set_pos_text(T('map_now_elev', t=t, alt='\u2014'))
            else:
                self._set_pos_text(T('map_now_elev', t=t, alt='%.1f' % ele))
        return m

    def current_marker(self):
        return self.view.marker_state()

    def retranslate(self):
        """界面语言切换后刷新本窗口文案。"""
        self._update_title()
        self._lbl_base.setText(T('map_base_label'))
        self.base_combo.blockSignals(True)
        self.base_combo.setItemText(self.base_combo.findData('map'), T('map_base_map'))
        self.base_combo.setItemText(self.base_combo.findData('sat'), T('map_base_sat'))
        self.base_combo.setItemText(self.base_combo.findData('osm'), T('map_base_osm'))
        self.base_combo.setItemText(self.base_combo.findData('osm_sat'), T('map_base_osm_sat'))
        self.base_combo.setToolTip(T('map_base_tip'))
        self.base_combo.setCurrentIndex(max(0, self.base_combo.findData(self.base_kind)))
        self.base_combo.blockSignals(False)
        self.fit_btn.setText(T('map_fit'))
        self.follow_btn.setText(T('map_follow'))
        self.follow_btn.setToolTip(T('map_follow_tip'))
        self._lbl_tracks.setText(T('map_tracks'))
        self._update_pos_width()
        self.stat_label.setText(T('map_stat', n=len(self.points),
                                   dist=format_distance(track_distance(self.points))))
        self._hint.setText(T('map_multi_hint') if len(self._tracks) > 1 else T('map_hint'))
        self._track_list_label.setText(T('map_track_list', n=len(self._tracks)))
        self.track_list.setToolTip(T('map_track_list_tip'))
        self._update_play_text()
        self.min_btn.setText(T('map_minimal'))
        self.fs_btn.setText(T('map_fullscreen'))
        self.fs_btn.setToolTip(T('map_fullscreen_tip'))
        self._restore_btn.setText(T('map_normal_mode'))
        self._fs_exit_btn.setText(T('map_exit_fullscreen'))
        self.prev_btn.setText(T('btn_prev'))
        self.next_btn.setText(T('btn_next'))
        if self._minimal:
            self._place_restore_btn()
        if self._fullscreen:
            self._place_fullscreen_overlays()
        if self.view.n == 0 and self.view.banner_visible():
            self.view.show_banner(T('map_no_track'), False, 0)
        self.set_position(self.view.marker['ms'] if self.view.marker else None)

    def map_state(self, callback=None):
        """地图状态: 直接返回 dict; 传入 callback 时另以单次定时器异步回调(兼容旧接口)。"""
        st = self.view.map_state()
        if callback is not None:
            QTimer.singleShot(0, lambda: callback(st))
        return st

    def done(self, r):
        self.base_kind = self.base_combo.currentData() or self.base_kind
        if getattr(self, '_fullscreen', False):
            self.set_fullscreen(False)
        try:
            self.view.shutdown()
        except RuntimeError:
            pass
        super().done(r)
