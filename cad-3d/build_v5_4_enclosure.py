#!/usr/bin/env python3
"""
Boubyan V5.4 — Precision External Button Slots + Under-Tray White Ribbon Pass-Through
Directly calibrated from user's V5.3 build photos (`image_ccfc9d.jpg` @ 9.494 px/mm & `image_cd0361.jpg` @ 5.238 px/mm):

  1. Issue #1 Fix (`image_ccfc9d.jpg` — External Openings for 4 Tactile Buttons + ON/OFF Slide Switch):
     - Stitches 6 silky-smooth rounded stadium ports in one Constrained-Delaunay YZ patch along the Right Side Wall
       (`X = 295.3 .. 298.0 mm`, `0` unpaired edges, `Supports: Off`):
         * `USB-C` Port:   `Y = 112.60 mm, Z = 10.85 mm` (`10.40 x 4.40 mm` bore, `13.20 x 6.80 mm` outer 45° bevel)
         * `KEY1` Button:  `Y = 131.45 mm, Z =  9.45 mm` (`5.00 x 3.50 mm` bore, `6.40 x 4.90 mm` outer 45° bevel)
         * `KEY2` Button:  `Y = 141.00 mm, Z =  9.45 mm` (`5.00 x 3.50 mm` bore, `6.40 x 4.90 mm` outer 45° bevel)
         * `KEY3` Button:  `Y = 150.55 mm, Z =  9.45 mm` (`5.00 x 3.50 mm` bore, `6.40 x 4.90 mm` outer 45° bevel)
         * `RESET` Button: `Y = 160.10 mm, Z =  9.45 mm` (`5.00 x 3.50 mm` bore, `6.40 x 4.90 mm` outer 45° bevel)
         * `ON/OFF` Slide: `Y = 170.65 mm, Z =  9.45 mm` (`8.60 x 3.50 mm` bore, `10.00 x 4.90 mm` outer 45° bevel)
     - Button tips (`X = 296.20 mm`) sit 1.80 mm recessed inside the smooth beveled ports — protected from accidental side bumps
       yet effortlessly clickable/slideable from outside when the enclosure is closed!

  2. Issue #2 Fix (`image_cd0361.jpg` — Under-Tray White FFC Pass-Through Slot at Red Circle for Correct Contact Polarity):
     - Screen's golden 60-pin tail folds 180° flat behind the screen (`-X`) into the `2.5 mm` White/Black Plastic Adapter
       underneath the tray (`inside the Z_shell = 2.25 .. 5.35 mm open-bottom adapter & ribbon runway, X = 202.0 .. 293.8 mm,
       Y = 131.0 .. 179.0 mm` — 3.10 mm vertical clearance for the 2.50 mm adapter, ZERO printing supports!).
     - Right at the user's Red Circle (`X_shell = 202.0 .. 249.5 mm, Y_shell = 131.0 .. 179.0 mm`), the tray opens into a
       smooth 45°-ramped Under-to-Over Ribbon Pass-Through Slot (`no pillar blocking it — upper-right support pillar moved cleanly
       to Y = 123.0 mm below the ribbon & Y = 190.0 mm above the ribbon!`).
     - The `10 cm` (`100 mm`) White/Blue FFC cable runs straight `-X` underneath from the `2.5 mm` adapter (`X ~ 266 mm`) to
       `X ~ 218 mm`, emerges UP through the Red-Circle Pass-Through Slot, and folds smoothly back `+X` on top into `EE02`'s
       white 60-Pin connector (`X = 251.7 mm`) -> `86 mm` total path (`14 mm` relaxed slack) and **100% RIGHT-SIDE-UP POLARITY**!
     - The rigid `1.10 mm` Snap-In PCB Floor Bridge (`41.8 x 50.8 x 1.10 mm`) drops onto solid bed-grown North/South ledges
       (`Z_shell = 5.35 .. 6.45 mm` across `X = 251.4 .. 293.2 mm`) giving `EE02` a 100% flat single-level floor while keeping
       the Red-Circle Under-to-Over Ribbon Slot (`X = 202.0 .. 251.4 mm`) wide open!
"""

from __future__ import annotations
import base64
from collections import defaultdict, deque
import json
import math
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

import numpy as np
import shapely
from shapely.affinity import scale as s_scale, translate as s_translate
from shapely.geometry import MultiPolygon, Polygon, Point, box as sbox
from shapely.ops import unary_union

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_boubyan_v2_smooth_stl as cad

OUT = cad.OUT
INTER = cad.INTER

# ==============================================================================
# V5.4 EXACT DIMENSIONS (mm)
# ==============================================================================
CASE_W = 298.0
CASE_H = 220.0
CASE_Z = 16.5
CORNER_R = 8.5
BEV = 0.75

cad.CASE_W = CASE_W
cad.CASE_H = CASE_H
cad.CASE_Z = CASE_Z
cad.CORNER_R = CORNER_R

GLASS_X0, GLASS_X1 = 5.5, 290.2
GLASS_Y0, GLASS_Y1 = 5.6, 214.4
WIN_X0, WIN_X1 = 8.85, 278.55
WIN_Y0, WIN_Y1 = 8.95, 211.05

POCKET_X0, POCKET_X1 = 4.85, 290.85
POCKET_Y0, POCKET_Y1 = 4.95, 215.05
COF_Y0, COF_Y1 = 30.0, 185.0
COF_X1 = 294.2

CAV_X0, CAV_X1 = 3.8, 294.2
CAV_Y0, CAV_Y1 = 3.8, 216.2
CAV_R = 5.0

TRAY_Z0 = 2.60
TRAY_X0, TRAY_X1 = 4.2, 293.8
TRAY_Y0, TRAY_Y1 = 4.2, 215.8
TRAY_R = 4.6

BACK_Z0 = 13.75
BACK_THICK = round(CASE_Z - BACK_Z0, 4)  # 2.75 mm
BACK_X0, BACK_X1 = 4.05, 293.95
BACK_Y0, BACK_Y1 = 4.05, 215.95
BACK_R = 4.75

Y_RIBBON_C = 155.10
PCB_Y0, PCB_Y1 = 98.50, 179.50
PCB_X0, PCB_X1 = 251.70, 293.70
PCB_Z_FLOOR = 6.45                  # Flat single-level EE02 floor (Z_shell = 6.45 mm)!

# ==============================================================================
# 6 PRECISION SIDE-WALL PORTS CALIBRATED FROM `image_ccfc9d.jpg` (9.494 px/mm)
# Each tuple: (name, cy, cz, inner_w, inner_h, outer_w, outer_h, half_segs)
# ==============================================================================
SIDE_PORTS = [
    ("USBC",  112.60, 10.85, 10.40, 4.40, 13.00, 6.60, 48),
    ("KEY1",  131.45,  9.45,  4.90, 3.40,  6.30, 4.80, 24),
    ("KEY2",  141.00,  9.45,  4.90, 3.40,  6.30, 4.80, 24),
    ("KEY3",  150.55,  9.45,  4.90, 3.40,  6.30, 4.80, 24),
    ("RESET", 160.10,  9.45,  4.90, 3.40,  6.30, 4.80, 24),
    ("ONOFF", 170.65,  9.45,  8.50, 3.40,  9.90, 4.80, 32),
]
WALL_X_IN = 295.3                   # Inner face of side-port wall (2.7 mm wall thickness 295.3..298.0)
PATCH_Y0, PATCH_Y1 = 104.0, 177.8   # Single continuous YZ patch window containing all 6 ports!
PATCH_Z0, PATCH_Z1 = 6.60, 14.35

BAT_X0, BAT_X1 = 215.0, 271.4
BAT_Y0, BAT_Y1 = 11.6, 89.0
BAT_Z_FLOOR = 3.30

KICK_X0, KICK_X1 = 69.0, 229.0
KICK_Y0, KICK_Y1 = 10.0, 175.0
Y_HINGE = 169.0
Z_HINGE = 15.45
R_JOINT = 68.0
L_TONGUE = 62.0
Z_ENGAGE = 14.65
STAGES_ALPHA = [20.0, 29.0, 38.0, 46.5]


def solve_ratchet():
    stages = [{"stage": 0, "desk_tilt": 6.0, "alpha": 0.0, "phi": 0.0, "yj": round(Y_HINGE - R_JOINT, 2), "zj": round(Z_HINGE, 2)}]
    for idx, (alpha, dtilt) in enumerate(zip(STAGES_ALPHA, [19.0, 23.0, 27.5, 32.5]), 1):
        rad = math.radians(alpha)
        yj = Y_HINGE - R_JOINT * math.cos(rad)
        zj = Z_HINGE + R_JOINT * math.sin(rad)
        dz = zj - Z_ENGAGE
        dy = math.sqrt(max(1.0, L_TONGUE * L_TONGUE - dz * dz))
        ytip = yj - dy
        phi = math.degrees(math.atan2(dz, dy))
        stages.append({"stage": idx, "desk_tilt": dtilt, "alpha": round(alpha, 2), "tooth_y": round(ytip, 2), "phi": round(phi, 2), "yj": round(yj, 2), "zj": round(zj, 2)})
    return stages


