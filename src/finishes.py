"""LabPBR surface profiles. Colour coverage comes from the albedo, never _s.A."""
import math
import re

# Classify the material directory too. GT uses e.g. WOOD/block1 and SHINY/block1.
MINERAL = re.compile(
    r"BASALT|MARBLE|GRANITE|COBBLE|SKYSTONE|GRIMSTONE|VOIDSTONE|HOLYSTONE|"
    r"ENDSTONE|PLASCRETE|CONCRETE|CFOAM|GRAPHITE|LIVINGROCK|FIRESTONE|"
    r"LAZURITE|MONAZITE|SODALITE|CRYOLITE|NITER|POWDER|LIGNITE|FLINT")
GEM = re.compile(
    r"DIAMOND|EMERALD|OPAL|SAPPHIRE|RUBY|AMETHYST|JASPER|TOPAZ|GARNET|DILITHIUM|"
    r"QUARTZ|LAPIS|TANZANITE|(?:^|[/_])AMBER|NETHERSTAR|ENDERPEARL|ENDEREYE|(?:^|/)GEM_")
SOFT = re.compile(
    r"WOOD|PAPER|LEAF|BAMBOO|INSULATION|RUBBER|ANTIBLOCK|DUCTTAPE|BOUNCE_PAD|"
    r"STICKY_PAD|CABLECOVERED|CABLEULTRADENSECOVERED|ENDFRAME|PLASTIC|"
    r"/(?:SAND|REDSTONE|FLUID|SHARDS)/")
SHELL = re.compile(r"CASING|HULL|MACHINE_|FUSIONI|TURBINE|GEARBOX|BOILER|/BASICMACHINES/")
POLISH = (
    ('STAINLESS', 180), ('TUNGSTEN', 126), ('TITANIUM', 156),
    ('ALUMIN', 148), ('OXIDIZED_COPPER', 78), ('WEATHERED_COPPER', 95),
    ('EXPOSED_COPPER', 125), ('COPPER', 162), ('BRONZE', 139), ('BRASS', 160),
    ('DULL', 102), ('ROUGH', 95), ('SHINY', 178), ('STEEL', 138),
    ('CHROME', 186), ('GOLD', 179), ('SILVER', 175), ('IRON', 132),
)


def chisel_dielectric(name):
    family = name.split('/', 1)[0].upper()
    if family in {'DIRT', 'ROAD', 'MOSS', 'CORAL', 'TEMPLE', 'TEMPLEMOSSY'}:
        return 39, 10
    if family in {'PUMPKIN', 'TALLOW'}:
        return 63, 9
    return None


def dielectric(path):
    """Non-conductor target (smoothness, F0), restricted to suspected metals."""
    key = path.upper()
    if '/CHISEL/TEXTURES/BLOCKS/' in key:
        profile = chisel_dielectric(key.split('/BLOCKS/', 1)[1])
        if profile:
            return profile
    if 'METALBORDER' in key or 'GOLDBORDER' in key:
        return None
    if 'GLASS' in key or '/SOLARPANEL' in key or '/OVERLAY_SOLAR_PANEL' in key:
        return 190, 10
    if MINERAL.search(key):
        if 'MARBLE' in key and not any(k in key for k in ('MOSS', 'COBBLE', 'BRICK')):
            return (137 if 'SMOOTH' in key else 94), 12
        return (51 if 'SMOOTH' in key else 31), 10
    if GEM.search(key):
        return 157, 16
    if SOFT.search(key):
        return 48, 9
    return None


def finish(path):
    key = path.upper()
    for token, value in POLISH:
        if token in key:
            return value
    if 'PIPE' in key or 'WIRE' in key:
        return 122
    if 'OVERLAY' in key:
        return 110
    return 134


def median_r(spec, albedo=None):
    votes = [0] * 256
    for i in range(0, len(spec), 4):
        if albedo is None or albedo[i+3] >= 48:
            votes[spec[i]] += 1
    count = sum(votes)
    if count == 0:
        return 0
    left = (count + 1) // 2
    for value, weight in enumerate(votes):
        left -= weight
        if left <= 0:
            return value


def surfaces(path, w, spec, albedo=None, normals=None, only_metal=False):
    """Keep existing masks, temper outliers, and polish raised edges locally."""
    key = path.upper()
    profile = dielectric(path)
    target, green = profile or (finish(path), 255)
    med = median_r(spec, albedo)
    out = bytearray(spec)
    shell = bool(SHELL.search(key))
    brushed = not profile and (shell or 'BLOCK_' in key or 'METALLIC/' in key)
    if albedo is not None:
        lum = [(54*r + 183*g + 19*b) >> 8
               for r, g, b in zip(albedo[0::4], albedo[1::4], albedo[2::4])]
        visible = [v for v, a in zip(lum, albedo[3::4]) if a >= 48]
        mean = sum(visible) / max(1, len(visible))
    for i in range(0, len(out), 4):
        if only_metal and spec[i+1] < 230:
            continue
        if albedo is not None and albedo[i+3] < 48:
            out[i:i+2] = b'\0\0'
            continue
        j = i // 4
        variation = max(-15, min(20, (spec[i] - med) * 0.32))
        if albedo is not None:
            variation += max(-18, min(13, (lum[j] - mean) * 0.32))
            if shell and not profile:
                # Do not turn painted hazard markings or recessed holes into chrome.
                r, g, b = albedo[i:i+3]
                if lum[j] < min(40, mean * .36) or max(r, g, b) - min(r, g, b) > 100:
                    out[i:i+2] = bytes((53 if lum[j] < 40 else 101, 10))
                    continue
        if brushed:
            if normals is not None:
                slope = math.hypot(normals[i] - 127.5, normals[i+1] - 127.5)
                variation += min(10, slope / 7) - 3
            # Subtle satin grain only in roughness. Repeat on tile boundaries.
            y = j // w
            variation += (0, 2, -2, 1, -1, 3, 0, -3)[y % 8]
        out[i] = max(12, min(208, round(target + variation)))
        out[i+1] = green
    return out


def soften(px, strength):
    """Attenuate XY and preserve height, direction and independently baked AO."""
    buf = bytearray(px)
    for i in range(0, len(buf), 4):
        x, y = px[i] - 127.5, px[i+1] - 127.5
        tilt = math.hypot(x, y) / 127.5
        # Keep the profile of strong bevels. Compress weak texture noise more.
        k = min(strength + .10 * (min(tilt, 1) - .45), .97 / max(.01, tilt))
        buf[i] = round(127.5 + k*x)
        buf[i+1] = round(127.5 + k*y)
    return buf
