# -*- coding: utf-8 -*-
"""菜单栏图标回归: 顶级栏目 / 子菜单项 / 语言徽章 / 切换语言与 RTL 后不丢失。"""
import os
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication, QMenu
from mov_gps_exporter import create_app, ORG_NAME, APP_NAME
from i18n import LANGS
from menu_icons import menu_icon, CATEGORY_KINDS, LANG_BADGES, LANG_COLORS, SIZES
from menubar_style import MenuBarIconTextStyle

TOP_KEYS = ['menu_file', 'menu_language', 'menu_srt_help',
            'menu_donate', 'menu_about']
SUB_KEYS = ['act_add_files', 'act_add_folder', 'act_exit', 'act_author',
            'act_software', 'act_switch_lang', 'act_export_track',
            'act_view_map']


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print('  OK', msg)


def has_icon(act, label):
    ic = act.icon()
    check(not ic.isNull(), f'{label} 有图标')
    pm = ic.pixmap(16, 16)
    check(not pm.isNull() and pm.width() >= 16 and pm.height() >= 16,
          f'{label} 16px 可绘制')
    check(not ic.pixmap(32, 32).isNull(), f'{label} 32px 可绘制')


def color_key(ic):
    """取图标中心偏左上的一个不透明像素作为颜色指纹。"""
    img = ic.pixmap(32, 32).toImage()
    return img.pixelColor(8, 16).rgb()


def main():
    QSettings(ORG_NAME, APP_NAME).clear()
    app, w = create_app()
    mb = w.menuBar()

    print('\n[1] 图标模块自检')
    for k in CATEGORY_KINDS:
        ic = menu_icon(k)
        check(not ic.isNull(), f'{k} 可生成')
        check(len(ic.availableSizes()) == len(SIZES),
              f'{k} 内置 {len(SIZES)} 种尺寸')
    check(len(set(LANG_COLORS.values())) == len(LANGS), '七语言底色互不相同')

    print('\n[2] 顶级栏目图标 + 文字')
    # 设置 QSS 后 mb.style() 会被 QStyleSheetStyle 包装, 代理样式由 app 持有
    check(isinstance(QApplication.style(), MenuBarIconTextStyle),
          '应用装了图标+文字代理样式')
    top = [a for a in mb.actions()]
    check(len(top) == 5, '菜单栏共 5 个栏目')
    for act, key in zip(top, TOP_KEYS):
        has_icon(act, key)
    for i, act in enumerate(top):
        if isinstance(act.menu(), QMenu):
            check(not act.menu().icon().isNull(),
                  f'{TOP_KEYS[i]} 下拉菜单同样带图标')
    check(top[3].menu() is None, '打赏为直接点击的顶级动作')
    colors = [color_key(a.icon()) for a in top]
    check(len(set(colors)) == 5, '五个栏目颜色各不相同')
    fm = mb.fontMetrics()
    for a in top:
        need = 16 + fm.horizontalAdvance(a.text()) + 8
        check(mb.actionGeometry(a).width() >= need,
              f'{a.text()} 宽度已计入文字 (需 ≥{need})')

    print('\n[3] 子菜单项图标')
    for key in SUB_KEYS:
        matches = [o for o, k in w._menu_texts if k == key]
        check(len(matches) == 1, f'{key} 存在且唯一')
        has_icon(matches[0], key)
    check(len(w._lang_actions) == 7, '七个语言动作')
    for code in LANGS:
        has_icon(w._lang_actions[code], 'lang_' + code)
    lang_colors = [color_key(w._lang_actions[c].icon()) for c in LANGS]
    check(len(set(lang_colors)) == 7, '七个语言徽章视觉上可区分')

    print('\n[4] 切换语言 / RTL 后图标不丢失')
    for lang in LANGS:
        w.apply_language(lang, quiet=True)
        check(not any(a.icon().isNull() for a in mb.actions()),
              f'{lang} 切换后顶级图标仍在')
        for key in SUB_KEYS:
            o = next(o for o, k in w._menu_texts if k == key)
            check(not o.icon().isNull(), f'{lang} 切换后 {key} 图标仍在')
        check(not any(a.icon().isNull() for a in w._lang_actions.values()),
              f'{lang} 切换后语言徽章仍在')
    check(QApplication.layoutDirection() == Qt.RightToLeft,
          '阿拉伯语切换为 RTL 布局')
    for a in mb.actions():
        need = 16 + fm.horizontalAdvance(a.text()) + 8
        check(mb.actionGeometry(a).width() >= need,
              f'RTL 下 {a.text()} 宽度仍计入文字')
    check(mb.actionGeometry(mb.actions()[0]).left() > 200,
          'RTL 下菜单栏项靠右排布')

    print('\n[5] 右键菜单图标')
    for kind in ('list_remove', 'btn_clear'):
        check(not menu_icon(kind).isNull(), f'{kind} 图标可生成')

    w.apply_language('zh', quiet=True)
    print('\n菜单栏图标测试全部通过。')
    w.close()


if __name__ == '__main__':
    main()
