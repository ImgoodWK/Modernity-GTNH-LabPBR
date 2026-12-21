"""Offline GTNH 1.7.10 block atlas source inventory, using Pillow for alpha checks."""
import argparse
from collections import Counter, defaultdict
import csv
from io import BytesIO
import json
import os
from pathlib import Path
import re
from zipfile import ZipFile

from PIL import Image

from build_v2 import PREFIX, filename
from fill_maps import STATIC_SURFACES


BLOCK = re.compile(r'^assets/[^/]+/textures/blocks/.+\.png$')
SUFFIX = ('_n.png', '_s.png')


def index(source):
    if source.is_dir():
        return {p.relative_to(source).as_posix() for p in (source / 'assets').rglob('*.png')
                if p.is_file() and BLOCK.match(p.relative_to(source).as_posix())}
    with ZipFile(source) as z:
        return {name for name in z.namelist() if BLOCK.match(name)}


def inventory(root, full):
    options = (root/'options.txt').read_text(encoding='utf-8', errors='replace')
    active = json.loads(re.search(r'^resourcePacks:(\[.*\])', options, re.M)[1])
    client = root/(root.name + '.jar')
    if not client.exists():
        raise FileNotFoundError(client)
    active_jars = {p.resolve() for d in (root/'mods', root/'mods'/'1.7.10')
                   for p in d.glob('*') if p.is_file() and p.suffix.lower() in ('.jar', '.zip')}
    jars = sorted((p for p in (root/'mods').rglob('*')
                   if p.is_file() and p.suffix.lower() in ('.jar', '.zip')),
                  key=lambda p: p.as_posix().casefold())
    files = {}
    origin = set()
    vanilla = index(client)
    files.update(dict.fromkeys(vanilla, client))
    for p in jars:
        for key in index(p):
            origin.add(key)
            files.setdefault(key, p)
    installed = {}
    absent = []
    old = set()
    for name in active:
        source = root/'resourcepacks'/name
        if not source.exists():
            absent.append(name)
            continue
        entries = index(source)
        if name.startswith(PREFIX):
            old.update(k for k in entries if k.endswith(SUFFIX))
        else:
            installed.update(dict.fromkeys(entries, source))
    files.update(installed)
    release = index(full)
    if any(not k.endswith(SUFFIX) for k in release):
        raise ValueError('Full should contain only companions under textures/blocks')
    # N/S can also be a letter, a compass direction or part of an alloy name.
    # Only companion names with an exact base qualify. Do not fold case.
    native_maps = {k for k in files if k.endswith(SUFFIX) and k[:-6]+'.png' in files}
    bases = sorted(files.keys() - native_maps - old - release)
    facts = dict(active=active, unavailable=absent, mods=len(active_jars),
                 auxiliary_archives=len(set(p.resolve() for p in jars)-active_jars), client=client.name,
                 full=full.name, same_full_paths=old == release,
                 full_comparison_scope='exact block-directory companion paths',
                 vanilla_pngs=len(vanilla), jar_block_pngs=len(origin))
    return files, bases, native_maps | old, native_maps | release, release, facts, vanilla | origin


def read_bases(files, paths):
    by_file = defaultdict(list)
    for path in paths:
        by_file[files[path]].append(path)
    for source, keys in by_file.items():
        if source.is_dir():
            for key in keys:
                yield key, (source/key).read_bytes()
        else:
            with ZipFile(source) as z:
                for key in keys:
                    yield key, z.read(key)


def profile(files, paths):
    groups = {}
    for key, raw in read_bases(files, paths):
        with Image.open(BytesIO(raw)) as im:
            alpha = im.convert('RGBA').getchannel('A')
            lo, hi = alpha.getextrema()
            kind = 'blank' if not hi else 'opaque' if lo == 255 else 'alpha'
            groups[key] = (kind, *im.size)
    return groups


