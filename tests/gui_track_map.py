# -*- coding: utf-8 -*-
"""v4.9 回归: GPS 轨迹地图窗口(纯 Qt 自绘瓦片地图: 投影/GCJ-02/瓦片/鼠标交互)。"""
import math
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPoint, QPointF, Qt, QSettings, QEventLoop, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPixmap, QWheelEvent
from PySide6.QtWidgets import QApplication, QMessageBox, QDialog

import mov_gps_exporter as mge
from mov_gps_exporter import (create_app, parse_srt, format_ms, ORG_NAME, APP_NAME)
from i18n import T, LANGS, set_language
from track_export import collect_points
import map_view
from map_view import (TrackMapDialog, TileMapWidget, lean_points, track_distance,
                      format_distance, wgs2gcj, out_of_china, lon_to_world,
                      lat_to_world, world_to_lon, world_to_lat, tile_url,
                      image_is_blank, nice_distance, parse_tc_ms, format_tc_ms)

SRT = os.path.join(HERE, 'sample_drone.srt')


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


def geo_at(view, pos):
    """控件坐标 pos 处对应的底图经纬度。"""
    z = view.zoom
    cx = lon_to_world(view._clon, z)
    cy = lat_to_world(view._clat, z)
    wx = cx - view.width() / 2.0 + pos.x()
    wy = cy - view.height() / 2.0 + pos.y()
    return world_to_lat(wy, z), world_to_lon(wx, z)


def _srt_tc(ms):
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{milli:03d}'


def make_srt(lat0, lon0, n, step_ms=40):
    """生成 n 个带 GPS 坐标的字幕块(与 DJI 原片 SRT 同格式)。"""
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
            f"[abs_alt : 50.0]</font>\n")
    return '\n'.join(blocks) + '\n'


