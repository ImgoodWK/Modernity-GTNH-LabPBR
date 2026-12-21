"""Material masks for the paired Minecraft 1.7.10 block sprites."""
from io import BytesIO

import numpy as np
from PIL import Image

import pnglib
from build_emissive import INV
from fill_maps import normal_pixels


BASE = 'assets/minecraft/textures/blocks/'
SKIP = ('carrots_stage_', 'wheat_stage_', 'cocoa_stage_', 'nether_wart_stage_',
        'double_plant_', 'sapling_', 'melon_stem_', 'pumpkin_stem_', 'cactus_',
        'leaves_', 'destroy_stage_', 'web', 'portal')
# Target smoothness and dielectric reflectance. 255 in G selects albedo-tinted metal.
SURFACES = {
    'stone': (55, 10), 'cobblestone': (35, 10), 'cobblestone_mossy': (34, 10),
    'stonebrick': (67, 10), 'stonebrick_mossy': (59, 10), 'stonebrick_cracked': (52, 10),
    'stonebrick_carved': (79, 10), 'brick': (45, 10), 'clay': (43, 9),
    'bedrock': (48, 11), 'nether_brick': (73, 11), 'netherrack': (27, 9),
    'obsidian': (156, 13), 'end_stone': (42, 10), 'sandstone_smooth': (60, 10),
    'gravel': (28, 9), 'sand': (22, 9), 'red_sand': (23, 9), 'soul_sand': (19, 8),
    'farmland_wet': (74, 9), 'ice': (193, 6), 'ice_packed': (150, 7),
    'snow': (39, 6), 'sponge': (17, 7), 'coal_block': (63, 12),
    'iron_block': (154, 255), 'gold_block': (182, 255), 'iron_bars': (121, 255),
    'diamond_block': (187, 31), 'emerald_block': (172, 15), 'lapis_block': (127, 13),
    'redstone_block': (132, 14), 'mob_spawner': (98, 255), 'trip_wire': (97, 255),
    'itemframe_background': (42, 8), 'bookshelf': (76, 10), 'noteblock': (75, 10),
    'trapdoor': (64, 9), 'ladder': (55, 9), 'lever': (59, 9), 'trip_wire_source': (58, 9),
    'beacon': (181, 12), 'glowstone': (68, 11), 'flower_pot': (52, 10),
    'command_block': (87, 12), 'dragon_egg': (108, 12), 'torch_on': (43, 9),
    'brewing_stand': (117, 11), 'brewing_stand_base': (47, 10),
}
FAMILIES = (
    (('stone_slab_',), (83, 11)), (('quartz_block_',), (121, 12)),
    (('hardened_clay',), (52, 10)), (('sandstone_',), (37, 10)),
    (('dirt', 'farmland_', 'grass_', 'mycelium_'), (21, 8)),
    (('wool_colored_', 'bed_'), (24, 8)), (('hay_block_', 'mushroom_block_'), (29, 8)),
    (('pumpkin_', 'melon_', 'cake_', 'tnt_'), (40, 9)),
    (('planks_', 'door_wood_', 'crafting_table_', 'jukebox_', 'daylight_detector_'), (73, 10)),
    (('anvil_', 'cauldron_', 'hopper_'), (105, 255)), (('door_iron_',), (139, 255)),
    (('redstone_dust_',), (62, 11)), (('redstone_torch_',), (46, 9)),
    (('redstone_lamp_',), (51, 9)), (('repeater_', 'comparator_'), (83, 11)),
    (('furnace_', 'dispenser_', 'dropper_', 'piston_'), (47, 10)),
    (('enchanting_table_', 'endframe_'), (94, 11)), (('rail_',), (55, 9)),
)
ORES = {'coal': (68, 12), 'gold': (168, 255), 'iron': (109, 255),
        'diamond': (180, 31), 'emerald': (162, 15), 'lapis': (126, 13),
        'redstone': (127, 14), 'quartz': (115, 12)}


def profile(name):
    if name in SURFACES:
        return SURFACES[name]
    if name.endswith('_ore') and name[:-4] in ORES:
        return (27, 9) if name == 'quartz_ore' else SURFACES['stone']
    if name.startswith('glass'):
        return 208, 10
    if name.startswith('log_'):
        return (53, 9) if name.endswith('_top') else (33, 9)
    return next((mat for prefixes, mat in FAMILIES if name.startswith(prefixes)), None)


def pixels(data):
    with Image.open(BytesIO(data)) as im:
        return np.array(im.convert('RGBA'))


def encode(arr):
    h, w = arr.shape[:2]
    return pnglib.encode(w, h, arr.tobytes())


