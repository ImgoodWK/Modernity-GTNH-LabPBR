# -*- coding: utf-8 -*-
"""Wrap the three module zips as release packs and emit the combined ``Full`` pack.

Nothing is re-encoded here — only the package shell changes: ``pack.mcmeta``,
``pack.png`` and ``pbr-build.json`` are written, the PNG payload is copied
through byte for byte.

    build/Normals.zip    -> Modernity-GTNH-LabPBR-Normals-1.0.0.zip
    build/Metals.zip     -> Modernity-GTNH-LabPBR-Metals-1.0.0.zip
    build/Emissive.zip   -> Modernity-GTNH-LabPBR-Emissive-2.1.0.zip
    (all three stacked)  -> Modernity-GTNH-LabPBR-Full-1.0.0.zip

Usage
    python src/publish_packs.py [--go]
"""
import json
import math
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pnglib

ROOT = os.environ.get('GTNH_ROOT') or os.getcwd()  # run from the instance root
RP = os.path.join(ROOT, 'resourcepacks')
DIST = RP

BRAND = '\u00a7bModernity LabPBR\u00a7r '

PACKS = [
    ('Normals.zip', 'Modernity-GTNH-LabPBR-Normals-1.0.0.zip',
     '\u00a77Normals\u00a7r \u00a78v1.0.0\u00a7r', 'normals'),
    ('Metals.zip', 'Modernity-GTNH-LabPBR-Metals-1.0.0.zip',
     '\u00a77Metals\u00a7r \u00a78v1.0.0\u00a7r', 'metals'),
    ('Emissive.zip', 'Modernity-GTNH-LabPBR-Emissive-2.1.0.zip',
     '\u00a77Emissive\u00a7r \u00a78v2.1.0\u00a7r', 'emissive'),
]


# -------------------------------------------------------------------- icons
def _blank(w=64, h=64, rgb=(10, 12, 18)):
    buf = bytearray(w * h * 4)
    for i in range(w * h):
        buf[i * 4:i * 4 + 3] = bytes(rgb)
        buf[i * 4 + 3] = 255
    return buf


def _put(buf, w, x, y, r, g, b, a=255):
    if 0 <= x < w and 0 <= y < w:
        o = (y * w + x) * 4
        if a >= 255:
            buf[o], buf[o + 1], buf[o + 2], buf[o + 3] = r, g, b, 255
        else:
            ia = 255 - a
            buf[o] = (r * a + buf[o] * ia) // 255
            buf[o + 1] = (g * a + buf[o + 1] * ia) // 255
            buf[o + 2] = (b * a + buf[o + 2] * ia) // 255
            buf[o + 3] = 255


def icon_normals():
    """A sphere shaded with normal-vector encoding."""
    w = 64
    buf = _blank(w)
    cx = cy = 31.5
    for y in range(64):
        for x in range(64):
            nx = (x - cx) / 31.5
            ny = (y - cy) / 31.5
            r2 = nx * nx + ny * ny
            if r2 > 1.0:
                if x % 8 == 0 or y % 8 == 0:
                    _put(buf, w, x, y, 26, 34, 52)
                continue
            nz = math.sqrt(max(0.0, 1.0 - r2))
            r = int((nx * 0.5 + 0.5) * 255)
            g = int((ny * 0.5 + 0.5) * 255)
            b = int((nz * 0.5 + 0.5) * 255)
            # Darken the rim so it reads as a volume rather than a disc.
            edge = 1.0 - max(0.0, r2 - 0.72) * 1.6
            r, g, b = int(r * edge), int(g * edge), int(b * edge)
            _put(buf, w, x, y, r, g, b)
    return buf


BOLT = [
    '....##....',
    '...###....',
    '..###.....',
    '.####.....',
    '.####.##..',
    '####.####.',
    '####.###..',
    '...####...',
    '..####....',
    '.####.....',
    '.###......',
]


