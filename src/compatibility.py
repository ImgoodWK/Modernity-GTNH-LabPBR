"""Build a public texture-coverage manifest from one local GTNH instance."""
import argparse
from collections import Counter, defaultdict
import json
import os
import re
from pathlib import Path
from zipfile import ZipFile

from audit_coverage import category, index, inventory, profile, read_bases, write_csv
from build_v2 import PREFIX, filename
from fill_maps import FLUID, NON_BLOCK, PLANT, png_size


BLOCK = re.compile(r'^assets/([^/]+)/textures/blocks/(.+)\.png$')
SUFFIX = ('_n.png', '_s.png')


def mod_metadata(path):
    """Return mod ids and public names from the archive's own mcmod.info."""
    try:
        with ZipFile(path) as archive:
            raw = archive.read('mcmod.info')
        data = json.loads(raw.decode('utf-8-sig'))
        entries = data if isinstance(data, list) else data.get('modList', data.get('mods', [data]))
        if isinstance(entries, dict):
            entries = [entries]
        found = {}
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, dict):
                continue
            ident, name = entry.get('modid'), entry.get('name')
            if ident:
                found[str(ident)] = str(name or ident)
        return found
    except (OSError, KeyError, UnicodeError, ValueError, TypeError):
        return {}


def paired(bases, layers):
    return {key for key in bases if all(key[:-4]+s in layers for s in SUFFIX)}


def dimension_conflicts(root, files, shapes, pairs, full, release):
    """Resolve selected packs above Full, then fall back to client/mod files."""
    layers = {key[:-4]+s for key in pairs for s in SUFFIX}
    from_full = {key for key in layers & release
                 if key not in files or not files[key].is_relative_to(root/'resourcepacks')
                 or files[key].name.startswith(PREFIX)}
    sizes = {key: png_size(raw) for key, raw in read_bases(files, layers-from_full)}
    with ZipFile(full) as archive:
        for key in from_full:
            with archive.open(key) as stream:
                sizes[key] = png_size(stream.read(24))
    errors = []
    for key in sorted(pairs):
        if '/mcpatcher/ctm/coils/' in key:
            # CoilHD is a deliberate legacy fallback. Its 16 px companions
            # remain byte-identical while the optional albedo is 64 px.
            continue
        _, w, h = shapes[key]
        normal, surface = (sizes[key[:-4]+suffix] for suffix in SUFFIX)
        if normal != surface or (normal != (w, h) and not (h > w and normal == (w, w))):
            errors.append(key)
    return errors


def reason(ns, name, shape):
    kind, width, height = shape
    p = name.lower()
    group = category(ns, name)
    if kind == 'blank':
        return '全透明占位图'
    if (group == '流体' or FLUID.search(p) or p.startswith(('liquid_', 'compat/liquid_', 'fluid_placeholder'))
            or p in ('overlay_distilled_water', 'blastfurnace_lava')):
        return '流体'
    if group == '粒子':
        return '粒子'
    if ns == 'structura':
        if p.startswith('icon_'):
            return '楼梯和斜面图标'
        if '/mark_empty/' in p:
            return '空标记模板'
        if p.startswith('ctm_edge_anim_'):
            return '轮廓变化的连接纹理'
    if ns == 'gtnhintergalactic' and p.startswith('spaceelevator/cable/'):
        return '太空电梯双帧闪灯，轮廓变化'
    if ns == 'gtnhcommunitymod':
        if p.startswith('bottledchaoscapacity/'):
            return '瓶装混沌长动画（128 帧）'
        if p.startswith('iconsets/overlay_front_star_frame_'):
            return '星框长动画（120 帧）'
        if p.startswith('metablockglass01/'):
            return '玻璃长动画（64 帧）'
    if ns == 'gtit' and p.startswith('nekotv_'):
        return '电视长动画'
    if ns == 'miscutils' and p.startswith('hellfire/'):
        return '地狱火动画，轮廓变化'
    if ns == 'gtswn' and p.startswith('covers/'):
        return '无线连接器动画，轮廓变化'
    if p.startswith('iconsetoth/'):
        return '特殊大幅图标'
    if ns == 'anextratouch':
        return '特效图层'
    if p == 'preinit' or NON_BLOCK.search(p):
        return '物品、模板、特效或备用图'
    if ns == 'cropsnh' and p.startswith('tileentities/machines/'):
        return '机器状态动画，轮廓变化'
    if (group == '作物与植被' or PLANT.search(p) or ns in {
            'harvestcraft', 'botania', 'biomesoplenty', 'forbidden', 'magicbees', 'thaumicmachina'}):
        return '作物、植被或菌类'
    if height > width and 'fire' in p and p != 'ore.firestone':
        return '火焰动画'
    if height > width:
        return '长动画或轮廓变化' if height > width*48 else '轮廓变化的动画'
    return '未分类，需单独复核'


