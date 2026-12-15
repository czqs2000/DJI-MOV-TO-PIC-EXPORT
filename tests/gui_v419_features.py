# -*- coding: utf-8 -*-
"""v4.19/v4.20 回归: 双击视频切换全屏 / 悬停轨迹手型指针 / 底图名称 /
OSM 地图与卫星图 / 移除吉林一号图源。"""
import os
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from mov_gps_exporter import create_app, ORG_NAME, APP_NAME
from map_view import (TileMapWidget, tile_url, tile_user_agent, BASE_MODES)
import map_view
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


def send_mouse(obj, etype, pos, button=Qt.NoButton, buttons=Qt.NoButton):
    gp = obj.mapToGlobal(QPoint(int(pos.x()), int(pos.y())))
    ev = QMouseEvent(etype, QPointF(pos), QPointF(gp), button, buttons,
                     Qt.NoModifier)
    QApplication.sendEvent(obj, ev)


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    set_language('zh')
    orig_ensure_tile = TileMapWidget._ensure_tile
    TileMapWidget._ensure_tile = lambda self, *a, **k: None
    app, w = create_app()
    try:
        w.add_files([MOV])
        check(wait_until(lambda: w.frame_index >= 0, 20), '加载示例视频并解码首帧')
        w.pause()
        pump(0.1)

        print('\n[1] 播放画面双击切换全屏')
        check(w.video_label.toolTip() == T('video_dblclick_tip'),
              '播放画面有双击全屏提示')
        check(not w._video_fullscreen, '初始非全屏')
        send_mouse(w.video_label, QEvent.MouseButtonDblClick, QPoint(30, 30),
                   Qt.LeftButton, Qt.LeftButton)
        pump(0.3)
        check(w._video_fullscreen and w.isFullScreen(),
              '双击播放画面进入全屏播放')
        check(w.fullscreen_btn.text() == T('btn_fullscreen_exit'),
              '全屏按钮变为退出全屏')
        send_mouse(w.video_label, QEvent.MouseButtonDblClick, QPoint(30, 30),
                   Qt.LeftButton, Qt.LeftButton)
        pump(0.4)
        check(not w._video_fullscreen and not w.isFullScreen(),
              '全屏下再次双击播放画面退出全屏')
        check(w.fullscreen_btn.text() == T('btn_fullscreen'),
              '退出全屏后按钮文案恢复')
        if w._map_dlg is not None:
            w._close_map_dialog()
            pump(0.2)

        print('\n[2] 底图名称: 高德地图 / 高德卫星图 / OSM地图 / OSM卫星图')
        check(T('map_base_map') == '高德地图', '地图选项中文名为「高德地图」')
        check(T('map_base_sat') == '高德卫星图', '卫星图选项中文名为「高德卫星图」')
        check(T('map_base_osm') == 'OSM地图' and T('map_base_osm_sat') == 'OSM卫星图',
              '新增 OSM地图 / OSM卫星图 选项')
        check(BASE_MODES == ('map', 'sat', 'osm', 'osm_sat'),
              '底图模式集合 map/sat/osm/osm_sat')
        w.open_track_map()
        pump(0.3)
        dlg = w._map_dlg
        check(dlg is not None and dlg.isVisible(), '地图窗口打开')
        combo = dlg.base_combo
        check(combo.count() == 4, '底图下拉框有 4 个选项')
        texts = [combo.itemText(i) for i in range(combo.count())]
        check(texts == ['高德地图', '高德卫星图', 'OSM地图', 'OSM卫星图'],
              f'下拉框当前文案 {texts}')
        check([combo.itemData(i) for i in range(combo.count())]
              == ['map', 'sat', 'osm', 'osm_sat'], '下拉框数据项 map/sat/osm/osm_sat')
        check(not any('吉林' in t for t in texts), '下拉框不再包含吉林一号图源')
        check(bool(combo.toolTip()) and 'OSM' in combo.toolTip(),
              '底图下拉框有说明提示')

        print('\n[3] 鼠标悬停轨迹显示点击手型指针')
        view = dlg.view
        check(dlg.width() > 300 and dlg.height() > 200, '地图窗口尺寸有效')
        pts = view.screen_points()
        check(len(pts) >= 3, '屏幕轨迹点存在')
        W, H = view.width(), view.height()
        hit = None
        for x, y in pts:
            if 12 <= x <= W - 12 and 12 <= y <= H - 12:
                hit = QPoint(int(round(x)), int(round(y)))
                break
        check(hit is not None, '找到控件内的轨迹点用于悬停')
        send_mouse(view, QEvent.MouseMove, hit)
        check(view.cursor().shape() == Qt.PointingHandCursor,
              '悬停轨迹上 -> 点击手型指针')
        far = None
        for cand in (QPoint(4, 4), QPoint(W - 4, 4), QPoint(4, H - 4),
                     QPoint(W - 4, H - 4)):
            dmin = min(max(abs(cand.x() - x), abs(cand.y() - y))
                       for x, y in pts)
            if dmin > 40:
                far = cand
                break
        check(far is not None, '找到远离轨迹的空白位置')
        send_mouse(view, QEvent.MouseMove, far)
        check(view.cursor().shape() == Qt.OpenHandCursor,
              '移出轨迹 -> 恢复抓手指针')
        send_mouse(view, QEvent.MouseButtonPress, hit, Qt.LeftButton,
                   Qt.LeftButton)
        check(view.cursor().shape() == Qt.ClosedHandCursor, '按下轨迹 -> 拖拽抓拳头')
        send_mouse(view, QEvent.MouseMove, hit + QPoint(1, 1), Qt.NoButton,
                   Qt.LeftButton)
        check(view.cursor().shape() == Qt.ClosedHandCursor, '拖拽中保持抓拳头')
        send_mouse(view, QEvent.MouseButtonRelease, hit + QPoint(1, 1),
                   Qt.LeftButton, Qt.NoButton)
        pump(0.1)
        send_mouse(view, QEvent.MouseMove, hit)
        check(view.cursor().shape() == Qt.PointingHandCursor,
              '松开后悬停轨迹恢复手型指针')
        QApplication.sendEvent(view, QEvent(QEvent.Leave))
        check(view.cursor().shape() == Qt.OpenHandCursor,
              '鼠标离开地图恢复抓手指针')

        print('\n[4] OSM 地图 / OSM 卫星图 与移除吉林一号')
        check(tile_url('osm', 'map', 10, 843, 387)
              == 'https://tile.openstreetmap.org/10/843/387.png',
              'OSM 标准瓦片地址(z/x/y)')
        check(tile_url('esri', 'sat', 5, 16, 10).endswith(
                  '/World_Imagery/MapServer/tile/5/10/16'),
              'OSM 卫星图使用 Esri World Imagery 地址')
        ua = tile_user_agent('osm')
        check(b'DJI-MOV-TO-PIC-EXPORT' in ua and b'Mozilla' not in ua,
              f'OSM 请求使用应用专属 User-Agent: {ua!r}')
        check(b'Mozilla' in tile_user_agent('amap'), '其他图源保持原 User-Agent')
        check(not hasattr(map_view, 'ask_jl1_credentials')
              and not hasattr(map_view, 'Jilin1KeyDialog')
              and not hasattr(map_view, 'get_jl1_credentials')
              and not hasattr(map_view, 'has_jl1_credentials'),
              '吉林一号相关接口/弹窗已移除')
        check(T('map_base_jl1') == 'map_base_jl1' and T('map_attr_jl1') == 'map_attr_jl1',
              '吉林一号多语言词条已移除')

        # 切到 OSM 地图: provider=osm, WGS84 不纠偏, 版权标注 OpenStreetMap
        combo.setCurrentIndex(combo.findData('osm'))
        pump(0.1)
        check(dlg.base_kind == 'osm' and view.base_mode == 'osm'
              and view.base_kind == 'map' and view.provider == 'osm',
              'OSM地图 -> provider=osm / kind=map')
        check(abs(view._dpts[0][0] - view.points[0][0]) < 1e-9
              and abs(view._dpts[0][1] - view.points[0][1]) < 1e-9,
              'OSM 底图直接使用 WGS84 坐标(不做 GCJ-02 纠偏)')
        check(T('map_attr_osm') in view.attribution_text()
              and 'OpenStreetMap' in view.attribution_text(),
              f'OSM 版权标注: {view.attribution_text()}')
        check(view.map_state()['provider'] == 'osm'
              and view.map_state()['base_mode'] == 'osm', 'map_state 反映 OSM 地图')

        # 切到 OSM 卫星图: Esri World Imagery, 卫星类型
        combo.setCurrentIndex(combo.findData('osm_sat'))
        pump(0.1)
        check(dlg.base_kind == 'osm_sat' and view.base_mode == 'osm_sat'
              and view.base_kind == 'sat' and view.provider == 'esri',
              'OSM卫星图 -> 使用 Esri World Imagery 卫星瓦片')
        check('World Imagery' in view.attribution_text(),
              f'OSM 卫星图版权标注 Esri: {view.attribution_text()}')
        check(view.map_state()['provider'] == 'esri'
              and view.map_state()['base_mode'] == 'osm_sat',
              'map_state 反映 OSM 卫星图')
        check(abs(view._dpts[0][0] - view.points[0][0]) < 1e-9,
              'OSM 卫星图同样使用 WGS84 坐标')

        # 切回高德地图 / 高德卫星图
        combo.setCurrentIndex(combo.findData('map'))
        pump(0.1)
        check(dlg.base_kind == 'map' and view.provider == 'amap'
              and view.base_kind == 'map' and view.base_mode == 'map',
              '切回高德地图 -> provider=amap, 恢复 GCJ-02')
        check(abs(view._dpts[0][0] - view.points[0][0]) > 1e-4,
              '高德底图对境内轨迹做 GCJ-02 纠偏')
        combo.setCurrentIndex(combo.findData('sat'))
        pump(0.1)
        check(dlg.base_kind == 'sat' and view.provider == 'amap'
              and view.base_kind == 'sat', '切回高德卫星图')

        # 记住 OSM 卫星图选项
        combo.setCurrentIndex(combo.findData('osm_sat'))
        pump(0.1)
        w._close_map_dialog()
        pump(0.25)
        check(w.settings.value('map_base') == 'osm_sat', '关闭后记住 OSM 卫星图底图')
        w.open_track_map()
        pump(0.3)
        dlg2 = w._map_dlg
        check(dlg2 is not None and dlg2.base_kind == 'osm_sat'
              and dlg2.view.provider == 'esri' and dlg2.view.base_kind == 'sat',
              '重新打开沿用 OSM 卫星图底图')
        w._close_map_dialog()
        pump(0.25)
        # 旧版本保存的吉林一号选项已不存在 -> 自动回退默认卫星图
        w.settings.setValue('map_base', 'jl1')
        w.open_track_map()
        pump(0.3)
        dlg3 = w._map_dlg
        check(dlg3 is not None and dlg3.base_kind == 'sat'
              and dlg3.view.provider == 'amap',
              '旧设置 jl1 自动回退高德卫星图, 不报错')
        w._close_map_dialog()
        pump(0.25)

        print('\n[5] 7 语言文案')
        for code in LANGS:
            set_language(code)
            check(bool(T('map_base_map')) and bool(T('map_base_sat'))
                  and bool(T('map_base_osm')) and bool(T('map_base_osm_sat'))
                  and bool(T('map_attr_osm')) and bool(T('map_base_tip'))
                  and bool(T('video_dblclick_tip')), f'{code} 文案齐全')
        set_language('zh')
        check(T('map_base_map') == '高德地图' and T('map_base_osm') == 'OSM地图',
              '恢复中文界面')
    finally:
        TileMapWidget._ensure_tile = orig_ensure_tile
        try:
            w.close()
        except Exception:
            pass
        app.quit()
    print('\n全部通过: v4.19/v4.20 双击全屏 / 悬停指针 / 底图名称 / OSM 图源 / 移除吉林一号')


if __name__ == '__main__':
    main()
