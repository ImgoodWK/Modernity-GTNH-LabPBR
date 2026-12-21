"""Build missing LabPBR layers from the installed block albedos, never copy them."""
from io import BytesIO
import json
from pathlib import Path
import re
import struct

import numpy as np
from PIL import Image

from finishes import chisel_dielectric, dielectric, finish
import pnglib

SUFFIXES = ('_n.png', '_s.png')
SKIP_NAMESPACES = {'harvestcraft', 'bpp'}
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

# Only these reviewed sprites have a useful frame-independent surface.
# Their coloured albedos keep animating. A changing silhouette disqualifies them.
STATIC_SURFACES = {
    'ae2thing': {'part_universal_export', 'part_universal_import', 'part_universal_storage'},
    'biomesoplenty': {'christmaslights'},
    'botania': {'bifrostpermpane'},
    'buildcrafttransport': {'gates/gate_expansion_pulsar'},
    'enderio': {f'liquidconduit{tier}ender' for tier in
                ('cosmic', 'fluxed', 'prismaticnaquadah', 'transcendent')},
    'myctmlib': {'ae2/molecular_assembler_lights'},
    'opencomputers': {'adapteron', 'assemblersideassembling', 'chargersideon',
                      'disassemblersideon', 'disassemblertopon', 'geolyzertopon',
                      'powerdistributorsideon'},
    'thaumcraft': {'candle'},
    'thaumicexploration': {'candle'},
    'chisel': {'algal/algal_lamp', 'bone/withered_skull_lit-side',
               'calcite/calcite_lamp'},
    'ae2fc': {'fluid_annihilation_plane_on', 'fluid_formation_plane_on',
              'fluid_packet_decoder'},
    'gtswn': {'me_network_quantum_node_opaque', 'matrix_input_center',
              'matrix/fluid/center', 'matrix/fluid_mirror/center', 'matrix/item_mirror/center'},
    'cropsnh': {'tileentities/machines/crop_breeder/overlay_crop_breeder_front_active',
                'tileentities/machines/crop_synthesizer/overlay_crop_synthesizer_front_active',
                'tileentities/machines/crop_synthesizer/overlay_crop_synthesizer_front_active_glow'},
    'galaxyspace': {'overworld/machine_water_input'},
    'gtsr': {'hub_frame_receive', 'hub_frame_send', 'hub_frame_unbound',
             'mtelargesolaroverpressurearray_on', 'mtesingularitydrillinghub_off',
             'mtesingularitydrillinghub_on', 'mtesingularitydrillingnode_on',
             'mtesingularityminernode_on', 'mtesteamsingularityentangler_off',
             'critical/fluid_manifold', 'critical/phase_lattice'},
    'gregtech': {'iconsets/machine_casing_qft_coil_ctm',
                 'iconsets/machine_coil_hypogen_ctm',
                 'iconsets/machine_coil_hypogen_background_ctm',
                 'iconsets/machine_coil_hypogen_foreground_ctm',
                 'iconsets/machine_casing_pipe_infinity',
                 'iconsets/machine_casing_pipe_spacetime',
                 'iconsets/overlay_front_mass_solidifier_glow',
                 'iconsets/overlay_front_multi_latex_glow'} |
                {f'materialicons/custom/tst_{alloy}/{part}_overlay'
                 for alloy in ('axonis', 'axonium')
                 for part in ('block1', 'block2', 'block3', 'block4', 'block5', 'block6', 'sheetmetal')},
    'miscutils': {'tileentities/machine_casing_qft_coil_ctm'},
    'minecraft': {'lantern', 'soul_lantern'},
    'railcraft': {'signal.switch.routing'},
}

STABLE_FAMILIES = {
    'gtswn': re.compile(r'matrix/(?:(?:fluid|item)(?:_mirror)?/)?(?:bridge|transition)_\d+'),
    'structura': re.compile(r'ctm_edge_(?:breath|flow|pulse)_(?:thin|thick)/\d+/\d+'),
}

