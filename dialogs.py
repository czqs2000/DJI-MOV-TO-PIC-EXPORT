# -*- coding: utf-8 -*-
"""作者信息 / 语言切换 / 打赏 三个对话框, 以及自绘的链接图标。"""
import os
import sys

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QImage, QPainter, QPixmap, QIcon, QColor, QPen, QBrush, QFont
from PySide6.QtWidgets import (
    QDialog, QLabel, QPushButton, QRadioButton, QButtonGroup, QGridLayout,
    QVBoxLayout, QHBoxLayout, QFrame,
)

from i18n import T, LANGS, LANGUAGE_NAMES, current_language

EMAIL = 'czqs2000@163.com'
WEBSITE = 'https://www.ChinaTravelBigBang.com'
INS = 'https://www.instagram.com/chinatravelbigbang/'
X_URL = 'https://x.com/cntravelbigbang'

# 图片素材放在 exe 所在目录, 由程序运行时读取(不打包进 exe, 便于随时替换)
QR_KOFI = 'ko-fi_qrcode.jpg'
QR_ALIPAY = 'alipay_qrcode.jpg'
IMG_DJI = 'dji.jpg'


def qrcode_dirs():
    """exe 运行时取 exe 所在目录; 源码运行时兼容项目根与 dist/。"""
    if getattr(sys, 'frozen', False):
        return [os.path.dirname(os.path.abspath(sys.executable))]
    root = os.path.dirname(os.path.abspath(__file__))
    return [root, os.path.join(root, 'dist')]


def find_asset(name):
    """在 exe 所在目录查找二维码 / 帮助示意图。"""
    for d in qrcode_dirs():
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def find_qr(name):
    return find_asset(name)

CARD_QSS = '''
QDialog { background: #ffffff; }
QLabel#title { color: #10263a; font-size: 20px; font-weight: bold; }
QLabel#subtitle { color: #5b6b7b; font-size: 12px; }
QLabel#section { color: #10263a; font-size: 13px; font-weight: bold; }
QLabel#tip { color: #b26a16; background: #fff6e8; border: 1px solid #ffd9a3;
             border-radius: 6px; padding: 10px; font-size: 12px; }
QLabel#key { color: #5b6b7b; font-size: 12px; }
QLabel#value { color: #0b6e8f; font-size: 13px; }
QPushButton { background: #0b6e8f; color: white; border: none; border-radius: 5px;
              padding: 7px 20px; font-size: 12px; }
QPushButton:hover { background: #1091ba; }
QPushButton#ghost { background: #eef3f7; color: #334; }
QPushButton#ghost:hover { background: #dde8f0; }
QRadioButton { font-size: 13px; padding: 4px; }
QFrame#line { background: #e3ebf1; }
QLabel#qrsection { color: #10263a; font-size: 14px; font-weight: bold; }
QLabel#qrsub { color: #7a8998; font-size: 11px; }
QLabel#stepno { background: #0b6e8f; color: #ffffff; border-radius: 13px;
                font-size: 13px; font-weight: bold; }
QLabel#steptext { color: #10263a; font-size: 13px; }
QLabel#imgcap { color: #7a8998; font-size: 11px; }
QLabel#whyhead { color: #10263a; font-size: 14px; font-weight: bold; }
QLabel#whytext { color: #334455; font-size: 12px; background: #f2f8fb;
                 border: 1px solid #d9e8f0; border-radius: 8px; padding: 12px; }
'''


def _hline():
    line = QFrame()
    line.setObjectName('line')
    line.setFrameShape(QFrame.HLine)
    line.setFixedHeight(1)
    return line