def icon_emissive():
    """A lightning bolt on black, bright core with a falling-off halo."""
    w = 64
    buf = _blank(w, rgb=(6, 6, 10))
    scale = 5
    ox, oy = 8, 4
    pts = []
    for y, row in enumerate(BOLT):
        for x, ch in enumerate(row):
            if ch == '#':
                pts.append((ox + x * scale, oy + y * scale))
    for (px, py) in pts:
        for dy in range(-scale * 2, scale * 2 + 1):
            for dx in range(-scale * 2, scale * 2 + 1):
                d = math.hypot(dx, dy) / (scale * 2.0)
                if d >= 1.0:
                    continue
                a = int(70 * (1.0 - d) ** 2)
                if a:
                    _put(buf, w, px + dx, py + dy, 120, 220, 160, a)
    for (px, py) in pts:
        for dy in range(scale):
            for dx in range(scale):
                _put(buf, w, px + dx, py + dy, 190, 255, 220)
    return buf


def icon_metals():
    """A brushed plate with one diagonal highlight band."""
    w = 64
    buf = _blank(w, rgb=(18, 20, 24))
    for y in range(64):
        for x in range(64):
            t = (x + y) / 126.0
            base = int(40 + 90 * t)
            _put(buf, w, x, y, base, int(base * 1.02), int(base * 1.08))
    for y in range(64):
        for x in range(64):
            d = abs((x - y) - 4)
            if d < 16:
                a = int(200 * max(0.0, 1.0 - d / 16.0) ** 2)
                _put(buf, w, x, y, 245, 248, 255, a)
    return buf


def icon_full():
    """Four quadrants: normals, metals, emissive, empty."""
    w = 64
    buf = _blank(w)
    n = icon_normals()
    m = icon_metals()
    e = icon_emissive()
    for y in range(64):
        for x in range(64):
            src = n if (x < 32 and y < 32) else m if (x >= 32 and y < 32) \
                else e if (x < 32) else None
            if src is None:
                _put(buf, w, x, y, 12, 14, 20)
            else:
                o = (y * w + x) * 4
                _put(buf, w, x, y, src[o], src[o + 1], src[o + 2])
    return buf


ICONS = {'normals': icon_normals, 'metals': icon_metals,
         'emissive': icon_emissive, 'full': icon_full}


def mcmeta(desc, version):
    return json.dumps({'pack': {'pack_format': 1, 'description': BRAND + desc}},
                      ensure_ascii=False, indent=2)


def build_meta(desc, version, counts, extra=None):
    """Machine-readable build metadata. Minecraft ignores it; humans can diff it."""
    d = {
        'name': 'Modernity LabPBR ' + desc.replace('\u00a77', '').replace('\u00a7r', '')
                                 .replace('\u00a78', '').strip(),
        'version': version,
        'pack_format': 1,
        'target': {'minecraft': '1.7.10', 'modpack': 'GTNH 2.8.x / 2.9.0'},
        'requires': ['Angelica (AtlasPBRLoader)', 'Complementary shaders, RP_SUPPORT=3'],
        'contains': counts,
    }
    if extra:
        d.update(extra)
    return json.dumps(d, ensure_ascii=False, indent=2)


