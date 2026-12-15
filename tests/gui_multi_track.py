# -*- coding: utf-8 -*-
"""v4.12 回归: 多轨迹地图 / 空格键 / 固定位置信息栏 / 轨迹批量导出(合并·分别)。"""
import os
import shutil
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QEvent, QPoint, QRect, QSettings, Qt
from PySide6.QtGui import QFont, QFontMetrics, QKeyEvent, QShortcut
from PySide6.QtWidgets import (QApplication, QAbstractItemView, QGroupBox,
                              QListWidgetItem)

from mov_gps_exporter import create_app, ORG_NAME, APP_NAME
from i18n import T, LANGS, set_language
from track_export import KML_NS, GPX_NS

MOV = os.path.join(HERE, 'sample_drone.mov')


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def wait_until(pred, timeout=25.0, interval=0.1):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        QApplication.processEvents()
        if pred():
            return True
        time.sleep(interval)
    return False


def pump(seconds):
    t0 = time.monotonic()
    while time.monotonic() - t0 < seconds:
        QApplication.processEvents()
        time.sleep(0.02)


def _srt_tc(ms):
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{milli:03d}'


def make_srt(lat0, lon0, n, step_ms=40):
    blocks = []
    for i in range(n):
        t0 = i * step_ms
        blocks.append(
            f"{i + 1}\n{_srt_tc(t0)} --> {_srt_tc(t0 + step_ms)}\n"
            f'<font size="28">FrameCnt : {i + 1}, DiffTime : {step_ms}ms\n'
            f"2026-12-13 12:00:00,000,000\n"
            f"[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] "
            f"[color_md : default] [focal_len : 240] "
            f"[latitude : {lat0 + i * 0.00005:.6f}] [longtitude : {lon0 + i * 0.00006:.6f}] "
            f"[abs_alt : {50.0 + i * 2:.1f}]</font>\n")
    return '\n'.join(blocks) + '\n'


