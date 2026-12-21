"""Integrity, pairing and layering checks for the locally built v2 packs."""
import argparse
from contextlib import ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
import re
from zipfile import ZipFile

import numpy as np
from PIL import Image

from build_v2 import ART, AUTHOR, PREFIX, SFX, Stack, VERSIONS, filename, input_dir
from build_emt import EMT_FRONT, EMT_PATCH, S2X, running_face
from fill_maps import CONTROLLERS, frames, oversized_seamlab, png_size, source_pixels


def check_states(stack, entries):
    """Compare exact active/idle names, including glow pairs, across namespaces."""
    def origin(key):
        src = stack.sources[key]
        if isinstance(src, ZipFile):
            return Path(src.filename).name
        if src.suffix.lower() in ('.jar', '.zip'):
            return src.name
        return src.parents[len(Path(key).parts)-1].name

    total = paired = 0
    exceptions = {}
    for active in stack.sources:
        if '/textures/blocks/' not in active or not active.endswith('.png'):
            continue
        idle = re.sub(r'_?active(?=(?:_?glow)?\.png$)', '', active, flags=re.I)
        if active == idle or idle not in stack.sources:
            continue
        total += 1
        assert png_size(stack.read(active))[0] == png_size(stack.read(idle))[0], active
        if all(path[:-4]+s in entries or path[:-4]+s in stack.sources
               for path in (idle, active) for s in SFX):
            paired += 1
        sources = (origin(idle), origin(active))
        if sources[0] == sources[1]:
            continue
        if active == EMT_FRONT+'active.png' and sources[0] == S2X:
            for s in SFX:
                assert entries[EMT_FRONT+s] == entries[EMT_FRONT+'active'+s], active+s
            if sources[1] == EMT_PATCH:
                assert stack.read(active) == running_face(stack.read(idle)), active
                exceptions[active] = 'verified local S2X display'
                continue
            if sources[1] == 'EMT-1.7.27.jar':
                exceptions[active] = 'mixed designs, optional local patch absent'
                continue
        if (active == EMT_FRONT.removesuffix('front')+'topactive.png'
                and sources == (S2X, 'EMT-1.7.27.jar')):
            # BlockMachines registers only the idle top for both states.
            exceptions[active] = 'unregistered active top'
            continue
        raise AssertionError(f'Mixed state sources for {active}: {sources}')
    return dict(state_pairs=total, state_pairs_with_both_maps=paired,
                reviewed_sources=exceptions)


def check_coils(stack, old, entries, paths):
    hd = 0
    for stem in sorted({p[:-6] for p in paths}):
        if stem+'.png' not in stack.sources:
            for s in SFX:
                assert entries[stem+s] == old.read(stem+s), f'coil fallback changed: {stem}'
            continue
        strip = frames(stack, stem, 64)
        assert strip is not None, f'invalid CoilHD frame: {stem}'
        assert (strip[:, :, :, 3] == strip[0, :, :, 3]).all(), stem
        for s in SFX:
            assert png_size(entries[stem+s]) == (64, 64), f'coil size: {stem}'
        key = stem+'_s.png'
        with Image.open(BytesIO(old.read(key))) as src, Image.open(BytesIO(entries[key])) as dst:
            target = src.convert('RGBA').crop((0, 0, src.width, src.width))
            assert dst.tobytes() == target.resize((64, 64), Image.Resampling.NEAREST).tobytes(), key
        hd += 1
    return hd


def check_controllers(stack, entries):
    def pixels(key):
        with Image.open(BytesIO(entries[key])) as im:
            return np.asarray(im.convert('RGBA'))

    def emission(spec):
        return (spec[:, :, 3] > 0) & (spec[:, :, 3] < 255)

    faces = masks = shared = 0
    for key in sorted(stack.sources):
        if not (key.startswith(CONTROLLERS) and key.endswith('.png')):
            continue
        idle = key[:-4]
        if idle.endswith(('Active', 'Glow')) or key.endswith(SFX):
            continue
        active = idle+'Active'
        if active+'.png' not in stack.sources:
            continue
        faces += 1
        for stem in (idle, active, idle+'Glow', active+'Glow'):
            if stem+'.png' not in stack.sources:
                continue
            strip = frames(stack, stem, 32)
            assert strip is not None, f'expected S2X controller frames: {stem}'
            assert all(png_size(entries[stem+s]) == (32, 32) for s in SFX), stem
            if stem.endswith('Glow'):
                lamps = strip[:, :, :, 3].max(axis=0) >= 32
                assert np.array_equal(lamps, emission(pixels(stem+'_s.png'))), stem
                masks += 1
        standby = pixels(idle+'_s.png')
        running = pixels(active+'_s.png')
        if emission(running).any() or idle.endswith('industrialThermalCentrifuge'):
            assert entries[idle+'_n.png'] == entries[active+'_n.png'], idle
            assert np.array_equal(standby[:, :, :3], running[:, :, :3]), idle
            assert not emission(standby).any(), idle
            lamps = frames(stack, active+'Glow', 32)[:, :, :, 3] >= 32
            assert lamps.any() and np.all(lamps == emission(running)), active
            shared += 1
    return dict(controller_pairs=faces, controller_masks=masks, shared_faces=shared)