# Legacy Full stored empty R/G for these non-luminous hardware surfaces.
# Keep the original blue and alpha channels and exclude active state masks.
HARDWARE = {
    'tectech': {'blockquantumglass', 'blockquantumglass_ctm', 'turretbaseem',
                'blockspatiallytranscendentgravitationallens',
                'blockspatiallytranscendentgravitationallens_ctm'},
    'miscutils': {'tileentities/machine_casing_centrifuge',
                  'tileentities/machine_casing_centrifuge_ctm',
                  'tileentities/machine_casing_fluid_incoloy_ds',
                  'iconsets/machine_casing_fusion_glass_ultra', 'blockstaballoy',
                  'tileentities/cover_crafting', 'tileentities/cover_redstone_conductor'},
}

# Reviewed solid GT++ surfaces in legacy Full. Use conservative dielectric
# values for painted and stone panels. Glow and redstone masks are excluded.
GT_PLUS_FINISHES = (
    (re.compile(r'tileentities/decayableschest_(bottom|side|top)'), (105, 14)),
    (re.compile(r'tileentities/sewer_(adv_)?(sides|top)'), (76, 10)),
    (re.compile(r'tileentities/dirt_podzol_top'), (34, 8)),
    (re.compile(r'blockstone|compressed/netherrack[1-3]'), (48, 10)),
    (re.compile(r'compressed/obsidian([1-5]|_invert)'), (138, 13)),
    (re.compile(r'fuel/block(cactus|sugar)(charcoal|coke)[0-5]'), (37, 9)),
    (re.compile(r'metro/texture_stone_red_[ab](_ctm)?'), (72, 11)),
    (re.compile(r'metro/texture_tech_(panel_)?[abcdh](_ctm)?'), (110, 13)),
    (re.compile(r'qft/(cosmicfabricmanipulator|infinityinfusedmanipulator|'
                r'spacetimecontinuumripper)static'), (130, 255)),
    (re.compile(r'redox/redox[1-6]'), (113, 13)),
    (re.compile(r'workbench|tileentities/log_acacia_top|trees/logs/log_(pine|rainforest)(_top)?'),
     (51, 9)),
)


def gt_plus_finish(name):
    return next((value for pattern, value in GT_PLUS_FINISHES if pattern.fullmatch(name)), None)


def stable_sprite(ns, name):
    return (name in STATIC_SURFACES.get(ns, ()) or
            ns in STABLE_FAMILIES and bool(STABLE_FAMILIES[ns].fullmatch(name)))


def marking(ns, name):
    return ((ns == 'modernmarkings' and name.startswith('marking_'))
            or (ns == 'roadstuff' and name.startswith('sign/'))
            or (ns == 'botany' and name.startswith('ceramic/letter'))
            or (ns == 'extratrees' and name.startswith(('glass/letter', 'patterns/letter')))
            or (ns == 'structura' and re.fullmatch(r'(?:c_)?mark(?:_thin|_thick)?/\d+', name))
            or (ns == 'projectred' and name.startswith('fabrication/')
                and ('/surface/' in name or re.search(r'/conn\d+$', name)))
            or (ns == 'gtsr' and name.startswith('critical/v2/ctm/') and '/mask_' in name
                and name.endswith(('_emission', '_emission_frozen'))))


def eligible(ns, name):
    """Match the relative sprite name, without its extension or namespace."""
    if stable_sprite(ns, name) or marking(ns, name):
        return True
    if ns == 'miscutils' and gt_plus_finish(name):
        return True
    if ns == 'cropsnh':
        return name.startswith(('tileentities/machines/crop_breeder/overlay_crop_breeder_front',
                                'tileentities/machines/crop_synthesizer/overlay_crop_synthesizer_front'))
    if ns in SKIP_NAMESPACES or ns == 'modernmarkings' or FLUID.search(name) or 'particle' in name:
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
    if ns == 'structura' and (name.startswith(('icon_', 'mark', 'c_mark'))
                              or '/mark_empty/' in name):
        # Block-surface, carve and connection-mask tiles are individual
        # albedo sprites. Skip inventory icons and empty marker templates.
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


