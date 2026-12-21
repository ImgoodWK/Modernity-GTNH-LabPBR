"""Build v2 from the three published input modules, without modifying an instance."""
import argparse
import collections
import json
import os
import re
import struct
import zipfile
import zlib
from contextlib import ExitStack
from pathlib import Path

from build_emissive import INV, ALBEDO_PACKS
from finishes import SHELL, dielectric, surfaces, soften
from lighting import LASER, relight
from fill_maps import candidates, generated, connected_sprites, coil_layers, controller_layers
import pnglib
import vanilla

PREFIX = 'Modernity-GTNH-LabPBR-'
AUTHOR = 'Imgood'
VERSIONS = {'Normals': '2.2.2', 'Metals': '2.2.2', 'Emissive': '3.2.2', 'Full': '2.2.2'}
ART = Path(__file__).resolve().parents[1] / 'assets'
INPUTS = {'Normals': '1.0.0', 'Metals': '1.0.0', 'Emissive': '2.1.0'}
SFX = ('_s.png', '_n.png')


def input_dir(root):
    """Only the historical modules and Full 1.0.0 may come from another folder."""
    return Path(os.environ.get('LABPBR_INPUT_DIR') or root / 'resourcepacks')


def filename(label):
    return PREFIX + label + '-' + VERSIONS[label] + '.zip'


def image(data):
    w, h, rgba = pnglib.decode(data)
    if rgba is None:
        raise ValueError('Unsupported PNG format')
    return w, h, rgba


def choose_frame(meta, w, h):
    if not meta or h <= w or h % w:
        return None
    try:
        anim = json.loads(re.sub(rb',\s*([}\]])', rb'\1', meta))['animation']
        if anim.get('width', w) != w or anim.get('height', w) != w:
            return None
        first = (anim.get('frames') or [0])[0]
        idx = first.get('index', 0) if isinstance(first, dict) else first
        return idx if isinstance(idx, int) and 0 <= idx < h//w else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


class Stack:
    """Read local packs in order with lazy jar lookup for missing albedos."""
    def __init__(self, root, context):
        self.sources = {}
        self.native = {}
        self.context = context
        self.jars = {}
        rp = root / 'resourcepacks'
        for name in ALBEDO_PACKS:
            path = rp / name
            if path.is_dir():
                for file in path.rglob('*'):
                    if file.is_file():
                        self.sources[file.relative_to(path).as_posix()] = file
            elif path.is_file():
                z = context.enter_context(zipfile.ZipFile(path))
                self.sources.update(dict.fromkeys(z.namelist(), z))
        if not self.sources:
            raise FileNotFoundError('No albedo packs found under ' + str(rp))
        client = root / (root.name + '.jar')
        jars = sorted((p for p in (root/'mods').rglob('*')
                       if p.is_file() and p.suffix.lower() in ('.jar', '.zip')),
                      key=lambda p: p.as_posix().casefold())
        if client.exists():
            jars.insert(0, client)
        for path in jars:
            with zipfile.ZipFile(path) as z:
                for key in z.namelist():
                    if '/textures/blocks/' in key and key.endswith(('.png', '.mcmeta')):
                        self.sources.setdefault(key, path)
                        self.native.setdefault(key, path)
        self.connected = connected_sprites(self)

    def read(self, key):
        return self.read_from(self.sources.get(key), key)

    def read_from(self, src, key):
        if src is None:
            return None
        if isinstance(src, Path):
            if src.suffix.lower() not in ('.jar', '.zip'):
                return src.read_bytes()
            if src not in self.jars:
                self.jars[src] = self.context.enter_context(zipfile.ZipFile(src))
            src = self.jars[src]
        return src.read(key)


def static_maps(maps, stem, source, albedos, counts):
    """Keep CTM sheets intact unless explicitly described as square animations."""
    for suffix, data in maps.items():
        w, h = struct.unpack('>II', data[16:24])
        if h <= w or h % w:
            continue
        meta = None
        name = stem + suffix + '.mcmeta'
        if name in source.NameToInfo:
            meta = source.read(name)
        if not meta:
            meta = albedos.read(stem + '.png.mcmeta')
        frame = choose_frame(meta, w, h)
        if frame is None:
            counts['retained_vertical_sheets'] += 1
            continue
        px = image(data)[2]
        step = w*w*4
        maps[suffix] = pnglib.encode(w, w, px[frame*step:(frame+1)*step])
        counts['static_pbr_frames'] += 1


def match_albedo(stack, stem, w, h, counts):
    raw = stack.read(stem + '.png')
    if not raw:
        counts['no_albedo'] += 1
        return None
    aw, ah, rgba = pnglib.decode(raw)
    if not rgba or (aw, ah) != (w, h) and not (aw == w == h and ah % h == 0):
        counts['unpaired_albedo'] += 1
        return None
    frame = choose_frame(stack.read(stem+'.png.mcmeta'), aw, ah) if ah != h else 0
    offset = (frame or 0)*w*h*4
    return rgba[offset:offset+w*h*4]


