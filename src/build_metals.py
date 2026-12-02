# -*- coding: utf-8 -*-
"""Build ``build/Metals.zip`` — force ``f0 = 1.0`` on GT metal casings.

Why ``G = 255``
    Complementary's ``ggx.glsl`` only multiplies the reflection by the texture's
    own colour when ``f0 == 1.0``. Anything below that is remapped through
    ``GetMetalCol(f0)``, a table of eight hard-coded tints — so a dyed casing
    would reflect the wrong hue. Setting G to 255 is the only way to keep it.

Source
    ``_s`` files are taken from ``build/Normals.zip``, which is already paired
    1:1 with each albedo, and only R/G/B are rewritten. Generating these at a
    fixed 64 px instead would make the map 2-4x larger than a 16 or 32 px
    albedo, and the loader would have to downsample it again.

Standard library only — no numpy, no Pillow.

Usage
    python src/build_metals.py [--go]
"""
import os
import re
import sys
import zipfile
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('GTNH_ROOT') or os.getcwd()  # run from the instance root
sys.path.insert(0, HERE)
import pnglib

RP = os.path.join(ROOT, 'resourcepacks')
BUILD = os.path.join(ROOT, 'build')
SRC = os.path.join(BUILD, 'Normals.zip')
OUT = os.path.join(BUILD, 'Metals.zip')

# Albedo sources, lowest priority first — later entries win.
ALBEDO_PACKS = [
    '1UU-Tex-2.9x',
    'Modernity-2.9.x-2026-10-26.zip',
    'Modernity-GTNH-Dark-UI-2026-11-02.zip',
    'AE2-Dark-Mode.v.1.24.zip',
    'Modernity-32x-S2X-v2.zip',
    'Modernity32x-Restore-v1.zip',
]

NONMETAL = re.compile(
    r"ORE|DUST|CRUSHED|PURIFIED|CENTRIFUG|IMPURE|CONCRETE|GRANITE|BRICK|"
    r"WOOD|PLANK|LOG|LEAVES|LEAF|SAPLING|WOOL|CARPET|CLOTH|DIRT|SAND|GRAVEL|"
    r"CLAY|GLASS|ICE|SNOW|LAMP|GEM|DIAMOND|EMERALD|LAPIS|REDSTONE|COAL|"
    r"CRYSTAL|SEED|PLANT|FLOWER|CROP|FOOD|MEAT|PAPER|BOOK|SHELF|TNT|SPONGE|"
    r"PUMPKIN|MELON|CACTUS|MUSHROOM|VINE|LILY|REED|HAY|NETHERRACK|SOUL|"
    r"END_STONE|PRISMARINE|QUARTZ|BONE|SLIME|HONEY|GLOW|COIL|ICON|FLUID|"
    r"EFFECT|ERROR", re.I)

METAL_NAME = re.compile(
    r"CASING|HULL|MACHINE|_PREIN|PIPE|WIRE|CABLE|GEAR|ROTOR|FRAME|FOIL|PLATE|"
    r"INGOT|NUGGET|SCREW|BOLT|STICK|RING|SPRING|ANVIL|RAIL|HOPPER|CAULDRON|"
    r"METAL|STEEL|BRONZE|BRASS|TITANIUM|TUNGSTEN|ALUMIN|COPPER|GOLD|SILVER|"
    r"PLATINUM|IRIDIUM|NAQUA|ADAMANT|NEUTRON|INCONEL|MAGNALIUM|DAMASCUS|ZINC|"
    r"NICKEL|OSMIUM|THORIUM|URANIUM|PLUTONIUM|AMERICIUM|GALLIUM|CHROME|COBALT|"
    r"MANGANESE|MOLYBDENUM|NIOBIUM|PALLADIUM|RHODIUM|RUTHENIUM|TANTALUM|"
    r"VANADIUM|YTTRIUM|ZIRCONIUM|HAFNIUM|BLOCK_[A-Z0-9]", re.I)

F0_METAL = 255
R_LO, R_HI = 118, 172
COV_MIN, SAT_MAX, LUM_MIN = 0.10, 0.90, 20


def albedo_index():
    """Map every albedo path to the pack that wins, plus open zip handles."""
    vis = {}
    zips = {}
    for name in ALBEDO_PACKS:
        p = os.path.join(RP, name)
        if not os.path.exists(p):
            continue
        if os.path.isdir(p):
            for r, _d, fs in os.walk(p):
                for f in fs:
                    rel = os.path.relpath(os.path.join(r, f), p).replace('\\', '/')
                    vis[rel] = (p, 'dir')
        else:
            z = zipfile.ZipFile(p)
            zips[p] = z
            for n in z.namelist():
                if not n.endswith('/'):
                    vis[n] = (p, 'zip')
    return vis, zips