def material(name, rgba):
    """Split mixed faces with colour and alpha, independent of texture resolution."""
    r, g, b, alpha = rgba.astype('f').transpose(2, 0, 1)
    visible = alpha >= 12
    lum = (54*r + 183*g + 19*b) / 256
    chroma = np.maximum.reduce((r, g, b)) - np.minimum.reduce((r, g, b))
    smooth, f0 = np.empty_like(lum), np.empty_like(lum)
    emission = np.zeros_like(lum)

    def paint(mask, surface, variation=.23):
        mask = visible & mask
        if mask.any():
            light = lum[mask]
            smooth[mask] = surface[0] + np.clip((light-light.mean())*variation, -17, 17)
            f0[mask] = surface[1]

    smooth.fill(0)
    f0.fill(0)
    paint(visible, profile(name))
    if name.endswith('_ore'):
        kind = name[:-4]
        # Warm quartz veins occur in red netherrack. Other ores sit in grey stone.
        mask = {'coal': lum < 83, 'quartz': (g > 78) & (g > r*.68),
                'redstone': (r-g > 32) & (r-b > 32)}.get(kind, chroma >= 15)
        paint(mask, ORES[kind], .32)
    elif name.startswith('glass'):
        # Only the opacity of the painted rim differs on tinted panes.
        paint((alpha > 125) & (alpha < 250), (192, 10), .08)
        paint(alpha >= 250, (202, 10), .09)
    elif name.startswith('rail_'):
        paint(chroma <= 34, (143, 255))
        if 'golden' in name:
            paint((r > 175) & (g > 108) & (b < 62), (172, 255))
        contact = (r-g > 36) & (g < 20)
        paint(contact, (103, 12))
        if name.endswith('_powered'):
            emission[contact] = .19 + .16*r[contact]/255
    elif name.startswith('piston_'):
        paint((r-b > 21) & (r >= g), (63, 9))
        paint((chroma < 14) & (lum > 152), (137, 255))
        paint(g-r > 14, (152, 10))
    elif name.startswith(('door_wood_', 'trip_wire_source', 'lever')):
        paint((chroma < 29) & (lum > 65), (121, 255))
    elif name == 'bookshelf':
        paint((b > r) | (g > r) | (r > 1.7*g), (45, 9))
    elif name.endswith('_mossy'):
        paint((g > r+4) & (g > b+5), (22, 8))
    elif name == 'daylight_detector_top':
        paint(lum > 145, (176, 11))
    elif name.startswith(('repeater_', 'comparator_')):
        circuit = (r-g > 34) & (g < 35)
        paint(circuit, (118, 13))
        if name.endswith('_on'):
            emission[circuit] = .26 + .28*r[circuit]/255
    elif name.startswith('redstone_lamp_'):
        window = r > (169 if name.endswith('_on') else 112)
        paint(window, (154, 11))
        if name.endswith('_on'):
            emission[window] = .29 + .60*g[window]/255
    elif name in ('torch_on', 'redstone_torch_on', 'redstone_torch_off'):
        head = (r > 165) | ((g < 10) & (r > 28))
        paint(head, (99, 12))
        if name.endswith('_on'):
            emission[head] = .31 + .59*r[head]/255
    elif name == 'furnace_front_on':
        fire = ((r > 184) & (r-b > 66)) | (lum > 245)
        emission[fire] = .18 + .75*g[fire]/255
        paint(fire, (35, 9))
    elif name == 'glowstone':
        mask = r > 184
        emission[mask] = .12 + .73*(g[mask]/255)**2
    elif name == 'pumpkin_face_on':
        mask = g > 180
        emission[mask] = .6*g[mask]/255
    elif name == 'beacon':
        emission = .16 + .57*(lum/255)**2
    emission[~visible] = 0
    return smooth.round().clip(0, 220).astype('uint8'), f0.astype('uint8'), emission


def refine(stem, layers, raw, counts):
    """Return the new merged sprite after updating each module in place."""
    name = stem[len(BASE):]
    if name.startswith(SKIP) or not profile(name) or not raw:
        return None
    base = layers.get('Normals', {})
    if not all(k in base for k in ('_n.png', '_s.png')):
        return None
    normal = pixels(base['_n.png'])
    # Compare against the visible surface, including metal and light overrides.
    spec = pixels(next(layers[k]['_s.png'] for k in ('Emissive', 'Metals', 'Normals')
                       if '_s.png' in layers.get(k, {})))
    h, w = spec.shape[:2]
    rgba = pixels(raw)
    if name == 'command_block' and rgba.shape[1] == w and rgba.shape[0] % h == 0 and h == w:
        strip = rgba.reshape(-1, h, w, 4)
        if np.any(strip[:, :, :, 3] != strip[0, :, :, 3]):
            return None
        rgba = np.median(strip, axis=0).astype('uint8')
    if rgba.shape != spec.shape or normal.shape != spec.shape or rgba[:, :, 3].max() < 12:
        return None
    smooth, reflect, emit = material(name, rgba)
    if not spec[:, :, :2].any():
        counts['vanilla_empty_surfaces_filled'] += 1
    # Keep the original AO, height and blue mask. Soften steep, noisy normals.
    opacity = rgba[:, :, 3].astype('f')
    if name.startswith('glass'):
        # Retain a flat view through the pane, bevel only its painted border.
        rim = normal_pixels(opacity, np.full_like(opacity, 255), .058)
        normal[:, :, :2] = rim[:, :, :2]
    else:
        xy = normal[:, :, :2].astype('f') - 127.5
        scale = .64 if name.startswith(('wool_', 'ice', 'iron_block', 'gold_block')) else .87
        normal[:, :, :2] = np.rint(127.5 + xy*scale)
    normal[opacity < 12, :2] = 128
    base['_n.png'] = encode(normal)
    spec[:, :, 0], spec[:, :, 1] = smooth, reflect
    # LabPBR reserves alpha 255 for no emission. Lit accents belong in Emissive.
    if emit.any():
        spec[:, :, 3] = 0
    metal = reflect == 255
    if metal.any() or 'Metals' in layers:
        substrate = spec.copy()
        substrate[metal, 0] = np.minimum(substrate[metal, 0], 113)
        substrate[metal, 1] = 12
        base['_s.png'] = encode(substrate)
        layers.setdefault('Metals', {})['_s.png'] = encode(spec)
    else:
        base['_s.png'] = encode(spec)
    if emit.any():
        spec[:, :, 3] = np.take(INV, np.rint(255*emit).astype(int))
        layers.setdefault('Emissive', {})['_s.png'] = encode(spec)
        counts['vanilla_lights'] += 1
    counts['vanilla_materials'] += 1
    return {k: v for label in ('Normals', 'Metals', 'Emissive')
            for k, v in layers.get(label, {}).items()}