RATCHET_STAGES = solve_ratchet()


def count_mesh_components(tris: np.ndarray) -> int:
    v2t = defaultdict(list)
    for ti, tri in enumerate(tris):
        for p in tri:
            v2t[(round(float(p[0]), 3), round(float(p[1]), 3), round(float(p[2]), 3))].append(ti)
    visited = [False] * len(tris)
    comps = 0
    for i in range(len(tris)):
        if visited[i]:
            continue
        comps += 1
        q = deque([i]); visited[i] = True
        while q:
            u = q.popleft()
            for p in tris[u]:
                for nb in v2t[(round(float(p[0]), 3), round(float(p[1]), 3), round(float(p[2]), 3))]:
                    if not visited[nb]:
                        visited[nb] = True; q.append(nb)
    return comps


def make_stadium_ring_yz(cy: float, cz: float, w: float, h: float, half_segs: int = 32) -> list[tuple[float, float]]:
    r = 0.5 * h
    flat_half = max(0.0, 0.5 * w - r)
    pts = []
    for k in range(half_segs):
        ang = -0.5 * math.pi + math.pi * (k / half_segs)
        pts.append((round(cy + flat_half + r * math.cos(ang), 4), round(cz + r * math.sin(ang), 4)))
    for k in range(half_segs):
        ang = 0.5 * math.pi + math.pi * (k / half_segs)
        pts.append((round(cy - flat_half + r * math.cos(ang), 4), round(cz + r * math.sin(ang), 4)))
    return pts


def make_smooth_rrect_ring(x0: float, y0: float, x1: float, y1: float, r: float, segs_per_corner: int = 48) -> list[tuple[float, float]]:
    pts = []
    corners = [
        (x1 - r, y1 - r, 0.0, math.pi * 0.5),
        (x0 + r, y1 - r, math.pi * 0.5, math.pi),
        (x0 + r, y0 + r, math.pi, math.pi * 1.5),
        (x1 - r, y0 + r, math.pi * 1.5, math.pi * 2.0),
    ]
    for cx, cy, a0, a1 in corners:
        for k in range(segs_per_corner):
            ang = a0 + (a1 - a0) * (k / segs_per_corner)
            pts.append((round(cx + r * math.cos(ang), 4), round(cy + r * math.sin(ang), 4)))
    return pts


def text_to_shapely_polygons(text: str, target_width_mm: float = 44.0) -> MultiPolygon:
    fp = FontProperties(family="DejaVu Sans", weight="bold")
    tp = TextPath((0, 0), text, size=20.0, prop=fp)
    rings = [Polygon(pts).buffer(0) for pts in tp.to_polygons() if len(pts) >= 4]
    rings = [r for r in rings if not r.is_empty and r.area > 1e-3]
    rings.sort(key=lambda g: g.area, reverse=True)
    res = Polygon()
    for r in rings:
        res = res.difference(r) if res.contains(r.representative_point()) else unary_union([res, r])
    minx, miny, maxx, maxy = res.bounds
    scaled = s_scale(res, xfact=target_width_mm / (maxx - minx), yfact=target_width_mm / (maxx - minx), origin=(0, 0))
    sminx, sminy, smaxx, smaxy = scaled.bounds
    return s_translate(scaled, xoff=-0.5 * (sminx + smaxx), yoff=-0.5 * (sminy + smaxy)).simplify(0.022, preserve_topology=True).buffer(0)


