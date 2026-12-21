"""Offline orthographic material comparisons. Requires NumPy + Pillow."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from build_v2 import AUTHOR, PREFIX, VERSIONS, Stack, filename
from contextlib import ExitStack
from lighting import LINEAR

GT = 'assets/gregtech/textures/blocks/iconsets/'
AE = 'assets/appliedenergistics2/textures/blocks/'
CASES = (
    ('cases', '机壳与倒角', [
        ('坚固钢', 'MACHINE_CASING_SOLID_STEEL'),
        ('洁净不锈钢', 'MACHINE_CASING_CLEAN_STAINLESSSTEEL'),
        ('稳定钛', 'MACHINE_CASING_STABLE_TITANIUM'),
        ('坚固钨钢', 'MACHINE_CASING_ROBUST_TUNGSTENSTEEL')]),
    ('materials', '金属与石材', [
        ('铜块', 'BLOCK_COPPER'), ('铝块', 'BLOCK_ALUMINIUM'),
        ('玄武岩', 'BASALT_STONE'), ('大理石', 'MARBLE_STONE')]),
    ('lights', '暗处的指示灯与窗口', [
        ('消声仓', 'OVERLAY_MUFFLER'), ('激光能源仓', 'OVERLAY_ENERGY_IN_LASER'),
        ('LV 多安激光能源仓', 'OVERLAY_ENERGY_IN_MULTI_LASER_LV'),
        ('AE2 显示屏', 'PartMonitor_Bright')]),
    ('chisel', 'Chisel 石材、金属与玻璃', [
        ('抛光大理石', 'marble', 'chisel'),
        ('工业钢板', 'sheetmetal/plating', 'chisel'),
        ('工厂金属箱板', 'factory/metalbox-side', 'chisel'),
        ('现代玻璃', 'glass/modern_glass', 'chisel')]),
    ('industrial', '工业接口、储罐与通道', [
        ('AE2 流体接口', 'fluid_interface', 'ae2fc'),
        ('AE2 流体解码器', 'fluid_packet_decoder', 'ae2fc'),
        ('不锈钢储罐', 'stainlesssteelTank/side', 'irontank'),
        ('走道护栏', 'catwalk/side/tape/no_lights', 'catwalks')]),
)

VANILLA_CASES = (
    ('vanilla_build', '石材与木作', [
        ('石砖', 'stonebrick'), ('圆石', 'cobblestone'),
        ('橡木原木', 'log_oak'), ('橡木板', 'planks_oak')]),
    ('vanilla_ores', '矿脉与围岩', [
        ('金矿石', 'gold_ore'), ('铁矿石', 'iron_ore'),
        ('钻石矿石', 'diamond_ore'), ('绿宝石矿石', 'emerald_ore')]),
    ('vanilla_surface', '金属、玻璃与活塞', [
        ('铁块', 'iron_block'), ('金块', 'gold_block'),
        ('青色玻璃', 'glass_cyan'), ('黏性活塞', 'piston_top_sticky')]),
    ('vanilla_lights', '低照度下的发光区域', [
        ('红石灯 · 关闭', 'redstone_lamp_off'), ('红石灯 · 开启', 'redstone_lamp_on'),
        ('熔炉 · 工作中', 'furnace_front_on'), ('萤石', 'glowstone')]),
)


def unit(x):
    return x / np.maximum(1e-6, np.linalg.norm(x, axis=-1, keepdims=True))


def dot(a, b):
    return np.sum(a*b, -1, keepdims=True)


def tile(z, name, fallback=None):
    key = name + '.png'
    if isinstance(z, ZipFile) and key not in z.NameToInfo:
        raw = fallback.read(key) if fallback else None
    else:
        raw = z.read(key)
    if raw is None:
        if name.endswith('_n'):
            default = (128, 128, 255, 255)
        elif name.endswith('_s'):
            default = (42, 10, 0, 0)
        else:
            raise KeyError(key)
        return np.broadcast_to(np.array(default, dtype='f'), (32, 32, 4))
    with Image.open(BytesIO(raw)) as im:
        img = im.crop((0, 0, im.width, im.width)).convert('RGBA')
        return np.array(img.resize((32, 32), Image.Resampling.NEAREST), dtype='f')


def maps(pack, albedo, key, face, namespace='gregtech'):
    prefix = GT if namespace == 'gregtech' else f'assets/{namespace}/textures/blocks/'
    if namespace == 'minecraft':
        if key.startswith('log_') and face == 2:
            key += '_top'
        elif key == 'furnace_front_on':
            key = (key, 'furnace_side', 'furnace_top')[face]
        elif key == 'piston_top_sticky' and face != 2:
            key = 'piston_side'
    elif namespace == 'irontank' and face == 2:
        key = key.replace('/side', '/topbottom')
    elif namespace == 'catwalks' and face == 2:
        key = key.replace('/side/', '/bottom/')
    elif key == 'factory/metalbox-side' and face == 2:
        key = 'factory/metalbox-top'
    layers = [prefix+key]
    if namespace == 'gregtech' and key.startswith(('OVERLAY_', 'Part')):
        layers = [GT+'MACHINE_IV_'+('TOP' if face == 2 else 'SIDE')]
        if face == 0:
            layers.append((AE if key.startswith('Part') else GT)+key)
    base = np.zeros((32, 32, 12), 'f')
    for layer in layers:
        alb = tile(albedo, layer)
        n = tile(pack, layer+'_n', albedo)
        s = tile(pack, layer+'_s', albedo)
        base = np.where(alb[:, :, 3:4] > 0, np.dstack((alb, n, s)), base)
    return base


def light(data, view, u, v, axis, night):
    """Approximate studio illumination. Integrate rough reflections of softboxes."""
    albedo = (data[:, :3]/255)**2.2
    xy = data[:, 4:6]/127.5 - 1
    z = np.sqrt(np.maximum(.001, 1-dot(xy, xy)))
    n = unit(xy[:, 0:1]*u + xy[:, 1:2]*v + z*axis)
    ao = data[:, 6:7]/255
    rough = np.maximum(.05, 1-data[:, 8:9]/255)
    metal = data[:, 9:10] >= 230
    f0 = np.where(metal, albedo, data[:, 9:10]/255)
    emit = np.take(np.array(LINEAR, 'f'), data[:, 11:12].astype(int))
    nv = np.maximum(.001, dot(n, view))
    refl = 2*nv*n - view
    fresnel = f0 + (1-f0)*(1-nv)**5
    sky = np.clip(n[:, 1:2]*.46+.48, .04, 1)
    ambient = (.12 + .30*sky)*np.array([.86, .94, 1.12], 'f')
    energy = np.where(metal, .18, 1-fresnel)
    diffuse = albedo * energy * ambient
    reflected = fresnel * (.11 + .25*sky) * (.93-.56*rough)
    # direction, colour, angular half-widths, radiance
    for direction, color, size, power in LIGHTS:
        l = unit(np.array(direction, 'f'))
        tint = np.array(color, 'f')
        nl = np.maximum(0, dot(n, l))
        diffuse += energy * albedo * nl * tint * power * .09
        # Elliptic angular lobe with roughness broadening and conserved peak area.
        right = unit(np.cross(l, np.array([0, 1, 0], 'f')))
        up = np.cross(right, l)
        sx, sy = size
        blur = rough**4 * 1.45
        wx, wy = sx*sx + blur, sy*sy + blur
        d = dot(refl, right)**2/wx + dot(refl, up)**2/wy
        weight = sx*sy/np.sqrt(wx*wy) * np.maximum(0, dot(refl, l))
        reflected += tint * fresnel * power * weight * np.exp(-.72*d) * (nl > 0)
    scene = (diffuse + reflected)*ao * (.085 if night else 1.22)
    scene += emit * albedo * albedo * 20 * .20
    return scene


LIGHTS = (
    ((-.63, .72, .92), (1., .94, .83), (.28, .54), 4.6),
    ((-.30, -.09, 1.), (.94, .97, 1.), (.095, .60), 2.7),
    ((.83, .35, -.45), (.50, .74, 1.), (.35, .72), 4.5),
    ((-.52, .34, -.88), (.82, .89, 1.), (.66, .15), 4.5),
    ((.76, .14, .60), (1., .79, .57), (.14, .42), 2.4),
)


def geometry(size, night):
    # Camera looks towards +Z face, with X to the right and Y up.
    eye = unit(np.array([.37, .235, 1.] if night else [.56, .39, 1.], 'f'))
    R = unit(np.cross(np.array([0, 1, 0], 'f'), eye))
    T = np.cross(eye, R)
    q = (np.arange(size, dtype='f')+.5)/size - .5
    x, y = np.meshgrid(q, -q)
    extent = 1.57 if night else 1.83
    pts = (x[:, :, None]*R + y[:, :, None]*T)*extent
    d = (.5-pts)/eye
    xyz = pts + d.min(2, keepdims=True)*eye
    keep = (xyz >= -.5).all(2)
    sides = d.argmin(2)
    axes = np.eye(3, dtype='f')
    faces = []
    for i, (normal, u, v) in enumerate(((2, axes[0], axes[1]), (0, -axes[2], axes[1]),
                                        (1, axes[0], -axes[2]))):
        mask = keep & (sides == normal)
        sub = xyz[mask]
        xx = np.clip(((sub@u+.5)*32).astype(int), 0, 31)
        yy = np.clip(((.5-sub@v)*32).astype(int), 0, 31)
        faces.append((mask, yy, xx, u, v, axes[normal]))
    return eye, faces


def render(pack, albedo, key, geo, night, size, namespace='gregtech'):
    eye, faces = geo
    img = np.zeros((size, size, 4), 'f')
    for i, (mask, yy, xx, u, v, axis) in enumerate(faces):
        px = maps(pack, albedo, key, i, namespace)[yy, xx]
        rgb = light(px, eye, u, v, axis, night)
        # Identical, fixed exposure and gentle highlight compression for both packs.
        rgb = np.clip(rgb/(.93+rgb), 0, 1)**(1/2.2)
        img[mask, :3] = rgb
        img[mask, 3] = px[:, 3] / 255
    return Image.fromarray(np.rint(255*img).astype('uint8')).resize((390, 390), Image.Resampling.LANCZOS)


def board(before, after, source, dest, section, scale, font, client):
    tag, title, rows = section
    vanilla = tag.startswith('vanilla_')
    dark = tag in ('lights', 'vanilla_lights')
    size = scale*390
    proj = geometry(size, dark)
    page = Image.new('RGB', (1760, 1120), '#10171f')
    d = ImageDraw.Draw(page)
    def label(x, y, s, fs, color='#edf2f5', anchor='lm'):
        d.text((x,y), s, fill=color, font=ImageFont.truetype(str(font), fs), anchor=anchor)
    label(48, 52, title, 38)
    label(1712, 53, 'MODERNITY    /    LabPBR     +     GTNH '+client+'      /      '+AUTHOR, 23, '#96abbd', 'rm')
    d.line((48, 99, 1712, 99), '#3c4956', 2)
    for idx, row in enumerate(rows):
        name, key = row[:2]
        namespace = 'minecraft' if vanilla else (row[2] if len(row) > 2 else 'gregtech')
        center = 334+idx*397
        label(center, 151, name, 26, anchor='mm')
        for version, pack in enumerate((before, after)):
            y = 180+version*403
            if idx == 0:
                color = '#5fe0c2' if version else '#c1cfdb'
                label(47, y+168, '新版' if version else '旧版', 23, color)
                label(47, y+204, json.loads(pack.read('pbr-build.json'))['version'], 19, color)
            img = render(pack, source, key, proj, dark, size, namespace)
            shadow = Image.new('L', (390,390))
            ImageDraw.Draw(shadow).ellipse((55, 296, 346, 362), fill=174)
            page.paste((0, 2, 5), (center-195, y, center+195, y+390),
                       shadow.filter(ImageFilter.GaussianBlur(21)))
            page.paste(img, (center-195,y), img)
    d.line((48, 1004, 1712, 1004), '#3c4956', 2)
    note = '棚灯侧照，使用实际底图、法线、光滑度与金属通道'
    if tag == 'vanilla_lights':
        note = '低照度，发光倍率 0.20，灯框与炉身不参与发光'
    elif tag == 'vanilla_ores':
        note = '金、铁矿脉使用金属反射，钻石与绿宝石使用晶体高光'
    elif dark:
        note = '低照度，发光倍率 0.20，面板叠在 IV 机壳上'
    elif tag in ('chisel', 'industrial'):
        note = '方块表面示意，旧版缺层处使用平面法线或默认非金属反射'
    label(48, 1058, '离线模拟    /    固定机位、光源与曝光    /    '+note, 21, '#afbfcb')
    label(1712, 1058, '非游戏截图', 21, '#afbfcb', 'rm')
    page.save(dest/(tag+'.png'))


def overview(folder, font, facts, client):
    """Show the paired coverage audit alongside all five offline comparisons."""
    page = Image.new('RGB', (3520, 3360), '#10171f')
    draw = ImageDraw.Draw(page)
    def label(x, y, value, size, color='#edf2f5', anchor='lm'):
        draw.text((x, y), value, fill=color, font=ImageFont.truetype(str(font), size),
                  anchor=anchor)
    accent, muted = '#5fe0c2', '#afbfcb'
    # The compatibility audit calls the pre-release comparison `baseline_stack`.
    # Older coverage reports used `previous_stack` for the currently installed
    # stack, which made the overview show identical old and new percentages.
    before = facts.get('baseline_stack', facts.get('previous_stack'))
    after = facts.get('release_stack', facts.get('stack'))
    total_paths = after.get('total', facts.get('unique_block_texture_paths',
                                                  facts.get('stack', {}).get('total', 0)))
    def coverage_percent(row):
        return row.get('paired_percent', row.get('percent', 0))
    label(60, 72, 'MODERNITY    /    LabPBR   '+VERSIONS['Full']+'       +       GTNH   '+client, 38, accent)
    label(55, 204, '方块材质覆盖与渲染对比', 86)
    label(60, 321, f"本机 {total_paths:,} 条方块底图路径，统计同时具备法线和光泽层的比例", 39, muted)
    for idx, (name, row, color) in enumerate((('旧版', before, muted), ('新版', after, accent))):
        y = 453 + 111*idx
        label(60, y, name, 43, color)
        draw.rounded_rectangle((210, y-16, 1390, y+16), 16, '#273746')
        percent = coverage_percent(row)
        draw.rounded_rectangle((210, y-16, 210+1180*percent/100, y+16), 16, color)
        label(1700, y, f"{percent:.2f}%", 58, color, 'rm')
    for idx, (key, title) in enumerate((('chisel', 'Chisel 全部底图'),
                                        ('opaque_square', '全不透明方形底图'),
                                        ('gt_iconsets', 'GT 机器与部件图标'))):
        x, row = 60+idx*560, facts[key]
        label(x, 745, title, 41, muted)
        label(x, 845, f"{row['paired']:,} / {row['total']:,}", 59)
    draw.line((60, 964, 1700, 964), '#3c4956', 3)
    label(60, 1040, '含模组和可用资源包自带的材质层。下图为同光照、同机位的离线模拟。', 36, muted)
    for i, tag in enumerate(('chisel', 'industrial', 'cases', 'materials', 'lights'), 1):
        with Image.open(folder/(tag+'.png')) as im:
            page.paste(im, (1760*(i % 2), 1120*(i // 2)))
    page.resize((2640, 2520), Image.Resampling.LANCZOS).save(folder/'overview.png')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path(os.getenv('GTNH_ROOT', '.')))
    p.add_argument('--dest', type=Path, default=Path('dist'))
    p.add_argument('--font', type=Path, default=Path('C:/Windows/Fonts/msyh.ttc'))
    p.add_argument('--scale', type=int, default=2, choices=[1, 2, 3])
    p.add_argument('--overview', action='store_true',
                   help='Include a comparison sheet using the latest coverage audit')
    p.add_argument('--vanilla-baseline', type=Path, help='Previous Full ZIP for vanilla comparisons')
    opt = p.parse_args()
    client = opt.root.name.removeprefix('GTNH ')
    rp = opt.root/'resourcepacks'
    folder = opt.dest/'preview'
    folder.mkdir(exist_ok=True, parents=True)
    with ExitStack() as context:
        old = context.enter_context(ZipFile(rp/(PREFIX+'Full-1.0.0.zip')))
        new = context.enter_context(ZipFile(opt.dest/filename('Full')))
        alb = Stack(opt.root, context)
        for section in CASES:
            board(old, new, alb, folder, section, opt.scale, opt.font, client)
            print(section[0], flush=True)
        if opt.vanilla_baseline:
            baseline = context.enter_context(ZipFile(opt.vanilla_baseline))
            sheet = Image.new('RGB', (3520, 2240))
            for idx, section in enumerate(VANILLA_CASES):
                board(baseline, new, alb, folder, section, opt.scale, opt.font, client)
                with Image.open(folder/(section[0]+'.png')) as part:
                    sheet.paste(part, (1760*(idx % 2), 1120*(idx // 2)))
                print(section[0], flush=True)
            sheet.save(folder/'vanilla.png')
    if opt.overview:
        facts = json.loads((opt.dest/'coverage_summary.json').read_text(encoding='utf-8'))
        # `audit_coverage.py` reports the active stack under `previous_stack`.
        # When the public compatibility report is available, use its actual
        # pre-release and release-stack comparison for the overview bars.
        if 'baseline_stack' not in facts:
            report = Path(__file__).resolve().parents[1] / 'docs' / 'compatibility-summary.json'
            if report.exists():
                compatibility = json.loads(report.read_text(encoding='utf-8'))
                for key in ('baseline_stack', 'release_stack'):
                    if key in compatibility:
                        facts[key] = compatibility[key]
        overview(folder, opt.font, facts, client)
        print('overview', flush=True)
