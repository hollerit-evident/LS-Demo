"""LS-Demo: a virtual light microscope simulator.

Pure stdlib (tkinter). Procedurally generated mock slides, objective turret,
coarse/fine focus, illumination, motorized stage, slide map, auto-scan and a
zoomable capture viewer.
"""

import math
import os
import random
import tempfile
import tkinter as tk
from tkinter import font as tkfont

import customtkinter as ctk

try:
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageTk
    Image.MAX_IMAGE_PIXELS = None  # local trusted scans can be huge
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

# ---------------------------------------------------------------- utilities

def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def hx(c):
    return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))


def hxout(t):
    return "#%02x%02x%02x" % tuple(clamp(int(v), 0, 255) for v in t)


def mul(c, f):
    r, g, b = hx(c)
    return hxout((r * f, g * f, b * f))


def graymix(c, t):
    """Desaturate color c toward gray by factor t (0..1)."""
    r, g, b = hx(c)
    y = 0.299 * r + 0.587 * g + 0.114 * b
    return hxout((r + (y - r) * t, g + (y - g) * t, b + (y - b) * t))


# ---------------------------------------------------------------- specimen

WORLD_W, WORLD_H = 16000.0, 10000.0
FOV = {4: 6000.0, 10: 2400.0, 40: 600.0, 100: 240.0}
# image scans: fraction of image width shown per objective.
# 4x uses 0.85 (not 1.0) so the stage can still pan horizontally —
# at 1.0 the full width is visible and X movement clamps to center.
SCAN_FOV = {4: 0.85, 10: 0.5, 40: 0.18, 100: 0.07}
SCAN_UM_PER_PX = 0.5  # nominal scale for the scale bar
OBJECTIVES = (4, 10, 40, 100)
SCALE_STEPS = (10, 20, 50, 100, 200, 500, 1000, 2000)


def _blob(rng, n, rmin, rmax):
    pts = []
    for _ in range(n):
        a = rng.uniform(0, math.tau)
        rr = rng.uniform(rmin, rmax)
        pts.append((math.cos(a) * rr, math.sin(a) * rr))
    return pts


def _strand(rng, x, y, length, segs=8, wobble=60.0):
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append((x + length * t, y + rng.uniform(-wobble, wobble) * math.sin(t * math.pi)))
    return pts


def _grain(rng, n, c="#6a6a72"):
    """Subtle background particulates for specimen-film texture."""
    return [dict(x=rng.uniform(0, WORLD_W), y=rng.uniform(0, WORLD_H),
                 z=rng.uniform(0, 1), kind="coccus",
                 r=rng.uniform(0.7, 1.8), c=c) for _ in range(n)]


def gen_slides():
    """Return list of (name, stain, description, shapes, background)."""
    slides = []

    # --- 1. Blood smear -------------------------------------------------
    rng = random.Random(11)
    sh = []
    for _ in range(8000):
        sh.append(dict(x=rng.uniform(0, WORLD_W), y=rng.uniform(0, WORLD_H),
                       z=rng.betavariate(2, 2), kind="rbc", r=rng.uniform(3.5, 5.2),
                       c=rng.choice(("#d98a94", "#cf7f8a", "#e09aa4",
                                     "#c87a86", "#e8a4ac"))))
    for _ in range(60):
        sh.append(dict(x=rng.uniform(0, WORLD_W), y=rng.uniform(0, WORLD_H),
                       z=rng.uniform(0.3, 0.9), kind="wbc", r=rng.uniform(6.5, 8.5),
                       c="#eef2f8"))
    for _ in range(1500):
        sh.append(dict(x=rng.uniform(0, WORLD_W), y=rng.uniform(0, WORLD_H),
                       z=rng.uniform(0, 1), kind="plt", r=rng.uniform(0.8, 1.6),
                       c="#8a5aa8"))
    sh += _grain(rng, 500, "#7a4a4e")
    slides.append(("Blood Smear", "Wright's stain",
                   "Erythrocytes (RBCs), leukocytes (WBCs) and platelets.",
                   sh, "#6a2028"))

    # --- 2. Elodea leaf --------------------------------------------------
    rng = random.Random(23)
    sh = []
    cell_w, cell_h = 260.0, 190.0
    cols = int(WORLD_W / cell_w)
    rows = int(WORLD_H / cell_h)
    for iy in range(rows + 1):
        for ix in range(cols + 1):
            if rng.random() < 0.1:
                continue
            x = ix * cell_w + rng.uniform(-8, 8)
            y = iy * cell_h + rng.uniform(-6, 6)
            sh.append(dict(x=x, y=y, z=clamp(rng.gauss(0.5, 0.08), 0, 1),
                           kind="plant", rx=cell_w * rng.uniform(0.44, 0.5),
                           ry=cell_h * rng.uniform(0.44, 0.5), c="#7fae5a"))
    sh += _grain(rng, 300, "#3a5a30")
    slides.append(("Elodea Leaf", "Unstained, live",
                   "Plant cells with cell walls, chloroplasts and a large vacuole.",
                   sh, "#1c4a30"))

    # --- 3. Onion epidermis ----------------------------------------------
    rng = random.Random(37)
    sh = []
    for iy in range(24):
        for ix in range(46):
            if rng.random() < 0.06:
                continue
            x = ix * 360.0 + rng.uniform(-20, 20)
            y = iy * 430.0 + rng.uniform(-20, 20)
            sh.append(dict(x=x, y=y, z=clamp(rng.gauss(0.5, 0.06), 0, 1),
                           kind="onion", rx=rng.uniform(150, 185),
                           ry=rng.uniform(195, 230), c="#d8cfe8"))
    sh += _grain(rng, 300, "#4a4470")
    slides.append(("Onion Epidermis", "Iodine",
                   "Large brick-like plant epidermal cells.",
                   sh, "#383060"))

    # --- 4. Pond water ----------------------------------------------------
    rng = random.Random(51)
    sh = []
    for _ in range(400):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        sh.append(dict(x=x, y=y, z=rng.uniform(0.1, 0.9), kind="debris",
                       r=15.0, pts=_blob(rng, 7, 8, 22), c="#9aa4a8"))
    for _ in range(160):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        ln = rng.uniform(400, 900)
        sh.append(dict(x=x, y=y, z=rng.uniform(0.2, 0.8), kind="algae",
                       pts=_strand(rng, x - ln / 2, y, ln), c="#4a8a3a"))
    for _ in range(50):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        sh.append(dict(x=x, y=y, z=rng.uniform(0.4, 0.8), kind="para",
                       rx=rng.uniform(140, 230), ry=rng.uniform(45, 75),
                       a=rng.uniform(0, math.pi), c="#d8ece2"))
    for _ in range(35):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        sh.append(dict(x=x, y=y, z=rng.uniform(0.3, 0.8), kind="amoeba",
                       r=70.0, pts=_blob(rng, 14, 30, 75), c="#c8dcc8"))
    for _ in range(35):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        sh.append(dict(x=x, y=y, z=rng.uniform(0.4, 0.8), kind="euglena",
                       rx=rng.uniform(90, 150), ry=rng.uniform(28, 48),
                       a=rng.uniform(0, math.pi), c="#8ac878"))
    for _ in range(500):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        a = rng.uniform(0, math.pi)
        ln = rng.uniform(4, 9)
        sh.append(dict(x=x, y=y, z=rng.uniform(0, 1), kind="bact",
                       x2=x + math.cos(a) * ln, y2=y + math.sin(a) * ln,
                       r=rng.uniform(1.2, 1.8),
                       c=rng.choice(("#5a9a4a", "#6aa84a", "#4a8a6a"))))
    sh += _grain(rng, 400, "#3a5a40")
    slides.append(("Pond Water", "Unstained, live",
                   "Protozoa (Paramecium, Amoeba, Euglena), algae and debris.",
                   sh, "#1c4a34"))

    # --- 5. Gram stain ----------------------------------------------------
    rng = random.Random(67)
    sh = []
    # microcolonies: clusters of rods around random centers
    centers = [(rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H))
               for _ in range(70)]
    for cx, cy in centers:
        n = rng.randint(25, 55)
        for _ in range(n):
            x = clamp(cx + rng.gauss(0, 110), 0, WORLD_W)
            y = clamp(cy + rng.gauss(0, 110), 0, WORLD_H)
            a = rng.uniform(0, math.pi)
            ln = rng.uniform(9, 18)
            sh.append(dict(x=x, y=y, z=rng.uniform(0, 1), kind="bact",
                           x2=x + math.cos(a) * ln, y2=y + math.sin(a) * ln,
                           r=rng.uniform(2.2, 3.4),
                           c=rng.choice(("#8e6bbf", "#7a5aa8", "#a080c8",
                                         "#9a76c0"))))
    # scattered background flora — purple rods + pink Gram-negative cocci
    for _ in range(900):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        a = rng.uniform(0, math.pi)
        ln = rng.uniform(9, 18)
        sh.append(dict(x=x, y=y, z=rng.uniform(0, 1), kind="bact",
                       x2=x + math.cos(a) * ln, y2=y + math.sin(a) * ln,
                       r=rng.uniform(2.2, 3.4),
                       c=rng.choice(("#8e6bbf", "#a080c8"))))
    for _ in range(600):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        sh.append(dict(x=x, y=y, z=rng.uniform(0, 1), kind="coccus",
                       r=rng.uniform(2.0, 3.2),
                       c=rng.choice(("#c08090", "#b07080", "#8e6bbf"))))
    sh += _grain(rng, 400, "#4a3a60")
    slides.append(("Gram Stain", "Crystal violet / safranin",
                   "Bacterial rods and cocci — purple = Gram-positive, pink = Gram-negative.",
                   sh, "#3a2a55"))

    # --- 6. H&E histology -------------------------------------------------
    rng = random.Random(83)
    sh = []
    for _ in range(170):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        r = rng.uniform(160, 340)
        sh.append(dict(x=x, y=y, z=clamp(rng.gauss(0.5, 0.12), 0, 1),
                       kind="tissue", pts=_blob(rng, 13, r * 0.5, r),
                       nuc=r * rng.uniform(0.25, 0.4),
                       c=rng.choice(("#e8b8c0", "#d8a8b8", "#c898b0",
                                     "#e0c0b8", "#d0a8a0"))))
    for _ in range(110):
        x, y = rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H)
        sh.append(dict(x=x, y=y, z=rng.uniform(0, 1), kind="fiber",
                       x2=x + rng.uniform(-500, 500), y2=y + rng.uniform(-500, 500),
                       x3=x + rng.uniform(-260, 260), y3=y + rng.uniform(-260, 260),
                       w=rng.uniform(6, 14), c="#e0a0a8"))
    for _ in range(260):
        sh.append(dict(x=rng.uniform(0, WORLD_W), y=rng.uniform(0, WORLD_H),
                       z=rng.uniform(0.6, 1), kind="nucdot",
                       r=rng.uniform(6, 14), c="#6a3a5a"))
    sh += _grain(rng, 300, "#5a3040")
    slides.append(("Tissue Section", "Hematoxylin & Eosin",
                   "Eukaryotic cells with basophilic nuclei in eosin-stained cytoplasm.",
                   sh, "#4a2038"))

    # center every slide on a region of interest
    for _, _, _, sh, _bg in slides:
        cx = sum(s["x"] for s in sh) / len(sh)
        cy = sum(s["y"] for s in sh) / len(sh)
        dx, dy = WORLD_W / 2 - cx, WORLD_H / 2 - cy
        dx, dy = clamp(dx, -3000, 3000), clamp(dy, -2000, 2000)
        for s in sh:
            s["x"] += dx
            s["y"] += dy
            for k in ("x2", "x3"):
                if k in s:
                    s[k] += dx
            for k in ("y2", "y3"):
                if k in s:
                    s[k] += dy
            # only algae strands store absolute point lists;
            # blob/debris/tissue 'pts' are offsets relative to x,y
            if s["kind"] == "algae":
                s["pts"] = [(px + dx, py + dy) for px, py in s["pts"]]
    return slides