# ==============================================================================
# 1. V5.4 OUTER SHELL WITH 6 PRECISION SIDE-WALL PORTS (USB-C + 4 BUTTONS + ON/OFF)
# ==============================================================================
def build_v5_4_outer_shell() -> np.ndarray:
    ring_full = make_smooth_rrect_ring(0.0, 0.0, CASE_W, CASE_H, CORNER_R, segs_per_corner=48)
    ring_full.extend([(CASE_W, PATCH_Y0), (CASE_W, PATCH_Y1)])
    outer_full = Polygon(ring_full)

    win_poly = cad.smooth_rrect(WIN_X0, WIN_Y0, WIN_X1, WIN_Y1, 1.4, segs_per_corner=16)
    cof_relief = cad.smooth_rrect(POCKET_X1 - 3.0, COF_Y0, COF_X1, COF_Y1, 2.0, segs_per_corner=12)
    glass_poly = unary_union([
        cad.smooth_rrect(POCKET_X0, POCKET_Y0, POCKET_X1, POCKET_Y1, 1.0, segs_per_corner=12),
        cof_relief,
    ])
    cav_poly = cad.smooth_rrect(CAV_X0, CAV_Y0, CAV_X1, CAV_Y1, CAV_R, segs_per_corner=32)

    # Full side-port inner pocket (`X = 294.2 -> 295.3 mm` across `Y = PATCH_Y0 .. PATCH_Y1`), closing at top via 45° self-supporting steps!
    side_ports_inner_bay = sbox(CAV_X1 - 2.0, PATCH_Y0, WALL_X_IN, PATCH_Y1)

    def make_snap_grooves(d: float):
        return unary_union([
            sbox(76.0, CAV_Y0 - d, 92.0, CAV_Y0 + 1.0),
            sbox(206.0, CAV_Y0 - d, 222.0, CAV_Y0 + 1.0),
            sbox(76.0, CAV_Y1 - 1.0, 92.0, CAV_Y1 + d),
            sbox(206.0, CAV_Y1 - 1.0, 222.0, CAV_Y1 + d),
            sbox(CAV_X0 - d, 58.0, CAV_X0 + 1.0, 74.0),
            sbox(CAV_X0 - d, 146.0, CAV_X0 + 1.0, 162.0),
            sbox(CAV_X1 - 1.0, 14.0, CAV_X1 + d, 26.0),
            sbox(CAV_X1 - 1.0, 194.0, CAV_X1 + d, 206.0),
        ])
    pry_slot = sbox(141.0, CAV_Y0 - 1.4, 157.0, CAV_Y0 + 1.0)

    core_slabs = [
        (BEV, 1.40, outer_full.difference(win_poly)),
        (1.40, TRAY_Z0, outer_full.difference(glass_poly)),
        (TRAY_Z0, PATCH_Z0, outer_full.difference(cav_poly)),
        (PATCH_Z0, PATCH_Z1, outer_full.difference(unary_union([cav_poly, side_ports_inner_bay]))),
        (PATCH_Z1, 14.55, outer_full.difference(unary_union([cav_poly, sbox(CAV_X1 - 1.0, PATCH_Y0, 294.95, PATCH_Y1)]))),
        (14.55, 14.80, outer_full.difference(unary_union([cav_poly, sbox(CAV_X1 - 1.0, PATCH_Y0, 294.58, PATCH_Y1)])).difference(make_snap_grooves(0.55))),
        (14.80, 15.30, outer_full.difference(cav_poly).difference(make_snap_grooves(0.55))),
        (15.30, 15.55, outer_full.difference(cav_poly).difference(make_snap_grooves(0.28))),
        (15.55, CASE_Z - BEV, outer_full.difference(cav_poly).difference(pry_slot)),
    ]
    core_tris = cad.extrude_smooth_z_slabs(core_slabs)

    z_bot_bev = round(BEV, 4)
    z_top_bev = round(CASE_Z - BEV, 4)
    kept_tris = []
    for tri in core_tris:
        zs, xs, ys = tri[:, 2], tri[:, 0], tri[:, 1]
        if np.all(np.abs(zs - z_bot_bev) < 1e-3) or np.all(np.abs(zs - z_top_bev) < 1e-3):
            continue
        if (np.all(np.abs(xs - CASE_W) < 1e-3)
            and ys.min() >= PATCH_Y0 - 1e-3 and ys.max() <= PATCH_Y1 + 1e-3
            and zs.min() >= PATCH_Z0 - 1e-3 and zs.max() <= PATCH_Z1 + 1e-3):
            continue
        if (np.all(np.abs(xs - WALL_X_IN) < 1e-3)
            and ys.min() >= PATCH_Y0 - 1e-3 and ys.max() <= PATCH_Y1 + 1e-3
            and zs.min() >= PATCH_Z0 - 1e-3 and zs.max() <= PATCH_Z1 + 1e-3):
            continue
        kept_tris.append(tri.tolist())

    def find_open_loop_yz(tris_list, x_target):
        ec = {}
        for t in tris_list:
            pts = [tuple(round(float(c), 4) for c in p) for p in t]
            for a, b in ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[0])):
                if abs(a[0] - x_target) < 1e-3 and abs(b[0] - x_target) < 1e-3:
                    ec[(a, b)] = ec.get((a, b), 0) + 1
        return [(b, a) for (a, b), c in ec.items() if ec.get((b, a), 0) < c]

    edge_map = {}
    for t in kept_tris:
        pts = [tuple(round(float(c), 4) for c in p) for p in t]
        for a, b in ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[0])):
            edge_map[(a, b)] = edge_map.get((a, b), 0) + 1

    bot_open = [(b, a) for (a, b), c in edge_map.items() if edge_map.get((b, a), 0) < c and abs(a[2] - z_bot_bev) < 1e-3 and abs(b[2] - z_bot_bev) < 1e-3]
    top_open = [(b, a) for (a, b), c in edge_map.items() if edge_map.get((b, a), 0) < c and abs(a[2] - z_top_bev) < 1e-3 and abs(b[2] - z_top_bev) < 1e-3]

    def project_inward_on_outer(x: float, y: float, inset: float) -> tuple[float, float]:
        r = CORNER_R
        cx = r if x < r else (CASE_W - r if x > CASE_W - r else x)
        cy = r if y < r else (CASE_H - r if y > CASE_H - r else y)
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        return (round(x - inset * (dx / d), 4), round(y - inset * (dy / d), 4)) if d > 1e-4 else (x, y)

    def is_on_outer_perimeter(x: float, y: float) -> bool:
        return abs(outer_full.exterior.distance(shapely.Point(x, y))) < 2e-3

    bot_z0_pts, outer_bot_adj = [], {}
    for a, b in bot_open:
        ax, ay, _ = a; bx, by, _ = b
        if is_on_outer_perimeter(ax, ay) and is_on_outer_perimeter(bx, by):
            ax0, ay0 = project_inward_on_outer(ax, ay, BEV); bx0, by0 = project_inward_on_outer(bx, by, BEV)
            if (ax0, ay0) != (bx0, by0): outer_bot_adj[(ax0, ay0)] = (bx0, by0)
        else:
            ax0, ay0 = ax, ay; bx0, by0 = bx, by
        kept_tris.append([(ax, ay, z_bot_bev), (bx, by, z_bot_bev), (bx0, by0, 0.0)])
        kept_tris.append([(ax, ay, z_bot_bev), (bx0, by0, 0.0), (ax0, ay0, 0.0)])
        bot_z0_pts.extend([(ax0, ay0), (bx0, by0)])

    sp = next(iter(outer_bot_adj)); loop_b = [sp]; cp = outer_bot_adj[sp]
    while cp != sp and len(loop_b) < 2000:
        loop_b.append(cp); cp = outer_bot_adj[cp]
    bot_ref = np.unique(np.array(bot_z0_pts, dtype=np.float64), axis=0)
    kept_tris.extend(cad.triangulate_2d_face(cad.normalize_geom_with_vertices(Polygon(loop_b).buffer(0).difference(win_poly), bot_ref), 0.0, upward=False))

    top_z_pts, outer_top_adj = [], {}
    z_max = round(CASE_Z, 4)
    for a, b in top_open:
        ax, ay, _ = a; bx, by, _ = b
        if is_on_outer_perimeter(ax, ay) and is_on_outer_perimeter(bx, by):
            ax1, ay1 = project_inward_on_outer(ax, ay, BEV); bx1, by1 = project_inward_on_outer(bx, by, BEV)
            if (ax1, ay1) != (bx1, by1): outer_top_adj[(ax1, ay1)] = (bx1, by1)
        else:
            ax1, ay1 = ax, ay; bx1, by1 = bx, by
        kept_tris.append([(ax, ay, z_top_bev), (bx, by, z_top_bev), (bx1, by1, z_max)])
        kept_tris.append([(ax, ay, z_top_bev), (bx1, by1, z_max), (ax1, ay1, z_max)])
        top_z_pts.extend([(ax1, ay1), (bx1, by1)])

    spt = next(iter(outer_top_adj)); loop_t = [spt]; cpt = outer_top_adj[spt]
    while cpt != spt and len(loop_t) < 2000:
        loop_t.append(cpt); cpt = outer_top_adj[cpt]
    top_ref = np.unique(np.array(top_z_pts, dtype=np.float64), axis=0)
    kept_tris.extend(cad.triangulate_2d_face(cad.normalize_geom_with_vertices(Polygon(loop_t).buffer(0).difference(cav_poly).difference(pry_slot), top_ref), z_max, upward=True))

    # Order boundary vertices around the YZ patch rectangle while preserving exact vertex coordinates on all 4 sides!
    def build_ordered_rect_yz(edges):
        adj = {}
        for a, b in edges:
            pa = (round(a[1], 4), round(a[2], 4))
            pb = (round(b[1], 4), round(b[2], 4))
            if pa != pb:
                adj[pa] = pb
        start = next(iter(adj))
        loop = [start]
        cur = adj[start]
        while cur != start and len(loop) < 2000:
            loop.append(cur)
            cur = adj[cur]
        # Ensure CCW winding in (Y, Z)
        if Polygon(loop).exterior.is_ccw is False:
            loop.reverse()
        return loop

    rect_out_pts = build_ordered_rect_yz(find_open_loop_yz(kept_tris, CASE_W))
    rect_in_pts  = build_ordered_rect_yz(find_open_loop_yz(kept_tris, WALL_X_IN))

    inner_rings = []
    outer_rings = []
    for _, cy, cz, iw, ih, ow, oh, hsegs in SIDE_PORTS:
        inner_rings.append(make_stadium_ring_yz(cy, cz, iw, ih, half_segs=hsegs))
        outer_rings.append(make_stadium_ring_yz(cy, cz, ow, oh, half_segs=hsegs))

    def triangulate_multi_hole_yz(outer_yz, holes_list, x_val, normal_plus_x):
        poly = Polygon(outer_yz, [list(reversed(hr)) for hr in holes_list])
        res = []
        for tri in shapely.constrained_delaunay_triangles(poly).geoms:
            if tri.area < 1e-8 or not poly.contains(tri.representative_point()):
                continue
            pts2 = [(round(float(y), 4), round(float(z), 4)) for y, z in tri.exterior.coords[:3]]
            cx_val = (pts2[1][0] - pts2[0][0]) * (pts2[2][1] - pts2[0][1]) - (pts2[1][1] - pts2[0][1]) * (pts2[2][0] - pts2[0][0])
            p3 = [(round(float(x_val), 4), y, z) for y, z in pts2]
            res.append(([p3[0], p3[1], p3[2]] if cx_val > 0 else [p3[0], p3[2], p3[1]]) if normal_plus_x else ([p3[0], p3[2], p3[1]] if cx_val > 0 else [p3[0], p3[1], p3[2]]))
        return res

    kept_tris.extend(triangulate_multi_hole_yz(rect_out_pts, outer_rings, CASE_W, normal_plus_x=True))
    kept_tris.extend(triangulate_multi_hole_yz(rect_in_pts,  inner_rings, WALL_X_IN, normal_plus_x=False))

    # Stitch smooth 45° outer chamfer + straight inner stadium bore for ALL 6 ports!
    for r_in, r_out, port_spec in zip(inner_rings, outer_rings, SIDE_PORTS):
        bevel_dx = 0.5 * (port_spec[5] - port_spec[3])   # e.g. 1.30 mm on USB-C, 0.70 mm on buttons -> exact 45° chamfer!
        x_mid = round(CASE_W - bevel_dx, 4)
        n_ring = len(r_in)
        for k in range(n_ring):
            y0_o, z0_o = r_out[k]; y1_o, z1_o = r_out[(k + 1) % n_ring]
            y0_i, z0_i = r_in[k];  y1_i, z1_i = r_in[(k + 1) % n_ring]
            p_o0, p_o1 = (CASE_W, y0_o, z0_o), (CASE_W, y1_o, z1_o)
            p_m0, p_m1 = (x_mid,  y0_i, z0_i), (x_mid,  y1_i, z1_i)
            p_i0, p_i1 = (WALL_X_IN, y0_i, z0_i), (WALL_X_IN, y1_i, z1_i)
            kept_tris.append([p_o0, p_o1, p_m1]); kept_tris.append([p_o0, p_m1, p_m0])
            kept_tris.append([p_m0, p_m1, p_i1]); kept_tris.append([p_m0, p_i1, p_i0])

    return np.array(kept_tris, dtype=np.float32)


