"""Backgrounds and props for the Bloxburg-style town (world space, ground lines noted per set)."""
from __future__ import annotations

import math
import random

from .engine import (C, box, circle, ellipse, hexc, line, poly, rect, sky, star4)

SKY_DAY = (hexc("#5DB8F0"), hexc("#D8F0FF"))
SKY_GOLD = (hexc("#F7A65A"), hexc("#FFE3A8"))
SKY_NIGHT = (hexc("#0B1330"), hexc("#28365E"))
SKY_DAWN = (hexc("#6C8FD6"), hexc("#FFC48A"))


def cloud(cr, x, y, s, a=1.0, c=(1, 1, 1)):
    for dx, dy, r in ((0, 0, 1), (0.9, 0.15, 0.75), (-0.9, 0.2, 0.7), (0.4, -0.45, 0.7), (-0.4, -0.35, 0.6)):
        circle(cr, x + dx * s, y + dy * s, r * s, c, a)


def sun(cr, x, y, r, c=hexc("#FFE45C")):
    for k, a in ((2.2, 0.12), (1.6, 0.2)):
        circle(cr, x, y, r * k, c, a)
    circle(cr, x, y, r, c)


def pine(cr, x, y, s, c=hexc("#2E8B47")):
    rect(cr, x - s * 0.12, y - s * 0.5, s * 0.24, s * 0.5, hexc("#6B4226"), lw=3)
    for i in range(3):
        w = s * (0.9 - i * 0.22)
        top = y - s * (0.4 + i * 0.45) - s * 0.7
        poly(cr, [(x - w / 2, y - s * (0.4 + i * 0.45)), (x, top), (x + w / 2, y - s * (0.4 + i * 0.45))],
             tuple(v * (1 - i * 0.05) for v in c), lw=3)


def fence(cr, x0, x1, y, h=90):
    rect(cr, x0, y - h * 0.7, x1 - x0, 12, C["white"], lw=2)
    rect(cr, x0, y - h * 0.3, x1 - x0, 12, C["white"], lw=2)
    x = x0
    while x < x1:
        poly(cr, [(x, y), (x, y - h + 12), (x + 11, y - h), (x + 22, y - h + 12), (x + 22, y)], C["white"], lw=2)
        x += 36


def window(cr, x, y, w, h, glow=False):
    rect(cr, x - 8, y - 8, w + 16, h + 16, C["white"], lw=3)
    rect(cr, x, y, w, h, hexc("#FFE9A6") if glow else hexc("#9FD6F5"), lw=2)
    line(cr, x + w / 2, y, x + w / 2, y + h, C["white"], 7)
    line(cr, x, y + h / 2, x + w, y + h / 2, C["white"], 7)


