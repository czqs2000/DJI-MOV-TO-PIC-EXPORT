# -*- coding: utf-8 -*-
"""用真实 DJI 视频对比 自动/GPU硬件/软件 三种解码模式的实际播放帧率。

默认素材为 exe 目录下的 dji_0052.mov (HEVC 5120x2700 29.97fps),
也可命令行传入其它视频路径。仅打印实测结果, 不做硬性帧率断言。
"""
import os
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication
from mov_gps_exporter import create_app, open_capture, DECODE_MODES, ORG_NAME, APP_NAME
from PySide6.QtCore import QSettings

VIDEO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'dist', 'dji_0052.mov')
SECONDS = 3.0


def pump(app, seconds, collect=False):
    end = time.perf_counter() + seconds
    blocks = []
    while time.perf_counter() < end:
        t = time.perf_counter()
        app.processEvents()
        blocks.append((time.perf_counter() - t) * 1000)
        time.sleep(0.002)
    return blocks


def main():
    if not os.path.isfile(VIDEO):
        print('缺少测试视频:', VIDEO)
        return
    print('视频:', VIDEO, '大小 %.1f MB' % (os.path.getsize(VIDEO) / 1e6))
    cap, _ = open_capture(VIDEO, 'cpu')
    src_fps = cap.get(__import__('cv2').CAP_PROP_FPS) or 25.0
    w = int(cap.get(__import__('cv2').CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(__import__('cv2').CAP_PROP_FRAME_HEIGHT))
    cap.release()
    print('源: %dx%d @ %.2f fps' % (w, h, src_fps))

    QSettings(ORG_NAME, APP_NAME).clear()
    app, win = create_app()
    results = {}
    for mode in DECODE_MODES:
        win.decode_combo.setCurrentIndex(max(0, win.decode_combo.findData(mode)))
        win.load_video(VIDEO)
        pump(app, 2.0)
        assert win.frame_index >= 0, '首帧未到'
        shown = [0]
        win.decoder.frame_ready.connect(lambda _i, _f, s=shown: s.__setitem__(0, s[0] + 1))
        start_idx = win.frame_index
        win.play()
        blocks = pump(app, SECONDS, True)
        win.pause()
        disp_fps = shown[0] / SECONDS                 # 真正送到屏幕的帧
        sync_fps = (win.frame_index - start_idx) / SECONDS  # 时间轴推进(含跳帧)
        results[mode] = disp_fps
        print('  %-5s 显示 %5.1f fps (%4.1f%% 目标) · 时间轴同步 %5.1f fps · '
              'GUI 平均阻塞 %.2f ms / 最大 %.1f ms · %s'
              % (mode, disp_fps, 100 * disp_fps / src_fps, sync_fps,
                 sum(blocks) / len(blocks), max(blocks), win.hw_label.text()))
    win.close()
    print('\n结论: GPU/自动 相对软件解码提升 %.2f 倍'
          % (max(results['auto'], results['gpu']) / max(results['cpu'], 0.01)))


if __name__ == '__main__':
    main()
