# -*- coding: utf-8 -*-
"""Render every emissive map into one offline HTML contact sheet.

No game required. The alpha channel of each ``_s`` *is* the emission the shader
will see, so the preview applies the same curve the shader does:

    e = pow(A / 255, 2.5 + 2 * A / 255)          # Complementary, RP_SUPPORT = 3

and composites it as ``albedo * ambient + albedo * e * 1.55 + albedo * halo * 0.34``,
where halo is a double box blur of ``e`` standing in for the bloom pass. Dark
ambient makes it obvious which pixels actually light up and how large the glow
spreads.

Output: ``build/preview.html`` (single file, images inlined as data URIs).

Usage
    python src/preview_glow.py                 # full set
    python src/preview_glow.py --limit 40      # first 40 only
    python src/preview_glow.py --px 128        # card width in pixels
"""
import base64
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pnglib

ROOT = os.environ.get('GTNH_ROOT') or os.getcwd()  # run from the instance root
RP = os.path.join(ROOT, 'resourcepacks')
EMIT = os.path.join(ROOT, 'build', 'Emissive.zip')
OUT_HTML = os.path.join(ROOT, 'build', 'preview.html')

ALBEDO_PACKS = [
    '1UU-Tex-2.9x',
    'Modernity-2.9.x-2026-10-26.zip',
    'Modernity-GTNH-Dark-UI-2026-11-02.zip',
    'AE2-Dark-Mode.v.1.24.zip',
    'Modernity-32x-S2X-v2.zip',
    'Modernity32x-Restore-v1.zip',
]


# ------------------------------------------------------------------- indexing
def build_index():
    vis, zips = {}, {}
    for name in ALBEDO_PACKS:
        p = os.path.join(RP, name)
        if not os.path.exists(p):
            continue
        if os.path.isdir(p):
            for r, _d, fs in os.walk(p):
                for f in fs:
                    rel = os.path.relpath(os.path.join(r, f), p).replace('\\', '/')
                    vis[rel] = name
        else:
            z = zipfile.ZipFile(p)
            zips[name] = z
            for m in z.namelist():
                vis[m] = name
    return vis, zips


def make_loader(vis, zips):
    cache = {}

    def load(rel):
        if rel in cache:
            return cache[rel]
        name = vis.get(rel)
        data = None
        if name:
            p = os.path.join(RP, name)
            if name in zips:
                data = zips[name].read(rel)
            else:
                fp = os.path.join(p, rel.replace('/', os.sep))
                if os.path.isfile(fp):
                    data = open(fp, 'rb').read()
        cache[rel] = data
        return data

    return load


# ---------------------------------------------------------------- back plate
def make_plate(w, h):
    """Neutral casing plate, so a transparent overlay reads as a machine face."""
    px = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            v = 0.150 + 0.030 * (y / max(1, h - 1))
            if x % 4 == 0 or y % 4 == 0:
                v -= 0.020
            if x in (0, w - 1) or y in (0, h - 1):
                v = 0.095
            if (x % 8 in (2, 3)) and (y % 8 in (2, 3)):
                v += 0.045          # rivet
            c = int(max(0.0, min(1.0, v)) * 255)
            o = (y * w + x) * 4
            px[o] = c
            px[o + 1] = c
            px[o + 2] = int(c * 1.03)
            px[o + 3] = 255
    return px


# ---------------------------------------------------------------------- blur
def box_blur(src, w, h, r):
    if r < 1:
        return list(src)
    k = 2 * r + 1
    tmp = [0.0] * (w * h)
    for y in range(h):
        row = y * w
        acc = 0.0
        for x in range(-r, r + 1):
            acc += src[row + min(w - 1, max(0, x))]
        for x in range(w):
            tmp[row + x] = acc / k
            acc -= src[row + min(w - 1, max(0, x - r))]
            acc += src[row + min(w - 1, max(0, x + r + 1))]
    out = [0.0] * (w * h)
    for x in range(w):
        acc = 0.0
        for y in range(-r, r + 1):
            acc += tmp[min(h - 1, max(0, y)) * w + x]
        for y in range(h):
            out[y * w + x] = acc / k
            acc -= tmp[min(h - 1, max(0, y - r)) * w + x]
            acc += tmp[min(h - 1, max(0, y + r + 1)) * w + x]
    return out