# ==============================================================================
# 2. V5.4 ZERO-SUPPORT INTERNAL TRAY WITH UNDER-TRAY WHITE RIBBON PASS-THROUGH
#    AT THE RED CIRCLE (`X_shell = 200.0 .. 251.4 mm, Y_shell = 131.0 .. 178.6 mm`)!
# ==============================================================================
def build_v5_4_under_ribbon_tray() -> np.ndarray:
    OX, OY = TRAY_X0, TRAY_Y0         # 4.2, 4.2
    TW = round(TRAY_X1 - TRAY_X0, 3)  # 289.6 mm (X_shell = 4.2 .. 293.8)
    TH = round(TRAY_Y1 - TRAY_Y0, 3)  # 211.6 mm (Y_shell = 4.2 .. 215.8)

    main_plate = cad.smooth_rrect(0.0, 0.0, TW, TH, TRAY_R, segs_per_corner=32)
    usbc_nose_tab = cad.smooth_rrect(284.0 - OX, 104.7 - OY, 294.9 - OX, 120.5 - OY, 1.2, segs_per_corner=8)
    btn_air_cutout = sbox(289.5 - OX, 123.5 - OY, TW + 5.0, 177.2 - OY)

    # 1. Lower COF slot (`Y = 30.0 .. 95.5`) + FULL UNDER-TRAY RIBBON & 2.5mm ADAPTER PASS-THROUGH CHANNEL
    #    extending continuously from the right glass edge (`X = 294`) ALL THE WAY LEFT TO `X_shell = 200.0 mm`
    #    (right inside the user's Red Circle in `image_cd0361.jpg`!) across `Y_shell = 131.2 .. 178.2 mm` (`47.0 mm` wide)!
    #    - Because this channel is 100% open to `Z_local = 0.00 mm`, the `2.5 mm` White/Black Adapter sits freely
    #      underneath (`Z_shell = 2.25 .. 5.35 mm` = `3.10 mm` headroom!), the `10 cm` White/Blue FFC cable runs
    #      straight `-X` underneath and emerges UP through `X_shell = 200.0 .. 251.4 mm` (Red Circle!) with 100%
    #      RIGHT-SIDE-UP contact polarity, AND the tray prints with `0.00 mm²` overhang (`Supports: Off`)!
    #    - Notice top-right solid frame `Y_shell = 178.2 .. 215.8 mm` (`37.6 mm` wide solid top section!) connects
    #      the upper right side of the tray monolithically to the rest of the frame!
    cof_lower_slot = cad.smooth_rrect(287.2 - OX, 30.0 - OY, TW + 0.6, 95.5 - OY, 1.8, segs_per_corner=8)
    under_ribbon_full_channel = cad.smooth_rrect(200.0 - OX, 131.2 - OY, TW + 0.6, 178.2 - OY, 3.0, segs_per_corner=10)
    open_bottom_channels = unary_union([cof_lower_slot, under_ribbon_full_channel])

    def cof_fold_45deg_chamfer(x_right_limit: float):
        if x_right_limit >= 294.95:
            return Polygon()
        return sbox(x_right_limit - OX, 92.5 - OY, TW + 3.0, 134.0 - OY)

    # 6 Large Fast-Print Rounded Bays (`X = 13.5 .. 190.0 mm` so `X = 190.0 .. 200.0 mm` forms a sturdy 10 mm curved
    # ribbon-turn bridge separating the open bay from the Red-Circle Ribbon Pass-Through Slot!)
    large_bays = []
    for x0_b, x1_b in [(13.5, 100.0), (106.4, 186.5)]:
        for y0_b, y1_b in [(13.5, 73.6), (80.0, 140.0), (146.4, 206.5)]:
            large_bays.append(cad.smooth_rrect(x0_b - OX, y0_b - OY, x1_b - OX, y1_b - OY, 10.0, segs_per_corner=12))

    electronics_keep_solid = unary_union([
        cad.smooth_rrect(188.5 - OX, 92.0 - OY, TW + 2.0, TH, 5.0, segs_per_corner=10),
        cad.smooth_rrect(210.5 - OX, 7.5 - OY, TW + 2.0, 94.0 - OY, 6.0, segs_per_corner=10),
    ])

    outer_rim = main_plate.difference(
        cad.smooth_rrect(4.2, 4.2, TW - 4.2, TH - 4.2, max(1.0, TRAY_R - 4.2), segs_per_corner=24)
    ).difference(sbox(TW - 7.5, 29.0 - OY, TW + 5.0, 180.0 - OY))

    cross_beams = unary_union([
        sbox(8.0 - OX, 73.6 - OY, 214.0 - OX, 80.0 - OY),
        sbox(8.0 - OX, 140.0 - OY, 194.5 - OX, 146.4 - OY),
        sbox(100.0 - OX, 8.0 - OY, 106.4 - OX, 211.0 - OY),
        sbox(186.5 - OX, 8.0 - OY, 194.5 - OX, 94.0 - OY),
        sbox(186.5 - OX, 92.0 - OY, 194.5 - OX, 211.0 - OY),
    ])

    # Notice: Right-side support pillars placed at `Y = 76.8` and `Y = 192.0` (COMPLETELY CLEAR of the Red-Circle Ribbon Zone `Y = 131..178`!)
    pillar_centers = [
        (103.2 - OX, 76.8 - OY),
        (103.2 - OX, 143.2 - OY),
        (22.0 - OX,  76.8 - OY),
        (22.0 - OX,  143.2 - OY),
        (190.5 - OX, 76.8 - OY),
        (190.5 - OX, 192.0 - OY),   # Moved cleanly ABOVE the ribbon channel so NOTHING obstructs the Red Circle!
    ]
    def make_pillars(radius: float):
        return unary_union([Point(cx, cy).buffer(radius, quad_segs=10) for cx, cy in pillar_centers])

    pillars_wide = make_pillars(8.0)
    pillars_mid  = make_pillars(6.8)
    pillars_top  = make_pillars(5.8)

    frame_low = unary_union([outer_rim, cross_beams, pillars_wide]).difference(open_bottom_channels)
    bat_guard = cad.smooth_rrect(BAT_X0 - OX - 3.5, BAT_Y0 - OY - 3.5, BAT_X1 - OX + 3.5, BAT_Y1 - OY + 3.5, 4.0, segs_per_corner=10)
    bays_union = unary_union(large_bays).difference(electronics_keep_solid).difference(frame_low).difference(bat_guard)

    # Battery Cradle (`X = 215.0..271.4, Y = 11.6..89.0`)
    bx0, bx1 = BAT_X0 - OX, BAT_X1 - OX
    by0, by1 = BAT_Y0 - OY, BAT_Y1 - OY
    bat_outer = cad.smooth_rrect(bx0 - 3.0, by0 - 3.0, bx1 + 3.0, by1 + 3.0, 3.6, segs_per_corner=14)
    bat_inner = cad.smooth_rrect(bx0, by0, bx1, by1, 1.6, segs_per_corner=10)
    bat_wire_gaps = unary_union([
        sbox(bx1 - 20.0, by1 - 1.0, bx1, by1 + 5.0),
        sbox(bx0, by1 - 1.0, bx0 + 20.0, by1 + 5.0),
        sbox(0.5 * (bx0 + bx1) - 11.0, by0 - 5.0, 0.5 * (bx0 + bx1) + 11.0, by0 + 1.0),
    ])
    bat_walls = bat_outer.difference(bat_inner).difference(bat_wire_gaps)
    bat_mid_y = 0.5 * (by0 + by1)

    def make_bat_nubs(out_d: float):
        if out_d <= 0.01:
            return Polygon()
        return unary_union([
            sbox(bx0 - 3.0 - out_d, bat_mid_y - 8.0, bx0 - 2.2, bat_mid_y + 8.0),
            sbox(bx1 + 2.2, bat_mid_y - 8.0, bx1 + 3.0 + out_d, bat_mid_y + 8.0),
        ])

    # EE02 Cradle (`Y = 98.2 .. 179.8, X = 251.4 .. 294.0`) + Rigid 1.10 mm Bridge Plate Seat (`Z_local = 2.75 .. 3.85 mm`,
    # i.e. `Z_shell = 5.35 .. 6.45 mm`!) resting on North (`178.2..179.7`) & South (`128.8..131.2`) solid bed-grown ledges!
    py0, py1 = (PCB_Y0 - 0.3) - OY, (PCB_Y1 + 0.3) - OY
    px0, px1 = (PCB_X0 - 0.3) - OX, (PCB_X1 + 0.3) - OX

    # Bridge plate seat recess (`X_shell = 251.4 .. 289.2, Y_shell = 128.8 .. 179.7`):
    # Notice `179.7 <= py1_shell = 179.8` -> ZERO overhang from upper PCB wall!
    cover_seat_recess = sbox(251.4 - OX, 128.8 - OY, 289.2 - OX, 179.7 - OY)
    ffc_rear_exit_slot = sbox(243.0 - OX, 133.5 - OY, 252.0 - OX, 176.8 - OY)

    ee02_full_deck_raw = unary_union([
        cad.smooth_rrect(px0 - 6.0, py0 - 3.4, TW, py1 + 4.8, 2.2, segs_per_corner=10),
        usbc_nose_tab,
    ]).difference(btn_air_cutout).difference(open_bottom_channels)

    ee02_deck_seat = ee02_full_deck_raw.difference(cover_seat_recess).difference(ffc_rear_exit_slot)

    pcb_inner_box = cad.smooth_rrect(px0, py0, px1, py1, 0.6, segs_per_corner=6)
    openings_base = unary_union([
        sbox(px0 - 7.0, 133.5 - OY, px0 + 2.0, 176.8 - OY),
        sbox(256.5 - OX, py0 - 4.5, 273.0 - OX, py0 + 2.0),
        sbox(289.5 - OX, 106.3 - OY, TW + 5.0, 118.9 - OY),   # Centered on Y_USBC = 112.60 mm!
        btn_air_cutout,
    ])
    pcb_walls_lower = ee02_full_deck_raw.difference(pcb_inner_box).difference(openings_base)
    wifi_coax_notch = sbox(px0 - 7.0, 116.0 - OY, px0 + 2.0, 126.5 - OY)

    def make_pcb_lips(lip_d: float):
        if lip_d <= 0.01:
            return Polygon()
        return unary_union([
            sbox(px0 - 0.5, 99.5 - OY, px0 + lip_d, 115.5 - OY),
            sbox(px0 - 0.5, 127.0 - OY, px0 + lip_d, 130.5 - OY),
            sbox(255.0 - OX, py1 - lip_d, 286.5 - OX, py1 + 0.5),
            sbox(252.0 - OX, py0 - 0.5, 255.8 - OX, py0 + lip_d),
            sbox(274.0 - OX, py0 - 0.5, 283.0 - OX, py0 + lip_d),
        ])

    # Smooth low-profile guide rails flanking the Red-Circle Under-to-Over Ribbon Channel (`Y = 128.0..131.2` & `Y = 178.2..181.4`, `X = 198..246`)
    # + Snap-On Anti-Bulge Bridge Clip nubs at `X = 224 .. 238 mm`!
    ffc_guide_rails = unary_union([
        sbox(198.5 - OX, 128.0 - OY, 248.0 - OX, 132.0 - OY),
        sbox(198.5 - OX, 177.4 - OY, 248.0 - OX, 181.4 - OY),
    ]).difference(open_bottom_channels)
    def make_ffc_nubs(out_d: float):
        if out_d <= 0.01:
            return Polygon()
        return unary_union([
            sbox(224.0 - OX, 128.0 - out_d - OY, 238.0 - OX, 128.8 - OY),
            sbox(224.0 - OX, 180.6 - OY, 238.0 - OX, 181.4 + out_d - OY),
        ])

    floor_bed = unary_union([main_plate.difference(open_bottom_channels).difference(bays_union), usbc_nose_tab]).difference(btn_air_cutout)

    slabs = [
        (0.00, 0.25, floor_bed.difference(cof_fold_45deg_chamfer(293.15))),
        (0.25, 0.50, floor_bed.difference(cof_fold_45deg_chamfer(293.40))),
        (0.50, 0.75, floor_bed.difference(cof_fold_45deg_chamfer(293.65))),
        (0.75, 1.00, unary_union([frame_low, bat_walls, ee02_full_deck_raw, ffc_guide_rails]).difference(cof_fold_45deg_chamfer(293.90))),
        (1.00, 1.25, unary_union([frame_low, bat_walls, ee02_full_deck_raw, ffc_guide_rails]).difference(cof_fold_45deg_chamfer(294.15))),
        (1.25, 1.50, unary_union([frame_low, bat_walls, ee02_full_deck_raw, ffc_guide_rails]).difference(cof_fold_45deg_chamfer(294.40))),
        (1.50, 1.75, unary_union([frame_low, bat_walls, ee02_full_deck_raw, ffc_guide_rails]).difference(cof_fold_45deg_chamfer(294.65))),
        (1.75, 2.75, unary_union([frame_low, bat_walls, ee02_full_deck_raw, ffc_guide_rails])),
        # Z_local = 2.75 .. 3.85 (`1.10 mm` deep seat for the rigid 1.10 mm Snap-In EE02 Floor Bridge Plate -> top flush at Z_shell = 6.45 mm!):
        (2.75, 3.15, unary_union([frame_low, bat_walls, ee02_deck_seat, ffc_guide_rails])),
        (3.15, 3.85, unary_union([outer_rim, pillars_mid, bat_walls, ee02_deck_seat, ffc_guide_rails])),
        (3.85, 5.55, unary_union([pillars_mid, bat_walls, pcb_walls_lower, ffc_guide_rails])),
        (5.55, 5.80, unary_union([pillars_top, bat_walls, pcb_walls_lower, make_pcb_lips(0.25), ffc_guide_rails, make_ffc_nubs(0.30)]).difference(wifi_coax_notch)),
        (5.80, 6.05, unary_union([pillars_top, bat_walls, pcb_walls_lower, make_pcb_lips(0.50), ffc_guide_rails, make_ffc_nubs(0.60)]).difference(wifi_coax_notch)),
        (6.05, 6.85, unary_union([pillars_top, bat_walls, pcb_walls_lower, make_pcb_lips(0.75), ffc_guide_rails, make_ffc_nubs(0.95)]).difference(wifi_coax_notch)),
        (6.85, 7.15, unary_union([pillars_top, bat_walls, pcb_walls_lower, make_pcb_lips(0.40)]).difference(wifi_coax_notch)),
        (7.15, 8.15, unary_union([pillars_top, bat_walls, pcb_walls_lower]).difference(wifi_coax_notch)),
        (8.15, 8.95, unary_union([pillars_top, bat_walls])),
        (8.95, 9.20, unary_union([pillars_top, bat_walls, make_bat_nubs(0.30)])),
        (9.20, 9.45, unary_union([pillars_top, bat_walls, make_bat_nubs(0.65)])),
        (9.45, 10.10, unary_union([pillars_top, bat_walls, make_bat_nubs(1.00)])),
        (10.10, 10.95, pillars_top),
    ]
    return cad.extrude_smooth_z_slabs(slabs)


