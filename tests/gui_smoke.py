# -*- coding: utf-8 -*-
"""无头 GUI 冒烟测试: 拖放列表 -> 点击切换加载 -> 播放/暂停 -> 定位帧
   -> JPG/PNG 导出 -> 命名规则 -> 完整 EXIF 校验。"""
import os
import re
import shutil
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import cv2
from PySide6.QtCore import (QSettings, QMimeData, QUrl, QPoint, QPointF, Qt, QEvent)
from PySide6.QtGui import QDropEvent, QDragEnterEvent
from PySide6.QtWidgets import QApplication
from mov_gps_exporter import (create_app, read_exif_summary, output_name,
                              ORG_NAME, APP_NAME)

MOV = os.path.join(HERE, 'sample_drone.mov')
MOV_B = os.path.join(HERE, 'sample_drone_b.mov')
SRT_B = os.path.join(HERE, 'sample_drone_b.srt')
OUT = os.path.join(HERE, 'gui_out')


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def wait_frame(app, w, target=None, timeout=5.0):
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        app.processEvents()
        if target is None:
            if w.frame_index >= 0:
                return
        elif w.frame_index == target:
            return
        time.sleep(0.005)
    raise AssertionError(f'等待帧 {target} 超时, 当前 {w.frame_index}')


def drop_files(w, paths):
    """模拟把文件从资源管理器拖进列表区。"""
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(p) for p in paths])
    # QAbstractScrollArea 的拖放事件实际投递到 viewport, 再转发给视图
    viewport = w.file_list.viewport()
    enter = QDragEnterEvent(QPoint(20, 20), Qt.CopyAction, mime,
                            Qt.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(viewport, enter)
    assert enter.isAccepted(), '列表区拒绝拖放进入'
    ev = QDropEvent(QPointF(20, 20), Qt.CopyAction, mime, Qt.LeftButton,
                    Qt.KeyboardModifier.NoModifier, QEvent.Type.Drop)
    QApplication.sendEvent(viewport, ev)
    assert ev.isAccepted(), '列表区拒绝放下'


def check_exif(path, cue, ns='S', ew='W'):
    s = read_exif_summary(path)
    assert s['ns'] == ns and s['ew'] == ew, s
    assert abs(s['lat'] - cue.lat) < 1e-6 and abs(s['lon'] - cue.lon) < 1e-6, s
    assert s['datetime'] == cue.shoot_dt and s['subsec'] == cue.subsec, s
    assert abs(s['exposure_time'] - 1 / 500) < 1e-9, s
    assert abs(s['fnumber'] - 2.8) < 1e-9 and s['iso'] == 100, s
    assert abs(s['ev'] + 0.3) < 1e-9 and abs(s['focal_length'] - 24.0) < 1e-9, s
    assert abs(s['altitude'] - 123.45) < 1e-9, s
    return s


def main():
    QSettings(ORG_NAME, APP_NAME).clear()   # 保证测的是全新安装的默认状态
    shutil.copyfile(MOV, MOV_B)
    shutil.copyfile(os.path.join(HERE, 'sample_drone.srt'), SRT_B)
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)

    app, w = create_app()
    assert APP_NAME == 'DJI MOV-TO-PIC EXPORT' and APP_NAME in w.windowTitle(), '应用名未改'
    assert not w.windowIcon().isNull(), '窗口图标未设置'
    assert w.file_list.count() == 0, '全新状态列表应为空'
    print('应用名/图标 OK:', w.windowTitle())

    # ---- 1. 拖入多个文件 ----
    drop_files(w, [MOV, MOV_B])
    assert w.file_list.count() == 2, f'列表应有 2 项, 实际 {w.file_list.count()}'
    assert w.video_path == MOV, '拖入后应自动加载第一个'
    wait_frame(app, w)
    assert w.decoder is not None and w.decoder.isRunning(), '解码线程未启动'
    assert w.frame_count == 75 and len(w.cues) == 75, '视频/同名 SRT 未加载'
    assert w.last_pixmap is not None, '未收到解码帧'
    assert w.ns_combo.currentData() == 'N' and w.ew_combo.currentData() == 'E', '默认值不是北纬/东经'
    assert w.file_list.currentItem().data(Qt.UserRole) == MOV, '当前项未高亮'
    print('拖放 2 个 MOV OK, fps=%s, frames=%s, SRT=%d 段, 显示尺寸=%dx%d'
          % (w.fps, w.frame_count, len(w.cues), *w.fit_display()))

    # ---- 2. 点击列表项切换加载 ----
    w.file_list.itemClicked.emit(w.file_list.item(1))
    wait_frame(app, w)
    assert w.video_path == MOV_B and w.srt_path == SRT_B, '点击列表项未加载对应视频/字幕'
    assert w.file_list.currentItem().data(Qt.UserRole) == MOV_B, '切换后当前项未更新'
    print('点击列表项切换加载 OK ->', os.path.basename(w.video_path))
    w.file_list.itemClicked.emit(w.file_list.item(0))
    wait_frame(app, w)
    assert w.video_path == MOV

    # ---- 3. 播放/暂停/定位 ----
    w.play()
    assert w.playing
    pump(app, 0.6)
    w.pause()
    assert not w.playing and w.frame_index > 0, '播放期间帧未推进'
    print('播放/暂停 OK, 0.6s 推进到帧', w.frame_index)
    w.decoder.seek(40)
    wait_frame(app, w, 40)
    assert w.frame_index == 40
    print('精确 seek 到第 40 帧 OK', w.time_label.text())

    # ---- 4. 导出 JPG ----
    w.out_dir_edit.setText(OUT)
    w.ns_combo.setCurrentIndex(1)   # 南纬
    w.ew_combo.setCurrentIndex(1)   # 西经
    assert w.quality_slider.value() == 95 and w.fmt_combo.currentData() == 'jpg'
    expected_jpg = output_name('sample_drone', 1600.0, 'jpg')
    assert w.name_preview.text() == expected_jpg, f'文件名预览错误: {w.name_preview.text()}'
    w.export_frame()
    assert os.path.isfile(os.path.join(OUT, expected_jpg)), os.listdir(OUT)
    jpg = os.path.join(OUT, expected_jpg)
    s = check_exif(jpg, w.cues[40])
    print('导出 JPG', expected_jpg, 'EXIF:', {k: v for k, v in s.items() if k != 'user_comment'})
    assert cv2.imread(jpg).shape[:2] == (180, 320), '导出分辨率错误'
    print('导出为原始分辨率 320x180 OK')

    # ---- 5. 切换 PNG + 质量 ----
    w.fmt_combo.setCurrentIndex(1)   # PNG
    assert w.fmt_combo.currentData() == 'png'
    assert 'PNG' in w.export_btn.text(), '导出按钮未随格式更新'
    assert '无损' in w.quality_label.text(), '质量提示未随格式更新'
    w.quality_slider.setValue(60)
    expected_png = output_name('sample_drone', 1600.0, 'png')
    assert w.name_preview.text() == expected_png, f'PNG 文件名预览错误: {w.name_preview.text()}'
    w.export_frame()
    png = os.path.join(OUT, expected_png)
    assert os.path.isfile(png), os.listdir(OUT)
    s2 = check_exif(png, w.cues[40])
    assert cv2.imread(png, cv2.IMREAD_UNCHANGED).shape[:2] == (180, 320), 'PNG 分辨率错误'
    assert os.path.getsize(png) > os.path.getsize(jpg), 'PNG 无损文件应大于 JPG'
    print('导出 PNG', expected_png, 'EXIF 全字段一致, 大小', os.path.getsize(png), 'bytes')

    # ---- 6. 拖入 SRT 覆盖当前字幕 & 列表移除 ----
    drop_files(w, [SRT_B])
    assert w.srt_path == SRT_B and w.file_list.count() == 2, '拖入 SRT 应只加载字幕'
    w.file_list.clearSelection()
    w.file_list.item(1).setSelected(True)
    w.remove_selected()
    assert w.file_list.count() == 1, '移除选中失败'
    print('拖入 SRT / 移除列表项 OK')

    # ---- 7. 设置记忆 ----
    w._save_settings()
    assert QSettings(ORG_NAME, APP_NAME).value('fmt') == 'png'
    assert QSettings(ORG_NAME, APP_NAME).value('quality') == 60
    assert len(QSettings(ORG_NAME, APP_NAME).value('file_list', [])) == 1
    print('输出格式/质量/列表记忆 OK')

    w.close()
    QSettings(ORG_NAME, APP_NAME).clear()   # 不留测试状态
    shutil.rmtree(OUT, ignore_errors=True)
    for p in (MOV_B, SRT_B):
        if os.path.isfile(p):
            os.remove(p)
    assert re.match(r'^sample_drone_\d{6}\.jpg$', expected_jpg), '命名不符合 _mmsstt'
    print('\nGUI 冒烟测试通过。')


if __name__ == '__main__':
    main()
