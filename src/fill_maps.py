"""Build missing LabPBR layers from the installed block albedos, never copy them."""
from io import BytesIO
import json
import re
import struct

import numpy as np
from PIL import Image

from finishes import chisel_dielectric, dielectric, finish
import pnglib

SUFFIXES = ('_n.png', '_s.png')
SKIP_NAMESPACES = {'modernmarkings', 'harvestcraft', 'bpp'}
FLUID = re.compile(r'(?:^|/)(?:fluids?|liquids?)(?:/|\.)|[._-](?:flow|flowing|still)$')
PLANT = re.compile(
    r'crop|flower|leaf|leaves|sapling|berr(?:y|ies)|dandelion|grass|fern|mushroom|'
    r'vine|reed|cactus|vegetation|fruit|petal|weed|bush|lily|cotton|bramble|'
    r'blossom|bloom|shroom|sprout|fungus|roots?|orchid|clover|bloodrose|'
    r'br[iy]ar|(?:^|/)(?:pods?|plants?|aurelia)/|(?:^|[/_])stage_?\d|'
    r'(?:^|_)(?:stem|stalk|seeds?|tuft|thorn|rose|plant)(?:_|$)')
NON_BLOCK = re.compile(
    r'(?:^|/)(?:inventory|items?|fx|old|unused|template)/|particle|'
    r'(?:^|/)item(?:part\.|_)|_item$|placeholder| copy(?: |$)')
METAL = re.compile(
    r'metal|steel|tungsten|titanium|alumin|copper|bronze|brass|iron|gold|silver|'
    r'platinum|iridium|osmium|nickel|zinc|chrome|cobalt|machine|casing|hull|'
    r'pipe|tube|cable|wire|rail|track|tank|bars|mesh|plate|frame|gear|rotor|'
    r'anvil|conduit|chassis|anodized|chain|grate|catwalk|scaffold')
STONE = re.compile(
    r'stone|rock|cobble|brick|slate|concrete|terracotta|plaster|tile|ceramic|'
    r'porcelain|obsidian|clay|brutalism|cinderblock|diorite|andesite|nucrete')
WOOD = re.compile(r'wood|plank|(?:^|[/_])log|bark|timber|bamboo|paper|cloth|carpet')

# Only these reviewed machine sprites have a useful frame-independent surface.
# Their coloured albedos keep animating. A changing silhouette disqualifies them.
STATIC_SURFACES = {
    'ae2fc': {'fluid_annihilation_plane_on', 'fluid_formation_plane_on',
              'fluid_packet_decoder'},
    'gtswn': {'me_network_quantum_node_opaque', 'matrix_input_center',
              'matrix/fluid/center', 'matrix/fluid_mirror/center', 'matrix/item_mirror/center'},
    'cropsnh': {'tileentities/machines/crop_breeder/overlay_crop_breeder_front_active',
                'tileentities/machines/crop_synthesizer/overlay_crop_synthesizer_front_active',
                'tileentities/machines/crop_synthesizer/overlay_crop_synthesizer_front_active_glow'},
    'galaxyspace': {'overworld/machine_water_input'},
    'gtsr': {'mtelargesolaroverpressurearray_on', 'mtesingularitydrillinghub_off',
             'mtesingularitydrillinghub_on', 'mtesingularitydrillingnode_on',
             'mtesingularityminernode_on', 'mtesteamsingularityentangler_off',
             'critical/fluid_manifold', 'critical/phase_lattice'},
    'gregtech': {'iconsets/machine_casing_qft_coil_ctm',
                 'iconsets/machine_coil_hypogen_ctm',
                 'iconsets/machine_coil_hypogen_background_ctm',
                 'iconsets/machine_coil_hypogen_foreground_ctm',
                 'iconsets/overlay_front_mass_solidifier_glow',
                 'iconsets/overlay_front_multi_latex_glow'},
    'miscutils': {'tileentities/machine_casing_qft_coil_ctm'},
    'minecraft': {'lantern', 'soul_lantern'},
    'railcraft': {'signal.switch.routing'},
}