def house(cr, x, y, w, h, kind="tudor", glow=False):
    """Front of a house with its base at y."""
    if kind == "tudor":
        wall, roof = hexc("#F1E6C8"), hexc("#8C3B2E")
    elif kind == "brick":
        wall, roof = hexc("#B5523B"), hexc("#5F6670")
    else:
        wall, roof = hexc("#A8A39A"), hexc("#4F5B66")
    box(cr, x, y - h, w, h, wall, d=30, lw=3)
    if kind == "tudor":
        for i in range(1, 4):
            line(cr, x + w * i / 4, y - h, x + w * i / 4, y, hexc("#5A3B22"), 9)
        line(cr, x, y - h * 0.5, x + w, y - h * 0.5, hexc("#5A3B22"), 9)
        line(cr, x, y - h, x + w * 0.25, y - h * 0.5, hexc("#5A3B22"), 7)
    elif kind == "brick":
        for r in range(int(h // 28)):
            yy = y - h + r * 28
            line(cr, x, yy, x + w, yy, hexc("#93402E"), 2)
    elif kind == "stone":
        rnd = random.Random(int(x))
        for _ in range(int(w * h / 4000)):
            ellipse(cr, x + rnd.random() * w, y - rnd.random() * h, 18, 11, hexc("#8E897F"), 0.8)
    rect(cr, x + w * 0.62, y - h * 0.32, w * 0.2, h * 0.32, hexc("#7A4A2A"), lw=3)
    circle(cr, x + w * 0.79, y - h * 0.15, 4, hexc("#E8C55A"))
    window(cr, x + w * 0.1, y - h * 0.8, w * 0.28, h * 0.25, glow)
    window(cr, x + w * 0.58, y - h * 0.8, w * 0.28, h * 0.25, glow)
    window(cr, x + w * 0.12, y - h * 0.38, w * 0.3, h * 0.22, glow)
    poly(cr, [(x - 30, y - h), (x + w / 2, y - h - h * 0.55), (x + w + 30, y - h)], roof, lw=3)
    rect(cr, x + w * 0.72, y - h - h * 0.5, w * 0.1, h * 0.3, hexc("#8E5B45"), lw=3)


def flowers(cr, x0, x1, y, seed=2):
    rnd = random.Random(seed)
    cols = [hexc(c) for c in ("#FF5E7E", "#FFD23F", "#FF8C42", "#B983FF", "#FFFFFF")]
    rect(cr, x0, y - 22, x1 - x0, 26, hexc("#6B4226"), r=8)
    for i in range(int((x1 - x0) / 22)):
        circle(cr, x0 + 10 + i * 22 + rnd.random() * 6, y - 26 - rnd.random() * 10, 9, rnd.choice(cols), lw=1.5)


def street(cr, t=0.0, skyc=SKY_DAY, ground=1330, houses=True, shift=0, sunpos=(880, 330)):
    sky(cr, *skyc, -600, ground)
    sun(cr, *sunpos, 70)
    for i, (cx, cy, s) in enumerate(((200, 260, 60), (720, 180, 48), (1350, 300, 55), (-400, 220, 50))):
        cloud(cr, cx + t * 12 + shift * 0.2, cy, s)
    if houses:
        kinds = ["brick", "tudor", "stone", "tudor", "brick", "stone"]
        for i, k in enumerate(kinds):
            x = -820 + i * 560
            house(cr, x, ground - 150, 420, 400, k)
        for x in (-280, 280, 840, 1400):
            pine(cr, x, ground - 140, 260)
    rect(cr, -1500, ground - 150, 4500, 150, hexc("#67C24A"))
    for i in range(-2, 4):
        flowers(cr, -700 + i * 560 + 40, -700 + i * 560 + 330, ground - 120, seed=i + 5)
    fence(cr, -1500, 3000, ground - 10, 70)
    rect(cr, -1500, ground, 4500, 130, hexc("#CFCFCF"))
    for x in range(-1500, 3000, 140):
        line(cr, x, ground, x, ground + 130, hexc("#B0B0B0"), 3)
    rect(cr, -1500, ground + 130, 4500, 26, hexc("#9A9A9A"))
    rect(cr, -1500, ground + 156, 4500, 2000, hexc("#4A4A4F"))
    for x in range(-1500, 3000, 220):
        rect(cr, x, ground + 380, 120, 18, hexc("#F5C518"))


def interior(cr, wall="#F3E3C3", floor_y=1450, window_x=120, fireplace_x=None, rug=True):
    rect(cr, -1500, -1500, 4500, floor_y + 1500, hexc(wall))
    rect(cr, -1500, floor_y - 120, 4500, 120, hexc(wall, 0.9))
    line(cr, -1500, floor_y - 120, 3000, floor_y - 120, C["white"], 10)
    window(cr, window_x, floor_y - 900, 320, 380)
    if fireplace_x is not None:
        fx = fireplace_x
        box(cr, fx, floor_y - 480, 320, 480, hexc("#9E9890"), d=30, lw=3)
        rect(cr, fx + 70, floor_y - 300, 180, 300, hexc("#2A2020"), lw=3, r=20)
        for i, (dx, r) in enumerate(((0, 40), (-35, 28), (35, 30))):
            circle(cr, fx + 160 + dx, floor_y - 40 - i * 8, r, hexc("#FF9A3C"), 0.9)
        circle(cr, fx + 160, floor_y - 50, 20, hexc("#FFE45C"))
        rect(cr, fx - 20, floor_y - 500, 360, 30, hexc("#7A4A2A"), lw=3)
    rect(cr, -1500, floor_y, 4500, 1500, hexc("#B07A45"))
    for y in range(int(floor_y) + 60, int(floor_y) + 1400, 70):
        line(cr, -1500, y, 3000, y, hexc("#93633A"), 3)
    if rug:
        rect(cr, 120, floor_y + 60, 840, 300, hexc("#B22234"), lw=3, r=20)
        for i in range(6):
            x = 200 + i * 130
            poly(cr, [(x, floor_y + 210), (x + 45, floor_y + 130), (x + 90, floor_y + 210), (x + 45, floor_y + 290)],
                 hexc("#F2C14E"))


def table(cr, x0, x1, top, bottom, cloth="#FFFFFF"):
    box(cr, x0, top, x1 - x0, bottom - top, hexc(cloth), d=40, lw=4)
    for i in range(int((x1 - x0) / 60)):
        rect(cr, x0 + i * 60, top, 30, bottom - top, hexc("#E85A5A"), 0.35)


def plate(cr, x, y, food=True):
    ellipse(cr, x, y, 80, 22, C["white"], lw=3)
    if food:
        box(cr, x - 45, y - 45, 90, 40, hexc("#7A3E1E"), d=12, lw=3)
        line(cr, x - 40, y - 42, x + 40, y - 42, hexc("#C0392B"), 6)


def couch(cr, x, seat_y, w=600, c="#3D7DD6"):
    col = hexc(c)
    box(cr, x, seat_y - 230, w, 240, col, d=35, lw=4, r=20)
    box(cr, x - 40, seat_y - 130, 80, 260, col, d=25, lw=4, r=15)
    box(cr, x + w - 40, seat_y - 130, 80, 260, col, d=25, lw=4, r=15)
    box(cr, x + 20, seat_y, w - 40, 120, tuple(v * 1.1 for v in col), d=30, lw=4, r=15)
    rect(cr, x + 40, seat_y + 120, 30, 50, hexc("#5C3A1E"))
    rect(cr, x + w - 70, seat_y + 120, 30, 50, hexc("#5C3A1E"))


def ladder(cr, x, y, h, w=90):
    c = hexc("#C8964B")
    line(cr, x, y, x + 15, y - h, c, 12)
    line(cr, x + w, y, x + w - 15, y - h, c, 12)
    for i in range(1, 4):
        yy = y - h * i / 4
        line(cr, x + 4 * i, yy, x + w - 4 * i, yy, c, 10)


def lockers(cr, floor_y=1350):
    rect(cr, -1500, -1500, 4500, floor_y + 1500, hexc("#EDE6D6"))
    for x in range(-1300, 2600, 140):
        box(cr, x, floor_y - 800, 130, 800, hexc("#3E7CC9"), d=10, lw=3)
        for k in range(4):
            line(cr, x + 35, floor_y - 740 + k * 18, x + 95, floor_y - 740 + k * 18, hexc("#2C5E9E"), 5)
        rect(cr, x + 98, floor_y - 450, 14, 40, hexc("#C8C8C8"))
    for x in range(-1500, 3000, 160):
        for y in range(floor_y, floor_y + 1200, 160):
            rect(cr, x, y, 160, 160, hexc("#E8DCC2") if (x // 160 + y // 160) % 2 else hexc("#CDBF9F"))
    for x in range(-1200, 2600, 520):
        rect(cr, x, -40, 260, 40, (1, 1, 0.9))


def soup_can(cr, x, base, w=150, h=200):
    red = hexc("#D62828")
    rect(cr, x - w / 2, base - h, w, h, red, lw=4)
    rect(cr, x - w / 2, base - h * 0.68, w, h * 0.4, C["white"], lw=3)
    ellipse(cr, x, base - h, w / 2, 18, hexc("#C0C0C8"), lw=4)
    ellipse(cr, x, base - h, w / 2 - 12, 11, hexc("#A0A0AA"))


def town_square(cr, t=0.0, ground=1350):
    sky(cr, *SKY_DAY, -1200, ground)
    sun(cr, 860, 260, 70)
    cloud(cr, 260 + t * 10, 300, 60)
    cloud(cr, 700 + t * 10, 520, 45)
    box(cr, 120, ground - 820, 840, 520, hexc("#E9E2D0"), d=30, lw=4)  # town hall
    poly(cr, [(80, ground - 820), (540, ground - 1080), (1000, ground - 820)], hexc("#B9AF98"), lw=4)
    for i in range(6):
        rect(cr, 170 + i * 140, ground - 760, 50, 460, C["white"], lw=3)
    circle(cr, 540, ground - 930, 50, hexc("#F2C14E"), lw=4)
    rect(cr, -1500, ground - 300, 4500, 300, hexc("#67C24A"))
    cols = [hexc(c) for c in ("#FF5E7E", "#FFD23F", "#3FAE5A", "#3E7CC9", "#B983FF")]
    for row, yy in enumerate((ground - 600, ground - 520)):
        line(cr, -200, yy, 1300, yy + 40, (0.3, 0.3, 0.3), 3)
        for i in range(20):
            x = -200 + i * 80
            poly(cr, [(x, yy + i * 2), (x + 60, yy + i * 2 + 3), (x + 30, yy + 70 + i * 2)], cols[(i + row) % 5], lw=2)
    box(cr, 100, ground - 200, 880, 200, hexc("#A0522D"), d=40, lw=4)
    for i in range(11):
        rect(cr, 100 + i * 80, ground - 120, 40, 120, hexc("#D62839"))
    rect(cr, -1500, ground, 4500, 1500, hexc("#BFB6A3"))
    for x in range(-1500, 3000, 120):
        line(cr, x, ground, x - 200, ground + 900, hexc("#A79E8A"), 3)


def backyard(cr, t=0.0, mode="day", ground=1250, shed=True, shed_x=560):
    skyc = {"day": SKY_DAY, "night": SKY_NIGHT, "dawn": SKY_DAWN}[mode]
    sky(cr, *skyc, -1500, ground)
    if mode == "day":
        sun(cr, 860, 280, 70)
        cloud(cr, 240 + t * 12, 330, 55)
    elif mode == "dawn":
        sun(cr, 760, ground - 260, 110, hexc("#FFD27A"))
        cloud(cr, 200 + t * 30, 380, 70, 0.9, hexc("#FFE1C4"))
        cloud(cr, 960 - t * 30, 520, 60, 0.9, hexc("#FFD7B8"))
    else:
        for i in range(4):
            cloud(cr, -100 + i * 360 + math.sin(t + i) * 20, 200 + (i % 2) * 120, 110, 1, hexc("#3A4468"))
    house(cr, -520, ground - 100, 560, 520, "brick", glow=(mode == "night"))
    if mode == "night":
        circle(cr, 60, ground - 330, 120, hexc("#FFD27A"), 0.25)
        circle(cr, 60, ground - 330, 18, hexc("#FFE9A6"))
    for x, s in ((300, 300), (1000, 360), (1200, 280)):
        pine(cr, x, ground - 100, s)
    rect(cr, -1500, ground - 110, 4500, 2000, hexc("#5DB843") if mode != "night" else hexc("#2E5A2A"))
    fence(cr, -1500, 3000, ground - 90, 90)
    if mode == "day":
        ellipse(cr, -100, ground + 300, 260, 70, hexc("#5BC8F5"), lw=4)  # pool
    if shed:
        draw_shed(cr, shed_x, ground + 40)


def draw_shed(cr, x, base, w=380, h=330, collapse=0.0, roof_off=0.0):
    wood, roof = hexc("#9C6B3C"), hexc("#5C3A1E")
    if collapse < 1:
        cr.save()
        cr.translate(x, base)
        cr.rotate(-0.25 * collapse)
        cr.scale(1, 1 - 0.55 * collapse)
        box(cr, 0, -h, w, h, wood, d=40, lw=4)
        for i in range(1, 6):
            line(cr, w * i / 6, -h, w * i / 6, 0, hexc("#7A522C"), 4)
        rect(cr, w * 0.35, -h * 0.65, w * 0.3, h * 0.65, hexc("#6E4521"), lw=3)
        cr.restore()
    else:
        planks(cr, x + w / 2, base, w)
    if roof_off <= 0:
        cr.save()
        cr.translate(x + w / 2, base - h * (1 - 0.55 * collapse))
        cr.rotate(0.35 * collapse)
        cr.translate(0, 120 * collapse)
        poly(cr, [(-w / 2 - 40, 0), (0, -150), (w / 2 + 40, 0)], roof, lw=4)
        cr.restore()


def roof_shape(cr, cx, cy, w=460):
    poly(cr, [(cx - w / 2, cy), (cx, cy - 150), (cx + w / 2, cy)], hexc("#5C3A1E"), lw=4)
    for i in range(1, 4):
        line(cr, cx - w / 2 + w * i / 8, cy - 150 * i / 4 + 2, cx + w / 2 - w * i / 8, cy - 150 * i / 4 + 2, hexc("#4A2E17"), 4)


def planks(cr, cx, base, w=380, seed=4):
    rnd = random.Random(seed)
    for i in range(9):
        cr.save()
        cr.translate(cx + (rnd.random() - 0.5) * w, base - rnd.random() * 90)
        cr.rotate((rnd.random() - 0.5) * 1.4)
        box(cr, -130, -14, 260, 28, hexc("#9C6B3C"), d=8, lw=3)
        cr.restore()


def picnic_table(cr, x0, x1, top):
    box(cr, x0, top, x1 - x0, 40, hexc("#B5793C"), d=40, lw=4)
    for xx in (x0 + 40, x1 - 80):
        rect(cr, xx, top + 40, 40, 220, hexc("#8E5B2E"), lw=3)


def board_game(cr, x, y, s=200):
    rect(cr, x - s / 2, y - 24, s, 24, hexc("#F5EBD0"), lw=3)
    cols = [hexc(c) for c in ("#FF5E7E", "#FFD23F", "#3FAE5A", "#3E7CC9")]
    for i in range(8):
        rect(cr, x - s / 2 + 6 + i * (s - 12) / 8, y - 22, (s - 12) / 8 - 3, 10, cols[i % 4])
    for i, c in enumerate(cols):
        box(cr, x - 60 + i * 35, y - 60, 20, 34, c, d=6, lw=2)


def doorframe_wall(cr, marks, t):
    rect(cr, -1500, -3000, 4500, 6000, hexc("#F7B8D2"))
    for i in range(30):  # fairy lights
        x = -200 + i * 60
        y = -400 + math.sin(i * 0.8) * 30
        circle(cr, x, y, 12, [hexc("#FFE45C"), hexc("#FF7AA8"), hexc("#8FE3FF")][i % 3], 0.6 + 0.4 * math.sin(t * 4 + i))
    box(cr, 560, -3000, 120, 6000, C["white"], d=20, lw=4)
    rect(cr, 680, -3000, 900, 6000, hexc("#C9A0B8"))
    for (y, a) in marks:
        line(cr, 520, y, 640, y, hexc("#4A4A55"), 8, a)


def curb(cr, ground=1100):
    rect(cr, -1500, -1500, 4500, ground + 1500, hexc("#CFCFCF"))
    for x in range(-1500, 3000, 180):
        line(cr, x, -1500, x, ground, hexc("#B5B5B5"), 4)
    for y in range(-1500, int(ground), 180):
        line(cr, -1500, y, 3000, y, hexc("#B5B5B5"), 4)
    box(cr, -1500, ground, 4500, 60, hexc("#9A9A9A"), d=0, lw=3)
    rect(cr, -1500, ground + 60, 4500, 2000, hexc("#4A4A4F"))
    for x in range(-1500, 3000, 300):
        rect(cr, x, ground + 520, 160, 24, hexc("#F5C518"))


def puddles(cr, ground, seed=7):
    rnd = random.Random(seed)
    for i in range(6):
        ellipse(cr, rnd.random() * 1080, ground + 80 + rnd.random() * 500, 70 + rnd.random() * 60, 16, hexc("#9CC9E8"), 0.7)
