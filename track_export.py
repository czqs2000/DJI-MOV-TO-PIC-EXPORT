# -*- coding: utf-8 -*-
"""把 SRT 字幕里的 GPS 坐标点与时间码导出成 KML / GPX 轨迹文件。

只用标准库, 便于单独测试; 不依赖 mov_gps_exporter, 避免循环导入。
- KML 2.2: 只一条 LineString 轨迹(带 TimeSpan 与 SRT 时间码范围), 无逐点标注
- GPX 1.1: 一条 <trk>/<trkseg>/<trkpt>, 每点带 <time> 与 SRT 时间码
"""
import math
import re
from xml.sax.saxutils import escape

KML_NS = 'http://www.opengis.net/kml/2.2'
GPX_NS = 'http://www.topografix.com/GPX/1/1'
CREATOR = 'DJI MOV-TO-PIC EXPORT'


def format_tc(ms):
    """毫秒 -> SRT 风格时间码 HH:MM:SS.mmm。"""
    ms = max(0, int(ms))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f'{h:02d}:{m:02d}:{s:02d}.{milli:03d}'


def iso_time(shoot_dt, subsec=None):
    """EXIF 时间 'YYYY:MM:DD HH:MM:SS' -> ISO8601 UTC 'YYYY-MM-DDTHH:MM:SS.sssZ'。

    DJI SRT 的拍摄时间取自 GPS, 本身就是 UTC; 无拍摄时间时返回 None。
    """
    if not shoot_dt:
        return None
    s = shoot_dt.strip()
    if not re.match(r'^\d{4}:\d{2}:\d{2} \d{2}:\d{2}:\d{2}$', s):
        return None
    date, tm = s.split(' ')
    out = f'{date.replace(":", "-")}T{tm}'
    sub = str(subsec or '').strip()
    if sub and sub.isdigit():
        out += '.' + sub.ljust(3, '0')[:3]
    return out + 'Z'


def valid_latlon(lat, lon):
    """经纬度是否可用于地图/轨迹: 排除空值、非有限值、越界值与 (0, 0) 占位。

    DJI 部分 SRT 在未获取到 GPS 定位时会把 latitude/longitude 写成 0.000000,
    若当成真实坐标会把轨迹画到几内亚湾(非洲西海岸)并拉偏整张多轨迹地图。
    """
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return False
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return False
    if abs(lat) < 1e-6 and abs(lon) < 1e-6:
        return False
    return True


def collect_points(cues, ns='N', ew='E'):
    """从已解析的 Cue 列表提取坐标点。半球由 ns/ew 决定(与 EXIF 导出一致)。

    返回列表: [{'lat', 'lon', 'ele', 'time', 'tc'}, ...], 按字幕顺序。
    无效坐标(含 DJI 未定位时的 0,0 占位)会被跳过。
    """
    pts = []
    for c in cues:
        lat, lon = getattr(c, 'lat', None), getattr(c, 'lon', None)
        if lat is None or lon is None or not valid_latlon(lat, lon):
            continue
        pts.append({
            'lat': abs(float(lat)) * (-1 if ns == 'S' else 1),
            'lon': abs(float(lon)) * (-1 if ew == 'W' else 1),
            'ele': getattr(c, 'altitude', None),
            'time': iso_time(getattr(c, 'shoot_dt', None), getattr(c, 'subsec', None)),
            'tc': format_tc(getattr(c, 'start', 0)),
        })
    return pts


def _coord(p):
    ele = p.get('ele')
    try:
        alt = f'{float(ele):.2f}'
    except (TypeError, ValueError):
        alt = '0'
    return f"{p['lon']:.8f},{p['lat']:.8f},{alt}"


def _num(v, digits=8):
    return f'{float(v):.{digits}f}'


