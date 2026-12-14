# -*- coding: utf-8 -*-
"""自测: 生成示例 MOV + DJI 风格 SRT, 验证解析/时间匹配/完整 EXIF 写入。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cv2
import numpy as np

from mov_gps_exporter import (
    parse_srt, find_cue, imwrite_unicode, write_exif, read_exif_summary,
    format_ms, parse_shutter, output_name, _png_chunks,
)

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, 'sample_drone')
MOV = BASE + '.mov'
SRT = BASE + '.srt'
FPS = 25.0
N_FRAMES = 75


def make_fixtures():
    if not os.path.isfile(MOV):
        w = cv2.VideoWriter(MOV, cv2.VideoWriter_fourcc(*'mp4v'), FPS, (320, 180))
        assert w.isOpened(), 'VideoWriter 打开失败'
        for i in range(N_FRAMES):
            frame = np.full((180, 320, 3), (30, 60, 90 + i * 2), dtype=np.uint8)
            cv2.putText(frame, f'FRAME {i:03d}', (30, 100),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
            w.write(frame)
        w.release()

    if not os.path.isfile(SRT):
        lines = []
        for i in range(N_FRAMES):
            t0 = int(i / FPS * 1000)
            t1 = int((i + 1) / FPS * 1000)
            lat = 30.123456 + i * 0.00001
            lon = 120.654321 + i * 0.00002
            lines.append(str(i + 1))
            lines.append(f'{format_ms(t0).replace(".", ",")} --> {format_ms(t1).replace(".", ",")}')
            lines.append('<font size="28">FrameCnt : %d, DiffTime : 40ms' % (i + 1))
            lines.append('2026-12-13 12:00:%02d,%03d,000' % (i % 60, (i * 40) % 1000))
            # DJI 老格式: 缩放整数 fnum=280, focal_len=240, 拼错的 longtitude
            lines.append('[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] '
                         '[ct : 5600] [color_md : default] [focal_len : 240] '
                         '[latitude : %.6f] [longtitude : %.6f] [abs_alt : 123.45]</font>'
                         % (lat, lon))
            lines.append('')
        with open(SRT, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
    return MOV, SRT


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def imread_unicode(path, flags=cv2.IMREAD_UNCHANGED):
    """cv2.imread 读不了中文路径, 用原生读取 + imdecode。"""
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), flags)


def main():
    mov, srt = make_fixtures()
    print('fixtures:', os.path.basename(mov), os.path.getsize(mov), 'bytes;',
          os.path.basename(srt), os.path.getsize(srt), 'bytes')

    cues = parse_srt(srt)
    check(len(cues) == N_FRAMES, f'SRT 段数 {len(cues)}')
    c = cues[40]
    print('第 41 段:', c.time_text, 'lat', c.lat, 'lon', c.lon)
    check(c.lat is not None and c.lon is not None, 'latitude/longtitude(含 longtitude 拼写)解析')
    check(c.shoot_dt == '2026:12:13 12:00:40', f'拍摄时间 {c.shoot_dt}')
    check(c.subsec == '600', f'毫秒 {c.subsec}')
    check(c.iso == 100, 'iso')
    check(c.exposure_time == (1, 500), f'快门 ExposureTime {c.exposure_time}')
    check(abs(c.fnumber - 2.8) < 1e-9, f'光圈 f/{c.fnumber}')
    check(abs(c.exposure_bias + 0.3) < 1e-9, f'曝光补偿 EV {c.exposure_bias}')
    check(abs(c.focal_length - 24.0) < 1e-9, f'等效焦距 {c.focal_length}mm')
    check(abs(c.altitude - 123.45) < 1e-9, f'高度 {c.altitude}')
    check(c.params.get('ct') == '5600', 'ct 保留在原始参数')

    check(parse_shutter('1/1000.0') == (1, 1000), '快门 1/1000')
    check(parse_shutter('2.0') == (2000, 1000), '快门 2.0s')

    cap = cv2.VideoCapture(mov)
    assert cap.isOpened(), 'MOV 打开失败'
    fps = cap.get(cv2.CAP_PROP_FPS)
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print('视频 fps / 帧数:', fps, count)
    assert abs(fps - FPS) < 0.01 and count == N_FRAMES

    target = 40
    cap.set(cv2.CAP_PROP_POS_FRAMES, target)
    ok, frame = cap.read()
    assert ok and frame is not None
    t_ms = target / fps * 1000.0
    cue = find_cue(cues, t_ms)
    print(f'帧 {target} ({format_ms(t_ms)}) 命中区段: {cue.time_text}')
    check(cues.index(cue) == target, '帧号与 SRT 段序号一一对应')

    out = os.path.join(HERE, '中文 输出 目录')
    os.makedirs(out, exist_ok=True)
    jpg = os.path.join(out, '测试_f000040.jpg')
    imwrite_unicode(jpg, frame)
    write_exif(jpg, cue, 'N', 'E')
    s = read_exif_summary(jpg)
    print('EXIF 读回:', {k: v for k, v in s.items() if k != 'user_comment'})
    check(s['ns'] == 'N' and s['ew'] == 'E', 'N/E')
    check(abs(s['lat'] - cue.lat) < 1e-6 and abs(s['lon'] - cue.lon) < 1e-6, 'GPS 经纬度')
    check(s['datetime'] == cue.shoot_dt and s['datetime_original'] == cue.shoot_dt, 'DateTime/DateTimeOriginal')
    check(s['subsec'] == cue.subsec, 'SubSecTimeOriginal')
    check(abs(s['exposure_time'] - 1 / 500) < 1e-9, 'ExposureTime')
    check(abs(s['fnumber'] - 2.8) < 1e-9, 'FNumber')
    check(s['iso'] == 100, 'ISOSpeedRatings')
    check(abs(s['ev'] + 0.3) < 1e-9, 'ExposureBiasValue')
    check(abs(s['focal_length'] - 24.0) < 1e-9, 'FocalLength')
    check(abs(s['altitude'] - 123.45) < 1e-9, 'GPSAltitude')
    check(b'5600' in s['user_comment'] and b'color_md' in s['user_comment'], 'UserComment 保留原始遥测')

    jpg2 = os.path.join(out, '测试_SW.jpg')
    imwrite_unicode(jpg2, frame)
    write_exif(jpg2, cue, 'S', 'W')
    s2 = read_exif_summary(jpg2)
    check(s2['ns'] == 'S' and s2['ew'] == 'W', '南纬/西经写入')
    cap.release()

    # ---- 输出命名: 原始文件名_mmsstt ----
    check(output_name('DJI_0001', 1600.0) == 'DJI_0001_000160.jpg',
          '命名 1.600s -> _000160 (mm=00 ss=01 tt=60)')
    check(output_name('DJI_0001', 1600.0, 'png') == 'DJI_0001_000160.png', 'PNG 扩展名')
    check(output_name('a/b:c', 62500.0) == 'a_b_c_010250.jpg', '非法字符替换 + 1分2秒500ms')
    check(len(os.path.splitext(output_name('x', 0).split('_')[-1])[0]) == 6, '时间码固定 6 位')

    # ---- 格式与质量 ----
    jpg_hi = os.path.join(out, '质量95.jpg')
    jpg_lo = os.path.join(out, '质量30.jpg')
    imwrite_unicode(jpg_hi, frame, 'jpg', 95)
    imwrite_unicode(jpg_lo, frame, 'jpg', 30)
    check(os.path.getsize(jpg_hi) > os.path.getsize(jpg_lo), 'JPG 质量滑块生效(95 > 30 体积)')

    png_hi = os.path.join(out, '质量100.png')
    png_lo = os.path.join(out, '质量10.png')
    imwrite_unicode(png_hi, frame, 'png', 100)
    imwrite_unicode(png_lo, frame, 'png', 10)
    check(os.path.getsize(png_hi) > os.path.getsize(png_lo), 'PNG 质量滑块生效(压缩级别)')
    png_img = imread_unicode(png_hi)
    check(png_img is not None and png_img.shape[:2] == (180, 320), 'PNG 原始分辨率')
    check(np.array_equal(png_img, frame), 'PNG 画质无损(像素完全一致)')

    # ---- PNG 的 EXIF (eXIf chunk) ----
    png_ex = os.path.join(out, '测试_PNG_EXIF.png')
    imwrite_unicode(png_ex, frame, 'png', 95)
    write_exif(png_ex, cue, 'S', 'W', 'png')
    s3 = read_exif_summary(png_ex)
    print('PNG EXIF 读回:', {k: v for k, v in s3.items() if k != 'user_comment'})
    check(s3['ns'] == 'S' and s3['ew'] == 'W', 'PNG eXIf N/S E/W')
    check(abs(s3['lat'] - cue.lat) < 1e-6 and abs(s3['lon'] - cue.lon) < 1e-6, 'PNG eXIf GPS')
    check(s3['datetime'] == cue.shoot_dt and s3['subsec'] == cue.subsec, 'PNG eXIf 拍摄时间')
    check(abs(s3['exposure_time'] - 1 / 500) < 1e-9 and abs(s3['fnumber'] - 2.8) < 1e-9,
          'PNG eXIf 快门/光圈')
    check(s3['iso'] == 100 and abs(s3['ev'] + 0.3) < 1e-9
          and abs(s3['focal_length'] - 24.0) < 1e-9, 'PNG eXIf ISO/EV/焦距')
    with open(png_ex, 'rb') as f:
        raw = f.read()
    types = [t.decode('ascii') for _p, t, _d, _e in _png_chunks(raw)]
    check(types.count('eXIf') == 1 and types.index('eXIf') < types.index('IDAT'),
          f'eXIf 唯一且位于 IDAT 之前: {types}')
    check(imread_unicode(png_ex) is not None, '写入 EXIF 后 PNG 仍可正常解码')
    write_exif(png_ex, cue, 'N', 'E', 'png')     # 覆盖写
    with open(png_ex, 'rb') as f:
        raw = f.read()
    types = [t.decode('ascii') for _p, t, _d, _e in _png_chunks(raw)]
    check(types.count('eXIf') == 1 and read_exif_summary(png_ex)['ns'] == 'N',
          '重复写入替换 eXIf 而非累加')
    print('\n全部自测通过。')


if __name__ == '__main__':
    main()