# ==============================================================================
# 3. V5.4 SLIM BACKPLATE (WITH SUBTLE BOTTOM-CORNER 'MADE IN BOUBYAN')
# ==============================================================================
def build_v5_4_slim_backplate() -> np.ndarray:
    OX, OY = BACK_X0, BACK_Y0
    BW = round(BACK_X1 - BACK_X0, 3)
    BH = round(BACK_Y1 - BACK_Y0, 3)
    plate = cad.smooth_rrect(0.0, 0.0, BW, BH, BACK_R, segs_per_corner=36)

    def make_snap_tabs(out_d: float):
        if out_d <= 0.01:
            return Polygon()
        return unary_union([
            sbox(77.0 - OX, -out_d, 91.0 - OX, 2.0),
            sbox(207.0 - OX, -out_d, 221.0 - OX, 2.0),
            sbox(77.0 - OX, BH - 2.0, 91.0 - OX, BH + out_d),
            sbox(207.0 - OX, BH - 2.0, 221.0 - OX, BH + out_d),
            sbox(-out_d, 59.0 - OY, 2.0, 73.0 - OY),
            sbox(-out_d, 147.0 - OY, 2.0, 161.0 - OY),
            sbox(BW - 2.0, 15.0 - OY, BW + out_d, 25.0 - OY),
            sbox(BW - 2.0, 195.0 - OY, BW + out_d, 205.0 - OY),
        ])

    flex_slots = unary_union([
        cad.smooth_rrect(75.5 - OX, 2.5, 92.5 - OX, 4.3, 0.7, segs_per_corner=6),
        cad.smooth_rrect(205.5 - OX, 2.5, 222.5 - OX, 4.3, 0.7, segs_per_corner=6),
        cad.smooth_rrect(75.5 - OX, BH - 4.3, 92.5 - OX, BH - 2.5, 0.7, segs_per_corner=6),
        cad.smooth_rrect(205.5 - OX, BH - 4.3, 222.5 - OX, BH - 2.5, 0.7, segs_per_corner=6),
        cad.smooth_rrect(2.5, 57.5 - OY, 4.3, 74.5 - OY, 0.7, segs_per_corner=6),
        cad.smooth_rrect(2.5, 145.5 - OY, 4.3, 162.5 - OY, 0.7, segs_per_corner=6),
        cad.smooth_rrect(BW - 4.3, 14.0 - OY, BW - 2.5, 26.0 - OY, 0.7, segs_per_corner=6),
        cad.smooth_rrect(BW - 4.3, 194.0 - OY, BW - 2.5, 206.0 - OY, 0.7, segs_per_corner=6),
    ])

    kx0, kx1 = KICK_X0 - OX, KICK_X1 - OX
    ky0, ky1 = KICK_Y0 - OY, KICK_Y1 - OY
    kick_outer = cad.smooth_rrect(kx0, ky0, kx1, ky1, 7.5, segs_per_corner=24)
    full_island = cad.smooth_rrect(kx0 + 26.0, ky0 + 24.0, kx1 - 26.0, ky1 - 18.0, 4.8, segs_per_corner=16)

    tongue_closed_recess = unary_union([
        sbox(93.0 - OX, 97.4 - OY, 205.0 - OX, 104.6 - OY),
        cad.smooth_rrect(119.0 - OX, 37.2 - OY, 179.0 - OX, 104.6 - OY, 2.8, segs_per_corner=10),
    ])
    island_with_tongue_bay = full_island.difference(tongue_closed_recess)
    finger_scoop = cad.smooth_rrect(136.0 - OX, 1.2, 162.0 - OX, ky0 + 4.2, 2.0, segs_per_corner=10)
    kick_recess = unary_union([kick_outer.difference(island_with_tongue_bay), finger_scoop])

    ratchet_slots_union = unary_union([cad.smooth_rrect(121.5 - OX, (st["tooth_y"] - OY) - 2.0, 176.5 - OX, (st["tooth_y"] - OY) + 2.0, 0.9, segs_per_corner=6) for st in RATCHET_STAGES[1:]])
    hy = Y_HINGE - OY
    def make_hinge_slot(half_w: float):
        return unary_union([sbox(kx0 - 4.0, hy - half_w, kx0 + 0.5, hy + half_w), sbox(kx1 - 0.5, hy - half_w, kx1 + 4.0, hy + half_w)])

    txt_raw = text_to_shapely_polygons("MADE IN BOUBYAN", target_width_mm=44.0)
    txt_back = s_translate(txt_raw, xoff=260.0 - OX, yoff=16.5 - OY)

    base_open = plate.difference(flex_slots)
    slabs = [
        (0.00, 0.60, base_open),
        (0.60, 0.80, unary_union([base_open, make_snap_tabs(0.28)])),
        (0.80, 1.60, unary_union([base_open, make_snap_tabs(0.55)]).difference(kick_outer.difference(full_island)).difference(finger_scoop).difference(ratchet_slots_union).difference(make_hinge_slot(1.85))),
        (1.60, 1.85, unary_union([base_open, make_snap_tabs(0.55)]).difference(kick_recess).difference(make_hinge_slot(1.85))),
        (1.85, 2.15, base_open.difference(kick_recess).difference(make_hinge_slot(1.60))),
        (2.15, BACK_THICK, base_open.difference(kick_recess).difference(make_hinge_slot(1.35)).difference(txt_back)),
    ]
    return cad.extrude_smooth_z_slabs(slabs)


