"""Tiny vector animation engine for IN THIS TOWN (pycairo).

World space is the 1080x1920 frame at zoom 1; a camera (zoom + centre) maps world -> screen,
so close-ups stay crisp. Characters are drawn in their own unit space (u = 1 stud) and scaled.
"""
from __future__ import annotations

import math
import random

import cairo

W, H = 1080, 1920
OUT = (0.10, 0.08, 0.10)


# ---------------------------------------------------------------- basics
def hexc(h: str, k: float = 1.0) -> tuple:
    h = h.lstrip("#")
    return tuple(min(1.0, int(h[i:i + 2], 16) / 255 * k) for i in (0, 2, 4))


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(p):
    p = clamp(p)
    return p * p * (3 - 2 * p)


def back(p):  # ease-out-back: overshoot for squash-and-stretch
    p = clamp(p)
    c = 1.9
    return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2


def lerp(a, b, p):
    return a + (b - a) * p


def prog(t, t0, dur):
    return clamp((t - t0) / dur) if dur > 0 else float(t >= t0)


def cam(cr, z=1.0, cx=W / 2, cy=H / 2, rot=0.0):
    cr.identity_matrix()
    cr.translate(W / 2, H / 2)
    cr.rotate(rot)
    cr.scale(z, z)
    cr.translate(-cx, -cy)


def fill(cr, c, a=1.0):
    cr.set_source_rgba(*c, a)


def rr(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def poly(cr, pts, c, a=1.0, lw=0.0, oc=OUT):
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    cr.close_path()
    fill(cr, c, a)
    if lw:
        cr.fill_preserve()
        cr.set_line_width(lw)
        fill(cr, oc, 0.85 * a)
        cr.stroke()
    else:
        cr.fill()


def rect(cr, x, y, w, h, c, a=1.0, lw=0.0, r=0.0):
    if r:
        rr(cr, x, y, w, h, r)
    else:
        cr.rectangle(x, y, w, h)
    fill(cr, c, a)
    if lw:
        cr.fill_preserve()
        cr.set_line_width(lw)
        fill(cr, OUT, 0.85 * a)
        cr.stroke()
    else:
        cr.fill()


def circle(cr, x, y, r, c, a=1.0, lw=0.0):
    cr.new_sub_path()
    cr.arc(x, y, r, 0, 2 * math.pi)
    fill(cr, c, a)
    if lw:
        cr.fill_preserve()
        cr.set_line_width(lw)
        fill(cr, OUT, 0.85 * a)
        cr.stroke()
    else:
        cr.fill()


def ellipse(cr, x, y, rx, ry, c, a=1.0, lw=0.0):
    cr.save()
    cr.translate(x, y)
    cr.scale(rx, ry)
    cr.new_sub_path()
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()
    fill(cr, c, a)
    if lw:
        cr.fill_preserve()
        cr.set_line_width(lw)
        fill(cr, OUT, 0.85)
        cr.stroke()
    else:
        cr.fill()


def line(cr, x0, y0, x1, y1, c, lw, a=1.0):
    cr.move_to(x0, y0)
    cr.line_to(x1, y1)
    cr.set_line_width(lw)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    fill(cr, c, a)
    cr.stroke()


def box(cr, x, y, w, h, c, d=None, lw=3.0, r=0.0, a=1.0):
    """Pseudo-3D block: front face plus a darker right side and lighter top (Roblox-ish)."""
    d = d if d is not None else min(w, h) * 0.16
    dy = d * 0.6
    poly(cr, [(x + w, y), (x + w + d, y - dy), (x + w + d, y + h - dy), (x + w, y + h)], tuple(v * 0.72 for v in c), a, lw)
    poly(cr, [(x, y), (x + d, y - dy), (x + w + d, y - dy), (x + w, y)], tuple(min(1, v * 1.15) for v in c), a, lw)
    rect(cr, x, y, w, h, c, a, lw, r)


def sky(cr, top, bottom, y0=-2000, y1=2000):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgb(0, *top)
    g.add_color_stop_rgb(1, *bottom)
    cr.rectangle(-3000, y0 - 2000, 7000, y1 - y0 + 4000)
    cr.set_source(g)
    cr.fill()


def screen_fill(cr, c, a, op=cairo.OPERATOR_OVER):
    cr.save()
    cr.identity_matrix()
    cr.set_operator(op)
    cr.rectangle(0, 0, W, H)
    fill(cr, c, a)
    cr.fill()
    cr.restore()


TINTS = {
    "day": None,
    "golden": [((1.0, 0.86, 0.66), 1, cairo.OPERATOR_MULTIPLY), ((1.0, 0.65, 0.25), 0.10, cairo.OPERATOR_OVER)],
    "grey": [((0.80, 0.83, 0.90), 1, cairo.OPERATOR_MULTIPLY)],
    "night": [((0.30, 0.38, 0.62), 1, cairo.OPERATOR_MULTIPLY)],
    "dawn": [((1.0, 0.86, 0.76), 1, cairo.OPERATOR_MULTIPLY), ((1.0, 0.55, 0.35), 0.10, cairo.OPERATOR_OVER)],
}


def tint(cr, kind):
    for c, a, op in TINTS.get(kind) or []:
        screen_fill(cr, c, a, op)


def vignette(cr, a=0.35):
    cr.save()
    cr.identity_matrix()
    g = cairo.RadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 0.75)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, a)
    cr.rectangle(0, 0, W, H)
    cr.set_source(g)
    cr.fill()
    cr.restore()


