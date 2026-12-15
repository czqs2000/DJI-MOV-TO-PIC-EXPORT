# -*- coding: utf-8 -*-
"""菜单栏自绘小图标 (QPainter 生成, 不依赖外部图片或字体文件)。

风格与 app.ico / dialogs.link_icon 一致: 顶级栏目用彩色圆角底板 + 白色线稿,
菜单项用透明底 + 青蓝线稿, 语言项用两字母代码徽章。
每个 QIcon 内置 6 种尺寸, 菜单栏取 16px 时无需缩放、保持锐利。
"""
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import (
    QImage, QPainter, QPixmap, QIcon, QColor, QPen, QBrush, QFont, QPolygonF,
)

INK = '#0b6e8f'        # 主色: 青蓝
ACCENT = '#f0a02c'     # 强调色: 橙
WHITE = '#ffffff'

CATEGORY_COLORS = {
    'menu_file': '#0b6e8f',
    'menu_about': '#2b7a55',
    'menu_srt_help': '#0f7b8a',
    'menu_language': '#6b4fa0',
    'menu_donate': '#e2544b',
}

LANG_BADGES = {
    'en': 'EN', 'zh': 'ZH', 'ko': 'KO', 'ja': 'JA',
    'es': 'ES', 'pt': 'PT', 'ar': 'AR',
}

# 每种语言一个底色, 即使系统字体不支持字母也能区分
LANG_COLORS = {
    'en': '#0b6e8f', 'zh': '#c8453b', 'ko': '#6b4fa0', 'ja': '#d1685c',
    'es': '#d98a22', 'pt': '#2b7a55', 'ar': '#10868f',
}

SIZES = (16, 20, 24, 32, 48, 64)


def _rounded(p, color):
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor(color)))
    p.drawRoundedRect(4, 4, 56, 56, 15, 15)


def _line(p, color, width, cap=Qt.RoundCap):
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(color), width, Qt.SolidLine, cap, Qt.RoundJoin))