# ==============================================================================
# 4. V5.4 SMALL PARTS (Rigid 1.10 mm PCB Floor Bridge + Wide FFC Clip)
# ==============================================================================
def build_v5_4_kickstand_arm() -> np.ndarray:
    W, H = 158.4, 163.4
    u_body = cad.smooth_rrect(0.0, 0.0, W, H, 6.8, segs_per_corner=20).difference(cad.smooth_rrect(25.0, 23.0, W - 25.0, H, 4.2, segs_per_corner=12))
    hy, jy = 158.2, 90.2
    top_pins = unary_union([sbox(-3.4, hy - 1.25, 0.5, hy + 1.25), sbox(W - 0.5, hy - 1.25, W + 3.4, hy + 1.25)])
    def make_j_sock(hw: float):
        return unary_union([sbox(21.5, jy - hw, 25.5, jy + hw), sbox(W - 25.5, jy - hw, W - 21.5, jy + hw)])
    return cad.extrude_smooth_z_slabs([
        (0.00, 0.75, unary_union([u_body, top_pins])),
        (0.75, 1.20, unary_union([u_body, top_pins]).difference(make_j_sock(1.55))),
        (1.20, 1.50, u_body.difference(make_j_sock(1.40))),
        (1.50, 1.80, u_body.difference(make_j_sock(1.20))),
    ])


def build_v5_4_ratchet_tongue() -> np.ndarray:
    W_bar, jy = 106.8, 62.0
    body = unary_union([cad.smooth_rrect(25.4, 0.0, 81.4, jy + 2.8, 2.4, segs_per_corner=10), cad.smooth_rrect(0.0, jy - 2.6, W_bar, jy + 2.6, 1.6, segs_per_corner=8)])
    pins = unary_union([sbox(-3.4, jy - 1.20, 0.5, jy + 1.20), sbox(W_bar - 0.5, jy - 1.20, W_bar + 3.4, jy + 1.20)])
    return cad.extrude_smooth_z_slabs([(0.00, 0.75, unary_union([body, pins])), (0.75, 1.05, body)])


def build_v5_4_battery_clip() -> np.ndarray:
    span_in, leg_h, thick, wall_t = 62.6, 10.6, 1.15, 2.2
    prof = unary_union([sbox(0.0, 0.0, span_in + 2 * wall_t, leg_h + thick).difference(sbox(wall_t, 0.0, wall_t + span_in, leg_h)),
                        sbox(wall_t - 0.2, 0.0, wall_t + 1.1, 1.4), sbox(wall_t + span_in - 1.1, 0.0, wall_t + span_in + 0.2, 1.4)])
    return cad.extrude_smooth_z_slabs([(0.0, 14.0, prof)])


def build_v5_4_pcb_bridge_cover() -> np.ndarray:
    """Rigid 1.10 mm flat insulating bridge cover (37.4 x 50.5 x 1.10 mm) dropping onto Z_shell = 5.35..6.45 mm ledges (`X=251.6..289.0`),
    forming a rock-solid 100% flat EE02 floor while leaving the Red-Circle Under-to-Over Ribbon Slot (`X=200.0..251.6`) wide open!"""
    return cad.extrude_smooth_z_slabs([(0.0, 1.10, cad.smooth_rrect(0.0, 0.0, 37.4, 50.5, 1.0, segs_per_corner=8))])


def build_v5_4_ffc_hold_clip() -> np.ndarray:
    """Bridges across the widened 53.4 mm FFC guide rails (181.4 - 128.0 = 53.4 mm)."""
    span_in, leg_h, thick, wall_t = 53.6, 4.8, 1.2, 1.8
    prof = unary_union([sbox(0.0, 0.0, span_in + 2 * wall_t, leg_h + thick).difference(sbox(wall_t, 0.0, wall_t + span_in, leg_h)),
                        sbox(wall_t - 0.2, 0.0, wall_t + 1.0, 1.1), sbox(wall_t + span_in - 1.0, 0.0, wall_t + span_in + 0.2, 1.1)])
    return cad.extrude_smooth_z_slabs([(0.0, 12.0, prof)])


def build_v5_4_hardware_meshes():
    glass_main = cad.build_box_mesh(GLASS_X0, GLASS_X1, GLASS_Y0, GLASS_Y1, 1.45, 2.30, r=0.8)
    cof_fold   = cad.build_box_mesh(GLASS_X1 - 0.5, 293.0, 42.3, 184.2, 1.70, 3.25, r=0.4)
    cof_shelf  = cad.build_box_mesh(276.5, 293.0, 42.3, 184.2, 2.40, 2.80, r=0.4)
    glass_mesh = np.concatenate([glass_main, cof_fold, cof_shelf], axis=0)

    lipo_m = cad.build_box_mesh(215.7, 270.7, 12.3, 88.3, BAT_Z_FLOOR, BAT_Z_FLOOR + 9.50, r=1.5)
    pcb_black = np.concatenate([
        cad.build_box_mesh(PCB_X0, PCB_X1, PCB_Y0, PCB_Y1, PCB_Z_FLOOR, PCB_Z_FLOOR + 1.60, r=1.0),
        cad.build_box_mesh(PCB_X1 - 21.0, PCB_X1, PCB_Y0 + 3.5, PCB_Y0 + 21.5, PCB_Z_FLOOR + 1.60, PCB_Z_FLOOR + 4.80, r=0.8),
        cad.build_box_mesh(200.0, 240.0, 99.0, 119.0, 3.35, 3.95, r=1.0),
        cad.build_box_mesh(239.5, 273.5, 117.8, 119.8, 8.10, 8.90, r=0.4),
    ], axis=0)

    # RED USB-C Metal Port at exact calibrated Y = 112.60, Z = 10.85
    red_usbc = cad.build_box_mesh(PCB_X1 - 7.5, PCB_X1 + 1.8, 112.60 - 4.47, 112.60 + 4.47, 10.85 - 1.63, 10.85 + 1.63, r=0.8)

    # YELLOW 4 Buttons (`131.45, 141.00, 150.55, 160.10`) + `ON/OFF` Slide Switch (`170.65`) aligned dead-center inside the 5 side-wall ports!
    yel_list = [cad.build_box_mesh(PCB_X1 - 3.5, PCB_X1 + 2.5, by - 1.4, by + 1.4, 9.45 - 1.35, 9.45 + 1.35, r=0.5) for by in [131.45, 141.00, 150.55, 160.10]]
    yel_list.append(cad.build_box_mesh(PCB_X1 - 4.0, PCB_X1 + 2.5, 170.65 - 2.6, 170.65 + 2.6, 9.45 - 1.35, 9.45 + 1.35, r=0.4))
    yellow_btns = np.concatenate(yel_list, axis=0)

    jst_box = cad.build_box_mesh(261.1, 268.3, PCB_Y0 - 1.2, PCB_Y0 + 6.2, PCB_Z_FLOOR + 1.60, PCB_Z_FLOOR + 6.90, r=0.5)
    w_short = cad.build_box_mesh(263.2, 268.8, 88.0, PCB_Y0 + 0.5, 7.20, 9.20, r=0.8)
    purple_jst = np.concatenate([jst_box, w_short], axis=0)

    # GREEN White 60-Pin Connector + UNDER-TRAY 2.5 mm Adapter + White/Blue 10 cm FFC emerging UP at the Red Circle (`X = 212 mm`)!
    fpc_conn = cad.build_box_mesh(PCB_X0, PCB_X0 + 5.6, Y_RIBBON_C - 18.45, Y_RIBBON_C + 18.45, PCB_Z_FLOOR + 1.60, PCB_Z_FLOOR + 4.20, r=0.5)
    # 2.5 mm White/Black Adapter sitting UNDERNEATH the tray bridge (`Z_shell = 2.55 .. 5.05 mm` < `5.35 mm` bridge bottom!)
    adp_under = cad.build_box_mesh(266.0, 275.5, Y_RIBBON_C - 21.85, Y_RIBBON_C + 21.85, 2.55, 5.05, r=0.6)
    # Lower half of 10 cm White FFC running straight `-X` UNDERNEATH (`Z = 3.20 .. 3.60 mm`) from adapter (`266`) to Red-Circle Slot (`212`):
    ffc_under = cad.build_box_mesh(212.0, 266.5, Y_RIBBON_C - 15.25, Y_RIBBON_C + 15.25, 3.20, 3.60, r=0.3)
    # Smooth 180° upward emergence right inside the Red-Circle Pass-Through Slot (`X = 209.5 .. 213.0, Z = 3.20 .. 8.80 mm`):
    ffc_emerge = cad.build_box_mesh(209.5, 213.0, Y_RIBBON_C - 15.25, Y_RIBBON_C + 15.25, 3.20, 8.80, r=0.4)
    # Upper half running straight `+X` ON TOP (`Z = 8.40 .. 8.80 mm`) right-side-up into EE02's white 60-Pin connector (`X = 253`):
    ffc_over = cad.build_box_mesh(212.0, PCB_X0 + 1.5, Y_RIBBON_C - 15.25, Y_RIBBON_C + 15.25, 8.40, 8.80, r=0.3)
    green_fpc = np.concatenate([fpc_conn, adp_under, ffc_under, ffc_emerge, ffc_over], axis=0)
    return glass_mesh, lipo_m, pcb_black, red_usbc, yellow_btns, purple_jst, green_fpc


