"""LS-Demo Virtual Microscope — PySide6 edition.

Real dockable panels (QDockWidget), scrollable sections, dark Apple-style
theme. Scan slides from image-of-the-year render through a PIL pipeline
into a QGraphicsView viewport.
"""

import json
import os
import random
import sys

import microscope as M          # shared constants/helpers (tk-free parts)
from PIL import (Image, ImageEnhance, ImageFilter, ImageOps, ImageDraw,
                 ImageStat)
from PIL.ImageQt import ImageQt

from PySide6.QtCore import (Qt, QTimer, QRectF, QPointF, Signal,
                            qInstallMessageHandler)
from PySide6.QtGui import (QImage, QPixmap, QPainter, QColor, QPen, QFont,
                           QMouseEvent, QPolygonF, QFontMetrics)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget,
                               QVBoxLayout, QHBoxLayout, QGridLayout,
                               QLabel, QPushButton, QToolButton, QSlider,
                               QLineEdit, QListWidget, QListWidgetItem,
                               QDockWidget, QScrollArea, QStatusBar,
                               QGraphicsView, QGraphicsScene,
                               QGraphicsPixmapItem, QFrame, QFileDialog,
                               QSizePolicy, QButtonGroup)

# palettes — chrome themes; the viewport/minimap stay dark (viewfinder)
DARK = dict(BG="#0d1117", PANEL="#141a22", ELEV="#1b232e", EDGE="#2a3442",
            FG="#e8eef4", DIM="#8b98a8", FAINT="#5a6675", ACCENT="#2f80ed",
            ACCENT_DIM="#173a5e", ACCENT_HOVER="#5aa0f0", AMBER="#e8b45a",
            RED="#ff453a", HDR="#0a0e13", BTN="#1e2632", BTN2="#1a212c",
            BTN3="#161d27", FIELD="#0e1319", ON_ACCENT="#ffffff",
            VIEW_BG="#05070a", AIBG="#1d3050", AIFG="#8fb8e8",
            LAMPON="#3d2f16", LAMPEDGE="#6b5322")
LIGHT = dict(BG="#f2f4f6", PANEL="#ffffff", ELEV="#e6e9ec", EDGE="#cfd4d9",
             FG="#1c2530", DIM="#5d6a78", FAINT="#9aa5b1", ACCENT="#0057b8",
             ACCENT_DIM="#d6e6f8", ACCENT_HOVER="#2f7de0", AMBER="#9a5b00",
             RED="#d70015", HDR="#e4e7ea", BTN="#e2e5e9", BTN2="#d8dce1",
             BTN3="#eef0f3", FIELD="#ffffff", ON_ACCENT="#ffffff",
             VIEW_BG="#05070a", AIBG="#e8f0fb", AIFG="#14478f",
             LAMPON="#f5e6c8", LAMPEDGE="#d9b36a")
PALETTES = {"dark": DARK, "light": LIGHT}

# module-level constants = dark theme (used for on-image overlays,
# which stay dark in both themes)
BG, PANEL, ELEV, EDGE = DARK["BG"], DARK["PANEL"], DARK["ELEV"], DARK["EDGE"]
FG, DIM, FAINT = DARK["FG"], DARK["DIM"], DARK["FAINT"]
ACCENT, ACCENT_DIM, ACCENT_HOVER = (DARK["ACCENT"], DARK["ACCENT_DIM"],
                                    DARK["ACCENT_HOVER"])
AMBER, RED, HDR = DARK["AMBER"], DARK["RED"], DARK["HDR"]
BTN, BTN2, BTN3 = DARK["BTN"], DARK["BTN2"], DARK["BTN3"]
FIELD, ON_ACCENT, VIEW_BG = DARK["FIELD"], DARK["ON_ACCENT"], DARK["VIEW_BG"]


def qss(p):
    return f"""
QMainWindow, QWidget {{ background: {p['BG']}; color: {p['FG']};
    font-family: "Segoe UI"; font-size: 10pt; }}
QLabel {{ background: transparent; }}
QLabel#seclbl {{ color: {p['DIM']}; font-weight: 600; }}
QLabel#dimlbl {{ color: {p['DIM']}; }}
QLabel#tele {{ color: {p['DIM']}; }}
QLabel#accentval {{ color: {p['ACCENT']}; }}
QLabel#hintlbl {{ color: {p['FAINT']}; }}
QWidget#hdrbar {{ background: {p['HDR']}; }}
QPushButton {{ background: {p['BTN']}; color: {p['FG']};
    border: 1px solid {p['EDGE']}; border-radius: 5px;
    padding: 6px 12px; font-weight: 600; }}
QPushButton:hover {{ background: {p['ACCENT_HOVER']}; color: #04201c;
    border-color: {p['ACCENT']}; }}
QPushButton:pressed {{ background: {p['ACCENT']}; color: {p['ON_ACCENT']};
    border-color: {p['ACCENT']}; }}
QPushButton:checked {{ background: {p['ACCENT']}; color: {p['ON_ACCENT']};
    border: 1px solid {p['ACCENT']}; }}
QPushButton:disabled {{ color: {p['FAINT']}; background: {p['BTN3']};
    border-color: {p['EDGE']}; }}
QPushButton#primary {{ background: {p['ACCENT']}; color: {p['ON_ACCENT']};
    border-color: {p['ACCENT']}; }}
QPushButton#primary:hover {{ background: {p['ACCENT_HOVER']};
    color: #04201c; }}
QPushButton#stop {{ background: {p['RED']}; color: #fff;
    border-color: {p['RED']}; }}
QPushButton#accentdim {{ background: {p['ACCENT_DIM']}; color: {p['FG']};
    border-color: {p['ACCENT_DIM']}; }}
QPushButton#quiet {{ background: {p['BTN2']}; color: {p['DIM']}; }}
QPushButton#faint {{ background: {p['BTN3']}; color: {p['FAINT']}; }}
QPushButton#aibtn {{ background: {p['AIBG']}; color: {p['AIFG']};
    border: 1px solid {p['EDGE']}; border-radius: 5px; padding: 4px;
    font-size: 8pt; font-weight: 600; }}
QPushButton#aibtn:hover {{ background: {p['ACCENT_HOVER']}; color: #04201c;
    border-color: {p['ACCENT']}; }}
QPushButton#aibtn:checked {{ background: {p['ACCENT']};
    color: {p['ON_ACCENT']}; border-color: {p['ACCENT']}; }}
QPushButton#circ {{ border-radius: 18px; min-width: 36px; max-width: 36px;
    min-height: 36px; max-height: 36px; padding: 0; font-weight: 700;
    font-size: 9pt; }}
QToolButton {{ background: {p['BTN2']}; color: {p['FG']}; border: none;
    border-radius: 6px; font-weight: 700; }}
QToolButton:hover {{ background: {p['ACCENT_HOVER']}; }}
QToolButton:disabled {{ color: {p['FAINT']}; }}
QSlider::groove:horizontal {{ background: {p['ELEV']}; height: 6px;
    border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {p['ACCENT']}; width: 14px;
    margin: -5px 0; border-radius: 7px;
    border: 1px solid {p['EDGE']}; }}
QSlider::sub-page:horizontal {{ background: {p['ACCENT_DIM']};
    border-radius: 3px; }}
QLineEdit {{ background: {p['FIELD']}; color: {p['ACCENT']};
    border: 1px solid {p['EDGE']}; border-radius: 5px; padding: 2px 6px; }}
QListWidget {{ background: {p['FIELD']}; color: {p['FG']}; border: none;
    border-radius: 8px; padding: 4px; }}
QListWidget::item:selected {{ background: {p['ACCENT_DIM']}; color: {p['FG']}; }}
QDockWidget {{ color: {p['DIM']}; font-weight: 600; }}
QDockWidget::title {{ background: {p['HDR']}; color: {p['DIM']};
    padding: 7px 10px; border-bottom: 1px solid {p['EDGE']}; }}
QDockWidget::close-button, QDockWidget::float-button {{
    background: transparent; border: none; padding: 2px 6px; }}
QDockWidget::close-button:hover, QDockWidget::float-button:hover {{
    background: {p['BTN2']}; border-radius: 4px; }}
QStatusBar {{ background: {p['HDR']}; color: {p['DIM']};
    font-family: Consolas; font-size: 9pt; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
    background: {p['EDGE']}; border-radius: 5px; min-height: 24px;
    min-width: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    height: 0; width: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent; }}
QTabBar::tab {{ background: {p['BTN3']}; color: {p['DIM']}; padding: 5px 14px;
    border-top-left-radius: 6px; border-top-right-radius: 6px; }}
QTabBar::tab:selected {{ background: {p['PANEL']}; color: {p['FG']}; }}
"""


SS = qss(DARK)

F_BODY = QFont("Segoe UI", 10)
F_CAP = QFont("Segoe UI", 9)
F_SMALL = QFont("Segoe UI", 8)
F_MED = QFont("Segoe UI", 9, QFont.Bold)
F_HEAD = QFont("Segoe UI", 10, QFont.Bold)
F_MONO = QFont("Consolas", 9)

SCAN_COLS, SCAN_ROWS = 8, 5   # mock scan-and-stitch tile grid


def _find_logo(filename):
    path = M._find_asset(filename)
    if not path:
        return None
    pm = QPixmap(path)
    return pm if not pm.isNull() else None