def oversized_seamlab(stem, stack):
    """SeamLab 1.0 ships 4x companions on eight static panel sprites."""
    if not re.fullmatch(r'assets/seamlab/textures/blocks/(?:caster22|control|mirrorXY|mirrorY)(?:_ctm)?', stem):
        return False
    source = stack.sources.get(stem+'.png')
    if not isinstance(source, Path) or source.name != 'seamlab-1.0.jar':
        return False
    if not all(stack.sources.get(stem+s) == source for s in SUFFIXES):
        return False
    edge = 128 if stem.endswith('_ctm') else 64
    return (png_size(stack.read(stem+'.png')) == (edge, edge)
            and all(png_size(stack.read(stem+s)) == (4*edge, 4*edge) for s in SUFFIXES))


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
        if (any(stem + suffix not in stack.sources for suffix in SUFFIXES)
                or oversized_seamlab(stem, stack)):
            yield stem


def material_profile(ns, name):
    """Return smoothness and LabPBR F0 for a lower-case sprite name."""
    if ns == 'seamlab':
        return 137, 76
    if marking(ns, name):
        return (114, 10) if name.startswith('glass/') else (60, 9)
    if ns == 'tectech' and name in HARDWARE[ns]:
        return (120, 255) if name == 'turretbaseem' else (191, 10)
    if ns == 'miscutils' and (surface := gt_plus_finish(name)):
        return surface
    if ns == 'miscutils' and name in HARDWARE[ns] and 'glass' not in name:
        if 'cover' in name:
            return 97, 12
        return 131, 255
    if ns == 'botania' and name == 'bifrostpermpane':
        return 186, 10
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
            if not stable_sprite(ns, name):
                return None
            # GT's reviewed coils and spacetime pipes use up to 128 frames.
            # The same silhouette check below applies to every frame.
            long_gt = ns in ('gregtech', 'miscutils') and name.startswith(
                ('iconsets/machine_', 'tileentities/machine_'))
            if h > (128 if long_gt else 48)*w:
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


def connected_sprites(stack):
    """Find compact MyCTMLib sheets with an explicit link and 2:1 scale."""
    result = set()
    for path in stack.sources:
        if '/textures/blocks/' not in path or not path.endswith('.png.mcmeta'):
            continue
        stem = path[:-11]
        if stem.startswith('assets/minecraft/') or stem+'_ctm.png' not in stack.sources:
            continue
        try:
            connection = json.loads(stack.read(path))['myctmlib']['connection']
        except (ValueError, KeyError, TypeError):
            continue
        ns, name = stem[7:].split('/textures/blocks/', 1)
        if not isinstance(connection, str):
            continue
        domain, _, sprite = connection.partition(':')
        if domain.lower() != ns or sprite != name+'_ctm':
            continue
        base = stack.read(stem+'.png')
        if not base:
            continue
        w, h = png_size(base)
        if w == h and png_size(stack.read(stem+'_ctm.png')) == (2*w, 2*w):
            result.update((stem, stem+'_ctm'))
    return result


def frames(stack, stem, width):
    """Read complete square frames only. Reject unknown layouts."""
    raw = stack.read(stem+'.png')
    if not raw:
        return None
    w, h = png_size(raw)
    if w != width or h % w or h > 128*w:
        return None
    if h > w:
        try:
            meta = stack.read(stem+'.png.mcmeta')
            anim = json.loads(re.sub(rb',\s*([}\]])', rb'\1', meta))['animation']
            if anim.get('width', w) != w or anim.get('height', w) != w:
                return None
        except (ValueError, KeyError, TypeError, AttributeError):
            return None
    with Image.open(BytesIO(raw)) as im:
        return np.asarray(im.convert('RGBA')).reshape(-1, w, w, 4)


def surface_normal(pixels, strength):
    r, g, b, alpha = pixels.astype(np.float32).transpose(2, 0, 1)
    return normal_pixels((54*r + 183*g + 19*b) / 256, alpha, strength)


def coil_layers(stem, stack, layers, counts):
    """Use the median 64px surface while the original coil colours animate."""
    if stem+'.png' not in stack.sources:
        counts['preserved_coil_fallbacks'] += len(set().union(*layers.values()))
        return
    strip = frames(stack, stem, 64)
    if strip is None or np.any(strip[:, :, :, 3] != strip[0, :, :, 3]):
        raise ValueError('Unsupported CoilHD layout or changing silhouette: '+stem)
    n = surface_normal(np.median(strip, axis=0), .34)
    for layer in layers.values():
        if '_n.png' in layer:
            layer['_n.png'] = pnglib.encode(64, 64, n.tobytes())
        if '_s.png' in layer:
            with Image.open(BytesIO(layer['_s.png'])) as im:
                spec = im.convert('RGBA')
                tile = spec.crop((0, 0, im.width, im.width)).resize((64, 64), Image.Resampling.NEAREST)
                layer['_s.png'] = pnglib.encode(64, 64, tile.tobytes())
    counts['coil_hd_sprites'] += 1