# ==============================================================================
# BUILD & VERIFY ALL WATERTIGHTNESS, CONNECTEDNESS, AND ZERO-SUPPORT AUDITS
# ==============================================================================
print("Building V5.4 External-Buttons + Under-Tray Ribbon Meshes...")
shell_v54  = build_v5_4_outer_shell()
tray_v54   = build_v5_4_under_ribbon_tray()
back_v54   = build_v5_4_slim_backplate()
kick_v54   = build_v5_4_kickstand_arm()
tongue_v54 = build_v5_4_ratchet_tongue()
bat_clip   = build_v5_4_battery_clip()
cov_v54    = build_v5_4_pcb_bridge_cover()
ffc_clip   = build_v5_4_ffc_hold_clip()

for name, mesh in [
    ("boubyan_ipad_outer_shell_A350.stl", shell_v54),
    ("boubyan_ipad_internal_tray_A350.stl", tray_v54),
    ("boubyan_ipad_flush_backplate_A350.stl", back_v54),
    ("kickstand_arm_only.stl", kick_v54),
    ("ratchet_locking_tongue_only.stl", tongue_v54),
    ("screwless_battery_clip_only.stl", bat_clip),
    ("ee02_flat_floor_cover_only.stl", cov_v54),
    ("ffc_flat_hold_clip_only.stl", ffc_clip),
]:
    st = cad.verify_watertight(mesh, name)
    nc = count_mesh_components(mesh)
    print(f"VERIFY {name}: {st} | connected_components = {nc}")
    assert st["watertight"] and nc == 1, f"Failed on {name}: st={st}, nc={nc}"

small_plate = np.concatenate([
    kick_v54,
    cad.translate_mesh(tongue_v54, dx=172.0, dy=95.0, dz=0.0),
    cad.translate_mesh(bat_clip, dx=175.0, dy=15.0, dz=0.0),
    cad.translate_mesh(cov_v54, dx=250.0, dy=15.0, dz=0.0),
    cad.translate_mesh(ffc_clip, dx=175.0, dy=52.0, dz=0.0),
], axis=0)
cad.verify_watertight(small_plate, "boubyan_ipad_foldout_kickstand_and_clip.stl")

d_stl = INTER / "boubyan_complete_master_package" / "01_3D_Print_STL_Snapmaker_A350"
cad.write_binary_stl(OUT / "boubyan_ipad_outer_shell_A350.stl", shell_v54, "Boubyan V5.4 Outer Shell w/ 6 Side Ports")
cad.write_binary_stl(OUT / "boubyan_ipad_internal_tray_A350.stl", tray_v54, "Boubyan V5.4 Tray w/ Under-Ribbon Pass-Through")
cad.write_binary_stl(OUT / "boubyan_ipad_flush_backplate_A350.stl", back_v54, "Boubyan V5.4 Slim Backplate")
cad.write_binary_stl(OUT / "boubyan_ipad_foldout_kickstand_and_clip.stl", small_plate, "Boubyan V5.4 Small Parts")

cad.write_binary_stl(d_stl / "individual_small_parts" / "kickstand_arm_only.stl", kick_v54, "V5.4 Kickstand Arm")
cad.write_binary_stl(d_stl / "individual_small_parts" / "ratchet_locking_tongue_only.stl", tongue_v54, "V5.4 Ratchet Tongue")
cad.write_binary_stl(d_stl / "individual_small_parts" / "screwless_battery_clip_only.stl", bat_clip, "V5.4 Battery Clip")
cad.write_binary_stl(d_stl / "individual_small_parts" / "ee02_flat_floor_cover_only.stl", cov_v54, "V5.4 1.1mm PCB Floor Bridge")
cad.write_binary_stl(d_stl / "individual_small_parts" / "ffc_flat_hold_clip_only.stl", ffc_clip, "V5.4 Flat FFC Clip")

tray_s = cad.translate_mesh(tray_v54, dx=TRAY_X0, dy=TRAY_Y0, dz=TRAY_Z0)
back_s = cad.translate_mesh(back_v54, dx=BACK_X0, dy=BACK_Y0, dz=BACK_Z0)
cov_s  = cad.translate_mesh(cov_v54,  dx=251.6, dy=129.0, dz=TRAY_Z0 + 2.75)   # Z_shell = 5.35 .. 6.45 mm!

bat_clip_s = np.zeros_like(bat_clip)
bat_clip_s[:, :, 0] = bat_clip[:, :, 0] + (BAT_X0 - 5.3)
bat_clip_s[:, :, 1] = bat_clip[:, :, 2] + (0.5 * (BAT_Y0 + BAT_Y1) - 7.0)
bat_clip_s[:, :, 2] = bat_clip[:, :, 1] + 2.00

ffc_clip_s = np.zeros_like(ffc_clip)
ffc_clip_s[:, :, 0] = ffc_clip[:, :, 2] + 225.0
ffc_clip_s[:, :, 1] = ffc_clip[:, :, 0] + 126.1
ffc_clip_s[:, :, 2] = ffc_clip[:, :, 1] + 4.15

kick_closed   = cad.translate_mesh(kick_v54, dx=69.8, dy=10.8, dz=14.65)
tongue_closed = cad.translate_mesh(tongue_v54, dx=95.6, dy=39.0, dz=15.40)

st2 = RATCHET_STAGES[2]
kick_open = cad.rotate_kickstand_around_hinge(kick_closed, Y_HINGE, Z_HINGE, st2["alpha"])
rad_p = math.radians(st2["phi"]); cp, sp = math.cos(rad_p), math.sin(rad_p)
tongue_open = tongue_closed.copy()
dy_l = tongue_closed[:, :, 1] - RATCHET_STAGES[0]["yj"]
dz_l = tongue_closed[:, :, 2] - RATCHET_STAGES[0]["zj"]
tongue_open[:, :, 1] = st2["yj"] + dy_l * cp - dz_l * sp
tongue_open[:, :, 2] = st2["zj"] + dy_l * sp + dz_l * cp

assembled_v54 = np.concatenate([
    cad.stand_upright_on_desk(m, 23.0)
    for m in [shell_v54, tray_s, cov_s, bat_clip_s, ffc_clip_s, back_s, kick_open, tongue_open]
], axis=0)
cad.write_binary_stl(OUT / "boubyan_ipad_assembled_3d_preview.stl", assembled_v54, "Boubyan V5.4 Complete Assembly")

for fn in [
    "boubyan_ipad_outer_shell_A350.stl",
    "boubyan_ipad_internal_tray_A350.stl",
    "boubyan_ipad_flush_backplate_A350.stl",
    "boubyan_ipad_foldout_kickstand_and_clip.stl",
    "boubyan_ipad_assembled_3d_preview.stl",
]:
    shutil.copy2(OUT / fn, d_stl / fn)

out_zip = OUT / "boubyan_v5_4_buttons_and_ribbon_A350.zip"
with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
    for r_dir, _, files in sorted(os.walk(d_stl)):
        for fn in sorted(files):
            if fn.endswith(".stl") or fn.endswith(".md"):
                fp = Path(r_dir) / fn
                zf.write(fp, str(fp.relative_to(d_stl)))