def render_scan_frame(img, st, zoom, w, h):
    """PIL pipeline shared by viewport and capture viewer.
    Returns a QImage (RGB32)."""
    Wd, Hd = img.size
    frac = M.SCAN_FOV.get(st["mag"], 0.5) / zoom
    fov_w = frac * Wd
    fov_h = fov_w * h / w if w > 0 else fov_w
    # widest objective: contain-fit so the whole slide is visible
    if st["mag"] == 4 and zoom <= 1.0:
        fov_w = max(Wd, Hd * w / h)
        fov_h = fov_w * h / w
    if fov_w < Wd:
        cx = M.clamp(st["stage_x"], fov_w / 2, Wd - fov_w / 2)
    else:
        cx = Wd / 2
    if fov_h < Hd:
        cy = M.clamp(st["stage_y"], fov_h / 2, Hd - fov_h / 2)
    else:
        cy = Hd / 2
    box = (int(cx - fov_w / 2), int(cy - fov_h / 2),
           int(cx + fov_w / 2), int(cy + fov_h / 2))
    region = img.crop(box)
    region = region.resize((max(2, w), max(2, h)), Image.LANCZOS)

    lamp = st.get("lamp", True)
    lv = (st["light"] / 100.0) if lamp else 0.05
    bright = 0.3 + 0.7 * lv
    region = ImageEnhance.Brightness(region).enhance(bright)
    region = ImageEnhance.Contrast(region).enhance(0.95 + 0.15 * lv)

    mode = st.get("img_mode", "bf")
    if mode == "dic":
        region = ImageEnhance.Contrast(region).enhance(1.3)
    elif mode == "pc":
        region = ImageEnhance.Brightness(region).enhance(1.08)
        region = ImageEnhance.Contrast(region).enhance(0.95)
    elif mode == "pol":
        region = ImageEnhance.Color(region).enhance(0.35)
    elif mode == "fitc":
        region = ImageOps.colorize(region.convert("L"), (2, 26, 0),
                                   (0, 255, 102))
    elif mode == "dapi":
        region = ImageOps.colorize(region.convert("L"), (0, 10, 26),
                                   (68, 102, 255))
    elif mode == "tritc":
        region = ImageOps.colorize(region.convert("L"), (26, 5, 0),
                                   (255, 85, 51))

    db = abs(st["focus"] - 0.5) * 2.0
    if db > 0.03:
        region = region.filter(ImageFilter.GaussianBlur(db * 9.0))

    # ---- camera & computational-optics extras -------------------------
    fx = st.get("fx") or ()
    if fx or st.get("detector") or st.get("bin", 1) != 1:
        region = region.convert("RGB")
        exp = st.get("exp", 50.0)
        cond = st.get("cond", 50.0)
        field = st.get("field", 50.0)
        gain = st.get("gain", 50.0)
        wb = st.get("wb", 50.0)
        if exp != 50.0:
            region = ImageEnhance.Brightness(region).enhance(
                1.0 + (exp - 50.0) / 50.0 * 0.6)
        if cond != 50.0:
            region = ImageEnhance.Brightness(region).enhance(
                1.0 + (cond - 50.0) / 50.0 * 0.4)
        cf = 1.0 + ((field - 50.0) + (gain - 50.0)) / 50.0 * 0.25
        if cf != 1.0:
            region = ImageEnhance.Contrast(region).enhance(cf)
        if wb != 50.0:
            k = (wb - 50.0) / 50.0 * 0.18
            r, g, b = region.split()
            region = Image.merge("RGB", (
                r.point(lambda x: M.clamp(x * (1 + k), 0, 255)),
                g,
                b.point(lambda x: M.clamp(x * (1 - k), 0, 255))))
        b = int(st.get("bin", 1))
        if b > 1:
            region = region.resize((max(2, w // b), max(2, h // b)),
                                   Image.BILINEAR)
            region = region.resize((w, h), Image.NEAREST)
        zd = abs(st.get("zdrive", 50.0) - 50.0) / 50.0
        if zd > 0.05:
            region = region.filter(ImageFilter.GaussianBlur(zd * 7.0))
        if "PHASE RING" in fx:
            region = ImageEnhance.Contrast(region).enhance(1.3)
            region = ImageEnhance.Brightness(region).enhance(1.06)
        if "DARKFIELD" in fx:
            region = Image.blend(region, ImageOps.invert(region), 0.7)
        if "FLUORESCENCE" in fx:
            fl = ImageOps.colorize(region.convert("L"), (0, 30, 5),
                                   (40, 255, 120))
            region = Image.blend(region, fl, 0.65)
        if "COLOR ADJ" in fx:
            region = ImageEnhance.Color(region).enhance(1.5)
        if "PEAKING" in fx:
            region = region.filter(ImageFilter.UnsharpMask(
                radius=1.5, percent=140, threshold=3))
        if "EDGE ENH" in fx:
            region = region.filter(ImageFilter.UnsharpMask(
                radius=2.5, percent=260, threshold=2))
            region = ImageEnhance.Contrast(region).enhance(1.12)
        sigma = {"sCMOS": 4.0, "CCD": 9.0, "EMCCD": 20.0,
                 "PMT": 13.0}.get(st.get("detector", "sCMOS"), 6.0)
        sigma += max(0.0, st.get("ctemp", 50.0) - 60.0) * 0.3
        sigma += max(0.0, gain - 50.0) / 50.0 * 8.0
        if sigma > 0.5:
            noise = Image.effect_noise((w, h), sigma).convert("RGB")
            region = Image.blend(region, noise, min(0.4, sigma / 80.0))
    region.info.pop("icc_profile", None)
    qimg = ImageQt(region).convertToFormat(QImage.Format_RGB32)
    return qimg.copy()


# ---------------------------------------------------------------- widgets

class SliderCtl(QWidget):
    """Slider with −/+ steppers (press-and-hold) and click-to-edit value."""

    changed = Signal(float)

    def __init__(self, label, command, pct_max=100, vmin=0.0, unit="%",
                 signed=False, parent=None):
        super().__init__(parent)
        self.command = command
        self.pct_max = pct_max          # span
        self.vmin = vmin
        self.unit = unit
        self._signed = signed
        self._pct = vmin + pct_max * 0.5
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        t = QLabel(label)
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        lay.addWidget(t)
        row = QHBoxLayout()
        row.setSpacing(6)
        self._row = row
        lay.addLayout(row)
        self.btn_minus = QToolButton()
        self.btn_plus = QToolButton()
        for b, txt in ((self.btn_minus, "−"), (self.btn_plus, "+")):
            b.setText(txt)
            b.setFixedSize(30, 30)
        row.addWidget(self.btn_minus)
        self.rep = QTimer(self)
        self.rep.setInterval(90)
        self._dir = 0
        self.rep.timeout.connect(self._tick)
        for b, d in ((self.btn_minus, -1), (self.btn_plus, 1)):
            b.pressed.connect(lambda dd=d: self._step_start(dd))
            b.released.connect(self._step_stop)
            b.setAutoRepeat(False)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, M.clamp(int(round(pct_max)), 1, 100000))
        self.slider.setMinimumHeight(18)
        self.slider.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        row.addWidget(self.slider, 1)
        self.slider.valueChanged.connect(self._on_value)
        row.addWidget(self.btn_plus)
        self.val = QLabel()
        self.val.setFont(F_MED)
        self.val.setObjectName("accentval")
        self.val.setCursor(Qt.PointingHandCursor)
        self.val.mousePressEvent = lambda e: self._edit()
        lay.addWidget(self.val, 0, Qt.AlignHCenter)
        self._entry = None
        self.set_pct(self._pct, fire=False)

    # -- value plumbing -------------------------------------------------
    def _fmt(self, v):
        if self.unit == "px":
            return f"{v:+.0f}" if self._signed else f"{v:.0f}"
        return f"{v:.0f}%"

    def _pct_to_val(self, pct):
        return pct + self.vmin

    def _val_to_pct(self, val):
        return val - self.vmin

    def set_range(self, span, vmin=None):
        self.pct_max = span
        if vmin is not None:
            self.vmin = vmin
        self.slider.setRange(int(round(self.vmin)),
                             int(round(self.vmin + span)))
        self.set_pct(self._pct, fire=False)

    def set_signed(self, s):
        self._signed = s
        self.val.setText(self._fmt(self._pct))

    def set_pct(self, pct, fire=True):
        pct = M.clamp(pct, self.vmin, self.vmin + self.pct_max)
        self._pct = pct
        self.slider.blockSignals(True)
        self.slider.setValue(int(round(pct)))
        self.slider.blockSignals(False)
        self.val.setText(self._fmt(pct))
        self.btn_minus.setEnabled(pct > self.vmin + 0.001)
        self.btn_plus.setEnabled(pct < self.vmin + self.pct_max - 0.001)
        if fire and self.command:
            self.command(pct)

    def _on_value(self, v):
        self.set_pct(float(v), fire=True)

    def _step_start(self, d):
        self._dir = d
        self._tick()
        self.rep.start()

    def _tick(self):
        step = max(1.0, self.pct_max / (200.0 if self.unit == "px" else 100.0))
        self.set_pct(self._pct + self._dir * step)

    def _step_stop(self):
        self.rep.stop()
        self._dir = 0

    def _edit(self):
        if self._entry is not None:
            return
        self.val.hide()
        ent = QLineEdit(self._fmt(self._pct).lstrip("+"))
        lay = self.layout()
        lay.insertWidget(lay.count() - 1, ent, 0, Qt.AlignHCenter)
        ent.setFocus()
        ent.selectAll()
        self._entry = ent
        ent.returnPressed.connect(self._commit)
        ent.editingFinished.connect(self._commit_once)

    def _commit_once(self):
        # editingFinished also fires after returnPressed commit; guard
        if self._entry is not None:
            self._commit()

    def _commit(self):
        ent = self._entry
        if ent is None:
            return
        self._entry = None
        try:
            pct = float(ent.text().strip().rstrip("%").removesuffix("px"))
        except ValueError:
            pct = self._pct
        self.layout().removeWidget(ent)
        ent.deleteLater()
        self.val.show()
        self.set_pct(pct)


# ---------------------------------------------------------------- viewport

class Minimap(QWidget):
    """Slide-map thumbnail with viewport rectangle; drag/click to move."""

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.setMinimumSize(210, 140)
        self.setStyleSheet(f"background: #0a0c10; border: 1px solid {EDGE};"
                           " border-radius: 6px;")

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0a0c10"))
        app = self.app
        w, h = self.width(), self.height()
        W, H = app._world()
        st = app.state
        if app.scan_thumb is not None:
            tw, th = app.scan_thumb.width(), app.scan_thumb.height()
            ox, oy = (w - tw) // 2, (h - th) // 2
            p.drawPixmap(ox, oy, app.scan_thumb)
            fw = M.SCAN_FOV[st["mag"]] * W / app.zoom
            if st["mag"] == 4 and app.zoom <= 1.0:
                fw = max(W, H * w / h)
        else:
            ox = oy = 0
            tw, th = w, h
            fw = 0
        # viewport rectangle
        if fw > 0:
            fov_h = fw * h / w
            cx = M.clamp(st["stage_x"], fw / 2, W - fw / 2)
            cy = M.clamp(st["stage_y"], fov_h / 2, H - fov_h / 2)
            sx, sy = tw / W, th / H
            vx = ox + (cx - fw / 2) * sx
            vy = oy + (cy - fov_h / 2) * sy
            p.setPen(QPen(QColor(ACCENT), 1.5))
            p.drawRect(QRectF(vx, vy, fw * sx, fov_h * sy))
        p.end()

    def _to_world(self, pos):
        app = self.app
        w, h = self.width(), self.height()
        W, H = app._world()
        if app.scan_thumb is not None:
            tw, th = app.scan_thumb.width(), app.scan_thumb.height()
            ox, oy = (w - tw) // 2, (h - th) // 2
            return (M.clamp((pos.x() - ox) / (tw / W), 0, W),
                    M.clamp((pos.y() - oy) / (th / H), 0, H))
        return (M.clamp(pos.x() / w * W, 0, W),
                M.clamp(pos.y() / h * H, 0, H))

    def mousePressEvent(self, e):
        self._set_stage(e.position())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._set_stage(e.position())

    def _set_stage(self, pos):
        x, y = self._to_world(pos)
        self.app.state["stage_x"] = x
        self.app.state["stage_y"] = y
        self.app._sync_stage()
        self.app.render()


class Viewport(QGraphicsView):
    """Microscope display: wheel = digital zoom, drag = pan stage."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._item = QGraphicsPixmapItem()
        self._scene.addItem(self._item)
        self.show_overlay = True   # False in capture viewer
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setStyleSheet(f"background: {VIEW_BG}; border: none;")
        self.setFrameShape(QFrame.NoFrame)
        self._drag_last = None
        self._scan_fx = -1.0     # mock scan line progress 0..1, -1 idle
        self._scan_pct = 0

    # -- frame ----------------------------------------------------------
    def set_frame(self, qimg):
        pm = QPixmap.fromImage(qimg)
        self._item.setPixmap(pm)
        self._scene.setSceneRect(QRectF(pm.rect()))
        self.fitInView(self._scene.sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._item.pixmap() and not self._item.pixmap().isNull():
            self.fitInView(self._scene.sceneRect(), Qt.KeepAspectRatio)
        self.app.render()

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        f = 1.12 if d > 0 else 1 / 1.12
        self.app.zoom = M.clamp(self.app.zoom * f, 0.4, 10.0)
        self.app._sync_stage()
        self.app.render()

    # -- drag pans the stage ---------------------------------------------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_last = e.position()
            self.setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_last is not None and \
                (e.buttons() & Qt.LeftButton):
            app = self.app
            W, H = app._world()
            rect = self._scene.sceneRect()
            vw = max(rect.width(), 1)
            vh = max(rect.height(), 1)
            # world units per view pixel at current zoom
            mag = app.state["mag"]
            frac = M.SCAN_FOV.get(mag, 0.5) / app.zoom
            fov_w = frac * W
            dx = (self._drag_last.x() - e.position().x()) / self.width() * fov_w
            dy = (self._drag_last.y() - e.position().y()) / self.height() * \
                fov_w * vh / vw
            app.state["stage_x"] = M.clamp(app.state["stage_x"] + dx, 0, W)
            app.state["stage_y"] = M.clamp(app.state["stage_y"] + dy, 0, H)
            self._drag_last = e.position()
            app._sync_stage()
            app.render()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_last = None
        self.setCursor(Qt.ArrowCursor)
        super().mouseReleaseEvent(e)

    # -- overlay: reticle, scale bar, scan line ---------------------------
    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self.viewport())
        app = self.app
        w, h = self.width(), self.height()
        st = app.state
        if not self.show_overlay:
            p.end()
            return
        if app.scan_img is None:
            p.setPen(QColor(DIM))
            p.setFont(QFont("Segoe UI", 16, QFont.DemiBold))
            p.drawText(QRectF(0, 0, w, h / 2), Qt.AlignCenter,
                       "No slide loaded")
            p.setFont(F_CAP)
            p.setPen(QColor(FAINT))
            p.drawText(QRectF(0, h / 2, w, 40), Qt.AlignCenter,
                       "Press 'Start Scan' to begin")
            p.end()
            return
        if app.scan_img is not None:
            fxs = st.get("fx") or ()
            ccx, ccy = w / 2, h / 2
            p.setPen(QPen(QColor("#1a4a7a"), 1))
            p.drawLine(0, int(ccy), w, int(ccy))
            p.drawLine(int(ccx), 0, int(ccx), h)
            p.setPen(QPen(QColor("#1a4a7a"), 1.4))
            p.drawEllipse(QRectF(ccx - 18, ccy - 18, 36, 36))
            # rule-of-thirds grid
            if "GRID" in fxs:
                p.setPen(QPen(QColor("#33465c"), 1))
                for i in (1, 2):
                    p.drawLine(w * i // 3, 0, w * i // 3, h)
                    p.drawLine(0, h * i // 3, w, h * i // 3)
            # fine crosshair at exact centre
            if "CROSSHAIR" in fxs:
                p.setPen(QPen(QColor("#d8e6f5"), 1))
                p.drawLine(int(ccx) - 26, int(ccy), int(ccx) + 26,
                           int(ccy))
                p.drawLine(int(ccx), int(ccy) - 26, int(ccx),
                           int(ccy) + 26)
            # AI FIND SPECIMEN bounding boxes
            for (bx0, by0, bx1, by1) in getattr(app, "_spots", []):
                p.setPen(QPen(QColor(ACCENT), 2))
                p.drawRect(QRectF(bx0 * w, by0 * h,
                                  (bx1 - bx0) * w, (by1 - by0) * h))
            # scale bar
            if "SCALIBAR" in fxs:
                Wd, _Hd = app.scan_img.size
                frac = M.SCAN_FOV.get(st["mag"], 0.5) / app.zoom
                fov_w = frac * Wd
                world_px_per_um = 1.0 / M.SCAN_UM_PER_PX
                scale = w / max(fov_w, 1)
                target = 110.0
                length = next((v for v in M.SCALE_STEPS
                               if v * world_px_per_um * scale <= target),
                              M.SCALE_STEPS[-1])
                bw = length * world_px_per_um * scale
                bx, by = w - bw - 18, h - 26
                p.setPen(QPen(QColor("#d8e6f5"), 2))
                p.drawLine(int(bx), int(by), int(bx + bw), int(by))
                p.drawLine(int(bx), int(by - 4), int(bx), int(by + 4))
                p.drawLine(int(bx + bw), int(by - 4), int(bx + bw),
                           int(by + 4))
                p.setFont(F_SMALL)
                p.setPen(QColor("#6f9fd8"))
                p.drawText(int(bx + bw / 2 - 12), int(by - 10),
                           f"{length} µm")
            if st["mag"] == 100:
                p.setPen(QColor("#d8a05a"))
                p.drawText(10, 20, "100x — digital zoom")
        # mock scan-and-stitch: tiles reveal row by row, L->R, T->B
        fx = getattr(self.app, "_scan_fx", -1.0)
        if fx >= 0 and self.app.scan_img is not None:
            cols, rows = SCAN_COLS, SCAN_ROWS
            total = cols * rows
            pos = M.clamp(fx, 0.0, 1.0) * total
            tw, th = w / cols, h / rows
            # darken everything not yet scanned
            for r in range(rows):
                y0 = r * th
                for c in range(cols):
                    reveal = M.clamp(pos - (r * cols + c), 0.0, 1.0)
                    if reveal < 1.0:
                        x0 = (c + reveal) * tw
                        p.fillRect(int(x0), int(y0),
                                   int((c + 1) * tw - x0) + 1,
                                   int(th) + 1, QColor(VIEW_BG))
            # stitch seams
            p.setPen(QPen(QColor("#0b0e13"), 1))
            for c in range(1, cols):
                p.drawLine(int(c * tw), 0, int(c * tw), h)
            for r in range(1, rows):
                p.drawLine(0, int(r * th), w, int(r * th))
            # glowing scan head at the leading edge
            hi = min(int(pos), total - 1)
            hr, hc = divmod(hi, cols)
            frac = pos - int(pos) if int(pos) < total else 1.0
            hx = (hc + frac) * tw
            hy = hr * th
            p.fillRect(int(hx) - 8, int(hy), 16, int(th),
                       QColor(ACCENT))
            p.setPen(QPen(QColor(ACCENT), 2))
            p.drawLine(int(hx), int(hy), int(hx), int(hy + th))
        # mosaic tour overlay: spinner + progress + status
        m = getattr(self.app, "_mosaic", None)
        if m is not None:
            n = len(m["pos"])
            i = min(m["i"], n - 1)
            pal_c = QColor(ACCENT)
            # spinner arc
            ang = (m.get("tick", 0) * 30) % 360
            p.setPen(QPen(pal_c, 3, Qt.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.drawArc(QRectF(14, 12, 18, 18), ang * 16, 240 * 16)
            # status text
            p.setPen(pal_c)
            p.setFont(F_MED)
            phase = "ACQUIRING" if m["phase"] == "dwell" else "MOVING"
            p.drawText(40, 27, f"MOSAIC {i + 1}/{n} · {phase}")
            # progress bar
            bx, by, bw = 14, h - 26, 140
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#22303f"))
            p.drawRoundedRect(bx, by, bw, 6, 3, 3)
            p.setBrush(pal_c)
            p.drawRoundedRect(bx, by, int(bw * (i + 1) / n), 6, 3, 3)
        p.end()


# ---------------------------------------------------------------- panels

class PositionWheel(QWidget):
    """Rotary S1-S6 selector: inner disk S1, middle ring S2, outer ring
    quadrants S3 (9-12), S4 (6-9), S5 (3-6), S6 (12-3) o'clock."""

    R1, R2 = 0.30, 0.58    # inner-disk and middle-ring radii (fraction of R)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self._hov = -1
        self.setFixedSize(104, 104)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Stage positions S1-S6")

    def _sector_at(self, pos):
        """Map a point to S1-S6: disk, ring, then outer quadrants."""
        import math
        cx = cy = self.width() / 2
        R = self.width() / 2 - 4
        dx, dy = pos.x() - cx, pos.y() - cy
        r = math.hypot(dx, dy)
        if r > R:
            return -1
        if r < R * self.R1:
            return 0                     # S1 inner disk
        if r < R * self.R2:
            return 1                     # S2 middle ring
        deg = math.degrees(math.atan2(dy, dx)) % 360
        # screen coords: 0=3 o'clock, 90=6, 180=9, 270=12
        if 180 <= deg < 270:
            return 2                     # S3: 9->12
        if 90 <= deg < 180:
            return 3                     # S4: 6->9
        if 0 <= deg < 90:
            return 4                     # S5: 3->6
        return 5                         # S6: 12->3

    def _label_pos(self, i, cx, cy, R):
        import math
        if i == 0:
            return cx, cy
        if i == 1:
            return cx, cy - R * (self.R1 + self.R2) / 2
        # outer quadrants at 45deg offsets from axes
        ang = {2: 225, 3: 135, 4: 45, 5: 315}[i]
        a = math.radians(ang)
        lr = R * (self.R2 + 1.0) / 2
        return cx + lr * math.cos(a), cy + lr * math.sin(a)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx = cy = min(w, h) / 2
        R = cx - 4
        pal = self.app._palette
        r1, r2 = R * self.R1, R * self.R2

        def disk(rad, color):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(int(cx - rad), int(cy - rad),
                          int(2 * rad), int(2 * rad))

        # base layers: outer ring, middle ring, inner disk
        disk(R, pal["ELEV"])
        disk(r2, pal["BTN2"])
        disk(r1, pal["ELEV"])
        # hover highlight
        if 0 <= self._hov < 6:
            hv = pal["ACCENT_DIM"]
            if self._hov == 0:
                disk(r1, hv)
            elif self._hov == 1:
                disk(r2, hv)
                disk(r1, pal["ELEV"])
            else:
                # redraw base, then only hovered outer quadrant
                disk(R, pal["ELEV"])
                disk(r2, pal["BTN2"])
                disk(r1, pal["ELEV"])
                a0 = {2: 180, 3: 90, 4: 0, 5: 270}[self._hov]
                path = self._sector_path(cx, cy, R * 0.99, r2 * 1.02,
                                         a0, a0 + 90)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(hv))
                p.drawPath(path)
        # ring boundaries + rim
        p.setPen(QPen(QColor(pal["EDGE"]), 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(int(cx - R), int(cy - R), int(2 * R), int(2 * R))
        p.drawEllipse(int(cx - r2), int(cy - r2), int(2 * r2), int(2 * r2))
        p.drawEllipse(int(cx - r1), int(cy - r1), int(2 * r1), int(2 * r1))
        # quadrant separators on the outer ring (at 3/6/9/12 axes)
        for deg in (0, 90, 180, 270):
            import math
            a = math.radians(deg)
            p.drawLine(int(cx + r2 * math.cos(a)),
                       int(cy + r2 * math.sin(a)),
                       int(cx + R * math.cos(a)),
                       int(cy + R * math.sin(a)))
        # labels
        p.setFont(QFont("Segoe UI", 9, QFont.Bold))
        for i in range(6):
            lx, ly = self._label_pos(i, cx, cy, R)
            p.setPen(QColor(pal["ACCENT"] if i == self._hov
                            else pal["FG"]))
            p.drawText(int(lx - 12), int(ly - 7), 24, 14,
                       Qt.AlignCenter, f"S{i + 1}")
        p.end()

    @staticmethod
    def _sector_path(cx, cy, r_out, r_in, a0, a1):
        """Annular sector polygon; angles in atan2 degrees (0=E, 90=S,
        180=W, 270=N on screen)."""
        import math
        from PySide6.QtGui import QPainterPath
        from PySide6.QtCore import QPointF
        path = QPainterPath()
        n = 12
        pts = []
        for k in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * k / n)
            pts.append(QPointF(cx + r_out * math.cos(a),
                               cy + r_out * math.sin(a)))
        for k in range(n, -1, -1):
            a = math.radians(a0 + (a1 - a0) * k / n)
            pts.append(QPointF(cx + r_in * math.cos(a),
                               cy + r_in * math.sin(a)))
        path.addPolygon(QPolygonF(pts))
        return path

    def mousePressEvent(self, e):
        s = self._sector_at(e.position())
        if s >= 0:
            self.app._goto_position(s)

    def mouseMoveEvent(self, e):
        s = self._sector_at(e.position())
        if s != self._hov:
            self._hov = s
            self.update()

    def leaveEvent(self, e):
        self._hov = -1
        self.update()


class CaptureViewer(QWidget):
    """Zoomable/pannable capture viewer — lives in a dock widget."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(480, 380)
        self.on_close = None
        self.st = {}
        self.state = self.st
        self.zoom = 1.0
        self.scan_img = None
        self.img = None
        self._sync_stage = lambda: None
        self.render = self._render

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.title_lbl = QLabel("No capture selected")
        self.title_lbl.setFont(F_CAP)
        self.title_lbl.setObjectName("dimlbl")
        self.title_lbl.setStyleSheet("padding-left: 10px;")
        bar.addWidget(self.title_lbl)
        bar.addStretch(1)
        hint = QLabel("drag to pan · scroll to zoom")
        hint.setFont(F_CAP)
        hint.setObjectName("hintlbl")
        bar.addWidget(hint)
        close = QPushButton("Close")
        close.setObjectName("quiet")
        close.setFont(F_SMALL)
        close.clicked.connect(self._close)
        bar.addWidget(close)
        lay.addLayout(bar)
        self.view = Viewport(self)
        self.view.show_overlay = False
        lay.addWidget(self.view, 1)

    def _close(self):
        if self.on_close:
            self.on_close()

    def show_capture(self, label, state, payload):
        self.st = dict(state)
        self.state = self.st
        self.zoom = 1.0
        self.scan_img = payload[1] if payload[0] == "scan" else None
        self.img = self.scan_img
        self.title_lbl.setText(label)
        self._render()

    def _world(self):
        return self.img.size if self.img is not None else (1, 1)

    def _render(self):
        if self.img is None:
            return
        w = max(self.view.viewport().width(), 64)
        h = max(self.view.viewport().height(), 64)
        qimg = render_scan_frame(self.img, self.st, self.zoom, w, h)
        self.view.set_frame(qimg)


class SimpleCapturesPanel(QWidget):
    """Capture list for simple mode — lives in a dock widget."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.app = parent
        self.on_close = None
        self.setMinimumSize(340, 300)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)
        t = QLabel("Captured Images")
        t.setFont(F_HEAD)
        lay.addWidget(t)
        self.lst = QListWidget()
        self.lst.setFont(F_BODY)
        self.lst.itemDoubleClicked.connect(lambda *_: self._open())
        lay.addWidget(self.lst, 1)
        row = QHBoxLayout()
        b = QPushButton("Open")
        b.setObjectName("accentdim")
        b.clicked.connect(self._open)
        row.addWidget(b)
        b = QPushButton("Close")
        b.setObjectName("quiet")
        b.clicked.connect(self._close)
        row.addWidget(b)
        lay.addLayout(row)

    def _close(self):
        if self.on_close:
            self.on_close()

    def reload(self):
        self.lst.clear()
        for label, _st, _p in self.app.captures:
            self.lst.addItem(label)
        if not self.app.captures:
            self.lst.addItem("  No captures yet — press Capture Image")

    def _open(self):
        row = self.lst.currentRow()
        if row < 0 or row >= len(self.app.captures):
            return
        label, st, payload = self.app.captures[row]
        self.app.viewer.show_capture(label, st, payload)
        self.app.dock_view.show()
        self.app.dock_view.raise_()


