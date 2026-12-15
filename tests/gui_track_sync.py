# -*- coding: utf-8 -*-
"""v4.14 回归: 地图底部轨迹列表 / 素材列表高亮 / 选中不自动播放 / 内容同步政策。"""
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

from mov_gps_exporter import create_app, ORG_NAME, APP_NAME
from i18n import T, LANGS, set_language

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


def select_rows(w, rows):
    w.file_list.clearSelection()
    for i in rows:
        w.file_list.item(i).setSelected(True)


def names(tracks):
    return [t['name'] for t in tracks]


def highlighted_rows(w):
    return [i for i in range(w.file_list.count())
            if w.file_list.item(i).background().style() != Qt.NoBrush]


def bg_color(w, i):
    return w.file_list.item(i).background().color().name().lower()


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    set_language('zh')
    app, w = create_app()

    tmpdir = tempfile.mkdtemp(prefix='mge_sync_')
    specs = [(30.000, 120.000, 6), (30.020, 120.020, 8),
             (30.040, 120.040, 5), (30.060, 120.060, 7)]
    paths = []
    try:
        for i, (lat, lon, n) in enumerate(specs):
            mov = os.path.join(tmpdir, 'clip_%d.mov' % i)
            shutil.copyfile(MOV, mov)
            with open(os.path.join(tmpdir, 'clip_%d.srt' % i), 'w', encoding='utf-8') as f:
                f.write(make_srt(lat, lon, n))
            paths.append(mov)
        w.add_files(paths)
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载首个素材并解码首帧')
        w.pause()

        print('\n[1] 地图页面下方的轨迹列表')
        select_rows(w, [0])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and md.isVisible(), '单轨迹地图窗口打开')
        check(md.track_list.count() == 1
              and md.track_list.item(0).text() == 'clip_0',
              '下方列表显示正在地图中显示的所有轨迹(单轨迹)')
        check(md._track_list_label.text() == T('map_track_list', n=1),
              '列表标题带轨迹条数')
        check(not md.track_list.item(0).icon().isNull()
              and md.track_list.currentRow() == 0, '列表项有颜色图标且激活项被选中')
        check(md.track_list.mapToGlobal(QPoint(0, 0)).y()
              > md.view.mapToGlobal(QPoint(0, 0)).y(),
              '列表位于地图画面下方')
        check(md.track_combo.isHidden() and md._lbl_tracks.isHidden(),
              '单轨迹时隐藏上方轨迹下拉框')
        check(md.view.map_state()['tracks'] == 1
              and names(md.displayed_tracks()) == names(w._map_tracks) == ['clip_0'],
              '列表 / 地图折线 / _map_tracks 三处数据一致')

        print('\n[2] 素材列表中高亮已加入地图的轨迹')
        check(highlighted_rows(w) == [0], '仅已加入地图的素材被高亮')
        check(T('map_added_tip') in w.file_list.item(0).toolTip(),
              '高亮项提示「已在地图中」')
        check(w.file_list.item(0).font().bold(), '当前播放项的加粗标记与高亮共存')
        w.load_video(paths[1])
        check(wait_until(lambda: w.frame_index >= 0, 20), '切换到第二个素材')
        check(names(md.displayed_tracks()) == ['clip_0', 'clip_1']
              and md.track_list.count() == 2
              and md.track_list.item(1).text() == 'clip_1',
              '播放未加入地图的轨迹时自动追加, 不替换已有轨迹')
        check(highlighted_rows(w) == [0, 1] and md.view.n == 8,
              '高亮与地图激活轨迹点数随当前视频同步')
        check(w.playing is False, '切换视频不自动播放')

        print('\n[3] 地图选中轨迹时不自动播放')
        select_rows(w, [0, 1, 3])
        w.track_map_btn.click()          # 已打开 -> 原地刷新为 3 条轨迹
        pump(0.3)
        check(w._map_dlg is md and md.track_list.count() == 3
              and md.track_combo.count() == 3, '原地刷新成 3 条轨迹(未重建窗口)')
        check(names(md.displayed_tracks()) == ['clip_0', 'clip_1', 'clip_3']
              == names(w._map_tracks), '刷新后地图列表与主窗口集合一致')
        check(md._hint.text() == T('map_multi_hint')
              and not md.track_combo.isHidden(), '提示与下拉框切到多轨迹模式')
        md.track_list.setCurrentRow(0)
        check(wait_until(lambda: os.path.basename(w.video_path) == 'clip_0.mov', 20),
              '在下方列表选中轨迹 -> 主界面切换到对应视频')
        check(w.playing is False and md.current_track_index() == 0
              and md.track_combo.currentIndex() == 0,
              '从列表选中轨迹不自动播放, 激活项/下拉框同步')
        md.track_combo.setCurrentIndex(2)
        check(wait_until(lambda: os.path.basename(w.video_path) == 'clip_3.mov', 20),
              '下拉框选中另一条轨迹 -> 切换视频')
        check(w.playing is False, '下拉框选中轨迹同样不自动播放')

        print('\n[4] 内容同步政策 / 选择与刷新冲突检查')
        spy = []
        md.trackSelected.connect(spy.append)
        old_view = md.view
        select_rows(w, [0, 2])
        w.track_map_btn.click()
        synced_msg = w.statusBar().currentMessage()
        pump(0.3)
        check(w._map_dlg is md and md.view is old_view,
              '再次点击不重建窗口/地图控件(瓦片缓存与网络管理器保留)')
        check(spy == [], '内容刷新期间不发出 trackSelected(无选择/刷新回环)')
        check(names(md.displayed_tracks()) == ['clip_0', 'clip_2']
              == names(w._map_tracks),
              '地图轨迹列表与 _map_tracks 按素材列表选择同步刷新')
        check(md.track_list.count() == 2 and md.track_combo.count() == 2
              and md.view.map_state()['tracks'] == 2, '下拉框/列表/地图折线一并刷新')
        check(md.current_track_index() == 0 and md.track_list.currentRow() == 0,
              '当前视频不在新集合里时激活第 0 条, 不改动视频')
        check(os.path.basename(w.video_path) == 'clip_3.mov' and w.playing is False,
              '刷新不改变主界面当前视频与播放状态')
        check(highlighted_rows(w) == [0, 2]
              and bg_color(w, 0) == '#a9d8ff' and bg_color(w, 2) == '#d8ecff',
              '高亮同步到新集合, 激活项底色更深')
        check(T('map_synced', n=2) in synced_msg,
              f'状态栏给出内容同步结果(实际: {synced_msg})')

        # 播放中刷新: 播放状态不会被刷新流程打断
        w.play()
        pump(0.2)
        playing_before = w.playing
        select_rows(w, [1, 2])
        w.track_map_btn.click()
        pump(0.3)
        check(w.playing == playing_before is True,
              '播放中刷新地图内容不打断播放')
        check(names(md.displayed_tracks()) == ['clip_1', 'clip_2'] and spy == [],
              '播放中刷新同样不误发选中信号')
        w.pause()

        # 单选一个不在集合里的素材 -> 刷新为单轨迹, 回到跟随模式
        select_rows(w, [1])
        w.track_map_btn.click()
        pump(0.3)
        check(names(md.displayed_tracks()) == ['clip_1']
              and md.track_list.count() == 1 and md.track_combo.isHidden()
              and md._hint.text() == T('map_hint')
              and w._map_follow_video is True,
              '单选刷新回到单轨迹跟随模式')
        check(highlighted_rows(w) == [1], '高亮收敛为单选的那一条')
        w.load_video(paths[2])
        check(wait_until(lambda: w.frame_index >= 0, 20)
              and names(md.displayed_tracks()) == ['clip_1', 'clip_2']
              and highlighted_rows(w) == [1, 2],
              '单轨迹地图里换视频同样自动追加, 高亮一起同步')

        # 多轨迹集合里换到一个不在集合中的视频: 只追加, 不能偷偷被替换
        select_rows(w, [2, 3])
        w.track_map_btn.click()
        pump(0.3)
        before = names(md.displayed_tracks())
        w.load_video(paths[0])
        check(wait_until(lambda: w.frame_index >= 0, 20), '切换到集合外的视频')
        check(names(md.displayed_tracks()) == before + ['clip_0']
              and highlighted_rows(w) == [0, 2, 3],
              f'多选集合模式下换视频只自动追加, 原有轨迹/高亮不被替换'
              f'(实际 {names(md.displayed_tracks())} / 高亮 {highlighted_rows(w)}'
              f' / 期望 {before + ["clip_0"]})')
        check(md.current_track_index() == 2 and spy == [],
              '自动追加把激活项切到新轨迹, 且不发选中信号')
        check(md.view.n == 6, '激活轨迹为 clip_0 的 6 个点')

        print('\n[5] 关闭窗口后的清理')
        md.close()
        pump(0.3)
        check(w._map_dlg is None and w._map_tracks == []
              and w._map_follow_video is True and w._map_removed == set(),
              '关闭地图窗口后清理引用与模式')
        check(highlighted_rows(w) == []
              and all(T('map_added_tip') not in w.file_list.item(i).toolTip()
                      for i in range(w.file_list.count())),
              '关闭地图窗口后清除素材列表高亮与提示')

        print('\n[6] 七语言新文案')
        for lang in LANGS:
            set_language(lang)
            for k in ('map_track_list', 'map_added_tip', 'map_synced', 'map_multi_hint',
                      'map_track_list_tip', 'map_remove_track', 'map_remove_tracks',
                      'map_tracks_removed', 'map_auto_added', 'map_drop_added',
                      'map_drop_no_track'):
                check(T(k) and not T(k).startswith(k + '|'), f'{lang}: {k} 已翻译')
            check('2' in T('map_track_list', n=2) and '3' in T('map_synced', n=3),
                  f'{lang}: 新词条占位符完整')
            check(T('map_multi_hint') and '{' not in T('map_multi_hint'),
                  f'{lang}: 多轨迹提示无残留占位符')
        set_language('zh')
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    print('\n全部通过')
    w.close()
    app.quit()


if __name__ == '__main__':
    main()
