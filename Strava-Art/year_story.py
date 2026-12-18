#!/usr/bin/env python3
"""Spec for the 15 s "year in runs" Instagram Story (transparent PNG frames).

Phase 1: every run of the year pops up somewhere on screen (orange route, km and
pace underneath, small) and disappears again, a few dozen on screen at a time.
Phase 2: the year's fastest 10K, half marathon and marathon come in bigger and
stay on screen until the end.

Input:  data/runs_2026.json   ({"runs": [...], "best_efforts_2026": {...}})
Output: out/year/spec.json     (rendered by year_story.js)
"""
import json
import os
import random
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from render import ACCENT, decode_polyline, fake_route, route_path  # noqa: E402

DATA = os.path.join(HERE, "data", "runs_2026.json")
OUT = os.path.join(HERE, "out", "year")

W, H, FPS, DURATION = 1080, 1920, 30, 15.0
SAFE_TOP, SAFE_BOTTOM = 160, 220        # keep clear of the story header / reply bar
MARGIN = 28

# Phase 1 timing (seconds)
P1_START, P1_END = 0.1, 11.0            # last run *starts* before P1_END
LIFE = 1.15                             # each run on screen this long
DRAW, FADE = 0.35, 0.25                 # route draw-in, fade-out at end of life
SQ = 118                                # route square (px) at scale 1
FS = 21                                 # km line font size at scale 1; pace is 0.8x
BOX_W, BOX_H = 140, SQ + 50             # route + two small text lines, at scale 1
SCALE_RANGE = (0.8, 1.2)                # each run gets a random size in this range
GAP = 6
VACATED = 0.9                           # avoid spots freed less than this many s ago

# Phase 2 (finale): the year's bests come in late and stay to the end
FINALE_AT = [12.0, 12.45, 12.9]         # 10K, half, marathon appear
FINALE_KEYS = ["10K", "HALF", "MARATHON"]
FIN_SQ = 240


