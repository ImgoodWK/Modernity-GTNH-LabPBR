"""Check the vanilla-only material pass against the previous Full archive."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from audit_coverage import index, inventory, write_csv
from build_v2 import PREFIX, SFX, VERSIONS, filename, input_dir
from vanilla import BASE, pixels


def status(pack, stem):
    n = stem + '_n.png' in pack.NameToInfo
    s = stem + '_s.png' in pack.NameToInfo
    return ('两层均缺', '仅高光', '仅法线', '两层齐全')[2*n+s]


def missing_group(name):
    if name.startswith(('water_', 'lava_')):
        return '水与熔岩'
    if name.startswith('fire_layer_'):
        return '火焰'
    if '_stage_' in name:
        return '作物阶段'
    if name.startswith(('flower_', 'double_plant_', 'sapling_', 'mushroom_')) or name in (
            'deadbush', 'fern', 'reeds', 'tallgrass', 'vine', 'waterlily'):
        return '植被与蘑菇'
    return '其他'


def emission(spec):
    # Zero and the reserved alpha value 255 both turn off shader emission.
    a = spec[:, :, 3]
    return np.where(a == 255, 0, a)


def audit(root, dest, baseline):
    client = root / (root.name + '.jar')
    paths = sorted(p for p in index(client) if p.startswith(BASE))
    totals, gaps, rows = Counter(), Counter(), []
    available = set(inventory(root, baseline)[0])
    with (ZipFile(client) as jar,
          ZipFile(input_dir(root) / (PREFIX+'Full-1.0.0.zip')) as v1,
          ZipFile(baseline) as old, ZipFile(dest / filename('Full')) as new):
        before = json.loads(old.read('pbr-build.json'))['version']
        info = json.loads(new.read('pbr-build.json'))
        assert info['version'] == VERSIONS['Full']
        old_crc, new_crc = ({f.filename: f.CRC for f in z.infolist()
                             if f.filename.endswith(SFX)} for z in (old, new))
        removed = old_crc.keys() - new_crc.keys()
        unsupported_removed = {k for k in removed if k[:-6]+'.png' in available}
        assert not unsupported_removed, f'Existing sprite maps removed: {sorted(unsupported_removed)[:5]}'
        changed = {k for k in old_crc.keys() & new_crc.keys() if old_crc[k] != new_crc[k]}
        vanilla_maps = {p[:-4]+s for p in paths for s in SFX}
        outside = changed - vanilla_maps
        if before == '2.1.0':
            assert not ((changed | removed | (new_crc.keys()-old_crc.keys())) & vanilla_maps), (
                '2.2 must preserve the vanilla pass from 2.1')
        for path in paths:
            stem, name = path[:-4], path[len(BASE):-4]
            raw = pixels(jar.read(path))
            opaque = raw.shape[0] == raw.shape[1] and raw[:, :, 3].min() == 255
            states = [status(z, stem) for z in (v1, old, new)]
            row = [name, *states, '是' if opaque else '否']
            totals['opaque_square'] += int(opaque)
            if states[-1] != '两层齐全':
                group = missing_group(name)
                rows.append([*row, '', '', '', '', '', group, path])
                gaps[group] += 1
                continue
            totals['paired'] += 1
            n1, s1 = (pixels(new.read(stem+'_n.png')), pixels(new.read(stem+'_s.png')))
            old_paired = status(old, stem) == '两层齐全'
            if old_paired:
                n0, s0 = (pixels(old.read(stem+'_n.png')), pixels(old.read(stem+'_s.png')))
                assert np.array_equal(n0[:, :, 2:], n1[:, :, 2:]), f'AO/height changed: {name}'
                assert np.array_equal(s0[:, :, 2], s1[:, :, 2]), f'Blue mask changed: {name}'
                empty0, empty1 = (not s[:, :, :2].any() for s in (s0, s1))
                normal = not np.array_equal(n0, n1)
                surface = not np.array_equal(s0[:, :, :2], s1[:, :, :2])
                light = not np.array_equal(emission(s0), emission(s1))
                assert not empty1 or empty0, f'Surface lost: {name}'
            else:
                empty0, empty1 = True, not s1[:, :, :2].any()
                normal, surface, light = True, not empty1, bool(emission(s1).any())
            totals['empty_before'] += empty0
            totals['empty_after'] += empty1
            totals['opaque_square_with_surface'] += int(opaque and not empty1)
            totals['normal_changes'] += normal
            totals['surface_changes'] += surface
            totals['vanilla_materials'] += normal or surface or light
            totals['vanilla_lights'] += light
            totals['vanilla_empty_surfaces_filled'] += empty0 and not empty1
            rows.append([*row, *('全零' if empty else '有值' for empty in (empty0, empty1)),
                         *('是' if b else '否' for b in (normal, surface, light)), '', path])
        assert totals['opaque_square_with_surface'] == totals['opaque_square']
        if before == '2.0.0':
            for key in ('vanilla_materials', 'vanilla_empty_surfaces_filled', 'vanilla_lights'):
                assert totals[key] == info['processing'][key], key
    write_csv(dest/'coverage_vanilla_1.7.10.csv',
              ['原版贴图', 'Full 1.0.0', 'Full '+before, 'Full '+info['version'],
               '客户端原图全不透明且方形', '旧版光滑度与反射通道', '新版光滑度与反射通道',
               '法线方向变化', '表面参数变化', '发光变化', '缺图分类', '资源路径'], rows)
    summary = dict(baseline=before, version=info['version'], total=len(paths),
                   paired_percent=round(100*totals['paired']/len(paths), 2),
                   missing=gaps, non_vanilla_changes=len(outside), removed_paths=len(removed), **totals)
    report = json.dumps(summary, indent=2, ensure_ascii=False)
    (dest/'coverage_vanilla_summary.json').write_text(report+'\n', encoding='utf-8')
    print(report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(os.getenv('GTNH_ROOT', '.')))
    parser.add_argument('--dest', type=Path, default=Path('dist'))
    parser.add_argument('--baseline', type=Path, default=Path('dist')/(PREFIX+'Full-2.0.0.zip'))
    args = parser.parse_args()
    audit(args.root, args.dest, args.baseline)