# ---------------------------------------------------------------- scans

def find_scans():
    """Locate Image of the Year files under the repo directory."""
    if not HAVE_PIL:
        return []
    base = os.path.dirname(os.path.abspath(__file__))
    folder = None
    for root, dirs, _files in os.walk(base):
        for d in dirs:
            if d.lower() == "image-of-the-year":
                folder = os.path.join(root, d)
                break
        if folder:
            break
    if not folder or not os.path.isdir(folder):
        return []
    out = []
    names = sorted(
        os.listdir(folder),
        key=lambda f: (0 if f.upper().startswith("EMEA") else 1,
                       f.upper().startswith("APAC"), f))
    for f in names:
        if f.lower().endswith((".png", ".jpg", ".jpeg")):
            out.append((_scan_label(f), os.path.join(folder, f)))
    return out


def _scan_label(filename):
    """'Americas-Winner_Igor Siwanowicz.jpg' -> 'Igor Siwanowicz — Americas Winner'"""
    stem = os.path.splitext(filename)[0]
    if "_" in stem:
        left, right = stem.split("_", 1)
    else:
        left, right = stem, ""
    left = left.replace("-", " ").strip()
    right = right.replace("-", " ").strip()
    if "winner" in left.lower() or "mention" in left.lower():
        award, author = left, right
    else:
        author, award = left, right
    award = award.replace("Winner", "Winner").strip()
    if award and "winner" not in award.lower() and "mention" not in award.lower():
        award = award + " Winner"
    author = author.strip()
    if author and award:
        return f"{author} — {award}"
    return author or award or stem


def draw_scan(cv, st, img, zoom=1.0, ui=False):
    """Render a scan image into canvas cv (crop/zoom/brightness/blur)."""
    cv.delete("all")
    w = cv.winfo_width()
    h = cv.winfo_height()
    if w < 10 or h < 10:
        return
    Wd, Hd = img.size
    frac = SCAN_FOV.get(st["mag"], 0.5) / zoom
    fov_w = frac * Wd
    fov_h = fov_w * h / w
    if fov_w < Wd:
        cx = clamp(st["stage_x"], fov_w / 2, Wd - fov_w / 2)
    else:
        cx = Wd / 2
    if fov_h < Hd:
        cy = clamp(st["stage_y"], fov_h / 2, Hd - fov_h / 2)
    else:
        cy = Hd / 2
    box = (int(cx - fov_w / 2), int(cy - fov_h / 2),
           int(cx + fov_w / 2), int(cy + fov_h / 2))
    region = img.crop(box)
    region = region.resize((w, h), Image.LANCZOS)

    lamp = st.get("lamp", True)
    lv = (st["light"] / 100.0) if lamp else 0.05
    bright = 0.3 + 0.7 * lv
    region = ImageEnhance.Brightness(region).enhance(bright)
    region = ImageEnhance.Contrast(region).enhance(0.95 + 0.15 * lv)

    # imaging mode filters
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

    # defocus: global blur proportional to distance from best focus
    db = abs(st["focus"] - 0.5) * 2.0
    if db > 0.03:
        region = region.filter(ImageFilter.GaussianBlur(db * 9.0))

    photo = ImageTk.PhotoImage(region)
    cv._scan_photo = photo  # keep reference
    cv.create_image(0, 0, image=photo, anchor="nw")

    if ui:
        ccx, ccy = w / 2, h / 2
        cv.create_line(0, ccy, w, ccy, fill="#1f5a4a", stipple="gray50")
        cv.create_line(ccx, 0, ccx, h, fill="#1f5a4a", stipple="gray50")
        cv.create_oval(ccx - 18, ccy - 18, ccx + 18, ccy + 18,
                       outline="#1f5a4a")
        # scale bar (nominal µm per px)
        world_px_per_um = 1.0 / SCAN_UM_PER_PX
        scale = w / fov_w  # screen px per image px
        target = 110.0
        length = next((v for v in SCALE_STEPS
                       if v * world_px_per_um * scale <= target),
                      SCALE_STEPS[-1])
        bw = length * world_px_per_um * scale
        bx, by = w - bw - 18, h - 26
        cv.create_line(bx, by, bx + bw, by, fill="#e8f0ea", width=2)
        cv.create_line(bx, by - 4, bx, by + 4, fill="#e8f0ea", width=2)
        cv.create_line(bx + bw, by - 4, bx + bw, by + 4, fill="#e8f0ea", width=2)
        cv.create_text(bx + bw / 2, by - 10, text=f"{length} µm",
                       fill="#9fd8c0", font=F_MICRO)
        if st["mag"] == 100:
            cv.create_text(10, 16, anchor="nw", text="100x — digital zoom",
                           fill="#d8a05a", font=F_MED)


# ---------------------------------------------------------------- rendering

def _eff_color(s, light, t):
    """Apply illumination and defocus desaturation to a base color."""
    c = mul(s.get("c", "#888888"), light)
    return graymix(c, min(1.0, t * 0.85))


def _stipple(t):
    if t < 0.18:
        return None
    if t < 0.38:
        return "gray25"
    if t < 0.6:
        return "gray50"
    if t < 0.85:
        return "gray75"
    return "gray90"


