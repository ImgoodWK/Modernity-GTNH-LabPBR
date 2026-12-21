"""Selective LabPBR emission for Modernity GTNH sprites (linear light gains)."""
import math
import re

LASER = re.compile(r'^OVERLAY_ENERGY_(?:IN|OUT)_(?:MULTI_)?LASER(?:_|$)')
MASK = re.compile(r'^OVERLAY_ENERGY_(?:IN|OUT|ON_WIRELESS)(?:_|$)')
LINEAR = [(a/255)**(2.5+2*a/255) if a < 255 else 0 for a in range(256)]


def relight(path, w, spec, albedo, inv):
    """Return updated RGBA and the effect label. Ignore unrelated lights."""
    name = path.rsplit('/', 1)[-1].rsplit('.', 1)[0].upper()
    label = None
    if '/appliedenergistics2/' in path:
        if name.endswith('_BRIGHT') or name == 'BLOCKCRAFTINGMONITORFIT_LIGHT':
            label = 'display'
    elif '/gregtech/' in path:
        if name == 'OVERLAY_MUFFLER':
            label = 'muffler'
        elif LASER.match(name):
            label = 'laser'
        elif MASK.match(name) and 'DEBUG' not in name:
            label = 'energy'
        elif name in ('OVERLAY_PIPE_IN', 'OVERLAY_PIPE_OUT'):
            label = 'pipe'
        elif name.startswith(('FLUID_', 'ITEM_')) and name.endswith('_SIGN'):
            label = 'sign'
        elif name.startswith('OVERLAY_PIPE_COLOR'):
            label = 'stripe'
        elif name in ('OVERLAY_RAINBOWSCREEN_GLOW', 'OVERLAY_SCREEN_GLOW'):
            label = 'display'
        elif name in ('OVERLAY_MAINTENANCE', 'OVERLAY_FULLAUTOMAINTENANCE'):
            label = 'maintenance'
    if not label or not albedo or len(spec) != len(albedo) or len(spec) != w*w*4:
        return spec, None

    out = bytearray(spec)
    # Older GT single-tier laser sprites are standalone coloured stencils,
    # while the complete Modernity panel includes a frame and four arrows.
    stencil = label == 'laser' and not any(
        albedo[4*(y*w+x)+3] >= 48 for y in range(max(1, w//8)) for x in range(w))
    for i in range(0, len(spec), 4):
        r, g, b, opacity = albedo[i:i+4]
        if opacity < 32:
            out[i+3] = 0
            continue
        prev = LINEAR[spec[i+3]]
        x = ((i//4) % w + .5) / w - .5
        y = ((i//4) // w + .5) / w - .5
        radius = math.hypot(x, y)
        lum = (54*r + 183*g + 19*b) / 65280
        level = prev
        if label == 'laser':
            # Preserve the direction ring even for achromatic tier colours.
            edge = max(abs(x), abs(y))
            if stencil:
                level = .50 + .18 * lum
            elif radius < .128:
                level = .90 + .07 * lum
            elif edge < .1875 and radius < .21:
                level = .41 + .11 * lum
            elif edge < .25 and radius < .32:
                level = .52 + .12 * lum
            else:
                level = 0
            out[i:i+2] = bytes((160, 11) if level else (116, 255))
        elif label == 'muffler':
            # Static sprite. No operating-state information is available.
            inside = radius < .145
            level = (.08 + .14 * lum) if inside and .15 < lum < .45 else 0
            out[i:i+2] = bytes((60, 10) if radius < .18 else (117, 255))
        elif label == 'display':
            level = min(.71, prev * .66)
        elif label == 'maintenance':
            # These are static grey and magenta maintenance stencils, not
            # emissive indicators. Their source heuristic used fill colour.
            level = 0
        elif label == 'energy':
            # Keep the existing silhouettes of wireless and multi-amp hatches.
            if prev:
                if name.startswith(('OVERLAY_ENERGY_IN_MULTI_16A',
                                    'OVERLAY_ENERGY_OUT_MULTI_16A')):
                    # The dead centre is a recessed vent, not an illuminated lamp.
                    # Retain the green ring and tier colours surrounding it.
                    if radius < .075:
                        level = prev * .12
                    else:
                        level = min(.84, prev * (1.06 if radius < .16 else .89))
                else:
                    level = min(.84, prev * (1.06 if radius < .16 else .89))
                out[i:i+2] = bytes((115, 10))
        elif label == 'sign':
            level = min(.94, prev * 1.24)
        elif label == 'pipe':
            level = prev * .72
        elif label == 'stripe':
            # Pipe rings are independent animated overlays. Light the coloured
            # inner tube uniformly, while leaving the charcoal frame dark.
            ix, iy = (i // 4) % w, (i // 4) // w
            if 'PIPE_COLOR_BLACK' in name and (6 <= ix < 26 and (iy < 11 or iy >= 21)):
                level = .53
            else:
                level = prev * .83
        if label in ('laser', 'muffler'):
            level *= opacity/255
        out[i+3] = inv[round(level*255)] if level > .002 else 0
    return out, label
