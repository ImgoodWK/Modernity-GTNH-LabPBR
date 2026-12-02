# -*- coding: utf-8 -*-
"""Build ``build/Emissive.zip`` — specular maps whose alpha channel drives emission.

Why this needs a dedicated pass
    Most GT hatches do not ship a ``_GLOW`` sprite. A hatch face is four
    independent sprites drawn in a single render pass — see
    ``javap MTEHatchInput#getTexturesActive``:

        [ base, OVERLAY_PIPE_IN, OVERLAY_PIPE_COLORS[n], FLUID_IN_SIGN ]

    None of the four ends in ``_GLOW``, so anything that only scans for
    ``_GLOW`` / ``_Bright`` misses every hatch, bus, maintenance hatch and
    muffler. Because those overlays are drawn in the normal lighting pass, they
    simply darken with the room. Emission has to be written onto the overlay's
    own ``_s`` file, never onto the base casing: the base already has the light
    drawn on top at full brightness, so adding emission there makes the dark
    casing glow and double-exposes wherever the two overlap.

Shader contract (Complementary, ``RP_SUPPORT = 3``)
    ``materialEmissive = A < 255 ? pow(A / 255, 2.5 + 2 * A / 255) : 0``

    The stored alpha is therefore the *inverse* of that curve, capped at 254.
    ``A = 255`` disables emission outright.

Usage
    python src/build_emissive.py             # dry run, counts only
    python src/build_emissive.py --go        # write the pack
    python src/build_emissive.py --preview   # also dump a contact sheet

Requires ``build/Normals.zip`` (and optionally ``build/Metals.zip``) to inherit
existing R/G channels for the sprites it rewrites.
"""
import json
import os
import re
import sys
import zipfile
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pnglib

ROOT = os.environ.get('GTNH_ROOT') or os.getcwd()  # run from the instance root
RP = os.path.join(ROOT, 'resourcepacks')
OUT = os.path.join(ROOT, 'build', 'Emissive.zip')

# Albedo sources, lowest priority first — later entries win.
ALBEDO_PACKS = [
    '1UU-Tex-2.9x',
    'Modernity-2.9.x-2026-10-26.zip',
    'Modernity-GTNH-Dark-UI-2026-11-02.zip',
    'AE2-Dark-Mode.v.1.24.zip',
    'Modernity-32x-S2X-v2.zip',
    'Modernity32x-Restore-v1.zip',
]
METALFIX = os.path.join(ROOT, 'build', 'Metals.zip')
PAIRED = os.path.join(ROOT, 'build', 'Normals.zip')

# Namespaces where the content heuristic may be used at all.
NS_CONTENT = {
    'gregtech', 'miscutils', 'sciencenotleisure', 'tectech',
    'appliedenergistics2', 'proghatches', 'ggfab', 'cropsnh',
    'bartworks', 'goodgenerator',
}

# --------------------------------------------------------------- K1 glow sprites
MASK_RE = re.compile(r'(_GLOW|_Glow|Glow|_Bright|Bright|Lights?|Light)$')