CONTROLLERS = 'assets/miscutils/textures/blocks/iconsets/controllerFaces/'
EMT_FRONT = 'assets/emt/textures/blocks/machines/etherealmaceratorfront'


def macerator_layers(layers):
    """Both EMT designs have a recessed screen and a lower intake in common."""
    height = np.full((32, 32), 130, dtype=np.float32)
    height[2:30, 2:30] = 170
    height[4:12, 6:26] = 108
    height[18:28, 6:26] = 78
    normal = normal_pixels(height, np.full_like(height, 255), .24)
    spec = np.full((32, 32, 4), (99, 12, 0, 0), dtype=np.uint8)
    spec[4:12, 6:26, :2] = (147, 10)
    spec[18:28, 6:26, :2] = (65, 10)
    layers['Normals']['_n.png'] = pnglib.encode(32, 32, normal.tobytes())
    layers['Normals']['_s.png'] = pnglib.encode(32, 32, spec.tobytes())


def controller_layers(stem, stack, layers, counts):
    """Match controller lights to S2X and share relief on matching faces."""
    if stem in (EMT_FRONT, EMT_FRONT+'active'):
        if not all((raw := stack.read(face+'.png')) and png_size(raw) == (32, 32)
                   for face in (EMT_FRONT, EMT_FRONT+'active')):
            return False
        macerator_layers(layers)
        counts['emt_shared_faces'] += 1
        return True
    if not stem.startswith(CONTROLLERS):
        return False
    face = stem.removesuffix('Glow')
    active = face.endswith('Active')
    idle = face.removesuffix('Active')
    pixels = frames(stack, stem, 32)
    if pixels is None:
        return False
    if stem.endswith('Glow'):
        if 'Emissive' not in layers:
            return False
        # A glow overlay is itself alpha-tested on each frame. Include all
        # lamp positions and clear the legacy mask on blank standby sprites.
        lamps = pixels[:, :, :, 3].max(axis=0) >= 32
        spec = np.zeros((32, 32, 4), dtype=np.uint8)
        spec[lamps, 3] = 235
        layers['Emissive']['_s.png'] = pnglib.encode(32, 32, spec.tobytes())
        counts['controller_glow_masks' if lamps.any() else 'controller_blank_glows'] += 1
        return True
    base = frames(stack, idle, 32)
    running = frames(stack, idle+'Active', 32)
    glow = frames(stack, idle+'ActiveGlow', 32)
    # Only share a static surface on four-frame panels with an identical
    # silhouette and fixed lamp locations. Animated displays keep their maps.
    if (base is None or running is None or glow is None
            or (len(base), len(running), len(glow)) != (1, 4, 4)
            or np.any(running[:, :, :, 3] != base[0, :, :, 3])
            or np.any(glow[:, :, :, 3] != glow[0, :, :, 3])):
        return False
    visible = base[0, :, :, 3] >= 32
    lamps = (glow[0, :, :, 3] >= 32) & visible
    if not lamps.any():
        return False
    normal = surface_normal(base[0], .30)
    spec = np.zeros_like(base[0])
    spec[visible, :2] = (95, 12)
    spec[lamps, :2] = (140, 10)
    layers['Normals']['_n.png'] = pnglib.encode(32, 32, normal.tobytes())
    for layer in layers.values():
        if '_s.png' in layer:
            layer['_s.png'] = pnglib.encode(32, 32, spec.tobytes())
    if active:
        # GTNL renders the main face directly, without a separate Glow pass.
        spec[lamps, 3] = 218
        layers.setdefault('Emissive', {})['_s.png'] = pnglib.encode(32, 32, spec.tobytes())
        counts['controller_shared_surfaces'] += 1
    return True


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