# ---------------------------------------------------------------- characters
SKIN = hexc("#F7CF86")
C = {k: hexc(v) for k, v in {
    "lime": "#9BE22D", "lime_hat": "#A8EC3A", "black": "#232326", "brown": "#6B4226", "navy": "#1F3A6B",
    "khaki": "#C8AD7F", "auburn": "#A0412D", "pink": "#FF5FA2", "white": "#F7F7F7", "jeans": "#8EC5F0",
    "suit": "#1D1D22", "red": "#D62839", "grey": "#A0A0A6", "orange": "#F28C28", "blue": "#2F6FD6",
    "purple": "#8A4FD8", "skirt": "#FF8FC4", "blond": "#F2D04B", "dkjeans": "#3D6FB6", "yellow": "#FFD31A",
    "boots": "#FF6FB1", "leggings": "#7FB2E5", "shoe": "#3A2A1E", "green": "#3FAE5A", "teal": "#2AB3A6",
}.items()}

CHARS = {
    "kid": dict(shirt=C["lime"], torso="tee", sleeves="short", pants=C["black"], shoes=C["black"], hair="alien"),
    "dad": dict(shirt=C["navy"], torso="polo", sleeves="short", pants=C["khaki"], shoes=C["shoe"], hair="flat",
                hair_c=C["brown"], extras=["mustache"]),
    "mom": dict(shirt=C["pink"], torso="cardigan", sleeves="long", pants=C["jeans"], shoes=C["white"], hair="long",
                hair_c=C["auburn"], extras=["lashes", "lips"]),
    "mom2": dict(shirt=C["pink"], torso="cardigan", sleeves="long", pants=C["jeans"], shoes=C["white"], hair="bowl",
                 hair_c=C["auburn"], extras=["lashes", "lips"]),
    "mayor": dict(shirt=C["suit"], torso="suit", sleeves="long", pants=C["suit"], shoes=C["black"], hair="slick",
                  hair_c=C["grey"], extras=["handlebar"]),
    "hw": dict(shirt=C["orange"], torso="hoodie", sleeves="long", pants=C["blue"], shoes=C["white"], hair="cap",
               hair_c=C["red"], legs="shorts", extras=["freckles"]),
    "ava": dict(shirt=C["purple"], torso="star", sleeves="short", pants=SKIN, shoes=C["purple"], hair="buns",
                hair_c=C["black"], legs="skirt", extras=["cheeks"]),
    "leo": dict(shirt=C["red"], torso="stripes", sleeves="short", pants=C["dkjeans"], shoes=C["red"], hair="spiky",
                hair_c=C["blond"], extras=["gap"]),
    "mia": dict(shirt=C["yellow"], torso="raincoat", sleeves="long", pants=C["leggings"], shoes=C["boots"],
                hair="pigtails", hair_c=C["brown"], legs="boots"),
    # background townsfolk
    "n1": dict(shirt=C["green"], torso="tee", sleeves="short", pants=C["grey"], shoes=C["black"], hair="flat",
               hair_c=hexc("#2B2B2B")),
    "n2": dict(shirt=C["teal"], torso="tee", sleeves="long", pants=C["navy"], shoes=C["white"], hair="long",
               hair_c=hexc("#E0B04A")),
    "n3": dict(shirt=C["orange"], torso="tee", sleeves="short", pants=C["dkjeans"], shoes=C["shoe"], hair="flat",
               hair_c=hexc("#C0C0C0")),
    "n4": dict(shirt=hexc("#FF7AA8"), torso="tee", sleeves="short", pants=C["black"], shoes=C["white"], hair="buns",
               hair_c=hexc("#5A3A1E")),
}

