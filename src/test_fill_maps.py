"""Small offline regression tests. No instance or game files needed."""
from collections import Counter
from io import BytesIO
from unittest import TestCase, main

import numpy as np
from PIL import Image

from fill_maps import candidates, eligible, generated, normals, source_pixels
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
    def test_selection(self):
        for ns, name in [('chisel', 'line-marking/yellow-center'), ('ae2fc', 'fluid_interface'),
                         ('gtswn', 'matrix/fluid/center'), ('stevescarts', 'liquid_manager_top')]:
            self.assertTrue(eligible(ns, name), (ns, name))
        for ns, name in [('cropsnh', 'crop/wheat/0'), ('modernmarkings', 'wall/a'),
                         ('projectred', 'fabrication/alloywire/conn12'),
                         ('gtswn', 'matrix/bridge_1'), ('chisel', 'lava_flow'),
                         ('chisel', 'holystone/particles/star'), ('roadstuff', 'sign/misc/misc3'),
                         ('extratrees', 'glass/lettera.0'), ('structura', 'ctm_edge_thin/1/2')]:
            self.assertFalse(eligible(ns, name), (ns, name))

    def test_compass_suffixes(self):
        stem = 'assets/automagy/textures/blocks/blockVisReader'
        sides = {stem+'_'+side for side in 'nesw'}
        stack = LocalImages({key+'.png': b'' for key in sides})
        self.assertEqual(set(candidates(stack)), sides)
        stack.sources[stem+'.png'] = b''
        self.assertEqual(set(candidates(stack)), {stem+'_e', stem+'_w'})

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


if __name__ == '__main__':
    main()
