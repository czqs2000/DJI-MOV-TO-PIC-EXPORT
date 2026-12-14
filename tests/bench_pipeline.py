# -*- coding: utf-8 -*-
"""基准测试: 量化 4K 视频播放各阶段耗时, 定位卡顿瓶颈。"""
import os
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import cv2
import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtCore import Qt

RES = {'4k': (3840, 2160), '5.3k': (5472, 3078)}
W, H = RES.get(sys.argv[1] if len(sys.argv) > 1 else '4k', RES['4k'])
VIDEO = os.path.join(HERE, 'bench_%dx%d.mov' % (W, H))
FPS, N = 25, 60
DISPLAY = (1000, 563)


def make_video():
    if os.path.isfile(VIDEO):
        return
    w = cv2.VideoWriter(VIDEO, cv2.VideoWriter_fourcc(*'mp4v'), FPS, (W, H))
    assert w.isOpened()
    base = np.zeros((H, W, 3), np.uint8)
    for i in range(N):
        f = base.copy()
        cv2.putText(f, f'BENCH {i:03d}', (300, 1000),
                    cv2.FONT_HERSHEY_SIMPLEX, 6, (255, 255, 255), 12)
        cv2.circle(f, (300 + i * 40, 1400), 120, (30, 90, 220 + i), -1)
        w.write(f)
    w.release()
    print('生成 4K 测试视频 %.1f MB' % (os.path.getsize(VIDEO) / 1048576))


def bench(fn, n=20, label=''):
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        ts.append((time.perf_counter() - t) * 1000)
    print(f'  {label:42s} 平均 {np.mean(ts):7.1f} ms  最大 {np.max(ts):7.1f} ms')
    return np.mean(ts)


def main():
    make_video()
    app = QApplication([])
    cap = cv2.VideoCapture(VIDEO)
    print('视频: %dx%d fps=%s' % (W, H, cap.get(cv2.CAP_PROP_FPS)))
    print('每帧预算(25fps): 40 ms\n')

    # 1. 纯解码
    def decode():
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0) if False else None
        ok, f = cap.read()
        assert ok
    bench(decode, 20, 'cv2.VideoCapture.read() 顺序解码')

    # 2. 随机 seek + 解码 (当前播放器掉帧时的行为)
    def seek_decode():
        cap.set(cv2.CAP_PROP_POS_FRAMES, np.random.randint(0, N))
        cap.read()
    bench(seek_decode, 12, 'set(POS_FRAMES) 随机寻帧 + read()')

    cap.set(cv2.CAP_PROP_POS_FRAMES, 10)
    ok, frame = cap.read()
    assert ok

    # 3. 色彩转换
    bench(lambda: cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), 20, 'cvtColor BGR->RGB (全分辨率拷贝)')

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    bench(lambda: QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy(),
          20, 'QImage(...).copy() (全分辨率再拷贝一次)')

    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy()
    pix = QPixmap.fromImage(qimg)
    bench(lambda: QPixmap.fromImage(qimg), 20, 'QPixmap.fromImage (全分辨率)')
    bench(lambda: pix.scaled(DISPLAY[0], DISPLAY[1], Qt.KeepAspectRatio, Qt.SmoothTransformation),
          20, 'QPixmap.scaled SmoothTransformation 4K->1000px')
    bench(lambda: pix.scaled(DISPLAY[0], DISPLAY[1], Qt.KeepAspectRatio, Qt.FastTransformation),
          20, 'QPixmap.scaled FastTransformation 4K->1000px')

    # 4. 完整现状管线
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    def current_pipeline():
        ok, f = cap.read()
        if not ok:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, f = cap.read()
        r = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        hh, ww, cc = r.shape
        q = QImage(r.data, ww, hh, cc * ww, QImage.Format_RGB888).copy()
        p = QPixmap.fromImage(q)
        p.scaled(DISPLAY[0], DISPLAY[1], Qt.KeepAspectRatio, Qt.SmoothTransformation)
    bench(current_pipeline, 20, '【现状完整管线】解码+转换+拷贝+平滑缩放')

    # 5. 新方案: 解码线程按显示尺寸降采样后再转换
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    def new_pipeline():
        ok, f = cap.read()
        if not ok:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, f = cap.read()
        small = cv2.resize(f, DISPLAY, interpolation=cv2.INTER_AREA)
        r = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        hh, ww, cc = r.shape
        q = QImage(r.data, ww, hh, cc * ww, QImage.Format_RGB888).copy()
        QPixmap.fromImage(q)
    bench(new_pipeline, 20, '【新方案】解码+降采样到显示尺寸+小图转换')
    cap.release()


if __name__ == '__main__':
    main()
