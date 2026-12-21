"""Integrity, pairing and layering checks for the locally built v2 packs."""
import argparse
from contextlib import ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from build_v2 import ART, AUTHOR, PREFIX, SFX, Stack, VERSIONS, filename
from fill_maps import oversized_seamlab, png_size, source_pixels


def check_new_maps(root, entries, added):
    """Verify new layers against the actual base image and any native companion."""
    with ExitStack() as context:
        stack = Stack(root, context)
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


def verify(root, dest):
    rp = root / 'resourcepacks'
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
                    for p in fallbacks:
                        assert entries.get(p) == old.read(p), f'coil fallback changed: {p}'
                lost = old_maps - entries.keys()
                assert not lost, f'{len(lost)} legacy maps lost: {sorted(lost)[:5]}'
                added = entries.keys() - old_maps
                check_new_maps(root, entries, added)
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
                                   'unchanged_coil_maps': len(fallbacks),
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
