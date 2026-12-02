# Building from source

Everything here is Python standard library only — no `numpy`, no `Pillow`. The image codec (`src/pnglib.py`) handles 8-bit RGB/RGBA, greyscale, 1/2/4-bit palettes, tRNS and all four PNG filters.

## Requirements

- Python 3.9+
- A GTNH instance directory containing `mods/` and `resourcepacks/`
- Roughly 2 GB of free RAM and 400 MB of disk while building

Run every command **from the instance root** (the folder that contains `mods/`), not from `src/`.

```
<instance>/
├─ mods/
├─ resourcepacks/     ← albedo packs you already use
└─ src/
```

## Full build

```bash
python src/build_normals.py --go     # → build/Normals.zip      23,789 _n + 23,684 _s
python src/build_metals.py  --go     # → build/Metals.zip        5,144 _s
python src/build_emissive.py --go    # → build/Emissive.zip        939 _s
python src/publish_packs.py --go     # → resourcepacks/Modernity-GTNH-LabPBR-*.zip  (adds pack.mcmeta + pack.png)
```

`build_normals.py` is the pairing stage: it needs the base maps at 16, 32 and
64 px in `build/normals-16x.zip`, `normals-32x.zip` and `normals-64x.zip`, then
picks the variant closest to each albedo's real width. It fails loudly if
`normals-32x.zip` is missing, because that one is the path list.

`publish_packs.py` also produces `Modernity-GTNH-LabPBR-Full-1.0.0.zip` by stacking the three modules in priority order.

Drop `--go` on any step to get a dry run with counts only.

Build time on a 2020-era machine: normals ~12 min, metals ~1 min, emissive ~6 min, publish ~1 min.

## What each script reads

| script | reads | notes |
|---|---|---|
| `build_normals.py` | `build/normals-{16,32,64}x.zip`, `resourcepacks/`, `mods/*.jar` | picks a variant per path; scans jar central directories for real PNG dimensions |
| `build_metals.py` | `build/Normals.zip` + albedo | only rewrites `R/G/B`, keeps the paired size |
| `build_emissive.py` | `build/Normals.zip`, `build/Metals.zip` + albedo | needs the previous two to inherit existing R/G channels |
| `publish_packs.py` | `build/*.zip` | adds metadata and icons, emits `Full` |

The albedo search order is in `src/build_emissive.py`:

```python
ALBEDO_PACKS = ['1UU-Tex-2.9x', 'Modernity-...zip', 'AE2-Dark-...zip',
                'Modernity-32x-S2X-v2.zip', ...]
```

Later entries win. Adjust this list to match what you actually have installed — that list *is* the thing that decides what resolution each map is generated at.

## Tuning

Most numbers you would want to change live near the top of each script:

| constant | script | meaning |
|---|---|---|
| `OVERLAY_FAMILIES` | `build_emissive.py` | `(regex, gain, tag)` per hatch family |
| `GRAY_FLOOR` | `build_emissive.py` | how bright a grey plate must be to count as a lamp |
| `CONTENT_LIMIT_BY_NS` | `build_emissive.py` | per-namespace threshold for mod-added glow sprites |
| `R_LO`, `R_HI` | `build_metals.py` | smoothness range, brushed → polished |
| `NONMETAL`, `METAL_NAME` | `build_metals.py` | metal classification by name |

## Verification tools

| script | what it does |
|---|---|
| `qa_glow.py` | counts speckle pixels — lit regions with unlit neighbours inside |
| `qa_holes.py` | counts fully enclosed dark blobs, i.e. pinholes in a light face |
| `audit_pixloss.py` | compares every top-priority override against the jar; finds erased / frozen / shrunken layers |
| `preview_glow.py` | renders a "dark scene" preview of every map into a single HTML file, no game required |

`preview_glow.py` is the fastest way to check a change: it applies the real shader-side gamma to each `_s`'s alpha channel and composites the result over the albedo, so what you see is what the shader sees.

## Local-only module

### `build_repair.py` → `build/restore.zip`

Not distributed, because the output would contain redistributed third-party pixels. It runs fine on your own install.

Finds albedo layers that a higher-priority 32× pack replaced with a transparent or single-frame image, and restores them from the best intact lower-priority source, jar fallback last. Also fixes the animation declaration (`.mcmeta`) so the restored image does not inherit someone else's frame table.

```bash
python src/build_repair.py --go
```

Copy `build/restore.zip` into `resourcepacks/` and keep it directly above the 32× pack it repairs. Keep it out of any release.

## Pack naming

The `pack.mcmeta` description is what users actually see in the resource-pack list, so it follows one rule: brand, module, version, one colour each.

| pack | description |
|---|---|
| Normals | `§bModernity LabPBR§r §7Normals§r §8v1.0.0§r` |
| Metals | `§bModernity LabPBR§r §7Metals§r §8v1.0.0§r` |
| Emissive | `§bModernity LabPBR§r §7Emissive§r §8v2.1.0§r` |
| Full | `§bModernity LabPBR§r §7Full§r §8v1.0.0§r` |

`§b` brand, `§7` module, `§8` version — one colour per role, so the list scans
as columns. The module name comes before the version: a truncated version is
still readable, a truncated module name is not.

Each release zip also carries `pbr-build.json`, machine-readable build metadata
(counts, target, requirements) that Minecraft ignores and humans can diff.

## Regenerating `Full` only

If you changed one module and only need the combined pack:

```bash
python src/publish_packs.py --go
```

It re-wraps all three modules, so this is cheap (~1 min) compared with a full rebuild.
