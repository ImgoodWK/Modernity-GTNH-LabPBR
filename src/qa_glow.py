# -*- coding: utf-8 -*-
"""Count speckle: unlit pixels sitting inside a lit region.

A pixel that is opaque, not emitting, yet has five or more of its eight
neighbours lit is almost certainly a light-face pixel that a threshold missed.
Renders as a dotted panel in game. Sorted by hole/lit ratio.

Usage
    python src/qa_glow.py
    python src/qa_glow.py --top 30
"""
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pnglib

ROOT = os.environ.get('GTNH_ROOT') or os.getcwd()  # run from the instance root
EMIT = os.path.join(ROOT, 'build', 'Emissive.zip')
ALBEDO_PACKS = [
    '1UU-Tex-2.9x',
    'Modernity-2.9.x-2026-10-26.zip',
    'Modernity-GTNH-Dark-UI-2026-11-02.zip',
    'AE2-Dark-Mode.v.1.24.zip',
    'Modernity-32x-S2X-v2.zip',
    'Modernity32x-Restore-v1.zip',
]


def load_index():
    vis, zips = {}, {}
    for name in ALBEDO_PACKS:
        p = os.path.join(ROOT, 'resourcepacks', name)
        if not os.path.exists(p):
            continue
        if os.path.isdir(p):
            for r, _d, fs in os.walk(p):
                for f in fs:
                    vis[os.path.relpath(os.path.join(r, f), p).replace('\\', '/')] = name
        else:
            z = zipfile.ZipFile(p)
            zips[name] = z
            for m in z.namelist():
                vis[m] = name
    return vis, zips


def stats(w, field, px):
    lit = [field[i] > 0.02 for i in range(w * w)]
    n_lit = sum(lit)
    if not n_lit:
        return 0, 0, 0.0
    holes = 0
    for y in range(1, w - 1):
        for x in range(1, w - 1):
            i = y * w + x
            if px[i * 4 + 3] < 48:
                continue
            nb = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx or dy:
                        if lit[(y + dy) * w + x + dx]:
                            nb += 1
            if nb >= 5 and not lit[i]:
                holes += 1
    return holes, n_lit, holes / float(n_lit)


def main():
    top = 30
    av = sys.argv[1:]
    for i, a in enumerate(av):
        if a == '--top':
            top = int(av[i + 1])
    vis, zips = load_index()
    ez = zipfile.ZipFile(EMIT)
    rows = []
    for n in ez.namelist():
        if not n.endswith('_s.png'):
            continue
        rel = n[:-6] + '.png'
        name = vis.get(rel)
        if not name:
            continue
        z = zips.get(name)
        if z is not None:
            b = z.read(rel)
        else:
            fp = os.path.join(ROOT, 'resourcepacks', name, rel.replace('/', os.sep))
            if not os.path.isfile(fp):
                continue
            b = open(fp, 'rb').read()
        w, h, alb = pnglib.decode(b)
        if alb is None:
            continue
        sw, sh, sp = pnglib.decode(ez.read(n))
        if sp is None:
            continue
        if h > w:
            h = w
            alb = alb[:w * w * 4]
        field = [sp[i] / 255.0 for i in range(3, w * w * 4, 4)]
        holes, n_lit, ratio = stats(w, field, alb)
        rows.append((ratio, holes, n_lit, n.split('textures/blocks/')[-1], w))

    rows.sort(reverse=True)
    bad = [r for r in rows if r[1] >= 3 and r[0] > 0.03]
    print('%d maps, %d with hole/lit > 3%% and at least 3 holes' % (len(rows), len(bad)))
    print('%-42s %6s %6s %6s %s' % ('sprite', 'size', 'lit', 'holes', 'ratio'))
    for r, holes, n_lit, nm, w in rows[:top]:
        print('%-42s %5dx%-3d %5d %5d %6.1f%%' % (nm, w, w, n_lit, holes, r * 100))
    print('\ntotal hole pixels %d across %d maps'
          % (sum(r[1] for r in rows), sum(1 for r in rows if r[1])))


if __name__ == '__main__':
    main()