def _render(kind, size):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.scale(size / 64.0, size / 64.0)

    if kind in CATEGORY_COLORS:
        _rounded(p, CATEGORY_COLORS[kind])
        if kind == 'menu_file':          # 文件夹
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(WHITE)))
            p.drawRoundedRect(12, 18, 16, 8, 2, 2)
            p.drawRoundedRect(12, 23, 40, 27, 4, 4)
            _line(p, CATEGORY_COLORS[kind], 3)
            p.drawLine(18, 38, 46, 38)
        elif kind == 'menu_about':       # 信息圆圈 i
            _line(p, WHITE, 3.6)
            p.drawEllipse(14, 14, 36, 36)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(WHITE)))
            p.drawEllipse(29, 21, 6, 6)
            _line(p, WHITE, 4.4)
            p.drawLine(32, 31, 32, 44)
        elif kind == 'menu_language':    # 地球
            _line(p, WHITE, 3.2)
            p.drawEllipse(13, 13, 38, 38)
            _line(p, WHITE, 2.6)
            p.drawEllipse(24, 13, 16, 38)
            p.drawLine(13, 32, 51, 32)
            p.drawLine(17, 23, 47, 23)
            p.drawLine(17, 41, 47, 41)
        elif kind == 'menu_srt_help':    # 字幕屏幕
            _line(p, WHITE, 3.4)
            p.drawRoundedRect(12, 16, 40, 32, 4, 4)
            _line(p, WHITE, 3)
            p.drawLine(18, 27, 46, 27)
            p.drawLine(18, 35, 46, 35)
            p.drawLine(18, 43, 36, 43)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(ACCENT)))
            p.drawEllipse(43, 39, 10, 10)
        elif kind == 'menu_donate':      # 爱心
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(WHITE)))
            p.drawEllipse(18, 19, 16, 16)
            p.drawEllipse(30, 19, 16, 16)
            p.drawPolygon(QPolygonF([QPointF(16, 30), QPointF(48, 30),
                                     QPointF(32, 50)]))

    elif kind.startswith('lang_'):       # 语言代码徽章
        code = kind[5:]
        _rounded(p, LANG_COLORS.get(code, INK))
        f = QFont('Segoe UI')
        f.setPixelSize(24)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(WHITE))
        p.drawText(4, 4, 56, 56, Qt.AlignCenter, LANG_BADGES.get(code, code.upper()))

    elif kind == 'act_add_files':        # 文档 + 加号
        _line(p, INK, 4)
        p.drawRoundedRect(9, 12, 30, 40, 3, 3)
        p.drawLine(16, 25, 32, 25)
        p.drawLine(16, 34, 32, 34)
        p.drawLine(16, 43, 27, 43)
        _line(p, ACCENT, 5)
        p.drawLine(47, 15, 47, 33)
        p.drawLine(38, 24, 56, 24)
    elif kind == 'act_add_folder':       # 文件夹 + 加号
        _line(p, INK, 4)
        p.drawRoundedRect(9, 18, 14, 7, 2, 2)
        p.drawRoundedRect(9, 23, 38, 29, 3, 3)
        _line(p, ACCENT, 5)
        p.drawLine(47, 12, 47, 30)
        p.drawLine(38, 21, 56, 21)
    elif kind == 'act_exit':             # 退出箭头
        _line(p, INK, 4)
        p.drawLine(20, 15, 20, 50)
        p.drawLine(20, 20, 42, 20)
        p.drawLine(20, 45, 42, 45)
        p.drawLine(32, 32, 52, 32)
        p.drawLine(44, 24, 52, 32)
        p.drawLine(44, 40, 52, 32)
    elif kind == 'act_author':           # 人像
        _line(p, INK, 4)
        p.drawEllipse(23, 13, 18, 18)
        p.drawArc(12, 33, 40, 30, 0, 180 * 16)
    elif kind == 'act_software':         # 功能清单(三个勾选项)
        _line(p, INK, 4)
        p.drawRoundedRect(10, 8, 40, 48, 4, 4)
        for y in (21, 32, 43):
            _line(p, ACCENT, 3.4)
            p.drawPolyline(QPolygonF([QPointF(17, y), QPointF(21, y + 4),
                                      QPointF(28, y - 4)]))
            _line(p, INK, 2.6)
            p.drawLine(32, y, 44, y)
    elif kind == 'act_export_track':     # 轨迹折线 + 定位针
        _line(p, INK, 3.6)
        p.drawPolyline(QPolygonF([QPointF(9, 48), QPointF(21, 33),
                                  QPointF(33, 41), QPointF(47, 23)]))
        for x, y in ((9, 48), (21, 33), (33, 41)):
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(WHITE)))
            p.drawEllipse(x - 3.6, y - 3.6, 7.2, 7.2)
            _line(p, INK, 2.2)
            p.drawEllipse(x - 3.6, y - 3.6, 7.2, 7.2)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(ACCENT)))
        p.drawEllipse(41, 9, 16, 16)
        p.drawPolygon(QPolygonF([QPointF(44, 20), QPointF(54, 20),
                                 QPointF(49, 31)]))
        p.setBrush(QBrush(QColor(WHITE)))
        p.drawEllipse(46, 14, 6, 6)
    elif kind == 'act_view_map':         # 折叠地图 + 定位点
        _line(p, INK, 3.4)
        p.drawPolyline(QPolygonF([QPointF(8, 17), QPointF(23, 12),
                                  QPointF(41, 18), QPointF(56, 13),
                                  QPointF(56, 48), QPointF(41, 53),
                                  QPointF(23, 47), QPointF(8, 52),
                                  QPointF(8, 17)]))
        p.drawLine(23, 12, 23, 47)
        p.drawLine(41, 18, 41, 53)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(ACCENT)))
        p.drawEllipse(26, 24, 12, 12)
        p.drawPolygon(QPolygonF([QPointF(28, 33), QPointF(36, 33),
                                 QPointF(32, 42)]))
        p.setBrush(QBrush(QColor(WHITE)))
        p.drawEllipse(30, 28, 4, 4)
    elif kind == 'act_switch_lang':      # 循环箭头
        _line(p, INK, 4.5)
        p.drawArc(12, 12, 40, 40, 40 * 16, 260 * 16)
        p.drawLine(12, 27, 12, 15)
        p.drawLine(4, 19, 12, 15)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(ACCENT)))
        p.drawEllipse(41, 40, 12, 12)
    elif kind == 'list_remove':          # 垃圾桶
        _line(p, INK, 4)
        p.drawLine(14, 20, 50, 20)
        p.drawPolyline(QPolygonF([QPointF(25, 20), QPointF(27, 13),
                                  QPointF(37, 13), QPointF(39, 20)]))
        p.drawRoundedRect(19, 20, 26, 32, 3, 3)
        p.drawLine(27, 28, 27, 44)
        p.drawLine(37, 28, 37, 44)
    elif kind == 'btn_clear':            # 列表 + 删除斜线
        _line(p, INK, 4)
        p.drawLine(16, 20, 46, 20)
        p.drawLine(16, 32, 46, 32)
        p.drawLine(16, 44, 46, 44)
        _line(p, ACCENT, 5)
        p.drawLine(14, 50, 50, 14)

    p.end()
    return img


def menu_icon(kind):
    """返回带多尺寸 pixmap 的 QIcon; 未知 kind 返回空图标。"""
    icon = QIcon()
    if kind in CATEGORY_COLORS or kind.startswith('lang_') or kind in (
            'act_add_files', 'act_add_folder', 'act_exit', 'act_author',
            'act_software', 'act_switch_lang', 'act_export_track',
            'act_view_map', 'list_remove', 'btn_clear'):
        for s in SIZES:
            icon.addPixmap(QPixmap.fromImage(_render(kind, s)))
    return icon


CATEGORY_KINDS = tuple(CATEGORY_COLORS)