# -------------------------------------------------------------------- render
def render(w, h, alb, field, z, night=True):
    """alb: RGBA bytes (w*h*4), field: 0..1 emission. Returns (W, H, RGBA bytes)."""
    if len(field) < w * w or len(alb) < w * w * 4:
        raise ValueError('field/alb too small for %dx%d' % (w, w))
    h = w                      # animated sprites: first frame only
    alb = alb[:w * w * 4]
    plate = make_plate(w, h)
    W, H = w * z, h * z

    comp = [0] * (w * h * 3)
    e_lo = [0.0] * (w * h)
    for i in range(w * h):
        o = i * 4
        a = alb[o + 3] / 255.0
        pr, pg, pb = plate[o], plate[o + 1], plate[o + 2]
        r, g, b = alb[o], alb[o + 1], alb[o + 2]
        comp[i * 3] = pr + (r - pr) * a
        comp[i * 3 + 1] = pg + (g - pg) * a
        comp[i * 3 + 2] = pb + (b - pb) * a
        f = field[i]
        # The stored alpha is pre-gamma; undo it to get real intensity.
        e_lo[i] = (f ** (2.5 + 2.0 * f)) if f > 0.004 else 0.0

    e_hi = [0.0] * (W * H)
    for y in range(h):
        for k in range(z):
            base = (y * z + k) * W
            src = y * w
            for x in range(w):
                v = e_lo[src + x]
                o = base + x * z
                for j in range(z):
                    e_hi[o + j] = v
    halo = box_blur(e_hi, W, H, max(2, int(z * 1.1)))
    halo = box_blur(halo, W, H, max(2, int(z * 1.6)))

    amb = 0.10 if night else 0.98
    emul = 1.55 if night else 0.0
    hmul = 0.34 if night else 0.0

    out = bytearray(W * H * 4)
    for y in range(h):
        for k in range(z):
            Y = y * z + k
            rowc = y * w
            for x in range(w):
                i = rowc + x
                cr, cg, cb = comp[i * 3], comp[i * 3 + 1], comp[i * 3 + 2]
                e = e_lo[i]
                hl = halo[Y * W + x * z]
                # A pure-black glow layer has no colour of its own; use white.
                gr, gg, gb = cr, cg, cb
                if max(cr, cg, cb) < 26:
                    gr = gg = gb = 235.0
                rr = min(255.0, cr * amb + gr * (e * emul + hl * hmul))
                rg = min(255.0, cg * amb + gg * (e * emul + hl * hmul))
                rb = min(255.0, cb * amb + gb * (e * emul + hl * hmul))
                o = (Y * W + x * z) * 4
                for j in range(z):
                    p = o + j * 4
                    out[p] = int(rr)
                    out[p + 1] = int(rg)
                    out[p + 2] = int(rb)
                    out[p + 3] = 255
    return W, H, out


def uri(w, h, rgba):
    return 'data:image/png;base64,' + base64.b64encode(
        pnglib.encode(w, h, rgba)).decode('ascii')


# ------------------------------------------------------------------ grouping
def group_of(rel):
    ns = rel.split('/')[1]
    b = rel.rsplit('/', 1)[-1][:-4].upper()
    if ns == 'gregtech':
        if '/basicmachines/' in rel:
            return 'gt-machine'
        if '/iconsets/' in rel or b.startswith(('OVERLAY', 'FLUID_', 'ITEM_')):
            if 'WIRELESS' in b:
                return 'gt-wireless'
            if 'ENERGY' in b:
                return 'gt-energy'
            if 'OVERLAY_ME_' in b:
                return 'gt-me'
            if 'MAINTENANCE' in b or 'MUFFLER' in b or 'AUTOMATION' in b:
                return 'gt-maint'
            if 'PIPE' in b or '_SIGN' in b or 'HATCH' in b or 'BUS' in b:
                return 'gt-pipe'
            return 'gt-other'
        return 'gt-casing'
    return {'appliedenergistics2': 'ae2', 'sciencenotleisure': 'gtnl',
            'miscutils': 'gtpp', 'tectech': 'tectech', 'proghatches': 'prog',
            'cropsnh': 'misc', 'ggfab': 'misc',
            'gtnhintergalactic': 'misc', 'matter-manipulator': 'misc',
            'floodlights': 'misc'}.get(ns, 'misc')