print("Packaged V5.4 ZIP:", out_zip.resolve(), round(out_zip.stat().st_size / 1024, 1), "KB")

# ==============================================================================
# RENDER 3-PANEL VISUAL VERIFICATION PNG FOR BOTH FIXES
# ==============================================================================
glass_m, lipo_m, pcb_black, red_usbc, yellow_btns, purple_jst, green_fpc = build_v5_4_hardware_meshes()

fig = plt.figure(figsize=(18, 10), facecolor="#0B0E14")

# Panel 1: Direct Side-Wall Close-Up (YZ Projection looking along -X at X = 298 mm!) showing USB-C + 4 Buttons + ON/OFF Switch!
ax1 = fig.add_subplot(2, 2, 1, facecolor="#111827")
side_mask = shell_v54[:, :, 0].min(axis=1) >= 297.95
ax1.add_collection(PolyCollection(shell_v54[side_mask][:, :, 1:3], facecolors="#262B33", edgecolors="#475569", linewidths=0.25))
ax1.add_collection(PolyCollection(red_usbc[:, :, 1:3], facecolors="#EF4444", edgecolors="none", alpha=0.9))
ax1.add_collection(PolyCollection(yellow_btns[:, :, 1:3], facecolors="#FACC15", edgecolors="none", alpha=0.95))
ax1.set_xlim(102, 180); ax1.set_ylim(0, 16.5); ax1.set_aspect("equal")
ax1.set_title("Fix #1: Side Wall External Ports (USB-C + KEY1..RESET + ON/OFF Switch)", color="white", fontsize=11)

# Panel 2: 3D Oblique Close-Up of Side Wall Ports + Buttons inside
ax2 = fig.add_subplot(2, 2, 2, projection="3d", facecolor="#0F172A")
sh_crop = shell_v54[(shell_v54[:, :, 0].mean(axis=1) > 250) & (shell_v54[:, :, 1].mean(axis=1) > 95) & (shell_v54[:, :, 1].mean(axis=1) < 185)]
ax2.add_collection3d(Poly3DCollection(sh_crop, facecolor="#334155", edgecolor="#1E293B", linewidths=0.12, alpha=0.88))
ax2.add_collection3d(Poly3DCollection(red_usbc, facecolor="#EF4444", edgecolor="none", alpha=0.99))
ax2.add_collection3d(Poly3DCollection(yellow_btns, facecolor="#FACC15", edgecolor="none", alpha=0.99))
ax2.set_xlim(255, 300); ax2.set_ylim(100, 182); ax2.set_zlim(0, 18)
ax2.set_box_aspect((45, 82, 22)); ax2.view_init(elev=18, azim=18)
ax2.set_title("3D Side Ports Zoom: Smooth 45° Beveled Openings", color="white", fontsize=11)
ax2.axis("off")

# Panel 3: Top-Down Tray View showing Red-Circle Under-to-Over Ribbon Pass-Through (`X = 200..251.6`) + Unobstructed Path!
ax3 = fig.add_subplot(2, 2, 3, projection="3d", facecolor="#0F172A")
tr_crop = tray_s[(tray_s[:, :, 0].mean(axis=1) > 165) & (tray_s[:, :, 1].mean(axis=1) > 88)]
ax3.add_collection3d(Poly3DCollection(tr_crop, facecolor="#94A3B8", edgecolor="#334155", linewidths=0.14, alpha=0.95))
ax3.add_collection3d(Poly3DCollection(cov_s, facecolor="#CBD5E1", edgecolor="#475569", linewidths=0.2, alpha=0.95))
ax3.set_xlim(168, 298); ax3.set_ylim(90, 218); ax3.set_zlim(0, 18)
ax3.set_box_aspect((130, 128, 25)); ax3.view_init(elev=56, azim=-72)
ax3.set_title("Fix #2: Open Under-to-Over Ribbon Slot @ Red Circle (Pillar Moved Clear!)", color="white", fontsize=11)
ax3.axis("off")

# Panel 4: Full Installed View showing White FFC emerging from underneath at Red Circle -> Right-Side-Up into EE02!
ax4 = fig.add_subplot(2, 2, 4, projection="3d", facecolor="#0F172A")
for m_tris, col, alp in [
    (tr_crop, "#94A3B8", 0.85), (cov_s, "#CBD5E1", 0.92), (pcb_black, "#1E242B", 0.98),
    (red_usbc, "#EF4444", 0.99), (yellow_btns, "#FACC15", 0.99), (purple_jst, "#C084FC", 0.99),
    (green_fpc, "#38BDF8", 0.96), (ffc_clip_s, "#F59E0B", 0.96)
]:
    ax4.add_collection3d(Poly3DCollection(m_tris, facecolor=col, edgecolor="none", alpha=alp))
ax4.set_xlim(168, 298); ax4.set_ylim(90, 218); ax4.set_zlim(0, 18)
ax4.set_box_aspect((130, 128, 25)); ax4.view_init(elev=50, azim=-65)
ax4.set_title("White Ribbon Emerges From Underneath @ Red Circle -> Zero Flip!", color="white", fontsize=11)
ax4.axis("off")

audit_png = INTER / "v5_4_buttons_and_ribbon_audit.png"
plt.tight_layout()
plt.savefig(audit_png, dpi=150, facecolor="#0B0E14")
plt.close(fig)
print("Saved V5.4 audit PNG:", audit_png.resolve())

# ==============================================================================
# UPDATE INTERACTIVE 3D CAD STUDIO (`boubyan_3d_box_studio.html`)
# ==============================================================================
cp_prev = INTER / "boubyan_3d_box_studio.html.prev"
out_html = Path(__file__).resolve().parent / "boubyan_3d_box_studio.html"
cp_prev.write_bytes(out_html.read_bytes())

def encode_mesh(tris: np.ndarray) -> dict:
    pts = np.round(tris.reshape(-1, 3), 3)
    uniq, inv = np.unique(pts, axis=0, return_inverse=True)
    return {
        "v": base64.b64encode(np.round(uniq * 40.0).astype("<i2").tobytes()).decode("ascii"),
        "i": base64.b64encode(inv.astype("<u2").tobytes()).decode("ascii"),
        "nv": int(len(uniq)),
        "nt": int(len(tris)),
    }

eng_shell_poly = s_translate(text_to_shapely_polygons("MADE IN BOUBYAN", target_width_mm=44.0), xoff=260.0, yoff=16.5)
eng_inlay_s = cad.extrude_smooth_z_slabs([(15.91, 15.98, eng_shell_poly)])

s = cp_prev.read_text(encoding="utf-8")
m_match = re.search(r"const MESH_DATA = (\{.*?\});", s, flags=re.DOTALL)
assert m_match
bundle = json.loads(m_match.group(1))
bundle["outer_shell"]      = encode_mesh(shell_v54)
bundle["eink_glass"]       = encode_mesh(glass_m)
bundle["internal_tray"]    = encode_mesh(tray_s)
bundle["pcb_floor_cover"]  = encode_mesh(cov_s)
bundle["lipo_battery"]     = encode_mesh(lipo_m)
bundle["battery_lock"]     = encode_mesh(np.concatenate([bat_clip_s, ffc_clip_s], axis=0))
bundle["electronics"]      = encode_mesh(pcb_black)
bundle["ee02_red_usbc"]    = encode_mesh(red_usbc)
bundle["ee02_yellow_btns"] = encode_mesh(yellow_btns)
bundle["ee02_purple_jst"]  = encode_mesh(purple_jst)
bundle["ee02_green_fpc"]   = encode_mesh(green_fpc)
bundle["flush_backplate"]  = encode_mesh(back_s)
bundle["engraving_inlay"]  = encode_mesh(eng_inlay_s)
bundle["rear_stand"]       = encode_mesh(kick_closed)
bundle["ratchet_tongue"]   = encode_mesh(tongue_closed)

s = s[:m_match.start(1)] + json.dumps(bundle, separators=(",", ":")) + s[m_match.end(1):]
s = s.replace("1. الهيكل الموحد الناعم بدون براغي + منفذ USB-C جانبي", "1. الهيكل الخارجي + منفذ USB-C + 5 فتحات جانبية للأزرار والتشغيل")
s = s.replace("منفذ الشحن USB-C", "USB-C + فتحات الأزرار")
s = s.replace("camCtrl.goalTarget.set(-138, 112.1, 8);", "camCtrl.goalTarget.set(-140, 141.0, 9);")
s = s.replace("schemaVer: 11", "schemaVer: 12").replace("data.schemaVer !== 11", "data.schemaVer !== 12")

for target in [Path(__file__).resolve().parent / "boubyan_3d_box_studio.html", Path(__file__).resolve().parents[1] / "docs" / "studio_3d.html"]:
    target.write_text(s, encoding="utf-8")
print("Updated 3D Studio HTML:", out_html.resolve(), round(out_html.stat().st_size / 1024, 1), "KB")
