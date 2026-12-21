"""Small offline regression tests. No instance or game files needed."""
from collections import Counter
from io import BytesIO
from pathlib import Path
from unittest import TestCase, main

import numpy as np
from PIL import Image

from fill_maps import candidates, eligible, generated, normals, oversized_seamlab, source_pixels
from fill_maps import CONTROLLERS, coil_layers, connected_sprites, controller_layers
from build_emt import EMT_FRONT, running_face
from qa_v2 import check_states
from compatibility import paired, reason
import pnglib


def png(pixels):
    h, w = pixels.shape[:2]
    return pnglib.encode(w, h, pixels.tobytes())


class LocalImages:
    def __init__(self, sources):
        self.sources = sources

    def read(self, name):
        return self.sources.get(name)


class CoverageTests(TestCase):
    def test_active_state_sources_and_width(self):
        base = 'assets/test/textures/blocks/machine'
        idle, active = base+'_GLOW.png', base+'_ACTIVE_GLOW.png'
        sprites = LocalImages({idle: Path('mod.jar'), active: Path('mod.jar')})
        tex = {idle: png(np.zeros((32, 32, 4), np.uint8)),
               active: png(np.zeros((128, 32, 4), np.uint8))}
        sprites.read = tex.get
        stats = check_states(sprites, {})
        self.assertEqual((stats['state_pairs'], stats['state_pairs_with_both_maps']), (1, 0))
        sprites.sources[active] = Path('overlay.zip')
        with self.assertRaisesRegex(AssertionError, 'Mixed state sources'):
            check_states(sprites, {})
        sprites.sources[active] = Path('mod.jar')
        tex[active] = png(np.zeros((128, 16, 4), np.uint8))
        with self.assertRaises(AssertionError):
            check_states(sprites, {})

    def test_macerator_uses_shared_relief_and_rejects_unknown_albedo(self):
        data = png(np.full((32, 32, 4), 255, np.uint8))
        stems = [EMT_FRONT, EMT_FRONT+'active']
        stack = LocalImages({stem+'.png': data for stem in stems})
        outputs = []
        for stem in stems:
            layers = {'Normals': {}}
            self.assertTrue(controller_layers(stem, stack, layers, Counter()))
            outputs.append(layers['Normals'])
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(set(outputs[0]), {'_n.png', '_s.png'})
        with self.assertRaises(ValueError):
            running_face(data)

    def test_selection(self):
        for ns, name in [('chisel', 'line-marking/yellow-center'), ('ae2fc', 'fluid_interface'),
                         ('gtswn', 'matrix/fluid/center'), ('stevescarts', 'liquid_manager_top'),
                         ('projectred', 'fabrication/alloywire/conn12'),
                         ('gtswn', 'matrix/bridge_1'), ('modernmarkings', 'marking_letter_n'),
                         ('roadstuff', 'sign/misc/misc3'), ('extratrees', 'glass/lettera.0')]:
            self.assertTrue(eligible(ns, name), (ns, name))
        for ns, name in [('cropsnh', 'crop/wheat/0'), ('modernmarkings', 'wall/a'),
                         ('projectred', 'world/lily/lily_1'),
                         ('gtswn', 'matrix/fluid/other'), ('chisel', 'lava_flow'),
                         ('chisel', 'holystone/particles/star'), ('miscutils', 'fluids/honey')]:
            self.assertFalse(eligible(ns, name), (ns, name))

    def test_structura_static_surface_families(self):
        for name in ('carve/p0101l_h', 'edge_thin/node_base/1',
                     'edge_thick/seam_panel/1', 'mark/0', 'c_mark_thick/10'):
            self.assertTrue(eligible('structura', name), name)
        for name in ('icon_carbon_panel_ramp14', 'mark/empty', 'c_mark_empty'):
            self.assertFalse(eligible('structura', name), name)
        for name in ('ctm_edge_thin/1/2', 'c_ctm_edge/1/0'):
            self.assertTrue(eligible('structura', name), name)

    def test_compass_suffixes(self):
        stem = 'assets/automagy/textures/blocks/blockVisReader'
        sides = {stem+'_'+side for side in 'nesw'}
        stack = LocalImages({key+'.png': b'' for key in sides})
        self.assertEqual(set(candidates(stack)), sides)
        stack.sources[stem+'.png'] = b''
        self.assertEqual(set(candidates(stack)), {stem+'_e', stem+'_w'})

    def test_letter_bases_and_companions_are_distinct(self):
        stem = 'assets/modernmarkings/textures/blocks/marking_letter_'
        letters = {stem+letter+'.png' for letter in 'abcdefghijklmnopqrstuvwxyz'}
        sources = {key: b'' for key in letters}
        self.assertEqual(set(candidates(LocalImages(sources))), {k[:-4] for k in letters})
        companions = {stem+'n_n.png', stem+'n_s.png', stem+'s_n.png'}
        self.assertEqual(paired(letters, companions), {stem+'n.png'})

    def test_manifest_reasons(self):
        self.assertIn('地狱火', reason('miscutils', 'hellfire/blockHellFire_layer_0',
                                      ('alpha', 32, 480)))
        self.assertIn('全透明', reason('gregtech', 'void', ('blank', 16, 16)))
        self.assertIn('双帧', reason('gtnhintergalactic', 'spaceElevator/cable/CableLightBlinking1',
                                     ('alpha', 16, 32)))

    def test_seamlab_repair_requires_oversized_pair_from_the_original_mod(self):
        stem = 'assets/seamlab/textures/blocks/mirrorXY'
        base = np.full((64, 64, 4), 255, dtype='uint8')
        big = png(np.repeat(np.repeat(base, 4, axis=0), 4, axis=1))
        data = {stem+'.png': png(base), stem+'_n.png': big, stem+'_s.png': big}
        stack = LocalImages(dict.fromkeys(data, Path('mods/seamlab-1.0.jar')))
        stack.read = data.get
        self.assertIn(stem, set(candidates(stack)))
        layers = generated(stem, stack, {}, Counter())
        self.assertEqual(set(layers), {'_n.png', '_s.png'})
        for layer in layers.values():
            with Image.open(BytesIO(layer)) as im:
                self.assertEqual(im.size, (64, 64))
        data[stem+'_n.png'] = png(base)
        self.assertFalse(oversized_seamlab(stem, stack))
        data[stem+'_n.png'] = big
        stack.sources[stem+'_s.png'] = Path('resourcepacks/override.zip')
        self.assertFalse(generated(stem, stack, {}, Counter()))

    def test_frame_independent_surface(self):
        strip = np.full((32, 16, 4), 255, dtype='uint8')
        strip[:16, :, :3] = 1
        def sample():
            return source_pixels('gtswn', 'matrix_input_center', png(strip),
                                 b'{"animation":{}}', {})
        pixels = sample()
        self.assertEqual(pixels.shape, (16, 16, 4))
        self.assertEqual(pixels[5, 5, 0], 128)
        strip[17, 2, 3] = 0
        self.assertIsNone(sample())

    def test_reviewed_frames_require_consistent_alpha_and_short_strip(self):
        for ns, name in [('gregtech', 'materialicons/custom/tst_axonium/block4_overlay'),
                         ('gtswn', 'matrix/fluid_mirror/transition_4'),
                         ('structura', 'ctm_edge_pulse_thick/1/0')]:
            strip = np.full((49*16, 16, 4), 255, dtype='uint8')
            def sample(frames):
                return source_pixels(ns, name, png(strip[:16*frames]), b'{"animation":{}}', {})
            self.assertIsNone(sample(49))
            self.assertEqual(sample(48).shape, (16, 16, 4))
            strip[-17, 3, 3] = 14
            self.assertIsNone(sample(48))

    def test_gt_hardware_retains_authored_channels_and_skips_lights(self):
        for ns, name in [('tectech', 'blockQuantumGlass'),
                         ('miscutils', 'TileEntities/MACHINE_CASING_CENTRIFUGE'),
                         ('miscutils', 'fuel/blockCactusCharcoal2'),
                         ('miscutils', 'metro/TEXTURE_TECH_A_ctm')]:
            stem = f'assets/{ns}/textures/blocks/{name}'
            base = np.full((16, 16, 4), 255, dtype='uint8')
            stack = LocalImages({stem+'.png': png(base), stem+'_n.png': png(base),
                                 stem+'.png.mcmeta': b'{"myctmlib":{"connection":"test_ctm"}}'})
            prior = np.zeros_like(base)
            prior[0, 0, 2] = 31
            result = generated(stem, stack, {'_s.png': png(prior)}, Counter())
            with Image.open(BytesIO(result['_s.png'])) as im:
                spec = np.asarray(im)
                np.testing.assert_array_equal(spec[:, :, 2:], prior[:, :, 2:])
                self.assertTrue(spec[:, :, :2].any())
            prior[0, 0, 3] = 254
            self.assertFalse(generated(stem, stack, {'_s.png': png(prior)}, Counter()))

    def test_sheet_seams_and_transparent_edges(self):
        lum = np.zeros((32, 32), dtype='f')
        lum[:16, :16] = 230
        alpha = np.full_like(lum, 255)
        normal = normals('chisel', 'glass/test-ctm', lum, alpha)
        self.assertTrue(np.all(normal[:, :, :2] == 128))
        alpha[:, 16:] = 0
        first = normals('chisel', 'glass/test', lum, alpha)
        lum[:, 16:] = 255
        np.testing.assert_array_equal(first, normals('chisel', 'glass/test', lum, alpha))

    def test_gt_ctm_normals_do_not_cross_atlas_quadrants(self):
        lum = np.zeros((32, 32), dtype='f')
        lum[:16, :16] = 230
        alpha = np.full_like(lum, 255)
        normal = normals('miscutils', 'tileentities/machine_casing_centrifuge_ctm', lum, alpha)
        self.assertTrue(np.all(normal[:16, :16, :2] == 128))
        self.assertTrue(np.all(normal[16:, 16:, :2] == 128))

    def test_rebuild_only_linked_static_ctm_and_keep_surface(self):
        stem = 'assets/goodgenerator/textures/blocks/rawCylinder'
        sheet = np.full((32, 32, 4), 255, dtype='uint8')
        sheet[:16, :16, :3] = 0
        stack = LocalImages({stem+'.png': png(sheet[:16, :16]), stem+'_ctm.png': png(sheet),
                             stem+'.png.mcmeta': b'{"myctmlib":{"connection":"GoodGenerator:rawCylinder_ctm"}}'})
        stack.connected = connected_sprites(stack)
        self.assertEqual(stack.connected, {stem, stem+'_ctm'})
        for key in stack.connected:
            prior = dict.fromkeys(('_n.png', '_s.png'), stack.read(key+'.png'))
            generated_maps = generated(key, stack, prior, Counter())
            self.assertEqual(set(generated_maps), {'_n.png'})
            with Image.open(BytesIO(generated_maps['_n.png'])) as im:
                self.assertTrue(np.all(np.asarray(im)[:, :, :2] == 128))
        stack.sources[stem+'.png.mcmeta'] = b'{"myctmlib":{"connection":"GoodGenerator:rawcylinder_ctm"}}'
        stack.connected = connected_sprites(stack)
        self.assertFalse(stack.connected)
        self.assertFalse(generated(stem+'_ctm', stack, prior, Counter()))
        stack.sources[stem+'.png'] = png(sheet[:, :16])
        stack.sources[stem+'.png.mcmeta'] = b'{"myctmlib":{"connection":"GoodGenerator:rawCylinder_ctm"}}'
        self.assertFalse(connected_sprites(stack))

    def test_controller_relief_and_light_masks(self):
        idle = CONTROLLERS+'industrialThermalCentrifuge'
        base = np.full((32, 32, 4), 255, dtype='uint8')
        lit = np.tile(base, (4, 1, 1))
        lit[::32, 1, :3] = (0, 240, 0)
        mask = np.zeros_like(lit)
        mask[::32, 1] = 255
        stack = LocalImages({idle+'.png': png(base), idle+'Active.png': png(lit),
                             idle+'Glow.png': png(np.zeros_like(base)), idle+'ActiveGlow.png': png(mask)})
        for key in (idle+'Active', idle+'ActiveGlow'):
            stack.sources[key+'.png.mcmeta'] = b'{"animation":{"frametime":2}}'
        def make(key):
            layers = {'Normals': {'_n.png': png(base), '_s.png': png(base)},
                      'Emissive': {'_s.png': png(base)}}
            self.assertTrue(controller_layers(key, stack, layers, Counter()))
            with Image.open(BytesIO(layers['Emissive']['_s.png'])) as im:
                return layers['Normals'], np.asarray(im)
        left, off = make(idle)
        right, on = make(idle+'Active')
        self.assertEqual(left, right)
        np.testing.assert_array_equal(off[:, :, :3], on[:, :, :3])
        self.assertFalse(off[:, :, 3].any())
        np.testing.assert_array_equal(on[:, :, 3] > 0, mask[:32, :, 3] > 0)
        self.assertFalse(make(idle+'Glow')[1].any())
        mask[32, 2] = 255
        stack.sources[idle+'ActiveGlow.png'] = png(mask)
        self.assertFalse(controller_layers(idle+'Active', stack, {}, Counter()))

    def test_coil_hd_frames_and_unavailable_fallback(self):
        stem = 'assets/gregtech/mcpatcher/ctm/coils/test/0'
        tile = png(np.full((16, 16, 4), (25, 255, 0, 0), dtype='uint8'))
        layer = {'Normals': {'_s.png': tile, '_n.png': tile}}
        stack = LocalImages({})
        coil_layers(stem, stack, layer, Counter())
        self.assertEqual(layer['Normals']['_n.png'], tile)
        strip = np.full((128, 64, 4), 255, dtype='uint8')
        stack.sources.update({stem+'.png': png(strip), stem+'.png.mcmeta': b'{"animation":{}}'})
        coil_layers(stem, stack, layer, Counter())
        for raw in layer['Normals'].values():
            with Image.open(BytesIO(raw)) as im:
                self.assertEqual(im.size, (64, 64))
        strip[65, 1, 3] = 0
        stack.sources[stem+'.png'] = png(strip)
        with self.assertRaises(ValueError):
            coil_layers(stem, stack, layer, Counter())

    def test_preserve_masks_and_native_map(self):
        stem = 'assets/chisel/textures/blocks/sheetmetal/plating'
        base = np.full((16, 16, 4), 255, dtype='uint8')
        prior = np.zeros_like(base)
        prior[1:3, 4:8, 2:] = (23, 209)
        stack = LocalImages({stem+'.png': png(base), stem+'_n.png': png(base)})
        result = generated(stem, stack, {'_s.png': png(prior)}, Counter())
        self.assertEqual(set(result), {'_s.png'})
        with Image.open(BytesIO(result['_s.png'])) as im:
            spec = np.asarray(im)
            np.testing.assert_array_equal(spec[:, :, 2:], prior[:, :, 2:])
            self.assertTrue(spec[:, :, :2].any())
        stack.sources[stem+'_n.png'] = png(base[:8, :8])
        self.assertFalse(generated(stem, stack, {}, Counter()))

    def test_repair_empty_static_surface_preserves_height_and_emission(self):
        stem = 'assets/chisel/textures/blocks/sheetmetal/casing'
        base = np.full((16, 16, 4), 255, dtype='uint8')
        prior = np.zeros_like(base)
        prior[:, :, 2] = np.arange(16, dtype='uint8')[:, None]
        prior[3:7, 4:9, 3] = 224
        native_normal = np.zeros_like(base)
        native_normal[:, :, :3] = (128, 128, 255)
        stack = LocalImages({stem+'.png': png(base), stem+'_n.png': png(native_normal)})
        result = generated(stem, stack, {'_s.png': png(prior)}, Counter())
        self.assertEqual(set(result), {'_s.png'})
        with Image.open(BytesIO(result['_s.png'])) as im:
            spec = np.asarray(im)
            np.testing.assert_array_equal(spec[:, :, 2:], prior[:, :, 2:])
            self.assertTrue(spec[:, :, :2].any())

    def test_do_not_repair_animated_or_dimension_mismatched_surface(self):
        stem = 'assets/chisel/textures/blocks/sheetmetal/casing'
        base = np.full((32, 16, 4), 255, dtype='uint8')
        prior = np.zeros((16, 16, 4), dtype='uint8')
        stack = LocalImages({stem+'.png': png(base), stem+'.png.mcmeta': b'{"animation":{}}'})
        self.assertFalse(generated(stem, stack, {'_s.png': png(prior)}, Counter()))

    def test_preserve_existing_empty_mod_surface_outside_reviewed_family(self):
        stem = 'assets/tectech/textures/blocks/blockQuantumStuff'
        base = np.full((16, 16, 4), 255, dtype='uint8')
        prior = np.zeros_like(base)
        prior[:, :, 3] = 254
        result = generated(stem, LocalImages({stem+'.png': png(base)}),
                           {'_s.png': png(prior)}, Counter())
        self.assertEqual(set(result), {'_n.png'})


if __name__ == '__main__':
    main()