def _kml_placemark_lines(points, name):
    """KML 单个 Placemark 的 XML 行(单轨迹与合并导出共用)。"""
    nm = escape(str(name))
    times = [p['time'] for p in points if p.get('time')]
    tcs = [p['tc'] for p in points if p.get('tc')]
    desc = []
    if tcs:
        desc.append(f'SRT timecode: {tcs[0]} - {tcs[-1]}')
    desc.append(f'{len(points)} GPS points')
    lines = [
        '    <Placemark>',
        f'      <name>{nm}</name>',
        f'      <description>{escape(" · ".join(desc))}</description>',
    ]
    if times:
        lines += ['      <TimeSpan>', f'        <begin>{times[0]}</begin>',
                  f'        <end>{times[-1]}</end>', '      </TimeSpan>']
    lines += [
        '      <styleUrl>#flightTrack</styleUrl>',
        '      <LineString>',
        '        <tessellate>1</tessellate>',
        '        <altitudeMode>absolute</altitudeMode>',
        '        <coordinates>' + ' '.join(_coord(p) for p in points) + '</coordinates>',
        '      </LineString>',
        '    </Placemark>',
    ]
    return lines


def _kml_header_lines(name):
    return [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<kml xmlns="{KML_NS}">',
        '  <Document>',
        f'    <name>{escape(str(name))}</name>',
        '    <Style id="flightTrack">',
        '      <LineStyle><color>ff2c8fb0</color><width>2.5</width></LineStyle>',
        '    </Style>',
    ]


def build_kml(points, name):
    """KML 2.2: 只输出一条 LineString 轨迹(不再为每个坐标点建标注点)。"""
    return '\n'.join(_kml_header_lines(name) + _kml_placemark_lines(points, name)
                     + ['  </Document>', '</kml>', ''])


def build_kml_multi(segments, name):
    """一个 KML 文件里放多条轨迹, 每条一个 Placemark; segments=[(name, points)]。"""
    lines = _kml_header_lines(name)
    for seg_name, points in segments:
        lines += _kml_placemark_lines(points, seg_name)
    return '\n'.join(lines + ['  </Document>', '</kml>', ''])


def _gpx_trk_lines(points, name):
    """GPX 单条 <trk> 的 XML 行(单轨迹与合并导出共用)。"""
    nm = escape(str(name))
    lines = ['  <trk>', f'    <name>{nm}</name>', '    <trkseg>']
    for i, p in enumerate(points, 1):
        lines.append(f'      <trkpt lat="{_num(p["lat"])}" lon="{_num(p["lon"])}">')
        if p.get('ele') is not None:
            try:
                lines.append(f'        <ele>{float(p["ele"]):.2f}</ele>')
            except (TypeError, ValueError):
                pass
        if p['time']:
            lines.append(f'        <time>{p["time"]}</time>')
        lines.append(f'        <name>#{i:04d}</name>')
        lines.append(f'        <desc>SRT timecode: {escape(p["tc"])}</desc>')
        lines.append('      </trkpt>')
    return lines + ['    </trkseg>', '  </trk>']


def build_gpx(points, name):
    """GPX 1.1: 一条航迹, 每个坐标点一个 trkpt(带 UTC 时间与 SRT 时间码)。"""
    nm = escape(str(name))
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<gpx version="1.1" creator="{CREATOR}" xmlns="{GPX_NS}">',
        '  <metadata>',
        f'    <name>{nm}</name>',
        '  </metadata>',
    ]
    return '\n'.join(lines + _gpx_trk_lines(points, name) + ['</gpx>', ''])


def build_gpx_multi(segments, name):
    """一个 GPX 文件里放多条 <trk>; segments=[(name, points)]。"""
    nm = escape(str(name))
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<gpx version="1.1" creator="{CREATOR}" xmlns="{GPX_NS}">',
        '  <metadata>',
        f'    <name>{nm}</name>',
        '  </metadata>',
    ]
    for seg_name, points in segments:
        lines += _gpx_trk_lines(points, seg_name)
    return '\n'.join(lines + ['</gpx>', ''])


def build_track(points, name, fmt):
    return build_kml(points, name) if fmt == 'kml' else build_gpx(points, name)


def build_track_multi(segments, name, fmt):
    return (build_kml_multi(segments, name) if fmt == 'kml'
            else build_gpx_multi(segments, name))


def write_track(path, points, name, fmt='kml'):
    """写入 UTF-8 文件, 返回点数。"""
    text = build_track(points, name, fmt)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return len(points)


def write_tracks(path, segments, name, fmt='kml'):
    """把多条轨迹合并写入一个文件, 返回总点数; segments=[(name, points)]。"""
    text = build_track_multi(segments, name, fmt)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return sum(len(pts) for _nm, pts in segments)