def draw_scene(cv, st, shapes, zoom=1.0, ui=False, bg=None, vw=None, vh=None):
    """Render the specimen into canvas cv.

    st: dict with stage_x, stage_y, mag, focus, light, lamp.
    """
    cv.delete("all")
    w = vw or cv.winfo_width()
    h = vh or cv.winfo_height()
    if w < 10 or h < 10:
        return
    mag = st["mag"]
    fov_w = FOV[mag] / zoom
    fov_h = fov_w * h / w
    ppm = w / fov_w  # pixels per micron
    cx = clamp(st["stage_x"], fov_w / 2, WORLD_W - fov_w / 2)
    cy = clamp(st["stage_y"], fov_h / 2, WORLD_H - fov_h / 2)
    x0, y0 = cx - fov_w / 2, cy - fov_h / 2
    x1, y1 = x0 + fov_w, y0 + fov_h

    light = (st["light"] / 100.0) if st.get("lamp", True) else 0.06
    light = 0.05 + 0.95 * light
    focus = st["focus"]
    oil = mag == 100

    if bg:
        cv.create_rectangle(0, 0, w, h, fill=mul(bg, light), outline="")

    def P(x, y):
        return ((x - x0) * ppm, (y - y0) * ppm)

    def vis(x, y, pad=80):
        return x1 + pad >= x >= x0 - pad and y1 + pad >= y >= y0 - pad

    for s in shapes:
        # cheap cull on center
        if not vis(s["x"], s["y"], pad=900):
            continue
        t = abs(s["z"] - focus)
        stip = _stipple(t)
        col = _eff_color(s, light, t)
        edge = graymix(col, 0.25)
        kind = s["kind"]
        if kind in ("plant", "onion"):
            edge = mul(s.get("c", "#888888"), light * 0.5)

        if kind in ("rbc", "wbc", "plt", "coccus", "nucdot", "debris",
                    "amoeba"):
            r = s["r"]
            px, py = P(s["x"], s["y"])
            rx = r * ppm
            if rx < 0.8:
                continue
            if kind == "rbc":
                cv.create_oval(px - rx, py - rx, px + rx, py + rx,
                               fill=col, outline=edge, stipple=stip, width=1)
                pr = rx * 0.55
                cv.create_oval(px - pr, py - pr * 1.1, px + pr, py + pr * 1.1,
                               fill=graymix(col, 0.15), stipple=stip)
            elif kind == "wbc":
                cv.create_oval(px - rx, py - rx * 0.85, px + rx, py + rx * 0.85,
                               fill=col, outline=edge, stipple=stip, width=1)
                if rx > 4:
                    # lobed nucleus: cluster of dark granules
                    for _ in range(6):
                        lx = px + rng_off(s, -0.5) * rx * 0.4
                        ly = py + rng_off(s, -0.5) * rx * 0.38
                        lr = rx * rng.uniform(0.16, 0.24)
                        cv.create_oval(lx - lr, ly - lr, lx + lr, ly + lr,
                                       fill="#4a2a5a", stipple=stip)
            elif kind in ("plt", "coccus", "nucdot"):
                cv.create_oval(px - rx, py - rx, px + rx, py + rx,
                               fill=col, outline=edge, stipple=stip)
            elif kind == "debris":
                pts = [P(s["x"] + dx, s["y"] + dy) for dx, dy in s["pts"]]
                cv.create_polygon(pts, fill=col, outline=edge, stipple=stip)
            elif kind == "amoeba":
                pts = [P(s["x"] + dx, s["y"] + dy) for dx, dy in s["pts"]]
                cv.create_polygon(pts, fill=col, outline=edge, stipple=stip)
                nr = s.get("nuc_r", 10.0) * ppm
                nx, ny = P(s["x"], s["y"])
                cv.create_oval(nx - nr, ny - nr, nx + nr, ny + nr,
                               fill="#7a5a4a", stipple=stip)

        elif kind == "tissue":
            pts = [P(s["x"] + dx, s["y"] + dy) for dx, dy in s["pts"]]
            cv.create_polygon(pts, fill=col, outline=edge, stipple=stip)
            nr = s["nuc"] * ppm
            nx, ny = P(s["x"], s["y"])
            cv.create_oval(nx - nr, ny - nr, nx + nr, ny + nr,
                           fill="#6a3a5a", stipple=stip)
            if nr > 5:
                cv.create_oval(nx - nr * 0.4, ny - nr * 0.4,
                               nx + nr * 0.4, ny + nr * 0.4,
                               fill="#8a4a6a", stipple=stip)

        elif kind == "bact":
            px, py = P(s["x"], s["y"])
            qx, qy = P(s["x2"], s["y2"])
            if max(abs(px - qx), abs(py - qy)) < 1:
                continue
            wd = max(1.0, s["r"] * 2 * ppm)
            cv.create_line(px, py, qx, qy, fill=col, width=wd,
                           capstyle="round", stipple=stip)

        elif kind == "plant":
            px, py = P(s["x"], s["y"])
            rx, ry = s["rx"] * ppm, s["ry"] * ppm
            if rx < 2:
                continue
            cv.create_oval(px - rx, py - ry, px + rx, py + ry,
                           fill=col, outline=edge, stipple=stip, width=1)
            cv.create_oval(px - rx * 0.82, py - ry * 0.82, px + rx * 0.82,
                           py + ry * 0.82, fill=graymix(col, 0.2), stipple=stip)
            if rx > 6:
                for _ in range(7):
                    a = rng_off(s, 0, 6.28) + _ * 0.9
                    d = rx * 0.55
                    gx, gy = px + math.cos(a) * d * 0.7, py + math.sin(a) * d * 0.5
                    gr = max(1.0, rx * 0.09)
                    cv.create_oval(gx - gr, gy - gr, gx + gr, gy + gr,
                                   fill="#3f7a2e", stipple=stip)
                nr = rx * 0.16
                cv.create_oval(px - nr, py - nr, px + nr, py + nr,
                               fill="#4a6a2a", stipple=stip)

        elif kind == "onion":
            px, py = P(s["x"], s["y"])
            rx, ry = s["rx"] * ppm, s["ry"] * ppm
            if rx < 2:
                continue
            cv.create_oval(px - rx, py - ry, px + rx, py + ry,
                           fill=col, outline=edge, stipple=stip, width=1)
            cv.create_oval(px - rx * 0.9, py - ry * 0.9, px + rx * 0.9,
                           py + ry * 0.9, fill=graymix(col, 0.18), stipple=stip)
            if rx > 8:
                nr = rx * 0.14
                nx = px + rx * 0.3
                cv.create_oval(nx - nr, py - nr, nx + nr, py + nr,
                               fill="#8a7ab0", stipple=stip)

        elif kind == "para":
            px, py = P(s["x"], s["y"])
            a = s.get("a", 0.0)
            ca, sa = math.cos(a), math.sin(a)
            world_pts = [P(s["x"] + (math.cos(i / 14 * math.tau) * s["rx"] * ca
                                    - math.sin(i / 14 * math.tau) * s["ry"] * sa),
                             s["y"] + (math.cos(i / 14 * math.tau) * s["rx"] * sa
                                       + math.sin(i / 14 * math.tau) * s["ry"] * ca))
                         for i in range(14)]
            cv.create_polygon(world_pts, fill=col, outline=edge,
                              stipple=stip, smooth=True)
            # cilia
            if s["rx"] * ppm > 15:
                for i in range(0, 14, 2):
                    ex, ey = world_pts[i]
                    tx, ty = world_pts[(i + 1) % 14]
                    mx, my = (ex + tx) / 2, (ey + ty) / 2
                    dxn, dyn = tx - ex, ty - ey
                    L = math.hypot(dxn, dyn) or 1
                    nxv, nyv = -dyn / L * 4, dxn / L * 4
                    cv.create_line(mx, my, mx + nxv, my + nyv,
                                   fill=graymix(col, 0.3), stipple=stip)
            nr = max(2, s["rx"] * ppm * 0.12)
            cv.create_oval(px - nr, py - nr, px + nr, py + nr,
                           fill="#5a7a6a", stipple=stip)

        elif kind == "euglena":
            px, py = P(s["x"], s["y"])
            rx, ry = s["rx"] * ppm, s["ry"] * ppm
            a = s.get("a", 0.0)
            ca, sa = math.cos(a), math.sin(a)
            pts = []
            for i in range(12):
                th = i / 12 * math.tau
                dx = math.cos(th) * s["rx"]
                dy = math.sin(th) * s["ry"]
                pts.append(P(s["x"] + dx * ca - dy * sa,
                             s["y"] + dx * sa + dy * ca))
            cv.create_polygon(pts, fill=col, outline=edge, stipple=stip,
                              smooth=True)
            er = max(1.5, rx * 0.1)
            ex = px - rx * 0.4
            ey = py - ry * 0.2
            cv.create_oval(ex - er, ey - er, ex + er, ey + er,
                           fill="#b03030", stipple=stip)
            fx, fy = pts[-1]
            lx, ly = pts[0]
            cv.create_line(fx, fy, lx + (lx - fx) * 0.3, ly + (ly - fy) * 0.3,
                           fill=col, width=1, stipple=stip)

        elif kind == "algae":
            prev = None
            for wx, wy in s["pts"]:
                if not vis(wx, wy, pad=60):
                    prev = None
                    continue
                px, py = P(wx, wy)
                r = 2.6 * ppm
                if r > 0.6:
                    cv.create_oval(px - r, py - r, px + r, py + r,
                                   fill=col, stipple=stip)
                    if prev:
                        cv.create_line(prev[0], prev[1], px, py,
                                       fill=col, width=max(1, r * 0.9),
                                       stipple=stip)
                prev = (px, py)

        elif kind == "fiber":
            # quadratic bezier: (x,y) -> ctrl (x2,y2) -> end (x3,y3)
            pts = []
            for i in range(9):
                t = i / 8
                mt = 1 - t
                wx = mt * mt * s["x"] + 2 * mt * t * s["x2"] + t * t * s["x3"]
                wy = mt * mt * s["y"] + 2 * mt * t * s["y2"] + t * t * s["y3"]
                pts.append(P(wx, wy))
            cv.create_line(*[c for p in pts for c in p], fill=col,
                           width=max(1, s["w"] * ppm * 0.12), smooth=True,
                           stipple=stip)

    if ui:
        # reticle
        ccx, ccy = w / 2, h / 2
        cv.create_line(0, ccy, w, ccy, fill="#1f5a4a", stipple="gray50")
        cv.create_line(ccx, 0, ccx, h, fill="#1f5a4a", stipple="gray50")
        cv.create_oval(ccx - 18, ccy - 18, ccx + 18, ccy + 18,
                       outline="#1f5a4a")
        # scale bar
        target = 110.0
        length = next((v for v in SCALE_STEPS if v * ppm <= target), SCALE_STEPS[-1])
        bw = length * ppm
        bx, by = w - bw - 18, h - 26
        cv.create_line(bx, by, bx + bw, by, fill="#e8f0ea", width=2)
        cv.create_line(bx, by - 4, bx, by + 4, fill="#e8f0ea", width=2)
        cv.create_line(bx + bw, by - 4, bx + bw, by + 4, fill="#e8f0ea", width=2)
        cv.create_text(bx + bw / 2, by - 10, text=f"{length} µm",
                       fill="#9fd8c0", font=F_MICRO)
        if oil:
            cv.create_text(10, 16, anchor="nw",
                           text="100x OIL — add immersion oil",
                           fill="#d8a05a", font=F_MED)


def _rng_shape(seed):
    """Deterministic per-shape pseudo random in [0,1)."""
    return ((seed * 2654435761) % 1000) / 1000.0


def rng_off(s, center, span=1.0):
    return (rng_off_counter(s) - 0.5) * 2 * span


_rng_counters = {}


def rng_off_counter(s):
    key = id(s)
    _rng_counters[key] = _rng_counters.get(key, 0) + 1
    return _rng_shape(hash(key) % 9973 + _rng_counters[key] * 131)


# ---------------------------------------------------------------- assets

_ASSET_CACHE = {}


def _find_asset(filename):
    """Locate a file anywhere under the repo directory."""
    if filename in _ASSET_CACHE:
        return _ASSET_CACHE[filename]
    base = os.path.dirname(os.path.abspath(__file__))
    found = None
    for root, _dirs, files in os.walk(base):
        if filename in files:
            found = os.path.join(root, filename)
            break
    _ASSET_CACHE[filename] = found
    return found


def _load_logo(filename, target_w):
    """Load a logo PNG resized to target_w pixels wide (via Pillow)."""
    path = _find_asset(filename)
    if not path or not HAVE_PIL:
        return None
    cache_dir = os.path.join(tempfile.gettempdir(), "lsdemo-assets")
    os.makedirs(cache_dir, exist_ok=True)
    out = os.path.join(cache_dir, f"{os.path.splitext(filename)[0]}-{target_w}.png")
    try:
        if not os.path.exists(out):
            img = Image.open(path).convert("RGBA")
            w, h = img.size
            nh = max(1, int(round(h * target_w / w)))
            img.resize((target_w, nh), Image.LANCZOS).save(out)
        return tk.PhotoImage(file=out)
    except Exception:
        return None


# ---------------------------------------------------------------- widgets

BG = "#10141b"          # window background (dark gray, not pure black)
PANEL = "#171c26"       # sidebar surfaces
ELEV = "#1f2632"        # raised surfaces
EDGE = "#2b3442"        # separators / hairlines
FG = "#edf1f7"          # primary label
DIM = "#98a2b3"         # secondary label (>=4.5:1 on PANEL)
FAINT = "#5f6a7d"       # tertiary / disabled
ACCENT = "#3d8bff"      # single interactive accent (system blue)
ACCENT_DIM = "#1d3d66"  # accent fill for buttons
ACCENT_HOVER = "#2a63b8"
AMBER = "#e8b45a"       # lamp state only
RED = "#ff453a"         # destructive / stop only
HDR = "#0c0f15"         # header / status chrome
BTN = "#242c3b"         # inactive button fill
BTN2 = "#1f2735"        # quiet button fill
BTN3 = "#1b2331"        # extended-grid fill
FIELD = "#12151b"       # inputs / listboxes
ON_ACCENT = "#04121f"   # text on accent fills
VIEW_BG = "#05070a"     # instrument display stays near-black

# type scale (two families: Segoe UI text, Consolas tabular numerals)
F_DISPLAY = ("Segoe UI", 15, "bold")
F_TITLE = ("Segoe UI", 11, "bold")
F_HEAD = ("Segoe UI", 10, "bold")
F_BODY = ("Segoe UI", 10)
F_CAP = ("Segoe UI", 9)
F_MICRO = ("Segoe UI", 8)
F_SMALL = ("Segoe UI", 8, "bold")
F_MED = ("Segoe UI", 9, "bold")
F_MONO = ("Consolas", 9)


class Btn(ctk.CTkButton):
    """tk.Button-compatible wrapper over CTkButton.

    Accepts the tk-style kwargs used throughout this file (width in
    character cells, height in lines, bg/fg/activebackground) and maps
    them onto CTkButton's fg_color/text_color/hover_color. .config()
    calls with bg=/fg= keep working via the override below.
    """

    def __init__(self, master, text="", command=None, width=None,
                 height=None, font=None, bg=BTN, fg=FG,
                 activebackground=None, activeforeground=None,
                 bd=None, state=None, **kw):
        spacing = 4 + int((kw.pop("padx", 0) or 0) +
                          (kw.pop("pady", 0) or 0))
        if width:
            kw["width"] = int(width * 7.4)
        if height and height > 1:
            kw["height"] = int(height * 18)
        kw.update(font=font, fg_color=bg, text_color=fg,
                  hover_color=activebackground or ACCENT_HOVER,
                  corner_radius=8, border_spacing=spacing)
        super().__init__(master, text=text, command=command, **kw)

    def configure(self, cnf=None, **kw):
        if cnf:
            kw.update(cnf)
        out = {}
        for k, v in kw.items():
            if k == "bg":
                out["fg_color"] = v
            elif k == "fg":
                out["text_color"] = v
            elif k == "activebackground":
                out["hover_color"] = v
            elif k in ("activeforeground", "bd", "state"):
                continue
            else:
                out[k] = v
        if out:
            super().configure(**out)

    config = configure