GROUPS = [
    ('gt-energy', 'GT energy / dynamo hatches'),
    ('gt-wireless', 'GT wireless energy hatches'),
    ('gt-pipe', 'GT pipes, input/output hatches and buses'),
    ('gt-me', 'GT ME hatches'),
    ('gt-maint', 'GT maintenance, muffler, automation'),
    ('gt-other', 'GT other functional faces'),
    ('gt-machine', 'GT single-block machines'),
    ('gt-casing', 'GT casings and controllers'),
    ('ae2', 'Applied Energistics 2'),
    ('gtnl', 'GTNL science-not-leisure'),
    ('gtpp', 'GT++ (miscutils)'),
    ('tectech', 'TecTech'),
    ('prog', 'Programmable hatches'),
    ('misc', 'Other mods'),
]


def main():
    limit = 0
    px = 128
    av = sys.argv[1:]
    for i, a in enumerate(av):
        if a == '--limit':
            limit = int(av[i + 1])
        elif a == '--px':
            px = int(av[i + 1])

    vis, zips = build_index()
    load = make_loader(vis, zips)
    ez = zipfile.ZipFile(EMIT)
    names = sorted(n for n in ez.namelist() if n.endswith('_s.png'))
    print('emissive maps: %d' % len(names))

    items = []
    miss = 0
    for rel_s in names:
        rel = rel_s[:-6] + '.png'
        b = load(rel)
        if b is None:
            miss += 1
            continue
        w, h, px0 = pnglib.decode(b)
        if px0 is None:
            miss += 1
            continue
        sw, sh, sp = pnglib.decode(ez.read(rel_s))
        if sp is None:
            miss += 1
            continue
        if h > w and h % w == 0:          # animation: first frame only
            h = w
            px0 = px0[:w * w * 4]
        field = [sp[i] / 255.0 for i in range(3, w * w * 4, 4)]
        lit = sum(1 for v in field if v > 0.02)
        hot = sum(1 for v in field if v > 0.30)
        if not lit:
            continue
        items.append((rel, w, h, px0, field, hot / (w * w)))

    print('renderable %d, skipped %d' % (len(items), miss))
    if limit:
        items = items[:limit]

    cards = []
    for i, (rel, w, h, alb, field, pct) in enumerate(items):
        z = max(1, int(round(px / w)))
        zw, zh, zimg = render(w, h, alb, field, z, night=False)
        nw, nh, nimg = render(w, h, alb, field, z, night=True)
        label = rel.split('textures/blocks/')[-1].rsplit('/', 1)[-1][:-4]
        g = group_of(rel)
        short = rel.split('textures/blocks/')[-1]
        cards.append({
            'g': g, 'name': label, 'rel': short, 'w': w, 'h': h,
            'pct': pct * 100, 'day': uri(zw, zh, zimg), 'night': uri(nw, nh, nimg),
        })
        if (i + 1) % 100 == 0:
            print('  %d / %d' % (i + 1, len(items)))

    # Hero row: pick by filename so a switched-off variant never gets chosen.
    hero_keys = [
        ('OVERLAY_ENERGY_ON_WIRELESS_UV', 'Wireless energy hatch, ON: tier block + light strip'),
        ('FLUID_IN_SIGN', 'Fluid input hatch: green in/out frame + blue indicator'),
        ('OVERLAY_ENERGY_IN_UV', 'UV energy hatch: input port and tier marking'),
        ('BlockMolecularAssemblerLights', 'AE2 molecular assembler light layer (was fully erased)'),
        ('basicmachines/assembler/OVERLAY_FRONT_GLOW', 'Single-block machine: front running light'),
        ('OVERLAY_MAINTENANCE', 'Maintenance hatch: tool icon panel'),
        ('controllerFaces/', 'Multiblock controller: face glow layer'),
        ('OVERLAY_ME_INPUT_HATCH', 'ME input hatch: status light'),
    ]
    hero = []
    for key, cap in hero_keys:
        cand = [c for c in cards if key in c['rel']]
        if not cand:
            continue
        cand.sort(key=lambda c: -c['pct'])
        hero.append((cand[0], cap))

    hero_html = []
    for best, cap in hero:
        rel_full = None
        for rel, w, h, alb, field, pct in items:
            if rel.split('textures/blocks/')[-1] == best['rel']:
                rel_full = (rel, w, h, alb, field)
                break
        if not rel_full:
            continue
        rel, w, h, alb, field = rel_full
        z = max(2, int(round(224 / w)))
        zw, zh, zimg = render(w, h, alb, field, z, night=False)
        nw, nh, nimg = render(w, h, alb, field, z, night=True)
        hero_html.append((cap, best, uri(zw, zh, zimg), uri(nw, nh, nimg)))

    build_html(cards, hero_html, px)
    print('wrote %s' % OUT_HTML)


