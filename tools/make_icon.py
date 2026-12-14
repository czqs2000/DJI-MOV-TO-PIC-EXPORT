# -*- coding: utf-8 -*-
"""生成 "DJI MOV-TO-PIC EXPORT" 应用图标。

设计: 深蓝圆角底板 + 四轴无人机俯视剪影 + 照片卡片 + GPS 定位针,
      表达 "无人机视频 -> 带位置的照片" 的核心功能。
输出: app_icon.png (256px 预览) 与 app.ico (16/32/48/64/128/256, PNG 压缩)。
"""
import os
import struct
import zlib

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (QGuiApplication, QImage, QPainter, QColor, QBrush,
                           QPen, QLinearGradient, QPainterPath, QPolygonF)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ICO = os.path.join(ROOT, 'app.ico')
PNG = os.path.join(ROOT, 'app_icon.png')
SIZES = [16, 32, 48, 64, 128, 256]

BG_TOP = QColor('#122A44')
BG_BOTTOM = QColor('#081522')
WHITE = QColor('#F2F6FA')
CYAN = QColor('#36C6E0')
ORANGE = QColor('#FF9640')
DARK = QColor('#0C1C2C')


def draw(p):
    """以 512x512 逻辑坐标绘制。"""
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)

    # ---- 底板: 圆角方形 + 深蓝渐变 ----
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(16, 16, 480, 480), 96, 96)
    grad = QLinearGradient(0, 0, 512, 512)
    grad.setColorAt(0, BG_TOP)
    grad.setColorAt(1, BG_BOTTOM)
    p.fillPath(bg, QBrush(grad))
    p.setPen(QPen(QColor('#2E5675'), 6))
    p.drawPath(bg)

    # 淡青色对角光晕, 增加层次
    glow = QLinearGradient(120, 60, 420, 400)
    glow.setColorAt(0, QColor(54, 198, 224, 34))
    glow.setColorAt(1, QColor(54, 198, 224, 0))
    p.fillPath(bg, QBrush(glow))

    # ---- 无人机: 机臂 ----
    arm = QPen(QBrush(WHITE), 20, Qt.SolidLine, Qt.RoundCap)
    p.setPen(arm)
    rotors = [(118, 118), (394, 118), (118, 226), (394, 226)]
    for x, y in rotors:
        p.drawLine(QPointF(256, 172), QPointF(x, y))

    # 旋翼圆环
    for x, y in rotors:
        p.setPen(QPen(QColor(242, 246, 250, 90), 12))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(x - 42, y - 42, 84, 84))
        p.setPen(QPen(WHITE, 9))
        p.drawEllipse(QRectF(x - 42, y - 42, 84, 84))
        p.setBrush(QBrush(CYAN))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(x - 11, y - 11, 22, 22))

    # 机身
    body = QPainterPath()
    body.addRoundedRect(QRectF(206, 142, 100, 60), 20, 20)
    p.setPen(QPen(QColor('#0C1C2C'), 5))
    p.setBrush(QBrush(WHITE))
    p.drawPath(body)
    # 镜头
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(DARK))
    p.drawEllipse(QRectF(238, 154, 36, 36))
    p.setBrush(QBrush(CYAN))
    p.drawEllipse(QRectF(247, 163, 18, 18))

    # ---- 向下箭头: 视频 -> 图片 ----
    p.setPen(QPen(QColor(54, 198, 224, 200), 10, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(256, 244), QPointF(256, 286))
    arrow = QPolygonF([QPointF(232, 272), QPointF(256, 296), QPointF(280, 272)])
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor(54, 198, 224, 200)))
    p.drawPolygon(arrow)

    # ---- 照片卡片 ----
    card = QPainterPath()
    card.addRoundedRect(QRectF(96, 306, 320, 150), 22, 22)
    p.setPen(QPen(QColor('#8FB4CC'), 4))
    p.setBrush(QBrush(QColor('#F7FAFD')))
    p.drawPath(card)

    # 卡片内的山与太阳 (裁剪在卡片内)
    p.save()
    p.setClipPath(card)
    sun = QLinearGradient(0, 320, 0, 430)
    sun.setColorAt(0, QColor('#FFB25E'))
    sun.setColorAt(1, QColor('#FF8A3D'))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(sun))
    p.drawEllipse(QRectF(320, 328, 46, 46))
    mountain = QPolygonF([QPointF(96, 456), QPointF(196, 356),
                          QPointF(252, 412), QPointF(300, 372), QPointF(416, 456)])
    p.setBrush(QBrush(QColor('#3F7EA6')))
    p.drawPolygon(mountain)
    mountain2 = QPolygonF([QPointF(210, 456), QPointF(300, 380), QPointF(416, 456)])
    p.setBrush(QBrush(QColor('#2C607F')))
    p.drawPolygon(mountain2)
    p.restore()

    # ---- GPS 定位针 (叠在照片上) ----
    cx, cy, r = 256, 378, 30
    pin = QPolygonF([QPointF(cx - r * 0.72, cy - r * 0.55),
                     QPointF(cx + r * 0.72, cy - r * 0.55),
                     QPointF(cx, cy + r * 1.55)])
    p.setPen(QPen(QColor('#FFFFFF'), 4))
    p.setBrush(QBrush(ORANGE))
    p.drawEllipse(QRectF(cx - r, cy - r * 1.65, r * 2, r * 2))
    p.drawPolygon(pin)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor('#FFFFFF')))
    p.drawEllipse(QRectF(cx - 10, cy - r * 0.65 - 10, 20, 20))


def render(size):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.scale(size / 512.0, size / 512.0)
    draw(p)
    p.end()
    return img


def qimage_to_png_bytes(img):
    from PySide6.QtCore import QBuffer, QByteArray
    from PySide6.QtGui import QImageWriter  # noqa: F401  (确保插件可用)
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QBuffer.WriteOnly)
    img.save(buf, 'PNG')
    buf.close()
    return bytes(ba.data())


def build_ico(pngs):
    """PNG 压缩方式的 ICO (Windows Vista+ 支持)。"""
    header = struct.pack('<HHH', 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, blobs = [], []
    for size, data in pngs:
        dim = 0 if size >= 256 else size
        entries.append(struct.pack('<BBBBHHII', dim, dim, 0, 0, 1, 32,
                                   len(data), offset))
        blobs.append(data)
        offset += len(data)
    return header + b''.join(entries) + b''.join(blobs)


def main():
    app = QGuiApplication([])          # noqa: F841  QPainter 需要 GUI 实例
    pngs = [(s, qimage_to_png_bytes(render(s))) for s in SIZES]
    with open(ICO, 'wb') as f:
        f.write(build_ico(pngs))
    render(256).save(PNG)
    for s, d in pngs:
        print(f'  {s}x{s}: {len(d)} bytes (crc {zlib.crc32(d) & 0xffffffff:08x})')
    print('ICO  ->', ICO, os.path.getsize(ICO), 'bytes')
    print('PNG  ->', PNG, os.path.getsize(PNG), 'bytes')


if __name__ == '__main__':
    main()
