# -*- coding: utf-8 -*-
"""Build ``build/restore.zip`` — repair glow layers a 32x pack damaged.

Local use only. The output contains verbatim third-party pixels copied out of
mod jars and lower-priority packs, so it must not be redistributed.

Four failure modes are detected by comparing the winning override against the
best intact copy further down the stack:

    erase   override is fully transparent while the original had content
    freeze  original is a multi-frame animation, override is a single frame
    aspect  original is one static frame, override is a multi-frame strip with
            no ``.mcmeta`` — every frame gets squashed into one tile
    light   the name says it is a light layer (Lights / _Light / GLOW / Bright)
            but the lit area shrank sharply

For each hit the script walks down the pack stack to the first intact version
and copies that, together with a matching ``.mcmeta`` so the restored image does
not inherit someone else's frame table. Mod jars are the last resort.

Usage
    python src/build_repair.py           # dry run, writes a plan only
    python src/build_repair.py --go      # write the pack
"""
import os
import json
import re
import struct
import sys
import zipfile
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pnglib
from audit_pixloss import base_textures

ROOT = os.environ.get('GTNH_ROOT') or os.getcwd()  # run from the instance root
RPD = os.path.join(ROOT, 'resourcepacks')
MODS = os.path.join(ROOT, 'mods')
BUILD = os.path.join(ROOT, 'build')
OUT = os.path.join(BUILD, 'restore.zip')

LIGHT_RE = re.compile(
    r"(Lights?|_Light|LIGHT|GLOW|Glow|glow|Bright|BRIGHT|Brightness)$")

# Names this script's own output may be installed under.
SELF_RE = re.compile(r"restore", re.I)