def fit(data, suffix, w, h):
    """Box filter normal vectors. Select one texel for discrete F0/alpha codes."""
    sw, sh, px = image(data)
    out = bytearray(w*h*4)
    for y in range(h):
        for x in range(w):
            tx, ty = int((x+.5)*sw/w), int((y+.5)*sh/h)
            p, dst = (ty*sw+tx)*4, (y*w+x)*4
            if suffix == '_n.png' and sw > w:
                sample = [(j*sw+i)*4 for j in range(y*sh//h, (y+1)*sh//h)
                          for i in range(x*sw//w, (x+1)*sw//w)]
                for channel in range(4):
                    out[dst+channel] = round(sum(px[k+channel] for k in sample)/len(sample))
            else:
                out[dst:dst+4] = px[p:p+4]
    return pnglib.encode(w, h, out)


def align(stem, layers, stack, counts):
    raw = stack.read(stem+'.png')
    if not raw:
        return
    aw, ah = struct.unpack('>II', raw[16:24])
    meta = stack.read(stem+'.png.mcmeta')
    # Some Restore glow strips end in a partial frame. The first frame
    # remains square and the existing emission mask confirms the tile size.
    light = layers.get('Emissive', {}).get('_s.png')
    single = light and struct.unpack('>II', light[16:24]) == (aw, aw)
    animated = choose_frame(meta, aw, ah) is not None or (single and meta and ah > aw)
    for layer in layers.values():
        for suffix, data in layer.items():
            w, h = struct.unpack('>II', data[16:24])
            if single and h == ah and w == aw and h > w and h % w == 0:
                # The light layer establishes the frame layout even without metadata.
                layer[suffix] = pnglib.encode(w, w, image(data)[2][:w*w*4])
                counts['paired_to_light_frame'] += 1
                continue
            if aw == w:
                continue
            height = aw if animated and w == h else ah
            # Legacy 4:3 model sheets were rounded to 85x64 (or 64x85).
            # Allow a single rounding pixel but never stretch an unknown layout.
            if abs(w * height - h * aw) > min(aw, height) / 2:
                continue
            layer[suffix] = fit(data, suffix, aw, height)
            counts['resized_module_maps'] += 1


def process(stem, maps, previous_metal, luminous, stack, counts):
    key = stem.upper()
    name = key.rsplit('/', 1)[1]
    is_laser = '/GREGTECH/' in key and LASER.match(name)
    is_shell = SHELL.search(key)
    # Skip authored nonmetals.
    if not any((previous_metal, luminous, is_laser, is_shell, dielectric(key))):
        return
    normal = None
    if '_n.png' in maps and (is_shell or is_laser or previous_metal or luminous):
        nw, nh, normal = image(maps['_n.png'])
        factor = None
        if is_shell and 'COIL' not in key and not dielectric(key):
            factor = .75 if not any(t in key for t in ('VENT', 'GEAR', 'INTAKE')) else .86
        elif is_laser or name == 'OVERLAY_MUFFLER':
            factor = .83
        elif previous_metal and not dielectric(key):
            factor = .87
        if factor:
            buf = soften(normal, factor)
            if buf != normal:
                maps['_n.png'] = pnglib.encode(nw, nh, buf)
                counts['softened_normals'] += 1
    if '_s.png' not in maps:
        return
    w, h, spec = image(maps['_s.png'])
    if normal is not None and (nw, nh) != (w, h):
        normal = None
    metal = max(spec[1::4]) >= 230
    if not (metal or luminous or is_laser):
        return
    ab = match_albedo(stack, stem, w, h, counts)
    buf = spec
    if metal and (previous_metal or dielectric(key)) and 'COIL' not in key and ab:
        buf = surfaces(stem, w, spec, ab, normal, only_metal=True)
        counts['corrected_dielectrics' if dielectric(key) else 'metal_finishes'] += 1
    if luminous or is_laser:
        buf, effect = relight(stem+'.png', w, buf, ab, INV)
        if effect and buf != spec:
            counts['light_'+effect] += 1
    if buf != spec:
        maps['_s.png'] = pnglib.encode(w, h, buf)


def put(pack, name, data):
    info = zipfile.ZipInfo(name)
    info.compress_type = zipfile.ZIP_DEFLATED
    pack.writestr(info, data)


def build(root, dest):
    counts = collections.Counter()
    dest.mkdir(parents=True, exist_ok=True)
    with ExitStack() as context:
        def archive(path, mode='r'):
            return context.enter_context(zipfile.ZipFile(path, mode))
        rp = input_dir(root)
        sources = {k: archive(rp / (PREFIX+k+'-'+v+'.zip')) for k, v in INPUTS.items()}
        stack = Stack(root, context)
        with zipfile.ZipFile(root/(root.name+'.jar')) as client:
            vanilla_stems = {p[:-4] for p in client.namelist()
                             if p.startswith(vanilla.BASE) and p.endswith('.png')}
        outputs = {k: archive(dest / (filename(k)+'.tmp'), 'w') for k in VERSIONS}
        names = {p[:-6] for z in sources.values() for p in z.namelist()
                 if p.endswith(SFX)}
        extra = set(candidates(stack)) - names
        names.update(extra)
        names = sorted(names)
        print('Processing', len(names), 'sprites (', len(extra),
              'coverage candidates)', flush=True)
        for stem in names:
            spec = stem + '_s.png'
            metal = spec in sources['Metals'].NameToInfo
            lit = spec in sources['Emissive'].NameToInfo
            # CoilHD provides colour and metadata at two MCPatcher locations.
            coil_fallback = '/mcpatcher/ctm/coils/' in stem
            layers = {}
            for k, z in sources.items():
                maps = {s: z.read(stem+s) for s in SFX if stem+s in z.NameToInfo}
                if maps:
                    if not coil_fallback:
                        static_maps(maps, stem, sources['Normals'], stack, counts)
                    layers[k] = maps
            if coil_fallback:
                coil_layers(stem, stack, layers, counts)
                fallback = {}
                for label, layer in layers.items():
                    for suffix, data in layer.items():
                        put(outputs[label], stem+suffix, data)
                    fallback.update(layer)
                for suffix, data in fallback.items():
                    put(outputs['Full'], stem+suffix, data)
                continue
            align(stem, layers, stack, counts)
            merged = {s: data for layer in layers.values() for s, data in layer.items()}
            # Installed companion maps stay in their source. Only package the
            # absent half of a pair and any intentionally refined module maps.
            created = generated(stem, stack, merged, counts)
            if created:
                for suffix, data in created.items():
                    target = next((label for label in reversed(layers)
                                   if suffix in layers[label]), 'Normals')
                    layers.setdefault(target, {})[suffix] = data
                merged.update(created)
            if not merged:
                continue
            original = {s: z.getinfo(stem+s) for z in sources.values()
                        for s in SFX if stem+s in z.NameToInfo}
            process(stem, merged, metal, lit, stack, counts)
            if '_n.png' in merged:
                layers['Normals']['_n.png'] = merged['_n.png']
            if '_s.png' in merged:
                is_new_laser = (not lit and LASER.match(stem.rsplit('/', 1)[-1])
                                and '/gregtech/' in stem and
                                any(0 < v < 255 for v in image(merged['_s.png'])[2][3::4]))
                if lit or is_new_laser:
                    if is_new_laser:
                        counts['added_laser_lights'] += 1
                    layers.setdefault('Emissive', {})['_s.png'] = merged['_s.png']
                    if metal:
                        # Also tune the metal underlay for modular users without Emissive.
                        w, h, px = image(layers['Metals']['_s.png'])
                        ab = match_albedo(stack, stem, w, h, counts)
                        if ab:
                            buf = surfaces(stem, w, px, ab, only_metal=True)
                            layers['Metals']['_s.png'] = pnglib.encode(w, h, buf)
                else:
                    layers['Metals' if metal else 'Normals']['_s.png'] = merged['_s.png']
            if controller_layers(stem, stack, layers, counts):
                merged = {s: data for layer in layers.values() for s, data in layer.items()}
            if stem in vanilla_stems:
                refined = vanilla.refine(stem, layers, stack.read(stem+'.png'), counts)
                if refined:
                    merged = refined
            layers['Full'] = merged
            for suffix, data in merged.items():
                if suffix in original and zlib.crc32(data) != original[suffix].CRC:
                    counts['changed_'+suffix[1]] += 1
            for label, layer in layers.items():
                for suffix, data in layer.items():
                    put(outputs[label], stem+suffix, data)
        for label, z in outputs.items():
            version = VERSIONS[label]
            meta = {'pack': {'pack_format': 1, 'author': AUTHOR, 'description':
                    f'§bModernity LabPBR §f{label}§r\n§7v{version}    §f{AUTHOR}§r'}}
            put(z, 'pack.mcmeta', json.dumps(meta, ensure_ascii=False))
            icon = (ART / f'icon-{label.lower()}.png').read_bytes()
            put(z, 'pack.png', icon)
            report = {'name': 'Modernity LabPBR '+label, 'version': version,
                      'author': AUTHOR, 'pack_format': 1, 'inputs': INPUTS,
                      'contains': {k: sum(p.endswith(s) for p in z.namelist())
                                   for s, k in zip(SFX, ('specular', 'normal'))}}
            if label == 'Full':
                report['processing'] = counts
            put(z, 'pbr-build.json', json.dumps(report, indent=2, sort_keys=True))
            print(label, report['contains'])
    for label in VERSIONS:
        path = dest / filename(label)
        path.with_suffix('.zip.tmp').replace(path)
    print(dict(counts))
    (dest/'build-summary.json').write_text(
        json.dumps(dict(counts), indent=2, sort_keys=True), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(os.getenv('GTNH_ROOT', '.')))
    parser.add_argument('--dest', type=Path, default=Path('dist'))
    args = parser.parse_args()
    build(args.root, args.dest)