def normals(ns, name, lum, alpha, connected=False):
    h, w = lum.shape
    strength = .19 if 'glass' in name else .42
    if marking(ns, name):
        strength = .12
    if ns == 'railcraft' and (name.endswith('.gauge') or name in ('glass', 'tracks/track.locking')):
        step = min(w, h)
    elif ((ns == 'chisel' and name.endswith('-ctm') or ns == 'seamlab' and name.endswith('_ctm')
           or (connected or ns in ('gregtech', 'miscutils', 'tectech')) and name.endswith('_ctm'))
          and w == h and w % 2 == 0):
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
    connected = stem in getattr(stack, 'connected', ())
    force_ctm_normal = ('_n.png' in existing and (connected or
                        ns in ('gregtech', 'miscutils', 'tectech') and name.endswith('_ctm')
                        and stable_sprite(ns, name)))
    if force_ctm_normal:
        missing.add('_n.png')
    # Generate fresh maps from the panel base only. Never alter the client jar.
    undersized_base = not existing and oversized_seamlab(stem, stack)
    if undersized_base:
        missing = set(SUFFIXES)
    # Many legacy Chisel files and some GT hardware have empty R/G.
    # Fill those channels only, leaving all authored masks and B/A intact.
    prior = None
    repair = (ns == 'chisel' or name in HARDWARE.get(ns, ())
              or ns == 'miscutils' and gt_plus_finish(name))
    if repair and '_s.png' in existing:
        with Image.open(BytesIO(existing['_s.png'])) as im:
            data = np.asarray(im.convert('RGBA'))
            raw_base = stack.read(stem+'.png')
            if (not data[:, :, :2].any() and raw_base
                    and (ns == 'chisel' or not data[:, :, 3].any())
                    and b'"animation"' not in (stack.read(stem+'.png.mcmeta') or b'')
                    and png_size(raw_base) == (data.shape[1], data.shape[0])):
                prior = data
    if (not missing and prior is None) or not eligible(ns, name):
        return {}
    base = stem + '.png'
    raw = stack.read(base)
    if not raw:
        return {}
    pixels = source_pixels(ns, name, raw, stack.read(base+'.mcmeta'), existing)
    # S2X blanks the UV lamp. Its original, same-size mod sprite is also
    # the source for the existing emissive mask and the legacy normal.
    if (ns == 'floodlights' and name == 'tileuvlight' and pixels is not None
            and not pixels[:, :, 3].any() and missing == {'_n.png'} and '_s.png' in existing):
        native = stack.read_from(stack.native.get(base), base)
        if native and png_size(native) == png_size(raw) == (32, 32):
            pixels = source_pixels(ns, name, native, None, existing)
    if pixels is None or pixels[:, :, 3].max() < 12:
        return {}
    h, w = pixels.shape[:2]
    if any(png_size(layer) != (w, h) for layer in existing.values()):
        counts['skipped_size_conflicts'] += 1
        return {}
    for suffix in SUFFIXES:
        if suffix not in existing and suffix not in missing and stem+suffix in stack.sources:
            if png_size(stack.read(stem+suffix)) != (w, h):
                counts['skipped_native_size_conflicts'] += 1
                return {}
    r, g, b, a = pixels.astype(np.float32).transpose(2, 0, 1)
    lum = (54*r + 183*g + 19*b) / 256
    out = {}
    if '_n.png' in missing:
        out['_n.png'] = pnglib.encode(w, h, normals(ns, name, lum, a, connected).tobytes())
    if '_s.png' in missing or prior is not None:
        spec = specular(ns, name, pixels, lum, a)
        if prior is not None:
            spec[:, :, 2:] = prior[:, :, 2:]
            counts[ns+'_empty_surfaces_filled'] += 1
        out['_s.png'] = pnglib.encode(w, h, spec.tobytes())
    if missing:
        if undersized_base:
            counts['seamlab_size_repairs'] += 1
        if force_ctm_normal:
            counts['ctm_normals_repaired' if name.endswith('_ctm') else 'ctm_bases_repaired'] += 1
        counts['generated_' + ns + '_maps'] += len(missing)
        counts['generated_maps'] += len(missing)
        if png_size(raw) != (w, h):
            counts['stable_animation_surfaces'] += 1
    return out