def frames(w, h):
    return max(1, h // w) if w and h % w == 0 else 1


def op_ratio(w, h, px):
    if not px:
        return -1.0
    n = 0
    for i in range(3, len(px), 4):
        if px[i] >= 128:
            n += 1
    return n / (w * h)


class Src:
    """One readable texture source: a pack directory or a zip."""

    def __init__(self, name):
        self.name = name
        p = os.path.join(RPD, name)
        self.dir = None
        self.zip = None
        self.names = None
        if os.path.isdir(p):
            self.dir = p
        elif os.path.isfile(p):
            self.zip = zipfile.ZipFile(p)
            self.names = set(self.zip.namelist())

    def has(self, rel):
        if self.dir:
            return os.path.isfile(os.path.join(self.dir, rel.replace('/', os.sep)))
        return rel in self.names

    def read(self, rel):
        if self.dir:
            return open(os.path.join(self.dir, rel.replace('/', os.sep)), 'rb').read()
        return self.zip.read(rel)


def pick_meta(rel, src_obj, fr, jar):
    """Pick an mcmeta whose frame count matches the restored image.

    A declaration with the wrong frame count is worse than none — a static
    image played as a strip shows one squeezed tile. If nothing matches and the
    image has multiple frames, synthesise a plain declaration.
    """
    cands = []
    if src_obj is not None and src_obj.has(rel + '.mcmeta'):
        cands.append(src_obj.read(rel + '.mcmeta'))
    z = jar.get(rel + '.mcmeta')
    if z is not None:
        cands.append(z.read(rel + '.mcmeta'))
    for c in cands:
        try:
            m = json.loads(c.decode('utf-8'))
        except Exception:
            continue
        decl = m.get('animation', {}).get('frames')
        n = len(decl) if decl else fr
        if fr > 1 and n != fr:
            continue
        if fr == 1 and decl and len(decl) > 1:
            continue
        return c
    if fr > 1:
        return json.dumps({'animation': {'frametime': 1, 'interpolate': False,
                                         'frames': list(range(fr))}}).encode()
    return None


def jar_index():
    jar = {}
    for j in sorted(os.listdir(MODS)):
        if not j.endswith('.jar'):
            continue
        fp = os.path.join(MODS, j)
        try:
            z = zipfile.ZipFile(fp)
        except Exception:
            continue
        for n in z.namelist():
            if n.endswith('.png') or n.endswith('.mcmeta'):
                jar.setdefault(n, z)
    return jar


def main(go=False):
    srcs = [Src(n) for n in json.loads(re.search(
        r'resourcePacks:(\[.*?\])',
        open(os.path.join(ROOT, 'options.txt'), 'rb').read().decode('utf-8', 'replace')
    ).group(1))]
    srcs = [s for s in srcs if s.dir or s.zip]
    # Never treat a previous restore output as an input, or the second run sees
    # the restored layer as intact and misses everything. Matched by name
    # because the output may have been copied into resourcepacks/ under any name.
    srcs = [s for s in srcs if not SELF_RE.search(s.name)]
    print('load order: %s' % [s.name for s in srcs])
    jar = jar_index()

    base = base_textures()
    plan = []
    cls_counter = collections.Counter()

    for rel, bb in sorted(base.items()):
        bw, bh, bpx = pnglib.decode(bb)
        if bpx is None:
            continue
        bop = op_ratio(bw, bh, bpx)
        bf = frames(bw, bh)

        top_i = None
        for i, s in enumerate(srcs):
            if s.has(rel):
                top_i = i
        if top_i is None:
            continue
        ow, oh, opx = pnglib.decode(srcs[top_i].read(rel))
        if opx is None:
            continue
        oop = op_ratio(ow, oh, opx)
        of = frames(ow, oh)

        cls = None
        if oop < 0.02 and bop >= 0.01:
            cls = 'erase'
        elif bf > 1 and of <= 1 and bop >= 0.02:
            cls = 'freeze'
        elif bf == 1 and of > 1 and not srcs[top_i].has(rel + '.mcmeta'):
            cls = 'aspect'
        elif bf == 1 and of == 1 and abs((ow / bw) - (oh / bh)) > 0.06:
            cls = 'aspect'
        elif oop < bop * 0.55 and bop >= 0.10 and LIGHT_RE.search(rel.rsplit('/', 1)[-1][:-4]):
            cls = 'light'
        if not cls:
            continue

        # Walk down to the first intact copy that matches the original shape.
        pick = None
        for j in range(top_i - 1, -1, -1):
            if not srcs[j].has(rel):
                continue
            w2, h2, px2 = pnglib.decode(srcs[j].read(rel))
            if px2 is None:
                continue
            op2 = op_ratio(w2, h2, px2)
            f2 = frames(w2, h2)
            if op2 <= 0.015 and bop >= 0.01:
                continue
            if bf == 1 and f2 != 1:
                continue
            if bf > 1 and f2 != bf:
                continue
            pick = (srcs[j], w2, h2)
            break
        src_tag = pick[0].name if pick else 'mod-jar'
        plan.append(dict(rel=rel, cls=cls, top=srcs[top_i].name, base=f'{bw}x{bh}',
                         over=f'{ow}x{oh}', bop=round(bop, 3), oop=round(oop, 3),
                         bf=bf, of=of, src=src_tag,
                         dims=(f'{pick[1]}x{pick[2]}' if pick else f'{bw}x{bh}')))
        cls_counter[cls] += 1

    print('\nlayers to restore: %d' % len(plan))
    for k, v in cls_counter.most_common():
        print('  %-8s %4d' % (k, v))
    by_ns = collections.Counter(p['rel'].split('/')[1] for p in plan)
    print('  by namespace: %s' % dict(by_ns.most_common(12)))
    print('  restore sources: %s' % dict(collections.Counter(p['src'] for p in plan).most_common()))

    if not os.path.isdir(BUILD):
        os.makedirs(BUILD, exist_ok=True)
    with open(os.path.join(BUILD, 'restore-plan.md'), 'w', encoding='utf-8') as f:
        f.write('# Restore plan\n\n'
                '| class | namespace | sprite | override | restored | source |\n'
                '|---|---|---|---|---|---|\n')
        for p in sorted(plan, key=lambda x: (x['cls'], x['rel'])):
            ns = p['rel'].split('/')[1]
            short = p['rel'].split('textures/blocks/')[-1]
            f.write('| %s | %s | %s | %s (opaque %.2f) | %s (%.2f) | %s |\n' % (
                p['cls'], ns, short, p['over'], p['oop'], p['dims'], p['bop'], p['src']))

    if not go:
        print('\n[dry run] pass --go to write the pack')
        return plan

    n = 0
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as zo:
        zo.writestr('pack.mcmeta', json.dumps({
            'pack': {'pack_format': 1,
                     'description': '\u00a7bGTNH PBR\u00a7r \u00a77Restore\u00a7r'}
        }, ensure_ascii=False, indent=2))
        for p in plan:
            rel = p['rel']
            src_obj = next((s for s in srcs if s.name == p['src']), None)
            data = None
            if src_obj is not None and src_obj.has(rel):
                data = src_obj.read(rel)
            if data is None:
                z = jar.get(rel)
                data = z.read(rel) if z else None
            if data is None:
                continue
            zo.writestr(rel, data)
            n += 1
            _w, _h = struct.unpack('>II', data[16:24])
            fr = max(1, _h // _w) if _w and _h % _w == 0 else 1
            meta = pick_meta(rel, src_obj, fr, jar)
            if meta:
                zo.writestr(rel + '.mcmeta', meta)
                n += 1
            elif fr == 1 and any(s.has(rel + '.mcmeta') for s in srcs):
                # The pack above still declares an animation; a single frame
                # under a multi-frame declaration plays as a squeezed strip.
                zo.writestr(rel + '.mcmeta',
                            b'{"animation":{"frametime":1,"interpolate":false,"frames":[0]}}')
                n += 1
    print('\nwrote %s  %d files  %.1f MB'
          % (OUT, n, os.path.getsize(OUT) / 1048576))
    return plan


if __name__ == '__main__':
    main(go='--go' in sys.argv)