# ------------------------------------------------------- K5 functional overlays
# (regex, gain, tag)
OVERLAY_FAMILIES = [
    (re.compile(r'^(?:FLUID|ITEM)_(?:IN|OUT|VOID)_SIGN$|^FLUID_STEAM_IN_SIGN$'), 1.00, 'sign'),
    (re.compile(r'^OVERLAY_ENERGY_(?:ON|OFF)_WIRELESS'), 1.00, 'wireless'),
    (re.compile(r'^OVERLAY_PIPE_COLORS?(?:_|$)'), 0.95, 'pipe-color'),
    (re.compile(r'^OVERLAY_ENERGY_(?:IN|OUT)'), 0.92, 'energy'),
    (re.compile(r'^OVERLAY_ENERGY(?:DETECTOR|_MONITOR)|^OVERLAY_ENERGY_TRANSFER_NODE'), 0.88, 'energy-mon'),
    (re.compile(r'^OVERLAY_ME_'), 0.90, 'me'),
    (re.compile(r'^OVERLAY_PIPE_(?:IN|OUT)$|^OVERLAY_PIPE$'), 0.85, 'pipe'),
    (re.compile(r'^OVERLAY_PIPELINE_(?:FLUID|ITEM)'), 0.82, 'pipeline'),
    (re.compile(r'^OVERLAY_INPUT_HATCH'), 0.82, 'hatch-2x2'),
    (re.compile(r'^OVERLAY_(?:HATCH|VACUUM_|DUAL_HATCH|FRONT_ITEMVAULTPORTHATCH)'), 0.82, 'hatch'),
    (re.compile(r'^OVERLAY_(?:PARALLEL_CONTROLLER|ADVANCED_WIRELESS_CONTROLLER)'), 0.85, 'ctrl'),
    (re.compile(r'^OVERLAY_(?:ACTIVITYDETECTOR|FLUIDDETECTOR|ENERGYDETECTOR)'), 0.85, 'detector'),
    (re.compile(r'^OVERLAY_DATA_ORB|^OVERLAY_CATALYSTS|^OVERLAY_MILLING_BALL_BUS'
                r'|^OVERLAY_OVERFLOW_VALVE|^OVERLAY_CLOSET|^OVERLAY_DRAIN'), 0.72, 'func'),
    (re.compile(r'^AUTOMATION_|^OVERLAY_AUTOMATION'), 0.70, 'automation'),
    (re.compile(r'^OVERLAY_MUFFLER'), 0.72, 'muffler'),
    (re.compile(r'^OVERLAY_(?:FULL)?AUTOMAINTENANCE|^OVERLAY_MAGICALMAINTENANCE'
                r'|^OVERLAY_MAINTENANCE'), 0.62, 'maint'),
]

# Luminance a neutral grey plate needs before it counts as a lamp (default 0.55).
# A muffler is a grey iron casting whose brightest pixel is only 0.60, so the
# whole disc stays dark at the default — 0.30 lights the vent slits.
GRAY_FLOOR = {'muffler': 0.30, 'maint': 0.50}

PANEL_RE = re.compile(
    r"(OVERLAY|controller|CONTROLLER|Controller|screen|Screen|monitor|Monitor"
    r"|terminal|Terminal|display|Display|HINT|_PC|_COMPUTER|_DATA)", re.I)
SOLID_RE = [
    re.compile(r"/meta_block_glow/"),
    re.compile(r"tectech/textures/blocks/blockQuantumStuff\.png$"),
]
CONTENT_LIMIT_BY_NS = {
    'appliedenergistics2': 0.55, 'proghatches': 0.40, 'sciencenotleisure': 0.25,
    'miscutils': 0.55, 'tectech': 0.85,
}
CONTENT_LIMIT_DEFAULT = 0.60
CONTENT_MIN = 0.004
DIFF_MAX = 0.80
CONTENT_DENY_RE = re.compile(
    r"(MECable|MEDense|MECovered|MEGlass|MEPart|Material_|Item_|BlockCraftingStorage"
    r"|BlockInterface|BlockDrive|BlockChest|BlockEnergy|BlockWireless|BlockCell"
    r"|Quartz|ItemPart)", re.I)

# Below this lit fraction the result is indistinguishable from noise — drop it.
MIN_LIT = 0.006


# ------------------------------------------------------------------- indexing
def build_index():
    vis = {}
    zips = {}
    for name in ALBEDO_PACKS:
        p = os.path.join(RP, name)
        if not os.path.exists(p):
            print('  [skip] missing %s' % name)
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


def make_loader(vis, zips):
    cache = {}

    def load(rel):
        if rel in cache:
            return cache[rel]
        hit = vis.get(rel)
        if hit is None:
            return None
        p, kind = hit
        b = (open(os.path.join(p, rel.replace('/', os.sep)), 'rb').read()
             if kind == 'dir' else zips[p].read(rel))
        cache[rel] = b
        return b

    return load


def dec(load, rel):
    b = load(rel)
    if b is None:
        return None
    try:
        w, h, px = pnglib.decode(b)
    except Exception:
        return None
    return (w, h, px) if px else None


