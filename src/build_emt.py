"""Create a local EMT running face from the user's own S2X standby texture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from build_emissive import EMT_PATCH
from build_v2 import AUTHOR, put
from fill_maps import EMT_FRONT
import pnglib


S2X = 'Modernity-32x-S2X-v2.zip'
IDLE_SHA256 = 'c09f88fff39ec7c2062967d92aff89de3349979b2c08124aaae7fd04fe5f37cb'


def running_face(standby):
    w, h, rgba = pnglib.decode(standby)
    if (w, h) != (32, 32) or not rgba or hashlib.sha256(rgba).hexdigest() != IDLE_SHA256:
        raise ValueError('Unrecognized S2X standby face. Check the display layout first.')
    pixels = np.frombuffer(rgba, dtype=np.uint8).reshape(32, 32, 4).copy()
    # Two-pixel cells on the original screen. Keep the bezel and teeth untouched.
    colors = [(47, 35, 76), (84, 59, 125), (162, 112, 241),
              (220, 194, 255), (255, 218, 100)]
    display = np.array([[0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                        [0, 3, 2, 2, 1, 1, 0, 4, 4, 0],
                        [0, 2, 2, 1, 1, 1, 0, 4, 4, 0],
                        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]])
    pixels[4:12, 6:26, :3] = np.asarray(colors)[display].repeat(2, 0).repeat(2, 1)
    return pnglib.encode(w, h, pixels.tobytes())


def build(root, dest):
    with ZipFile(root / 'resourcepacks' / S2X) as source:
        key = EMT_FRONT + 'active.png'
        if key in source.namelist():
            raise ValueError('S2X already has an active face. Review before overriding.')
        active = running_face(source.read(EMT_FRONT+'.png'))
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / EMT_PATCH
    meta = {'pack': {'pack_format': 1, 'author': AUTHOR,
                     'description': f'EMT S2X | Ethereal Macerator\nLocal 1.0 | {AUTHOR}'}}
    with ZipFile(path, 'w') as patch:
        put(patch, 'pack.mcmeta', json.dumps(meta))
        put(patch, key, active)
    print('Local use only:', path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(os.getenv('GTNH_ROOT', '.')))
    parser.add_argument('--dest', type=Path, default=Path('build/local'))
    args = parser.parse_args()
    build(args.root, args.dest)