EXPR = {
    "neutral": ("normal", None, "smile_s"), "smile": ("normal", None, "smile"), "happy": ("normal", "up", "open"),
    "forced": ("wide", "up", "teeth"), "shocked": ("wide", "up", "big_o"), "worried": ("normal", "worried", "wobble"),
    "smirk": ("half", "one", "smirk"), "skeptic": ("normal", "one", "flat"), "strain": ("squeeze", "angry", "teeth"),
    "relieved": ("closed", None, "smile"), "proud": ("closed", "up", "smile"), "sheepish": ("normal", "worried", "smile"),
    "thoughtful": ("side", "one", "flat"), "angry": ("normal", "angry", "frown"), "sad": ("normal", "worried", "frown"),
    "cry": ("closed_sad", "worried", "open_frown"), "determined": ("normal", "angry", "flat"),
    "tremble": ("normal", "worried", "wobble"), "yawn": ("closed_flat", None, "yawn"), "eyeroll": ("up", "one", "flat"),
    "wince": ("squeeze", "worried", "grimace"), "hopeful": ("wide", "up", "smile"), "surprised": ("wide", "up", "small_o"),
    "content": ("closed", None, "smile"), "nervous": ("normal", "worried", "teeth"), "deflated": ("half", "worried", "frown"),
    "teary": ("normal", "worried", "smile"), "talk": ("normal", None, "talk"),
}