def audit(root, full, dest, baseline):
    files, paths, before, after, release, facts, _ = inventory(root, full)
    shapes = profile(files, paths)
    bases = set(paths)
    old = index(baseline)
    native = {k for k in files if k.endswith(SUFFIX) and k[:-6]+'.png' in files}
    current = paired(bases, before)
    previous = paired(bases, native | old)
    standalone = paired(bases, release)
    effective = paired(bases, after)
    conflicts = dimension_conflicts(root, files, shapes, effective, full, release)
    if conflicts:
        raise ValueError(f'Effective map dimensions disagree: {conflicts[:5]}')
    lost = (current | previous) - effective
    if lost:
        raise ValueError(f'Lost effective pairs: {sorted(lost)[:5]}')

    by_namespace = defaultdict(set)
    reasons = {}
    for key in paths:
        ns, name = BLOCK.fullmatch(key).groups()
        by_namespace[ns].add(key)
        if key not in effective:
            reasons[key] = reason(ns, name, shapes[key])

    def stats(entries):
        pending = entries - effective
        counts = Counter(reasons[key] for key in pending)
        notes = ' / '.join(f'{k} {v}' for k, v in sorted(counts.items(), key=lambda p: (-p[1], p[0])))
        return (len(entries), len(entries & current), len(entries & previous),
                len(entries & standalone), len(entries & effective),
                len((entries & effective) - previous), len(pending), notes)

    archive_rows = []
    namespace_archives = defaultdict(set)
    support_names = {
        'CarpentersBlocksCachedResources.zip': "Carpenter's Blocks cached bed patterns",
        'EJML-core-0.26.jar': 'EJML numeric library dependency',
    }
    archives = sorted((p for p in (root/'mods').rglob('*')
                       if p.is_file() and p.suffix.lower() in ('.jar', '.zip')),
                      key=lambda p: p.as_posix().casefold())
    has_blocks = 0
    for path in archives:
        relative = path.relative_to(root).as_posix()
        main = path.parent in (root/'mods', root/'mods'/'1.7.10')
        # A letter or compass face may itself end in _n.png or _s.png.
        local_bases = index(path) & bases
        namespaces = sorted({key.split('/')[1] for key in local_bases})
        for ns in namespaces:
            namespace_archives[ns].add(relative)
        ids = mod_metadata(path)
        label = ' / '.join(f'{key} ({ids[key]})' for key in sorted(ids))
        if main:
            has_blocks += bool(local_bases)
            display = label or path.stem
            note = '有方块底图' if local_bases else '未发现方块底图，配对率不适用'
        else:
            display = support_names.get(path.name, label or path.stem)
            note = '辅助缓存或依赖，单独统计'
        archive_rows.append((relative, display, ' | '.join(namespaces), *stats(local_bases), note))

    ns_rows = []
    for ns, entries in sorted(by_namespace.items(), key=lambda item: (-len(item[1]), item[0])):
        sources = sorted({files[key].name for key in entries})
        ns_rows.append((ns, *stats(entries), ' | '.join(sorted(namespace_archives[ns])),
                        ' | '.join(sources)))
    removed = old - release
    if any(k[:-6]+'.png' in bases for k in removed):
        raise ValueError('A layer was removed for an existing base')
    summary = {
        'target': root.name, 'minecraft': '1.7.10',
        'mod_archives': facts['mods'], 'mod_archives_with_block_bases': has_blocks,
        'supplemental_archives': facts['auxiliary_archives'],
        'active_resource_packs': facts['active'], 'unavailable_packs': facts['unavailable'],
        'resource_namespaces': len(by_namespace),
        'fully_paired_namespaces': sum(group <= effective for group in by_namespace.values()),
        'unique_block_texture_paths': len(paths),
        'baseline': baseline.name, 'release': full.name,
        'gains_over_installed': len(effective-current),
        'gains_over_baseline': len(effective-previous), 'lost_pairs': len(lost),
        'effective_pair_dimension_conflicts': len(conflicts),
        'removed_layers_without_base': sorted(removed),
        'remaining': len(reasons),
        'remaining_by_reason': dict(Counter(reasons.values()).most_common()),
        'note': 'Exact case-sensitive paths in textures/blocks. Presence does not prove in-game use.',
    }
    for title, group in [('installed', current), ('baseline_stack', previous),
                         ('full_alone', standalone), ('release_stack', effective)]:
        summary[title] = {'pairs': len(group), 'percent': round(100*len(group)/len(paths), 2)}
    dest.mkdir(parents=True, exist_ok=True)
    columns = ['底图PNG路径数', '原客户端栈配对', 'Full 2.1.0组合配对', 'Full 2.2.1单包配对',
               'Full 2.2.1组合配对', '较2.1.0新增配对', '未配齐路径数', '剩余路径核查说明']
    write_csv(dest/'compatibility-mods.csv',
              ['客户端归档', 'Mod ID 与名称或归档名', '资源域', *columns, '判定'], archive_rows)
    write_csv(dest/'compatibility-namespaces.csv',
              ['资源域', *columns, '包含该资源域的模组归档', '生效底图来源'], ns_rows)
    write_csv(dest/'compatibility-gaps.csv', ['资源路径', '缺少图层', '宽', '高', '核查分类'],
              ((key, ' / '.join(s[0:2] for s in SUFFIX if key[:-4]+s not in after),
                *shapes[key][1:], why) for key, why in reasons.items()))
    report = json.dumps(summary, indent=2, ensure_ascii=False)
    (dest/'compatibility-summary.json').write_text(report+'\n', encoding='utf-8')
    print(report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(os.getenv('GTNH_ROOT', '.')))
    parser.add_argument('--full', type=Path, default=Path('dist')/filename('Full'))
    parser.add_argument('--baseline', type=Path, default=Path('dist')/(PREFIX+'Full-2.1.0.zip'))
    parser.add_argument('--dest', type=Path, default=Path('docs'))
    args = parser.parse_args()
    audit(args.root, args.full, args.dest, args.baseline)
