"""Draw the original layered M mark and cover, without game assets."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from build_v2 import AUTHOR, ART, VERSIONS


PALETTES = {
    'Full': ('#56ffe1', '#203947', '#668998', '#d3763e'),
    'Normals': ('#a9acff', '#443980', '#869ded', '#6e58e4'),
    'Metals': ('#fff2be', '#865535', '#ecb786', '#be6228'),
    'Emissive': ('#ff952b', '#48232c', '#a64829', '#ff501a'),
}


def color(hexcode):
    return np.frombuffer(bytes.fromhex(hexcode[1:]), dtype='uint8').astype('f')


def rgb(a):
    return Image.fromarray(np.clip(a, 0, 255).astype('uint8'))


def background(width, height, x, y, accent):
    u, v = np.meshgrid(np.arange(width, dtype='f'), np.arange(height, dtype='f'))
    d = ((u-x)/height)**2 + ((v-y)/height)**2
    base = color('#070d17') + np.exp(-d[:, :, None]*5.2) * (
        color('#123149') + color(accent)*.052)
    noise = np.random.default_rng(17).normal(0, 1.3, d.shape).astype('f')
    return rgb(base + noise[:, :, None])


def mark(label, size, simple=False):
    """Separate planar facets and lighting give each plate a continuous reflection."""
    neon, lid, alloy, trim = PALETTES[label]
    art = Image.new('RGBA', (size, size))
    k = size/1000
    def pts(points):
        return [(round(x*k), round(y*k)) for x, y in points]

    def plane(points, tone, face=0, finish=0):
        p = pts(points)
        if not finish:
            ImageDraw.Draw(art).polygon(p, fill=tone)
            return
        x0, y0 = map(min, zip(*p))
        x1, y1 = map(max, zip(*p))
        w, h = x1-x0+1, y1-y0+1
        clip = Image.new('L', (w, h))
        ImageDraw.Draw(clip).polygon([(x-x0,y-y0) for x,y in p], 255)
        x, y = np.meshgrid((np.arange(w,dtype='f')+x0)/size,
                           (np.arange(h,dtype='f')+y0)/size)
        t = x + .28*y
        def glow(pos, spread):
            return np.exp(-((t-pos)/spread)**2)
        light = .68 + .48*glow(.40, .19) + .46*glow(.88, .13) - .26*glow(.69, .06)
        if face == 1:
            light *= .87
        elif face == 2:
            light *= .58
        highlight = glow(.52,.043)*.23 + glow(1.07,.036)*.56 + glow(.308,.022)*.20
        streaks = np.sin((y+(.43 if face == 2 else -.43)*x)*1920)*2.1
        px = color(tone)*light[:, :, None] + ((highlight*finish*95 + streaks)[:, :, None])
        art.paste(rgb(px), (x0,y0), clip)

    def line(points, tone, width=3):
        ImageDraw.Draw(art).line(pts(points), fill=tone, width=max(1, round(k*width)), joint='curve')

    def facepoint(side, y, t, v):
        d = 1 if side == 1 else -1
        return 500 - d*(413-t*413), y + t*181 + v

    def panel(side, y, a, b, top, bottom, tone, sheen=0):
        plane([facepoint(side, y, t, v) for t,v in
               ((a,top),(b,top),(b,bottom),(a,bottom))], tone, side, sheen)

    def diamond(y, half=413):
        s = half*181/413
        return [(500-half,y),(500,y-s),(500+half,y),(500,y+s)]

    def slab(y, height, tone, detail):
        plane(diamond(y), tone, 0, 1)
        for side in (1, 2):
            panel(side,y,0,1,0,height,tone,1.5)
            panel(side,y,0,1,0,7,'#ecfbff' if side==1 else '#a5c4d3')
            panel(side,y,0,1,height-10,height,'#07141f')
            if detail == 'light':
                panel(side,y,.0,1,13,height-13,neon)
                panel(side,y,.0,1,16,22,'#fffef0')
            if detail == 'base':
                panel(side,y,.07,.93,16,height-24,'#0a1926')
                panel(side,y,.09,.91,24,height-30,tone,.7)
                if not simple:
                    for a in (.17, .24, .31, .38, .45):
                        panel(side,y,a,a+.033,34,height-38,'#08151f')
                    panel(side,y,.72,.85,38,47,neon)
            if detail == 'lid':
                panel(side,y,.1,.9,16,height-24,lid,.45)
                panel(side,y,.32,.68,25,height-32,'#071623')
                panel(side,y,.37,.63,31,height-39,neon)
                if not simple:
                    for t in (.165,.835):
                        panel(side,y,t-.02,t+.02,32,49,alloy,1)
                        panel(side,y,t-.012,t+.012,38,43,'#192632')
        line([(500,y+181),(500,y+181+height-11)], '#ebfcff', 4)

    slab(615, 113, alloy, 'base')
    slab(536, 52, '#274355', 'light')
    slab(403, 104, trim, 'edge')
    for side in (1,2):
        panel(side,403,0,1,66,93,'#152331')
        panel(side,403,0,1,61,68,'#ffe7be')
        if not simple:
            for t in (.11,.17,.23):
                panel(side,403,t,t+.028,16,49,'#341e1c')
    slab(321, 56, '#17273d', 'light')
    slab(220, 96, alloy, 'lid')
    plane(diamond(220,386), '#effdff')
    plane(diamond(222,377), '#091621')
    plane(diamond(226,359), lid, 0, .85)
    if not simple:
        for p in [diamond(226,329),diamond(226,318)]:
            line(p+[p[0]], alloy, 2)
    # Stepped monogram on the top plate, aligned to the two isometric axes.
    glyph = [(0,7),(0,0),(2,0),(2,1),(3,1),(3,2),(4,2),(4,1),(5,1),
             (5,0),(7,0),(7,7),(5,7),(5,3),(4,3),(4,5),(3,5),(3,3),(2,3),(2,7)]
    def logo(offset):
        return [(500 + (x-y)*42, 214+offset+(x+y-7)*18.4) for x,y in glyph]
    plane(logo(23),'#07121d')
    plane(logo(12),neon)
    plane(logo(0),'#f2ffff')
    # A restrained halo only around the emissive insets.
    mask = Image.new('L', art.size)
    draw = ImageDraw.Draw(mask)
    for side in (1,2):
        for y, v in [(321,28),(536,26)]:
            draw.line(pts([facepoint(side,y,t,v) for t in (0,1)]),fill=240,width=int(24*k))
    glow = Image.new('RGBA', art.size, neon)
    glow.putalpha(mask.filter(ImageFilter.GaussianBlur(24*k)))
    return Image.alpha_composite(art, glow)


def icon(label):
    canvas = background(1024, 1024, 470, 350, PALETTES[label][0])
    stamp = mark(label, 1024, True)
    canvas.paste(stamp,(0,24),stamp)
    return canvas.resize((256,256), Image.Resampling.LANCZOS)


def cover(fontdir):
    page = background(2400,1350,1770,490,PALETTES['Full'][0])
    grid = Image.new('L', page.size)
    draw = ImageDraw.Draw(grid)
    for x in range(-2200, 5000, 168):
        for d in (-1,1):
            draw.line((x,0,x+d*3100,1350), 60, 2)
    mask = np.array(grid, dtype='f') * np.clip((np.arange(2400)-600)/1280,0,1)
    page.paste('#427086',(0,0,*page.size),Image.fromarray(mask.astype('uint8')))
    draw = ImageDraw.Draw(page)
    mint, frost, muted = '#5dffe0', '#f2fbff', '#a5becd'
    def cross(x,y):
        draw.line((x-11,y,x+11,y), muted,2)
        draw.line((x,y-11,x,y+11), muted,2)
    def label(x,y,string,font,size,fill=frost,tracking=0):
        face = ImageFont.truetype(str(fontdir/font),size)
        for ch in string:
            draw.text((x,y),ch,fill,font=face,anchor='ls')
            x += face.getlength(ch) + tracking
    for x,y in [(1180,139),(2260,139),(1180,1210),(2260,1210)]:
        cross(x,y)
    for i in range(3):
        x=146+32*i
        draw.polygon([(x,166),(x+19,120),(x+38,120),(x+19,166)],mint)
    label(278,161,'GTNH', 'arialbd.ttf', 48, frost, 9)
    label(546,160,'MC 1.7.10', 'consola.ttf', 43, muted, 3)
    label(129,562,'Modernity','arialbd.ttf',214,frost,-10)
    label(128,803,'LabPBR','arialbd.ttf',244,mint,-11)
    draw.line((151,1026,1004,1026),'#385468',3)
    label(151,1111,'AUTHOR','consolab.ttf',31,muted,5)
    label(146,1209,AUTHOR,'arialbd.ttf',82,frost,-2)
    label(777,1111,'VERSION','consolab.ttf',31,muted,5)
    label(772,1209,VERSIONS['Full'],'consolab.ttf',80,frost)
    stamp = mark('Full',1296)
    page.paste(stamp,(1072,56),stamp)
    return page


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dest', type=Path, default=ART)
    parser.add_argument('--fonts', type=Path, default=Path('C:/Windows/Fonts'))
    args = parser.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)
    for label in PALETTES:
        icon(label).save(args.dest/f'icon-{label.lower()}.png')
    cover(args.fonts).save(args.dest/'cover.png')
