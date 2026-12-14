# -*- coding: utf-8 -*-
"""v4.8 回归: 主界面轨迹区块 / 打开文件所在位置 / 单条轨迹 / 功能介绍。"""
import os
import shutil
import sys
import xml.etree.ElementTree as ET
from dataclasses import replace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (QApplication, QGroupBox, QLabel, QListWidgetItem,
                              QMessageBox, QPushButton)
import mov_gps_exporter as mge
from mov_gps_exporter import create_app, parse_srt, ORG_NAME, APP_NAME
from i18n import T, LANGS, set_language, current_language
from dialogs import SoftwareInfoDialog
from track_export import (collect_points, build_kml, build_gpx, write_track,
                          iso_time, format_tc, KML_NS, GPX_NS)

SRT = os.path.join(HERE, 'sample_drone.srt')
MOV = os.path.join(HERE, 'sample_drone.mov')
DJI_SRT = os.path.join(ROOT, 'dist', 'DJI_0052.SRT')
OUT = os.path.join(HERE, 'v48_track_out')


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    set_language('zh')
    app, w = create_app()
    cues = parse_srt(SRT)
    pts = collect_points(cues)

    print('\n[1] 坐标点提取 / 时间码 / UTC 时间')
    check(len(cues) == 75 and len(pts) == 75, '75 条字幕全部含坐标')
    check(pts[0]['lat'] == 30.123456 and pts[0]['lon'] == 120.654321,
          '经纬度取自 SRT 且保持精度')
    check(pts[0]['ele'] == 123.45, '海拔 alt 一并提取')
    check(pts[0]['time'] == '2026-12-13T12:00:00.000Z',
          '拍摄时间转成 ISO8601 UTC')
    check(pts[0]['tc'] == '00:00:00.000' and pts[1]['tc'] == '00:00:00.040',
          'SRT 时间码按 cue.start 生成')
    check(iso_time(None) is None and iso_time('bad') is None, '无/非法时间安全降级')
    check(iso_time('2026:11:01 11:38:47', '261') == '2026-11-01T11:38:47.261Z',
          '带毫秒的 EXIF 时间转换')
    check(format_tc(61345) == '00:01:01.345', '毫秒格式化时间码')
    south = collect_points(cues, 'S', 'W')
    check(all(p['lat'] < 0 and p['lon'] < 0 for p in south),
          '南纬/西经下拉把坐标取负, 与 EXIF 半球一致')

    print('\n[2] KML 2.2: 只有一条轨迹, 无逐点标注')
    kml = build_kml(pts, 'sample_drone')
    k = ET.fromstring(kml)
    kn = {'k': KML_NS}
    check(k.tag == '{%s}kml' % KML_NS, 'KML 默认命名空间正确')
    check(k.find('.//k:Document/k:name', kn).text == 'sample_drone', 'Document 名称')
    line = k.find('.//k:LineString/k:coordinates', kn).text.split()
    check(len(line) == 75, 'LineString 含全部 75 个坐标')
    check(line[0] == '120.65432100,30.12345600,123.45',
          'coordinates 顺序为 经度,纬度,海拔')
    check(len(k.findall('.//k:Placemark', kn)) == 1, '仅一个 Placemark(一条轨迹)')
    check(not k.findall('.//k:Point', kn), '不再为每个点生成 Point 标注')
    check(not k.findall('.//k:TimeStamp', kn), '不再有逐点 TimeStamp')
    span = k.find('.//k:TimeSpan', kn)
    check(span is not None and span.find('k:begin', kn).text == pts[0]['time']
          and span.find('k:end', kn).text == pts[-1]['time'],
          '整条轨迹用 TimeSpan 记录起止 UTC 时间')
    desc = k.find('.//k:description', kn).text
    check('00:00:00.000' in desc and '00:00:02.960' in desc,
          '轨迹描述里含 SRT 时间码范围')
    check(k.find('.//k:LineString/k:altitudeMode', kn).text == 'absolute',
          '海拔用 absolute 模式')

    print('\n[3] GPX 1.1: 一条 trk')
    gpx = build_gpx(pts, 'sample_drone')
    g = ET.fromstring(gpx)
    gn = {'g': GPX_NS}
    check(g.tag == '{%s}gpx' % GPX_NS and g.attrib['version'] == '1.1',
          'GPX 1.1 命名空间与版本')
    check(len(g.findall('.//g:trk', gn)) == 1, '只有一条 trk')
    trkpts = g.findall('.//g:trk/g:trkseg/g:trkpt', gn)
    check(len(trkpts) == 75, 'trkseg 含全部 75 个 trkpt')
    check(abs(float(trkpts[0].attrib['lat']) - 30.123456) < 1e-7
          and abs(float(trkpts[0].attrib['lon']) - 120.654321) < 1e-7,
          'trkpt 的 lat/lon 属性正确')
    check(trkpts[0].find('g:ele', gn).text == '123.45', 'ele 海拔')
    check(trkpts[0].find('g:time', gn).text == '2026-12-13T12:00:00.000Z',
          'trkpt 带 UTC time')
    check(trkpts[0].find('g:name', gn).text == '#0001'
          and '00:00:00.000' in trkpts[0].find('g:desc', gn).text,
          'trkpt 名称序号 + SRT 时间码描述')
    kids = [x.tag.split('}')[-1] for x in trkpts[0]]
    check(kids == ['ele', 'time', 'name', 'desc'], '子元素顺序符合 GPX 1.1 schema')

    print('\n[4] 无拍摄时间时的降级')
    bare = [replace(c, shoot_dt=None, subsec=None) for c in cues[:3]]
    bp = collect_points(bare)
    check(all(p['time'] is None for p in bp), '无拍摄时间则不生成 time')
    bk, bg = build_kml(bp, 'bare'), build_gpx(bp, 'bare')
    check('TimeSpan' not in bk and '<time>' not in bg, 'KML/GPX 不含时间戳')
    ET.fromstring(bk); ET.fromstring(bg)
    check('00:00:00.000' in bk and '00:00:00.000' in bg, '仍保留 SRT 时间码')

    print('\n[5] 主界面「3 · 导出 GPS 轨迹」区块')
    groups = [x.title() for x in w.findChildren(QGroupBox)]
    check(T('group_export') in groups, '「2 · 导出图片设置」标题已改')
    check(T('group_track') in groups
          and groups.index(T('group_track')) > groups.index(T('group_export')),
          '轨迹是导出图片设置下方的独立区块')
    check(w.track_fmt_combo.currentData() == 'kml', '默认 KML')
    w.load_srt(SRT)
    check(T('track_stat', a=75, b=75) in w.track_stat_label.text(),
          '统计标签显示字幕/坐标点数')
    check(w.track_path_edit.text().endswith('sample_drone.kml'),
          '默认保存路径跟随当前字幕文件')
    w.track_fmt_combo.setCurrentIndex(w.track_fmt_combo.findData('gpx'))
    check(w.track_path_edit.text().endswith('sample_drone.gpx'),
          '切换格式自动改后缀')
    w.track_path_edit.setText(os.path.join(OUT, 'my_track'))
    w.track_btn.click()
    check(os.path.isfile(os.path.join(OUT, 'my_track.gpx')),
          '无扩展名路径按所选格式自动补 .gpx')
    check(T('track_ok', n=75, path=os.path.join(OUT, 'my_track.gpx'))
          == w.track_result_label.text(), '区块内显示导出结果')
    w.ew_combo.setCurrentIndex(w.ew_combo.findData('W'))
    w.track_path_edit.setText(os.path.join(OUT, 'west.gpx'))
    w.track_btn.click()
    gg = ET.fromstring(open(os.path.join(OUT, 'west.gpx'), encoding='utf-8').read())
    check(float(gg.find('.//{%s}trkpt' % GPX_NS).attrib['lon']) < 0,
          '半球沿用上方导出图片设置(西经为负)')
    w.ew_combo.setCurrentIndex(w.ew_combo.findData('E'))

    print('\n[6] 菜单项 / 打开文件所在位置')
    acts = w.menuBar().actions()
    file_items = [a.text() for a in acts[0].menu().actions() if not a.isSeparator()]
    check(T('act_export_track') in file_items, '文件菜单保留「导出 GPS 轨迹…」')
    act = next(a for a in acts[0].menu().actions()
               if a.text() == T('act_export_track'))
    check(not act.icon().isNull(), '菜单项带自绘轨迹图标')
    msgs = []
    old_info = QMessageBox.information
    QMessageBox.information = staticmethod(lambda *a, **kw: msgs.append(a[2]))
    saved_cues = w.cues
    w.cues = []
    try:
        w.export_track()
    finally:
        w.cues = saved_cues
        QMessageBox.information = old_info
    check(msgs and msgs[0] == T('track_no_srt'), '未加载字幕时给出提示')
    w.track_path_edit.setText(os.path.join(OUT, 'from_menu.gpx'))
    act.trigger()
    check(os.path.isfile(os.path.join(OUT, 'from_menu.gpx')),
          '菜单项也走主界面区块直接导出(不再弹对话框)')
    check(T('btn_open_location') in
          [b.text() for b in w.findChildren(QPushButton)],
          '素材列表区有「打开文件所在位置」按钮')
    calls = []
    old_det = mge.QProcess.startDetached
    mge.QProcess.startDetached = staticmethod(lambda *a, **kw: calls.append(a))
    QMessageBox.information = staticmethod(lambda *a, **kw: msgs.append(a[2]))
    try:
        w.file_list.clear()
        w.open_file_location()
        check(len(calls) == 0 and msgs and msgs[-1] == T('loc_no_file'),
              '无选中文件时提示')
        it = QListWidgetItem('sample.mov')
        it.setData(Qt.UserRole, os.path.abspath(MOV))
        w.file_list.addItem(it)
        w.file_list.setCurrentItem(it)
        w.open_file_location()
    finally:
        mge.QProcess.startDetached = old_det
        QMessageBox.information = old_info
    check(calls and calls[0][0] == 'explorer'
          and calls[0][1][0] == '/select,'
          and calls[0][1][1] == os.path.normpath(os.path.abspath(MOV)),
          'Windows 用 explorer /select 打开并定位文件')
    check(T('loc_opened', d=os.path.dirname(os.path.abspath(MOV)))
          == w.statusBar().currentMessage(), '状态栏提示已打开文件夹')

    print('\n[7] 软件功能介绍四项 / 七语言')
    d = SoftwareInfoDialog(w)
    stxt = ' '.join(x.text() for x in d.findChildren(QLabel))
    check(all(T('software_feature%d' % i) in stxt for i in range(1, 5)),
          '功能介绍含新增的第 4 条「导出轨迹」')
    d.close()
    for lang in LANGS:
        set_language(lang)
        check(T('act_export_track') and T('track_stat', a=1, b=1)
              and T('group_track') and T('btn_open_location')
              and T('software_feature4') and T('track_fmt_kml')
              and T('track_fmt_gpx'), f'{lang} 词条齐全')
    set_language('zh')
    check(current_language() == 'zh', '结束后恢复中文')

    print('\n[8] 真实 DJI 素材 (1550 点, 5.1K HEVC 的 SRT)')
    if os.path.isfile(DJI_SRT):
        big = parse_srt(DJI_SRT)
        bigpts = collect_points(big)
        check(len(big) == 1550 and len(bigpts) == 1550, '1550 条字幕全部提取')
        check(all(p['time'] for p in bigpts), '每个点都有 UTC 拍摄时间')
        kp = os.path.join(OUT, 'DJI_0052.kml')
        gp = os.path.join(OUT, 'DJI_0052.gpx')
        write_track(kp, bigpts, 'DJI_0052', 'kml')
        write_track(gp, bigpts, 'DJI_0052', 'gpx')
        kk = ET.fromstring(open(kp, encoding='utf-8').read())
        ET.fromstring(open(gp, encoding='utf-8').read())
        check(len(kk.findall('.//{%s}Placemark' % KML_NS)) == 1,
              '真实素材 KML 也只有一条轨迹')
        check(os.path.getsize(gp) > 100000 and os.path.getsize(kp) > 30000,
              '真实素材 KML/GPX 均可解析且有规模(KML 单轨迹更精简)')
    else:
        print('  SKIP 未找到 dist/DJI_0052.SRT')

    shutil.rmtree(OUT, ignore_errors=True)
    print('\nv4.8 轨迹区块回归测试通过。')


if __name__ == '__main__':
    main()
