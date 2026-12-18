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
SAFE_TOP, SAFE_BOTTOM = 250, 340        # Instagram story header / reply bar
MARGIN = 36

# Phase 1 timing (seconds)
P1_START, P1_END = 0.1, 9.0            # last run *starts* before P1_END
LIFE = 1.15                             # each run on screen this long
DRAW, FADE = 0.35, 0.25                 # route draw-in, fade-out at end of life
SQ = 118                                # route square (px)
FS = 21                                 # km line font size; pace is 0.8x
BOX_W, BOX_H = 140, SQ + 50             # route + two small text lines
GAP = 6

# Phase 2 (finale)
FINALE_AT = [10.2, 10.9, 11.6]          # 10K, half, marathon appear
FINALE_LABELS = [("10K", "FASTEST 10K"), ("HALF", "FASTEST HALF"), ("MARATHON", "FASTEST MARATHON")]


def fmt_time(sec):
    h, rem = divmod(int(round(sec)), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def coords_for(r):
    return decode_polyline(r["polyline"]) if r["polyline"] else fake_route(int(r["id"]), r["distance_km"])


def pace_of(r):
    return (r["avg_pace"] or "").replace(" /km", "/km")


def place_phase1(runs, rng):
    """Random start times; each run gets a random spot free of anything on screen with it."""
    n = len(runs)
    step = (P1_END - P1_START) / n  # evenly spaced, lightly jittered
    starts = [P1_START + (k + rng.uniform(-0.3, 0.3)) * step for k in range(n)]
    order = list(range(n))
    rng.shuffle(order)  # runs appear in random order, not by date
    placed = []         # (x, y, t0, t1)
    overlaps = 0
    items = []
    for t0, i in zip(starts, order):
        t1 = t0 + LIFE
        live = [p for p in placed if p[2] < t1 + 0.05 and t0 < p[3] + 0.05]
        # Best of many random spots: no overlap if possible, else least overlap.
        spot, best = None, None
        for _ in range(1500):
            x = rng.uniform(MARGIN, W - MARGIN - BOX_W)
            y = rng.uniform(SAFE_TOP + MARGIN, H - SAFE_BOTTOM - MARGIN - BOX_H)
            ov = sum(max(0, min(x + BOX_W + GAP, px + BOX_W) - max(x, px - GAP)) *
                     max(0, min(y + BOX_H + GAP, py + BOX_H) - max(y, py - GAP)) for px, py, _, _ in live)
            if best is None or ov < best:
                spot, best = (x, y), ov
                if ov == 0:
                    break
        overlaps += best > 0
        x, y = spot
        placed.append((x, y, t0, t1))
        r = runs[i]
        d = route_path(coords_for(r), x + (BOX_W - SQ) / 2, y, SQ, SQ, pad=0.05)
        items.append({
            "d": d, "w": 3.2, "t0": t0, "t1": t1,
            "cx": x + BOX_W / 2, "ty": y + SQ + FS,
            "lines": [f'{r["distance_km"]:.1f} km', pace_of(r)],
            "sizes": [FS, FS * 0.8], "weights": [800, 500],
        })
    print(f"phase 1: {overlaps} of {n} runs had to overlap a neighbour")
    return items


def finale_items(runs_by_id, bests):
    """Three big blocks, zig-zagging down the safe band; stay until the end."""
    band_top, band_bot = SAFE_TOP + 20, H - SAFE_BOTTOM - 20
    row_h = (band_bot - band_top) / 3
    sq = 330
    items = []
    for k, ((key, title), t0) in enumerate(zip(FINALE_LABELS, FINALE_AT)):
        b = bests[key]
        r = runs_by_id[b["activity_id"]]
        y = band_top + k * row_h + (row_h - sq) / 2
        left = k % 2 == 0
        rx = MARGIN + 10 if left else W - MARGIN - 10 - sq
        d = route_path(coords_for(r), rx, y, sq, sq, pad=0.04)
        tx = rx + sq + 40 if left else rx - 40
        anchor = "start" if left else "end"
        date = datetime.fromisoformat(r["start_local"])
        cy = y + sq / 2
        items.append({
            "d": d, "w": 6, "t0": t0, "t1": DURATION + 1, "big": True,
            "anchor": anchor, "tx": tx,
            "texts": [
                {"t": title, "y": cy - 62, "size": 34, "weight": 800, "fill": ACCENT, "ls": 2},
                {"t": fmt_time(b["seconds"]), "y": cy + 28, "size": 96, "weight": 800},
                {"t": f'{r["distance_km"]:.1f} km · {pace_of(r)}', "y": cy + 76, "size": 30, "weight": 600},
                {"t": f'{date:%d %b} · {r["name"]}', "y": cy + 114, "size": 24, "weight": 500, "fill": "#e6e6e6"},
            ],
        })
    return items


def main():
    rng = random.Random(2026)
    data = json.load(open(DATA, encoding="utf-8"))
    runs, bests = data["runs"], data["best_efforts_2026"]
    best_ids = {b["activity_id"] for b in bests.values()}
    by_id = {r["id"]: r for r in runs}
    regular = [r for r in runs if r["id"] not in best_ids]
    items = place_phase1(regular, rng) + finale_items(by_id, bests)
    spec = {"width": W, "height": H, "fps": FPS, "duration": DURATION, "draw": DRAW, "fade": FADE,
            "color": ACCENT, "items": items}
    os.makedirs(OUT, exist_ok=True)
    json.dump(spec, open(os.path.join(OUT, "spec.json"), "w"), ensure_ascii=False)
    peak = max(sum(1 for it in items if it["t0"] <= t / 10 < it["t1"]) for t in range(150))
    print(f"{len(regular)} runs + 3 bests, {DURATION}s @ {FPS}fps, up to {peak} on screen")


if __name__ == "__main__":
    main()