def face(cr, expr, fx, fy, spec, t=0.0, look=(0.0, 0.0)):
    eyes, brows, mouth = EXPR.get(expr, EXPR["neutral"])
    ex, ey = 0.24, fy - 0.06
    lx, ly = look[0] * 0.05, look[1] * 0.05
    blk = (0.08, 0.07, 0.09)
    for s in (-1, 1):
        x = fx + s * ex
        if eyes in ("normal", "wide", "side", "up", "half"):
            ry = 0.15 if eyes == "wide" else 0.12
            dx = 0.05 if eyes == "side" else lx
            dy = -0.05 if eyes == "up" else ly
            ellipse(cr, x + dx, ey + dy, 0.075 if eyes != "wide" else 0.09, ry, blk)
            circle(cr, x + dx + 0.025, ey + dy - 0.05, 0.026, (1, 1, 1))
            if eyes == "half":
                rect(cr, x - 0.11, ey - 0.16, 0.22, 0.12, SKIN)
                line(cr, x - 0.1, ey - 0.04, x + 0.1, ey - 0.04, blk, 0.035)
        elif eyes in ("closed", "closed_sad", "closed_flat"):
            cr.new_sub_path()
            if eyes == "closed":
                cr.arc(x, ey + 0.03, 0.08, math.pi * 1.1, math.pi * 1.9)
            elif eyes == "closed_sad":
                cr.arc(x, ey - 0.06, 0.08, math.pi * 0.1, math.pi * 0.9)
            else:
                cr.move_to(x - 0.08, ey)
                cr.line_to(x + 0.08, ey)
            cr.set_line_width(0.04)
            fill(cr, blk)
            cr.stroke()
        elif eyes == "squeeze":
            line(cr, x - s * 0.08, ey - 0.06, x + s * 0.06, ey, blk, 0.04)
            line(cr, x + s * 0.06, ey, x - s * 0.08, ey + 0.06, blk, 0.04)
        if "lashes" in spec.get("extras", []) and eyes in ("normal", "wide", "side", "up"):
            line(cr, x + s * 0.06, ey - 0.1, x + s * 0.12, ey - 0.15, blk, 0.025)
        # brows
        by = ey - 0.2
        if brows == "up":
            line(cr, x - 0.08, by - 0.03, x + 0.08, by - 0.03, blk, 0.035)
        elif brows == "worried":
            line(cr, x - s * 0.09, by + 0.03, x + s * 0.07, by - 0.04, blk, 0.035)
        elif brows == "angry":
            line(cr, x - s * 0.09, by - 0.04, x + s * 0.07, by + 0.04, blk, 0.04)
        elif brows == "one" and s == 1:
            line(cr, x - 0.08, by - 0.06, x + 0.08, by - 0.02, blk, 0.035)
        elif brows == "one":
            line(cr, x - 0.08, by + 0.01, x + 0.08, by + 0.01, blk, 0.035)
    my = fy + 0.24
    mc = hexc("#D6456B") if "lips" in spec.get("extras", []) else blk
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    if mouth in ("smile", "smile_s"):
        r = 0.16 if mouth == "smile" else 0.11
        cr.new_sub_path()
        cr.arc(fx, my - r * 0.9, r, math.pi * 0.2, math.pi * 0.8)
        cr.set_line_width(0.04)
        fill(cr, mc)
        cr.stroke()
    elif mouth in ("open", "talk"):
        o = 0.08 if mouth == "open" else 0.03 + 0.06 * abs(math.sin(t * 14))
        ellipse(cr, fx, my, 0.15, o + 0.02, blk)
        if o > 0.05:
            ellipse(cr, fx, my + o * 0.5, 0.08, o * 0.4, hexc("#E85A6A"))
    elif mouth == "teeth":
        rect(cr, fx - 0.2, my - 0.06, 0.4, 0.13, (1, 1, 1), lw=0.03, r=0.04)
        line(cr, fx - 0.18, my, fx + 0.18, my, (0.5, 0.5, 0.5), 0.015)
        if "gap" in spec.get("extras", []):
            rect(cr, fx - 0.02, my - 0.05, 0.04, 0.05, blk)
    elif mouth == "big_o":
        ellipse(cr, fx, my + 0.02, 0.1, 0.13, blk)
    elif mouth == "small_o":
        ellipse(cr, fx, my, 0.06, 0.07, blk)
    elif mouth == "yawn":
        ellipse(cr, fx, my + 0.02, 0.12, 0.17, blk)
    elif mouth == "flat":
        line(cr, fx - 0.1, my, fx + 0.1, my, mc, 0.04)
    elif mouth == "frown":
        cr.new_sub_path()
        cr.arc(fx, my + 0.14, 0.14, math.pi * 1.2, math.pi * 1.8)
        cr.set_line_width(0.04)
        fill(cr, mc)
        cr.stroke()
    elif mouth == "open_frown":
        ellipse(cr, fx, my + 0.03, 0.13, 0.08, blk)
    elif mouth == "smirk":
        cr.move_to(fx - 0.1, my + 0.02)
        cr.curve_to(fx, my + 0.04, fx + 0.1, my + 0.02, fx + 0.15, my - 0.06)
        cr.set_line_width(0.04)
        fill(cr, mc)
        cr.stroke()
    elif mouth in ("wobble", "grimace"):
        cr.move_to(fx - 0.14, my)
        for i in range(1, 8):
            cr.line_to(fx - 0.14 + i * 0.04, my + (0.025 if i % 2 else -0.025))
        cr.set_line_width(0.035)
        fill(cr, mc)
        cr.stroke()
    ex_ = spec.get("extras", [])
    if "mustache" in ex_:
        rect(cr, fx - 0.17, my - 0.15, 0.34, 0.08, spec["hair_c"], r=0.04)
    if "handlebar" in ex_:
        cr.move_to(fx, my - 0.12)
        cr.curve_to(fx - 0.2, my - 0.22, fx - 0.3, my - 0.02, fx - 0.36, my - 0.16)
        cr.curve_to(fx - 0.26, my - 0.04, fx - 0.1, my - 0.06, fx, my - 0.08)
        cr.curve_to(fx + 0.1, my - 0.06, fx + 0.26, my - 0.04, fx + 0.36, my - 0.16)
        cr.curve_to(fx + 0.3, my - 0.02, fx + 0.2, my - 0.22, fx, my - 0.12)
        fill(cr, spec["hair_c"])
        cr.fill()
    if "freckles" in ex_:
        for s in (-1, 1):
            for dx, dy in ((0, 0), (0.05, 0.04), (-0.04, 0.05)):
                circle(cr, fx + s * 0.28 + dx, ey + 0.17 + dy, 0.015, hexc("#B5653A"))
    if "cheeks" in ex_:
        for s in (-1, 1):
            circle(cr, fx + s * 0.33, ey + 0.17, 0.07, hexc("#FF7A9A"), 0.45)


