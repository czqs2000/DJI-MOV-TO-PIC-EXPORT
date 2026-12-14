# -*- coding: utf-8 -*-
"""解码方式回归: 软/硬解码选项 / 后端状态显示 / 7 语言 / 快速预览缩放 / 设置记忆。"""
import os
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import cv2
import numpy as np
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication, QLabel
from mov_gps_exporter import (create_app, open_capture, Decoder, DECODE_MODES,
                              ORG_NAME, APP_NAME, HW_ACCEL_NAMES)
import mov_gps_exporter as m
from i18n import T, LANGS, set_language

DJI = os.path.join(ROOT, 'dist', 'dji_0052.mov')


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    app, w = create_app()

    print('\n[1] 解码方式下拉框')
    check(DECODE_MODES == ('auto', 'gpu', 'cpu'), '三种解码模式')
    data = [w.decode_combo.itemData(i) for i in range(w.decode_combo.count())]
    check(data == list(DECODE_MODES), f'下拉框选项: {data}')
    check(w.decode_combo.currentData() == 'auto', '默认自动(优先 GPU)')
    check(w._lbl_decode.text() == T('label_decode'), '解码方式标签')
    for lang in LANGS:
        set_language(lang)
        w.retranslate_ui()
        check(w.decode_combo.itemText(0) == T('decode_auto') and
              w.decode_combo.itemText(2) == T('decode_cpu'),
              f'{lang} 解码方式文案已翻译')
        check([w.decode_combo.itemData(i) for i in range(3)] == list(DECODE_MODES),
              f'{lang} 切换语言后选项数据不丢失')
    set_language('zh')
    w.retranslate_ui()

    print('\n[2] open_capture 后端选择')
    cap, info = open_capture(os.path.join(HERE, 'sample_drone.mov'), 'cpu')
    check(cap.isOpened() and info['hw'] == 0, '软件解码模式 hw=0')
    cap.release()
    if os.path.isfile(DJI):
        for mode in ('auto', 'gpu'):
            cap, info = open_capture(DJI, mode)
            check(cap.isOpened(), f'{mode} 可打开真实 DJI 视频')
            check(info['hw'] > 0 and info['backend'] == 'FFMPEG',
                  f'{mode} 实际启用 GPU ({HW_ACCEL_NAMES.get(info["hw"])})')
            check(not info['fallback'], f'{mode} 未回退软件解码')
            cap.release()
        cap, info = open_capture(DJI, 'cpu')
        check(info['hw'] == 0, 'cpu 模式强制软件解码')
        cap.release()
    else:
        print('  (跳过 DJI 视频硬件解码验证: 文件不存在)')

    print('\n[3] 预览使用快速缩放(不影响导出画质)')
    calls = []
    orig_resize = m.cv2.resize

    def spy(frame, dsize, *args, **kwargs):
        calls.append(kwargs.get('interpolation'))
        return orig_resize(frame, dsize, *args, **kwargs)

    m.cv2.resize = spy
    try:
        d = Decoder('x', 25.0, 10, (60, 40), 'cpu')
        d._emit(0, np.zeros((200, 300, 3), np.uint8), (60, 40))
    finally:
        m.cv2.resize = orig_resize
    check(calls == [cv2.INTER_LINEAR],
          '预览降采样用 INTER_LINEAR (INTER_AREA 在 5.3K 上需 ~19ms)')

    print('\n[4] 切换模式即时重建解码线程并显示实际状态')
    if os.path.isfile(DJI):
        w.load_video(DJI)
        pump(app, 2.0)
        check(w.decoder is not None and w.frame_index >= 0, '真实 DJI 视频已加载')
        w.decode_combo.setCurrentIndex(w.decode_combo.findData('gpu'))
        pump(app, 2.0)
        check(w.decode_mode == 'gpu' and w.decoder is not None
              and w.decoder.mode == 'gpu', 'GPU 模式传给解码线程')
        check('GPU' in w.hw_label.text() and 'FFMPEG' in w.hw_label.text(),
              f'状态栏显示真实后端: {w.hw_label.text()}')
        w.decode_combo.setCurrentIndex(w.decode_combo.findData('cpu'))
        pump(app, 2.0)
        check(w.decoder.mode == 'cpu', '软件模式传给解码线程')
        check(T('decode_sw_label') in w.hw_label.text(),
              f'状态栏显示软件解码: {w.hw_label.text()}')
        w.decode_combo.setCurrentIndex(w.decode_combo.findData('auto'))

    print('\n[5] 解码模式记忆')
    w._save_settings()
    s = QSettings(ORG_NAME, APP_NAME)
    check(s.value('decode_mode') == w.decode_mode, 'decode_mode 写入 QSettings')
    w.close()
    QSettings(ORG_NAME, APP_NAME).clear()
    print('\n解码方式测试全部通过。')


if __name__ == '__main__':
    main()
