# -*- coding: utf-8 -*-
"""v4.16 回归: 窄窗口右上角信息完整显示 + 地图底图缓存(播放不卡视频)。"""
import os
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPixmap
from PySide6.QtWidgets import QApplication

from map_view import TileMapWidget, TrackMapDialog
from i18n import T, LANGS, set_language


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def pump(seconds=0.05):
    t0 = time.monotonic()
    while time.monotonic() - t0 < seconds:
        QApplication.processEvents()
        time.sleep(0.01)


def make_pts(n=24):
    return [{'lat': 30.0 + i * 0.00008, 'lon': 120.0 + i * 0.00006,
             'ele': 50.0 + i * 1.5, 'tc': '00:00:00.%03d' % (i * 40)}
            for i in range(n)]


def pos_font(label):
    f = QFont(label.font())
    f.setPixelSize(12)
    f.setWeight(QFont.DemiBold)
    return f


def inject_tiles(view, color=QColor(120, 140, 100)):
    """填入视野内可见瓦片, 让底图绘制包含真实的整张瓦片缩放成本, 避免网络抖动。"""
    img = QImage(256, 256, QImage.Format_RGB888)
    img.fill(color)
    pm = QPixmap.fromImage(img)
    z, cx, cy, w, h = view._world_origin()
    tsize = 256.0
    wx0, wy0 = cx - w / 2.0, cy - h / 2.0
    nt = 1 << z
    for ty in range(max(0, int(wy0 // tsize)), min(nt - 1, int((wy0 + h) // tsize)) + 1):
        for tx in range(max(0, int(wx0 // tsize)), min(nt - 1, int((wx0 + w) // tsize)) + 1):
            view._store_tile((view.provider, view.base_kind, z, tx, ty), 'ok', pm)
    view._tile_rev += 1
    return pm


def test_narrow_info_bar():
    print('\n[1] 窄窗口下右上角时间/海拔信息完整显示(7 语言)')
    pts = make_pts(24)
    tracks = [{'name': 'clip_%d' % i, 'points': pts,
               'video': 'C:/x/clip_%d.mov' % i, 'srt': ''} for i in range(3)]
    dlg = TrackMapDialog(pts, name='clip_0', tracks=tracks)
    dlg.show()
    pump(0.1)
    worst = 0
    for lang in LANGS:
        set_language(lang)
        dlg.retranslate()
        dlg.resize(dlg.MIN_W, dlg.MIN_H)
        pump(0.1)
        g = dlg.pos_label.geometry()
        fm = QFontMetrics(pos_font(dlg.pos_label))
        sample = T('map_now_elev', t='#8888 \u00b7 88:88:88.888', alt='8888.8')
        need = fm.horizontalAdvance(sample)
        worst = max(worst, need)
        check(dlg.width() == dlg.MIN_W and dlg.height() == dlg.MIN_H,
              f'{lang}: 窗口缩到最小 {dlg.width()}x{dlg.height()}')
        check(dlg.pos_label.width() == dlg._pos_width and g.width() >= need + 12,
              f'{lang}: 信息栏固定宽度足够容纳最长时间+海拔(width={g.width()}, need={need})')
        check(g.height() >= fm.height(),
              f'{lang}: 信息栏高度未被压扁(h={g.height()}, font={fm.height()})')
        check(g.x() >= 0 and g.x() + g.width() <= dlg.width() - 8,
              f'{lang}: 信息栏完整落在窗口内(x={g.x()}, w={g.width()}, win={dlg.width()})')
        check(g.y() + g.height() <= dlg.view.geometry().top(),
              f'{lang}: 信息栏与地图控件不重叠')
        check(bool(dlg.pos_label.alignment() & Qt.AlignRight),
              f'{lang}: 信息栏右对齐')
        vg = dlg.view.geometry()
        check(vg.width() > 300 and vg.height() >= 130,
              f'{lang}: 最小窗口下地图区域仍有可用尺寸(view={vg.width()}x{vg.height()})')
    check(worst > 0, '最宽语言文案宽度已统计')

    set_language('zh')
    dlg.retranslate()
    dlg.resize(dlg.MIN_W, dlg.MIN_H)
    pump(0.1)
    geo0 = dlg.pos_label.geometry()
    for ms in (0, 123, 999999, 12345678):
        dlg.set_position(ms)
        pump(0.03)
        check(dlg.pos_label.geometry() == geo0,
              f'窄窗口播放位置变化({ms}ms)时信息栏位置/尺寸不变')
    check('%s' % dlg.pos_label.text(), '信息栏内容正常')
    # 窗口再拉宽: 信息栏仍靠右且固定宽度
    dlg.resize(1000, 640)
    pump(0.1)
    g2 = dlg.pos_label.geometry()
    check(g2.width() == geo0.width() and g2.x() > geo0.x()
          and g2.x() + g2.width() <= dlg.width() - 8,
          f'拉宽窗口后信息栏仍固定宽度并靠右(x={g2.x()}, w={g2.width()})')
    dlg.close()


def test_base_cache():
    print('\n[2] 底图缓存: 蓝点移动复用底图, 视野/轨迹/底图/瓦片变化时失效')
    pts = make_pts(30)
    view = TileMapWidget(pts, base='sat')
    # 关闭真实联网瓦片请求, 避免异步瓦片回调在断言中途改变缓存键
    view._ensure_tile = lambda *a, **k: None
    view.resize(960, 620)
    view.show()
    pump(0.1)
    view.fit_track()
    inject_tiles(view)
    pump(0.05)

    pm0 = view._render_base(view.width(), view.height())
    key0 = view._base_key
    check(pm0 is not None and key0 is not None, '底图首次渲染生成缓存位图')
    check(pm0.devicePixelRatio() == view.devicePixelRatioF(),
          '缓存位图使用当前设备像素比(高分屏不模糊)')

    out = QPixmap(view.width(), view.height())
    view.render(out)
    check(view._base_cache is pm0 and view._base_key == key0,
          '同一状态再次绘制命中底图缓存')

    # 播放中标记逐帧移动: 底图缓存对象保持不变
    same = True
    for i in range(30):
        view.set_marker_time(i * 40.0)
        view.render(out)
        if view._base_cache is not pm0 or view._base_key != key0:
            same = False
            break
    check(same, '30 帧蓝点移动全程复用同一张底图缓存(不重绘瓦片/轨迹)')

    # 像素验证: 只有蓝点/时间标签区域变化, 其余底图像素完全一致
    view.set_marker_time(None)
    view.render(out)
    img_a = out.toImage()
    view.set_marker_time(15 * 40.0)
    view.render(out)
    img_b = out.toImage()
    sp = view.marker_screen_pos()
    check(sp is not None, '定位标记屏幕坐标存在')
    dpr = img_a.devicePixelRatio()
    box = QRectF(sp.x() - 35, sp.y() - 55, 240, 120)
    x0, y0 = int(box.left() * dpr), int(box.top() * dpr)
    x1, y1 = int(box.right() * dpr), int(box.bottom() * dpr)
    outside = 0
    inside = 0
    for yy in range(0, img_a.height(), 2):
        for xx in range(0, img_a.width(), 2):
            if img_a.pixel(xx, yy) != img_b.pixel(xx, yy):
                if x0 <= xx <= x1 and y0 <= yy <= y1:
                    inside += 1
                else:
                    outside += 1
    check(outside == 0 and inside > 20,
          f'标记移动只改变标记区域像素(区域内 {inside}, 区域外 {outside})')

    # 平移/缩放 -> 底图重建
    old = view._base_cache
    view.zoom_center(1)
    view.render(out)
    check(view._base_cache is not old, '缩放后底图缓存失效并重建')
    old = view._base_cache
    view._pan_pixels(12, 8)
    view.render(out)
    check(view._base_cache is not old, '平移后底图缓存失效并重建')

    # 瓦片到达 -> 底图重建
    old = view._base_cache
    img = QImage(256, 256, QImage.Format_RGB888)
    img.fill(QColor(60, 90, 160))
    view._store_tile(('x', 'y', 1, 1, 1), 'ok', QPixmap.fromImage(img))
    view.render(out)
    check(view._base_cache is not old and view._tile_rev > 0,
          '新瓦片到达后底图缓存失效并重建')

    # 切换底图/轨迹 -> 底图重建
    old = view._base_cache
    view.set_base('map')
    view.render(out)
    check(view._base_cache is not old, '切换地图/卫星底图后缓存失效')
    pts2 = make_pts(10)
    view.set_tracks([{'name': 'a', 'points': pts, 'video': ''},
                     {'name': 'b', 'points': pts2, 'video': ''}], active=1)
    view.render(out)
    cache_after_tracks = view._base_cache
    old = cache_after_tracks
    view.set_active(0)
    view.render(out)
    check(view._base_cache is not old and cache_after_tracks is not None,
          '切换激活轨迹后底图缓存失效')
    view.shutdown()
    check(view._base_cache is None, '关闭时释放底图缓存')
    view.close()


def test_playback_controls_no_churn():
    print('\n[3] 地图窗口播放条/信息栏每帧更新不重复重排')
    pts = make_pts(20)
    tracks = [{'name': 'clip_0', 'points': pts, 'video': 'C:/x/clip_0.mov', 'srt': ''}]
    dlg = TrackMapDialog(pts, name='clip_0', tracks=tracks)
    dlg.view._ensure_tile = lambda *a, **k: None   # 隔离异步瓦片, 只验证播放刷新
    dlg.resize(900, 620)
    dlg.show()
    pump(0.1)
    base0 = dlg.view._base_cache
    geo0 = dlg.pos_label.geometry()
    range_calls = []
    orig_set_range = dlg.time_slider.setRange

    def spy_range(a, b):
        range_calls.append((a, b))
        return orig_set_range(a, b)

    dlg.time_slider.setRange = spy_range
    dlg.set_playback(0, 50, True, 0.0, 2000.0)
    range_calls.clear()
    geo_slider = dlg.time_slider.geometry()
    for f in range(1, 15):
        dlg.set_playback(f, 50, True, f * 40.0, 2000.0)
        dlg.set_position(f * 40.0)
        pump(0.01)
    check(range_calls == [],
          f'帧范围未变时不重复 setRange(调用 {len(range_calls)} 次)')
    check(dlg.time_slider.value() == 14
          and '00:00:00.560' in dlg.time_label.text()
          and dlg.play_btn.text() == T('btn_pause'),
          '播放状态/进度条/时间文字仍正确同步')
    check(dlg.time_slider.geometry() == geo_slider
          and dlg.pos_label.geometry() == geo0,
          '播放过程中地图进度条与信息栏几何不抖动')
    check(dlg.view._base_cache is base0,
          '播放中逐帧刷新位置与进度时底图缓存保持不变')
    check('#15' in dlg.pos_label.text() and T('map_elev') in dlg.pos_label.text(),
          f'信息栏逐帧显示点位/时间/海拔: {dlg.pos_label.text()}')
    dlg.close()


def main():
    app = QApplication.instance() or QApplication([])
    set_language('zh')
    test_narrow_info_bar()
    test_base_cache()
    test_playback_controls_no_churn()
    print('\n地图信息栏与播放流畅性测试全部通过。')


if __name__ == '__main__':
    main()