def load_albedo(rel, vis, zips):
    hit = vis.get(rel)
    if not hit:
        return None
    p, kind = hit
    if kind == 'zip':
        z = zips[p]
        return z.read(rel) if rel in z.namelist() else None
    fp = os.path.join(p, rel.replace('/', os.sep))
    if os.path.isfile(fp):
        with open(fp, 'rb') as f:
            return f.read()
    return None


def stats(px):
    """Opaque fraction, mean luminance, mean saturation."""
    n = len(px) // 4
    cov = 0
    sl = ss = 0.0
    for i in range(n):
        o = i * 4
        if px[o + 3] <= 200:
            continue
        cov += 1
        r, g, b = px[o], px[o + 1], px[o + 2]
        mx, mn = max(r, g, b), min(r, g, b)
        sl += (0.2126 * r + 0.7152 * g + 0.0722 * b)
        ss += (mx - mn) / mx if mx else 0.0
    if cov < 10:
        return None
    return cov / n, sl / cov, ss / cov


def is_metal(rel, px):
    base = rel.rsplit('/', 1)[-1]
    if NONMETAL.search(base):
        return False
    is_gt = '/gregtech/textures/blocks/' in rel or '/blocks/iconsets/' in rel
    if is_gt:
        # GT casing names (block3, FUSIONI_3, pipeTiny) carry no meaning, so
        # classify by content: opaque, low saturation, not near-black.
        if px is None:
            return True
        st = stats(px)
        if st is None:
            return False
        cov, lum, sat = st
        return cov > COV_MIN and sat < SAT_MAX and lum > LUM_MIN
    return bool(METAL_NAME.search(base))


def median_r(px):
    h = [0] * 256
    n = 0
    for i in range(0, len(px), 4):
        if px[i + 3] >= 48:
            h[px[i]] += 1
            n += 1
    if not n:
        return 128
    acc = 0
    for v in range(256):
        acc += h[v]
        if acc * 2 >= n:
            return v
    return 128


def main(go=False):
    vis, zips = albedo_index()
    z = zipfile.ZipFile(SRC)
    todo = [n for n in z.namelist() if n.endswith('_s.png')]
    print('_s candidates: %d' % len(todo))

    out = {}
    n_metal = 0
    n_nosize = 0
    for name in todo:
        rel = name[:-len('_s.png')] + '.png'
        ab = load_albedo(rel, vis, zips)
        apx = None
        aw = ah = 0
        if ab:
            try:
                aw, ah, apx = pnglib.decode(ab)
            except Exception:
                apx = None
        if not is_metal(rel, apx):
            continue
        try:
            w, h, sp = pnglib.decode(z.read(name))
        except Exception:
            continue
        if sp is None:
            continue
        if apx is not None and (aw, ah) != (w, h):
            # Size disagreement means the pair is off; keep the Normals map.
            n_nosize += 1
            continue

        L = 128.0
        if apx is not None:
            acc = wsum = 0.0
            for i in range(w * h):
                o = i * 4
                a = apx[o + 3] / 255.0
                acc += (0.2126 * apx[o] + 0.7152 * apx[o + 1] + 0.0722 * apx[o + 2]) * a
                wsum += a
            if wsum > 1:
                L = acc / wsum

        # Brighter albedo reads as a more polished surface.
        p = min(1.0, max(0.0, (L - 30.0) / 150.0))
        target = int(round(R_LO + (R_HI - R_LO) * p))
        med = median_r(sp)
        buf = bytearray(sp)
        for i in range(w * h):
            o = i * 4
            buf[o] = min(255, max(0, sp[o] - med + target))
            buf[o + 1] = F0_METAL
            buf[o + 2] = 0
        out[name] = pnglib.encode(w, h, buf)
        n_metal += 1

    print('classified metal: %d  (skipped on size mismatch: %d)' % (n_metal, n_nosize))
    if not go:
        return
    if not os.path.isdir(BUILD):
        os.makedirs(BUILD, exist_ok=True)
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zo:
        for k in sorted(out):
            zo.writestr(k, out[k])
    print('wrote %s  %.1f MB' % (os.path.basename(OUT), os.path.getsize(OUT) / 1048576))


if __name__ == '__main__':
    main('--go' in sys.argv)