def hair(cr, spec, fx, t=0.0):
    st, hc = spec["hair"], spec.get("hair_c", C["brown"])
    lw = 0.035
    if st == "alien":
        g, gd = C["lime_hat"], tuple(v * 0.8 for v in C["lime_hat"])
        # hood sides
        rect(cr, -0.74, -5.05, 0.2, 0.85, gd, lw=lw, r=0.08)
        rect(cr, 0.54, -5.05, 0.2, 0.85, gd, lw=lw, r=0.08)
        # ear flaps
        poly(cr, [(-0.72, -5.15), (-1.02, -5.85), (-0.32, -5.4)], g, lw=lw)
        poly(cr, [(0.72, -5.15), (1.02, -5.85), (0.32, -5.4)], g, lw=lw)
        # dome
        cr.move_to(-0.76, -4.86)
        cr.line_to(-0.76, -5.2)
        cr.curve_to(-0.76, -5.62, 0.76, -5.62, 0.76, -5.2)
        cr.line_to(0.76, -4.86)
        cr.close_path()
        fill(cr, g)
        cr.fill_preserve()
        cr.set_line_width(lw)
        fill(cr, OUT, 0.85)
        cr.stroke()
        rect(cr, -0.76, -4.98, 1.52, 0.13, gd, lw=lw)
        # antenna
        sway = math.sin(t * 5) * 0.06
        line(cr, 0, -5.5, 0.06 + sway, -5.92, gd, 0.05)
        circle(cr, 0.06 + sway, -5.95, 0.08, hexc("#D8FF6A"), lw=0.03)
        # three alien eyes
        for x in (-0.3, 0, 0.3):
            circle(cr, x + fx * 0.3, -5.24, 0.1, (1, 1, 1), lw=0.025)
            circle(cr, x + fx * 0.3 + 0.015, -5.23, 0.05, (0.08, 0.08, 0.1))
    elif st == "flat":
        box(cr, -0.66, -5.32, 1.32, 0.3, hc, d=0.12, lw=lw)
        rect(cr, -0.68, -5.1, 0.12, 0.35, hc)
        rect(cr, 0.56, -5.1, 0.12, 0.35, hc)
    elif st == "long":
        rect(cr, -0.78, -5.1, 0.24, 1.3, hc, lw=lw, r=0.1)
        rect(cr, 0.54, -5.1, 0.24, 1.3, hc, lw=lw, r=0.1)
        rect(cr, -0.72, -5.34, 1.44, 0.42, hc, lw=lw, r=0.2)
    elif st == "bowl":
        cr.move_to(-0.74, -4.7)
        cr.line_to(-0.74, -5.1)
        cr.curve_to(-0.74, -5.5, 0.74, -5.5, 0.74, -5.1)
        cr.line_to(0.74, -4.95)
        for i, (x, y) in enumerate([(0.5, -4.82), (0.3, -4.96), (0.1, -4.78), (-0.15, -4.92), (-0.4, -4.72)]):
            cr.line_to(x, y)
        cr.close_path()
        fill(cr, hc)
        cr.fill_preserve()
        cr.set_line_width(lw)
        fill(cr, OUT, 0.85)
        cr.stroke()
    elif st == "slick":
        rect(cr, -0.66, -5.3, 1.32, 0.3, hc, lw=lw, r=0.12)
        line(cr, -0.2, -5.28, -0.1, -5.05, tuple(v * 0.7 for v in hc), 0.03)
    elif st == "cap":
        cr.move_to(-0.7, -5.0)
        cr.curve_to(-0.7, -5.55, 0.7, -5.55, 0.7, -5.0)
        cr.close_path()
        fill(cr, hc)
        cr.fill_preserve()
        cr.set_line_width(lw)
        fill(cr, OUT, 0.85)
        cr.stroke()
        rect(cr, -0.72, -5.06, 1.44, 0.1, tuple(v * 0.8 for v in hc), lw=lw)
        rect(cr, 0.45, -5.42, 0.45, 0.12, tuple(v * 0.8 for v in hc), lw=lw)  # backwards brim peeking
    elif st == "buns":
        circle(cr, -0.5, -5.38, 0.24, hc, lw=lw)
        circle(cr, 0.5, -5.38, 0.24, hc, lw=lw)
        rect(cr, -0.7, -5.32, 1.4, 0.38, hc, lw=lw, r=0.18)
    elif st == "spiky":
        pts = [(-0.7, -5.0)]
        for i in range(7):
            x = -0.7 + i * 0.233
            pts += [(x + 0.11, -5.62 + (0.08 if i % 2 else 0)), (x + 0.233, -5.2)]
        pts += [(0.7, -5.0)]
        poly(cr, pts, hc, lw=lw)
    elif st == "pigtails":
        for s in (-1, 1):
            ellipse(cr, s * 0.86, -4.85, 0.16, 0.32, hc, lw=lw)
            circle(cr, s * 0.72, -5.05, 0.07, C["pink"])
        rect(cr, -0.7, -5.32, 1.4, 0.38, hc, lw=lw, r=0.18)