def category(ns, key):
    p = key.lower()
    if 'particle' in p:
        return '粒子'
    if ns == 'chisel' and p == 'brutalism/ecobrutalist_flowers':
        return '建筑装饰'
    if ns == 'gregtech' and p.startswith('fluids/'):
        return '流体'
    if ns == 'gtswn' and p.startswith('matrix/') and not p.endswith('/center'):
        return '矩阵动画序列'
    if ns == 'ae2fc' or ns == 'gtswn':
        return '接口、终端与网络'
    if ns == 'structura' and p.startswith(('ctm_', 'c_ctm_')):
        return '连接纹理遮罩'
    if ns == 'projectred' and ('/surface/' in p or re.search(r'/conn\d+$', p)):
        return '连接纹理遮罩'
    if ns == 'modernmarkings' or p.startswith(('sign/', 'ceramic/letter', 'glass/letter',
                                               'patterns/letter', 'line-marking/', 'marking_')):
        return '标记与告示'
    if ns == 'structura':
        return 'Structura 专用'
    if ns == 'cropsnh' and p.startswith('tileentities/machines/'):
        return '机器面板与状态层'
    if p.startswith(('fluids/', 'fluid/', 'liquids/', 'fluid.')) or re.search(
            r'[._](flowing|still|flow)$', p):
        return '流体'
    if (p.startswith(('crop/', 'crops/', 'saplings/', 'flowers/', 'pods/', 'plants/'))
            or ns in ('cropsnh', 'bpp') or re.search(
                r'crop_\d+|sapling|leaves|^flower_|^double_plant_|(?:^|[/_])stage_?\d+', p)):
        return '作物与植被'
    if p.startswith('inventory/') or p.startswith('itempart.'):
        return '物品或背包图候选'
    if 'glass' in p or p.startswith('ironpane/'):
        return '玻璃与窗格'
    if p.startswith('warning/'):
        return '标记与告示'
    if ns == 'gtnhintergalactic' and p.startswith('spaceelevator/cable/'):
        return '太空电梯灯光序列'
    if re.search(r'glow|light|emission|_bright|_status|_on$', p):
        return '发光与状态层候选'
    if any(t in p for t in ('wire', 'cable', 'pipe', 'rail', 'tracks/')):
        return '线缆、管道与轨道'
    return '其他'


def focus(ns, name):
    if ns == 'chisel' and not ('particles/' in name or name.endswith(('_flow', '_still'))):
        return 'Chisel 建筑与装饰'
    if ns == 'structura' and (name.startswith('node_') or
                              name.startswith(('cable_', 'conduit_')) and name.endswith('_cap')):
        return 'Structura 节点与端盖'
    if ns == 'gregtech' and name == 'iconsets/MACHINE_CASING_INSULATED_FLUID_PIPE':
        return 'GT 管道机壳'
    if ns == 'gregtech' and name.startswith('iconsets/') and 'GLASS' in name:
        return 'GT 工业玻璃'
    if ns in ('gregtech', 'miscutils') and name.endswith('_ctm') and 'COIL' in name:
        return 'GT 线圈连接纹理'
    if ns == 'ae2fc':
        return 'AE2 流体接口与终端'
    if ns == 'appliedenergistics2' and name.startswith(('MECable', 'BlockWireless')):
        return 'AE2 无线与线缆'
    if ns == 'gtswn' and (name.startswith(('ME_Network_', 'Wireless_Energy_Monitor'))
                          or name.lower() in STATIC_SURFACES['gtswn']):
        return 'GTSWN 监控、量子节点与矩阵中心'
    if ns == 'catwalks' and name.startswith(('catwalk/', 'ladder/', 'scaffold', 'support')):
        return '工业走道、爬梯和支撑'
    if ns == 'irontank' or (ns == 'railcraft' and name.endswith('gauge')):
        return '储罐与液位窗'
    if ns == 'dreamcraft' and name.endswith('Bars'):
        return '金属栏杆'
    if ns == 'minecraft' and (name.startswith('rail_') or name in ('iron_bars', 'ladder')):
        return '原版轨道和铁件'
    return ''


def stat(rows):
    counts = Counter(r['layers'] for r in rows)
    total = sum(counts.values())
    paired = counts['ns']
    return dict(total=total, paired=paired, normal_only=counts['n'],
                specular_only=counts['s'], missing=counts['-'],
                paired_percent=round(100*paired/max(total, 1), 2),
                any_percent=round(100*(total-counts['-'])/max(total, 1), 2))


def write_csv(path, headings, rows):
    with path.open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.writer(stream)
        writer.writerow(headings)
        writer.writerows(rows)