def fmt_time(sec):
    h, rem = divmod(int(round(sec)), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def coords_for(r):
    return decode_polyline(r["polyline"]) if r["polyline"] else fake_route(int(r["id"]), r["distance_km"])


def pace_of(r):
    return (r["avg_pace"] or "").replace(" /km", "/km")


def overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return (max(0, min(ax + aw + GAP, bx + bw) - max(ax, bx - GAP)) *
            max(0, min(ay + ah + GAP, by + bh) - max(ay, by - GAP)))


def place_phase1(runs, rng, reserved):
    """Each run gets a random time, size and spot.

    A spot must be free of everything on screen with it, and is also kept away from
    spots that were vacated a moment ago, so runs don't keep reappearing in the same
    "slots". `reserved` holds (rect, t0, t1) areas taken by the finale.
    """
    n = len(runs)
    step = (P1_END - P1_START) / n  # irregular but without big clumps
    starts = sorted(min(P1_END, max(P1_START, P1_START + (k + rng.uniform(-1.5, 1.5)) * step)) for k in range(n))
    order = list(range(n))
    rng.shuffle(order)  # random order, not by date
    placed = list(reserved)  # (rect, t0, t1)
    overlaps = 0
    items = []
    for t0, i in zip(starts, order):
        sc = rng.uniform(*SCALE_RANGE)
        bw, bh = BOX_W * sc, BOX_H * sc
        t1 = t0 + LIFE
        live = [p for p in placed if p[1] < t1 + 0.05 and t0 < p[2] + 0.05]
        recent = [p[0] for p in placed if t0 - VACATED <= p[2] <= t0 + 0.05]
        best, best_score = None, None
        for _ in range(600):
            rect = (rng.uniform(MARGIN, W - MARGIN - bw),
                    rng.uniform(SAFE_TOP + MARGIN, H - SAFE_BOTTOM - MARGIN - bh), bw, bh)
            ov = sum(overlap(rect, p[0]) for p in live)
            cx, cy = rect[0] + bw / 2, rect[1] + bh / 2
            near = sum(1 for r in recent
                       if abs(cx - (r[0] + r[2] / 2)) < 170 and abs(cy - (r[1] + r[3] / 2)) < 200)
            score = ov * 10 + near * 4000 + rng.uniform(0, 1500)
            if best_score is None or score < best_score:
                best, best_score = rect, score
        overlaps += sum(overlap(best, p[0]) for p in live) > 0
        placed.append((best, t0, t1))
        x, y = best[0], best[1]
        sq, fs = SQ * sc, FS * sc
        r = runs[i]
        d = route_path(coords_for(r), x + (bw - sq) / 2, y, sq, sq, pad=0.05)
        items.append({
            "d": d, "w": round(3.2 * sc, 2), "t0": t0, "t1": t1,
            "cx": x + bw / 2, "ty": y + sq + fs,
            "lines": [f'{r["distance_km"]:.1f} km', pace_of(r)],
            "sizes": [fs, fs * 0.8], "weights": [800, 500],
        })
    print(f"phase 1: {overlaps} of {n} runs touch a neighbour")
    return items


def finale_items(runs_by_id, bests, rng):
    """The three bests, loosely zig-zagging down the screen; they stay until the end.

    Returns (items, reserved) where reserved are their areas for phase-1 placement."""
    band_top, band_bot = SAFE_TOP + 40, H - SAFE_BOTTOM - 40
    row_h = (band_bot - band_top) / 3
    sq = FIN_SQ
    items, reserved = [], []
    for k, (key, t0) in enumerate(zip(FINALE_KEYS, FINALE_AT)):
        b = bests[key]
        r = runs_by_id[b["activity_id"]]
        y = band_top + k * row_h + (row_h - sq) / 2 + rng.uniform(-30, 30)
        left = k % 2 == 0
        rx = (MARGIN + rng.uniform(30, 90)) if left else (W - MARGIN - sq - rng.uniform(30, 90))
        d = route_path(coords_for(r), rx, y, sq, sq, pad=0.04)
        tx = rx + sq + 30 if left else rx - 30
        anchor = "start" if left else "end"
        date = datetime.fromisoformat(r["start_local"])
        cy = y + sq / 2
        items.append({
            "d": d, "w": 5, "t0": t0, "t1": DURATION + 1, "big": True,
            "anchor": anchor, "tx": tx,
            "texts": [
                {"t": fmt_time(b["seconds"]), "y": cy + 4, "size": 74, "weight": 800},
                {"t": f'{r["distance_km"]:.1f} km · {pace_of(r)}', "y": cy + 44, "size": 26, "weight": 600},
                {"t": f'{date:%d %b} · {r["name"]}', "y": cy + 76, "size": 21, "weight": 500, "fill": "#f0f0f0"},
            ],
        })
        x0 = min(rx, tx - 440) if not left else rx
        reserved.append(((x0, y, sq + 470, sq), t0, DURATION + 1))
    return items, reserved


def main():
    rng = random.Random(2026)
    data = json.load(open(DATA, encoding="utf-8"))
    runs, bests = data["runs"], data["best_efforts_2026"]
    best_ids = {b["activity_id"] for b in bests.values()}
    by_id = {r["id"]: r for r in runs}
    regular = [r for r in runs if r["id"] not in best_ids]
    fin, reserved = finale_items(by_id, bests, rng)
    items = place_phase1(regular, rng, reserved) + fin
    spec = {"width": W, "height": H, "fps": FPS, "duration": DURATION, "draw": DRAW, "fade": FADE,
            "color": ACCENT, "items": items}
    os.makedirs(OUT, exist_ok=True)
    json.dump(spec, open(os.path.join(OUT, "spec.json"), "w"), ensure_ascii=False)
    peak = max(sum(1 for it in items if it["t0"] <= t / 10 < it["t1"]) for t in range(150))
    print(f"{len(regular)} runs + 3 bests, {DURATION}s @ {FPS}fps, up to {peak} on screen")


if __name__ == "__main__":
    main()