def torso(cr, spec):
    sh, st = spec["shirt"], spec["torso"]
    lw = 0.04
    box(cr, -1, -4, 2, 2, sh, d=0.25, lw=lw)
    if st == "polo":
        poly(cr, [(-0.3, -4), (0, -3.7), (0.3, -4)], tuple(v * 1.4 for v in sh), lw=0.03)
        for y in (-3.6, -3.4):
            circle(cr, 0, y, 0.04, (0.9, 0.9, 0.9))
    elif st == "cardigan":
        rect(cr, -0.34, -4, 0.68, 2, C["white"])
        for y in (-3.6, -3.2, -2.8, -2.4):
            circle(cr, 0.42, y, 0.05, (1, 1, 1))
    elif st == "suit":
        poly(cr, [(-0.35, -4), (0, -3.2), (0.35, -4)], C["white"])
        poly(cr, [(-0.07, -3.9), (0.07, -3.9), (0.1, -3.3), (0, -3.15), (-0.1, -3.3)], C["red"])
        poly(cr, [(-1, -3.95), (-0.7, -4), (1, -2.35), (1, -2.05)], C["red"], lw=0.03)
    elif st == "hoodie":
        rect(cr, -0.55, -2.75, 1.1, 0.5, tuple(v * 0.85 for v in sh), lw=0.03, r=0.08)
        line(cr, -0.2, -3.95, -0.25, -3.4, (1, 1, 1), 0.04)
        line(cr, 0.2, -3.95, 0.25, -3.4, (1, 1, 1), 0.04)
    elif st == "star":
        pts = []
        for i in range(10):
            r = 0.38 if i % 2 == 0 else 0.16
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((r * math.cos(a), -3.05 + r * math.sin(a)))
        poly(cr, pts, C["white"])
    elif st == "stripes":
        for i in range(4):
            rect(cr, -1, -3.75 + i * 0.5, 2, 0.25, C["white"])
    elif st == "raincoat":
        for y in (-3.5, -3.0, -2.5):
            circle(cr, 0, y, 0.06, (0.3, 0.25, 0.1))
        poly(cr, [(-0.5, -4), (0, -3.75), (0.5, -4)], tuple(v * 0.85 for v in sh), lw=0.03)
    elif st == "tee" and spec is CHARS["kid"]:
        rect(cr, -1, -4, 2, 0.12, tuple(v * 0.8 for v in sh))


def arm(cr, spec, side, ang):
    """side -1 = screen-left arm. ang: outward raise in degrees (0 down, 90 out, 180 up, <0 across body)."""
    px, py = side * 1.5, -3.75
    cr.save()
    cr.translate(px, py)
    a = math.radians(ang) if side == -1 else -math.radians(ang)
    cr.rotate(a)
    sl = 2.0 if spec["sleeves"] == "long" else 0.8
    box(cr, -0.5, -0.25, 1.0, 2.0, SKIN, d=0.2, lw=0.04)
    box(cr, -0.5, -0.25, 1.0, sl - 0.3 if sl > 1 else sl, spec["shirt"], d=0.2, lw=0.04)
    if sl > 1:
        rect(cr, -0.5, 1.4, 1.0, 0.35, SKIN, lw=0.04)
    cr.restore()
    hx = px - math.sin(a) * 1.6
    hy = py + math.cos(a) * 1.6
    return hx, hy


def legs(cr, spec, walk=0.0, sit=False):
    lw = 0.04
    style = spec.get("legs")
    for s in (-1, 1):
        lift = max(0.0, math.sin(walk + (0 if s < 0 else math.pi))) * 0.25 if walk else 0.0
        x = -1 if s < 0 else 0
        top, h = (-0.9, 0.9) if sit else (-2 - lift, 2)
        pc = SKIN if style == "skirt" else spec["pants"]
        box(cr, x, top, 1, h, pc, d=0.2, lw=lw)
        if style == "shorts" and not sit:
            rect(cr, x, top + 0.9, 1, h - 0.9, SKIN, lw=lw)
        bh = 0.8 if style == "boots" else 0.3
        rect(cr, x, top + h - bh, 1, bh, spec["shoes"], lw=lw)
    if style == "skirt":
        poly(cr, [(-1.0, -2.05), (1.0, -2.05), (1.2, -1.25), (-1.2, -1.25)], C["skirt"], lw=lw)