def audit(root, full, dest):
    files, bases, before, maps, release, facts, native = inventory(root, full)
    shapes = profile(files, bases)
    rows = []
    by_mod = defaultdict(list)
    for base in bases:
        stem = base[:-4]
        ns = stem.split('/')[1]
        name = stem.split('/blocks/')[1]
        kind, width, height = shapes[base]
        def layers(keys):
            return ''.join(letter for letter in 'ns' if stem+'_'+letter+'.png' in keys) or '-'
        entry = dict(path=base, ns=ns, name=name, source=files[base].name,
                     layers=layers(maps), previous=layers(before), full=layers(release), kind=kind,
                     width=width, height=height, group=category(ns, name),
                     focus=focus(ns, name) if kind != 'blank' else '')
        rows.append(entry)
        by_mod[ns].append(entry)
    pending = [r for r in rows if r['layers'] != 'ns']
    targets = [r for r in pending if r['focus']]
    gains = [r for r in rows if r['previous'] != 'ns' and r['layers'] == 'ns']
    losses = [r for r in pending if r['previous'] == 'ns']
    groups = defaultdict(list)
    for r in rows:
        if r['focus']:
            groups[r['focus']].append(r)
    def previous(group):
        return stat(dict(layers=r['previous']) for r in group)
    facts.update(
        scope='Distinct block texture base PNG paths in the client, mods and available active packs. '
              'File presence does not imply use by the renderer or registration of a block.',
        namespaces=len(by_mod),
        previous_stack=previous(rows), stack=stat(rows),
        gained_pairs=len(gains), lost_pairs=len(losses),
        full_only=stat(dict(layers=r['full']) for r in rows),
        native_paths=stat(r for r in rows if r['path'] in native),
        nonblank=stat(r for r in rows if r['kind'] != 'blank'),
        opaque=stat(r for r in rows if r['kind'] == 'opaque'),
        opaque_square=stat(r for r in rows if r['kind']=='opaque' and r['width']==r['height']),
        blank=stat(r for r in rows if r['kind'] == 'blank'),
        without_structura=stat(r for r in rows if r['ns'] != 'structura'),
        gt_excluding_fluids=stat(r for r in by_mod['gregtech'] if not r['name'].startswith('fluids/')),
        gt_iconsets=stat(r for r in by_mod['gregtech'] if r['name'].startswith('iconsets/')),
        chisel=stat(by_mod['chisel']),
        focus_coverage={k: dict(previous_paired=previous(g)['paired'], **stat(g))
                        for k, g in sorted(groups.items())},
        focus_groups=dict(Counter(r['focus'] for r in targets)),
        focus_status=stat(r for r in rows if r['focus']),
        focus_pending=len(targets),
        missing_by_category=dict(Counter(r['group'] for r in pending).most_common()),
        notes=['The proposed stack replaces the enabled LabPBR archives with the candidate Full. '
               'Existing maps in other packs and mods remain available in both measurements.',
               'An opaque square has alpha=255 at every pixel, width=height. This proxy excludes '
               'windows and animated strips, and may include unused assets.',
               'Focus families and categories use names for triage. No in-game use or frequency inferred.',
               'Companion paths are checked by exact case. Partial coverage can be deliberate.'])
    dest.mkdir(exist_ok=True, parents=True)
    gap = {'n':'缺光泽层', 's':'缺法线层', '-':'两层均缺'}
    alpha = {'blank':'全透明', 'opaque':'全不透明', 'alpha':'含透明像素'}
    write_csv(dest/'coverage_changes.csv',
              ['核查组', '底图数', '原有配对', '现有配对', '净增配对', '仍缺层', '两层覆盖率'],
              [(k, s['total'], s['previous_paired'], s['paired'],
                s['paired'] - s['previous_paired'], s['total'] - s['paired'],
                str(s['paired_percent'])+'%') for k, s in facts['focus_coverage'].items()])
    for csvname, data in [('coverage_missing', pending), ('coverage_focus', sorted(
            targets, key=lambda x: (x['focus'], x['name'])))]:
        write_csv(dest/(csvname+'.csv'),
                  ['资源域','贴图名','缺口','建议核查组','底图宽','底图高','透明度','粗分类','底图来源','资源路径'],
                  ((r['ns'],r['name'],gap[r['layers']],r['focus'],r['width'],r['height'],
                    alpha[r['kind']],r['group'],r['source'],r['path']) for r in data))
    def report(ns, group):
        s = stat(group)
        return (ns, s['total'], s['paired'], s['normal_only'], s['specular_only'], s['missing'],
                str(s['paired_percent'])+'%',str(s['any_percent'])+'%',
                sum(r['kind']=='blank' for r in group),sum(r['full']=='ns' for r in group))
    write_csv(dest/'coverage_by_mod.csv',
              ['资源域','方块底图','两层齐全','仅法线','仅光泽','两层均缺','两层覆盖率','至少一层覆盖率','全透明底图','Full 单包两层齐全'],
              [report('合计', rows)]+[report(ns, group) for ns,group in sorted(
                  by_mod.items(), key=lambda kv:(-len(kv[1]),kv[0]))])
    text = json.dumps(facts, indent=2, ensure_ascii=False)
    (dest/'coverage_summary.json').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(os.getenv('GTNH_ROOT', '.')))
    parser.add_argument('--full', type=Path, default=Path('dist') / filename('Full'))
    parser.add_argument('--dest', type=Path, default=Path('dist'))
    args = parser.parse_args()
    audit(args.root, args.full, args.dest)