def build_html(cards, hero, px):
    cnt = {}
    for c in cards:
        cnt[c['g']] = cnt.get(c['g'], 0) + 1
    chips = ['<button class="chip on" data-f="all">All <b>%d</b></button>' % len(cards)]
    for g, gn in GROUPS:
        if cnt.get(g):
            chips.append('<button class="chip" data-f="%s">%s <b>%d</b></button>'
                         % (g, gn, cnt[g]))
    chips = '\n'.join(chips)

    hero_cards = []
    for cap, best, d, n in hero:
        hero_cards.append(
            '<div class="hero"><div class="hp">'
            '<figure><img src="%s"><figcaption>albedo, lit</figcaption></figure>'
            '<figure><img src="%s"><figcaption>dark scene, emissive</figcaption></figure>'
            '</div><div class="hm"><b>%s</b><span>%s</span><code>%s</code></div></div>'
            % (d, n, cap, best['name'], best['rel']))

    body = []
    for g, gn in GROUPS:
        sub = [c for c in cards if c['g'] == g]
        if not sub:
            continue
        sub.sort(key=lambda c: -c['pct'])
        body.append('<h2 id="%s">%s<span class="n">%d</span></h2>' % (g, gn, len(sub)))
        body.append('<div class="grid">')
        for c in sub:
            body.append(
                '<div class="card" data-g="%s">'
                '<div class="pair">'
                '<figure><img loading="lazy" src="%s" alt=""><figcaption>albedo</figcaption></figure>'
                '<figure><img loading="lazy" src="%s" alt=""><figcaption>dark, emissive</figcaption></figure>'
                '</div>'
                '<div class="meta"><div class="nm">%s</div>'
                '<div class="sub"><span class="pct">lit %s</span>'
                '<span class="dim">%dx%d</span></div>'
                '<code>%s</code></div></div>'
                % (c['g'], c['day'], c['night'], c['name'],
                   ('%.1f%%' % c['pct']) if c['pct'] >= 0.1 else '<0.1%',
                   c['w'], c['h'], c['rel']))
        body.append('</div>')

    html = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>GTNH PBR &mdash; emissive preview</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#0b0d10;color:#dfe4ea;
 font:14px/1.55 -apple-system,"Segoe UI",sans-serif}