def char(cr, who, x, y, u, expr="smile", arms=(0, 0), fdx=0.0, look=(0, 0), sx=1.0, sy=1.0, sit=False,
         walk=0.0, tilt=0.0, t=0.0, thumb=False, alpha=1.0, head_bob=0.0):
    """Draw a blocky avatar with feet at (x, y), u pixels per stud. Returns hand and head positions."""
    spec = CHARS[who]
    cr.save()
    cr.translate(x, y)
    cr.rotate(tilt)
    cr.scale(u * sx, u * sy)
    drop = 1.1 if sit else 0.0
    bob = abs(math.sin(walk)) * -0.08 if walk else 0.0
    legs(cr, spec, walk, sit)
    cr.translate(0, drop + bob)
    swing = math.sin(walk) * 18 if walk else 0
    torso(cr, spec)
    hl = arm(cr, spec, -1, arms[0] + swing)
    hr = arm(cr, spec, 1, arms[1] - swing)
    if thumb:
        rect(cr, hr[0] - 0.12, hr[1] - 0.55, 0.24, 0.35, SKIN, lw=0.035, r=0.08)
    # head
    cr.translate(0, head_bob)
    fx = fdx * 0.18
    rect(cr, 0.62, -5.12, 0.14, 1.04, tuple(v * 0.75 for v in SKIN), lw=0.04, r=0.06)
    rect(cr, -0.66, -5.22, 1.32, 1.24, SKIN, lw=0.04, r=0.3)
    face(cr, expr, fx, -4.6, spec, t, look)
    hair(cr, spec, fx, t)
    cr.restore()
    k = u * sy
    return {"head": (x, y + (drop + bob + head_bob - 4.6) * k), "top": (x, y + (drop - 5.4) * k),
            "hl": (x + hl[0] * u * sx, y + (hl[1] + drop) * k), "hr": (x + hr[0] * u * sx, y + (hr[1] + drop) * k)}


def dog(cr, x, y, u, t=0.0, wag=True):
    br, wh = hexc("#8B5A2B"), hexc("#F3E9DA")
    cr.save()
    cr.translate(x, y)
    cr.scale(u, u)
    for lx in (-0.9, -0.4, 0.35, 0.8):
        box(cr, lx, -0.8, 0.32, 0.8, br, d=0.1, lw=0.04)
    box(cr, -1.0, -1.8, 2.0, 1.05, br, d=0.25, lw=0.04)
    cr.save()
    cr.translate(1.05, -1.6)
    cr.rotate(-0.6 + (math.sin(t * 16) * 0.45 if wag else 0))
    rect(cr, -0.1, -0.7, 0.2, 0.7, br, lw=0.04, r=0.08)
    cr.restore()
    box(cr, -1.65, -2.75, 1.1, 1.05, br, d=0.2, lw=0.04)
    box(cr, -1.95, -2.15, 0.45, 0.4, br, d=0.08, lw=0.04)
    circle(cr, -1.92, -2.05, 0.08, (0.05, 0.05, 0.05))
    circle(cr, -1.35, -2.4, 0.2, wh)
    circle(cr, -1.35, -2.38, 0.07, (0.05, 0.05, 0.05))
    circle(cr, -0.85, -2.38, 0.07, (0.05, 0.05, 0.05))
    rect(cr, -1.7, -2.85, 0.3, 0.55, hexc("#5C3A1E"), lw=0.03, r=0.08)
    rect(cr, -0.75, -2.85, 0.3, 0.55, hexc("#5C3A1E"), lw=0.03, r=0.08)
    cr.restore()


# ---------------------------------------------------------------- VFX
def poof(cr, x, y, r, p, c=(1, 1, 1)):
    """Cartoon smoke-puff burst; p = 0..1 progress (~0.8 s)."""
    if not 0 <= p <= 1:
        return
    a = 1.0 if p < 0.55 else 1 - (p - 0.55) / 0.45
    grow = 0.35 + 0.9 * back(min(1, p * 2.2))
    rnd = random.Random(int(x * 7 + y * 3))
    for i in range(11):
        ang = i / 11 * 2 * math.pi + rnd.random() * 0.4
        d = r * grow * (0.45 + rnd.random() * 0.25)
        rr_ = r * grow * (0.32 + rnd.random() * 0.18)
        circle(cr, x + math.cos(ang) * d, y + math.sin(ang) * d * 0.8, rr_, (0.78, 0.8, 0.86), a)
    for i in range(11):
        ang = i / 11 * 2 * math.pi + rnd.random() * 0.4
        d = r * grow * (0.4 + rnd.random() * 0.2)
        rr_ = r * grow * (0.3 + rnd.random() * 0.16)
        circle(cr, x + math.cos(ang) * d - r * 0.03, y + math.sin(ang) * d * 0.8 - r * 0.05, rr_, c, a)
    circle(cr, x, y, r * grow * 0.55, c, a)
    for i in range(7):  # little puffs flying out
        ang = i / 7 * 2 * math.pi + 0.3
        d = r * (0.6 + 1.0 * p)
        circle(cr, x + math.cos(ang) * d, y + math.sin(ang) * d, r * 0.1 * (1 - p), c, a)


