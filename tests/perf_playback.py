# -*- coding: utf-8 -*-
"""播放性能回归: 用真实解码线程播放 4K/5.3K 视频, 测实际帧率与 GUI 主线程阻塞。"""
import os
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication
from mov_gps_exporter import create_app

VIDEOS = [
    ('4K', os.path.join(HERE, 'bench_4k.mov')),
    ('5.3K', os.path.join(HERE, 'bench_5472x3078.mov')),
]
FPS = 25.0


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def main():
    app, w = create_app()
    for label, path in VIDEOS:
        if not os.path.isfile(path):
            print(label, '缺少测试视频, 跳过')
            continue
        w.load_video(path)
        pump(app, 0.5)
        assert w.frame_index >= 0, '首帧未到'
        print(f'\n{label} 源分辨率 {w.frame_width}x{w.frame_height}, 显示尺寸 {w.fit_display()}')

        w.play()
        start = time.perf_counter()
        max_block = 0.0
        blocks = []
        while time.perf_counter() - start < 2.0:
            t = time.perf_counter()
            app.processEvents()
            b = (time.perf_counter() - t) * 1000
            blocks.append(b)
            max_block = max(max_block, b)
            time.sleep(0.002)
        w.pause()
        elapsed = time.perf_counter() - start
        frames = w.frame_index + 1
        eff = frames / elapsed
        print(f'  {elapsed:.2f}s 内推进 {frames} 帧 -> 有效帧率 {eff:.1f} fps (目标 {FPS:.0f})')
        print(f'  GUI 主线程单次事件循环 平均 {sum(blocks)/len(blocks):.2f} ms, 最大 {max_block:.1f} ms')
        print(f'  显示 pixmap {w.last_pixmap.width()}x{w.last_pixmap.height()}')
        assert w.frame_width > 3000, '未使用高分辨率测试视频'
        assert eff > FPS * 0.7, f'{label} 帧率过低: {eff:.1f}'
        assert max_block < 100, f'{label} GUI 阻塞过久: {max_block:.1f} ms'
        assert w.last_pixmap.width() <= 1100, '显示帧未降采样'
    w.close()
    print('\n播放性能回归通过。')


if __name__ == '__main__':
    main()
