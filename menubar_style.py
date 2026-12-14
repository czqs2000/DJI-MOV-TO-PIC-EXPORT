# -*- coding: utf-8 -*-
"""让 QMenuBar 的项同时显示图标与文字。

Qt6 的样式(至少 Fusion / Windows 系列)对 CE_MenuBarItem 有个行为:
只要 action 带 icon, 就只绘制图标, 且 CT_MenuBarItem 的宽度也只按图标算,
文字被完全丢弃 —— 菜单栏上就只剩一排光秃秃的图标。

用 QProxyStyle 在原样式基础上补算文字宽度、补画文字, 其余全部转发,
因此原生样式外观(高亮/边框/图标)保持不变; 支持 RTL 布局。
"""
from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QPalette, QIcon
from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleOptionMenuItem


class MenuBarIconTextStyle(QProxyStyle):
    GAP = 6        # 图标与文字间距
    PAD = 4        # 项左右内边距(与原样式一致)

    def sizeFromContents(self, ct, opt, size, widget=None):
        s = super().sizeFromContents(ct, opt, size, widget)
        if ct == QStyle.CT_MenuBarItem and isinstance(opt, QStyleOptionMenuItem):
            if not opt.icon.isNull() and opt.text:
                s.setWidth(s.width()
                           + opt.fontMetrics.horizontalAdvance(opt.text)
                           + self.GAP)
        return s

    def drawControl(self, element, opt, painter, widget=None):
        if element == QStyle.CE_MenuBarItem and isinstance(opt, QStyleOptionMenuItem) \
                and not opt.icon.isNull() and opt.text:
            # 只让原样式绘制背景/高亮/边框; 若把 text/icon 一起交给它,
            # 有的样式(Fusion)会丢掉文字, 有的(Windows11)会把文字与图标居中叠在一起。
            bg = QStyleOptionMenuItem(opt)
            bg.text = ''
            bg.icon = QIcon()
            super().drawControl(element, bg, painter, widget)
            self._draw_icon_and_text(opt, painter)
            return
        super().drawControl(element, opt, painter, widget)

    def _draw_icon_and_text(self, opt, painter):
        icon_size = self.pixelMetric(QStyle.PM_SmallIconSize, opt)
        if icon_size <= 0:
            icon_size = 16
        y = opt.rect.top() + max(0, (opt.rect.height() - icon_size) // 2)
        rtl = opt.direction == Qt.RightToLeft
        if rtl:
            icon_rect = QRect(opt.rect.right() - self.PAD - icon_size, y,
                              icon_size, icon_size)
            text_rect = QRect(opt.rect.left() + self.PAD, opt.rect.top(),
                              max(0, icon_rect.left() - self.GAP
                                  - opt.rect.left() - self.PAD),
                              opt.rect.height())
            align = Qt.AlignRight | Qt.AlignVCenter
        else:
            icon_rect = QRect(opt.rect.left() + self.PAD, y,
                              icon_size, icon_size)
            text_left = icon_rect.right() + self.GAP
            text_rect = QRect(text_left, opt.rect.top(),
                              max(0, opt.rect.right() - self.PAD - text_left),
                              opt.rect.height())
            align = Qt.AlignLeft | Qt.AlignVCenter

        painter.save()
        mode = QIcon.Normal if (opt.state & QStyle.State_Enabled) else QIcon.Disabled
        opt.icon.paint(painter, icon_rect, Qt.AlignCenter, mode)
        if opt.state & QStyle.State_Selected:
            color = opt.palette.color(QPalette.Active, QPalette.HighlightedText)
        elif not (opt.state & QStyle.State_Enabled):
            color = opt.palette.color(QPalette.Disabled, QPalette.WindowText)
        else:
            color = opt.palette.color(QPalette.Active, QPalette.WindowText)
        painter.setPen(color)
        painter.drawText(text_rect, align, opt.text)
        painter.restore()
