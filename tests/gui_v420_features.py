# -*- coding: utf-8 -*-
"""v4.20 回归: 轨迹加载结果提示(异常 GPS / 缺少同名 SRT / 无 GPS 坐标)与错误文件列表。"""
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


def make_srt(lat0, lon0, n, step_ms=40, zero_at=(), no_gps=False):
    blocks = []
    for i in range(n):
        t0 = i * step_ms
        if no_gps:
            coord = ''
        elif i in zero_at:
            coord = '[latitude : 0.000000] [longitude : 0.000000] '
        else:
            coord = (f'[latitude : {lat0 + i * 0.00005:.6f}] '
                     f'[longitude : {lon0 + i * 0.00006:.6f}] ')
        blocks.append(
            f"{i + 1}\n{_srt_tc(t0)} --> {_srt_tc(t0 + step_ms)}\n"
            f'<font size="28">FrameCnt : {i + 1}, DiffTime : {step_ms}ms\n'
            f"2026-12-13 12:00:00,000,000\n"
            f"[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] "
            f"[color_md : default] [focal_len : 240] "
            f"{coord}[abs_alt : {50.0 + i * 2:.1f}]</font>\n")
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

    tmpdir = tempfile.mkdtemp(prefix='mge_v420_')
    shown = []
    orig_info = mge.QMessageBox.information
    mge.QMessageBox.information = lambda *a, **k: (shown.append(a), mge.QMessageBox.Ok)[1]
    try:
        def clip(name, srt_text=None):
            mov = os.path.join(tmpdir, name + '.mov')
            shutil.copyfile(MOV, mov)
            if srt_text is not None:
                with open(os.path.join(tmpdir, name + '.srt'), 'w', encoding='utf-8') as f:
                    f.write(srt_text)
            return mov
        good = clip('good', make_srt(30.000, 120.000, 6))
        missing = clip('missing_srt')
        zero = clip('zero_gps', make_srt(0, 0, 5, zero_at=range(5)))
        nogps = clip('no_gps', make_srt(0, 0, 5, no_gps=True))
        partial = clip('partial_bad', make_srt(31.000, 121.000, 6, zero_at=(1, 4)))
        paths = [good, missing, zero, nogps, partial]
        w.add_files(paths)
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载首个素材并解码首帧')
        w.pause()

        print('\n[1] 多选混合加载: 成功 2 条, 失败 3 条, 弹窗列出失败文件与原因')
        select_rows(w, [0, 1, 2, 3, 4])
        w.track_map_btn.click()
        pump(0.35)
        md = w._map_dlg
        check(md is not None and md.isVisible(), '部分成功时仍打开地图窗口')
        check(names(md.displayed_tracks()) == ['good', 'partial_bad'],
              f'有效轨迹加载, 含部分异常点的文件正常显示: {names(md.displayed_tracks())}')
        check(len(shown) == 1, f'加载完成后弹出 1 次加载结果提示(实际 {len(shown)})')
        msg = str(shown[-1][2]) if shown else ''
        check(T('track_load_result', ok=2, fail=3) in msg,
              '结果提示包含成功/失败条数')
        check(T('track_issue_line', name='missing_srt.mov',
                reason=T('track_issue_no_srt')) in msg,
              '列出缺少同名 SRT 的文件')
        check(T('track_issue_line', name='zero_gps.mov',
                reason=T('track_issue_bad_gps')) in msg,
              '列出 GPS 位置异常(经纬度为 0)的文件')
        check(T('track_issue_line', name='no_gps.mov',
                reason=T('track_issue_no_gps')) in msg,
              '列出字幕没有 GPS 坐标的文件')
        check('partial_bad.mov' not in msg and 'good.mov' not in msg,
              '成功加载的文件不出现在错误列表')
        check(shown[-1][1] == T('title_track_load'), '提示框标题为轨迹加载结果')

        print('\n[2] 已打开地图时再次加载: 全部失败保留原内容并提示; 部分失败原地刷新')
        shown.clear()
        select_rows(w, [1, 2])
        w.track_map_btn.click()
        pump(0.3)
        check(w._map_dlg is md and names(md.displayed_tracks()) == ['good', 'partial_bad'],
              '新选择全部无法加载时保留原地图轨迹')
        check(len(shown) == 1
              and T('track_load_result', ok=0, fail=2) in str(shown[-1][2])
              and 'missing_srt.mov' in str(shown[-1][2])
              and 'zero_gps.mov' in str(shown[-1][2]),
              '刷新全部失败时提示成功 0 / 失败 2 并列出文件')

        shown.clear()
        select_rows(w, [0, 1])
        w.track_map_btn.click()
        pump(0.3)
        check(w._map_dlg is md and names(md.displayed_tracks()) == ['good'],
              '部分成功的原地刷新仍更新地图轨迹')
        check(len(shown) == 1
              and T('track_load_result', ok=1, fail=1) in str(shown[-1][2])
              and 'missing_srt.mov' in str(shown[-1][2]),
              '刷新部分失败时提示成功 1 / 失败 1 并列出失败文件')

        print('\n[3] 拖入地图轨迹列表时的错误文件提示')
        shown.clear()
        w._on_map_tracks_dropped([zero])
        pump(0.2)
        check(len(shown) == 1 and 'zero_gps.mov' in str(shown[-1][2])
              and T('track_issue_bad_gps') in str(shown[-1][2]),
              '拖入 GPS 异常文件时弹出加载结果并指出原因')
        check(names(md.displayed_tracks()) == ['good'], '拖入失败不改地图轨迹')

        md.close()
        pump(0.3)

        print('\n[4] 单选错误文件不创建地图窗口, 弹窗告知具体原因')
        shown.clear()
        select_rows(w, [1])
        w.track_map_btn.click()
        pump(0.2)
        check(w._map_dlg is None and len(shown) == 1
              and T('track_load_result', ok=0, fail=1) in str(shown[-1][2])
              and 'missing_srt.mov' in str(shown[-1][2])
              and T('track_issue_no_srt') in str(shown[-1][2]),
              '单选缺少 SRT 文件 -> 提示失败文件与原因, 不打开地图')

        shown.clear()
        select_rows(w, [2])
        w.track_map_btn.click()
        pump(0.2)
        check(w._map_dlg is None and len(shown) == 1
              and 'zero_gps.mov' in str(shown[-1][2])
              and T('track_issue_bad_gps') in str(shown[-1][2]),
              '单选全 0 坐标 -> 提示 GPS 位置异常, 不打开地图')

        print('\n[5] 解析标记与七语言文案')
        cues = mge.parse_srt(os.path.join(tmpdir, 'zero_gps.srt'))
        check(len(cues) == 5 and all(c.bad_gps and c.lat is None and c.lon is None
                                     for c in cues),
              'parse_srt 标记经纬度为 0 的异常 GPS 并置空')
        seeds = mge.parse_srt(os.path.join(tmpdir, 'no_gps.srt'))
        check(all(not c.bad_gps for c in seeds), '没有坐标字段的字幕不标记为异常 GPS')
        keys = ('title_track_load', 'track_load_result', 'track_issue_line',
                'track_issue_no_srt', 'track_issue_srt_unreadable',
                'track_issue_bad_gps', 'track_issue_no_gps', 'track_issue_no_points')
        for code in LANGS:
            set_language(code)
            for k in keys:
                val = T(k)
                check(bool(val) and val != k and not val.startswith(k + '|'),
                      f'{code}: {k} 已翻译')
            check('1' in T('track_load_result', ok=1, fail=2)
                  and '2' in T('track_load_result', ok=1, fail=2)
                  and '{' not in T('track_load_result', ok=1, fail=2),
                  f'{code}: track_load_result 占位符完整')
        set_language('zh')
    finally:
        mge.QMessageBox.information = orig_info
        TileMapWidget._ensure_tile = orig_ensure_tile
        shutil.rmtree(tmpdir, ignore_errors=True)
        try:
            w.close()
        except Exception:
            pass
        app.quit()
    print('\n全部通过: v4.20 轨迹加载结果提示 / 异常 GPS / 缺少 SRT 文件列表')


if __name__ == '__main__':
    main()
