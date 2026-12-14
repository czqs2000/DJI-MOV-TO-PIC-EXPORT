# -*- coding: utf-8 -*-
"""打赏框二维码回归: 从 exe 目录读取图片 / 标注文字 / 多语言 / 文件缺失降级。"""
import os
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication, QLabel
import dialogs
from dialogs import (DonateDialog, find_qr, qrcode_dirs,
                     QR_KOFI, QR_ALIPAY)
from i18n import T, LANGS, set_language


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def qr_labels(dlg):
    return [x for x in dlg.findChildren(QLabel, 'qrimage')
            if x.pixmap() is not None and not x.pixmap().isNull()]


def texts(dlg):
    return ' '.join(x.text() for x in dlg.findChildren(QLabel))


def main():
    app = QApplication.instance() or QApplication([])
    print('\n[1] 二维码文件定位 (放在 exe 所在目录)')
    print('  dirs:', qrcode_dirs())
    for name in (QR_KOFI, QR_ALIPAY):
        p = find_qr(name)
        check(p is not None and os.path.isfile(p), f'找到 {name}')
        check(os.path.basename(os.path.dirname(p)) == 'dist',
              f'{name} 位于 exe 所在目录')
    check(os.path.getsize(find_qr(QR_KOFI)) > 1000, 'Ko-Fi 图片非空')
    check(os.path.getsize(find_qr(QR_ALIPAY)) > 1000, '支付宝图片非空')

    print('\n[2] 打赏框显示两张二维码并标注去向')
    set_language('zh')
    d = DonateDialog()
    pics = qr_labels(d)
    check(len(pics) == 2, '打赏框内恰好两张二维码图片')
    check(all(150 <= x.pixmap().width() <= 190 for x in pics),
          '二维码显示尺寸合适(约 168px)')
    txt = texts(d)
    check(T('donate_kofi') in txt, '注明打赏到 Ko-Fi')
    check(T('donate_alipay_qr') in txt, '注明打赏到 支付宝')
    check('czqs2000@ah163.com' not in txt and 'PayPal' not in txt,
          '支付宝/PayPal 文字打赏信息已移除')
    check(T('donate_tip') in txt, '打赏提示词仍在')
    d.close()

    print('\n[3] 七语言下标注随界面切换')
    for lang in LANGS:
        set_language(lang)
        d = DonateDialog()
        t = texts(d)
        check(T('donate_kofi') in t and T('donate_alipay_qr') in t,
              f'{lang} 二维码标注已翻译')
        check(len(qr_labels(d)) == 2, f'{lang} 二维码仍显示')
        d.close()

    print('\n[4] 二维码文件缺失时的降级提示')
    set_language('en')
    original = dialogs.find_qr
    dialogs.find_qr = lambda name: None
    try:
        d = DonateDialog()
        t = texts(d)
        check(QR_KOFI in t and QR_ALIPAY in t, '提示缺少的二维码文件名')
        check(len(qr_labels(d)) == 0, '缺图时不显示空白图')
        check(T('donate_tip') in t, '缺图时其余内容正常')
        d.close()
    finally:
        dialogs.find_qr = original

    print('\n[5] 模拟 exe 运行(frozen)时的二维码定位')
    had_frozen = hasattr(sys, 'frozen')
    old_frozen = getattr(sys, 'frozen', None)
    old_exe = sys.executable
    sys.frozen = True
    sys.executable = os.path.join(ROOT, 'dist', 'DJI MOV-TO-PIC EXPORT.exe')
    try:
        check(qrcode_dirs() == [os.path.join(ROOT, 'dist')],
              'frozen 时只取 exe 所在目录')
        check(find_qr(QR_KOFI) is not None and find_qr(QR_ALIPAY) is not None,
              'frozen 时两张二维码均可读取')
        d = DonateDialog()
        check(len(qr_labels(d)) == 2, 'frozen 时打赏框显示两张二维码')
        d.close()
    finally:
        sys.executable = old_exe
        if had_frozen:
            sys.frozen = old_frozen
        else:
            del sys.frozen

    set_language('zh')
    print('\n打赏二维码测试全部通过。')


if __name__ == '__main__':
    main()
