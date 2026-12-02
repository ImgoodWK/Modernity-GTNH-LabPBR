#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Count dark blobs fully enclosed by lit pixels.

Judged on real emission (alpha decoded through the shader curve), not on the
raw alpha value, so a value that looks lit but emits almost nothing does not
count as a wall.

Usage
    python src/qa_holes.py
    python src/qa_holes.py --top 20
"""
import sys
import os
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pnglib

ROOT = os.environ.get('GTNH_ROOT') or os.getcwd()  # run from the instance root
RP = os.path.join(ROOT, 'resourcepacks')
EMIT = os.path.join(ROOT, 'build', 'Emissive.zip')


def e_of(a):
    if a <= 0:
        return 0.0
    if a >= 255:
        return 0.0
    x = a / 255.0
    return x ** (2.5 + 2.0 * x)


def holes(w, e, dark=0.012):
    """Return [(size, cells)] for dark blobs the lit region completely encloses."""
    n = w * w
    lit = [e[i] >= dark for i in range(n)]
    # Flood from the border through unlit pixels: that is the outside.
    seen = [False] * n
    stack = []
    for x in range(w):
        for i in (x, (w - 1) * w + x):
            if not lit[i] and not seen[i]:
                seen[i] = True
                stack.append(i)
    for y in range(w):
        for i in (y * w, y * w + w - 1):
            if not lit[i] and not seen[i]:
                seen[i] = True
                stack.append(i)
    while stack:
        i = stack.pop()
        x, y = i % w, i // w
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            xx, yy = x + dx, y + dy
            if 0 <= xx < w and 0 <= yy < w:
                j = yy * w + xx
                if not lit[j] and not seen[j]:
                    seen[j] = True
                    stack.append(j)
    # Whatever the flood did not reach is a hole; group it into components.
    out = []
    vis = [False] * n
    for i in range(n):
        if lit[i] or seen[i] or vis[i]:
            continue
        comp = [i]
        vis[i] = True
        q = [i]
        while q:
            k = q.pop()
            x, y = k % w, k // w
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and 0 <= yy < w:
                    j = yy * w + xx
                    if not lit[j] and not vis[j] and not seen[j]:
                        vis[j] = True
                        comp.append(j)
                        q.append(j)
        out.append(comp)
    return out, sum(lit)


def scan(path=EMIT, top=40, min_lit=0.02):
    z = zipfile.ZipFile(path)
    rows = []
    for name in z.namelist():
        if not name.endswith('_s.png'):
            continue
        try:
            w, h, px = pnglib.decode(z.read(name))
        except Exception:
            continue
        if px is None or w != h or w == 0:
            continue
        e = [e_of(px[i]) for i in range(3, w * w * 4, 4)]
        hs, nlit = holes(w, e)
        if nlit < w * w * min_lit:
            continue
        tot = sum(len(c) for c in hs)
        big = [c for c in hs if len(c) >= 4]
        if not big:
            continue
        rows.append((tot / float(nlit), tot, len(big), max(len(c) for c in big),
                     name.split('textures/blocks/')[-1]))
    rows.sort(reverse=True)
    print('%d maps with enclosed dark blobs' % len(rows))
    print('%8s %6s %5s %7s  %s' % ('hole/lit', 'pixels', 'blobs', 'largest', 'sprite'))
    for r, tot, nb, mx, nm in rows[:top]:
        print('%7.1f%% %6d %5d %7d  %s' % (r * 100, tot, nb, mx, nm))
    return rows


if __name__ == '__main__':
    top = 40
    for i, a in enumerate(sys.argv):
        if a == '--top':
            top = int(sys.argv[i + 1])
    scan(top=top)