header{padding:34px 28px 10px;max-width:1400px;margin:0 auto}
h1{font-size:23px;margin:0 0 8px;letter-spacing:.3px}
.lead{color:#93a0ae;max-width:900px;font-size:13.5px}
.lead b{color:#ffd479}
.note{margin:14px 0 0;padding:10px 14px;background:#12161b;border-left:3px solid #ffb454;
 border-radius:4px;color:#a9b4c0;font-size:12.5px}
.heroes{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:18px;
 padding:22px 28px;max-width:1400px;margin:0 auto}
.hero{background:#101418;border:1px solid #1d232a;border-radius:10px;padding:14px}
.hp{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.hero figure{margin:0}
.hero img{width:100%%;image-rendering:pixelated;border-radius:6px;display:block;
 background:#000}
.hm{padding-top:10px;font-size:13px}
.hm b{display:block;color:#fff;font-size:14px;margin-bottom:2px}
.hm span{color:#8d99a6;font-size:12px;display:block;margin-bottom:4px}
.hm code,.card code{color:#5d6a78;font-size:10.5px;word-break:break-all;
 font-family:ui-monospace,Consolas,monospace}
.bar{position:sticky;top:0;z-index:9;background:rgba(11,13,16,.94);
 backdrop-filter:blur(8px);border-bottom:1px solid #1b2128;padding:11px 28px;
 display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.chip{background:#161b21;color:#95a1ae;border:1px solid #232b34;border-radius:999px;
 padding:5px 12px;font-size:12.5px;cursor:pointer;font-family:inherit}
.chip b{color:#ffe08a;font-weight:600}
.chip.on{background:#2a2113;border-color:#8a6a24;color:#ffd479}
h2{max-width:1400px;margin:34px auto 2px;padding:0 28px;font-size:16px;
 color:#f2f5f8;font-weight:600}
h2 .n{float:right;font-size:12px;color:#6f7b88;font-weight:400;padding-top:4px}
.grid{max-width:1400px;margin:0 auto;padding:12px 28px 30px;display:grid;
 grid-template-columns:repeat(auto-fill,minmax(268px,1fr));gap:12px}
.card{background:#0f1317;border:1px solid #1a2027;border-radius:9px;padding:9px;
 content-visibility:auto;contain-intrinsic-size:220px}
.card:hover{border-color:#2f3a45}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:6px}
figure{margin:0;position:relative}
img{width:100%%;image-rendering:pixelated;display:block;border-radius:5px;background:#05070a}
figcaption{position:absolute;left:4px;bottom:4px;font-size:9.5px;color:#cdd6e0;
 background:rgba(0,0,0,.62);padding:1px 5px;border-radius:3px;letter-spacing:.2px}
.meta{padding:8px 3px 0}
.nm{color:#eef2f6;font-size:12.8px;line-height:1.35;margin-bottom:3px}
.sub{display:flex;gap:8px;font-size:10.5px;margin-bottom:3px}
.pct{color:#ffc857}
.dim{color:#5f6b78}
.hide{display:none}
footer{max-width:1400px;margin:0 auto;padding:8px 28px 50px;color:#5f6b78;font-size:12px}
</style></head><body>
<header>
<h1>Emissive preview &middot; GTNH PBR</h1>
<p class="lead">Left is the albedo with the emissive term off; right is the same sprite under
<b>10%% ambient light</b> with emission applied at the real intensity. Nothing here is
guessed: each number comes from the alpha channel of the matching <code>_s</code>, decoded
through Complementary's <code>RP_SUPPORT=3</code> curve <code>pow(A/255, 2.5+2A/255)</code>.
The halo is two box blurs of that field, standing in for bloom.</p>
<div class="note">In the right image <b>only the lit pixels emit</b> &mdash; casings, frames,
screws and panel shading stay dark. White frames, green frames, orange strips and blue
indicators are the real light sources. The <b>%%</b> under each pair is the share of
visible light (intensity &gt; 0.3); below 0.1%% is normal and will not be noticeable
in game.</div>
</header>
<div class="bar">%s</div>
<div class="heroes">%s</div>
%s
<footer>%d maps &middot; source build/Emissive.zip &middot;
albedo from the highest-priority enabled pack &middot; rendered offline, no game involved</footer>
<script>
document.querySelectorAll('.chip').forEach(function(b){
  b.onclick=function(){
    document.querySelectorAll('.chip').forEach(function(x){x.classList.remove('on')});
    b.classList.add('on');
    var f=b.dataset.f;
    document.querySelectorAll('.card').forEach(function(c){
      c.classList.toggle('hide', f!=='all' && c.dataset.g!==f);
    });
  };
});
</script>
</body></html>""" % (chips, '\n'.join(hero_cards), '\n'.join(body), len(cards))
    open(OUT_HTML, 'w', encoding='utf-8').write(html)


if __name__ == '__main__':
    main()
