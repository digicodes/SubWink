# SPDX-License-Identifier: GPL-3.0-only
from PySide6.QtGui import QImage,QPainter
from PySide6.QtSvg import QSvgRenderer
from PIL import Image
img=QImage(256,256,QImage.Format.Format_RGBA8888)
img.fill(0)
svg=QSvgRenderer('../app/mascot.svg')
assert svg.isValid()
p=QPainter(img)
svg.render(p)
p.end()
Image.frombytes("RGBA",(256,256),bytes(img.bits())).save("SubWink.ico",sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
