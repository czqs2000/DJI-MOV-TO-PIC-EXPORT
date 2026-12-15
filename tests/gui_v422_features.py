# -*- coding: utf-8 -*-
"""v4.22 回归: 地图窗口全屏显示, 全屏时视频播放控件浮在右上角并同步播放。"""
import os
import shutil
import sys
import tempfile
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QEvent, QPoint, QSettings, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

import mov_gps_exporter as mge
from mov_gps_exporter import create_app, ORG_NAME, APP_NAME
from map_view import TileMapWidget, format_tc_ms
from i18n import T, LANGS, set_language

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

    tmpdir = tempfile.mkdtemp(prefix='mge_v422_')
    try:
        def clip(name, lat, lon):
            mov = os.path.join(tmpdir, name + '.mov')
            shutil.copyfile(MOV, mov)
            with open(os.path.join(tmpdir, name + '.srt'), 'w', encoding='utf-8') as f:
                f.write(make_srt(lat, lon, 8))
            return mov
        a = clip('a', 30.0, 120.0)
        b = clip('b', 31.0, 121.0)
        w.add_files([a, b])
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载首个素材并解码首帧')
        w.pause()
        select_rows(w, [0, 1])
        w.track_map_btn.click()
        pump(0.35)
        md = w._map_dlg
        check(md is not None and md.isVisible() and not md.is_minimal()
              and not md.is_fullscreen_map(), '地图窗口正常打开')

        print('\n[1] 点击「全屏显示」: 地图铺满, 播放控件独立浮到右上角')
        check(hasattr(md, 'fs_btn') and md.fs_btn.isVisible()
              and md.fs_btn.text() == T('map_fullscreen'),
              '工具栏有「全屏显示」按钮')
        before_size = md.size()
        md.fs_btn.click()
        pump(0.35)
        check(md.is_fullscreen_map() and md.isFullScreen(),
              '地图窗口进入全屏显示状态')
        check(all(not x.isVisible() for x in md._fullscreen_hide_controls()),
              '全屏时隐藏工具栏/轨迹列表/提示等普通控件')
        check(not md.min_btn.isVisible() and not md.fs_btn.isVisible(),
              '普通模式的极简/全屏按钮隐藏')
        check(md.view.width() >= md.width() - 2
              and md.view.height() >= md.height() - 2,
              f'地图控件铺满全屏窗口(view {md.view.width()}x{md.view.height()} / '
              f'dlg {md.width()}x{md.height()})')
        eb = md._fs_exit_btn
        check(eb.isVisible() and eb.parentWidget() is md.view
              and eb.text() == T('map_exit_fullscreen'),
              '全屏时地图上浮出「退出全屏」按钮')
        check(eb.geometry().left() <= 16 and eb.geometry().top() <= 16,
              f'退出全屏按钮在左上角: {eb.geometry()}')
        panel = md._pbar
        check(panel.isVisible() and panel.parentWidget() is md.view,
              '视频播放控件独立成浮层挂在地图控件上')
        check(panel.geometry().top() <= 16
              and panel.geometry().right() <= md.view.width() - 4
              and panel.geometry().right() >= md.view.width() - 24,
              f'播放控件浮层位于右上角: {panel.geometry()} / view {md.view.width()}')
        check(panel.width() >= 320, f'播放控件浮层宽度足够: {panel.width()}')
        for wdg, label in ((md.play_btn, '播放/暂停'), (md.prev_btn, '上一帧'),
                           (md.next_btn, '下一帧'), (md.time_slider, '进度条'),
                           (md.time_label, '时间码')):
            check(wdg.isVisible() and wdg.parentWidget() is panel,
                  f'{label}在全屏浮层内可见')

        print('\n[2] 全屏播放控件与主界面视频播放状态同步')
        md.set_playback(12, 120, True, 1200.0, 12000.0)
        check(md.play_btn.text() == T('btn_pause'), '播放中按钮显示「暂停」')
        check(md.time_slider.maximum() == 119 and md.time_slider.value() == 12,
              '进度条范围与当前帧同步')
        check(format_tc_ms(1200.0) in md.time_label.text()
              and format_tc_ms(12000.0) in md.time_label.text(),
              f'时间码同步: {md.time_label.text()}')
        w.play()
        check(wait_until(lambda: md.playback_state()['playing']
                         and md.playback_state()['frame'] > 0, 12),
              '主界面播放时全屏地图播放控件同步到播放状态与帧进度')
        check(md.play_btn.text() == T('btn_pause') and md.time_slider.value() > 0,
              '全屏浮层按钮/进度条随播放更新')
        w.pause()
        check(wait_until(lambda: not md.playback_state()['playing'], 5),
              '主界面暂停时全屏地图播放控件同步为暂停')

        # 缩放窗口尺寸时浮层仍贴合右上角
        vw0 = md.view.width()
        md.resize(vw0 + 100, max(400, md.view.height() + 60))
        pump(0.2)
        check(panel.geometry().right() <= md.view.width() - 4
              and panel.geometry().top() <= 16
              and (md.view.width() == vw0
                   or panel.geometry().right() >= md.view.width() - 24),
              f'窗口尺寸变化后播放浮层仍贴合右上角: {panel.geometry()} / view {md.view.width()}')

        print('\n[3] Esc 退出全屏, 恢复普通界面与播放条位置')
        QApplication.sendEvent(
            md, QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
        pump(0.3)
        check(not md.is_fullscreen_map() and not md.isFullScreen(),
              'Esc 退出地图全屏显示且窗口未关闭')
        check(not md._fs_exit_btn.isVisible(), '退出全屏后退出按钮隐藏')
        check(md._pbar.parentWidget() is md
              and md._root.indexOf(md._pbar) >= 0 and md._pbar.isVisible(),
              '播放控制条回到窗口底部布局')
        check(md.play_btn.parentWidget() is md._pbar
              and md.play_btn.isVisible() and md.time_slider.isVisible(),
              '播放控件仍可见且保持同步功能')
        check(md.min_btn.isVisible() and md.fs_btn.isVisible()
              and md.fit_btn.isVisible() and md.pos_label.isVisible()
              and md.track_list.isVisible() and md._hint.isVisible(),
              '工具栏/轨迹列表/提示等普通控件恢复显示')
        check(md.view.height() < md.height() - 20,
              '地图控件下方恢复播放条区域')
        check(abs(md.width() - before_size.width()) <= 2
              and abs(md.height() - before_size.height()) <= 2,
              f'退出全屏恢复原窗口尺寸({md.width()}x{md.height()} vs '
              f'{before_size.width()}x{before_size.height()})')

        print('\n[4] F11 / 退出全屏按钮切换全屏')
        QApplication.sendEvent(
            md, QKeyEvent(QEvent.KeyPress, Qt.Key_F11, Qt.NoModifier))
        pump(0.3)
        check(md.is_fullscreen_map(), '按 F11 进入地图全屏')
        check(md._pbar.parentWidget() is md.view and md._pbar.isVisible(),
              'F11 进入后播放浮层位于地图上')
        md._fs_exit_btn.click()
        pump(0.3)
        check(not md.is_fullscreen_map() and md.fs_btn.isVisible()
              and md._pbar.parentWidget() is md,
              '点击「退出全屏」按钮恢复普通模式')

        print('\n[5] 极简模式与全屏互斥; 主界面视频全屏时的地图状态')
        md.set_minimal(True)
        pump(0.15)
        check(md.is_minimal(), '先进入极简模式')
        md.set_fullscreen(True)
        pump(0.3)
        check(md.is_fullscreen_map() and not md.is_minimal()
              and md._pbar.parentWidget() is md.view
              and md._restore_btn.isHidden(),
              '极简模式下进入全屏会先退出极简, 播放浮层恢复在右上角')
        w.enter_video_fullscreen()
        pump(0.45)
        check(w._video_fullscreen and md.isVisible() and md.is_minimal()
              and not md.is_fullscreen_map(),
              '地图全屏时进入视频全屏: 地图退出全屏并切换为右上角极简模式')
        w.pause()
        w.exit_video_fullscreen()
        pump(0.35)
        check(not w._video_fullscreen and md.isVisible()
              and not md.is_minimal() and not md.is_fullscreen_map()
              and md._pbar.parentWidget() is md,
              '退出视频全屏后地图恢复正常模式')
        geo = md.geometry()
        w._reposition_map_dialog()
        pump(0.1)
        check(md.geometry() == geo, '普通模式下主窗口重排地图仍正常工作')

        print('\n[6] 地图全屏时主窗口不移动/缩放它, 关闭时自动退出全屏')
        md.fs_btn.click()
        pump(0.3)
        check(md.is_fullscreen_map(), '再次进入地图全屏')
        geo_fs = md.geometry()
        w._reposition_map_dialog()
        w._place_map_dialog(md)
        pump(0.1)
        check(md.geometry() == geo_fs, '地图全屏时主窗口摆放逻辑不移动/缩放地图窗口')
        md.close()
        pump(0.3)
        check(w._map_dlg is None and w._map_tracks == [],
              '地图全屏时关闭窗口正常关闭并清理引用')

        print('\n[7] 文案与七语言')
        select_rows(w, [0, 1])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and names(md.displayed_tracks()) == ['a', 'b'],
              '重新打开地图窗口')
        keys = ('map_fullscreen', 'map_exit_fullscreen', 'map_fullscreen_tip')
        for code in LANGS:
            set_language(code)
            md.retranslate()
            for k in keys:
                val = T(k)
                check(bool(val) and val != k and not val.startswith(k + '|')
                      and '|' not in val,
                      f'{code}: {k} 已翻译')
            check(md.fs_btn.text() == T('map_fullscreen')
                  and md._fs_exit_btn.text() == T('map_exit_fullscreen')
                  and md.fs_btn.toolTip() == T('map_fullscreen_tip'),
                  f'{code}: 全屏按钮/退出按钮/提示文案刷新')
        set_language('zh')
        md.close()
        pump(0.2)
    finally:
        TileMapWidget._ensure_tile = orig_ensure_tile
        shutil.rmtree(tmpdir, ignore_errors=True)
        try:
            w.close()
        except Exception:
            pass
        app.quit()
    print('\n全部通过: v4.22 地图窗口全屏显示 / 右上角播放控件浮层同步播放')


if __name__ == '__main__':
    main()