def link_icon(kind, size=64):
    """用 QPainter 画简洁的扁平图标, 不依赖外部图片/字体文件。"""
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    s = size / 64.0
    p.scale(s, s)

    def rounded(color):
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(color)))
        p.drawRoundedRect(4, 4, 56, 56, 15, 15)

    if kind == 'email':
        rounded('#0b6e8f')
        p.setBrush(QBrush(QColor('#ffffff')))
        p.drawRoundedRect(13, 20, 38, 26, 4, 4)
        p.setPen(QPen(QColor('#0b6e8f'), 2.5))
        p.drawLine(13, 22, 32, 36)
        p.drawLine(51, 22, 32, 36)
    elif kind == 'website':
        rounded('#2b7a55')
        p.setPen(QPen(QColor('#ffffff'), 2.6))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(14, 14, 36, 36)
        p.drawEllipse(25, 14, 14, 36)
        p.drawLine(14, 32, 50, 32)
        p.drawLine(17, 23, 47, 23)
        p.drawLine(17, 41, 47, 41)
    elif kind == 'instagram':
        rounded('#c13584')
        p.setPen(QPen(QColor('#ffffff'), 3))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(15, 15, 34, 34, 9, 9)
        p.drawEllipse(24, 24, 16, 16)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor('#ffffff')))
        p.drawEllipse(41, 20, 5, 5)
    elif kind == 'x':
        rounded('#101820')
        p.setPen(QPen(QColor('#ffffff'), 4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(21, 21, 43, 43)
        p.drawLine(43, 21, 21, 43)
    elif kind == 'alipay':
        rounded('#1677ff')
        f = QFont()
        f.setPointSize(30)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor('#ffffff'))
        p.drawText(4, 4, 56, 56, Qt.AlignCenter, 'A')
    elif kind == 'paypal':
        rounded('#003087')
        f = QFont()
        f.setPointSize(30)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor('#ffffff'))
        p.drawText(4, 4, 56, 56, Qt.AlignCenter, 'P')
    elif kind == 'heart':
        rounded('#e2544b')
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor('#ffffff')))
        p.drawEllipse(20, 19, 14, 14)
        p.drawEllipse(30, 19, 14, 14)
        from PySide6.QtGui import QPolygonF
        from PySide6.QtCore import QPointF
        p.drawPolygon(QPolygonF([QPointF(18, 30), QPointF(46, 30), QPointF(32, 48)]))
    p.end()
    return QIcon(QPixmap.fromImage(img))


def _icon_label(kind):
    lab = QLabel()
    lab.setPixmap(link_icon(kind).pixmap(QSize(26, 26)))
    lab.setFixedSize(26, 26)
    lab.setScaledContents(True)
    return lab


def _qr_label(name, size=178):
    """显示二维码图片; 文件缺失时给出明确提示而不是崩溃。"""
    lab = QLabel()
    lab.setObjectName('qrimage')
    lab.setFixedSize(size, size)
    lab.setAlignment(Qt.AlignCenter)
    lab.setWordWrap(True)
    path = find_qr(name)
    if path:
        pm = QPixmap(path)
        if not pm.isNull():
            lab.setPixmap(pm.scaled(size - 10, size - 10, Qt.KeepAspectRatio,
                                    Qt.SmoothTransformation))
            lab.setStyleSheet('background:#ffffff; border:1px solid #dfe8ef;'
                              ' border-radius:8px;')
            return lab
    lab.setText(T('donate_qr_missing', name=name))
    lab.setStyleSheet('background:#f7fafc; border:1px dashed #dfe8ef;'
                      ' border-radius:8px; color:#8a97a3; font-size:11px; padding:10px;')
    return lab


def _help_image_label(name, width=400, max_height=300):
    """显示 exe 目录下的示意图(如 dji.jpg); 文件缺失时给出提示而不是崩溃。"""
    lab = QLabel()
    lab.setObjectName('helpimage')
    lab.setAlignment(Qt.AlignCenter)
    lab.setWordWrap(True)
    path = find_asset(name)
    if path:
        pm = QPixmap(path)
        if not pm.isNull():
            scaled = pm.scaled(QSize(width, max_height), Qt.KeepAspectRatio,
                               Qt.SmoothTransformation)
            lab.setFixedSize(scaled.size())
            lab.setPixmap(scaled)
            lab.setStyleSheet('background:#ffffff; border:1px solid #dfe8ef;'
                              ' border-radius:8px;')
            return lab
    lab.setFixedSize(width, 90)
    lab.setText(T('donate_qr_missing', name=name))
    lab.setStyleSheet('background:#f7fafc; border:1px dashed #dfe8ef;'
                      ' border-radius:8px; color:#8a97a3; font-size:11px; padding:8px;')
    return lab