def eligible(ns, name):
    """Match the relative sprite name, without its extension or namespace."""
    if ns == 'gtswn' and name in STATIC_SURFACES[ns]:
        # The fluid matrix is a terminal. Its center uses the same mask in all frames.
        return True
    if ns == 'cropsnh':
        return name.startswith(('tileentities/machines/crop_breeder/overlay_crop_breeder_front',
                                'tileentities/machines/crop_synthesizer/overlay_crop_synthesizer_front'))
    if ns in SKIP_NAMESPACES or FLUID.search(name) or 'particle' in name:
        return False
    if name == 'preinit' or name.startswith('iconsetoth/'):
        return False
    if ns == 'chisel':
        # "ecobrutalist_flowers" is a full wall, and present/old is a model UV.
        return not name.startswith(('animations/', 'leaves/'))
    if name.startswith(('sign/', 'ceramic/letter', 'glass/letter', 'patterns/letter')):
        return False
    if ns in ('buildcraftbuilders', 'buildcraftfactory') and name.endswith('/item_hatch'):
        return True
    if ns == 'stevescarts' and name.startswith('liquid_manager_'):
        return True
    if NON_BLOCK.search(name):
        return False
    if ns == 'projectred' and ('/surface/' in name or re.search(r'/conn\d+$', name)):
        return False
    if ns == 'gtswn' and ('matrix' in name or 'oldplus' in name):
        return False
    if ns == 'gtsr' and '/ctm/' in name and '/mask_' in name:
        return False
    if ns == 'gtnhintergalactic' and name.startswith('spaceelevator/cable/'):
        return False
    if ns == 'structura' and (name.startswith(('icon_', 'mark', 'c_mark', 'ctm_', 'c_ctm_'))
                              or '/mark_empty/' in name):
        return False
    if ns == 'botania':
        return name in ('ghostrail', 'elfglasspane')
    if ns == 'biomesoplenty':
        return name.endswith(('_block', '_door_top', '_door_bottom', '_trapdoor',
                              'stalactite', 'stalagmite'))
    if ns in {'forbidden', 'magicbees', 'thaumicmachina', 'anextratouch'}:
        return False
    if name.startswith(('liquid_', 'compat/liquid_', 'fluid_placeholder')):
        return False
    if ns == 'ztones' or name.startswith(('designs/flowerpot/', 'designs/tile/')):
        return True
    return not PLANT.search(name)


def candidates(stack):
    for key in stack.sources:
        if not (key.startswith('assets/') and '/textures/blocks/' in key and key.endswith('.png')):
            continue
        if key.endswith(SUFFIXES):
            # North/south faces also end in _n and _s. Require the complete
            # compass set and no unsuffixed base to avoid treating PBR as albedo.
            prefix = key[:-6]
            if prefix+'.png' in stack.sources or not all(
                    prefix+'_'+side+'.png' in stack.sources for side in 'nesw'):
                continue
        stem = key[:-4]
        if any(stem + suffix not in stack.sources for suffix in SUFFIXES):
            yield stem


