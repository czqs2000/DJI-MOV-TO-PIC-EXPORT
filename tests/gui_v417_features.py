# -*- coding: utf-8 -*-
"""v4.17 回归: 视频全屏播放(+轨迹窗口右上角) / 双击素材开图播放 /
地图选轨迹不缩放 / 多轨迹加载进度提示。"""
import os
import shutil
import sys
import tempfile
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtWidgets import QApplication

import mov_gps_exporter as mge
from mov_gps_exporter import create_app, ORG_NAME, APP_NAME
from map_view import TileMapWidget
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
            f"[latitude : {lat0 + i * 0.00005:.6f}] [longtitude : {lon0 + i * 0.00006:.6f}] "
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


def basename(path):
    return os.path.basename(path) if path else ''


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    set_language('zh')
    # 本测试只验证交互/进度逻辑, 不发起瓦片网络请求(离屏并发网络回调易引发平台噪声)
    orig_ensure_tile = TileMapWidget._ensure_tile
    TileMapWidget._ensure_tile = lambda self, *a, **k: None
    app, w = create_app()

    tmpdir = tempfile.mkdtemp(prefix='mge_v417_')
    specs = [(30.000, 120.000, 6), (30.020, 120.020, 8), (30.040, 120.040, 5),
             (30.060, 120.060, 7), (30.080, 120.080, 9), (30.100, 120.100, 6),
             (30.120, 120.120, 8), (30.140, 120.140, 5), (30.160, 120.160, 7),
             (30.180, 120.180, 9)]
    paths = []
    try:
        for i, (lat, lon, n) in enumerate(specs):
            mov = os.path.join(tmpdir, 'clip_%d.mov' % i)
            shutil.copyfile(MOV, mov)
            with open(os.path.join(tmpdir, 'clip_%d.srt' % i), 'w',
                      encoding='utf-8') as f:
                f.write(make_srt(lat, lon, n))
            paths.append(mov)
        w.add_files(paths)
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载首个素材并解码首帧')
        w.pause()

        print('\n[1] 视频全屏播放按钮 / 全屏时轨迹窗口移到屏幕右上角')
        check(hasattr(w, 'fullscreen_btn') and w.fullscreen_btn.text() == T('btn_fullscreen'),
              '播放控制条有「全屏播放」按钮')
        check(w.fullscreen_btn.isVisible() and w.fullscreen_btn.isEnabled(),
              '全屏播放按钮可见可用')
        select_rows(w, [0])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and md.isVisible(), '先打开地图窗口')
        md.resize(600, 450)
        pump(0.1)
        w.pause()
        check(w.playing is False, '进入全屏前处于暂停')
        w.fullscreen_btn.click()
        pump(0.4)
        b = w.fullscreen_btn
        check(w._video_fullscreen is True and w.isFullScreen(),
              f'点击按钮进入视频全屏(full={w.isFullScreen()})')
        check(w.playing is True, '点击「全屏播放」开始播放视频')
        check(b.text() == T('btn_fullscreen_exit'),
              '全屏时按钮文案变为「退出全屏」')
        check(not w.menuBar().isVisible() and not w.statusBar().isVisible(),
              '全屏时隐藏菜单栏与状态栏')
        check(all(not wdg.isVisible() for wdg in w._fs_hide_widgets),
              '全屏时隐藏素材列表/导出设置/字幕信息等界面区块')
        check(w.video_label.isVisible()
              and w.video_label.width() >= w.width() - 2
              and w.video_label.height() >= int(w.height() * 0.8),
              f'全屏时播放画面铺满窗口({w.video_label.width()}x{w.video_label.height()})')
        avail = (w.screen() or QApplication.primaryScreen()).availableGeometry()
        dg = md.frameGeometry()
        check(avail.contains(dg), f'全屏时地图窗口完整在屏幕内: {dg}')
        check(dg.top() == avail.top() + 12
              and dg.right() == avail.right() - 12,
              f'全屏时轨迹窗口自动移到屏幕右上角(geo={dg}, avail={avail})')
        pump(0.2)
        check(md.frameGeometry().top() == avail.top() + 12
              and md.frameGeometry().right() == avail.right() - 12,
              '全屏摆放稳定不被后续重排覆盖(右上角)')
        # 全屏中切换语言, 按钮仍保持「退出全屏」译文
        w.apply_language('en')
        check(w.fullscreen_btn.text() == T('btn_fullscreen_exit'),
              '全屏中切换语言按钮文案正确')
        w.apply_language('zh')
        # 退出全屏恢复界面
        w.fullscreen_btn.click()
        pump(0.4)
        check(w._video_fullscreen is False and not w.isFullScreen(),
              '再次点击退出全屏')
        check(w.fullscreen_btn.text() == T('btn_fullscreen'),
              '退出全屏后按钮文案恢复')
        check(w.menuBar().isVisible() and w.statusBar().isVisible()
              and all(wdg.isVisible() for wdg in w._fs_hide_widgets),
              '退出全屏后界面区块全部恢复显示')
        check(md.isVisible(), '退出全屏后地图窗口仍打开')
        # 全屏状态下打开地图窗口同样直接放到右上角
        w.pause()
        md.close()
        pump(0.3)
        check(w._map_dlg is None, '关闭地图窗口')
        w.fullscreen_btn.click()
        pump(0.4)
        check(w._video_fullscreen and w.isFullScreen(), '再次进入全屏播放')
        select_rows(w, [0])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and md.isVisible(), '全屏状态下打开地图窗口')
        dg = md.frameGeometry()
        check(dg.top() == avail.top() + 12
              and dg.right() == avail.right() - 12,
              f'全屏时新弹出的地图窗口也在屏幕右上角(geo={dg})')
        w.fullscreen_btn.click()
        pump(0.3)
        w.pause()
        md.close()
        pump(0.3)

        print('\n[2] 主页面素材列表双击视频 -> 打开轨迹窗口并播放')
        select_rows(w, [0])
        w.load_video(paths[0])
        check(wait_until(lambda: w.frame_index >= 0, 20), '准备: 当前为 clip_0')
        w.pause()
        # 先多选，验证双击会收敛为被双击的那一条
        w.file_list.clearSelection()
        w.file_list.item(0).setSelected(True)
        w.file_list.item(1).setSelected(True)
        w.file_list.itemDoubleClicked.emit(w.file_list.item(1))
        pump(0.2)
        md = w._map_dlg
        check(md is not None and md.isVisible(), '双击素材自动打开轨迹窗口')
        check(w.video_path == paths[1] and w.playing is True,
              '双击后加载并开始播放该视频')
        sel = w.file_list.selectedItems()
        check(len(sel) == 1 and sel[0] is w.file_list.item(1),
              '双击时选择收敛为被双击的素材')
        check(names(md.displayed_tracks()) == ['clip_1']
              and md.current_track_index() == 0 and md.view.n == 8,
              '地图只显示双击视频对应的轨迹(clip_1)')
        check(wait_until(lambda: w.frame_index >= 0, 20), '双击播放的视频成功解码首帧')
        check(w.playing is True and w.play_btn.text() == T('btn_pause'),
              '双击后处于播放状态且主界面按钮为暂停')
        w.pause()
        # 地图窗口已打开时双击另一条 -> 原地刷新并播放
        old_md = md
        w.file_list.itemDoubleClicked.emit(w.file_list.item(2))
        pump(0.2)
        check(wait_until(lambda: basename(w.video_path) == 'clip_2.mov', 20),
              '双击第二条素材切换视频')
        check(w._map_dlg is old_md and old_md.isVisible(),
              '已打开地图窗口时不重建窗口')
        check(names(old_md.displayed_tracks()) == ['clip_2']
              and old_md.view.n == 5, '地图内容刷新为双击视频的轨迹')
        check(w.playing is True, '再次双击同样自动播放')
        check(wait_until(lambda: w.frame_index >= 0, 20), '第二条视频解码首帧')
        w.pause()

        print('\n[3] 轨迹窗口地图上选中轨迹不缩放')
        select_rows(w, [0, 1, 2])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and names(md.displayed_tracks()) == ['clip_0', 'clip_1', 'clip_2'],
              '准备: 地图显示 3 条轨迹')
        md.fit_btn.click()
        pump(0.1)
        md.follow_btn.setChecked(False)
        md.view.zoom_center(-1)       # 缩到比适配更小的级别(若被重适配会明显变化)
        md.view._pan_pixels(13, -9)
        md.view.update()
        pump(0.05)
        active = md.current_track_index()
        target = None
        for ti in range(len(md._tracks)):
            if ti == active:
                continue
            for p in md.view.track_screen_points(ti):
                q = QPoint(int(round(p[0])), int(round(p[1])))
                if (15 <= q.x() < md.view.width() - 15
                        and 15 <= q.y() < md.view.height() - 15
                        and md.view.nearest_track_at(q)[0] == ti):
                    target = (ti, q)
                    break
            if target:
                break
        check(target is not None, '找到视野内非激活轨迹的可点击点')
        ti, q = target
        z0 = md.view.zoom
        c0 = (md.view._clat, md.view._clon)
        fits = []
        orig_fit = md.view._fit_dpts

        def spy_fit(dpts):
            fits.append(len(dpts))
            return orig_fit(dpts)
        md.view._fit_dpts = spy_fit
        expect_video = md._tracks[ti]['video']
        md.view._handle_click(q)
        ok = wait_until(lambda: basename(w.video_path) == basename(expect_video), 20)
        pump(0.3)
        check(ok, f'点击地图轨迹切换到第 {ti} 条轨迹的视频')
        check(md.current_track_index() == ti and md.view.track_idx == ti
              and md.track_combo.currentIndex() == ti
              and md.track_list.currentRow() == ti,
              '激活轨迹同步到下拉框/列表/地图折线')
        check(md.view.zoom == z0,
              f'选中轨迹后地图缩放级别不变({z0} -> {md.view.zoom})')
        check(abs(md.view._clat - c0[0]) < 1e-9 and abs(md.view._clon - c0[1]) < 1e-9,
              '选中轨迹后地图中心不变(无适配/重置视野)')
        check(fits == [], f'选中轨迹过程中未调用缩放/适配计算(fits={fits})')
        check(w.playing is False, '选中轨迹不自动播放')
        # 下拉框选中同样保持视野
        other = 0 if ti != 0 else 1
        md.track_combo.setCurrentIndex(other)
        ok = wait_until(lambda: basename(w.video_path)
                        == basename(md._tracks[other]['video']), 20)
        pump(0.25)
        check(ok and md.view.zoom == z0 and fits == []
              and abs(md.view._clat - c0[0]) < 1e-9,
              '下拉框选中轨迹同样不缩放/不重置视野')
        check(w.playing is False, '下拉框选中轨迹同样不自动播放')

        print('\n[4] 多选轨迹点击「在地图中查看轨迹」显示加载提示与进度')
        md.close()
        pump(0.3)
        check(w._map_dlg is None, '准备: 关闭地图窗口')
        created = []
        OrigDialog = mge.TrackLoadDialog

        class SpyDialog(OrigDialog):
            def __init__(self, total, parent=None):
                super().__init__(total, parent)
                self.history = []
                self.was_shown = False
                self.was_finished = False
                created.append(self)

            def set_progress(self, step, text=None):
                self.history.append((int(step), text))
                super().set_progress(step, text)

            def show_loading(self):
                super().show_loading()
                self.was_shown = self.isVisible()

            def finish(self):
                super().finish()
                self.was_finished = True

        mge.TrackLoadDialog = SpyDialog
        try:
            select_rows(w, list(range(10)))
            w.track_map_btn.click()
            pump(0.2)
            md = w._map_dlg
            check(md is not None and md.isVisible(), '多选 10 条打开地图窗口')
            check(len(created) == 1, f'多选加载创建 1 个进度提示框(实际 {len(created)})')
            d = created[0]
            check(d.total == 10 and d.bar.maximum() == 11,
                  '进度条范围为 轨迹数+生成步骤')
            check(d.was_shown and d.was_finished,
                  '加载时显示提示框, 加载完成后关闭')
            check(len(d.history) == 11, f'逐条刷新进度共 11 步(实际 {len(d.history)})')
            steps = [s for s, _ in d.history]
            check(steps == list(range(10)) + [11],
                  f'进度值随每条轨迹递增并给出生成步骤: {steps}')
            first_text = d.history[0][1] or ''
            check('1/10' in first_text and 'clip_0' in first_text
                  and first_text == T('map_loading_tracks', i=1, n=10, name='clip_0'),
                  f'提示框显示加载进度与当前文件名: {first_text}')
            seen = [(t or '') for _, t in d.history[:-1]]
            check(all(('%d/10' % (i + 1)) in seen[i] and ('clip_%d' % i) in seen[i]
                      for i in range(10)),
                  '每条轨迹加载前更新 1/10 ~ 10/10 进度文案')
            check(d.history[-1][1] == T('map_loading_build'),
                  '解析完成后提示正在生成地图轨迹')
            check(d.windowTitle() == T('map_loading_title'),
                  '提示框标题为正在加载轨迹')
            check(names(md.displayed_tracks()) == ['clip_%d' % i for i in range(10)]
                  and md.track_list.count() == 10,
                  '10 条轨迹全部加载到地图窗口')
            check(QApplication.activeModalWidget() is None,
                  '加载完成后进度提示框已关闭(无残留模态框)')
            # 地图已打开时再次多选刷新也要进度提示
            select_rows(w, [2, 3, 4, 5, 6, 7])
            w.track_map_btn.click()
            pump(0.2)
            check(w._map_dlg is md and len(created) == 2
                  and names(md.displayed_tracks())
                  == ['clip_2', 'clip_3', 'clip_4', 'clip_5', 'clip_6', 'clip_7'],
                  '已打开地图时多选刷新同样显示进度并同步内容')
            d2 = created[1]
            check(d2.total == 6 and d2.was_shown and d2.was_finished
                  and (d2.history[0][1] or '').find('1/6') >= 0
                  and 'clip_2' in (d2.history[0][1] or '')
                  and d2.history[-1][1] == T('map_loading_build'),
                  '刷新时进度提示从 1/6 走到生成地图步骤')
            # 单条选择不需要进度提示框
            select_rows(w, [0])
            w.track_map_btn.click()
            pump(0.2)
            check(len(created) == 2 and names(md.displayed_tracks()) == ['clip_0'],
                  '单条轨迹直接加载, 不弹进度提示框')
        finally:
            mge.TrackLoadDialog = OrigDialog
        md.close()
        pump(0.2)

        print('\n[5] 七语言新文案')
        zh_btn = T('btn_fullscreen')
        for lang in LANGS:
            set_language(lang)
            for k in ('btn_fullscreen', 'btn_fullscreen_exit', 'map_loading_title',
                      'map_loading_build'):
                val = T(k)
                check(val and val != k and not val.startswith(k + '|')
                      and '{' not in val, f'{lang}: {k} 已翻译且无占位符')
            txt = T('map_loading_tracks', i=2, n=5, name='abc')
            check('2' in txt and '5' in txt and 'abc' in txt and '{' not in txt,
                  f'{lang}: map_loading_tracks 占位符完整')
        set_language('zh')
        check(T('btn_fullscreen') == zh_btn, '恢复中文界面')
        TileMapWidget._ensure_tile = orig_ensure_tile
    finally:
        TileMapWidget._ensure_tile = orig_ensure_tile
        shutil.rmtree(tmpdir, ignore_errors=True)

    print('\n全部通过')
    w.close()
    app.quit()


if __name__ == '__main__':
    main()