def _link_label(text, url=None):
    lab = QLabel(f'<a href="{url or text}" style="color:#0b6e8f; text-decoration:none;">{text}</a>')
    lab.setObjectName('value')
    lab.setOpenExternalLinks(True)
    lab.setTextInteractionFlags(Qt.TextBrowserInteraction)
    return lab


class AuthorDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T('dlg_author_title'))
        self.setStyleSheet(CARD_QSS)
        self.setMinimumWidth(470)
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(10)

        title = QLabel(T('author_name'))
        title.setObjectName('title')
        sub = QLabel(T('author_role'))
        sub.setObjectName('subtitle')
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)
        root.addWidget(_hline())

        section = QLabel(T('section_contact'))
        section.setObjectName('section')
        root.addWidget(section)

        rows = [
            ('email', T('label_email'), EMAIL, 'mailto:' + EMAIL),
            ('website', T('label_website'), WEBSITE, WEBSITE),
            ('instagram', T('label_ins'), INS, INS),
            ('x', T('label_x'), X_URL, X_URL),
        ]
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(9)
        for i, (kind, key, text, url) in enumerate(rows):
            grid.addWidget(_icon_label(kind), i, 0)
            k = QLabel(key)
            k.setObjectName('key')
            grid.addWidget(k, i, 1)
            grid.addWidget(_link_label(text, url), i, 2)
        grid.setColumnStretch(2, 1)
        root.addLayout(grid)

        btn = QPushButton(T('btn_ok'))
        btn.setFixedWidth(110)
        btn.clicked.connect(self.accept)
        hb = QHBoxLayout()
        hb.addStretch(1)
        hb.addWidget(btn)
        root.addSpacing(6)
        root.addLayout(hb)


