"""Synthetic vanilla masks and modular pack regression checks."""
from collections import Counter
from unittest import TestCase, main

import numpy as np

from vanilla import BASE, encode, material, pixels, refine


def sample(*colors):
    return np.array([[(*rgb, 255) if len(rgb) == 3 else rgb for rgb in colors]], dtype='uint8')


class VanillaTests(TestCase):
    def test_mineral_boundaries(self):
        face = sample((128, 128, 128), (235, 175, 15), (255, 185, 15, 0))
        smooth, reflect, emit = material('gold_ore', face)
        self.assertEqual(reflect.tolist(), [[10, 255, 0]])
        self.assertGreater(smooth[0, 1], smooth[0, 0])
        self.assertFalse(emit.any())
        crystal = sample((128, 128, 128), (35, 215, 194))
        self.assertEqual(material('diamond_ore', crystal)[1].tolist(), [[10, 31]])

    def test_powered_rail(self):
        face = sample((92, 77, 48), (156, 156, 156), (220, 174, 41), (212, 1, 2))
        _, reflect, emit = material('rail_golden_powered', face)
        self.assertEqual(reflect.tolist(), [[9, 255, 255, 12]])
        self.assertEqual(np.flatnonzero(emit).tolist(), [3])
        self.assertFalse(material('rail_golden', face)[2].any())

    def test_only_lit_accents_emit(self):
        face = sample((59, 32, 21), (230, 153, 74), (255, 216, 0, 0), (145, 145, 145))
        for name in ('redstone_lamp_on', 'furnace_front_on'):
            self.assertEqual(np.flatnonzero(material(name, face)[2]).tolist(), [1])
            self.assertFalse(material(name[:-2]+'off', face)[2].any())
        blank = encode(np.zeros_like(face))
        layers = {'Normals': {'_n.png': blank, '_s.png': blank}}
        result = refine(BASE+'redstone_lamp_on', layers, encode(face), Counter())
        alpha = pixels(result['_s.png'])[:, :, 3]
        self.assertEqual(np.flatnonzero((alpha > 0) & (alpha < 255)).tolist(), [1])
        self.assertFalse(pixels(layers['Normals']['_s.png'])[:, :, 3].any())
        self.assertEqual(result['_s.png'], layers['Emissive']['_s.png'])

    def test_effective_layer_and_protected_channels(self):
        face = sample((128, 128, 128), (235, 175, 15))
        original = sample((100, 142, 192, 95), (87, 132, 155, 42))
        overlay = sample((30, 10, 5, 0), (110, 255, 62, 0))
        layers = {'Normals': {'_n.png': encode(original), '_s.png': encode(np.zeros_like(face))},
                  'Metals': {'_s.png': encode(overlay)}}
        counts = Counter()
        result = refine(BASE+'gold_ore', layers, encode(face), counts)
        self.assertEqual(counts['vanilla_empty_surfaces_filled'], 0)
        np.testing.assert_array_equal(pixels(result['_n.png'])[:, :, 2:], original[:, :, 2:])
        np.testing.assert_array_equal(pixels(result['_s.png'])[:, :, 2:], overlay[:, :, 2:])
        self.assertLess(pixels(layers['Normals']['_s.png'])[0, 1, 1], 230)
        self.assertEqual(pixels(result['_s.png'])[0, 1, 1], 255)

    def test_glass_and_unstable_frames(self):
        face = np.full((8, 8, 4), 255, dtype='uint8')
        face[2:6, 2:6, 3] = 0
        empty = encode(np.zeros_like(face))
        layers = {'Normals': {'_n.png': empty, '_s.png': empty}}
        counts = Counter()
        result = refine(BASE+'glass', layers, encode(face), counts)
        self.assertEqual(counts['vanilla_empty_surfaces_filled'], 1)
        self.assertFalse(pixels(result['_s.png'])[2:6, 2:6, :2].any())
        self.assertTrue((pixels(result['_n.png'])[2:6, 2:6, :2] == 128).all())
        strip = np.concatenate([face, np.full_like(face, 255)])
        self.assertIsNone(refine(BASE+'command_block', layers, encode(strip), counts))
        self.assertIsNone(refine(BASE+'leaves_oak', layers, encode(face), counts))


if __name__ == '__main__':
    main()