class SliderCtl(tk.Frame):
    """Horizontal slider with a click-to-edit value.

    unit="%"  -> value is a percent of pct_max (default)
    unit="px" -> value is in pixels; pct_max is the span (max-min) and
                  vmin the minimum, so signed ranges like -W/2..+W/2 work.
                  The slider itself stays normalized 0-10000 internally.
    """

    NORM_MAX = 10000.0

    def __init__(self, master, label, command, pct_max=100, length=120,
                 unit="%", vmin=0.0, signed=False, bg=BG):
        super().__init__(master, bg=bg)
        self._bg = bg
        self.command = command
        self.pct_max = pct_max          # span: value range is vmin..vmin+span
        self.vmin = vmin
        self._px = unit == "px"
        self._pct = vmin + pct_max * 0.5
        self._guard = False
        self._signed = signed
        self._refresh_fmt()
        tk.Label(self, text=label, bg=self._bg, fg=DIM,
                 font=F_SMALL).pack()
        row = tk.Frame(self, bg=self._bg)
        row.pack()
        btn_kw = dict(width=30, height=30, corner_radius=8,
                      fg_color=BTN2, text_color=FG,
                      hover_color=ACCENT_HOVER, font=F_HEAD)
        self.btn_minus = ctk.CTkButton(row, text="\u2212", **btn_kw)
        self.btn_plus = ctk.CTkButton(row, text="+", **btn_kw)
        self.btn_minus.pack(side="left", padx=(0, 6))
        for b, d in ((self.btn_minus, -1), (self.btn_plus, 1)):
            b.bind("<ButtonPress-1>", lambda e, dd=d: self._step_start(dd))
            b.bind("<ButtonRelease-1>", self._step_stop)
            b.bind("<Leave>", self._step_stop)
        self.var = tk.DoubleVar(value=self._to_slider(self._pct))
        self._slider = ctk.CTkSlider(
            row, from_=0, to=self.NORM_MAX if self._px else pct_max,
            variable=self.var, width=length, height=18,
            fg_color=ELEV, progress_color=ACCENT_DIM,
            button_color=FG, button_hover_color=ACCENT,
            command=self._on_scale)
        self._slider.pack(side="left", padx=6)
        self.btn_plus.pack(side="left", padx=(6, 0))
        self.val = tk.Label(self, text=self._fmt(self._pct), bg=self._bg,
                            fg=ACCENT, font=F_MED,
                            cursor="xterm")
        self.val.pack()
        self.val.bind("<Button-1>", self._edit)
        self._entry = None
        self._rep = None
        self._refresh_buttons()

    def _refresh_fmt(self):
        if self._px:
            self._fmt = (lambda v: f"{v:+.0f}") if self._signed else \
                (lambda v: f"{v:.0f}")
        else:
            self._fmt = lambda v: f"{v:.0f}%"

    def set_signed(self, signed):
        self._signed = signed
        self._refresh_fmt()
        self.val.config(text=self._fmt(self._pct))

    def _to_slider(self, v):
        if self._px and self.pct_max > 0:
            return (v - self.vmin) / self.pct_max * self.NORM_MAX
        return v - self.vmin

    def _from_slider(self, v):
        if self._px and self.pct_max > 0:
            return v / self.NORM_MAX * self.pct_max + self.vmin
        return v + self.vmin

    def set_range(self, span, vmin=None):
        """Change the value span (and optionally the minimum)."""
        self.pct_max = span
        if vmin is not None:
            self.vmin = vmin
        self.set_pct(self._pct, fire=False)

    def _refresh_buttons(self):
        self.btn_minus.configure(
            state="disabled" if self._pct <= self.vmin else "normal")
        self.btn_plus.configure(
            state="disabled"
            if self._pct >= self.vmin + self.pct_max else "normal")

    def _step_start(self, d):
        self._step(d)
        self._rep = self.after(350, self._rep_tick, d)

    def _rep_tick(self, d):
        self._step(d)
        self._rep = self.after(90, self._rep_tick, d)

    def _step_stop(self, e=None):
        if self._rep is not None:
            self.after_cancel(self._rep)
            self._rep = None

    def _step(self, d):
        div = 200.0 if self._px else 100.0
        step = max(1.0, self.pct_max / div)
        self.set_pct(self._pct + d * step)

    def _on_scale(self, v):
        if self._guard:
            return
        self._pct = self._from_slider(float(v))
        self.val.config(text=self._fmt(self._pct))
        self._refresh_buttons()
        if self.command:
            self.command(self._pct)

    def set_pct(self, pct, fire=True):
        self._pct = clamp(pct, self.vmin, self.vmin + self.pct_max)
        self._guard = not fire
        self.var.set(self._to_slider(self._pct))
        self._guard = False
        self.val.config(text=self._fmt(self._pct))
        self._refresh_buttons()
        if fire and self.command:
            self.command(self._pct)

    def _edit(self, e):
        if self._entry is not None:
            return
        self.val.pack_forget()
        ent = ctk.CTkEntry(self, width=64, font=F_MED,
                           fg_color=FIELD, text_color=ACCENT,
                           border_color=EDGE)
        ent.insert(0, f"{self._pct:.0f}")
        ent.select_range(0, "end")
        ent.pack()
        self._entry = ent
        ent.focus_set()
        ent.bind("<Return>", self._commit)
        ent.bind("<FocusOut>", self._commit)
        ent.bind("<Escape>", self._cancel)

    def _commit(self, e=None):
        ent = self._entry
        if ent is None:
            return
        self._entry = None
        try:
            pct = float(ent.get().strip().rstrip("%").removesuffix("px"))
        except ValueError:
            pct = self._pct
        ent.destroy()
        self.val.pack()
        self.set_pct(pct)

    def _cancel(self, e=None):
        ent = self._entry
        if ent is None:
            return
        self._entry = None
        ent.destroy()
        self.val.pack()