class LanguageDialog(QDialog):
    """弹出选择框, 选中语言后由调用方应用。"""

    def __init__(self, parent=None, current=None):
        super().__init__(parent)
        self.setWindowTitle(T('dlg_language_title'))
        self.setStyleSheet(CARD_QSS)
        self.setMinimumWidth(380)
        cur = current or current_language()
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(12)
        desc = QLabel(T('dlg_language_desc'))
        desc.setObjectName('section')
        root.addWidget(desc)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        self.radios = {}
        for i, (code, name) in enumerate(zip(LANGS, LANGUAGE_NAMES)):
            rb = QRadioButton(name)
            rb.setObjectName('lang_' + code)
            rb.setChecked(code == cur)
            self.group.addButton(rb, i)
            self.radios[code] = rb
            grid.addWidget(rb, i // 2, i % 2)
        root.addLayout(grid)
        root.addWidget(_hline())

        ok = QPushButton(T('btn_ok'))
        cancel = QPushButton(T('btn_cancel'))
        cancel.setObjectName('ghost')
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        hb = QHBoxLayout()
        hb.addStretch(1)
        hb.addWidget(cancel)
        hb.addWidget(ok)
        root.addLayout(hb)

    def selected_lang(self):
        for code, rb in self.radios.items():
            if rb.isChecked():
                return code
        return current_language()


class SoftwareInfoDialog(QDialog):
    """关于 -> 软件功能介绍: 三项功能 + 软件由来。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T('dlg_software_title'))
        self.setStyleSheet(CARD_QSS)
        self.setMinimumWidth(640)
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(12)

        title = QLabel(T('dlg_software_title'))
        title.setObjectName('title')
        root.addWidget(title)
        head = QLabel(T('software_feature_head'))
        head.setObjectName('section')
        root.addWidget(head)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(11)
        for i in range(1, 5):
            num = QLabel(str(i))
            num.setObjectName('stepno')
            num.setFixedSize(26, 26)
            num.setAlignment(Qt.AlignCenter)
            text = QLabel(T('software_feature%d' % i))
            text.setObjectName('steptext')
            text.setWordWrap(True)
            grid.addWidget(num, i - 1, 0, Qt.AlignTop)
            grid.addWidget(text, i - 1, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)
        root.addWidget(_hline())

        why = QLabel(T('software_why_head'))
        why.setObjectName('whyhead')
        root.addWidget(why)
        body = QLabel(T('software_why_text'))
        body.setObjectName('whytext')
        body.setWordWrap(True)
        root.addWidget(body)

        btn = QPushButton(T('btn_ok'))
        btn.setFixedWidth(110)
        btn.clicked.connect(self.accept)
        hb = QHBoxLayout()
        hb.addStretch(1)
        hb.addWidget(btn)
        root.addSpacing(6)
        root.addLayout(hb)


class SrtHelpDialog(QDialog):
    """如何获得大疆无人机字幕: 五个步骤 + 结果说明。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T('dlg_srt_help_title'))
        self.setStyleSheet(CARD_QSS)
        self.setMinimumWidth(980)
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(12)

        title = QLabel(T('dlg_srt_help_title'))
        title.setObjectName('title')
        root.addWidget(title)
        desc = QLabel(T('srt_help_desc'))
        desc.setObjectName('subtitle')
        desc.setWordWrap(True)
        root.addWidget(desc)
        root.addWidget(_hline())

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(11)
        for i in range(1, 6):
            num = QLabel(str(i))
            num.setObjectName('stepno')
            num.setFixedSize(26, 26)
            num.setAlignment(Qt.AlignCenter)
            text = QLabel(T('srt_step%d' % i))
            text.setObjectName('steptext')
            text.setWordWrap(True)
            grid.addWidget(num, i - 1, 0, Qt.AlignTop)
            grid.addWidget(text, i - 1, 1)
        grid.setColumnStretch(1, 1)

        # 左侧五步说明, 右侧 exe 目录下的 dji.jpg 示意图
        body = QHBoxLayout()
        body.setSpacing(22)
        body.addLayout(grid, 1)
        col = QVBoxLayout()
        col.setSpacing(7)
        col.addWidget(_help_image_label(IMG_DJI), 0, Qt.AlignCenter)
        cap = QLabel(T('srt_help_img_cap'))
        cap.setObjectName('imgcap')
        cap.setAlignment(Qt.AlignCenter)
        cap.setWordWrap(True)
        col.addWidget(cap)
        col.addStretch(1)
        body.addLayout(col)
        root.addLayout(body)

        result = QLabel(T('srt_help_result'))
        result.setObjectName('tip')
        result.setWordWrap(True)
        root.addWidget(result)

        btn = QPushButton(T('btn_ok'))
        btn.setFixedWidth(110)
        btn.clicked.connect(self.accept)
        hb = QHBoxLayout()
        hb.addStretch(1)
        hb.addWidget(btn)
        root.addSpacing(4)
        root.addLayout(hb)


class DonateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T('dlg_donate_title'))
        self.setStyleSheet(CARD_QSS)
        self.setMinimumWidth(620)
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(12)

        title = QLabel(T('dlg_donate_title'))
        title.setObjectName('title')
        root.addWidget(title)
        tip = QLabel(T('donate_tip'))
        tip.setObjectName('tip')
        tip.setWordWrap(True)
        root.addWidget(tip)
        root.addWidget(_hline())

        # 两张二维码并排, 每张上方紧邻标注打赏去向
        qr = QHBoxLayout()
        qr.setSpacing(26)
        for label_key, filename, sub in (
                ('donate_kofi', QR_KOFI, 'Ko-Fi'),
                ('donate_alipay_qr', QR_ALIPAY, T('label_alipay'))):
            col = QVBoxLayout()
            col.setSpacing(7)
            head = QLabel(T(label_key))
            head.setObjectName('qrsection')
            head.setAlignment(Qt.AlignCenter)
            col.addWidget(head)
            col.addWidget(_qr_label(filename), 0, Qt.AlignCenter)
            foot = QLabel(sub)
            foot.setObjectName('qrsub')
            foot.setAlignment(Qt.AlignCenter)
            col.addWidget(foot)
            col.addStretch(1)
            qr.addLayout(col)
        root.addLayout(qr)

        btn = QPushButton(T('btn_ok'))
        btn.setFixedWidth(110)
        btn.clicked.connect(self.accept)
        hb = QHBoxLayout()
        hb.addStretch(1)
        hb.addWidget(btn)
        root.addSpacing(6)
        root.addLayout(hb)
