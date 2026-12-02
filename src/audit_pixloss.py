# -*- coding: utf-8 -*-
"""Find albedo pixels that a resource pack erased or damaged.

For every block texture shipped in a mod jar, compare it against the
highest-priority pack that overrides it and flag:

    alpha_loss   opaque pixels in the original became transparent
    decode_fail  the override exists but will not decode

Useful for spotting a pack that replaced a glow layer with a blank image —
the sprite still loads, it just stops drawing.

Usage
    python src/audit_pixloss.py
    python src/audit_pixloss.py --ns minecraft,appliedenergistics2
    python src/audit_pixloss.py --out build/audit.json
"""
import os
import sys
import json
import zipfile
import glob
import re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pnglib

ROOT = os.environ.get('GTNH_ROOT') or os.getcwd()  # run from the instance root
MODS = os.path.join(ROOT, 'mods')
RPD = os.path.join(ROOT, 'resourcepacks')


def rp_order():
    txt = open(os.path.join(ROOT, 'options.txt'), 'rb').read().decode('utf-8', 'replace')
    m = re.search(r'resourcePacks:(\[.*?\])', txt)
    if not m:
        return []
    return json.loads(m.group(1))


class Pack:
    def __init__(self, name):
        p = os.path.join(RPD, name)
        self.name = name
        if os.path.isdir(p):
            self.kind = 'dir'
            self.path = p
        elif os.path.isfile(p) and name.endswith('.zip'):
            self.kind = 'zip'
            self.path = p
            self.z = zipfile.ZipFile(p)
        else:
            self.kind = None

    def get(self, rel):
        if self.kind == 'zip':
            try:
                return self.z.read(rel)
            except KeyError:
                return None
        if self.kind == 'dir':
            fp = os.path.join(self.path, rel)
            if os.path.isfile(fp):
                return open(fp, 'rb').read()
        return None

    def has(self, rel):
        if self.kind == 'zip':
            return rel in self._set
        if self.kind == 'dir':
            return os.path.isfile(os.path.join(self.path, rel))
        return False


def collect():
    packs = [Pack(n) for n in rp_order()]
    packs = [p for p in packs if p.kind]
    for p in packs:
        if p.kind == 'zip':
            p._set = set(p.z.namelist())
    return packs


def base_textures(ns_filter=None):
    """Return {rel: bytes} for every block albedo found in the mod jars."""
    jars = sorted(glob.glob(os.path.join(MODS, '*.jar')))
    vdir = os.path.join(MODS, '1.7.10')
    if os.path.isdir(vdir):
        jars += sorted(glob.glob(os.path.join(vdir, '*.jar')))
    out = {}
    for j in jars:
        try:
            z = zipfile.ZipFile(j)
        except Exception:
            continue
        for n in z.namelist():
            if not n.endswith('.png'):
                continue
            if '/textures/blocks/' not in n:
                continue
            if '_s.png' in n or '_n.png' in n:
                continue
            ns = n.split('/')[1] if n.startswith('assets/') else '?'
            if ns_filter and ns not in ns_filter:
                continue
            if n in out:
                continue
            try:
                out[n] = z.read(n)
            except Exception:
                pass
    return out


def opaque_ratio(w, h, rgba):
    if not rgba:
        return None
    tot = 0
    o = 0
    for i in range(3, len(rgba), 4):
        tot += 1
        if rgba[i] >= 128:
            o += 1
    return o / tot if tot else 0.0


def sample(w, h, rgba, W, H, x, y):
    sx = int(x * w / W)
    sy = int(y * h / H)
    o = (sy * w + sx) * 4
    return rgba[o:o + 4]


def main():
    ns_filter = None
    out_path = os.path.join(ROOT, 'build', 'audit-pixloss.json')
    for i, a in enumerate(sys.argv):
        if a == '--ns':
            ns_filter = set(sys.argv[i + 1].split(','))
        if a == '--out':
            out_path = sys.argv[i + 1]

    packs = collect()
    print('enabled packs:', [p.name for p in packs])
    base = base_textures(ns_filter)
    print('base block textures:', len(base))

    rows = []
    overridden = 0
    for rel, b in sorted(base.items()):
        bp = pnglib.decode(b)
        if bp[2] is None:
            continue
        bw, bh, brgba = bp
        best = None
        for p in packs:
            if p.has(rel):
                best = p
        if best is None:
            continue
        overridden += 1
        ob = best.get(rel)
        op = pnglib.decode(ob)
        if op[2] is None:
            rows.append(dict(rel=rel, pack=best.name, kind='decode_fail',
                             base=f'{bw}x{bh}', over='?'))
            continue
        ow, oh, orgba = op
        # Compare on the base grid so differing sizes do not matter.
        W, H = bw, bh
        b_op = 0
        o_op = 0
        lost = 0
        tot = 0
        for y in range(H):
            for x in range(W):
                bo = (y * bw + x) * 4 + 3
                ba = brgba[bo]
                oa = sample(ow, oh, orgba, W, H, x, y)[3]
                tot += 1
                if ba >= 128:
                    b_op += 1
                if oa >= 128:
                    o_op += 1
                if ba >= 128 and oa < 64:
                    lost += 1
        lost_ratio = lost / tot
        base_ratio = b_op / tot
        over_ratio = o_op / tot
        if lost_ratio >= 0.02 or (over_ratio < base_ratio - 0.05):
            rows.append(dict(rel=rel, pack=best.name, kind='alpha_loss',
                             base=f'{bw}x{bh}', over=f'{ow}x{oh}',
                             base_op=round(base_ratio, 3), over_op=round(over_ratio, 3),
                             lost=round(lost_ratio, 3)))

    print('overridden:', overridden, 'flagged:', len(rows))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    json.dump(rows, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for r in rows[:60]:
        print(r)


if __name__ == '__main__':
    main()