# ---------------------------------------------------------------------- gamma
def _inv_table():
    """Invert pow(a, 2.5 + 2a) per 8-bit level; 255 maps to 254 (255 = off)."""
    inv = []
    for g in range(256):
        if g == 0:
            inv.append(0)
            continue
        if g == 255:
            inv.append(254)
            continue
        t = g / 255.0
        lo, hi = 0.0, 1.0
        for _ in range(24):
            mid = (lo + hi) * 0.5
            if mid ** (2.5 + 2.0 * mid) < t:
                lo = mid
            else:
                hi = mid
        inv.append(min(254, max(1, int(round((lo + hi) * 0.5 * 255)))))
    return inv


INV = _inv_table()


def resample_rg(sw, sh, spx, dw, dh):
    """Box-resample RGB to (dw, dh); alpha is forced opaque."""
    out = bytearray(dw * dh * 4)
    if sw == dw and sh == dh:
        for i in range(0, len(out), 4):
            out[i:i + 3] = spx[i:i + 3]
            out[i + 3] = 255
        return out
    for y in range(dh):
        y0 = y * sh // dh
        y1 = max(y0 + 1, (y + 1) * sh // dh)
        for x in range(dw):
            x0 = x * sw // dw
            x1 = max(x0 + 1, (x + 1) * sw // dw)
            r = g = b = n = 0
            for yy in range(y0, y1):
                base = yy * sw * 4
                for xx in range(x0, x1):
                    o = base + xx * 4
                    r += spx[o]
                    g += spx[o + 1]
                    b += spx[o + 2]
                    n += 1
            o = (y * dw + x) * 4
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
            out[o + 3] = 255
    return out


# --------------------------------------------------------------------- masks
def mask_from_alpha(w, px):
    return [px[i] / 255.0 for i in range(3, len(px), 4)]


def _close(mask, w, r=1):
    """Dilate then erode: bridges 1-2 px seams so one light face stays one region."""
    def dil(m):
        o = [False] * (w * w)
        for y in range(w):
            for x in range(w):
                if not m[y * w + x]:
                    continue
                for dy in range(-r, r + 1):
                    yy = y + dy
                    if yy < 0 or yy >= w:
                        continue
                    for dx in range(-r, r + 1):
                        xx = x + dx
                        if 0 <= xx < w:
                            o[yy * w + xx] = True
        return o

    def ero(m):
        o = [True] * (w * w)
        for y in range(w):
            for x in range(w):
                ok = True
                for dy in range(-r, r + 1):
                    yy = y + dy
                    if yy < 0 or yy >= w:
                        continue
                    for dx in range(-r, r + 1):
                        xx = x + dx
                        if 0 <= xx < w and not m[yy * w + xx]:
                            ok = False
                            break
                    if not ok:
                        break
                o[y * w + x] = ok
        return o

    return ero(dil(mask))


def _fill_holes(f, w, px, min_area=0):
    """Light up dark blobs that the lit region completely encloses.

    Any per-pixel decision leaves dark specks wherever a light face has
    engraved detail, a colour seam or a shaded edge. In game that reads as a
    black blot in the middle of a lit panel — the wrench icon on a maintenance
    hatch, the gap inside the lightning bolt on a wireless energy hatch.

    Only blobs that are enclosed *and* not connected to the sprite border are
    filled, and only up to an area cap:

        area <= max(24, 0.45 * lit)
        area <= 0.25 * opaque

    The cap is what keeps real openings dark: ME crafting screens, pipe hatch
    mouths and the bore of an energy hatch are far larger than the cap.
    """
    n = w * w
    lit = [f[i] > 0.02 for i in range(n)]
    n_lit = sum(lit)
    if n_lit == 0:
        return f
    n_op = sum(1 for i in range(n) if px[i * 4 + 3] >= 48)
    cap = min(max(24, int(n_lit * 0.45)), max(24, int(n_op * 0.25)))

    # Flood from the border through unlit pixels: everything reached is outside.
    out = [False] * n
    stack = []
    for x in range(w):
        for i in (x, (w - 1) * w + x):
            if not lit[i] and not out[i]:
                out[i] = True
                stack.append(i)
    for y in range(w):
        for i in (y * w, y * w + w - 1):
            if not lit[i] and not out[i]:
                out[i] = True
                stack.append(i)
    while stack:
        i = stack.pop()
        x, y = i % w, i // w
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            xx, yy = x + dx, y + dy
            if 0 <= xx < w and 0 <= yy < w:
                j = yy * w + xx
                if not lit[j] and not out[j]:
                    out[j] = True
                    stack.append(j)

    seen = [False] * n
    for i in range(n):
        if lit[i] or out[i] or seen[i]:
            continue
        comp = [i]
        seen[i] = True
        q = [i]
        while q:
            k = q.pop()
            x, y = k % w, k // w
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and 0 <= yy < w:
                    j = yy * w + xx
                    if not lit[j] and not out[j] and not seen[j]:
                        seen[j] = True
                        comp.append(j)
                        q.append(j)
        if len(comp) > cap or len(comp) < max(1, min_area):
            continue
        # Fill from the mean of the neighbouring lit pixels, diffusing inward so
        # the middle of a wide blob does not fall back to a single edge value.
        todo = [c for c in comp if px[c * 4 + 3] >= 48]
        if not todo:
            continue
        filled = {}
        for c in todo:
            acc = cnt = 0
            x0, y0 = c % w, c // w
            for dy in (-1, 0, 1):
                yy = y0 + dy
                if yy < 0 or yy >= w:
                    continue
                for dx in (-1, 0, 1):
                    xx = x0 + dx
                    if 0 <= xx < w:
                        j = yy * w + xx
                        if lit[j] or j in filled:
                            v = filled[j] if j in filled else f[j]
                            acc += v
                            cnt += 1
            if cnt:
                filled[c] = acc / cnt
        for c, v in filled.items():
            f[c] = v * min(1.0, px[c * 4 + 3] / 200.0)
            lit[c] = True
    return f


def overlay_field(w, px, gain, tag=None):
    """Classify light regions by colour bucket, one decision per bucket.

    A per-pixel threshold leaves holes: inside a single light face, shading
    variation, colour seams and anti-aliased edges all fall below the cutoff,
    which shows up in game as a speckled panel (``ENERGY_OUT_MULTI_64A`` is the
    worst case).

    Instead: quantise opaque pixels to 3 bits/channel, accumulate
    (area, mean luminance, mean saturation) per bucket, decide once for the
    whole bucket, then close 1-2 px seams. Transparent pixels never emit.
    """
    stat = {}
    for i in range(w * w):
        o = i * 4
        a = px[o + 3]
        if a < 48:
            continue
        r, g, b = px[o], px[o + 1], px[o + 2]
        k = (r >> 5 << 6) | (g >> 5 << 3) | (b >> 5)
        mx = max(r, g, b)
        mn = min(r, g, b)
        lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
        sat = (mx - mn) / mx if mx else 0.0
        e = stat.get(k)
        if e is None:
            stat[k] = [1, lum, sat]
        else:
            e[0] += 1
            e[1] += lum
            e[2] += sat
    if not stat:
        return [0.0] * (w * w)

    all_gray = max(e[2] / e[0] for e in stat.values()) < 0.12
    level = {}
    for k, (n, sl, ss) in stat.items():
        lum = sl / n
        sat = ss / n
        if n < 2:                          # one pixel = anti-aliasing or noise
            level[k] = 0.0
            continue
        if sat < 0.12:
            # Neutral grey in a coloured sprite is the casing, not a lamp. It
            # only counts when the whole sprite is grey (a maintenance panel).
            if all_gray:
                hot = lum >= GRAY_FLOOR.get(tag, 0.55)
            else:
                hot = lum >= 0.80
        else:
            hot = lum >= 0.55 or (sat >= 0.28 and lum >= 0.06)
        level[k] = (min(1.0, gain * (0.28 + 0.72 * lum) * (0.86 + 0.14 * sat))
                    if hot else 0.0)

    f = [0.0] * (w * w)
    for i in range(w * w):
        o = i * 4
        a = px[o + 3]
        if a < 48:
            continue
        k = (px[o] >> 5 << 6) | (px[o + 1] >> 5 << 3) | (px[o + 2] >> 5)
        v = level.get(k, 0.0)
        if v > 0.0:
            f[i] = v * min(1.0, a / 200.0)

    # Close seams, then give the bridged pixels the mean of their lit neighbours.
    mask = [f[i] > 0.0 for i in range(w * w)]
    solid = _close(mask, w, 1)
    for i in range(w * w):
        if not solid[i] or mask[i]:
            continue
        if px[i * 4 + 3] < 48:
            continue
        acc = n = 0
        x0, y0 = i % w, i // w
        for dy in (-1, 0, 1):
            yy = y0 + dy
            if yy < 0 or yy >= w:
                continue
            for dx in (-1, 0, 1):
                xx = x0 + dx
                if 0 <= xx < w:
                    j = yy * w + xx
                    if mask[j]:
                        acc += f[j]
                        n += 1
        if n:
            f[i] = acc / n * min(1.0, px[i * 4 + 3] / 200.0)
    f = _fill_holes(f, w, px)
    return f


def content_mask(w, h, px):
    """Fallback for mod-added glow art with no naming convention."""
    hot = []
    n = 0
    for i in range(0, len(px), 4):
        if px[i + 3] < 8:
            continue
        n += 1
        r, g, b = px[i], px[i + 1], px[i + 2]
        mx = max(r, g, b)
        mn = min(r, g, b)
        sat = (mx - mn) / mx if mx else 0.0
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        if (sat >= 0.50 and lum >= 120) or (lum >= 210 and sat >= 0.10):
            hot.append((i // 4, max(0.35, min(1.0, 0.45 + (lum - 100) / 220.0 + sat * 0.35))))
    return hot, n


def diff_mask(w, px_a, px_b):
    """Pixels that got brighter between an idle frame and its ``_ACTIVE`` sibling."""
    out = []
    for i in range(0, len(px_a), 4):
        if px_a[i + 3] < 8:
            continue
        la = 0.2126 * px_a[i] + 0.7152 * px_a[i + 1] + 0.0722 * px_a[i + 2]
        lb = 0.2126 * px_b[i] + 0.7152 * px_b[i + 1] + 0.0722 * px_b[i + 2]
        d = la - lb
        if d > 12:
            out.append((i // 4, min(1.0, 0.35 + d / 110.0)))
    return out


# -------------------------------------------------------------------- driver
def main(go=False, preview=False):
    vis, zips = build_index()
    load = make_loader(vis, zips)

    def is_target(rel):
        if not rel.startswith('assets/') or not rel.endswith('.png'):
            return False
        b = rel.rsplit('/', 1)[-1]
        if b.endswith(('_n.png', '_s.png', '_ctm.png', '_CTM.png')):
            return False
        parts = rel.split('/')
        return len(parts) >= 5 and parts[2] == 'textures' and parts[3] == 'blocks'

    cands = sorted(k for k in vis if is_target(k))
    print('albedo candidates: %d' % len(cands))

    mfz = zipfile.ZipFile(METALFIX)
    prz = zipfile.ZipFile(PAIRED)
    mf_n = set(mfz.namelist())
    pr_n = set(prz.namelist())

    MASK_SUFFIX = ('_GLOW', '_Glow', '_Bright')
    VARIANT_SUFFIX = ('_Dark', '_Colored', '_Medium', '_SemiDark')

    stats = collections.Counter()
    rows = []
    work = []

    for rel in cands:
        stem = rel[:-4]
        base_name = rel.rsplit('/', 1)[-1][:-4]
        d = dec(load, rel)
        if d is None:
            stats['none'] += 1
            continue
        w, h, px = d
        if not w:
            stats['none'] += 1
            continue
        ns = rel.split('/')[1]
        field = None
        kind = None

        # ---- K1: a dedicated glow sprite ----
        if MASK_RE.search(base_name):
            f = mask_from_alpha(w, px[:w * w * 4])
            if max(f) > 0.02:
                field, kind = f, 'mask'
                stats['mask'] += 1

        # ---- K5: a functional overlay ----
        if field is None:
            for rx, gain, tag in OVERLAY_FAMILIES:
                if rx.search(base_name):
                    f = overlay_field(w, px[:w * w * 4], gain, tag)
                    lit = sum(1 for v in f if v > 0.02)
                    if lit / (w * w) < MIN_LIT:
                        stats['overlay-thin'] += 1
                        break
                    field, kind = f, 'overlay:' + tag
                    stats['overlay'] += 1
                    break

        if field is None:
            # If the sprite has its own glow layer, that layer owns the emission.
            if any((stem + s + '.png') in vis for s in MASK_SUFFIX):
                stats['covered'] += 1
                continue
            skip = False
            for suf in VARIANT_SUFFIX:
                if stem.endswith(suf) and (stem[:-len(suf)] + '_Bright.png') in vis:
                    skip = True
                    break
            if skip:
                stats['covered'] += 1
                continue

        # ---- K3: known-solid glow tile ----
        if field is None and any(r.search(rel) for r in SOLID_RE):
            field, kind = [1.0] * (w * w), 'solid'
            stats['solid'] += 1

        # ---- K2: idle vs _ACTIVE diff ----
        if field is None and ns in NS_CONTENT:
            bstem = None
            for suf in ('_ACTIVE', '_active', '_on', '_ON'):
                if stem.endswith(suf):
                    bstem = stem[:-len(suf)]
            if bstem and (bstem + '.png') in vis:
                bd = dec(load, bstem + '.png')
                if bd and bd[0] == w:
                    _bw, bh, bpx = bd
                    if bh == w:
                        rep = bytearray()
                        for _ in range(max(1, h // w)):
                            rep += bpx
                        bpx = rep
                        bh = w * max(1, h // w)
                    if bh >= h:
                        dm = diff_mask(w, px, bpx)
                        if dm:
                            field = [0.0] * (w * h)
                            for idx, s in dm:
                                if idx < len(field):
                                    field[idx] = s
                            kind = 'diff'
                            stats['diff'] += 1

        # ---- K4: content heuristic ----
        if (field is None and ns in NS_CONTENT and ns != 'gregtech'
                and '/materialicons/' not in rel
                and not CONTENT_DENY_RE.search(base_name)
                and (PANEL_RE.search(base_name) or ns in ('tectech', 'proghatches'))):
            hot, n_tot = content_mask(w, h, px)
            lim = CONTENT_LIMIT_BY_NS.get(ns, CONTENT_LIMIT_DEFAULT)
            if n_tot and CONTENT_MIN <= len(hot) / n_tot <= lim:
                field = [0.0] * (w * h)
                for idx, s in hot:
                    if idx < len(field):
                        field[idx] = s
                kind = 'content'
                stats['content'] += 1

        if field is None:
            stats['none'] += 1
            continue

        if kind == 'diff':
            first = field[:w * w]
            if sum(1 for v in first if v > 0.02) / max(1, w * w) > DIFF_MAX:
                # Almost the whole sprite lit up — that is a recolour, not a lamp.
                stats['diff'] -= 1
                stats['none'] += 1
                continue

        if len(field) > w * w:
            field = field[:w * w]
        lit = sum(1 for v in field if v > 0.02)
        if lit / (w * w) < MIN_LIT:
            stats['thin'] += 1
            continue
        rows.append((rel, kind, w, h, lit, lit * 100.0 / (w * w)))
        work.append((rel, w, field, kind))

    print('\nstats: %s' % dict(stats))
    print('_s to write: %d' % len(work))
    by = collections.Counter()
    for r in rows:
        by[(r[0].split('/')[1], r[1].split(':')[0])] += 1
    for k, v in sorted(by.items(), key=lambda x: -x[1])[:24]:
        print('  %-22s %-10s %5d' % (k[0], k[1], v))
    fam = collections.Counter(r[1] for r in rows if r[1].startswith('overlay'))
    print('\noverlay families: %s' % dict(fam.most_common()))

    if preview:
        make_preview(work, load)
    if not go:
        print('\n[dry run] pass --go to write the pack')
        return

    # Carry over anything a previous build covered that this run does not, so a
    # change in heuristic can never silently drop sprites. Sources, in order:
    # an explicit base pack in build/, then whatever release pack is installed.
    inherit = []
    base_pack = os.path.join(ROOT, 'build', 'Emissive-base.zip')
    if os.path.exists(base_pack):
        inherit.append(base_pack)
    if os.path.isdir(RP):
        for f in sorted(os.listdir(RP)):
            if f.startswith('GTNH-PBR-Emissive') and f.endswith('.zip'):
                inherit.append(os.path.join(RP, f))
    have = set(rel[:-4] + '_s.png' for rel, _w, _f, _k in work)
    extra = {}
    for p in inherit:
        with zipfile.ZipFile(p) as pz:
            for n in pz.namelist():
                if n.endswith('_s.png') and n not in have and n not in extra:
                    extra[n] = pz.read(n)
    print('carried over from %d previous pack(s): %d' % (len(inherit), len(extra)))

    n_ok = n_new = 0
    if not os.path.isdir(os.path.dirname(OUT)):
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as zo:
        zo.writestr('pack.mcmeta', json.dumps({'pack': {
            'pack_format': 1,
            'description': '\u00a7bGTNH PBR\u00a7r \u00a77Emissive\u00a7r'}},
            ensure_ascii=False, indent=2))
        for rel, w, field, kind in work:
            src = rel[:-4] + '_s.png'
            rg = None
            if kind in ('mask', 'solid') or kind.startswith('overlay'):
                rg = bytearray(b'\x00\x00\x00\xff' * (w * w))
            if rg is None and src in mf_n:
                w2, _h2, px2 = pnglib.decode(mfz.read(src))
                if px2 and w2:
                    rg = resample_rg(w2, w2, px2[:w2 * w2 * 4], w, w)
                    n_ok += 1
            if rg is None and src in pr_n:
                w2, _h2, px2 = pnglib.decode(prz.read(src))
                if px2 and w2:
                    rg = resample_rg(w2, w2, px2[:w2 * w2 * 4], w, w)
                    n_ok += 1
            if rg is None:
                rg = bytearray(b'\x00\x00\x00\xff' * (w * w))
                n_new += 1
            for i, v in enumerate(field):
                rg[i * 4 + 3] = 0 if v <= 0.02 else INV[min(255, int(round(v * 255)))]
            zo.writestr(src, pnglib.encode(w, w, rg))
        for n, data in sorted(extra.items()):
            zo.writestr(n, data)
    print('\nwrote %s  %d maps  %.2f MB' % (OUT, len(work), os.path.getsize(OUT) / 1048576))
    print('  R/G inherited: %d, new matte: %d' % (n_ok, n_new))


def make_preview(work, load):
    """Contact sheet: lit pixels boosted, dark pixels dimmed, 8x nearest."""
    pick = [w for w in work if w[3].startswith('overlay')][:24]
    pick += [w for w in work if w[3] == 'mask'][:12]
    if not pick:
        return
    Z = 8
    imgs = []
    for rel, w, field, kind in pick:
        d = dec(load, rel)
        if not d:
            continue
        ww, hh, px = d
        img = bytearray(ww * ww * 4)
        for i in range(ww * ww):
            v = field[i]
            o = i * 4
            if v > 0.02:
                img[o] = min(255, px[o] + int(255 * v * 0.55))
                img[o + 1] = min(255, px[o + 1] + int(255 * v * 0.55))
                img[o + 2] = min(255, px[o + 2] + int(255 * v * 0.55))
            else:
                img[o], img[o + 1], img[o + 2] = px[o] // 4, px[o + 1] // 4, px[o + 2] // 4
            img[o + 3] = 255
        imgs.append((rel.rsplit('/', 1)[-1], pnglib.scale_nn(ww, ww, img, Z), ww * Z))
    COLS = 8
    rows = (len(imgs) + COLS - 1) // COLS
    cw = max(i[2] for i in imgs) + 6
    W, H = COLS * cw, rows * (cw)
    canvas = bytearray(b'\x18\x18\x20\xff' * (W * H))
    for idx, (name, s, sw) in enumerate(imgs):
        cx = (idx % COLS) * cw + 3
        cy = (idx // COLS) * cw + 3
        for y in range(min(sw, cw - 6)):
            o = ((cy + y) * W + cx) * 4
            canvas[o:o + min(sw, cw - 6) * 4] = s[y * sw * 4:y * sw * 4 + min(sw, cw - 6) * 4]
    out = os.path.join(ROOT, 'build', 'emissive-preview.png')
    open(out, 'wb').write(pnglib.encode(W, H, canvas))
    print('\npreview %s  %dx%d' % (out, W, H))
    print('order: %s' % [i[0] for i in imgs])


if __name__ == '__main__':
    main(go='--go' in sys.argv, preview='--preview' in sys.argv)