def material_profile(ns, name):
    """Return smoothness and LabPBR F0 for a lower-case sprite name."""
    if ns == 'chisel':
        surface = chisel_dielectric(name)
        if surface:
            return surface
        if name.startswith(('ironpane/', 'iron/', 'metals/', 'sheetmetal/', 'gold/')):
            if 'glass' in name:
                return 190, 10
            if 'rust' in name:
                return 66, 12
            return finish(name), 255
        if name.startswith('marble') and not any(t in name for t in ('brick', 'rough', 'moss')):
            return 133, 12
        if name.startswith(('planks-', 'thinwood-', 'bookshelf/')):
            return 53, 9
        if name.startswith(('line-marking/', 'warning/', 'carpet/')):
            return 62, 10
    if ns in ('gregtech', 'miscutils') and 'coil' in name and name.endswith('_ctm'):
        return (149, 14) if 'foreground' in name else (121, 12)
    if ns == 'ae2fc':
        return (162, 12) if 'plane' in name else (124, 11)
    if ns == 'gtswn' or 'mecablesmart' in name:
        return 128, 12
    if ns == 'minecraft' and 'lantern' in name:
        return 113, 11
    if 'glass' in name or 'window' in name or 'mirrorpane' in name:
        return 190, 10
    if ('insulated' in name and 'casing' not in name) or 'covered' in name:
        return 68, 9
    if ns == 'catwalks' or name.endswith('/item_hatch') or name.startswith('liquid_manager_'):
        return 123, 255
    if ns == 'irontank' or (ns == 'railcraft' and name.endswith('.gauge')):
        return (finish(name), 255) if not ('diamond' in name or 'emerald' in name
                                           or 'obsidian' in name) else (150, 14)
    if name.startswith('ore') or STONE.search(name) or name.startswith('designs/flowerpot/'):
        return 54, 10
    if WOOD.search(name) or (ns == 'extratrees' and name.startswith('patterns/')):
        return 50, 9
    profile = dielectric(name)
    if profile:
        return profile
    if METAL.search(name):
        return finish(name), 255
    return 78, 10


