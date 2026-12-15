# -*- coding: utf-8 -*-
"""v4.15 回归: 放大轨迹列表 / 播放时自动追加 / 右键移除(可多选) / 素材列表拖拽加入。"""
import os
import shutil
import sys
import tempfile
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QDropEvent, QDragEnterEvent, QDragMoveEvent
from PySide6.QtWidgets import QAbstractItemView, QApplication, QMenu

import map_view
from mov_gps_exporter import create_app, ORG_NAME, APP_NAME
from map_view import MIME_MAP_TRACKS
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


def menu_actions_at(dlg, pos):
    """用 QMenu 子类拦截 exec(模态菜单会卡住 offscreen 测试), 返回右键菜单动作。"""
    captured = []

    class CaptureMenu(QMenu):
        def exec(self, *a, **k):
            captured.append(list(self.actions()))
            return None

    orig = map_view.QMenu
    map_view.QMenu = CaptureMenu
    try:
        dlg.track_list.customContextMenuRequested.emit(pos)
    finally:
        map_view.QMenu = orig
    return captured[-1] if captured else []


def item_pos(lst, row):
    r = lst.visualItemRect(lst.item(row))
    return QPoint(r.center().x(), r.center().y())


def drop_mime(widget, mime):
    # offscreen 下 sendEvent 不会把 DragEnter/Drop 派发给 Python 重写的方法,
    # 直接调用拖放处理器验证内容同步逻辑。
    ev = QDropEvent(QPoint(10, 10), Qt.CopyAction, mime,
                    Qt.LeftButton, Qt.NoModifier)
    widget.dropEvent(ev)


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    set_language('zh')
    app, w = create_app()

    tmpdir = tempfile.mkdtemp(prefix='mge_edit_')
    specs = [(30.000, 120.000, 6), (30.020, 120.020, 8),
             (30.040, 120.040, 5), (30.060, 120.060, 7),
             (30.080, 120.080, 9)]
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

        print('\n[1] 地图窗口轨迹列表显示放大')
        select_rows(w, [0])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and md.isVisible(), '地图窗口打开')
        lst = md.track_list
        check(lst.width() >= 360 and lst.height() >= 140,
              f'轨迹列表明显放大({lst.width()}x{lst.height()})')
        check(lst.iconSize().width() >= 16 and lst.iconSize().height() >= 16,
              '颜色图标同步放大')
        check('font-size:13px' in lst.styleSheet(), '列表字体放大到 13px')
        check(lst.selectionMode() == QAbstractItemView.ExtendedSelection
              and lst.acceptDrops(),
              '列表支持多选与拖入')
        check(lst.mapToGlobal(QPoint(0, 0)).y() > md.view.mapToGlobal(QPoint(0, 0)).y(),
              '放大后列表仍在地图画面下方')
        check(md._track_list_label.text() == T('map_track_list', n=1)
              and T('map_track_list_tip') == lst.toolTip(), '列表标题与提示同步')
        check(md.minimumSizeHint().height() <= 430,
              '放大列表未破坏窗口可缩到最小尺寸(全屏摆放不受影响)')

        print('\n[2] 播放未加入地图的轨迹时自动追加')
        spy = []
        md.trackSelected.connect(spy.append)
        w.play()
        pump(0.2)
        check(names(md.displayed_tracks()) == ['clip_0'] and w.playing,
              '当前轨迹已在地图中, 按播放不重复追加')
        w.pause()
        msgs = []
        w.statusBar().messageChanged.connect(msgs.append)
        w.load_video(paths[1])
        check(wait_until(lambda: w.frame_index >= 0, 20), '切换到 clip_1')
        check(names(md.displayed_tracks()) == ['clip_0', 'clip_1'] == names(w._map_tracks)
              and lst.count() == 2 and md.view.map_state()['tracks'] == 2,
              '播放未加入地图的轨迹 -> 自动追加到列表且三处数据一致')
        check(md.current_track_index() == 1 and lst.currentRow() == 1
              and md.view.n == 8 and 'clip_1' in md.windowTitle(),
              '新轨迹被设为激活项, 地图折线/标题同步')
        check(highlighted_rows(w) == [0, 1] and spy == [],
              '素材列表高亮同步, 自动追加不误发 trackSelected')
        check(T('map_auto_added', n=2) in msgs,
              '状态栏提示自动加入(随后被加载信息覆盖)')
        w.load_video(paths[3])
        check(wait_until(lambda: w.frame_index >= 0, 20)
              and names(md.displayed_tracks()) == ['clip_0', 'clip_1', 'clip_3'],
              '再播放另一条未加入的轨迹继续追加而非替换')
        before = names(md.displayed_tracks())
        w.load_video(paths[0])
        check(wait_until(lambda: w.frame_index >= 0, 20)
              and names(md.displayed_tracks()) == before
              and md.current_track_index() == 0 and spy == [],
              '切回已加入的轨迹只切激活项, 不重复追加')
        no_srt = os.path.join(tmpdir, 'no_gps.mov')
        shutil.copyfile(MOV, no_srt)
        w.add_files([no_srt])
        w.load_video(no_srt)
        check(wait_until(lambda: w.frame_index >= 0, 20), '切换到无 GPS 轨迹的视频')
        check(names(md.displayed_tracks()) == before
              and md.current_marker()['active'] is False,
              '无轨迹视频不追加, 已有列表保留且蓝点清空')

        print('\n[3] 轨迹列表右键移除(单条 / 多选批量)')
        select_rows(w, [0, 1, 2, 3])
        w.track_map_btn.click()
        pump(0.3)
        active = md.current_track_index()
        pos = item_pos(lst, active)
        acts = menu_actions_at(md, pos)
        check(len(acts) == 1 and acts[0].text() == T('map_remove_track'),
              '右键菜单有「从地图中移除该轨迹」')
        removed_video = w._map_tracks[active]['video']
        acts[0].trigger()
        pump(0.3)
        check(len(md.displayed_tracks()) == 3 and len(w._map_tracks) == 3
              and md.track_list.count() == 3 and md.view.map_state()['tracks'] == 3,
              '右键移除后列表/折线/_map_tracks 同步')
        check(os.path.basename(removed_video) not in names(md.displayed_tracks())
              and w._map_video_key(removed_video) in w._map_removed,
              '被移除的轨迹不再显示, 且暂时不自动追加回来')
        check(T('map_tracks_removed', n=1, m=3) in w.statusBar().currentMessage(),
              '状态栏提示移除结果')
        kept_names = names(md.displayed_tracks())
        w.play()
        pump(0.2)
        check(names(md.displayed_tracks()) == kept_names and spy == [],
              '按播放不会立刻把刚移除的轨迹加回来')
        w.pause()

        # 多选两条 -> 右键批量移除
        # 模拟按住 Ctrl 多选: 期间 itemSelectionChanged 不应发 trackSelected
        orig_mods = QApplication.keyboardModifiers
        QApplication.keyboardModifiers = staticmethod(lambda: Qt.ControlModifier)
        try:
            lst.clearSelection()
            for r in (0, 2):
                lst.item(r).setSelected(True)
        finally:
            QApplication.keyboardModifiers = orig_mods
        check(len(lst.selectedItems()) == 2 and spy == [],
              f'Ctrl/Shift 式多选不发 trackSelected(不误切视频)(spy={spy}, sel={[lst.row(i) for i in lst.selectedItems()]})')
        acts = menu_actions_at(md, item_pos(lst, 0))
        check(len(acts) == 1 and acts[0].text() == T('map_remove_tracks', n=2),
              '多选时菜单文案变为批量移除')
        vid_before = w.video_path
        playing_before = w.playing
        acts[0].trigger()
        pump(0.3)
        check(len(md.displayed_tracks()) == 1 and lst.count() == 1
              and names(md.displayed_tracks()) == [kept_names[1]],
              '批量移除 2 条后只剩 1 条')
        check(highlighted_rows(w) == [int(kept_names[1][-1])]
              and w.video_path == vid_before and w.playing == playing_before,
              '移除不改当前视频/播放状态, 高亮同步')
        check(T('map_tracks_removed', n=2, m=1) in w.statusBar().currentMessage(),
              '状态栏提示批量移除结果')

        # 切换视频再回来 -> 恢复自动追加资格
        alive = names(md.displayed_tracks())[0]
        w.load_video(paths[1])
        check(wait_until(lambda: w.frame_index >= 0, 20), '切到其它素材')
        w.load_video(paths[3])
        check(wait_until(lambda: w.frame_index >= 0, 20)
              and 'clip_3' in names(md.displayed_tracks()),
              '切换视频后再回到曾被移除的轨迹, 恢复自动追加')

        print('\n[4] 从素材列表拖拽轨迹到地图轨迹列表')
        check(w.file_list.dragDropMode() == QAbstractItemView.DragDrop
              and w.file_list.dragEnabled(),
              '素材列表可拖出(DragDrop)')
        items = [w.file_list.item(i) for i in (0, 2)]
        mime = w.file_list.mimeData(items)
        check(mime.hasFormat(MIME_MAP_TRACKS), '拖拽载荷带自定义 MIME')
        dropped = bytes(mime.data(MIME_MAP_TRACKS)).decode('utf-8').split('\n')
        check(dropped == [paths[0], paths[2]],
              f'载荷为选中素材的完整路径(实际 {dropped})')
        before = names(md.displayed_tracks())
        before_vid = w.video_path
        enter = QDragEnterEvent(QPoint(10, 10), Qt.CopyAction, mime,
                               Qt.LeftButton, Qt.NoModifier)
        lst.dragEnterEvent(enter)
        check(enter.isAccepted(), '轨迹列表接受来自素材列表的拖入')
        move = QDragMoveEvent(QPoint(10, 10), Qt.CopyAction, mime,
                              Qt.LeftButton, Qt.NoModifier)
        lst.dragMoveEvent(move)
        drop_mime(lst, mime)
        pump(0.3)
        added = [n for n in names(md.displayed_tracks()) if n not in before]
        check(sorted(added) == ['clip_0'] and 'clip_2' in before,
              f'拖入的素材按同名 SRT 生成轨迹并加入列表, 已存在的自动跳过(实际 {added}, 之前 {before})')
        check(names(md.displayed_tracks()) == names(w._map_tracks)
              and lst.count() == len(w._map_tracks)
              and md.view.map_state()['tracks'] == len(w._map_tracks),
              '拖拽后列表/折线/_map_tracks 三处一致')
        check(w.video_path == before_vid and spy == [],
              '拖拽加入不改当前视频, 也不误发选中信号')
        check(T('map_drop_added', n=1, m=len(w._map_tracks))
              in w.statusBar().currentMessage(), '状态栏提示拖入结果')
        infos = []
        from PySide6.QtWidgets import QMessageBox
        orig_info = QMessageBox.information
        QMessageBox.information = lambda *a, **k: infos.append(a[2] if len(a) > 2 else '')
        cnt = len(md.displayed_tracks())
        drop_mime(lst, mime)
        pump(0.2)
        check(len(md.displayed_tracks()) == cnt,
              '重复拖入已存在的轨迹不会新增重复项')
        bogus = os.path.join(tmpdir, 'no_track.mov')
        shutil.copyfile(MOV, bogus)
        w.add_files([bogus])
        mime2 = w.file_list.mimeData([w.file_list.item(w.file_list.count() - 1)])
        drop_mime(lst, mime2)
        QMessageBox.information = orig_info
        check(infos and 'no_track.mov' in str(infos[-1])
              and T('track_issue_no_srt') in str(infos[-1]),
              '拖入无 SRT/GPS 轨迹的素材时给出加载结果并列出失败文件')
        # 反拖回素材列表应被忽略(不改变列表顺序/内容)
        order = [w.file_list.item(i).data(Qt.UserRole)
                 for i in range(w.file_list.count())]
        drop_mime(w.file_list, mime)
        pump(0.2)
        check([w.file_list.item(i).data(Qt.UserRole)
               for i in range(w.file_list.count())] == order,
              '内部拖拽回素材列表不会重排/改动素材列表')

        print('\n[5] 七语言新文案与清理')
        for lang in LANGS:
            set_language(lang)
            for k in ('map_track_list_tip', 'map_remove_track', 'map_remove_tracks',
                      'map_tracks_removed', 'map_auto_added', 'map_drop_added',
                      'map_drop_no_track'):
                check(T(k) and not T(k).startswith(k + '|'), f'{lang}: {k} 已翻译')
            check('2' in T('map_remove_tracks', n=2)
                  and '3' in T('map_tracks_removed', n=1, m=3)
                  and '4' in T('map_drop_added', n=2, m=4),
                  f'{lang}: 新词条占位符完整')
        set_language('zh')
        md.retranslate()
        check(lst.toolTip() == T('map_track_list_tip'), '切换语言后列表提示刷新')
        md.close()
        pump(0.3)
        check(w._map_dlg is None and w._map_tracks == [] and w._map_removed == set()
              and highlighted_rows(w) == [], '关闭地图后清理引用/移除记录/高亮')
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    print('\n全部通过')
    w.close()
    app.quit()


if __name__ == '__main__':
    main()
