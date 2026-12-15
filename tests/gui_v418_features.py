# -*- coding: utf-8 -*-
"""v4.18 回归: 无效 (0,0) GPS 过滤 / 地图极简模式 / 全屏播放自动极简地图。"""
import os
import shutil
import sys
import tempfile
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPoint, QRect, QSettings, Qt
from PySide6.QtWidgets import QApplication

import mov_gps_exporter as mge
from mov_gps_exporter import create_app, ORG_NAME, APP_NAME, parse_srt
from track_export import collect_points, valid_latlon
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


def make_srt(lat0, lon0, n, step_ms=40, zero_at=()):
    blocks = []
    for i in range(n):
        t0 = i * step_ms
        if i in zero_at:
            lat = lon = 0.0
        else:
            lat, lon = lat0 + i * 0.00005, lon0 + i * 0.00006
        blocks.append(
            f"{i + 1}\n{_srt_tc(t0)} --> {_srt_tc(t0 + step_ms)}\n"
            f'<font size="28">FrameCnt : {i + 1}, DiffTime : {step_ms}ms\n'
            f"2026-12-13 12:00:00,000,000\n"
            f"[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] "
            f"[color_md : default] [focal_len : 240] "
            f"[latitude : {lat:.6f}] [longtitude : {lon:.6f}] "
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


def rect_area(r):
    return max(0, r.width()) * max(0, r.height())


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    set_language('zh')
    orig_ensure_tile = TileMapWidget._ensure_tile
    TileMapWidget._ensure_tile = lambda self, *a, **k: None
    app, w = create_app()

    tmpdir = tempfile.mkdtemp(prefix='mge_v418_')
    try:
        # clip_0: 正常轨迹(含中间 0,0 坏点); clip_zero: 全 0 坐标; clip_1: 另一处轨迹
        clip0 = os.path.join(tmpdir, 'clip_0.mov')
        clipz = os.path.join(tmpdir, 'clip_zero.mov')
        clip1 = os.path.join(tmpdir, 'clip_1.mov')
        shutil.copyfile(MOV, clip0)
        shutil.copyfile(MOV, clipz)
        shutil.copyfile(MOV, clip1)
        srt0 = os.path.join(tmpdir, 'clip_0.srt')
        srtz = os.path.join(tmpdir, 'clip_zero.srt')
        srt1 = os.path.join(tmpdir, 'clip_1.srt')
        with open(srt0, 'w', encoding='utf-8') as f:
            f.write(make_srt(30.000, 120.000, 8, zero_at=(1, 4)))
        with open(srtz, 'w', encoding='utf-8') as f:
            # 全 0 坐标(模拟 DJI 未定位: 0053 文件的情况)
            blocks = []
            for i in range(6):
                t0 = i * 40
                blocks.append(
                    f"{i + 1}\n{_srt_tc(t0)} --> {_srt_tc(t0 + 40)}\n"
                    f'<font size="28">FrameCnt : {i + 1}\n'
                    f"2026-10-23 16:25:26,073\n"
                    f"[iso : 100] [latitude : 0.000000] [longitude : 0.000000] "
                    f"[rel_alt : 28.600 abs_alt : 5078.808]</font>\n")
            f.write('\n'.join(blocks) + '\n')
        with open(srt1, 'w', encoding='utf-8') as f:
            f.write(make_srt(30.200, 120.200, 7))
        paths = [clip0, clipz, clip1]

        print('\n[1] 无效 (0,0) GPS 过滤: 不落到非洲西海岸, 不写进 EXIF')
        check(valid_latlon(30.0, 120.0) and valid_latlon(0.001, 0.0),
              '正常坐标/仅单轴为 0 仍有效')
        check(not valid_latlon(0.0, 0.0) and not valid_latlon(0, 0.0)
              and not valid_latlon(91.0, 10.0) and not valid_latlon(10.0, 181.0)
              and not valid_latlon(float('nan'), 1.0) and not valid_latlon(None, 1.0),
              '0,0 / 越界 / NaN / 空值判定为无效')
        cues0 = parse_srt(srt0)
        check(cues0[1].lat is None and cues0[1].lon is None
              and cues0[4].lat is None and cues0[4].lon is None,
              'parse_srt 把 0,0 坏点视为无 GPS(EXIF/信息栏不再显示 0)')
        pts0 = collect_points(cues0)
        check(len(pts0) == 6 and all(p['lat'] > 29.9 and p['lon'] > 119.9 for p in pts0)
              and all(not (p['lat'] == 0 and p['lon'] == 0) for p in pts0),
              f'collect_points 跳过 0,0 坏点(剩 {len(pts0)}/8 点)')
        cuesz = parse_srt(srtz)
        check(len(cuesz) == 6 and all(c.lat is None and c.lon is None for c in cuesz)
              and collect_points(cuesz) == [],
              '全 0 坐标 SRT: 没有任何有效轨迹点')
        # 真实问题文件(存在时验证, 不依赖测试环境必有)
        real = (r'E:\MyPics\2026\2026-10-23[措勤县——班戈县]\Mini4Pro\MOV'
                r'\DJI_20261023162525_0053_D.SRT')
        if os.path.isfile(real):
            rp = collect_points(parse_srt(real))
            check(rp == [], f'真实文件 0053: 不再解析出非洲西海岸轨迹点(剩 {len(rp)})')

        w.add_files(paths)
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载首个素材并解码首帧')
        w.pause()

        # 多选全部加载地图: clip_zero 被跳过, 不能把非洲 (0,0) 拉进视野
        shown = []
        orig_info = mge.QMessageBox.information
        mge.QMessageBox.information = lambda *a, **k: (shown.append(a), mge.QMessageBox.Ok)[1]
        try:
            select_rows(w, [0, 1, 2])
            w.track_map_btn.click()
            pump(0.35)
            md = w._map_dlg
            check(md is not None and md.isVisible(), '多选 3 条打开地图窗口')
            check(names(md.displayed_tracks()) == ['clip_0', 'clip_1'],
                  f'全 0 坐标素材被跳过不生成轨迹: {names(md.displayed_tracks())}')
            z, cx, cy, vw, vh = md.view._world_origin()
            check(md.view._clat > 25 and md.view._clon > 110
                  and md.view._clat < 35 and md.view._clon < 130,
                  f'地图中心仍在有效轨迹区域(非 0,0): {md.view._clat:.3f},{md.view._clon:.3f}')
            check(all(p['lat'] > 29 and p['lon'] > 110
                      for t in md._tracks for p in t['points']),
                  '地图轨迹集合中不含 0,0 点')
            check(shown and 'clip_zero.mov' in str(shown[-1])
                  and T('track_issue_bad_gps') in str(shown[-1]),
                  '部分失败时弹窗列出失败文件与原因(全 0 GPS)')
            md.close()
            pump(0.3)

            # 单选全 0 素材: 提示没有可用轨迹并列出错误文件, 不新建/不显示非洲地图
            shown.clear()
            select_rows(w, [1])
            w.track_map_btn.click()
            pump(0.2)
            check(w._map_dlg is None and shown
                  and 'clip_zero.mov' in str(shown[-1])
                  and T('track_issue_bad_gps') in str(shown[-1]),
                  '单选全 0 素材弹窗提示 GPS 位置异常且不打开错误地图')
        finally:
            mge.QMessageBox.information = orig_info

        print('\n[2] 地图窗口「极简模式」按钮 / 返回正常模式 / 可缩放')
        select_rows(w, [0])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and md.isVisible() and not md.is_minimal(),
              '打开地图窗口默认正常模式')
        check(hasattr(md, 'min_btn') and md.min_btn.text() == T('map_minimal')
              and md.min_btn.isVisible(),
              '工具栏有「极简模式」按钮')
        normal_widgets = list(md._minimal_controls())
        check(all(x.isVisible() for x in normal_widgets if x not in (md._lbl_tracks, md.track_combo)),
              '正常模式下工具栏/播放条/轨迹列表等可见')
        md.min_btn.click()
        pump(0.15)
        check(md.is_minimal(), '点击极简模式进入极简模式')
        check(all(not x.isVisible() for x in normal_widgets),
              '极简模式下隐藏地图以外全部控件(按钮/播放条/列表/状态)')
        rb = md._restore_btn
        check(rb.isVisible() and rb.text() == T('map_normal_mode'),
              '极简模式地图上显示「返回正常模式」按钮')
        check(rb.parentWidget() is md.view, '返回按钮浮在地图控件上')
        check(rb.geometry().right() <= md.view.width() - 4
              and rb.geometry().top() <= 12 and rb.geometry().left() > md.view.width() // 2,
              f'返回按钮位于地图右上角: {rb.geometry()} / view {md.view.size()}')
        check(md.minimumWidth() == md.MINIMAL_MIN_W and md.minimumHeight() == md.MINIMAL_MIN_H,
              '极简模式降低窗口最小尺寸, 允许鼠标缩得更小')
        md.resize(260, 170)
        pump(0.2)
        check(md.width() == 260 and md.height() == 170,
              f'极简模式可调整大小({md.width()}x{md.height()})')
        check(md.view.width() >= md.width() - 2 and md.view.height() >= md.height() - 2,
              f'极简模式下地图控件铺满窗口({md.view.width()}x{md.view.height()})')
        check(rb.geometry().right() <= md.view.width() - 4
              and rb.geometry().top() <= 12,
              '缩放后返回按钮仍贴合地图右上角')
        # 极简模式下地图本身仍可缩放
        z_before = md.view.zoom
        md.view.zoom_center(1)
        check(md.view.zoom != z_before, '极简模式地图仍支持缩放操作')
        rb.click()
        pump(0.15)
        check(not md.is_minimal(), '点击返回正常模式退出极简模式')
        check(not rb.isVisible(), '退出极简模式后返回按钮隐藏')
        check(md.min_btn.isVisible() and md.fit_btn.isVisible()
              and md.play_btn.isVisible() and md.track_list.isVisible()
              and md._hint.isVisible() and md.pos_label.isVisible(),
              '正常控件重新显示')
        check(md._lbl_tracks.isHidden() and md.track_combo.isHidden(),
              '单轨迹恢复后下拉框仍按原规则隐藏')
        check(md.minimumWidth() == md.MIN_W and md.minimumHeight() == md.MIN_H,
              '恢复窗口正常最小尺寸')
        check(md.width() >= md.MIN_W and md.height() >= md.MIN_H,
              f'退出极简后窗口不小于正常最小尺寸({md.width()}x{md.height()})')
        # 多轨迹恢复后轨迹下拉框仍显示
        md.close()
        pump(0.3)
        select_rows(w, [0, 2])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md.track_combo.isVisible() and len(md._tracks) == 2,
              '准备: 多轨迹模式下轨迹下拉框可见')
        md.set_minimal(True)
        pump(0.1)
        md.set_minimal(False)
        pump(0.1)
        check(md.track_combo.isVisible() and md._lbl_tracks.isVisible()
              and md.track_list.isVisible(),
              '多轨迹极简->正常后轨迹下拉框/列表恢复可见')
        md.close()
        pump(0.3)

        print('\n[3] 全屏播放自动打开地图: 极简模式 + 1/16 屏 + 右上角 + 适配当前轨迹')
        select_rows(w, [0, 2])
        w.track_map_btn.click()
        pump(0.3)
        md = w._map_dlg
        check(md is not None and len(md._tracks) == 2, '准备: 先打开含 2 条轨迹的地图')
        md.resize(620, 470)
        pump(0.1)
        w.load_video(clip0)
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载 clip_0')
        w.pause()
        # 记录多轨迹整体适配的缩放级别
        md.view.fit_tracks()
        zoom_all = md.view.zoom
        pump(0.1)
        w.fullscreen_btn.click()
        pump(0.6)
        check(w._video_fullscreen is True and w.isFullScreen(), '进入全屏播放')
        check(w.playing is True, '全屏播放中')
        md = w._map_dlg
        check(md is not None and md.isVisible(), '全屏时地图窗口保持打开')
        check(md.is_minimal(), '全屏播放时地图自动进入极简模式')
        check(all(not x.isVisible() for x in md._minimal_controls()),
              '全屏极简地图只显示地图控件与返回按钮')
        check(md._restore_btn.isVisible(), '全屏极简地图显示返回正常模式按钮')
        avail = (w.screen() or QApplication.primaryScreen()).availableGeometry()
        dg = md.frameGeometry()
        ratio = rect_area(dg) / float(max(1, rect_area(avail)))
        check(abs(ratio - 1.0 / 16.0) <= 0.012,
              f'地图面积约为屏幕 1/16(实际 {ratio * 100:.2f}% / geo {dg.width()}x{dg.height()}'
              f' avail {avail.width()}x{avail.height()})')
        check(dg.top() == avail.top() + 12 and dg.right() == avail.right() - 12
              and avail.contains(dg),
              f'极简地图置于屏幕右上角(geo={dg}, avail={avail})')
        check(md.current_track_index() == 0
              and md.displayed_tracks()[0]['video'] == clip0,
              '全屏地图激活轨迹对应当前播放视频 clip_0')
        check(md.view.zoom > zoom_all,
              f'地图自动缩放匹配当前轨迹而非全部轨迹({zoom_all} -> {md.view.zoom})')
        pts = md.view.screen_points()
        check(all(-1 <= x <= md.view.width() + 1 and -1 <= y <= md.view.height() + 1
                  for x, y in pts),
              '当前轨迹完整落在极简地图视野内')
        check(md._restore_btn.geometry().right() <= md.view.width() - 4,
              '全屏极简地图返回按钮仍在右上角')
        w.fullscreen_btn.click()
        pump(0.5)
        check(w._video_fullscreen is False and not w.isFullScreen(), '退出全屏')
        md = w._map_dlg
        check(md is not None and md.isVisible(), '退出全屏后地图仍打开')
        check(not md.is_minimal(), '退出全屏恢复进入前的地图模式(正常模式)')
        check(md._restore_btn.isHidden(), '退出全屏恢复后返回按钮隐藏')
        check(md.track_combo.isVisible() and md.min_btn.isVisible(),
              '退出全屏恢复完整地图控件')
        check(md.width() >= md.MIN_W and md.height() >= md.MIN_H
              and md.width() > 300 and md.height() > 300,
              f'退出全屏恢复正常窗口尺寸而非极简小窗({md.width()}x{md.height()})')
        md.close()
        pump(0.3)
        check(w._map_dlg is None, '关闭地图窗口')

        # 地图未打开时进入全屏: 自动创建当前轨迹地图并进入极简模式
        w.load_video(clip0)
        check(wait_until(lambda: w.frame_index >= 0, 20), '重新准备 clip_0')
        w.pause()
        w.fullscreen_btn.click()
        pump(0.6)
        md = w._map_dlg
        check(md is not None and md.isVisible() and md.is_minimal(),
              '地图未打开时全屏自动打开地图并进入极简模式')
        check(names(md.displayed_tracks()) == ['clip_0'] and md.view.n == 6,
              '自动打开的地图只含当前视频有效轨迹(已过滤 0,0 坏点)')
        dg = md.frameGeometry()
        ratio = rect_area(dg) / float(max(1, rect_area(avail)))
        check(abs(ratio - 1.0 / 16.0) <= 0.012
              and dg.top() == avail.top() + 12
              and dg.right() == avail.right() - 12,
              f'自动打开的极简地图同样 1/16 屏且位于右上角({dg.width()}x{dg.height()})')
        check(md.track_list.count() == 1 and md._hint.isHidden(),
              '自动打开的地图正常内容数据同步')
        w.fullscreen_btn.click()
        pump(0.5)
        check(w._video_fullscreen is False, '再次退出全屏')
        md = w._map_dlg
        check(md is not None and md.isVisible() and not md.is_minimal()
              and md.min_btn.isVisible(),
              '自动打开的地图退出全屏后恢复为正常模式窗口')
        md.close()
        pump(0.3)

        # 当前视频无有效 GPS 时进入全屏: 不崩溃、不弹模态框、不创建错误地图
        select_rows(w, [1])
        w.load_video(clipz)
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载全 0 坐标素材')
        w.pause()
        w.fullscreen_btn.click()
        pump(0.5)
        check(w._video_fullscreen is True, '无 GPS 视频也能进入全屏播放')
        check(w._map_dlg is None, '无有效 GPS 时不自动打开空轨迹地图')
        w.fullscreen_btn.click()
        pump(0.4)
        check(w._video_fullscreen is False, '退出无 GPS 视频全屏')
        check(w.frame_index >= 0, '主界面播放状态正常')

        print('\n[4] 极简模式七语言文案')
        for lang in LANGS:
            set_language(lang)
            for k in ('map_minimal', 'map_normal_mode'):
                val = T(k)
                check(val and val != k and '|' not in val and '{' not in val,
                      f'{lang}: {k} 已翻译')
        set_language('zh')
        check(T('map_minimal') == '极简模式' and T('map_normal_mode') == '返回正常模式',
              '恢复中文文案')
    finally:
        TileMapWidget._ensure_tile = orig_ensure_tile
        try:
            w.close()
        except Exception:
            pass
        app.quit()
        shutil.rmtree(tmpdir, ignore_errors=True)

    print('\n全部通过')


if __name__ == '__main__':
    main()