def rect_area(r):
    return 0 if r.isEmpty() else r.width() * r.height()


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    set_language('zh')
    app, w = create_app()
    cues = parse_srt(SRT)
    pts = collect_points(cues)

    print('\n[1] 数据整理 / 投影 / 坐标系 / 瓦片地址')
    lean = lean_points(pts)
    check(len(lean) == len(pts) and len(lean[0]) == 4, '点数不变, 每点压缩为 4 项')
    check(lean[0][0] == 30.123456 and lean[0][1] == 120.654321
          and lean[0][2] is not None and abs(lean[0][2] - 123.5) < 0.06
          and lean[0][3] == '00:00:00.000', '经纬度/海拔/时间码保留')
    big300 = [dict(p) for p in pts] * 200          # 15000 点
    lean_big = lean_points(big300, max_points=4000)
    check(len(lean_big) <= 4000, f'超长轨迹抽稀到 {len(lean_big)} 点')
    check(lean_big[0][0] == pts[0]['lat'] and lean_big[-1][0] == pts[-1]['lat'],
          '抽稀保留首尾点')
    dist = track_distance(pts)
    check(dist > 0, f'轨迹总长计算: {format_distance(dist)}')
    check(format_distance(850) == '850 m' and format_distance(1234) == '1.23 km',
          '距离格式化')

    # 墨卡托投影往返
    round_ok = True
    for lat, lon in ((30.123456, 120.654321), (31.98, 100.99), (-33.86, 151.21)):
        for z in (3, 10, 17, 18):
            back_lat = world_to_lat(lat_to_world(lat, z), z)
            back_lon = world_to_lon(lon_to_world(lon, z), z)
            if abs(back_lat - lat) > 1e-9 or abs(back_lon - lon) > 1e-9:
                round_ok = False
    check(round_ok, '墨卡托投影往返无损(多组坐标 × 3/10/17/18 级)')
    check(abs(lat_to_world(0.0, 0) - 128.0) < 1e-9 and abs(lon_to_world(0.0, 0) - 128.0) < 1e-9,
          '赤道/本初子午线落在世界中心')
    check(lon_to_world(180.0, 3) == 2048.0 and lat_to_world(85.05112878, 0) < 0.01,
          '世界像素边界正确')

    # WGS84 -> GCJ-02
    glat, glon = wgs2gcj(30.123456, 120.654321)
    check(out_of_china(30.123456, 120.654321) is False and out_of_china(48.8566, 2.3522) is True,
          '境内/境外判定')
    check(abs(glat - 30.123456) > 1e-4 and abs(glon - 120.654321) > 1e-4
          and abs(glat - 30.123456) < 0.01 and abs(glon - 120.654321) < 0.01,
          f'境内坐标有 GCJ-02 偏移: {glat:.6f}, {glon:.6f}')
    elat, elon = wgs2gcj(48.8566, 2.3522)
    check(elat == 48.8566 and elon == 2.3522, '境外坐标不做偏移')

    # 瓦片地址
    u1 = tile_url('amap', 'sat', 17, 107615, 53125)
    u2 = tile_url('amap', 'map', 17, 107615, 53125)
    u3 = tile_url('esri', 'sat', 5, 16, 10)
    u4 = tile_url('esri', 'map', 5, 16, 10)
    check(u1.startswith('https://webst0') and 'style=6' in u1 and 'x=107615' in u1
          and 'z=17' in u1, '高德卫星瓦片地址')
    check(u2.startswith('https://webrd0') and 'style=8' in u2 and 'lang=zh_cn' in u2,
          '高德街道瓦片地址')
    check('World_Imagery' in u3 and '/5/10/16' in u3, 'Esri 影像瓦片地址(z/y/x)')
    check('World_Street_Map' in u4 and '/5/10/16' in u4, 'Esri 街道瓦片地址(z/y/x)')

    # 空白瓦片识别
    white = QImage(256, 256, QImage.Format_RGB32)
    white.fill(QColor(247, 244, 238))
    check(image_is_blank(white) is True, '米白色空白瓦片被识别')
    colorful = QImage(256, 256, QImage.Format_RGB32)
    colorful.fill(QColor(240, 240, 235))
    for yy in range(40, 140):
        for xx in range(40, 180):
            colorful.setPixelColor(xx, yy, QColor(20, 90, 160))
    check(image_is_blank(colorful) is False, '含内容的瓦片不被误判')
    check(nice_distance(87) == 50 and nice_distance(120) == 100 and nice_distance(1800) == 1000,
          '比例尺档位取整')

    print('\n[2] 主界面入口: 轨迹区块按钮 + 文件菜单')
    check(hasattr(w, 'track_map_btn') and w.track_map_btn.text() == T('track_btn_map'),
          '轨迹区块有「在地图中查看轨迹」按钮')
    acts = w.menuBar().actions()
    file_items = [a.text() for a in acts[0].menu().actions() if not a.isSeparator()]
    check(T('act_view_map') in file_items, '文件菜单含「查看 GPS 轨迹地图…」')

    # 无字幕时提示
    infos = []
    orig_info = QMessageBox.information
    QMessageBox.information = lambda *a, **k: infos.append(a[2] if len(a) > 2 else '')
    w.cues = []
    w.track_map_btn.click()
    QMessageBox.information = orig_info
    check(infos and infos[-1] == T('track_no_srt'), '无字幕时提示先加载 SRT')

    # 有字幕时: 截获对话框参数与 QSettings 记忆(非模态窗口 + 双向联动接口)
    calls = {}
    orig_cls = mge.TrackMapDialog

    class FakeDlg(QDialog):
        seekRequested = Signal(int)
        playRequested = Signal()
        stepRequested = Signal(int)
        frameSeekRequested = Signal(int)
        scrubStarted = Signal()
        scrubMoved = Signal(int)
        scrubEnded = Signal()
        trackSelected = Signal(int)
        tracksRemoved = Signal(list)
        tracksDropped = Signal(list)

        def __init__(self, points, name='', base='sat', parent=None, tracks=None):
            super().__init__(parent)
            calls.update(points=points, name=name, base=base, inst=self, tracks=tracks)
            self.base_kind = 'map'          # 模拟用户在窗口里切换成地图底图
            self.positions = []
            self.tracks = []
            self._tracks = list(tracks or [])
            self._active = 0
            self.syncs = []
            self.playbacks = []

        def current_track_index(self):
            return self._active

        def displayed_tracks(self):
            return list(self._tracks)

        def set_active_track(self, idx, refit=True):
            self._active = idx

        def sync_tracks(self, tracks, active=0, refit=True):
            self._tracks = list(tracks or [])
            self._active = active
            self.syncs.append((list(self._tracks), active))

        def show(self):
            calls['show'] = True
            super().show()

        def set_position(self, ms):
            self.positions.append(ms)
            return None

        def set_track(self, points, name='', video='', refit=True):
            self.tracks.append((list(points), name))
            calls['track'] = (list(points), name)

        def set_playback(self, frame, count, playing, ms, total):
            self.playbacks.append((frame, count, playing, ms, total))

        def retranslate(self):
            calls['retranslate'] = calls.get('retranslate', 0) + 1

    mge.TrackMapDialog = FakeDlg
    w.cues = cues
    w.srt_path = SRT
    w.track_map_btn.click()
    fake = calls.get('inst')
    check(calls.get('show') and len(calls['points']) == len(pts) and not calls.get('exec'),
          '点击按钮以非模态地图窗口打开当前 SRT 的 GPS 点')
    check(calls['name'] == 'sample_drone' and calls['base'] == 'sat',
          '传入轨迹名与默认底图(卫星图)')
    check(w._map_dlg is fake and fake.positions == [None],
          '主窗口保留地图窗口引用; 未加载视频时蓝点为空')
    check(QApplication.activeModalWidget() is None, '地图窗口非模态, 不阻塞主界面播放')
    check(calls.get('show') and fake.playbacks, '打开地图窗口时同步播放控制状态')
    w.track_map_btn.click()
    check(calls['inst'] is fake and len(fake.syncs) == 1
          and all(p is None for p in fake.positions),
          '已打开时再次点击原地刷新地图内容, 不重复创建窗口')
    fake.close()
    check(w._map_dlg is None and w.settings.value('map_base') == 'map',
          '关闭地图窗口后释放引用并记住底图选择')
    calls.clear()
    w.track_map_btn.click()                 # 再次打开应沿用上次记忆
    mge.TrackMapDialog = orig_cls
    check(calls.get('base') == 'map', '再次打开沿用上次底图选择')
    calls['inst'].close()
    check(w._map_dlg is None, '关闭第二个地图窗口后引用清空')
    w.settings.setValue('map_base', 'sat')

    print('\n[3] 真实地图窗口: 瓦片加载 / 底图切换 / 鼠标交互')
    dlg = TrackMapDialog(pts, name='sample_drone', base='map')
    dlg.show()
    ok = wait_until(lambda: dlg.map_state()['loaded'] >= 1 and dlg.map_state()['pending'] == 0,
                    timeout=30)
    st = dlg.map_state()
    check(ok and st['loaded'] >= 1, f"瓦片加载成功({st['loaded']} 张), 错误 {st['errors']}")
    check(st['provider'] == 'amap' and st['china'] is True and st['gcj'] is True,
          '境内轨迹使用高德瓦片并做 GCJ-02 转换')
    check(st['base'] == 'map' and st['points'] == len(pts), '初始底图为地图, 点数透传')
    check(st['errors'] == 0, '无瓦片错误')

    img = dlg.grab().toImage()
    bg = QColor('#e9ecef').rgb()
    total = 0
    diff = 0
    for yy in range(80, img.height() - 40, 24):
        for xx in range(40, img.width() - 40, 24):
            total += 1
            if img.pixel(xx, yy) != bg:
                diff += 1
    check(total > 0 and diff / float(total) > 0.5,
          f'窗口实际绘制出地图内容(非背景像素占比 {diff * 100 // max(1, total)}%)')

    check(hasattr(dlg, 'fit_btn') and dlg.fit_btn.text() == T('map_fit'),
          '工具栏有「适配轨迹」按钮')
    check('total' and T('map_attr_amap') in dlg.view.attribution_text(),
          '地图右下角标注高德来源')

    # 底图切换
    loaded_before = dlg.map_state()['loaded']
    dlg.base_combo.setCurrentIndex(dlg.base_combo.findData('sat'))
    check(dlg.map_state()['base'] == 'sat', '切换底图为卫星图')
    ok = wait_until(lambda: dlg.map_state()['pending'] == 0 and dlg.map_state()['loaded'] > loaded_before,
                    timeout=30)
    check(ok, f"卫星瓦片加载成功({dlg.map_state()['loaded']} 张)")
    dlg.fit_btn.click()

    # 滚轮缩放: 光标锚点地理坐标不变
    view = dlg.view
    pos = QPoint(view.width() // 3, view.height() // 3)
    z0 = view.zoom
    g0 = geo_at(view, pos)
    ev = QWheelEvent(QPointF(pos), QPointF(view.mapToGlobal(pos)), QPoint(0, 0), QPoint(0, 120),
                     Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)
    QApplication.sendEvent(view, ev)
    check(view.zoom == z0 + 1, '滚轮向上放大一级')
    g1 = geo_at(view, pos)
    check(abs(g1[0] - g0[0]) < 1e-4 and abs(g1[1] - g0[1]) < 1e-4,
          '缩放以光标为锚点(光标下地理坐标不变)')
    ev2 = QWheelEvent(QPointF(pos), QPointF(view.mapToGlobal(pos)), QPoint(0, 0), QPoint(0, -240),
                      Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)
    QApplication.sendEvent(view, ev2)
    check(view.zoom == z0 - 1, '滚轮向下连续缩小两级')

    # 缩放上下限
    view.zoom = 18
    ev3 = QWheelEvent(QPointF(pos), QPointF(view.mapToGlobal(pos)), QPoint(0, 0), QPoint(0, 120),
                      Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)
    QApplication.sendEvent(view, ev3)
    check(view.zoom == 18, '不超过最高 18 级')

    # 拖动平移: 鼠标向右下拖, 视野中心向西北移动
    view.zoom = 15
    dlg.fit_btn.click()
    pump(0.2)
    c0 = view.map_state()['center']
    view._pan_pixels(-120, -90)             # 内容向左上移 = 视野向东南看
    c1 = view.map_state()['center']
    check(c1[1] > c0[1] and c1[0] < c0[0], '平移后视野中心随之改变(方向正确)')

    # 点击轨迹弹出点位信息
    sp = view.screen_points()
    idx_mid = len(sp) // 2
    target = QPoint(int(round(sp[idx_mid][0])), int(round(sp[idx_mid][1])))
    if not (0 <= target.x() < view.width() and 0 <= target.y() < view.height()):
        dlg.fit_btn.click()
        pump(0.1)
        sp = view.screen_points()
        target = QPoint(int(round(sp[idx_mid][0])), int(round(sp[idx_mid][1])))
    seeks = []
    dlg.seekRequested.connect(seeks.append)
    view._handle_click(target)
    lines = view.popup_lines()
    check(len(lines) == 3 and lines[0][0].startswith('#') and '·' in lines[0][0],
          f'点击轨迹弹出点位卡片: {lines[0][0]}')
    check(T('map_elev') in lines[1][0] and ' m' in lines[1][0], f'卡片含海拔: {lines[1][0]}')
    check(str(lean[idx_mid][0])[:7] in lines[2][0] and ',' in lines[2][0],
          f'卡片含原始经纬度: {lines[2][0]}')
    clicked = view.popup['i']
    check(seeks == [parse_tc_ms(lean[clicked][3])],
          f'点击轨迹点发出跳转请求, 时间码: {format_tc_ms(seeks[0])}')
    exp_alt = '%g' % dlg.current_marker()['ele']
    check(dlg.pos_label.text() == T('map_now_elev',
                                    t='#%d · %s' % (clicked + 1, format_tc_ms(seeks[0])),
                                    alt=exp_alt)
          and T('map_elev') in dlg.pos_label.text(),
          f'工具栏同时显示当前点位、时间与海拔: {dlg.pos_label.text()}')
    check(view.marker_state()['active'] and view.marker_state()['idx'] == clicked,
          '蓝点移到被点击的点')
    view._handle_click(QPoint(2, view.height() - 2))
    check(view.popup is None, '点击空白处关闭卡片')
    check(len(seeks) == 1, '点击空白处不触发跳转')

    # 双击放大
    z_before = view.zoom
    view.zoom_at(QPoint(100, 100), 1)
    check(view.zoom == z_before + 1, '放大操作生效')

    # 播放位置实时标注: 相邻两点之间按时间线性插值
    print('\n[3b] 播放位置蓝点 / 插值 / 跟随播放')
    check(hasattr(dlg, 'follow_btn') and dlg.follow_btn.text() == T('map_follow')
          and dlg.follow_btn.isChecked(), '工具栏有「跟随播放」且默认开启')
    t10, t11 = parse_tc_ms(lean[10][3]), parse_tc_ms(lean[11][3])
    ms_mid = (t10 + t11) // 2
    dlg.set_position(ms_mid)
    stm = dlg.current_marker()
    exp_lat = lean[10][0] + (lean[11][0] - lean[10][0]) * ((ms_mid - t10) / float(t11 - t10))
    exp_lon = lean[10][1] + (lean[11][1] - lean[10][1]) * ((ms_mid - t10) / float(t11 - t10))
    check(stm['active'] and stm['idx'] == 10 and abs(stm['lat'] - exp_lat) < 1e-8
          and abs(stm['lon'] - exp_lon) < 1e-8,
          f'播放位置按时间插值: {stm["lat"]:.6f}, {stm["lon"]:.6f}(idx={stm["idx"]})')
    check(ms_mid == int(stm['ms']) and format_tc_ms(ms_mid) in dlg.pos_label.text()
          and '#11' in dlg.pos_label.text() and T('map_elev') in dlg.pos_label.text(),
          f'工具栏显示当前时间码与海拔: {dlg.pos_label.text()}')
    check(stm['ele'] is not None and abs(stm['ele'] - lean[10][2]) < 0.11,
          '蓝点状态带当前海拔(相邻点间插值)')
    # 海拔随时间线性插值(用两点高度不同的自定义轨迹)
    v_ele = TileMapWidget([{'lat': 30.0, 'lon': 120.0, 'ele': 100.0, 'tc': '00:00:00.000'},
                           {'lat': 30.001, 'lon': 120.001, 'ele': 200.0, 'tc': '00:00:01.000'}])
    v_ele.set_marker_time(500)
    check(abs(v_ele.marker_state()['ele'] - 150.0) < 1e-6,
          '海拔在相邻轨迹点间按时间线性插值')
    v_ele.shutdown()
    dlg.set_position(-500)
    check(dlg.current_marker()['idx'] == 0, '早于首点时停在起点')
    dlg.set_position(10 ** 9)
    check(dlg.current_marker()['idx'] == len(pts) - 1, '晚于末点时停在终点')
    m = dlg.current_marker()
    sp_m = m['screen']
    check(sp_m is not None and 0 <= sp_m[0] <= view.width() and 0 <= sp_m[1] <= view.height()
          and m['visible'], '标记画在轨迹上(屏幕坐标在视野内)')

    # 蓝点确实绘制: 对比设置位置前后的画面, 标记附近像素发生变化
    dlg.set_position(ms_mid)
    wait_until(lambda: dlg.map_state()['pending'] == 0, 10)
    pump(0.1)
    sp_m = dlg.current_marker()['screen']
    shot_a = dlg.grab().toImage()
    dlg.set_position(None)
    st_off = dlg.current_marker()
    check(st_off['active'] is False and dlg.pos_label.text() == T('map_now', t='—'),
          '位置为空时清除蓝点并显示 —')
    pump(0.05)
    shot_b = dlg.grab().toImage()
    dpr = shot_a.devicePixelRatio()
    off = view.mapTo(dlg, QPoint(0, 0))
    cx = int(round((sp_m[0] + off.x()) * dpr))
    cy = int(round((sp_m[1] + off.y()) * dpr))
    rr = int(round(26 * dpr))
    changed = 0
    for yy in range(max(0, cy - rr), min(shot_a.height(), cy + rr)):
        for xx in range(max(0, cx - rr), min(shot_a.width(), cx + rr)):
            if shot_a.pixel(xx, yy) != shot_b.pixel(xx, yy):
                changed += 1
    check(changed > 40, f'蓝点实际绘制到地图上(标记区域变化像素 {changed})')

    # 跟随播放: 放大后把标记移出视野, 同步时自动拉回
    dlg.set_position(ms_mid)
    view.zoom_at(QPoint(view.width() // 2, view.height() // 2), 2)
    dlg.follow_btn.setChecked(False)
    view._pan_pixels(2000, 2000)
    dlg.set_position(ms_mid)
    check(dlg.current_marker()['visible'] is False and dlg.current_marker()['follow'] is False,
          '关闭「跟随播放」后平移离开不会自动拉回')
    dlg.follow_btn.setChecked(True)
    check(dlg.current_marker()['visible'] is True, '打开「跟随播放」后当前位置回到视野内')
    dlg.set_position(ms_mid + 200)
    check(dlg.current_marker()['visible'] is True, '跟随状态下蓝点移动后仍保持在视野内')

    dlg.close()

    print('\n[4] 空白瓦片提示 / 卫星失败回退 Esri / 境外轨迹')
    w2 = TileMapWidget(pts, base='map')           # 不显示, 不触发网络
    check(w2.map_state()['provider'] == 'amap' and w2.in_china is True, '控件默认按境内选高德')
    for i in range(10):
        w2._register_result(('amap', 'map', 17, 1000 + i, 500), 'blank')
    check(w2.map_state()['blank'] == 10 and w2.banner_visible()
          and w2.banner_text() == T('map_no_street'), '连续空白瓦片触发「暂无街道细节」提示')

    w3 = TileMapWidget(pts, base='sat')
    for i in range(6):
        w3._register_result(('amap', 'sat', 17, 1000 + i, 500), 'err')
    st3 = w3.map_state()
    check(st3['switched'] is True and st3['provider'] == 'esri' and st3['gcj'] is False,
          '高德卫星连续失败 6 次自动回退 Esri')
    check(st3['errors'] == 6 and w3.banner_visible() and w3.banner_text() == T('map_fallback'),
          '回退时给出提示')
    check('Esri' in w3.attribution_text() and T('map_attr_amap') not in w3.attribution_text(),
          '来源标注随之改为 Esri')
    for i in range(8):
        w3._register_result(('esri', 'sat', 17, 2000 + i, 500), 'err')
    check(w3.banner_text() == T('map_tiles_failed'), 'Esri 也失败时提示网络错误')

    abroad = [dict(lat=48.8566 + i * 1e-4, lon=2.3522 + i * 1e-4, ele=35.0, tc='00:00:0%d.000' % i)
              for i in range(5)]
    w4 = TileMapWidget(abroad, base='sat')
    check(w4.in_china is False and w4.provider == 'esri' and w4.map_state()['gcj'] is False,
          '境外轨迹直接用 Esri(WGS84)')
    check(w4._dpts[0] == (48.8566, 2.3522), '境外轨迹点不做 GCJ 偏移')

    print('\n[5] 多语言文案完整')
    for lang in LANGS:
        set_language(lang)
        for k in ('track_btn_map', 'act_view_map', 'dlg_map_title', 'map_base_map',
                  'map_base_sat', 'map_fit', 'map_hint', 'map_tiles_failed',
                  'map_fallback', 'map_pin_start', 'map_pin_end', 'map_elev',
                  'map_attr_amap', 'map_no_street', 'map_follow', 'map_follow_tip',
                  'map_now', 'map_now_elev', 'map_no_track'):
            check(T(k) and not T(k).startswith(k + '|')
                  and ('{' not in T(k) or k in ('map_stat', 'map_now', 'map_now_elev')),
                  f'{lang}: {k} 已翻译')
        check('{n}' in T('map_stat') and '{dist}' in T('map_stat'),
              f'{lang}: map_stat 占位符完整')
        check('{t}' in T('map_now'), f'{lang}: map_now 占位符完整')
        check('{t}' in T('map_now_elev') and '{alt}' in T('map_now_elev'),
              f'{lang}: map_now_elev 占位符完整')
    set_language('zh')

    print('\n[6] 播放器 <-> 地图 实时联动(示例视频)')
    w.load_video(os.path.join(HERE, 'sample_drone.mov'))
    ok = wait_until(lambda: w.frame_index >= 0, 20)
    check(ok, f'示例视频解码首帧(frame_index={w.frame_index})')
    w.track_map_btn.click()
    ok = wait_until(lambda: w._map_dlg is not None and w._map_dlg.isVisible()
                    and w._map_dlg.current_marker().get('active'), 20)
    md = w._map_dlg
    check(ok and md is not None, '打开非模态地图窗口并出现当前位置蓝点')
    st = md.current_marker()
    check(abs(st['ms'] - w.current_time_ms()) < 1.0,
          f"蓝点初始位置与当前帧一致(蓝点 {st['ms']:.0f} ms / 当前帧 {w.current_time_ms():.0f} ms)")
    check(QApplication.activeModalWidget() is None, '地图窗口不阻塞主界面')

    # 播放 -> 蓝点随当前位置实时移动
    w.play()
    ok = wait_until(lambda: w.frame_index >= 5 and md.current_marker().get('active'), 15)
    ms_a = md.current_marker()['ms']
    lat_a = md.current_marker()['lat']
    check(ok and ms_a > st['ms'] + 50, f'播放时蓝点随时间推进({st["ms"]:.0f} -> {ms_a:.0f} ms)')
    ok2 = wait_until(lambda: md.current_marker()['ms'] >= ms_a + 200, 15)
    st2 = md.current_marker()
    check(ok2 and abs(st2['ms'] - w.current_time_ms()) < 45,
          f"蓝点持续跟随播放位置(蓝点 {st2['ms']:.0f} ms / 视频 {w.current_time_ms():.0f} ms)")
    check(st2['lat'] != lat_a and st2['visible'], '蓝点沿轨迹移动且在视野内')
    w.pause()
    pump(0.25)
    idx_paused = w.frame_index
    pump(0.25)
    check(w.frame_index == idx_paused and w.playing is False, '暂停后画面与蓝点停止推进')

    # 地图上点击轨迹点 -> 视频跳到对应帧
    md.fit_btn.click()
    pump(0.1)
    idx_t = min(60, md.view.n - 1)
    sp = md.view.screen_points()
    target2 = QPoint(int(round(sp[idx_t][0])), int(round(sp[idx_t][1])))
    check(0 <= target2.x() < md.view.width() and 0 <= target2.y() < md.view.height(),
          '目标轨迹点在视野内')
    md.view._handle_click(target2)
    clicked2 = md.view.popup['i']
    ms_t = parse_tc_ms(lean[clicked2][3])
    exp_frame = int(round(ms_t / 1000.0 * w.fps))
    ok = wait_until(lambda: w.frame_index == exp_frame, 15)
    check(ok, f'点击轨迹点 -> 视频跳到对应帧 {exp_frame}(实际 {w.frame_index})')
    check(w.slider.value() == exp_frame and w.time_label.text().startswith(format_ms(w.frame_index / w.fps * 1000.0)),
          f'进度条与时间显示同步到该帧: {w.time_label.text()}')
    ok = wait_until(lambda: abs(md.current_marker()['ms'] - w.current_time_ms()) < 1.0, 5)
    check(ok and md.current_marker()['idx'] == clicked2, '跳帧后蓝点与该点对齐')
    check(md.view.popup is not None, '点击后保留点位信息卡片')

    # 跳帧后继续播放从新位置开始
    w.play()
    ok = wait_until(lambda: w.frame_index > exp_frame + 1, 10)
    w.pause()
    check(ok and w.frame_index < w.frame_count, f'从跳转位置继续播放(帧 {exp_frame} -> {w.frame_index})')

    # ---- [6b] 地图窗口播放控制 <-> 主界面播放控制 联动 ----
    print('\n[6b] 地图窗口播放控制与主界面联动')
    check(md.play_btn.text() == T('btn_play') and md.prev_btn.text() == T('btn_prev')
          and md.next_btn.text() == T('btn_next'), '地图窗口有播放/上一帧/下一帧按钮')
    stp = md.playback_state()
    check(stp['count'] == w.frame_count and stp['frame'] == w.frame_index
          and stp['playing'] is False, f"地图进度条与主界面同步(帧 {stp['frame']}/{stp['count']})")
    check(md.time_slider.maximum() == w.frame_count - 1 and md.time_slider.value() == w.frame_index,
          '地图进度条范围与当前帧一致')
    check(md.time_label.text() == f'{format_ms(w.current_time_ms())} / {format_ms(w.frame_count / w.fps * 1000.0)}',
          f"地图时间显示与主界面一致: {md.time_label.text()}")

    # 进度条直接跳转 -> 主界面跳到对应帧
    md.time_slider.setValue(10)
    ok = wait_until(lambda: w.frame_index == 10, 10)
    check(ok and w.slider.value() == 10, '设置地图进度条 -> 主界面视频跳到对应帧')
    ok = wait_until(lambda: md.playback_state()['frame'] == 10 and md.time_slider.value() == 10, 5)
    check(ok and format_ms(w.current_time_ms()) in md.time_label.text(),
          f"主界面帧位置回写到地图进度条与时间: {md.time_label.text()}")

    # 地图窗口点播放 -> 主界面开始播放, 地图按钮变暂停, 进度条走动
    md.play_btn.click()
    check(w.playing is True and md.play_btn.text() == T('btn_pause'),
          '点地图窗口播放 -> 主界面开始播放, 按钮同步为暂停')
    ok = wait_until(lambda: w.frame_index >= 16 and md.playback_state()['frame'] == w.frame_index, 15)
    check(ok and md.time_slider.value() == w.frame_index,
          f"播放时地图进度条跟随走动(帧 {w.frame_index})")
    # 主界面暂停 -> 地图按钮回到播放
    w.pause()
    check(md.play_btn.text() == T('btn_play') and md.playback_state()['playing'] is False,
          '主界面暂停 -> 地图窗口按钮同步为播放')
    # 主界面播放按钮 -> 地图按钮变暂停; 再点地图窗口暂停 -> 主界面暂停
    w.play_btn.click()
    check(w.playing is True and md.play_btn.text() == T('btn_pause'),
          '主界面点播放 -> 地图窗口按钮同步为暂停')
    wait_until(lambda: w.frame_index >= 20, 10)
    md.play_btn.click()
    check(w.playing is False and md.play_btn.text() == T('btn_play'),
          '点地图窗口暂停 -> 主界面暂停, 按钮同步为播放')
    pump(0.15)
    fi = w.frame_index
    pump(0.2)
    check(w.frame_index == fi, '暂停后视频不再推进')

    # 上一帧 / 下一帧
    md.next_btn.click()
    ok = wait_until(lambda: w.frame_index == fi + 1, 10)
    check(ok and md.time_slider.value() == fi + 1, f'地图窗口「下一帧」-> 主界面帧 {fi} -> {fi + 1}')
    md.prev_btn.click()
    ok = wait_until(lambda: w.frame_index == fi, 10)
    check(ok and md.time_slider.value() == fi, '地图窗口「上一帧」-> 主界面回到上一帧')

    # 拖动地图进度条: 拖动时暂停, 松开后恢复原来的播放状态
    md.play_btn.click()
    check(w.playing is True, '准备: 主界面处于播放状态')
    md.time_slider.sliderPressed.emit()
    check(w.playing is False, '开始拖动地图进度条时主界面暂停')
    md.time_slider.sliderMoved.emit(30)
    ok = wait_until(lambda: w.frame_index == 30, 10)
    check(ok, '拖动地图进度条过程中视频跟随跳帧')
    md.time_slider.sliderReleased.emit()
    check(w.playing is True, '松开地图进度条后恢复播放')
    ok = wait_until(lambda: w.frame_index > 31, 10)
    check(ok, '恢复播放后继续推进')
    w.pause()
    pump(0.1)

    # ---- [6d] 播放中跳转稳定性(bug 回归: 跳转被旧墙钟拉走 / 旧帧回写 UI) ----
    print('\n[6d] 播放中跳转稳定性: 主界面/地图时间轴均准确跳转')
    import numpy as np

    e0 = w.decoder.epoch()
    w.request_seek(7)
    check(w.decoder.epoch() == e0 + 1 and w._pending_seek == 7,
          '每次跳转递增 seek 世代并记录目标帧')
    ok = wait_until(lambda: w.frame_index == 7, 8)
    check(ok and w._pending_seek is None, '目标帧到达后清除挂起状态')
    stale_epoch = w.decoder.epoch() - 1
    fi = w.frame_index
    w.on_frame_ready(0, np.zeros((2, 2, 3), dtype=np.uint8), epoch=stale_epoch)
    check(stale_epoch >= 0 and w.frame_index == fi,
          '跳转前排队的旧世代帧被丢弃, 不把 UI 拉回旧位置')

    # 墙钟累计一段时间后播放中跳转, 复现旧 bug(clock 未 restart -> 位置被拉走/播放中止)
    w.play()
    ok = wait_until(lambda: w.frame_index >= 15, 10)
    check(ok, '准备: 已连续播放一段时间(墙钟累计)')
    for target in (60, 4, 48, 9):
        w.slider.setValue(target)          # 只发 valueChanged: 模拟点击主界面时间轴
        ok = wait_until(lambda t=target: w.frame_index >= t, 8)
        check(ok, f'播放中点主界面时间轴 -> 到达帧 {target}(实际 {w.frame_index})')
        pump(0.2)
        check(w.playing and target <= w.frame_index <= target + 20
              and w.slider.value() == w.frame_index,
              f'帧 {target} 停留稳定, 未被旧时钟拉走(当前 {w.frame_index})')
    for target in (55, 2, 40):
        md.time_slider.setValue(target)    # 地图时间轴(非拖动)同样只发 valueChanged
        ok = wait_until(lambda t=target: w.frame_index >= t, 8)
        check(ok, f'播放中点地图时间轴 -> 到达帧 {target}(实际 {w.frame_index})')
        pump(0.2)
        check(w.playing and target <= w.frame_index <= target + 20
              and md.time_slider.value() == w.frame_index,
              f'地图时间轴跳转后位置稳定(当前 {w.frame_index})')
    w.pause()
    pump(0.15)

    # ---- [6c] 切换视频/字幕: 地图窗口不关闭, 同步切到新轨迹 ----
    print('\n[6c] 切换视频/字幕时地图窗口保持打开并同步轨迹')
    old_view = md.view
    w.load_srt(SRT)
    pump(0.3)
    check(w._map_dlg is md and md.isVisible(), '重新加载字幕时地图窗口不关闭')
    check(md.view is old_view and md.view.n == len(pts),
          '地图窗口原地刷新轨迹数据(视图不重建, 点数一致)')
    check(md.stat_label.text() == T('map_stat', n=len(pts),
                                    dist=format_distance(track_distance(pts))),
          '轨迹统计(点数/总长)随之刷新')

    tmpdir = tempfile.mkdtemp(prefix='mge_map_switch_')
    try:
        mov2 = os.path.join(tmpdir, 'river_farm.mov')
        shutil.copyfile(os.path.join(HERE, 'sample_drone.mov'), mov2)
        n2 = 12
        with open(os.path.join(tmpdir, 'river_farm.srt'), 'w', encoding='utf-8') as f:
            f.write(make_srt(29.580000, 121.530000, n2))
        view_before = md.view
        w.load_video(mov2)
        ok = wait_until(lambda: w.frame_index >= 0 and md.current_marker().get('active'), 20)
        check(ok, '切换视频后解码首帧并出现新轨迹蓝点')
        check(w._map_dlg is md and md.isVisible(), '主界面切换视频文件时地图窗口保持打开')
        check(md.view is view_before and md.view.n == n2,
              f'地图轨迹同步切换到新视频({md.view.n} 点)')
        p0 = md.view.points[0]
        check(abs(p0[0] - 29.58) < 1e-4 and abs(p0[1] - 121.53) < 1e-4,
              f'新轨迹坐标来自新视频的 SRT: {p0[0]:.4f}, {p0[1]:.4f}')
        check('river_farm' in md.windowTitle() and 'sample_drone' not in md.windowTitle(),
              f'地图窗口标题同步为新视频名: {md.windowTitle()}')
        stp = md.playback_state()
        check(stp['count'] == w.frame_count and stp['frame'] == w.frame_index,
              '切换视频后播放进度重新同步')
        ok = wait_until(lambda: abs(md.current_marker()['ms'] - w.current_time_ms()) < 45, 5)
        check(ok and md.current_marker()['idx'] <= 1, '新轨迹蓝点位于起点附近')

        # 切回原视频 -> 轨迹切回来
        w.load_video(os.path.join(HERE, 'sample_drone.mov'))
        ok = wait_until(lambda: w.frame_index >= 0 and md.current_marker().get('active'), 20)
        check(ok and w._map_dlg is md and md.view.n == len(pts)
              and 'sample_drone' in md.windowTitle(),
              f'切回原视频 -> 地图窗口仍在并切回原轨迹({md.view.n} 点)')

        # 切到没有 SRT/GPS 的视频 -> 窗口保留, 轨迹列表不被清空(只清蓝点)
        mov3 = os.path.join(tmpdir, 'no_gps.mov')
        shutil.copyfile(os.path.join(HERE, 'sample_drone.mov'), mov3)
        w.load_video(mov3)
        ok = wait_until(lambda: w.frame_index >= 0, 20)
        pump(0.2)
        check(ok and w._map_dlg is md and md.isVisible(), '切换到无字幕视频时地图窗口仍保持打开')
        check(md.track_list.count() >= 2 and md.view.n > 0
              and not md.view.banner_visible(),
              '无 GPS 轨迹时保留已有轨迹列表与折线, 不弹「无轨迹」提示')
        check(md.current_marker()['active'] is False
              and md.playback_state()['count'] == w.frame_count,
              '当前视频无轨迹时蓝点清空, 播放进度仍同步')
        check(md.map_state()['points'] > 0 and bool(md.view.attribution_text()),
              '保留轨迹状态下地图状态正常')
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    # ---- [7] 地图窗口摆放: 不遮挡主界面 / 全屏时不遮挡播放画面 ----
    print('\n[7] 地图窗口摆放: 不遮挡主界面 / 全屏时不遮挡播放画面')
    avail = (w.screen() or QApplication.primaryScreen()).availableGeometry()
    w.load_video(os.path.join(HERE, 'sample_drone.mov'))   # 恢复为带轨迹的视频
    wait_until(lambda: w.frame_index >= 0, 20)
    md.close()
    pump(0.3)
    check(w._map_dlg is None, '关闭地图窗口')

    w.showNormal()
    w.setGeometry(avail.left() + 30, avail.top() + 30, 1000, 740)
    pump(0.4)
    w.track_map_btn.click()
    ok = wait_until(lambda: w._map_dlg is not None and w._map_dlg.isVisible()
                    and w._map_dlg.current_marker().get('active'), 20)
    md = w._map_dlg
    pump(0.3)
    fg, dg = w.frameGeometry(), md.frameGeometry()
    check(ok and fg.intersected(dg).isEmpty(), '主界面旁有空位时, 弹出的地图窗口完全不遮挡主界面')
    check(avail.contains(dg), '地图窗口完整落在屏幕可用区域内')
    check(dg.left() >= fg.right() + 1,
          f'地图窗口紧贴主界面右侧摆放(主 {fg.left()},{fg.top()} {fg.width()}x{fg.height()}'
          f' / 地图 {dg.left()},{dg.top()} {dg.width()}x{dg.height()})')
    check(dg.width() >= md.minimumWidth() and dg.height() >= md.minimumHeight(),
          '地图窗口按可用空间自适应大小且不小于最小尺寸')

    # 全屏: 用 1280x720 的「大画面」模拟 4K 视频铺满屏幕, 检验重叠面积
    saved = (w.frame_width, w.frame_height, w.last_pixmap)
    w.frame_width, w.frame_height = 3840, 2160        # 模拟 4K 素材
    w.last_pixmap = QPixmap(1280, 720)
    w.last_pixmap.fill(QColor('#202020'))
    w.video_label.setPixmap(w.last_pixmap)
    w.showFullScreen()
    ok = wait_until(lambda: w.isFullScreen() and w.frameGeometry().width() >= avail.width() - 40, 5)
    pump(0.6)                     # 等待 changeEvent 触发的重新摆放
    v = w._video_global_rect()
    dg = md.frameGeometry()
    check(ok and md.isVisible(),
          f'主界面全屏时地图窗口仍可见(full={w.isFullScreen()}, geo={w.frameGeometry()})')
    check(rect_area(v) > 0.25 * rect_area(avail) and v.width() >= 1200,
          f'模拟视频画面占据屏幕主要区域({v.width()}x{v.height()})')
    check(avail.contains(dg) and dg.width() >= md.minimumWidth()
          and dg.height() >= md.minimumHeight(),
          f'全屏时地图窗口仍在屏幕内: {dg.width()}x{dg.height()} @ {dg.left()},{dg.top()}')
    check(rect_area(dg) <= 0.12 * rect_area(avail) and rect_area(dg) <= 0.3 * rect_area(v),
          f'全屏时地图窗口缩到最小并让开画面中央(占屏 {rect_area(dg) * 100.0 / rect_area(avail):.1f}%'
          f' / 占播放画面 {rect_area(dg) * 100.0 / rect_area(v):.1f}%)')
    check(min(abs(dg.left() - avail.left()),
              abs(dg.right() + 1 - (avail.right() + 1))) <= 2,
          '全屏时地图窗口自动贴到屏幕侧边(让开画面中央)')

    # 退出全屏 -> 地图窗口回到主界面旁边
    w.showNormal()
    w.setGeometry(avail.left() + 30, avail.top() + 30, 1000, 740)
    ok = wait_until(lambda: not w.isFullScreen(), 5)
    pump(0.6)
    fg, dg = w.frameGeometry(), md.frameGeometry()
    check(ok and fg.intersected(dg).isEmpty(), '退出全屏后地图窗口重新回到主界面旁边, 不遮挡')

    # 主界面最大化(占满屏幕)时同样尽量不遮挡播放画面
    w.showMaximized()
    ok = wait_until(lambda: w.isMaximized() and w.frameGeometry().width() >= avail.width() - 40, 5)
    pump(0.6)
    v = w._video_global_rect()
    dg = md.frameGeometry()
    ov = dg.intersected(v)
    check(ok and avail.contains(dg), '主界面最大化时地图窗口在屏幕内')
    check(rect_area(ov) <= 0.25 * rect_area(v),
          f'最大化时与播放画面重叠很小({rect_area(ov) * 100.0 / max(1, rect_area(v)):.1f}% 画面'
          f' / 地图窗口的 {rect_area(ov) * 100.0 / max(1, rect_area(dg)):.1f}%)')

    w.showNormal()
    w.frame_width, w.frame_height, w.last_pixmap = saved
    if saved[2] is not None:
        w.video_label.setPixmap(saved[2])
    md.close()
    pump(0.3)
    check(w._map_dlg is None, '测试结束关闭地图窗口')

    print('\n全部通过')
    w.close()
    app.quit()


if __name__ == '__main__':
    main()