# ------------------------------------------------------------------- merging
def _fit(px, sw, sh, w, h):
    """Nearest-neighbour resize, used only when the sizes disagree."""
    if (sw, sh) == (w, h):
        return px
    out = bytearray(w * h * 4)
    for y in range(h):
        sy = min(sh - 1, y * sh // h)
        for x in range(w):
            sx = min(sw - 1, x * sw // w)
            o = (y * w + x) * 4
            i = (sy * sw + sx) * 4
            out[o:o + 4] = px[i:i + 4]
    return out


def merge_full(old, out):
    """Stack the modules in priority order: Normals, then Metals, then Emissive.

    Later packs replace whole files rather than merging channels, so installing
    ``Full`` and installing the three modules separately produce the same
    result. The 412 files Metals and Emissive both claim are all indicator
    sprites: Metals classifies them as metal because they are bright, but a lamp
    should not have a metal reflection, and Emissive's matte version wins.
    """
    zn = zipfile.ZipFile(old['normals'])
    zm = zipfile.ZipFile(old['metals'])
    ze = zipfile.ZipFile(old['emissive'])

    order = []
    seen = {}
    for z in (zn, zm, ze):
        for n in z.namelist():
            # pack.png and pbr-build.json are rewritten below; carrying the
            # module copies over would put the same entry in the zip twice.
            if not n.endswith('.png') or n == 'pack.png':
                continue
            if n not in seen:
                order.append(n)
            seen[n] = z
    n_metal = sum(1 for n in order if seen[n] is zm)
    n_emis = sum(1 for n in order if seen[n] is ze)
    n_base = len(order) - n_metal - n_emis

    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zo:
        for n in sorted(order):
            zo.writestr(n, seen[n].read(n))
        zo.writestr('pack.mcmeta', mcmeta(
            '\u00a77Full\u00a7r \u00a78v1.0.0\u00a7r', '1.0.0'))
        zo.writestr('pack.png', pnglib.encode(64, 64, ICONS['full']()))
        zo.writestr('pbr-build.json', build_meta(
            '\u00a77Full\u00a7r', '1.0.0',
            {'normal': sum(1 for n in order if n.endswith('_n.png')),
             'specular': sum(1 for n in order if n.endswith('_s.png'))},
            {'from_normals': n_base, 'from_metals': n_metal, 'from_emissive': n_emis}))
    return n_base, n_metal, n_emis


def main(go=False):
    build = os.path.join(ROOT, 'build')
    olds = {}
    for src, dst, desc, key in PACKS:
        olds[key] = os.path.join(build, src)
        if not os.path.exists(olds[key]):
            print('missing %s — run the build steps first' % olds[key])
            return

    if not go:
        for src, dst, desc, key in PACKS:
            z = zipfile.ZipFile(olds[key])
            print('%-42s -> %-34s %6d entries' % (src, dst, len(z.namelist())))
        print('combined pack would be %s' % os.path.join(DIST, 'Modernity-GTNH-LabPBR-Full-1.0.0.zip'))
        return

    # 1. Module packs: payload untouched, only the shell is written.
    for src, dst, desc, key in PACKS:
        zin = zipfile.ZipFile(olds[key])
        png = [n for n in zin.namelist() if n.endswith('.png')]
        nn = len([n for n in png if n.endswith('_n.png')])
        ns = len([n for n in png if n.endswith('_s.png')])
        ver = dst.rsplit('-', 1)[-1][:-4]
        outp = os.path.join(DIST, dst)
        with zipfile.ZipFile(outp, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zo:
            zo.writestr('pack.mcmeta', mcmeta(desc, ver))
            zo.writestr('pack.png', pnglib.encode(64, 64, ICONS[key]()))
            zo.writestr('pbr-build.json', build_meta(desc, ver, {
                'normal': nn, 'specular': ns, 'files': len(zin.namelist())}))
            for n in zin.namelist():
                if n in ('pack.mcmeta', 'pack.png', 'pbr-build.json'):
                    continue
                zo.writestr(n, zin.read(n))
        print('wrote %s  %.1f MB' % (dst, os.path.getsize(outp) / 1048576))

    # 2. Combined pack.
    outp = os.path.join(DIST, 'Modernity-GTNH-LabPBR-Full-1.0.0.zip')
    m, mo, eo = merge_full(olds, outp)
    print('wrote Modernity-GTNH-LabPBR-Full-1.0.0.zip  %.1f MB  from Normals %d / Metals %d / Emissive %d'
          % (os.path.getsize(outp) / 1048576, m, mo, eo))


if __name__ == '__main__':
    main('--go' in sys.argv)