def check_new_maps(root, entries, added, old, fallbacks):
    """Verify new layers against the actual base image and any native companion."""
    with ExitStack() as context:
        stack = Stack(root, context)
        hd = check_coils(stack, old, entries, fallbacks)
        controls = check_controllers(stack, entries)
        controls.update(check_states(stack, entries))
        conflicts = {key for key in added.intersection(stack.sources)
                     if not oversized_seamlab(key[:-6], stack)}
        assert not conflicts, f'overwritten native maps: {sorted(conflicts)[:5]}'
        for stem in sorted({p[:-6] for p in added}):
            base = stem + '.png'
            raw = stack.read(base)
            assert raw, f'missing base: {base}'
            layers = {s: entries.get(stem+s) or stack.read(stem+s) for s in SFX}
            assert all(layers.values()), f'incomplete new pair: {stem}'
            dims = {png_size(data) for data in layers.values()}
            if dims != {png_size(raw)}:
                ns = stem.split('/')[1]
                name = stem.split('/textures/blocks/')[-1].lower()
                pixels = source_pixels(ns, name, raw, stack.read(base+'.mcmeta'), layers)
                assert pixels is not None and dims == {pixels.shape[1::-1]}, (
                    f'invalid frame dimensions: {stem}, {dims} vs {png_size(raw)}')
            if stem+'_s.png' in added:
                with Image.open(BytesIO(layers['_s.png'])) as im:
                    assert any(hi for _, hi in im.getextrema()[:2]), f'empty surface: {stem}'
        return hd, controls


def verify(root, dest):
    rp = input_dir(root)
    modules = {}
    for name in ('Normals', 'Metals', 'Emissive'):
        with ZipFile(dest / filename(name)) as z:
            modules[name] = {p: z.read(p) for p in z.namelist()
                             if p.endswith(('_n.png', '_s.png'))}

    results = {}
    icons = set()
    for name in VERSIONS:
        path = dest / filename(name)
        with ZipFile(path) as z:
            assert z.testzip() is None, f'corrupt archive: {path.name}'
            names = z.namelist()
            assert len(names) == len(set(names)), f'duplicate entry: {path.name}'
            assert 'pack.mcmeta' in names and 'pack.png' in names
            meta = json.loads(z.read('pack.mcmeta'))['pack']
            assert meta['pack_format'] == 1 and meta['author'] == AUTHOR
            assert all(token in meta['description'] for token in (name, AUTHOR, VERSIONS[name]))
            icon = z.read('pack.png')
            assert icon == (ART / f'icon-{name.lower()}.png').read_bytes()
            assert icon not in icons, 'duplicate cover'
            icons.add(icon)
            with Image.open(BytesIO(icon)) as im:
                assert im.size == (256, 256)
                im.verify()
            assert not any(p.endswith('.png') and not p.endswith(('_n.png', '_s.png', 'pack.png'))
                           for p in names), f'albedo included: {path.name}'
            report = json.loads(z.read('pbr-build.json'))
            assert report['version'] == VERSIONS[name]
            assert report['author'] == AUTHOR
            entries = {p: z.read(p) for p in names if p.endswith(SFX)}
            assert report['contains'] == {
                'normal': sum(p.endswith('_n.png') for p in entries),
                'specular': sum(p.endswith('_s.png') for p in entries),
            }, f'metadata count mismatch: {path.name}'
            if name == 'Full':
                merged = {}
                for layer in ('Normals', 'Metals', 'Emissive'):
                    merged.update(modules[layer])
                assert entries == merged, 'Full differs from the exact modular stack'
                old_path = rp / f'{PREFIX}Full-1.0.0.zip'
                with ZipFile(old_path) as old:
                    old_maps = {p for p in old.namelist() if p.endswith(('_n.png', '_s.png'))}
                    fallbacks = {p for p in old_maps if '/mcpatcher/ctm/coils/' in p}
                    added = entries.keys() - old_maps
                    hd, controls = check_new_maps(root, entries, added, old, fallbacks)
                lost = old_maps - entries.keys()
                assert not lost, f'{len(lost)} legacy maps lost: {sorted(lost)[:5]}'
                size = {}
                for p, data in entries.items():
                    with Image.open(BytesIO(data)) as im:
                        size.setdefault(p[:-6], {})[p[-6:-4]] = im.size
                        im.verify()
                paired = [layers for layers in size.values()
                          if '_n' in layers and '_s' in layers]
                mismatch = [(stem, maps) for stem, maps in size.items()
                            if '_n' in maps and '_s' in maps and maps['_n'] != maps['_s']]
                assert not mismatch, f'{len(mismatch)} normal/specular size mismatches'
                results['Full'] = {'bytes': path.stat().st_size, 'maps': len(entries),
                                   'old_maps': len(old_maps),
                                   'new_map_paths': len(added),
                                   'coil_hd_sprites': hd, **controls,
                                   'unchanged_coil_maps': len(fallbacks)-2*hd,
                                   'paired': len(paired), 'dimension_mismatches': 0}
            else:
                results[name] = {'bytes': path.stat().st_size, 'maps': len(entries)}
    print(json.dumps(results, indent=2))
    print('PASS archive CRC, unique entries, metadata, modular precedence, '
          'legacy coverage, native conflicts, new surfaces and paired image dimensions')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(os.getenv('GTNH_ROOT', '.')))
    parser.add_argument('--dest', type=Path, default=Path('dist'))
    args = parser.parse_args()
    verify(args.root, args.dest)
