# -*- coding: utf-8 -*-
"""v4.21 回归: 素材列表「清空列表」时同步清空地图窗口的轨迹列表。"""
import os
import shutil
import sys
import tempfile
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

import mov_gps_exporter as mge
from mov_gps_exporter import create_app, ORG_NAME, APP_NAME
from map_view import TileMapWidget
from i18n import T, set_language

MOV = os.path.join(HERE, 'sample_drone.mov')


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def wait_until(pred, timeout=25.0, interval=0.05):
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
            f"[latitude : {lat0 + i * 0.00005:.6f}] "
            f"[longitude : {lon0 + i * 0.00006:.6f}] "
            f"[abs_alt : {50.0 + i * 2:.1f}]</font>\n")
    return '\n'.join(blocks) + '\n'


def select_rows(w, rows):
    w.file_list.blockSignals(True)
    w.file_list.clearSelection()
    for i in rows:
        w.file_list.item(i).setSelected(True)
    w.file_list.setCurrentItem(w.file_list.item(rows[0]))
    for i in rows:
        w.file_list.item(i).setSelected(True)
    w.file_list.blockSignals(False)


def names(tracks):
    return [t['name'] for t in tracks]


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    set_language('zh')
    orig_ensure_tile = TileMapWidget._ensure_tile
    TileMapWidget._ensure_tile = lambda self, *a, **k: None
    app, w = create_app()

    tmpdir = tempfile.mkdtemp(prefix='mge_v421_')
    try:
        def clip(name, lat, lon):
            mov = os.path.join(tmpdir, name + '.mov')
            shutil.copyfile(MOV, mov)
            with open(os.path.join(tmpdir, name + '.srt'), 'w', encoding='utf-8') as f:
                f.write(make_srt(lat, lon, 6))
            return mov
        a = clip('a', 30.0, 120.0)
        b = clip('b', 31.0, 121.0)
        w.add_files([a, b])
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载首个素材并解码首帧')
        w.pause()
        check(w.file_list.count() == 2, '素材列表有 2 项')

        print('\n[1] 打开地图窗口并多选显示 2 条轨迹')
        select_rows(w, [0, 1])
        w.track_map_btn.click()
        pump(0.35)
        md = w._map_dlg
        check(md is not None and md.isVisible(), '地图窗口已打开')
        check(names(md.displayed_tracks()) == ['a', 'b'],
              f'地图轨迹列表有 2 条: {names(md.displayed_tracks())}')
        check(md.track_list.count() == 2 and md.track_combo.count() == 2,
              '地图窗口下拉框与底部列表均为 2 项')
        check(len(w._map_tracks) == 2, '主窗口地图轨迹集合为 2 条')

        print('\n[2] 清空素材列表: 地图窗口轨迹列表同步清空, 窗口保持打开')
        w.clear_files()
        pump(0.3)
        check(w.file_list.count() == 0, '素材列表已清空')
        check(w._map_tracks == [], '主窗口地图轨迹集合已清空')
        check(w._map_dlg is md and md.isVisible(), '地图窗口保持打开未关闭')
        check(md.displayed_tracks() == [], '地图窗口显示轨迹集合为空')
        check(md.track_list.count() == 0 and md.track_combo.count() == 0,
              '地图窗口底部轨迹列表与下拉框已清空')
        check(md._tracks == [] and md.points == [] and md.view.points == [],
              '地图窗口内部轨迹数据与地图绘制点已清空')
        check(md.view.n == 0, '地图视图无轨迹点数')
        check(md._hint.text() == T('map_hint'), '地图提示恢复为普通提示')
        check(not md._lbl_tracks.isVisible() and not md.track_combo.isVisible(),
              '多轨迹控件隐藏')
        check(md.track_combo.count() == 0 and md._track_list_label.text()
              == T('map_track_list', n=0), '轨迹计数标签为 0')
        check(md._name == '' and md._active == 0, '激活轨迹名/索引复位')
        check(T('dlg_map_title') == md.windowTitle(), '窗口标题去掉已清空的轨迹名')

        print('\n[3] 清空后重新加入素材并加载地图, 轨迹列表正常可用')
        w.add_files([a, b])
        check(wait_until(lambda: w.frame_index >= 0, 20), '重新加载首个素材')
        w.pause()
        select_rows(w, [0, 1])
        w.track_map_btn.click()
        pump(0.35)
        check(w._map_dlg is md and names(md.displayed_tracks()) == ['a', 'b'],
              f'重新加载后地图轨迹恢复: {names(md.displayed_tracks())}')
        check(md.track_list.count() == 2 and md.track_combo.count() == 2,
              '地图窗口列表与下拉框恢复 2 项')

        md.close()
        pump(0.3)

        print('\n[4] 地图窗口关闭时清空素材列表: 记录的地图轨迹集合同步清空')
        select_rows(w, [0, 1])
        w.track_map_btn.click()
        pump(0.35)
        md2 = w._map_dlg
        check(md2 is not None and len(w._map_tracks) == 2, '再次打开地图窗口')
        md2.close()
        pump(0.3)
        check(w._map_dlg is None, '地图窗口已关闭')
        w.clear_files()
        pump(0.2)
        check(w.file_list.count() == 0 and w._map_tracks == [],
              '关闭状态下清空素材列表也清空地图轨迹集合')
    finally:
        TileMapWidget._ensure_tile = orig_ensure_tile
        shutil.rmtree(tmpdir, ignore_errors=True)
        try:
            w.close()
        except Exception:
            pass
        app.quit()
    print('\n全部通过: v4.21 清空素材列表同步清空地图轨迹列表')


if __name__ == '__main__':
    main()