class MicroscopeApp:
    def __init__(self, root):
        self.root = root
        root.title("LS-Demo Virtual Microscope")
        root.geometry("1360x860")
        root.resizable(True, True)
        root.configure(bg=BG)
        root.minsize(1100, 720)

        self.slides = []            # procedural specimens disabled
        self.n_spec = 0
        self.slide_idx = 0          # absolute listbox index
        self.mode = "scan"          # "spec" | "scan"
        self.scan_files = find_scans()
        self.scan_i = 0
        self.scan_img = None        # PIL.Image (lazily loaded)
        self.scan_thumb = None      # PhotoImage for minimap
        self._scan_path = None
        self._sep_idx = -1          # listbox index of the separator row
        self.captures = []          # list of (label, state, payload)
        self.scanning = False
        self.scan_step_i = 0
        self._scan_anim_t = -1      # mock scan animation timer (-1 = idle)

        self.state = dict(stage_x=WORLD_W / 2, stage_y=WORLD_H / 2,
                          mag=10, focus=0.5, light=100.0, lamp=True,
                          img_mode="bf")
        self.focus_base = 0.5
        self.fine_val = 1.0
        self.ui_mode = "simple"
        self.mocks = set()
        self.zoom = 1.0          # digital zoom on top of the objective
        self.stage_origin = "center"   # "center" (0,0 mid) | "topleft"
        self.invert_y = False          # flip stage Y axis direction

        # branding assets (white/reverse variants for the dark UI)
        self.img_logo = _load_logo("evident-logo-primary-rgb-rev.png", 120)
        self.img_logo_sm = _load_logo(
            "evident-logo-secondary-rgb-rev.png", 95)

        if self.scan_files:
            self._load_scan()
        W0, H0 = self._world()
        self.state["stage_x"] = W0 / 2
        self.state["stage_y"] = H0 / 2

        self._build()
        self._set_mag(self.state["mag"])
        self._update_slide_info()
        self.render()
        root.after(100, self._first_resize)

    # ------------------------------------------------------------- build

    def _build(self):
        r = self.root
        # header — chrome recedes, live state stays readable at a glance
        hdr = tk.Frame(r, bg=HDR, height=52)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        if self.img_logo:
            tk.Label(hdr, image=self.img_logo, bg=HDR).pack(
                side="left", padx=(16, 10))
        else:
            tk.Label(hdr, text="LS-Demo", bg=HDR, fg=ACCENT,
                     font=F_DISPLAY).pack(side="left", padx=16)
        tk.Label(hdr, text="Virtual Microscope", bg=HDR, fg=FG,
                 font=F_HEAD).pack(side="left")
        self.led_power = self._led(hdr, ACCENT)
        self.led_lamp = self._led(hdr, AMBER)
        # live state readout — tabular numerals per HIG
        self.state_lbl = tk.Label(hdr, text="", bg=HDR, fg=DIM,
                                  font=F_MONO)
        self.state_lbl.pack(side="right", padx=(0, 14))
        self.mag_label = tk.Label(hdr, text="", bg=HDR, fg=FG,
                                  font=F_HEAD)
        self.mag_label.pack(side="right", padx=(0, 10))
        # segmented SIMPLE/PRO mode switch
        modef = tk.Frame(hdr, bg=HDR)
        modef.pack(side="right", padx=(0, 16))
        self.btn_simple = Btn(modef, text="Simple", width=8, bd=0,
                                    font=F_HEAD, bg=BTN, fg=FG,
                                    activebackground=ACCENT_HOVER,
                                    command=lambda: self._set_ui("simple"))
        self.btn_pro = Btn(modef, text="Pro", width=6, bd=0,
                                 font=F_HEAD, bg=BTN, fg=FG,
                                 activebackground=ACCENT_HOVER,
                                 command=lambda: self._set_ui("pro"))
        self.btn_simple.pack(side="left")
        self.btn_pro.pack(side="left", padx=(4, 0))

        # resizable panel layout — drag the sashes like Photoshop panels
        self.body = tk.PanedWindow(r, orient="horizontal", bg=EDGE,
                                   sashwidth=6, opaqueresize=True, bd=0)
        self.body.pack(fill="both", expand=True)
        body = self.body

        # ---- left panel: slides ----
        self.left = ctk.CTkFrame(body, width=250, fg_color=PANEL,
                                 corner_radius=14, border_width=1,
                                 border_color=EDGE)
        left = self.left
        body.add(left, minsize=210, stretch="always", padx=8, pady=8)
        # vertical paned inside the left panel: content vs pro extras
        self.left_paned = tk.PanedWindow(left, orient="vertical",
                                         bg=EDGE, sashwidth=4,
                                         opaqueresize=True, bd=0)
        self.left_paned.pack(fill="both", expand=True)
        lp = tk.Frame(self.left_paned, bg=PANEL)
        self.left_paned.add(lp, minsize=140, stretch="always")
        self._section(lp, "Scan Slides")
        self.slide_list = tk.Listbox(lp, bg=FIELD, fg=FG,
                                     selectbackground=ACCENT_DIM,
                                     selectforeground="#eaf2fb",
                                     highlightthickness=0, bd=0,
                                     font=F_BODY, activestyle="none",
                                     height=7)
        self._sep_idx = -1
        for name, stain, *_ in self.slides:
            self.slide_list.insert("end", f"{name}  ·  {stain}")
        if self.slides and self.scan_files:
            self._sep_idx = self.n_spec
            self.slide_list.insert("end", "─" * 30)
        for label, _path in self.scan_files:
            self.slide_list.insert("end", f"◈ {label}  ·  scan")
        self.slide_list.pack(fill="x", padx=8, pady=(0, 4))
        if self.slide_list.size():
            self.slide_list.selection_set(0)
        self.slide_list.bind("<<ListboxSelect>>", self._on_slide)

        self.slide_info = tk.Label(lp, text="", bg=PANEL, fg=DIM,
                                   font=F_CAP, justify="left",
                                   wraplength=228)
        self.slide_info.pack(fill="x", padx=10, pady=6)

        # minimap
        self._section(lp, "Slide Map")
        self.mini = tk.Canvas(lp, width=228, height=150, bg="#0a0c10",
                              highlightthickness=1, highlightbackground=EDGE)
        self.mini.pack(padx=8, pady=(0, 4))
        self.mini.bind("<ButtonPress-1>", self._mini_click)
        self.mini.bind("<B1-Motion>", self._mini_click)
        self.mini.bind("<MouseWheel>", self._view_wheel)
        self.mini.bind("<Button-4>", self._view_wheel)
        self.mini.bind("<Button-5>", self._view_wheel)

        stagef = tk.Frame(lp, bg=PANEL)
        stagef.pack(fill="x", padx=8, pady=6)
        self.stage_lbl = tk.Label(stagef, text="Stage: --", bg=PANEL, fg=DIM,
                                  font=F_MONO)
        self.stage_lbl.pack(side="left")
        Btn(stagef, text="CENTER", bg=BTN, fg=FG, bd=0,
                  font=F_SMALL, padx=8,
                  command=self._center).pack(side="right")

        # simple-mode zoom & stage panel (hidden in pro mode)
        self.simple_zoom = ctk.CTkFrame(lp, fg_color=ELEV,
                                        corner_radius=10, border_width=1,
                                        border_color=EDGE)
        sz = self.simple_zoom
        tk.Label(sz, text="ZOOM & STAGE", bg=ELEV, fg=DIM,
                 font=F_SMALL).pack(anchor="w", padx=10, pady=(8, 2))
        of = tk.Frame(sz, bg=ELEV)
        of.pack(fill="x", padx=10, pady=2)
        self.sz_obj_btns = {}
        for m in OBJECTIVES:
            b = Btn(of, text=f"{m}x", width=4, bd=0, font=F_HEAD,
                    bg=BTN2, fg=FG, command=lambda mm=m: self._set_mag(mm))
            b.pack(side="left", expand=True, padx=1)
            self.sz_obj_btns[m] = b
        zf = tk.Frame(sz, bg=ELEV)
        zf.pack(fill="x", padx=10, pady=2)
        Btn(zf, text="\u2212", width=3, bd=0, font=F_HEAD, bg=BTN2,
            fg=FG, command=lambda: self._zoom_by(1 / 1.12)
            ).pack(side="left", padx=(0, 4))
        self.sz_zlbl = tk.Label(zf, text="1.00x", bg=ELEV, fg=ACCENT,
                                font=F_MED, width=7)
        self.sz_zlbl.pack(side="left", padx=2)
        Btn(zf, text="+", width=3, bd=0, font=F_HEAD, bg=BTN2,
            fg=FG, command=lambda: self._zoom_by(1.12)
            ).pack(side="left", padx=(4, 0))
        Btn(zf, text="1x", width=3, bd=0, font=F_SMALL, bg=BTN3,
            fg=DIM, command=self._zoom_reset).pack(side="right")
        self.sz_x = SliderCtl(sz, "STAGE X", self._k_x,
                              pct_max=100, length=200, unit="px",
                              signed=True, bg=ELEV)
        self.sz_x.pack(fill="x", padx=10, pady=1)
        self.sz_y = SliderCtl(sz, "STAGE Y", self._k_y,
                              pct_max=100, length=200, unit="px",
                              signed=True, bg=ELEV)
        self.sz_y.pack(fill="x", padx=10, pady=(1, 4))
        tf = tk.Frame(sz, bg=ELEV)
        tf.pack(fill="x", padx=10, pady=(0, 8))
        self.sz_origin_btn = Btn(tf, text="0,0 CENTER", width=10, bd=0,
                                 font=F_MICRO, bg=BTN3, fg=DIM,
                                 command=self._toggle_origin)
        self.sz_origin_btn.pack(side="left", expand=True, padx=1)
        self.sz_iy_btn = Btn(tf, text="Y AXIS", width=10, bd=0,
                             font=F_MICRO, bg=BTN3, fg=DIM,
                             command=self._toggle_invert_y)
        self.sz_iy_btn.pack(side="left", expand=True, padx=1)

        # pro-only extras (hidden in simple mode) — bottom pane of left_paned
        self.left_extra = ctk.CTkFrame(self.left_paned, fg_color=PANEL,
                                       corner_radius=10, border_width=1,
                                       border_color=EDGE)
        self.left_paned.add(self.left_extra, minsize=140,
                            stretch="always")

        # imaging modes
        self._section(self.left_extra, "Imaging Mode")
        modef = tk.Frame(self.left_extra, bg=PANEL)
        modef.pack(fill="x", padx=8, pady=(0, 4))
        self.mode_btns = {}
        for i, (txt, m) in enumerate((("BF", "bf"), ("DIC", "dic"),
                                      ("POL", "pol"), ("PC", "pc"),
                                      ("FITC", "fitc"), ("DAPI", "dapi"),
                                      ("TRITC", "tritc"))):
            b = Btn(modef, text=txt, width=4, bd=0,
                          font=F_SMALL, bg=BTN, fg=FG,
                          command=lambda mm=m: self._set_img_mode(mm))
            b.grid(row=i // 4, column=i % 4, padx=1, pady=1)
            self.mode_btns[m] = b
        self.mode_btns["bf"].config(bg=ACCENT_DIM, fg="#eaf2fb")

        # advanced mock controls
        self._section(self.left_extra, "Advanced")
        adv = tk.Frame(self.left_extra, bg=PANEL)
        adv.pack(fill="x", padx=8, pady=(0, 4))
        for i, name in enumerate(("Z-STACK", "AUTOFOCUS", "PEAKING",
                                  "KÖHLER", "LAMP DIMMER", "TIME-LAPSE",
                                  "BATCH CAP.", "EXT. SYNC")):
            Btn(adv, text=name, width=9, bd=0,
                      font=F_MICRO, bg=BTN2, fg=DIM,
                      activebackground="#2f3a4d", activeforeground=FG,
                      command=lambda n=name: self._mock(n)
                      ).grid(row=i // 4, column=i % 4, padx=1, pady=1)

        self._section(self.left_extra, "More Tools")
        ext = tk.Frame(self.left_extra, bg=PANEL)
        ext.pack(fill="x", padx=8, pady=(0, 4))
        for i, name in enumerate(("DARKFIELD", "FLUORESCENCE", "PHASE RING",
                                  "SPECIMEN ROT", "AUTO EXP", "EDGE ENH",
                                  "DECONV", "STITCH", "GRID", "SCALIBAR",
                                  "CROSSHAIR", "RAW EXPORT", "LIVE VIEW",
                                  "COLOR ADJ", "SHADING CORR", "FLAT-FIELD",
                                  "DARK CORR", "MULTI-FOCUS")):
            Btn(ext, text=name, width=9, bd=0,
                      font=F_MICRO, bg=BTN3, fg="#6a7488",
                      activebackground="#2f3a4d", activeforeground=FG,
                      command=lambda n=name: self._mock(n)
                      ).grid(row=i // 6, column=i % 6, padx=1, pady=1)

        self._section(self.left_extra, "AI & Cloud")
        ai = tk.Frame(self.left_extra, bg=PANEL)
        ai.pack(fill="x", padx=8, pady=(0, 4))
        for i, name in enumerate((
                "CLOUD SAVE", "AI INFERENCE", "FIND SPECIMEN",
                "BLEND+STITCH", "SPOT AOI", "CELL ANALYSIS",
                "KEY AREAS", "AI DIAGNOSIS", "IMS", "STORAGE",
                "WORKFLOW", "VECTORIZATION", "TELEMETRY",
                "REMOTE MON", "QC", "INLINE QA")):
            Btn(ai, text=name, width=11, bd=0,
                      font=F_MICRO, bg="#233247", fg="#8fb8e8",
                      activebackground="#2f3a4d", activeforeground=FG,
                      command=lambda n=name: self._mock(n)
                      ).grid(row=i // 6, column=i % 6, padx=1, pady=1)

        auxf = tk.Frame(self.left_extra, bg=PANEL)
        auxf.pack(fill="x", padx=8, pady=(2, 6))
        self.ctl_field = SliderCtl(auxf, "FIELD STOP", self._k_field,
                                   pct_max=100, length=70)
        self.ctl_cond = SliderCtl(auxf, "CONDENSER", self._k_cond,
                                  pct_max=100, length=70)
        self.ctl_temp = SliderCtl(auxf, "SENSOR °C", self._k_temp,
                                  pct_max=100, length=70)
        self.ctl_z = SliderCtl(auxf, "Z-DRIVE", self._k_z, pct_max=100,
                               length=70)
        self.ctl_bin = SliderCtl(auxf, "BINNING", self._k_bin,
                                 pct_max=100, length=70)
        for c in (self.ctl_field, self.ctl_cond, self.ctl_temp,
                  self.ctl_z, self.ctl_bin):
            c.pack(side="left", expand=True, padx=1)

        # ---- center: viewport + control strip (vertically resizable) ----
        center = tk.Frame(body, bg=BG)
        body.add(center, minsize=320, stretch="always", padx=4, pady=8)
        self.cvpaned = tk.PanedWindow(center, orient="vertical",
                                      bg=EDGE, sashwidth=5,
                                      opaqueresize=True, bd=0)
        self.cvpaned.pack(fill="both", expand=True)
        bezel = tk.Frame(self.cvpaned, bg="#23262e", padx=10, pady=10)
        self.cvpaned.add(bezel, minsize=140, stretch="always")
        inner = tk.Frame(bezel, bg="#05070a", highlightthickness=1,
                         highlightbackground="#0a0d12")
        inner.pack(fill="both", expand=True)
        self.view = tk.Canvas(inner, bg="#05070a", highlightthickness=0)
        self.view.pack(fill="both", expand=True)
        self.view.bind("<Configure>", lambda e: self.render())
        self.view.bind("<MouseWheel>", self._view_wheel)
        self.view.bind("<Button-4>", self._view_wheel)   # X11 scroll up
        self.view.bind("<Button-5>", self._view_wheel)   # X11 scroll down

        # console strip (pro mode)
        self.console = ctk.CTkFrame(self.cvpaned, fg_color=PANEL,
                                    corner_radius=14,
                                    border_width=1, border_color=EDGE)
        self.cvpaned.add(self.console, height=150, minsize=90,
                         stretch="never")
        console = self.console

        # objective turret
        tur = tk.Frame(console, bg=PANEL)
        tur.pack(side="left", fill="y", padx=12, pady=8)
        tk.Label(tur, text="OBJECTIVES", bg=PANEL, fg=DIM,
                 font=F_MICRO).pack()
        btnrow = tk.Frame(tur, bg=PANEL)
        btnrow.pack(pady=4)
        self.obj_btns = {}
        for m in OBJECTIVES:
            b = Btn(btnrow, text=f"{m}x", width=5, bd=0,
                          font=F_TITLE,
                          bg=BTN, fg=FG, activebackground=ACCENT_DIM,
                          activeforeground="#eaf2fb",
                          command=lambda mm=m: self._set_mag(mm))
            b.pack(side="left", padx=2)
            self.obj_btns[m] = b

        acts = tk.Frame(tur, bg=PANEL)
        acts.pack(pady=2)
        self.scan_btn = Btn(acts, text="AUTO SCAN", width=10, bd=0,
                                  font=F_SMALL, bg=BTN,
                                  fg=FG, command=self._toggle_scan)
        self.scan_btn.pack(side="left", padx=2)
        Btn(acts, text="CAPTURE", width=8, bd=0,
                  font=F_SMALL, bg=ACCENT_DIM, fg="#eaf2fb",
                  activebackground=ACCENT, command=self._capture).pack(
            side="left", padx=2)

        # knobs
        kn = tk.Frame(console, bg=PANEL)
        kn.pack(side="left", fill="both", expand=True, padx=8)
        self.ctl_light = SliderCtl(kn, "LIGHT", self._k_light,
                                   pct_max=200, length=130)
        self.ctl_coarse = SliderCtl(kn, "COARSE", self._k_coarse,
                                    pct_max=100, length=130)
        self.ctl_fine = SliderCtl(kn, "FINE", self._k_fine,
                                  pct_max=200, length=130)
        self.ctl_x = SliderCtl(kn, "STAGE X", self._k_x,
                               pct_max=100, length=130, unit="px",
                               signed=True)
        self.ctl_y = SliderCtl(kn, "STAGE Y", self._k_y,
                               pct_max=100, length=130, unit="px",
                               signed=True)
        for ctl in (self.ctl_light, self.ctl_coarse, self.ctl_fine,
                    self.ctl_x, self.ctl_y):
            ctl.pack(side="left", expand=True, padx=4, pady=4)
        self._sync_knobs()

        lampf = tk.Frame(console, bg=PANEL)
        lampf.pack(side="right", fill="y", padx=12)
        self.lamp_btn = Btn(lampf, text="LAMP: ON", width=9, bd=0,
                                  font=F_SMALL,
                                  bg=BTN, fg=AMBER,
                                  command=self._toggle_lamp)
        self.lamp_btn.pack(pady=(18, 4))
        self.origin_btn = Btn(lampf, text="0,0 AT CENTER", width=12, bd=0,
                              font=F_SMALL, bg=BTN2, fg=DIM,
                              command=self._toggle_origin)
        self.origin_btn.pack(pady=(0, 4))
        self.invert_y_btn = Btn(lampf, text="Y AXIS: NORMAL", width=12,
                                bd=0, font=F_SMALL, bg=BTN2, fg=DIM,
                                command=self._toggle_invert_y)
        self.invert_y_btn.pack(pady=(0, 4))
        if self.img_logo_sm:
            tk.Label(lampf, image=self.img_logo_sm, bg=PANEL).pack(pady=4)
        else:
            tk.Label(lampf, text="EVIDENT\nLS-Demo", bg=PANEL, fg="#3a4150",
                     font=("Segoe UI", 7)).pack()

        # simple-mode control bar (hidden in pro mode)
        self.simple_bar = ctk.CTkFrame(self.cvpaned, fg_color=PANEL,
                                       corner_radius=14, border_width=1,
                                       border_color=EDGE)
        self.cvpaned.add(self.simple_bar, height=96, minsize=70,
                         stretch="never")
        sb = self.simple_bar
        self.simple_obj_btns = {}   # objectives live in Zoom & Stage panel
        brow = tk.Frame(sb, bg=PANEL)
        brow.pack(fill="x", padx=8, pady=(10, 10))
        self.btn_scan_simple = Btn(
            brow, text="Start Scan", height=2, bd=0,
            font=("Segoe UI", 12, "bold"), bg=ACCENT, fg=ON_ACCENT,
            activebackground=ACCENT_HOVER, activeforeground=ON_ACCENT,
            command=self._simple_scan)
        self.btn_scan_simple.pack(side="left", expand=True, padx=3)
        Btn(brow, text="Capture Image", height=2, bd=0,
                  font=("Segoe UI", 12, "bold"), bg=BTN, fg=FG,
                  activebackground=ACCENT_HOVER,
                  activeforeground=ON_ACCENT,
                  command=self._capture).pack(side="left", expand=True,
                                              padx=3)
        Btn(brow, text="Open Captures", height=2, bd=0,
                  font=("Segoe UI", 12, "bold"), bg=BTN, fg=FG,
                  activebackground=ACCENT_DIM,
                  activeforeground="#eaf2fb",
                  command=self._open_simple_captures
                  ).pack(side="left", expand=True, padx=3)
        Btn(brow, text="Pro Mode", height=2, bd=0,
                  font=("Segoe UI", 12, "bold"), bg=ACCENT_DIM,
                  fg="#eaf2fb", activebackground=ACCENT,
                  activeforeground=ON_ACCENT,
                  command=lambda: self._set_ui("pro")
                  ).pack(side="left", expand=True, padx=3)

        # ---- right panel: captures + tools (vertically resizable) ----
        self.right = ctk.CTkFrame(body, width=230, fg_color=PANEL,
                                  corner_radius=14, border_width=1,
                                  border_color=EDGE)
        right = self.right
        body.add(right, minsize=190, stretch="always", padx=8, pady=8)
        self.right_paned = tk.PanedWindow(right, orient="vertical",
                                          bg=EDGE, sashwidth=4,
                                          opaqueresize=True, bd=0)
        self.right_paned.pack(fill="both", expand=True)
        rtop = tk.Frame(self.right_paned, bg=PANEL)
        self.right_paned.add(rtop, minsize=110, stretch="always")
        rbot = tk.Frame(self.right_paned, bg=PANEL)
        self.right_paned.add(rbot, minsize=170, stretch="always")
        self._section(rtop, "Captures")
        self.cap_list = tk.Listbox(rtop, bg=FIELD, fg=FG,
                                   selectbackground=ACCENT_DIM,
                                   highlightthickness=0, bd=0,
                                   font=F_BODY, activestyle="none",
                                   height=8)
        self.cap_list.pack(fill="both", expand=True, padx=8, pady=4)
        self.cap_list.insert("end", "  No captures yet — press Capture Image")
        brow = tk.Frame(rtop, bg=PANEL)
        brow.pack(fill="x", padx=8, pady=4)
        Btn(brow, text="OPEN", width=8, bd=0, bg=ACCENT_DIM,
                  fg="#eaf2fb", command=self._open_capture).pack(side="left")
        Btn(brow, text="CLEAR", width=8, bd=0, bg=BTN, fg=FG,
                  command=self._clear_captures).pack(side="left", padx=4)

        # histogram (mock)
        self._section(rbot, "Histogram")
        self.hist = tk.Canvas(rbot, width=206, height=54, bg=FIELD,
                              highlightthickness=0)
        self.hist.pack(padx=10, pady=(0, 4))
        self.hist.bind("<Configure>", lambda e: self._draw_hist())
        self._draw_hist()

        # export (mock)
        self._section(rbot, "Export")
        exf = tk.Frame(rbot, bg=PANEL)
        exf.pack(fill="x", padx=8, pady=(0, 4))
        for i, fmt in enumerate(("PNG", "TIFF", "JPEG")):
            Btn(exf, text=fmt, width=6, bd=0, bg=BTN2, fg=DIM,
                      font=F_MICRO,
                      command=lambda f=fmt: self._mock(f"EXPORT {f}")
                      ).grid(row=0, column=i, padx=1)

        # presets (mock)
        self._section(rbot, "Presets")
        pf = tk.Frame(rbot, bg=PANEL)
        pf.pack(fill="x", padx=8, pady=(0, 8))
        Btn(pf, text="SAVE", width=7, bd=0, bg=BTN2, fg=DIM,
                  font=F_MICRO,
                  command=lambda: self._mock("SAVE PRESET")).pack(side="left")
        Btn(pf, text="LOAD", width=7, bd=0, bg=BTN2, fg=DIM,
                  font=F_MICRO,
                  command=lambda: self._mock("LOAD PRESET")).pack(
            side="left", padx=3)
        Btn(pf, text="CAL", width=5, bd=0, bg=BTN2, fg=DIM,
                  font=F_MICRO,
                  command=lambda: self._mock("CALIBRATE")).pack(side="left")

        # camera controls (mock)
        self._section(rbot, "Camera")
        cam = tk.Frame(rbot, bg=PANEL)
        cam.pack(fill="x", padx=8, pady=(0, 4))
        self.ctl_exp = SliderCtl(cam, "EXPOSURE", self._k_exp,
                                 pct_max=100, length=60)
        self.ctl_gain = SliderCtl(cam, "GAIN", self._k_gain,
                                  pct_max=100, length=60)
        self.ctl_wb = SliderCtl(cam, "WB TEMP", self._k_wb,
                                pct_max=100, length=60)
        for c in (self.ctl_exp, self.ctl_gain, self.ctl_wb):
            c.pack(side="left", expand=True, padx=1)

        # detector / readout (mock)
        self._section(rbot, "Detector")
        det = tk.Frame(rbot, bg=PANEL)
        det.pack(fill="x", padx=8, pady=(0, 8))
        for i, name in enumerate(("sCMOS", "CCD", "EMCCD", "PMT")):
            Btn(det, text=name, width=6, bd=0, bg=BTN2, fg=DIM,
                      font=F_MICRO,
                      command=lambda n=name: self._mock(f"DET {n}")
                      ).grid(row=0, column=i, padx=1)

        # status bar — tabular mono readout, in-place feedback
        self.status = tk.Label(r, text="", bg=HDR, fg=DIM,
                               font=F_MONO, anchor="w")
        self.status.pack(fill="x", side="bottom")

        self._set_ui(self.ui_mode)

    def _section(self, parent, text):
        tk.Label(parent, text=text, bg=PANEL, fg=DIM,
                 font=F_CAP).pack(anchor="w", padx=12, pady=(10, 2))

    def _led(self, parent, color):
        c = tk.Canvas(parent, width=12, height=12, bg=HDR,
                      highlightthickness=0)
        c.pack(side="right", padx=4)
        c.create_oval(2, 2, 10, 10, fill=color, outline="#000")
        return c

    # ------------------------------------------------------------- state

    def _world(self):
        """(width, height) of the current specimen/scan in world units."""
        if self.mode == "scan" and self.scan_img is not None:
            return self.scan_img.size
        return WORLD_W, WORLD_H

    def _load_scan(self):
        path = self.scan_files[self.scan_i][1]
        if self.scan_img is not None and self._scan_path == path:
            return
        self._scan_path = path
        img = Image.open(path)
        img.load()
        img.thumbnail((2560, 2560), Image.LANCZOS)
        self.scan_img = img
        t = img.copy()
        t.thumbnail((200, 140), Image.LANCZOS)
        self.scan_thumb = ImageTk.PhotoImage(t)

    def _on_slide(self, e=None):
        sel = self.slide_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx == self.slide_idx:
            return
        total = (self.n_spec + len(self.scan_files)
                 + (1 if self._sep_idx >= 0 else 0))
        if idx >= total or idx == self._sep_idx:
            return  # separator row
        self.slide_idx = idx
        self.state["focus"] = 0.5
        self.zoom = 1.0
        self.focus_base = 0.5
        self.fine_val = 1.0
        if idx < self.n_spec:
            self.mode = "spec"
            self.state["mag"] = 10
        else:
            self.mode = "scan"
            self.scan_i = idx - self.n_spec - (1 if self._sep_idx >= 0 else 0)
            self._load_scan()
            self.state["mag"] = 4
        W, H = self._world()
        self.state["stage_x"] = W / 2
        self.state["stage_y"] = H / 2
        self._sync_knobs()
        self._update_slide_info()
        self.render()

    def _update_slide_info(self):
        if self.mode == "scan":
            label, path = self.scan_files[self.scan_i]
            self.slide_info.config(
                text=f"{label}\nImage of the Year winner\n"
                     f"{os.path.basename(path)}")
            return
        name, stain, desc, _, _bg = self.slides[self.slide_idx]
        self.slide_info.config(
            text=f"{name}\nStain: {stain}\n{desc}")

    def _set_mag(self, m):
        self.state["mag"] = m
        self.zoom = 1.0
        self._sync_zoom_win()
        for mm, b in self.obj_btns.items():
            b.config(bg=ACCENT_DIM if mm == m else BTN,
                     fg="#eaf2fb" if mm == m else FG)
        for mm, b in self.simple_obj_btns.items():
            b.config(bg=ACCENT_DIM if mm == m else BTN,
                     fg="#eaf2fb" if mm == m else FG)
        self.render()

    def _k_light(self, v):
        self.state["light"] = v  # percent, 0-200
        self.render()

    def _k_coarse(self, v):
        self.focus_base = v / 100.0
        self._apply_focus()

    def _k_fine(self, v):
        self.fine_val = v / 100.0  # 0..2, 1.0 = neutral
        self._apply_focus()

    def _apply_focus(self):
        self.state["focus"] = clamp(self.focus_base + (self.fine_val - 1.0) * 0.3,
                                    0, 1)
        self.render()

    def _k_x(self, v):
        # center origin: v is signed offset (+=right); topleft: v is px from left
        W, _H = self._world()
        x = W / 2 + v if self.stage_origin == "center" else v
        self.state["stage_x"] = clamp(x, 0.0, W)
        self.render()

    def _k_y(self, v):
        # -=up, +=down normally; INVERT Y flips the axis direction.
        # Image y grows downward, so stage_y = H/2 + s*(axis - H/2)
        # with s=+1 normal / -1 inverted works for both origins.
        _W, H = self._world()
        s = -1.0 if self.invert_y else 1.0
        if self.stage_origin == "center":
            y = H / 2 + s * v
        else:
            y = H / 2 + s * (v - H / 2)
        self.state["stage_y"] = clamp(y, 0.0, H)
        self.render()

    def _toggle_invert_y(self):
        self.invert_y = not self.invert_y
        self.invert_y_btn.config(
            text="Y AXIS: INVERTED" if self.invert_y else "Y AXIS: NORMAL",
            fg=ACCENT if self.invert_y else DIM)
        if getattr(self, "sz_iy_btn", None) is not None:
            self.sz_iy_btn.config(
                text="Y INVERTED" if self.invert_y else "Y AXIS",
                fg=ACCENT if self.invert_y else DIM)
        self._sync_knobs()
        self.render()

    def _toggle_origin(self):
        self.stage_origin = ("topleft" if self.stage_origin == "center"
                             else "center")
        active = self.stage_origin == "topleft"
        self.origin_btn.config(
            text=("0,0 AT TOP LEFT" if active else "0,0 AT CENTER"),
            fg=ACCENT if active else DIM)
        if getattr(self, "sz_origin_btn", None) is not None:
            self.sz_origin_btn.config(
                text="0,0 TOP LEFT" if active else "0,0 CENTER",
                fg=ACCENT if active else DIM)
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
        self._sync_zoom_win()

    def _sync_stage_pair(self, cx, cy):
        """Push current stage position into any X/Y slider pair,
        honoring the origin and Y-invert settings."""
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

    def _sync_zoom_win(self):
        """Refresh the simple-mode Zoom & Stage panel controls."""
        if getattr(self, "sz_x", None) is None:
            return
        self._sync_stage_pair(self.sz_x, self.sz_y)
        for mm, b in self.sz_obj_btns.items():
            active = mm == self.state["mag"]
            b.config(fg_color=ACCENT_DIM if active else BTN2,
                     text_color="#eaf2fb" if active else FG)
        self.sz_zlbl.config(text=f"{self.zoom:.2f}x")
        active = self.stage_origin == "topleft"
        self.sz_origin_btn.config(
            text="0,0 TOP LEFT" if active else "0,0 CENTER",
            fg=ACCENT if active else DIM)
        self.sz_iy_btn.config(
            text="Y INVERTED" if self.invert_y else "Y AXIS",
            fg=ACCENT if self.invert_y else DIM)

    def _set_img_mode(self, m):
        self.state["img_mode"] = m
        for mm, b in self.mode_btns.items():
            b.config(bg=ACCENT_DIM if mm == m else BTN,
                     fg="#eaf2fb" if mm == m else FG)
        self.render()

    def _mock(self, name):
        if name in self.mocks:
            self.mocks.discard(name)
        else:
            self.mocks.add(name)
        self.render()

    def _k_field(self, v):
        self.mocks.add("FIELD STOP")
        self.render()

    def _k_cond(self, v):
        self.mocks.add("CONDENSER")
        self.render()

    def _k_temp(self, v):
        self.mocks.add("SENSOR TEMP")
        self.render()

    def _k_z(self, v):
        self.mocks.add("Z-DRIVE")
        self.render()

    def _k_bin(self, v):
        self.mocks.add("BINNING")
        self.render()

    def _k_exp(self, v):
        self.mocks.add("EXPOSURE")
        self.render()

    def _k_gain(self, v):
        self.mocks.add("GAIN")
        self.render()

    def _k_wb(self, v):
        self.mocks.add("WB TEMP")
        self.render()

    def _draw_hist(self):
        cv = self.hist
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 10 or h < 10:
            return
        rng = random.Random(7)
        for i in range(24):
            bh = rng.randint(4, h - 6)
            x0 = 4 + i * (w - 8) / 24
            x1 = 4 + (i + 1) * (w - 8) / 24 - 2
            cv.create_rectangle(x0, h - bh, x1, h - 2,
                                fill="#2f6a58", outline="")

    def _set_ui(self, mode):
        self.ui_mode = mode
        pro = mode == "pro"
        self.btn_simple.config(bg=BTN if pro else ACCENT,
                               fg=FG if pro else ON_ACCENT)
        self.btn_pro.config(bg=ACCENT if pro else BTN,
                            fg=ON_ACCENT if pro else FG)
        if pro:
            self.left_paned.paneconfigure(self.left_extra, hide=False)
            self.body.paneconfigure(self.right, hide=False)
            self.cvpaned.paneconfigure(self.console, hide=False)
            self.cvpaned.paneconfigure(self.simple_bar, hide=True)
            self.simple_zoom.pack_forget()
        else:
            self.left_paned.paneconfigure(self.left_extra, hide=True)
            self.body.paneconfigure(self.right, hide=True)
            self.cvpaned.paneconfigure(self.console, hide=True)
            self.cvpaned.paneconfigure(self.simple_bar, hide=False)
            self.simple_zoom.pack(fill="x", padx=8, pady=(4, 0))
        self.root.update_idletasks()
        self.render()

    def _open_simple_captures(self):
        SimpleCaptures(self.root, self)

    # -------------------------------------------------- mock scan animation

    def _simple_scan(self):
        if self._scan_anim_t >= 0:
            self._scan_anim_t = -1
            self.view.delete("scanfx")
            self.btn_scan_simple.config(text="Start Scan", bg=ACCENT,
                                        fg=ON_ACCENT)
            self.status.config(text="Scan cancelled")
            return
        self._scan_anim_t = 0.0
        self.btn_scan_simple.config(text="Stop Scan", bg=RED, fg="#fff")
        self._scan_anim_tick()

    def _scan_anim_tick(self):
        if self._scan_anim_t < 0:
            return
        self._scan_anim_t += 0.04
        t = self._scan_anim_t
        if t >= 1.0:
            self.view.delete("scanfx")
            self._scan_anim_t = -1
            self.btn_scan_simple.config(text="Start Scan", bg=ACCENT,
                                        fg=ON_ACCENT)
            self.status.config(
                text="Scan complete — open Captures to view results")
            return
        # sweeping scan line + progress
        w = self.view.winfo_width()
        h = self.view.winfo_height()
        if w > 10 and h > 10:
            y = t * h
            self.view.delete("scanfx")
            self.view.create_line(0, y, w, y, fill=ACCENT, width=3,
                                  tags="scanfx")
            self.view.create_rectangle(0, max(0, y - 14), w,
                                       min(h, y + 14), outline="",
                                       fill=ACCENT, stipple="gray75",
                                       tags="scanfx")
        pct = int(t * 100)
        self.status.config(
            text=f"Scanning slide… {pct}%   (mock scan in progress)")
        self.root.after(50, self._scan_anim_tick)

    def _toggle_lamp(self):
        self.state["lamp"] = not self.state["lamp"]
        self.lamp_btn.config(text="LAMP: ON" if self.state["lamp"] else "LAMP: OFF",
                             fg=AMBER if self.state["lamp"] else DIM)
        self.render()

    def _center(self):
        W, H = self._world()
        self.state["stage_x"] = W / 2
        self.state["stage_y"] = H / 2
        self._sync_knobs()
        self.render()

    def _view_wheel(self, e):
        """Scroll wheel over the viewport or slide map = digital zoom."""
        d = getattr(e, "delta", 0)
        if d == 0 and getattr(e, "num", 0):      # X11 Button-4/5
            d = 120 if e.num == 4 else -120
        f = 1.12 if d > 0 else 1 / 1.12
        self.zoom = clamp(self.zoom * f, 0.4, 10.0)
        self._sync_zoom_win()
        self.render()

    def _zoom_by(self, f):
        self.zoom = clamp(self.zoom * f, 0.4, 10.0)
        self._sync_zoom_win()
        self.render()

    def _zoom_reset(self):
        self.zoom = 1.0
        self._sync_zoom_win()
        self.render()

    def _mini_click(self, e):
        w = max(self.mini.winfo_width(), 1)
        h = max(self.mini.winfo_height(), 1)
        W, H = self._world()
        if self.mode == "scan" and self.scan_thumb is not None:
            tw, th = self.scan_thumb.width(), self.scan_thumb.height()
            ox, oy = (w - tw) // 2, (h - th) // 2
            sx, sy = tw / W, th / H
            wx = (e.x - ox) / sx
            wy = (e.y - oy) / sy
        else:
            wx = e.x / w * W
            wy = e.y / h * H
        self.state["stage_x"] = clamp(wx, 0, W)
        self.state["stage_y"] = clamp(wy, 0, H)
        self._sync_knobs()
        self.render()

    # ------------------------------------------------------------- scan

    def _toggle_scan(self):
        self.scanning = not self.scanning
        if self.scanning:
            self.scan_btn.config(text="STOP", bg=RED)
            self.scan_step_i = 0
            self._scan_tick()
        else:
            self.scan_btn.config(text="AUTO SCAN", bg=BTN)

    def _scan_tick(self):
        if not self.scanning:
            return
        mag = self.state["mag"]
        W, H = self._world()
        if self.mode == "scan":
            fov_w = SCAN_FOV[mag] * W
        else:
            fov_w = FOV[mag]
        # estimate viewport aspect ~1.4
        row_h = fov_w * 1.4 * 0.85
        step = fov_w * 0.85
        cols = max(1, int(W / step))
        rows = max(1, int(H / row_h))
        i = self.scan_step_i
        col, row = i % cols, i // cols
        x = min((col + 0.5) * step, W)
        y = min((row + 0.5) * row_h, H)
        if (row % 2) == 1:
            x = W - x
        self.state["stage_x"] = x
        self.state["stage_y"] = y
        self._sync_knobs()
        self.render()
        self.scan_step_i += 1
        if self.scan_step_i >= cols * rows:
            self._toggle_scan()
        else:
            self.root.after(60, self._scan_tick)

    # ------------------------------------------------------------- capture

    def _capture(self):
        st = dict(self.state)
        if self.mode == "scan":
            label = (f"{self.scan_files[self.scan_i][0]} · "
                     f"{self.state['mag']}x · #{len(self.captures) + 1}")
            payload = ("scan", self.scan_img)
        else:
            label = (f"{self.slides[self.slide_idx][0]} · "
                     f"{self.state['mag']}x · #{len(self.captures) + 1}")
            payload = ("spec", self.shapes(), self.slides[self.slide_idx][4])
        self.captures.append((label, st, payload))
        if len(self.captures) == 1:
            self.cap_list.delete(0, "end")  # remove empty-state hint
        self.cap_list.insert("end", label)
        self.cap_list.see("end")

    def _open_capture(self):
        sel = self.cap_list.curselection()
        if not sel or sel[0] >= len(self.captures):
            return
        label, st, payload = self.captures[sel[0]]
        CaptureWindow(self.root, label, st, payload)

    def _clear_captures(self):
        self.captures.clear()
        self.cap_list.delete(0, "end")
        self.cap_list.insert("end", "  No captures yet — press Capture Image")

    # ------------------------------------------------------------- render

    def shapes(self):
        if self.mode != "spec":
            return []
        return self.slides[self.slide_idx][3]

    def render(self):
        st = self.state
        if self.mode == "scan" and self.scan_img is not None:
            draw_scan(self.view, st, self.scan_img, zoom=self.zoom,
                      ui=True)
            fov_txt = f"{SCAN_FOV[st['mag']] * 100:.0f}% of frame"
        elif self.slides:
            draw_scene(self.view, st, self.shapes(), ui=True,
                       bg=self.slides[self.slide_idx][4])
            fov_txt = f"FOV {FOV[st['mag']]:.0f} µm"
        else:
            self.view.delete("all")
            fov_txt = ""
        self._draw_mini()
        ztxt = f"  ·  {self.zoom:.1f}x dig" if self.zoom != 1.0 else ""
        self.mag_label.config(text=f"{st['mag']}x  ·  {fov_txt}{ztxt}")
        Wd, Hd = self._world()
        sy_sign = -1.0 if self.invert_y else 1.0
        if self.stage_origin == "center":
            sx = st["stage_x"] - Wd / 2
            sy = sy_sign * (st["stage_y"] - Hd / 2)
            pos = f"X {sx:+.0f}  Y {sy:+.0f}"
        else:
            pos = (f"X {st['stage_x']:.0f}  "
                   f"Y {Hd / 2 + sy_sign * (st['stage_y'] - Hd / 2):.0f}")
        self.state_lbl.config(
            text=(f"{st.get('img_mode', 'bf').upper()} · "
                  f"Light {st['light']:.0f}% · {pos}"))
        self.stage_lbl.config(text=pos)
        slide_name = (self.scan_files[self.scan_i][0]
                      if self.mode == "scan" and self.scan_files
                      else (self.slides[self.slide_idx][0]
                            if self.slides else "—"))
        self.status.config(
            text=(f"Objective {st['mag']}x   |   Focus {st['focus'] * 100:.0f}%   "
                  f"|   Light {st['light']:.0f}%   |   Lamp "
                  f"{'ON' if st['lamp'] else 'OFF'}   |   Mode: "
                  f"{st.get('img_mode', 'bf').upper()}   |   Slide: "
                  f"{slide_name}   |   "
                  + ("SCANNING…" if self.scanning else
                     "Drag slide map to move stage · Scroll on captures to zoom")
                  + ("   |   " + ", ".join(sorted(self.mocks))
                     if self.mocks else "")))

    def _draw_mini(self):
        cv = self.mini
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 10 or h < 10:
            return
        cv.create_rectangle(1, 1, w - 1, h - 1, fill="#0a0c10",
                            outline=EDGE)
        st = self.state
        mag = st["mag"]
        W, H = self._world()
        if self.mode == "scan" and self.scan_thumb is not None:
            tw, th = self.scan_thumb.width(), self.scan_thumb.height()
            ox, oy = (w - tw) // 2, (h - th) // 2
            cv.create_image(ox, oy, image=self.scan_thumb, anchor="nw")
            fw = SCAN_FOV[mag] * W
        else:
            ox = oy = 0
            tw, th = w, h
            shapes = self.shapes()
            for s in shapes:
                px = s["x"] / W * w
                py = s["y"] / H * h
                cv.create_rectangle(px - 0.5, py - 0.5, px + 0.5, py + 0.5,
                                    fill="#3a4a55", outline="")
            fw = FOV[mag]
        # viewport rectangle
        fov_h = fw * h / w
        cx = clamp(st["stage_x"], fw / 2, W - fw / 2)
        cy = clamp(st["stage_y"], fov_h / 2, H - fov_h / 2)
        if self.mode == "scan" and self.scan_thumb is not None:
            sx = tw / W
            sy = th / H
        else:
            sx = w / W
            sy = h / H
        vx = ox + (cx - fw / 2) * sx
        vy = oy + (cy - fov_h / 2) * sy
        vw = fw * sx
        vh = fov_h * sy
        cv.create_rectangle(vx, vy, vx + vw, vy + vh,
                            outline=ACCENT, width=1)

    def _first_resize(self):
        # force initial layout sizes to settle, then redraw
        self.root.update_idletasks()
        self.render()


class CaptureWindow(ctk.CTkToplevel):
    """Zoomable / pannable viewer for a captured scene."""

    def __init__(self, master, label, state, payload):
        super().__init__(master)
        self.title(f"Capture — {label}")
        self.geometry("860x620")
        self.minsize(480, 380)
        self.resizable(True, True)
        self.configure(bg=BG)
        self.st = dict(state)
        self.kind = payload[0]
        if self.kind == "scan":
            self.img = payload[1]
            self.shapes = None
            self.bg = None
        else:
            self.img = None
            self.shapes = payload[1]
            self.bg = payload[2]
        self.zoom = 1.0
        self._drag = None

        bar = tk.Frame(self, bg=PANEL, height=36)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        logo = _load_logo("evident-logo-secondary-rgb-rev.png", 95)
        if logo:
            self._logo_img = logo
            tk.Label(bar, image=logo, bg=PANEL).pack(side="left", padx=10)
        tk.Label(bar, text=f"{label}   ·   drag to pan · scroll to zoom",
                 bg=PANEL, fg=DIM, font=F_CAP).pack(side="left", padx=10)
        Btn(bar, text="CLOSE", bg=BTN, fg=FG, bd=0,
                  command=self.destroy).pack(side="right", padx=8, pady=6)

        self.cv = tk.Canvas(self, bg="#05070a", highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Configure>", lambda e: self.draw())
        self.cv.bind("<MouseWheel>", self._wheel)
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._move)
        self.cv.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None))
        self.draw()

    def draw(self):
        if self.kind == "scan":
            draw_scan(self.cv, self.st, self.img, zoom=self.zoom)
        else:
            draw_scene(self.cv, self.st, self.shapes, zoom=self.zoom,
                       bg=self.bg)

    def _fov_w(self):
        if self.kind == "scan":
            return SCAN_FOV[self.st["mag"]] * self.img.size[0] / self.zoom
        return FOV[self.st["mag"]] / self.zoom

    def _wheel(self, e):
        f = 1.12 if e.delta > 0 else 1 / 1.12
        self.zoom = clamp(self.zoom * f, 0.4, 10.0)
        self.draw()

    def _press(self, e):
        self._drag = (e.x, e.y)

    def _move(self, e):
        if not self._drag:
            return
        w = self.cv.winfo_width()
        ppm = w / self._fov_w()
        dx = (self._drag[0] - e.x) / ppm
        dy = (self._drag[1] - e.y) / ppm
        self._drag = (e.x, e.y)
        self.st["stage_x"] += dx
        self.st["stage_y"] += dy
        self.draw()


class SimpleCaptures(ctk.CTkToplevel):
    """Novice-friendly capture gallery: double-click to open."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.title("Captured Images")
        self.geometry("460x420")
        self.minsize(340, 300)
        self.resizable(True, True)
        self.configure(bg=BG)
        tk.Label(self, text="Captured Images", bg=BG, fg=FG,
                 font=F_DISPLAY).pack(pady=(14, 6))
        self.lst = tk.Listbox(self, bg=FIELD, fg=FG,
                              selectbackground=ACCENT_DIM,
                              selectforeground="#eaf2fb",
                              highlightthickness=0, bd=0,
                              font=("Segoe UI", 11), activestyle="none")
        self.lst.pack(fill="both", expand=True, padx=20, pady=6)
        for label, _st, _p in app.captures:
            self.lst.insert("end", label)
        self.lst.bind("<Double-Button-1>", self._open)
        Btn(self, text="Close", bg=BTN, fg=FG, bd=0,
                  font=F_HEAD, padx=20,
                  command=self.destroy).pack(pady=12)
        if not app.captures:
            self.lst.insert("end", "  No captures yet — press Capture Image")

    def _open(self, e=None):
        sel = self.lst.curselection()
        if not sel or not self.app.captures:
            return
        label, st, payload = self.app.captures[sel[0]]
        CaptureWindow(self, label, st, payload)


def main():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    root = ctk.CTk()
    MicroscopeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