def star4(cr, x, y, s, c=(1.0, 0.88, 0.2), a=1.0):
    pts = []
    for i in range(8):
        r = s if i % 2 == 0 else s * 0.32
        ang = i * math.pi / 4 - math.pi / 2
        pts.append((x + r * math.cos(ang), y + r * math.sin(ang)))
    poly(cr, pts, c, a, lw=s * 0.08, oc=(0.75, 0.55, 0.05))


def sparkles(cr, cx, cy, rad, t, n=7, s=26, seed=1, a=1.0):
    rnd = random.Random(seed)
    for i in range(n):
        ang = rnd.random() * 2 * math.pi + t * 0.6
        d = rad * (0.6 + rnd.random() * 0.5)
        ph = rnd.random() * 6.28
        k = 0.5 + 0.5 * math.sin(t * 7 + ph)
        star4(cr, cx + math.cos(ang) * d, cy + math.sin(ang) * d * 0.9, s * (0.4 + 0.8 * k), a=a)


def drop(cr, x, y, s, c=(0.35, 0.65, 1.0), a=1.0):
    cr.move_to(x, y - s * 1.6)
    cr.curve_to(x + s * 0.2, y - s * 0.9, x + s, y - s * 0.4, x + s, y + s * 0.2)
    cr.arc(x, y + s * 0.2, s, 0, math.pi)
    cr.curve_to(x - s, y - s * 0.4, x - s * 0.2, y - s * 0.9, x, y - s * 1.6)
    fill(cr, c, a)
    cr.fill_preserve()
    cr.set_line_width(s * 0.15)
    fill(cr, (0.1, 0.3, 0.6), a)
    cr.stroke()
    circle(cr, x - s * 0.35, y, s * 0.22, (1, 1, 1), 0.8 * a)


def heart(cr, x, y, s, c=(0.92, 0.15, 0.28), a=1.0):
    cr.move_to(x, y + s * 0.9)
    cr.curve_to(x - s * 1.6, y - s * 0.1, x - s * 0.8, y - s * 1.3, x, y - s * 0.45)
    cr.curve_to(x + s * 0.8, y - s * 1.3, x + s * 1.6, y - s * 0.1, x, y + s * 0.9)
    fill(cr, c, a)
    cr.fill_preserve()
    cr.set_line_width(s * 0.12)
    fill(cr, (0.5, 0.05, 0.1), a)
    cr.stroke()


def hearts(cr, cx, cy, t, n=6, s=30, spread=260):
    rnd = random.Random(5)
    for i in range(n):
        ph = rnd.random()
        p = (t * 0.45 + ph) % 1.0
        x = cx + (rnd.random() - 0.5) * spread + math.sin(t * 3 + i) * 15
        heart(cr, x, cy - p * 420, s * (0.7 + rnd.random() * 0.5), a=1 - p)


def rain(cr, t, n=170, a=0.45, slant=22):
    cr.save()
    cr.identity_matrix()
    cr.set_line_width(3)
    fill(cr, (0.8, 0.88, 1.0), a)
    for i in range(n):
        x = (i * 157.3) % 1240 - 80
        y = ((i * 263.7) % 2100 + t * 2400) % 2100 - 100
        cr.move_to(x, y)
        cr.line_to(x - slant, y + 75)
    cr.stroke()
    cr.restore()


def lightning(cr, t, t0, seed=3):
    dt = t - t0
    if not 0 <= dt <= 0.45:
        return
    a = 1 - dt / 0.45
    screen_fill(cr, (0.85, 0.9, 1.0), 0.55 * a)
    cr.save()
    cr.identity_matrix()
    rnd = random.Random(seed)
    x, y = 200 + rnd.random() * 680, 0
    cr.move_to(x, y)
    while y < 900:
        x += rnd.uniform(-90, 90)
        y += rnd.uniform(60, 130)
        cr.line_to(x, y)
    cr.set_line_width(9)
    fill(cr, (1, 1, 0.85), a)
    cr.stroke()
    cr.restore()


def wisps(cr, x, y, t, a=0.6, s=40):
    for i in range(5):
        p = (t * 0.6 + i / 5) % 1
        circle(cr, x + math.sin(i * 2 + t) * s, y - p * s * 4, s * (0.3 + p * 0.5), (1, 1, 1), a * (1 - p))


def burst(cr, x, y, s, p, c=(1, 0.9, 0.2)):
    if 0 <= p <= 1:
        star4(cr, x, y, s * (0.6 + p), c, 1 - p)
        for i in range(6):
            ang = i * math.pi / 3
            line(cr, x + math.cos(ang) * s * 0.9, y + math.sin(ang) * s * 0.9,
                 x + math.cos(ang) * s * (1.3 + p), y + math.sin(ang) * s * (1.3 + p), c, s * 0.12, 1 - p)