def key_space(widget):
    QApplication.sendEvent(widget, QKeyEvent(QEvent.KeyPress, Qt.Key_Space,
                                            Qt.NoModifier))
    QApplication.processEvents()


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    set_language('zh')
    app, w = create_app()

    print('\n[1] 入口位置 / 多选 / 空格键 / 信息栏固定')
    # 「在地图中查看轨迹」按钮已移入素材列表区块
    box = w.track_map_btn.parentWidget()
    check(isinstance(box, QGroupBox) and box.findChild(type(w.file_list)) is w.file_list,
          '「在地图中查看轨迹」按钮位于素材列表区块内')
    check(w.track_map_btn.text() == T('track_btn_map'), '按钮文案不变')
    check(w.file_list.selectionMode() == QAbstractItemView.ExtendedSelection,
          '素材列表为可多选模式(ExtendedSelection)')

    # 3 个带各自 SRT 的素材
    tmpdir = tempfile.mkdtemp(prefix='mge_multi_')
    specs = [(30.000, 120.000, 6), (30.020, 120.020, 8), (30.040, 120.040, 5)]
    paths = []
    for i, (lat, lon, n) in enumerate(specs):
        mov = os.path.join(tmpdir, 'clip_%d.mov' % i)
        shutil.copyfile(MOV, mov)
        with open(os.path.join(tmpdir, 'clip_%d.srt' % i), 'w', encoding='utf-8') as f:
            f.write(make_srt(lat, lon, n))
        paths.append(mov)
    try:
        w.add_files(paths)
        ok = wait_until(lambda: w.frame_index >= 0, 20)
        check(ok and os.path.basename(w.video_path) == 'clip_0.mov', '加载首个素材')
        for i in range(3):
            w.file_list.item(i).setSelected(True)
        check(len(w._selected_video_paths()) == 3, '素材列表可同时选中 3 个文件')
        segs = w._track_segments(paths)
        check([s['name'] for s in segs] == ['clip_0', 'clip_1', 'clip_2']
              and [len(s['points']) for s in segs] == [6, 8, 5],
              '逐条读取各自同名 SRT 的轨迹点')

        w.pause()
        key_space(w)
        check(w.playing is True, '主界面空格键开始播放')
        key_space(w)
        check(w.playing is False, '主界面空格键暂停')

        print('\n[2] 多轨迹地图 / 选中轨迹同步切换视频')
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and md.isVisible(), '多选后打开多轨迹地图窗口')
        check(md.map_state()['tracks'] == 3 and md.track_combo.count() == 3,
              '地图同时显示 3 条轨迹并有轨迹选择框')
        check(md._hint.text() == T('map_multi_hint'), '提示文案切换为多轨迹说明')
        check(md.view.track_color(0) != md.view.track_color(1)
              and len(md.view._track_dpts) == 3, '每条轨迹用不同颜色并各自投影')
        fp = QFont(md.pos_label.font())
        fp.setPixelSize(12)
        fp.setWeight(QFont.DemiBold)
        fm_pos = QFontMetrics(fp)
        need_w = fm_pos.horizontalAdvance(T('map_now_elev', t='#8888 \u00b7 88:88:88.888',
                                            alt='8888.8'))
        check(md.pos_label.width() == md._pos_width
              and md.pos_label.width() >= need_w
              and bool(md.pos_label.alignment() & Qt.AlignRight),
              f'右上角信息栏按字体固定足够宽度且右对齐(width={md.pos_label.width()}, need={need_w})')
        geo0 = md.pos_label.geometry()
        md.set_position(0)
        pump(0.05)
        md.set_position(1234)
        pump(0.05)
        check(md.pos_label.geometry() == geo0,
              '播放中字符串长短变化时信息栏位置不变')
        check(T('map_elev') in md.pos_label.text(), '信息栏仍显示海拔')

        # 地图窗口获得焦点时空格键同样联动主界面
        w.pause()
        key_space(md)
        check(w.playing is True, '地图窗口焦点时空格键开始播放主界面视频')
        key_space(md)
        check(w.playing is False, '地图窗口焦点时空格键暂停')

        # 点击其它颜色轨迹 -> 切换并播放对应视频
        selected = []
        md.trackSelected.connect(selected.append)
        md.fit_btn.click()
        pump(0.1)
        sp = md.view.track_screen_points(1)
        pt = QPoint(int(round(sp[0][0])), int(round(sp[0][1])))
        check(0 <= pt.x() < md.view.width() and 0 <= pt.y() < md.view.height(),
              '第二条轨迹的点在视野内')
        md.view._handle_click(pt)
        pump(0.2)
        check(selected == [1], '点击其它颜色轨迹发出选中信号')
        ok = wait_until(lambda: os.path.basename(w.video_path) == 'clip_1.mov', 20)
        check(ok and w.playing is False,
              '主界面同步切换到该轨迹的视频, 但不自动播放')
        check(md.map_state()['track'] == 1 and md.track_combo.currentIndex() == 1,
              '地图激活轨迹与下拉框同步')
        check(md.isVisible() and w._map_dlg is md, '切换视频时地图窗口不关闭')
        check(len(w._selected_video_paths()) == 3, '切换视频后列表多选状态保留')

        # 下拉框选中第三条轨迹
        md.track_combo.setCurrentIndex(2)
        ok = wait_until(lambda: os.path.basename(w.video_path) == 'clip_2.mov', 20)
        check(ok and md.map_state()['track'] == 2,
              '地图窗口下拉选中轨迹时同步切换视频')

        print('\n[3] 批量导出: 合并 / 分别')
        w.pause()
        w.track_fmt_combo.setCurrentIndex(w.track_fmt_combo.findData('kml'))
        w.track_mode_combo.setCurrentIndex(w.track_mode_combo.findData('merge'))
        merged = os.path.join(tmpdir, 'merged.kml')
        w.track_path_edit.setText(merged)
        w.track_btn.click()
        check(os.path.isfile(merged) and T('track_merge_ok', n=3, p=19, path=merged)
              in w.track_result_label.text(), '合并模式导出并给出结果提示')
        with open(merged, encoding='utf-8') as f:
            root = ET.fromstring(f.read())
        marks = root.findall('{%s}Document/{%s}Placemark' % (KML_NS, KML_NS))
        coords = [m.find('{%s}LineString/{%s}coordinates' % (KML_NS, KML_NS))
                  for m in marks]
        check(len(marks) == 3 and all(c is not None for c in coords),
              '合并 KML 含 3 个 Placemark(每条轨迹一个)')
        check(sum(len(c.text.split()) for c in coords) == 19,
              '合并 KML 点数为 6+8+5=19')

        w.track_fmt_combo.setCurrentIndex(w.track_fmt_combo.findData('gpx'))
        w.track_mode_combo.setCurrentIndex(w.track_mode_combo.findData('separate'))
        w.track_path_edit.setText(os.path.join(tmpdir, 'ignored.gpx'))
        w.track_btn.click()
        outs = [os.path.join(tmpdir, 'clip_%d.gpx' % i) for i in range(3)]
        check(all(os.path.isfile(p) for p in outs)
              and T('track_sep_ok', n=3, p=19, d=tmpdir) in w.track_result_label.text(),
              '分别模式导出 3 个轨迹文件')
        counts = []
        for p in outs:
            with open(p, encoding='utf-8') as f:
                r = ET.fromstring(f.read())
            counts.append(len(r.findall('{%s}trk/{%s}trkseg/{%s}trkpt'
                                        % (GPX_NS, GPX_NS, GPX_NS))))
        check(counts == [6, 8, 5], f'各文件的轨迹点数正确: {counts}')
        merged_gpx = os.path.join(tmpdir, 'merged.gpx')
        w.track_mode_combo.setCurrentIndex(w.track_mode_combo.findData('merge'))
        w.track_path_edit.setText(merged_gpx)
        w.track_btn.click()
        with open(merged_gpx, encoding='utf-8') as f:
            r = ET.fromstring(f.read())
        check(len(r.findall('{%s}trk' % GPX_NS)) == 3,
              '合并 GPX 含 3 条 trk')

        print('\n[4] 七语言新文案 / 设置记忆')
        for lang in LANGS:
            set_language(lang)
            for k in ('track_mode', 'track_mode_merge', 'track_mode_separate',
                      'track_batch_hint', 'track_merge_ok', 'track_sep_ok',
                      'map_tracks', 'map_multi_hint'):
                check(T(k) and not T(k).startswith(k + '|'), f'{lang}: {k} 已翻译')
            check('{n}' in T('track_merge_ok') and '{p}' in T('track_merge_ok')
                  and '{d}' in T('track_sep_ok'), f'{lang}: 批量结果占位符完整')
        set_language('zh')
        w._save_settings()
        check(w.settings.value('track_mode') == 'merge', '批量方式写入设置')

        print('\n[5] 多选打开地图窗口时导出图片仍可用(按钮不被遮挡)')
        w.showMaximized()
        pump(0.8)                       # changeEvent 触发地图窗口重新摆放
        md = w._map_dlg
        check(md is not None and md.isVisible(), '最大化后多轨迹地图窗口仍打开')
        w._place_map_dialog(md)
        pump(0.2)
        dg = md.frameGeometry()
        ep = w.export_btn.mapToGlobal(QPoint(0, 0))
        erect = QRect(ep.x(), ep.y(), w.export_btn.width(), w.export_btn.height())
        check(dg.intersected(erect).isEmpty(),
              f'地图窗口不遮挡「导出当前帧」按钮(map={dg}, btn={erect})')
        check(w.export_btn.isEnabled() and w.export_btn.isVisible(),
              '多选且地图窗口打开时导出按钮仍启用')
        check(QApplication.activeModalWidget() is None,
              '地图窗口为非模态, 主界面未被模态框禁用')
        pics = os.path.join(tmpdir, 'pics')
        w.out_dir_edit.setText(pics)
        w.pause()
        w.export_btn.click()
        pump(0.2)
        made = [f for f in os.listdir(pics) if f.lower().endswith(('.jpg', '.png'))] \
            if os.path.isdir(pics) else []
        check(len(made) == 1 and made[0].startswith(os.path.splitext(
            os.path.basename(w.video_path))[0]),
            f'多选+地图窗口打开时点击导出按钮成功出图: {made}')
        check(T('status_exported', path=os.path.join(pics, made[0]), ext='JPG',
                q=w.quality_slider.value(), bits='')[:10] in w.statusBar().currentMessage()
              or made[0] in w.statusBar().currentMessage(), '状态栏给出导出结果')

        md.close()
        pump(0.2)
        check(w._map_dlg is None and w._map_tracks == [], '关闭多轨迹地图窗口后清理引用')
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    print('\n全部通过')
    w.close()
    app.quit()


if __name__ == '__main__':
    main()