# ---------------------------------------------------------------- main app

class ScopeApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("LS-Demo Virtual Microscope")
        self.resize(1360, 860)
        self.setMinimumSize(1100, 720)
        self._palette = DARK
        self.setStyleSheet(qss(self._palette))
        self.statusBar().setFont(F_MONO)

        self.slides = []
        self.n_spec = 0
        self.slide_idx = 0
        self.mode = "scan"
        self.scan_files = M.find_scans()
        self.scan_i = 0
        self.scan_img = None
        self.scan_thumb = None
        self._scan_path = None
        self.captures = []
        self.scanning = False
        self.scan_step_i = 0
        self._scan_fx = -1.0
        self._scan_pct = 0

        self.state = dict(stage_x=M.WORLD_W / 2, stage_y=M.WORLD_H / 2,
                          mag=4, focus=0.5, light=100.0, lamp=True,
                          img_mode="bf",
                          fx=frozenset({"PEAKING", "GRID", "SCALIBAR"}),
                          detector="sCMOS", bin=1, zdrive=50.0,
                          ctemp=50.0, exp=50.0, gain=50.0, wb=50.0,
                          field=50.0, cond=50.0)
        self._spots = []
        self.focus_base = 0.5
        self.fine_val = 1.0
        self.ui_mode = "simple"
        self.mocks = set()
        self.zoom = 1.0
        self.stage_origin = "center"
        self.invert_y = False

        self.img_logo = _find_logo("evident-logo-primary-rgb-rev.png")
        self.img_logo_sm = _find_logo(
            "evident-logo-secondary-rgb-rev.png")

        # start on an empty slide; the scan button reveals the selected
        # scan (default: EMEA Winner)
        self._pick_default_slide()
        W0, H0 = self._world()
        self.state["stage_x"] = W0 / 2
        self.state["stage_y"] = H0 / 2

        self._build()
        self._set_mag(self.state["mag"])
        self._update_slide_info()
        self._set_ui("simple")
        self.render()

    # ------------------------------------------------------------- helpers

    def _world(self):
        if self.scan_img is not None:
            return self.scan_img.size
        if self.scan_files:
            return self._pending_size()
        return (M.WORLD_W, M.WORLD_H)

    def _pending_size(self):
        """Pixel dims the selected scan will have once loaded (no pixels
        read — Image.open is lazy)."""
        path = self.scan_files[self.scan_i][1]
        if getattr(self, "_pend", None) is None or self._pend[0] != path:
            with Image.open(path) as im:
                w, h = im.size
            s = min(1.0, 2560 / max(w, h))
            self._pend = (path, (max(2, int(w * s)), max(2, int(h * s))))
        return self._pend[1]

    def _pick_default_slide(self):
        """Select the EMEA Winner scan without loading its pixels."""
        idx = 0
        for i, (label, _p) in enumerate(self.scan_files):
            if "emea" in label.lower():
                idx = i
                break
        self.scan_i = idx
        self.slide_idx = idx
        self._pend = None

    def _load_scan(self):
        path = self.scan_files[self.scan_i][1]
        if self.scan_img is not None and self._scan_path == path:
            return
        self._scan_path = path
        img = Image.open(path)
        img.load()
        img.info.pop("icc_profile", None)   # Qt can't parse it
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        img.thumbnail((2560, 2560), Image.LANCZOS)
        self.scan_img = img
        t = img.copy()
        t.thumbnail((200, 140), Image.LANCZOS)
        self.scan_thumb = QPixmap.fromImage(ImageQt(t)).copy()

    # ------------------------------------------------------------- build

    def _build(self):
        self._mock_btns = {}
        # ---- central widget: header + viewport ----
        central = QWidget()
        self.setCentralWidget(central)
        vbox = QVBoxLayout(central)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        # header
        hdr = QWidget()
        hdr.setObjectName("hdrbar")
        hdr.setFixedHeight(52)
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.setSpacing(10)
        if self.img_logo:
            lm = QLabel()
            lm.setPixmap(self.img_logo.scaled(
                120, 25, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            hl.addWidget(lm)
        title = QLabel("VIRTUAL MICROSCOPE")
        title.setFont(F_HEAD)
        hl.addWidget(title)
        hl.addStretch(1)
        self.state_lbl = QLabel("")
        self.state_lbl.setFont(F_MONO)
        self.state_lbl.setObjectName("tele")
        hl.addWidget(self.state_lbl)
        self.mag_label = QLabel("")
        self.mag_label.setFont(F_HEAD)
        hl.addWidget(self.mag_label)
        # theme toggle + segmented mode switch
        self.theme_btn = QPushButton("Light")
        self.theme_btn.setObjectName("quiet")
        self.theme_btn.setFixedWidth(76)
        self.theme_btn.clicked.connect(self._toggle_theme)
        hl.addWidget(self.theme_btn)
        self.btn_simple = QPushButton("Simple")
        self.btn_pro = QPushButton("Pro")
        for b in (self.btn_simple, self.btn_pro):
            b.setCheckable(True)
            b.setFixedWidth(76)
            hl.addWidget(b)
        self.btn_simple.setChecked(True)
        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)
        self.btn_group.addButton(self.btn_simple, 0)
        self.btn_group.addButton(self.btn_pro, 1)
        self.btn_simple.clicked.connect(lambda: self._set_ui("simple"))
        self.btn_pro.clicked.connect(lambda: self._set_ui("pro"))
        vbox.addWidget(hdr)

        # viewport
        self.view = Viewport(self)
        vbox.addWidget(self.view, 1)

        # ---- docks ----
        self._build_spec_dock()
        self._build_controls_dock()
        self._build_capture_dock()
        self._build_tools_dock()

        # initial dock layout
        self.addDockWidget(Qt.LeftDockWidgetArea, self.dock_spec)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_cap)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_tools)
        self.tabifyDockWidget(self.dock_cap, self.dock_tools)
        self.dock_tools.raise_()

        # capture viewer + simple-mode gallery — dockable like the rest
        self.viewer = CaptureViewer(self)
        self.viewer.on_close = lambda: self.dock_view.hide()
        self.dock_view = QDockWidget("Capture Viewer", self)
        self.dock_view.setObjectName("dock_view")
        self.dock_view.setWidget(self.viewer)
        self.dock_view.setFeatures(QDockWidget.DockWidgetMovable |
                                   QDockWidget.DockWidgetFloatable |
                                   QDockWidget.DockWidgetClosable)
        self.gallery = SimpleCapturesPanel(self)
        self.gallery.on_close = lambda: self._gallery_close()
        self.dock_gallery = QDockWidget("Captured Images", self)
        self.dock_gallery.setObjectName("dock_gallery")
        self.dock_gallery.setWidget(self.gallery)
        self.dock_gallery.setFeatures(QDockWidget.DockWidgetMovable |
                                      QDockWidget.DockWidgetFloatable |
                                      QDockWidget.DockWidgetClosable)
        self._gallery_wanted = False
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_view)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_gallery)
        self.tabifyDockWidget(self.dock_cap, self.dock_view)
        self.tabifyDockWidget(self.dock_cap, self.dock_gallery)
        self.dock_view.hide()
        self.dock_gallery.hide()
        self.addDockWidget(Qt.BottomDockWidgetArea, self.dock_ctrl)
        self.resizeDocks([self.dock_spec], [320], Qt.Horizontal)
        self.resizeDocks([self.dock_ctrl], [170], Qt.Vertical)

        # pro defaults: a few tools pre-enabled (already in state["fx"])
        for name in ("PEAKING", "GRID", "SCALIBAR"):
            b = self._mock_btns.get(name)
            if b is not None:
                b.setChecked(True)
        if self._det_btns.buttons():
            self._det_btns.buttons()[0].setChecked(True)   # sCMOS
        if self._export_btns.buttons():
            self._export_btns.buttons()[0].setChecked(True)  # PNG

    # -- scroll-area helper ----------------------------------------------
    def _scrolled(self, widget):
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        # content keeps its natural size — buttons stay readable and the
        # scrollbars (drag sliders) reach whatever doesn't fit
        sa.setWidget(widget)
        return sa

    # -- specimen dock (left) --------------------------------------------
    def _build_spec_dock(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)

        t = QLabel("SCAN SLIDES")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        lay.addWidget(t)
        self.slide_list = QListWidget()
        self.slide_list.setFont(F_BODY)
        self.slide_list.setMaximumHeight(190)
        self.slide_list.setSizePolicy(QSizePolicy.Ignored,
                                      QSizePolicy.Maximum)
        for label, _p in self.scan_files:
            self.slide_list.addItem(f"◈ {label}  ·  scan")
        self.slide_list.setCurrentRow(0)
        self.slide_list.currentRowChanged.connect(self._on_slide_row)
        self.slide_list.blockSignals(True)
        self.slide_list.setCurrentRow(self.slide_idx)
        self.slide_list.blockSignals(False)
        lay.addWidget(self.slide_list, 1)

        self.slide_info = QLabel("")
        self.slide_info.setFont(F_CAP)
        self.slide_info.setObjectName("dimlbl")
        self.slide_info.setWordWrap(True)
        self.slide_info.setSizePolicy(QSizePolicy.Ignored,
                                      QSizePolicy.Minimum)
        lay.addWidget(self.slide_info)

        t = QLabel("SLIDE MAP")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        lay.addWidget(t)
        self.mini = Minimap(self)
        lay.addWidget(self.mini)

        sf = QHBoxLayout()
        self.stage_lbl = QLabel("X +0  Y +0")
        self.stage_lbl.setFont(F_MONO)
        self.stage_lbl.setObjectName("tele")
        sf.addWidget(self.stage_lbl)
        sf.addStretch(1)
        c = QPushButton("Center")
        c.setObjectName("quiet")
        c.setFont(F_SMALL)
        c.clicked.connect(self._center)
        sf.addWidget(c)
        lay.addLayout(sf)

        # ---- simple-mode zoom & stage (hidden in pro) ----
        self.simple_zoom = QWidget()
        szl = QVBoxLayout(self.simple_zoom)
        szl.setContentsMargins(0, 6, 0, 0)
        szl.setSpacing(4)
        t = QLabel("ZOOM & STAGE")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        szl.addWidget(t)
        of = QHBoxLayout()
        self.sz_obj_btns = {}
        og = QButtonGroup(self.simple_zoom)
        og.setExclusive(True)
        for m in M.OBJECTIVES:
            b = QPushButton(f"{m}x")
            b.setCheckable(True)
            b.setFixedHeight(30)
            og.addButton(b)
            b.clicked.connect(lambda _=False, mm=m: self._set_mag(mm))
            of.addWidget(b)
            self.sz_obj_btns[m] = b
        szl.addLayout(of)
        zf = QHBoxLayout()
        zm = QPushButton("−")
        zm.setFixedSize(30, 30)
        zm.clicked.connect(lambda: self._zoom_by(1 / 1.12))
        zf.addWidget(zm)
        self.sz_zlbl = QLabel("1.00x")
        self.sz_zlbl.setFont(F_MED)
        self.sz_zlbl.setObjectName("accentval")
        self.sz_zlbl.setFixedWidth(56)
        self.sz_zlbl.setAlignment(Qt.AlignCenter)
        zf.addWidget(self.sz_zlbl)
        zp = QPushButton("+")
        zp.setFixedSize(30, 30)
        zp.clicked.connect(lambda: self._zoom_by(1.12))
        zf.addWidget(zp)
        zr = QPushButton("1x")
        zr.setObjectName("faint")
        zr.setFont(F_SMALL)
        zr.clicked.connect(self._zoom_reset)
        zf.addWidget(zr)
        zf.addStretch(1)
        szl.addLayout(zf)
        self.sz_x = SliderCtl("STAGE X", self._k_x, pct_max=100,
                              unit="px", signed=True)
        self.sz_y = SliderCtl("STAGE Y", self._k_y, pct_max=100,
                              unit="px", signed=True)
        szl.addWidget(self.sz_x)
        szl.addWidget(self.sz_y)
        tf = QHBoxLayout()
        self.sz_origin_btn = QPushButton("0,0 CENTER")
        self.sz_origin_btn.setObjectName("quiet")
        self.sz_origin_btn.setFont(F_SMALL)
        self.sz_origin_btn.clicked.connect(self._toggle_origin)
        tf.addWidget(self.sz_origin_btn)
        self.sz_iy_btn = QPushButton("Y AXIS")
        self.sz_iy_btn.setObjectName("quiet")
        self.sz_iy_btn.setFont(F_SMALL)
        self.sz_iy_btn.clicked.connect(self._toggle_invert_y)
        tf.addWidget(self.sz_iy_btn)
        szl.addLayout(tf)
        lay.addWidget(self.simple_zoom)

        # ---- pro-only extras ----
        self.left_extra = QWidget()
        el = QVBoxLayout(self.left_extra)
        el.setContentsMargins(0, 6, 0, 0)
        el.setSpacing(4)

        t = QLabel("IMAGING MODE")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        el.addWidget(t)
        modef = QGridLayout()
        modef.setSpacing(2)
        for _c in range(4):
            modef.setColumnStretch(_c, 1)
        self.mode_btns = {}
        mg = QButtonGroup(self.left_extra)
        mg.setExclusive(True)
        for i, (txt, m) in enumerate((("BF", "bf"), ("DIC", "dic"),
                                      ("POL", "pol"), ("PC", "pc"),
                                      ("FITC", "fitc"), ("DAPI", "dapi"),
                                      ("TRITC", "tritc"))):
            b = QPushButton(txt)
            b.setCheckable(True)
            b.setFixedHeight(30)
            b.setFont(F_SMALL)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            mg.addButton(b)
            b.clicked.connect(lambda _=False, mm=m: self._set_img_mode(mm))
            modef.addWidget(b, i // 4, i % 4)
            self.mode_btns[m] = b
        self.mode_btns["bf"].setChecked(True)
        el.addLayout(modef)

        t = QLabel("ADVANCED")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        el.addWidget(t)
        adv = QGridLayout()
        adv.setSpacing(2)
        for _c in range(3):
            adv.setColumnStretch(_c, 1)
        for i, name in enumerate(("Z-STACK", "AUTOFOCUS", "PEAKING",
                                  "KÖHLER", "LAMP DIMMER", "TIME-LAPSE",
                                  "BATCH CAP.", "EXT. SYNC")):
            b = QPushButton(name)
            b.setObjectName("quiet")
            b.setFont(F_SMALL)
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, n=name: self._mock(n))
            adv.addWidget(b, i // 3, i % 3)
            self._mock_btns[name] = b
        el.addLayout(adv)

        t = QLabel("MORE TOOLS")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        el.addWidget(t)
        ext = QGridLayout()
        ext.setSpacing(2)
        for _c in range(3):
            ext.setColumnStretch(_c, 1)
        for i, name in enumerate(("DARKFIELD", "FLUORESCENCE", "PHASE RING",
                                  "SPECIMEN ROT", "AUTO EXP", "EDGE ENH",
                                  "DECONV", "STITCH", "GRID", "SCALIBAR",
                                  "CROSSHAIR", "RAW EXPORT", "LIVE VIEW",
                                  "COLOR ADJ", "SHADING CORR", "FLAT-FIELD",
                                  "DARK CORR", "MULTI-FOCUS")):
            b = QPushButton(name)
            b.setObjectName("faint")
            b.setFont(F_SMALL)
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, n=name: self._mock(n))
            ext.addWidget(b, i // 3, i % 3)
            self._mock_btns[name] = b
        el.addLayout(ext)

        t = QLabel("AI & CLOUD")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        el.addWidget(t)
        ai = QGridLayout()
        ai.setSpacing(2)
        for _c in range(3):
            ai.setColumnStretch(_c, 1)
        for i, name in enumerate((
                "CLOUD SAVE", "AI INFERENCE", "FIND SPECIMEN",
                "BLEND+STITCH", "SPOT AOI", "CELL ANALYSIS",
                "KEY AREAS", "AI DIAGNOSIS", "IMS", "STORAGE",
                "WORKFLOW", "VECTORIZATION", "TELEMETRY",
                "REMOTE MON", "QC", "INLINE QA")):
            b = QPushButton(name)
            b.setFont(F_SMALL)
            b.setObjectName("aibtn")
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, n=name: self._mock(n))
            ai.addWidget(b, i // 3, i % 3)
            self._mock_btns[name] = b
        el.addLayout(ai)

        t = QLabel("ILLUMINATION & STAGE")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        el.addWidget(t)
        self.ctl_field = SliderCtl("FIELD STOP", self._k_field)
        self.ctl_cond = SliderCtl("CONDENSER", self._k_cond)
        self.ctl_temp = SliderCtl("SENSOR °C", self._k_temp)
        self.ctl_z = SliderCtl("Z-DRIVE", self._k_z)
        self.ctl_bin = SliderCtl("BINNING", self._k_bin)
        for c in (self.ctl_field, self.ctl_cond, self.ctl_temp,
                  self.ctl_z, self.ctl_bin):
            el.addWidget(c)

        lay.addWidget(self.left_extra)
        lay.addStretch(1)
        self._spec_content = w
        self._spec_lay = lay
        self._spec_extra_lay = el
        self._spec_sliders = [self.ctl_field, self.ctl_cond,
                              self.ctl_temp, self.ctl_z, self.ctl_bin,
                              self.sz_x, self.sz_y]
        self._apply_spec_sizing(400)
        w.installEventFilter(self)
        self.dock_spec = QDockWidget("Specimen", self)
        self.dock_spec.setObjectName("dock_spec")
        self.dock_spec.setWidget(self._scrolled(w))

    # -- controls dock (bottom): simple bar or pro console ---------------
    def _build_controls_dock(self):
        self.ctrl_host = QWidget()
        self.ctrl_lay = QVBoxLayout(self.ctrl_host)
        self.ctrl_lay.setContentsMargins(0, 0, 0, 0)
        self.ctrl_lay.setSpacing(0)

        # pro console
        self.console_w = QWidget()
        cl = QHBoxLayout(self.console_w)
        cl.setContentsMargins(10, 6, 10, 6)
        cl.setSpacing(12)
        # objective turret
        tur = QVBoxLayout()
        tl = QLabel("OBJECTIVES")
        tl.setFont(F_SMALL)
        tl.setObjectName("seclbl")
        tur.addWidget(tl)
        br = QHBoxLayout()
        self.obj_btns = {}
        og = QButtonGroup(self.console_w)
        og.setExclusive(True)
        for m in M.OBJECTIVES:
            b = QPushButton(f"{m}x")
            b.setCheckable(True)
            b.setFixedSize(52, 34)
            og.addButton(b)
            b.clicked.connect(lambda _=False, mm=m: self._set_mag(mm))
            br.addWidget(b)
            self.obj_btns[m] = b
        tur.addLayout(br)
        ar = QHBoxLayout()
        self.scan_btn = QPushButton("▶  AUTO SCAN")
        self.scan_btn.setObjectName("quiet")
        self.scan_btn.setFont(F_SMALL)
        self.scan_btn.clicked.connect(self._toggle_scan)
        ar.addWidget(self.scan_btn)
        cap = QPushButton("◎  CAPTURE")
        cap.setObjectName("accentdim")
        cap.setFont(F_SMALL)
        cap.clicked.connect(self._capture)
        ar.addWidget(cap)
        tur.addLayout(ar)
        # rotary S1-S6 stage-position selector (mosaic grid)
        pr = QHBoxLayout()
        pr.setSpacing(8)
        pl = QLabel("POSITIONS")
        pl.setFont(F_SMALL)
        pl.setObjectName("seclbl")
        pr.addWidget(pl)
        self.pos_wheel = PositionWheel(self)
        pr.addWidget(self.pos_wheel)
        pr.addStretch(1)
        tur.addLayout(pr)
        cl.addLayout(tur)

        # sliders
        kn = QHBoxLayout()
        kn.setSpacing(10)
        self.ctl_light = SliderCtl("LIGHT", self._k_light, pct_max=200)
        self.ctl_coarse = SliderCtl("COARSE", self._k_coarse)
        self.ctl_fine = SliderCtl("FINE", self._k_fine, pct_max=200)
        self.ctl_x = SliderCtl("STAGE X", self._k_x, pct_max=100,
                               unit="px", signed=True)
        self.ctl_y = SliderCtl("STAGE Y", self._k_y, pct_max=100,
                               unit="px", signed=True)
        for c in (self.ctl_light, self.ctl_coarse, self.ctl_fine,
                  self.ctl_x, self.ctl_y):
            c.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            kn.addWidget(c, 1)
        cl.addLayout(kn, 1)

        # lamp / toggles / logo column
        lampf = QVBoxLayout()
        lampf.setSpacing(4)
        self.lamp_btn = QPushButton("◐  LAMP: ON")
        self.lamp_btn.setCheckable(True)
        self.lamp_btn.setChecked(True)
        self._style_lamp_btn()
        self.lamp_btn.clicked.connect(self._toggle_lamp)
        lampf.addWidget(self.lamp_btn)
        self.origin_btn = QPushButton("0,0 AT CENTER")
        self.origin_btn.setObjectName("quiet")
        self.origin_btn.setFont(F_SMALL)
        self.origin_btn.clicked.connect(self._toggle_origin)
        lampf.addWidget(self.origin_btn)
        self.invert_y_btn = QPushButton("Y AXIS: NORMAL")
        self.invert_y_btn.setObjectName("quiet")
        self.invert_y_btn.setFont(F_SMALL)
        self.invert_y_btn.clicked.connect(self._toggle_invert_y)
        lampf.addWidget(self.invert_y_btn)
        if self.img_logo_sm:
            lm = QLabel()
            lm.setPixmap(self.img_logo_sm.scaled(
                95, 20, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            lm.setAlignment(Qt.AlignCenter)
            lampf.addWidget(lm)
        cl.addLayout(lampf)
        self.ctrl_lay.addWidget(self.console_w)

        # simple action bar
        self.simple_bar_w = QWidget()
        sbl = QHBoxLayout(self.simple_bar_w)
        sbl.setContentsMargins(10, 8, 10, 8)
        sbl.setSpacing(10)
        self.btn_scan_simple = QPushButton("▶  Start Scan")
        self.btn_scan_simple.setObjectName("primary")
        self.btn_scan_simple.setFixedHeight(40)
        self.btn_scan_simple.clicked.connect(self._simple_scan)
        sbl.addWidget(self.btn_scan_simple, 1)
        b = QPushButton("◎  Capture Image")
        b.setFixedHeight(40)
        b.clicked.connect(self._capture)
        sbl.addWidget(b, 1)
        b = QPushButton("▦  Open Captures")
        b.setFixedHeight(40)
        b.clicked.connect(self._open_simple_captures)
        sbl.addWidget(b, 1)
        b = QPushButton("⚙  Pro Mode")
        b.setObjectName("accentdim")
        b.setFixedHeight(40)
        b.clicked.connect(lambda: self._set_ui("pro"))
        sbl.addWidget(b, 1)
        for i in range(sbl.count()):
            sb = sbl.itemAt(i).widget()
            if sb is not None:
                sb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.ctrl_lay.addWidget(self.simple_bar_w)

        self.dock_ctrl = QDockWidget("Controls", self)
        self.dock_ctrl.setObjectName("dock_ctrl")
        self.dock_ctrl.setWidget(self.ctrl_host)
        self.dock_ctrl.setFeatures(QDockWidget.DockWidgetMovable |
                                   QDockWidget.DockWidgetFloatable |
                                   QDockWidget.DockWidgetClosable)

    # -- captures dock (right) --------------------------------------------
    def _build_capture_dock(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)
        self.cap_list = QListWidget()
        self.cap_list.setFont(F_BODY)
        self.cap_list.itemDoubleClicked.connect(lambda *_: self._open_capture())
        self.cap_list.addItem("  No captures yet — press Capture Image")
        lay.addWidget(self.cap_list, 1)
        row = QHBoxLayout()
        b = QPushButton("Open")
        b.setObjectName("accentdim")
        b.clicked.connect(self._open_capture)
        row.addWidget(b)
        b = QPushButton("Clear")
        b.setObjectName("quiet")
        b.clicked.connect(self._clear_captures)
        row.addWidget(b)
        lay.addLayout(row)
        self.dock_cap = QDockWidget("Captures", self)
        self.dock_cap.setObjectName("dock_cap")
        self.dock_cap.setWidget(self._scrolled(w))
        self.dock_cap.setFeatures(QDockWidget.DockWidgetMovable |
                                  QDockWidget.DockWidgetFloatable |
                                  QDockWidget.DockWidgetClosable)

    # -- tools dock (right, tabified) --------------------------------------
    def _build_tools_dock(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)

        t = QLabel("HISTOGRAM")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        lay.addWidget(t)
        self.hist = QLabel()
        self.hist.setFixedHeight(56)
        self.hist.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.hist.setScaledContents(True)
        self.hist.setStyleSheet(f"background: {FIELD}; border-radius: 6px;")
        self.hist.installEventFilter(self)
        lay.addWidget(self.hist)
        self._draw_hist()

        t = QLabel("EXPORT")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        lay.addWidget(t)
        ex = QHBoxLayout()
        exg = QButtonGroup(self)
        exg.setExclusive(True)
        sz_btns = []
        for fmt in ("PNG", "TIFF", "JPEG"):
            b = QPushButton(fmt)
            b.setObjectName("quiet")
            b.setFont(F_SMALL)
            b.setCheckable(True)
            exg.addButton(b)
            b.clicked.connect(lambda _=False, f=fmt: self._mock(f"EXPORT {f}"))
            ex.addWidget(b)
            sz_btns.append(b)
        self._export_btns = exg
        lay.addLayout(ex)

        t = QLabel("PRESETS")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        lay.addWidget(t)
        pf = QHBoxLayout()
        for txt, n in (("Save", "SAVE PRESET"), ("Load", "LOAD PRESET"),
                       ("Cal", "CALIBRATE")):
            b = QPushButton(txt)
            b.setObjectName("quiet")
            b.setFont(F_SMALL)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, nn=n: self._mock(nn))
            pf.addWidget(b)
            sz_btns.append(b)
        lay.addLayout(pf)
        # uniform content-sized buttons across EXPORT + PRESETS rows;
        # compact spacing when the dock is narrow so no h-scrollbar
        fm = QFontMetrics(F_SMALL)
        widest = max(fm.horizontalAdvance(b.text()) for b in sz_btns)
        self._sz_btns = sz_btns
        self._ex_lay, self._pf_lay = ex, pf
        self._tool_w = widest
        self._tools_content = w
        self._tools_lay = lay

        t = QLabel("CAMERA")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        lay.addWidget(t)
        self.ctl_exp = SliderCtl("EXPOSURE", self._k_exp)
        self.ctl_gain = SliderCtl("GAIN", self._k_gain)
        self.ctl_wb = SliderCtl("WB TEMP", self._k_wb)
        for c in (self.ctl_exp, self.ctl_gain, self.ctl_wb):
            lay.addWidget(c)

        t = QLabel("DETECTOR")
        t.setFont(F_SMALL)
        t.setObjectName("seclbl")
        lay.addWidget(t)
        det = QHBoxLayout()
        detg = QButtonGroup(self)
        detg.setExclusive(True)
        for name in ("sCMOS", "CCD", "EMCCD", "PMT"):
            b = QPushButton(name)
            b.setObjectName("quiet")
            b.setFont(F_SMALL)
            b.setCheckable(True)
            detg.addButton(b)
            b.clicked.connect(lambda _=False, n=name: self._mock(f"DET {n}"))
            det.addWidget(b)
        self._det_btns = detg
        self._det_btn_widgets = detg.buttons()
        self._det_lay = det
        self._tool_sliders = [self.ctl_exp, self.ctl_gain, self.ctl_wb]
        lay.addLayout(det)
        lay.addStretch(1)
        self._apply_tool_sizing(400)
        w.installEventFilter(self)

        self.dock_tools = QDockWidget("Tools", self)
        self.dock_tools.setObjectName("dock_tools")
        self.dock_tools.setWidget(self._scrolled(w))
        self.dock_tools.setFeatures(QDockWidget.DockWidgetMovable |
                                    QDockWidget.DockWidgetFloatable |
                                    QDockWidget.DockWidgetClosable)

    def _apply_tool_sizing(self, width):
        narrow = width < 320
        pad = 16 if narrow else 30
        for b in self._sz_btns:
            b.setFixedWidth(self._tool_w + pad)
        for l in (self._ex_lay, self._pf_lay):
            l.setSpacing(1 if narrow else 3)
        # detector buttons: same uniform sizing as export/preset row
        fm = QFontMetrics(F_SMALL)
        dw = max(fm.horizontalAdvance(b.text())
                 for b in self._det_btn_widgets)
        dpad = max(pad - 8, 12)
        for b in self._det_btn_widgets:
            b.setFixedWidth(dw + dpad)
        self._det_lay.setSpacing(2 if narrow else 3)
        self._tools_lay.setSpacing(1 if narrow else 3)
        m = (4, 2, 4, 2) if narrow else (8, 6, 8, 6)
        self._tools_lay.setContentsMargins(*m)
        for s in self._tool_sliders:
            self._compact_slider(s, narrow)

    def _apply_spec_sizing(self, width):
        narrow = width < 300
        self._spec_lay.setSpacing(1 if narrow else 3)
        m = (4, 2, 4, 2) if narrow else (8, 6, 8, 6)
        self._spec_lay.setContentsMargins(*m)
        self._spec_extra_lay.setSpacing(1 if narrow else 3)
        for s in self._spec_sliders:
            self._compact_slider(s, narrow)

    @staticmethod
    def _compact_slider(s, narrow):
        sz = 20 if narrow else 30
        s.btn_minus.setFixedSize(sz, sz)
        s.btn_plus.setFixedSize(sz, sz)
        s.slider.setMinimumHeight(10 if narrow else 18)
        s._row.setSpacing(2 if narrow else 6)

    # ------------------------------------------------------------- state

    def _on_slide_row(self, row):
        if row < 0 or row == self.slide_idx or row >= len(self.scan_files):
            return
        self.slide_idx = row
        self.scan_i = row
        self._pend = None
        self.state["focus"] = 0.5
        self.focus_base = 0.5
        self.fine_val = 1.0
        self.zoom = 1.0
        self._load_scan()
        W, H = self._world()
        self.state["stage_x"] = W / 2
        self.state["stage_y"] = H / 2
        self._sync_knobs()
        self._update_slide_info()
        self.render()

    def _update_slide_info(self):
        if self.scan_files:
            label, path = self.scan_files[self.scan_i]
            if self.scan_img is None:
                self.slide_info.setText(
                    f"{label}\nImage of the Year winner\n"
                    f"{os.path.basename(path)}\n\n"
                    "Empty slide — press Start Scan to acquire")
            else:
                self.slide_info.setText(
                    f"{label}\nImage of the Year winner\n"
                    f"{os.path.basename(path)}")

    def _set_mag(self, m):
        self.state["mag"] = m
        self.zoom = 1.0
        for mm, b in self.obj_btns.items():
            b.setChecked(mm == m)
        for mm, b in self.sz_obj_btns.items():
            b.setChecked(mm == m)
        self._sync_knobs()
        self.render()

    def _k_light(self, v):
        self.state["light"] = v
        self.render()

    def _k_coarse(self, v):
        self.focus_base = v / 100.0
        self._apply_focus()
        self.ctl_coarse.set_pct(self.focus_base * 100.0, fire=False)
        self.ctl_fine.set_pct(self.fine_val * 100.0, fire=False)

    def _k_fine(self, v):
        self.fine_val = v / 100.0
        self._apply_focus()
        self.ctl_coarse.set_pct(self.focus_base * 100.0, fire=False)
        self.ctl_fine.set_pct(self.fine_val * 100.0, fire=False)

    def _apply_focus(self):
        self.state["focus"] = M.clamp(
            self.focus_base + (self.fine_val - 1.0) * 0.3, 0, 1)
        self.render()

    def _k_x(self, v):
        W, _H = self._world()
        x = W / 2 + v if self.stage_origin == "center" else v
        self.state["stage_x"] = M.clamp(x, 0.0, W)
        self.render()

    def _k_y(self, v):
        _W, H = self._world()
        s = -1.0 if self.invert_y else 1.0
        if self.stage_origin == "center":
            y = H / 2 + s * v
        else:
            y = H / 2 + s * (v - H / 2)
        self.state["stage_y"] = M.clamp(y, 0.0, H)
        self.render()

    def _toggle_origin(self):
        self.stage_origin = ("topleft" if self.stage_origin == "center"
                             else "center")
        self._sync_knobs()
        self.render()

    def _toggle_invert_y(self):
        self.invert_y = not self.invert_y
        self._sync_knobs()
        self.render()

    def _sync_knobs(self):
        st = self.state
        W, H = self._world()
        self.focus_base = st["focus"]
        self.fine_val = 1.0
        self.ctl_light.set_pct(st["light"], fire=False)
        self.ctl_coarse.set_pct(self.focus_base * 100.0, fire=False)
        self.ctl_fine.set_pct(self.fine_val * 100.0, fire=False)
        self._sync_stage_pair(self.ctl_x, self.ctl_y)
        self._sync_stage_pair(self.sz_x, self.sz_y)
        self._sync_zoom_labels()
        self._sync_axis_btns()

    def _sync_stage_pair(self, cx, cy):
        st = self.state
        W, H = self._world()
        s = -1.0 if self.invert_y else 1.0
        if self.stage_origin == "center":
            cx.set_signed(True)
            cy.set_signed(True)
            cx.set_range(W, vmin=-W / 2)
            cy.set_range(H, vmin=-H / 2)
            cx.set_pct(st["stage_x"] - W / 2, fire=False)
            cy.set_pct(s * (st["stage_y"] - H / 2), fire=False)
        else:
            cx.set_signed(False)
            cy.set_signed(False)
            cx.set_range(W, vmin=0)
            cy.set_range(H, vmin=0)
            cx.set_pct(st["stage_x"], fire=False)
            cy.set_pct(H / 2 + s * (st["stage_y"] - H / 2), fire=False)

    def _sync_stage(self):
        self._sync_stage_pair(self.ctl_x, self.ctl_y)
        self._sync_stage_pair(self.sz_x, self.sz_y)
        self._sync_zoom_labels()
        self._sync_axis_btns()

    def _sync_zoom_labels(self):
        self.sz_zlbl.setText(f"{self.zoom:.2f}x")

    def _sync_axis_btns(self):
        """Keep all origin / Y-axis toggle buttons in sync (both panels)."""
        active = self.stage_origin == "topleft"
        inv = self.invert_y
        p = self._palette
        on = f"color: {p['ACCENT']}; font-weight: 700;"
        off = ""
        self.origin_btn.setText("0,0 AT TOP LEFT" if active
                                else "0,0 AT CENTER")
        self.origin_btn.setStyleSheet(on if active else off)
        self.invert_y_btn.setText("Y AXIS: INVERTED" if inv
                                  else "Y AXIS: NORMAL")
        self.invert_y_btn.setStyleSheet(on if inv else off)
        self.sz_origin_btn.setText("0,0 TOP LEFT" if active
                                   else "0,0 CENTER")
        self.sz_origin_btn.setStyleSheet(on if active else off)
        self.sz_iy_btn.setText("Y INVERTED" if inv else "Y AXIS")
        self.sz_iy_btn.setStyleSheet(on if inv else off)

    def _zoom_by(self, f):
        self.zoom = M.clamp(self.zoom * f, 0.4, 10.0)
        self._sync_stage()
        self.render()

    def _zoom_reset(self):
        self.zoom = 1.0
        self._sync_stage()
        self.render()

    def _set_img_mode(self, m):
        self.state["img_mode"] = m
        for mm, b in self.mode_btns.items():
            b.setChecked(mm == m)
        self.render()

    # toggles that drive the real render pipeline / viewport overlays
    FX_NAMES = {"PEAKING", "GRID", "SCALIBAR", "CROSSHAIR", "DARKFIELD",
                "FLUORESCENCE", "PHASE RING", "COLOR ADJ", "EDGE ENH",
                "FIND SPECIMEN"}

    def _mock(self, name):
        sender = self.sender()
        btn = sender if isinstance(sender, QPushButton) else None

        # ---- one-shot actions --------------------------------------
        if name == "AUTO EXP":
            self._auto_exp()
        elif name == "AUTOFOCUS":
            self._autofocus()
        elif name == "Z-STACK":
            self._zstack()
        elif name == "STITCH":
            self._toggle_scan()
        elif name == "RAW EXPORT":
            self._do_export(raw=True)
        elif name == "SAVE PRESET":
            self._preset_save()
        elif name == "LOAD PRESET":
            self._preset_load()
        elif name == "CALIBRATE":
            self.statusBar().showMessage(
                "Calibration verified — scale bar nominal (mock)")
        elif name.startswith("EXPORT "):
            self._do_export(fmt=name[7:])
            return
        elif name.startswith("DET "):
            self.state["detector"] = name[4:]
            self.render()
            return
        elif name in self.FX_NAMES:
            fx = set(self.state.get("fx") or ())
            if name in fx:
                fx.discard(name)
                if btn:
                    btn.setChecked(False)
                if name == "FIND SPECIMEN":
                    self._spots = []
            else:
                fx.add(name)
                if btn:
                    btn.setChecked(True)
                if name == "FIND SPECIMEN":
                    self._find_specimen()
            self.state["fx"] = frozenset(fx)
            self.render()
            return
        else:
            # remaining mock toggles
            if name in self.mocks:
                self.mocks.discard(name)
                if btn:
                    btn.setChecked(False)
            else:
                self.mocks.add(name)
                if btn:
                    btn.setChecked(True)
            self.render()
            return
        # one-shots shouldn't stay lit
        if btn is not None:
            btn.setChecked(False)
        self.render()

    # ---- real implementations ---------------------------------------

    def _auto_exp(self):
        if self.scan_img is None:
            self.statusBar().showMessage("No slide loaded")
            return
        t = self.scan_img.copy()
        t.thumbnail((320, 320), Image.LANCZOS)
        mean = ImageStat.Stat(t.convert("L")).mean[0] / 255.0
        new = M.clamp(self.state["light"] * 0.45 / max(mean, 0.05),
                      0, 200)
        self.state["light"] = new
        self.ctl_light.set_pct(new, fire=False)
        self.render()
        self.statusBar().showMessage(f"AUTO EXP — light {new:.0f}%")

    def _autofocus(self):
        if self.scan_img is None:
            self.statusBar().showMessage("No slide loaded")
            return
        base = self.scan_img.copy()
        base.thumbnail((480, 480), Image.LANCZOS)
        gray = base.convert("L")
        best, best_score = self.focus_base, -1.0
        for k in range(11):
            f = k / 10.0
            db = abs(f - 0.5) * 2.0
            im = (gray.filter(ImageFilter.GaussianBlur(db * 9.0))
                  if db > 0.03 else gray)
            score = ImageStat.Stat(
                im.filter(ImageFilter.FIND_EDGES)).mean[0]
            if score > best_score:
                best, best_score = f, score
        self.focus_base = best
        self.fine_val = 1.0
        self.state["focus"] = best
        self._sync_knobs()
        self.render()
        self.statusBar().showMessage(f"AUTOFOCUS — focus {best:.1f}")

    def _zstack(self):
        if self.scan_img is None:
            self.statusBar().showMessage("No slide loaded")
            return
        first = len(self.captures)
        for f in (0.15, 0.35, 0.55, 0.75, 0.9):
            st = dict(self.state)
            st["focus"] = f
            self.captures.append(
                (f"Z-Stack · focus {f:.2f}", st, ("scan", self.scan_img)))
        if (self.cap_list.count() == 1 and
                "No captures" in self.cap_list.item(0).text()):
            self.cap_list.clear()
        for i in range(first, len(self.captures)):
            if self.cap_list.count() <= i:
                self.cap_list.addItem(self.captures[i][0])
        self.cap_list.scrollToBottom()
        self.statusBar().showMessage("Z-STACK — 5 focal planes captured")

    def _find_specimen(self):
        """Grid-cell bright-blob detection -> viewport bounding boxes."""
        self._spots = []
        if self.scan_img is None:
            return
        t = self.scan_img.copy()
        t.thumbnail((480, 320), Image.LANCZOS)
        g = t.convert("L")
        stat = ImageStat.Stat(g)
        mean, std = stat.mean[0], stat.stddev[0]
        px = g.load()
        gw, gh = g.size
        cols, rows = 8, 5
        thr = mean + 0.8 * std
        cells = []
        for r in range(rows):
            for c in range(cols):
                x0, x1 = c * gw // cols, (c + 1) * gw // cols
                y0, y1 = r * gh // rows, (r + 1) * gh // rows
                tot = n = 0
                for y in range(y0, y1, 3):
                    for x in range(x0, x1, 3):
                        tot += px[x, y]
                        n += 1
                if n and tot / n > thr:
                    cells.append((c / cols, r / rows,
                                  (c + 1) / cols, (r + 1) / rows))
        # merge into clusters of adjacent bright cells (simple dilation)
        self._spots = cells[:24]
        self.statusBar().showMessage(
            f"FIND SPECIMEN — {len(self._spots)} regions")

    def _do_export(self, fmt=None, raw=False):
        if self.scan_img is None:
            self.statusBar().showMessage("No slide loaded")
            return
        if fmt is None:
            btn = self._export_btns.checkedButton()
            fmt = btn.text() if btn else "PNG"
        ext = {"PNG": "png", "TIFF": "tif", "JPEG": "jpg"}.get(fmt, "png")
        path, _ = QFileDialog.getSaveFileName(
            self, "Export image", f"capture.{ext}",
            "PNG (*.png);;TIFF (*.tif);;JPEG (*.jpg)")
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += "." + ext
        try:
            if raw:
                img = self.scan_img.copy()
                if ext == "jpg":
                    img = img.convert("RGB")
                img.save(path)
            else:
                vw = max(self.view.viewport().width(), 64) * 2
                vh = max(self.view.viewport().height(), 64) * 2
                qimg = render_scan_frame(self.scan_img, self.state,
                                         self.zoom, vw, vh)
                qimg.save(path)
            self.statusBar().showMessage(f"Exported {os.path.basename(path)}")
        except Exception as e:
            self.statusBar().showMessage(f"Export failed: {e}")

    def _preset_save(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save preset", "preset.json", "JSON (*.json)")
        if not path:
            return
        st = self.state
        keys = ("mag", "focus", "light", "lamp", "img_mode", "stage_x",
                "stage_y", "detector", "bin", "zdrive", "ctemp", "exp",
                "gain", "wb", "field", "cond")
        data = {k: st[k] for k in keys if k in st}
        data["fx"] = sorted(st.get("fx") or ())
        data["zoom"] = self.zoom
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1)
            self.statusBar().showMessage(
                f"Preset saved — {os.path.basename(path)}")
        except Exception as e:
            self.statusBar().showMessage(f"Preset save failed: {e}")

    def _preset_load(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load preset", "", "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except Exception as e:
            self.statusBar().showMessage(f"Preset load failed: {e}")
            return
        for k in ("mag", "focus", "light", "lamp", "img_mode", "stage_x",
                  "stage_y", "detector", "bin", "zdrive", "ctemp", "exp",
                  "gain", "wb", "field", "cond"):
            if k in d:
                self.state[k] = d[k]
        if "fx" in d:
            self.state["fx"] = frozenset(d["fx"])
        if "zoom" in d:
            self.zoom = float(d["zoom"])
        self._restore_preset_ui()
        self._sync_knobs()
        self._sync_stage()
        self.render()
        self.statusBar().showMessage(
            f"Preset loaded — {os.path.basename(path)}")

    def _restore_preset_ui(self):
        """Sync toggle buttons/sliders to restored state."""
        fx = self.state.get("fx") or ()
        for name, b in self._mock_btns.items():
            if name in self.FX_NAMES:
                b.setChecked(name in fx)
        det = self.state.get("detector", "sCMOS")
        for b in self._det_btns.buttons():
            b.setChecked(b.text() == det)
        for k, ctl in (("exp", self.ctl_exp), ("gain", self.ctl_gain),
                       ("wb", self.ctl_wb), ("field", self.ctl_field),
                       ("cond", self.ctl_cond), ("zdrive", self.ctl_z),
                       ("ctemp", self.ctl_temp)):
            if k in self.state:
                ctl.set_pct(self.state[k], fire=False)
        if "bin" in self.state:
            self.ctl_bin.set_pct(
                20.0 if self.state["bin"] == 1 else
                50.0 if self.state["bin"] == 2 else 80.0, fire=False)
        if "img_mode" in self.state and hasattr(self, "mode_btns"):
            for m, b in self.mode_btns.items():
                b.setChecked(m == self.state["img_mode"])
        self._sync_axis_btns()

    def _k_field(self, v):
        self.state["field"] = v
        self.render()

    def _k_cond(self, v):
        self.state["cond"] = v
        self.render()

    def _k_temp(self, v):
        self.state["ctemp"] = v
        self.render()

    def _k_z(self, v):
        self.state["zdrive"] = v
        self.render()

    def _k_bin(self, v):
        self.state["bin"] = 1 if v < 34 else 2 if v < 67 else 4
        self.render()

    def _k_exp(self, v):
        self.state["exp"] = v
        self.render()

    def _k_gain(self, v):
        self.state["gain"] = v
        self.render()

    def _k_wb(self, v):
        self.state["wb"] = v
        self.render()

    def eventFilter(self, obj, ev):
        if (obj is getattr(self, "hist", None)
                and ev.type() == ev.Type.Resize):
            self._draw_hist()
        elif (obj is getattr(self, "_tools_content", None)
              and ev.type() == ev.Type.Resize):
            self._apply_tool_sizing(obj.width())
        elif (obj is getattr(self, "_spec_content", None)
              and ev.type() == ev.Type.Resize):
            self._apply_spec_sizing(obj.width())
        return super().eventFilter(obj, ev)

    def _draw_hist(self):
        pm = QPixmap(max(self.hist.width(), 60), self.hist.height())
        pm.fill(QColor(FIELD))
        p = QPainter(pm)
        rng = random.Random(7)
        h = pm.height()
        for i in range(24):
            bh = rng.randint(4, h - 6)
            x0 = 4 + i * (pm.width() - 8) / 24
            x1 = 4 + (i + 1) * (pm.width() - 8) / 24 - 2
            p.fillRect(int(x0), h - bh, int(x1 - x0), bh - 2,
                       QColor("#2f6a58"))
        p.end()
        self.hist.setPixmap(pm)

    def _set_ui(self, mode):
        self.ui_mode = mode
        pro = mode == "pro"
        self.btn_simple.setChecked(not pro)
        self.btn_pro.setChecked(pro)
        self.left_extra.setVisible(pro)
        self.simple_zoom.setVisible(not pro)
        self.simple_bar_w.setVisible(not pro)
        self.console_w.setVisible(pro)
        self.dock_cap.setVisible(pro)
        self.dock_tools.setVisible(pro)
        if not pro and self._gallery_wanted:
            self.dock_gallery.show()
        elif pro:
            self.dock_gallery.hide()
        self.render()

    def _gallery_close(self):
        self._gallery_wanted = False
        self.dock_gallery.hide()

    def _open_simple_captures(self):
        self.gallery.reload()
        self._gallery_wanted = True
        self.dock_gallery.show()
        self.dock_gallery.raise_()

    # -------------------------------------------------- scan animation

    def _reset_scan_btns(self):
        self.btn_scan_simple.setText("▶  Start Scan")
        self.btn_scan_simple.setObjectName("primary")
        self.btn_scan_simple.style().unpolish(self.btn_scan_simple)
        self.btn_scan_simple.style().polish(self.btn_scan_simple)
        self.scan_btn.setText("▶  AUTO SCAN")
        self.scan_btn.setObjectName("quiet")
        self.scan_btn.style().unpolish(self.scan_btn)
        self.scan_btn.style().polish(self.scan_btn)

    def _cancel_mock_scan(self):
        self._scan_fx = -1
        self.view.update()
        self._reset_scan_btns()
        self.statusBar().showMessage("Scan cancelled")

    def _simple_scan(self):
        if self._scan_fx >= 0:
            self._cancel_mock_scan()
            return
        self._acquire_slide()
        self._scan_fx = 0.0
        self._scan_pct = 0
        self.btn_scan_simple.setText("■  Stop Scan")
        self.btn_scan_simple.setObjectName("stop")
        self.btn_scan_simple.style().unpolish(self.btn_scan_simple)
        self.btn_scan_simple.style().polish(self.btn_scan_simple)
        QTimer.singleShot(50, self._scan_anim_tick)

    def _scan_anim_tick(self):
        if self._scan_fx < 0:
            return
        self._scan_fx += 0.025
        if self._scan_fx >= 1.0:
            self._scan_fx = -1
            self.view.update()
            self._reset_scan_btns()
            self._finish_mock_scan()
            return
        self._scan_pct = int(self._scan_fx * 100)
        self.view.update()
        self.statusBar().showMessage(
            f"Scanning slide… {self._scan_pct}%   (mock scan)")
        QTimer.singleShot(50, self._scan_anim_tick)

    def _acquire_slide(self):
        """Load the selected scan and center the stage on it."""
        if self.scan_img is not None or not self.scan_files:
            return
        self._load_scan()
        W, H = self._world()
        self.state["stage_x"] = W / 2
        self.state["stage_y"] = H / 2
        self._sync_knobs()
        self._update_slide_info()
        self.render()

    def _finish_mock_scan(self):
        """Mock scan done — report the acquired slide."""
        name = (self.scan_files[self.scan_i][0]
                if self.scan_files else "slide")
        self.statusBar().showMessage(f"Scan complete — {name}")

    def _style_lamp_btn(self):
        p = self._palette
        on = self.state["lamp"]
        bg = p["LAMPON"] if on else p["BTN"]
        fg = p["AMBER"] if on else p["DIM"]
        edge = p["LAMPEDGE"] if on else "transparent"
        self.lamp_btn.setStyleSheet(
            f"QPushButton {{ background: {bg}; color: {fg};"
            f" border: 1px solid {edge}; border-radius: 7px;"
            f" padding: 6px 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {p['ACCENT_HOVER']};"
            f" color: white; }}")

    def _toggle_theme(self):
        self._apply_theme("light" if self._palette is DARK else "dark")

    def _apply_theme(self, name):
        self._palette = PALETTES[name]
        self.setStyleSheet(qss(self._palette))
        self.theme_btn.setText("Dark" if name == "light" else "Light")
        self._style_lamp_btn()

    def _toggle_lamp(self):
        self.state["lamp"] = not self.state["lamp"]
        self.lamp_btn.setChecked(self.state["lamp"])
        self.lamp_btn.setText(("◐  LAMP: ON") if self.state["lamp"]
                              else ("◑  LAMP: OFF"))
        self._style_lamp_btn()
        self.render()

    def _center(self):
        W, H = self._world()
        self.state["stage_x"] = W / 2
        self.state["stage_y"] = H / 2
        self._sync_stage()
        self.render()

    # ------------------------------------------------------------- scan

    def _toggle_scan(self):
        # AUTO SCAN: multi-position mosaic tour — the stage glides across
        # a grid of positions and "stitches" each tile
        if getattr(self, "_mosaic", None):
            self._mosaic = None
            self._scan_fx = -1
            self._reset_scan_btns()
            self._center()
            self.render()
            self.statusBar().showMessage("Mosaic scan cancelled")
            return
        self._acquire_slide()
        positions = self._mosaic_positions()
        self._mosaic = {"pos": positions, "i": 0, "phase": "move",
                        "t": 0.0, "sx": self.state["stage_x"],
                        "sy": self.state["stage_y"]}
        self._scan_fx = 0.0
        self.scan_btn.setText("■  STOP")
        self.scan_btn.setObjectName("stop")
        self.scan_btn.style().unpolish(self.scan_btn)
        self.scan_btn.style().polish(self.scan_btn)
        QTimer.singleShot(60, self._mosaic_tick)

    def _mosaic_positions(self):
        """3x2 snake-ordered stage positions covering the slide."""
        W, H = self._world()
        cols, rows = 3, 2
        xs = [(i + 0.5) * W / cols for i in range(cols)]
        ys = [(j + 0.5) * H / rows for j in range(rows)]
        positions = []
        for j, y in enumerate(ys):
            row = [(x, y) for x in xs]
            if j % 2 == 1:
                row.reverse()
            positions.extend(row)
        return positions

    def _goto_position(self, i):
        """Circular S1-S6 buttons: jump the stage to mosaic position i."""
        pos = self._mosaic_positions()
        if not (0 <= i < len(pos)):
            return
        self._acquire_slide()
        self._scan_fx = -1
        self._mosaic = None
        self.state["stage_x"], self.state["stage_y"] = pos[i]
        self._sync_stage()
        self.render()
        self.statusBar().showMessage(
            f"Stage moved to position S{i + 1}")

    def _mosaic_tick(self):
        m = getattr(self, "_mosaic", None)
        if m is None:
            return
        positions = m["pos"]
        n = len(positions)
        i = m["i"]
        if i >= n:
            self._mosaic = None
            self._scan_fx = -1
            self._reset_scan_btns()
            self._center()
            self.render()
            self.statusBar().showMessage(
                f"Mosaic scan complete — {n} positions stitched")
            return
        tx, ty = positions[i]
        if m["phase"] == "move":
            m["t"] += 1.0 / 8.0
            t = min(m["t"], 1.0)
            e = t * t * (3 - 2 * t)      # smoothstep
            self.state["stage_x"] = m["sx"] + (tx - m["sx"]) * e
            self.state["stage_y"] = m["sy"] + (ty - m["sy"]) * e
            if t >= 1.0:
                m["phase"] = "dwell"
                m["t"] = 0.0
        else:  # dwell — "acquiring" this tile
            m["t"] += 1.0 / 8.0
            if m["t"] >= 1.0:
                m["i"] += 1
                m["phase"] = "move"
                m["t"] = 0.0
                m["sx"], m["sy"] = tx, ty
        # tile reveal accumulates across the tour: completed positions
        # stay revealed while the stage moves to the next one
        self._scan_fx = min(
            (m["i"] + (m["t"] if m["phase"] == "dwell" else 0.0)) / n,
            0.999)
        m["tick"] = m.get("tick", 0) + 1
        self._sync_stage()
        self.render()
        self.statusBar().showMessage(
            f"Mosaic scan — position {min(i + 1, n)}/{n}   "
            f"({'moving' if m['phase'] == 'move' else 'acquiring'})")
        self.view.update()
        QTimer.singleShot(60, self._mosaic_tick)

    # ------------------------------------------------------------- capture

    def _capture(self):
        if self.scan_img is None:
            self.statusBar().showMessage(
                "No slide loaded — run a scan first")
            return
        st = dict(self.state)
        label = (f"{self.scan_files[self.scan_i][0]} · "
                 f"{self.state['mag']}x · #{len(self.captures) + 1}")
        self.captures.append((label, st, ("scan", self.scan_img)))
        if len(self.captures) == 1:
            self.cap_list.clear()
        self.cap_list.addItem(label)
        self.cap_list.scrollToBottom()
        self.cap_list.setCurrentRow(self.cap_list.count() - 1)

    def _open_capture(self):
        row = self.cap_list.currentRow()
        if row < 0 or row >= len(self.captures):
            return
        label, st, payload = self.captures[row]
        self.viewer.show_capture(label, st, payload)
        self.dock_view.show()
        self.dock_view.raise_()

    def _clear_captures(self):
        self.captures.clear()
        self.cap_list.clear()
        self.cap_list.addItem("  No captures yet — press Capture Image")

    # ------------------------------------------------------------- render

    def render(self):
        st = self.state
        if self.scan_img is not None:
            vw = max(self.view.viewport().width(), 64)
            vh = max(self.view.viewport().height(), 64)
            qimg = render_scan_frame(self.scan_img, st, self.zoom, vw, vh)
            fov_txt = ("Full frame" if st["mag"] == 4 and self.zoom <= 1.0
                       else f"{M.SCAN_FOV[st['mag']] * 100:.0f}% of frame")
        else:
            vw = max(self.view.viewport().width(), 64)
            vh = max(self.view.viewport().height(), 64)
            qimg = QImage(vw, vh, QImage.Format_RGB32)
            qimg.fill(QColor(VIEW_BG))
            fov_txt = ""
        self.view.set_frame(qimg)
        self.mini.update()
        ztxt = f"  ·  {self.zoom:.1f}x dig" if self.zoom != 1.0 else ""
        self.mag_label.setText(f"{st['mag']}x  ·  {fov_txt}{ztxt}")
        Wd, Hd = self._world()
        sy_sign = -1.0 if self.invert_y else 1.0
        if self.stage_origin == "center":
            sx = st["stage_x"] - Wd / 2
            sy = sy_sign * (st["stage_y"] - Hd / 2)
            pos = f"X {sx:+.0f}  Y {sy:+.0f}"
        else:
            pos = (f"X {st['stage_x']:.0f}  "
                   f"Y {Hd / 2 + sy_sign * (st['stage_y'] - Hd / 2):.0f}")
        self.state_lbl.setText(
            f"{st.get('img_mode', 'bf').upper()} · "
            f"Light {st['light']:.0f}% · {pos}")
        self.stage_lbl.setText(pos)
        slide_name = (self.scan_files[self.scan_i][0]
                      if self.scan_files else "—")
        msg = (f"Objective {st['mag']}x   |   Focus "
               f"{st['focus'] * 100:.0f}%   |   Light {st['light']:.0f}%   "
               f"|   Lamp {'ON' if st['lamp'] else 'OFF'}   |   Mode: "
               f"{st.get('img_mode', 'bf').upper()}   |   Slide: "
               f"{slide_name}   |   "
               + ("SCANNING…" if self.scanning or self._scan_fx >= 0 else
                  ("No slide loaded — press a scan button to acquire"
                   if self.scan_img is None else
                   "Drag slide map or viewport to move stage · "
                   "Scroll to zoom")))
        if self.mocks:
            msg += "   |   " + ", ".join(sorted(self.mocks))
        self.statusBar().showMessage(msg)


def _msg_handler(mode, _ctx, msg):
    # Qt's ICC parser complains about description tags in embedded
    # profiles; the images render fine, so drop that one warning.
    if "fromIccProfile" in msg:
        return
    sys.stderr.write(msg + "\n")


def main():
    qInstallMessageHandler(_msg_handler)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    ScopeApp().show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