def source_pixels(ns, name, raw, meta, existing):
    """Return a static image or a complete model sheet, never an animation strip."""
    with Image.open(BytesIO(raw)) as im:
        w, h = im.size
        if min(w, h) < 4 or w > 1024 or h > 4096:
            return None
        if meta and h > w:
            if name not in STATIC_SURFACES.get(ns, ()):
                return None
            try:
                anim = json.loads(re.sub(rb',\s*([}\]])', rb'\1', meta))['animation']
                if anim.get('width', w) != w or anim.get('height', w) != w:
                    return None
            except (ValueError, KeyError, AttributeError, TypeError):
                return None
            if h % w:
                # Two Restore overlays end in a truncated sixth frame. The
                # existing specular tile and all complete frames must agree.
                spec = existing.get('_s.png')
                if not (ns == 'gregtech' and name.endswith('_glow') and spec
                        and png_size(spec) == (w, w) and h >= 2*w):
                    return None
            pixels = np.asarray(im.convert('RGBA'))[:h//w*w].reshape(-1, w, w, 4)
            if np.any(pixels[:, :, :, 3] != pixels[0, :, :, 3]):
                return None
            return np.median(pixels, axis=0).astype(np.uint8)
        # Railcraft's gauges and locking track are sheets of model parts.
        if h > 4*w or w > 8*h:
            rail_sheet = ns == 'railcraft' and (
                h == 5*w and (name.endswith('.gauge') or name == 'glass')
                or w == 16*h and name == 'tracks/track.locking')
            chisel_sheet = ns == 'chisel' and name in (
                'futura/base/wavy', 'futura/overlay/controller-ctm3')
            if not rail_sheet and not chisel_sheet:
                return None
        return np.asarray(im.convert('RGBA'))


def png_size(raw):
    return struct.unpack_from('>II', raw, 16)


def normal_pixels(luma, alpha, strength):
    """Alpha-weighted 3x3 filter. Transparent RGB must never tint a bevel."""
    def box(a):
        a = np.pad(a, 1, mode='edge')
        a = a[:-2] + a[1:-1] + a[2:]
        return a[:, :-2] + a[:, 1:-1] + a[:, 2:]

    weight = box(alpha)
    smooth = box(luma*alpha)/np.maximum(weight, 1)
    # Add a slight bevel at the edge of a cutout, independent of its colour.
    height = np.pad(smooth + 24 * weight / (9*255), 1, mode='edge')
    dx = (height[1:-1, 2:] - height[1:-1, :-2])*strength
    dy = (height[2:, 1:-1] - height[:-2, 1:-1])*strength
    result = np.full((*luma.shape, 4), 255, dtype=np.uint8)
    result[:, :, 0] = np.rint(127.5 - np.clip(dx, -39, 39))
    result[:, :, 1] = np.rint(127.5 - np.clip(dy, -39, 39))
    result[:, :, 2] = 255 - np.minimum(34, (np.abs(dx)+np.abs(dy))*.38)
    result[alpha < 12] = (128, 128, 255, 255)
    return result


def normals(ns, name, lum, alpha):
    h, w = lum.shape
    strength = .19 if 'glass' in name else .42
    if ns == 'railcraft' and (name.endswith('.gauge') or name in ('glass', 'tracks/track.locking')):
        step = min(w, h)
    elif ns == 'chisel' and name.endswith('-ctm') and w == h and w % 2 == 0:
        step = w // 2
    else:
        return normal_pixels(lum, alpha, strength)
    # Neighbouring sprites in a sheet are not adjacent in the world.
    out = np.empty((h, w, 4), dtype=np.uint8)
    for y in range(0, h, step):
        for x in range(0, w, step):
            tile = np.s_[y:y+step, x:x+step]
            out[tile] = normal_pixels(lum[tile], alpha[tile], strength)
    return out


def specular(ns, name, pixels, lum, alpha):
    target, f0 = material_profile(ns, name)
    visible = alpha >= 12
    result = np.zeros(pixels.shape, dtype=np.uint8)
    result[:, :, 0] = np.rint(target + np.clip((lum - lum[visible].mean())*.16, -14, 14))
    result[:, :, 1] = f0
    if f0 == 255:
        # Painted hazard tape, rubber gaskets and translucent inspection windows.
        paint = (np.ptp(pixels[:, :, :3], axis=2) > 95) & (ns in ('catwalks', 'chisel'))
        result[paint | (alpha < 200) | (lum < 22), :2] = (74, 10)
    result[~visible] = 0
    return result


def generated(stem, stack, existing, counts):
    if '/textures/blocks/' not in stem:
        return {}
    ns = stem.split('/')[1]
    name = stem.split('/textures/blocks/')[-1].lower()
    missing = {s for s in SUFFIXES if s not in existing and stem+s not in stack.sources}
    # Many legacy Chisel files have both surface channels set to zero.
    # Fill those channels only, leaving all authored masks and B/A intact.
    prior = None
    if ns == 'chisel' and '_s.png' in existing:
        with Image.open(BytesIO(existing['_s.png'])) as im:
            data = np.asarray(im.convert('RGBA'))
            if not data[:, :, :2].any():
                prior = data
    if (not missing and prior is None) or not eligible(ns, name):
        return {}
    base = stem + '.png'
    raw = stack.read(base)
    if not raw:
        return {}
    pixels = source_pixels(ns, name, raw, stack.read(base+'.mcmeta'), existing)
    if pixels is None or pixels[:, :, 3].max() < 12:
        return {}
    h, w = pixels.shape[:2]
    if any(png_size(layer) != (w, h) for layer in existing.values()):
        counts['skipped_size_conflicts'] += 1
        return {}
    for suffix in SUFFIXES:
        if suffix not in existing and stem+suffix in stack.sources:
            if png_size(stack.read(stem+suffix)) != (w, h):
                counts['skipped_native_size_conflicts'] += 1
                return {}
    r, g, b, a = pixels.astype(np.float32).transpose(2, 0, 1)
    lum = (54*r + 183*g + 19*b) / 256
    out = {}
    if '_n.png' in missing:
        out['_n.png'] = pnglib.encode(w, h, normals(ns, name, lum, a).tobytes())
    if '_s.png' in missing or prior is not None:
        spec = specular(ns, name, pixels, lum, a)
        if prior is not None:
            spec[:, :, 2:] = prior[:, :, 2:]
            counts['chisel_empty_surfaces_filled'] += 1
        out['_s.png'] = pnglib.encode(w, h, spec.tobytes())
    if missing:
        counts['generated_' + ns + '_maps'] += len(missing)
        counts['generated_maps'] += len(missing)
        if png_size(raw) != (w, h):
            counts['stable_animation_surfaces'] += 1
    return out
