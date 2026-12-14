# -*- coding: utf-8 -*-
"""v4.3 回归: mp4 导入 / 菜单栏右移 / 如何获得大疆无人机字幕弹框。"""
import os
import shutil
import sys
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import cv2
import numpy as np
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLabel
from mov_gps_exporter import create_app, ORG_NAME, APP_NAME, VIDEO_EXTS
from i18n import T, LANGS, set_language
from dialogs import SrtHelpDialog, find_asset, IMG_DJI

TMP = os.path.join(HERE, 'v43_tmp')

ZH_STEPS = [
    '第一步 在大疆的DJI FLY里进入飞行界面',
    '第二步 把拍摄模式切换为视频拍摄',
    '第三步 点屏幕右上角的"..."',
    '第四步 选中"拍摄"界面（英文版为Camera界面）',
    '第五步 打开"视频字幕"（英文版为Video Subtitles选项）',
]
ZH_RESULT = '在拍摄视频后，就会多出一个与视频同名的.srt字幕文件'


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def dialog_texts(dlg):
    return ' '.join(x.text() for x in dlg.findChildren(QLabel))


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def main():
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP, exist_ok=True)
    QSettings(ORG_NAME, APP_NAME).clear()

    print('\n[1] mp4 导入支持')
    check('.mp4' in VIDEO_EXTS, 'VIDEO_EXTS 含 .mp4')
    for lang in LANGS:
        set_language(lang)
        check('*.mp4' in T('filter_mov'), f'{lang} 打开视频过滤器含 mp4')
        check('*.mp4' in T('filter_videos'), f'{lang} 多选视频过滤器含 mp4')
        check('MOV/MP4' in T('btn_open_mov'), f'{lang} 按钮文案标注 MP4')
    set_language('zh')

    mp4 = os.path.join(TMP, 'clip.mp4')
    writer = cv2.VideoWriter(mp4, cv2.VideoWriter_fourcc(*'mp4v'), 25, (64, 48))
    real = writer.isOpened()
    if real:
        for i in range(10):
            writer.write(np.full((48, 64, 3), i * 20, np.uint8))
        writer.release()
    else:
        with open(mp4, 'wb') as f:
            f.write(b'\x00')
    print('  (mp4 编码测试文件:', '真实可解码' if real else '仅占位文件', ')')

    app, w = create_app()
    added, _ = w.add_files([mp4])
    check(added == 1, 'mp4 可加入素材列表')
    paths = [w.file_list.item(i).data(Qt.UserRole)
             for i in range(w.file_list.count())]
    check(mp4 in paths, 'mp4 路径存入列表项')
    if real:
        w.load_video(mp4)
        pump(app, 1.0)
        check(w.video_path == mp4 and w.frame_count > 0,
              'mp4 可在播放器中加载解码')

    print('\n[2] 菜单栏右移')
    mb = w.menuBar()
    left = mb.actionGeometry(mb.actions()[0]).left()
    check(left >= 26, f'首个菜单项左侧留白 {left}px (原先 6px)')
    check('padding-left' in mb.styleSheet(), '右移由 QSS padding-left 实现')

    print('\n[3] 字幕帮助菜单项与弹框')
    acts = mb.actions()
    titles = [a.text() for a in acts]
    idx = titles.index(T('menu_srt_help'))
    act = acts[idx]
    check(not act.icon().isNull(), '字幕帮助项带图标')
    check(act.menu() is None, '字幕帮助为直接点击的顶级动作')
    seen = []

    def auto_close():
        for top in QApplication.topLevelWidgets():
            if isinstance(top, QDialog) and top.isVisible():
                seen.append(top.windowTitle())
                top.accept()

    QTimer.singleShot(60, auto_close)
    w.show_srt_help_dialog()
    check(T('dlg_srt_help_title') in seen, '点击菜单项弹出帮助框')

    d = SrtHelpDialog(w)
    txt = dialog_texts(d)
    check(all(s in txt for s in ZH_STEPS), '中文五步内容齐全')
    check(ZH_RESULT in txt, '结尾 .srt 说明齐全')
    check(T('srt_help_desc') in txt, '含步骤说明')
    nums = [x.text() for x in d.findChildren(QLabel, 'stepno')]
    check(nums == ['1', '2', '3', '4', '5'], '五个步骤编号徽章')
    steps = d.findChildren(QLabel, 'steptext')
    check(len(steps) == 5 and all(x.wordWrap() for x in steps),
          '五条步骤文本可换行')
    pics = [x for x in d.findChildren(QLabel, 'helpimage')
            if x.pixmap() is not None and not x.pixmap().isNull()]
    check(find_asset(IMG_DJI) is not None, 'exe 目录下可找到 dji.jpg')
    check(len(pics) == 1, '字幕帮助框内显示 dji.jpg 示意图')
    check(pics[0].pixmap().width() > pics[0].pixmap().height() and
          abs(pics[0].pixmap().width() / pics[0].pixmap().height() -
              1200 / 564) < 0.02,
          '示意图按 1200x564 原比例缩放显示')
    check(T('srt_help_img_cap') in txt, '示意图附说明文字')
    d.close()

    print('\n[4] 七语言下帮助内容切换')
    for lang in LANGS:
        set_language(lang)
        d = SrtHelpDialog(w)
        t = dialog_texts(d)
        check(all(T('srt_step%d' % i) in t for i in range(1, 6)),
              f'{lang} 五步均已翻译')
        check(T('srt_help_result') in t and d.windowTitle() == T('dlg_srt_help_title'),
              f'{lang} 结尾与标题已翻译')
        d.close()

    set_language('zh')
    w.close()
    shutil.rmtree(TMP, ignore_errors=True)
    print('\nmp4 / 菜单右移 / 字幕帮助测试全部通过。')


if __name__ == '__main__':
    main()
