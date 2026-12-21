# Building from source

## Local v2.2 packages

Run these commands from the **repository root**. Use Python 3.10+ with NumPy
and Pillow 9.1+. Set `GTNH_ROOT` to the GTNH instance containing `options.txt`,
the client JAR named after the instance folder, `mods/` and `resourcepacks/`.
The build reads the base packs listed in `ALBEDO_PACKS` in
`src/build_emissive.py`, with later entries taking precedence. Missing textures
fall back to the client and archives anywhere below `mods/`, including
mod-owned cache archives.

Set `LABPBR_INPUT_DIR` to the directory containing the four historical ZIPs
with the `Modernity-GTNH-LabPBR-` prefix. It defaults to the instance's
`resourcepacks/` directory. Use `Normals-1.0.0.zip`, `Metals-1.0.0.zip` and
`Emissive-2.1.0.zip` as the original sources, plus `Full-1.0.0.zip` for QA and
previews. Using previously processed v2 modules would apply the material pass
twice. The client, mod and colour sources always come from `GTNH_ROOT`.
For the public manifest and the vanilla
regression check, also put the [previous release](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/tag/v2.1.0)
`Modernity-GTNH-LabPBR-Full-2.1.0.zip` in `dist/` or pass its path with `--baseline`.

```powershell
$env:GTNH_ROOT = "C:\path\to\GTNH-instance"
$env:LABPBR_INPUT_DIR = "C:\path\to\original-modules"
python src/build_v2.py
python src/qa_v2.py
python src/audit_coverage.py --full dist/Modernity-GTNH-LabPBR-Full-2.2.2.zip
python src/audit_vanilla.py --baseline dist/Modernity-GTNH-LabPBR-Full-2.1.0.zip
python src/compatibility.py --full dist/Modernity-GTNH-LabPBR-Full-2.2.2.zip --dest docs
python -m unittest discover -s src -p "test_*.py"
python src/render_v2.py --overview
```

Use `Full-2.2.2` alone. For separate modules, order them from highest to lowest
priority as `Emissive-3.2.2`, `Metals-2.2.2` and `Normals-2.2.2`. Archives go
under `dist/`.
Five offline comparison plates go under `dist/preview/`. The optional
`--overview` combines them with the latest audit results. They use fixed
lighting, camera and exposure. Pass `--font` a font supporting Chinese text
if Microsoft YaHei is unavailable. These commands leave the instance unchanged.

New maps are generated from the visible pixels of the local block textures.
Existing mod companions stay in their original archives. For the eight
SeamLab 1.0 panels with 4× oversized maps, the generator creates matched
layers from their bases. This exception requires both oversized layers and
the base to come from the same original JAR. The generator gives signs, lettering and printed circuits subtle relief.
It skips plant stages, fluids, particles and unreviewed animation sequences.
Reviewed faces receive one static surface only when every complete frame
has identical alpha. The usual limit is 48 frames. The reviewed GregTech
coil and casing families allow up to 128. Static GT++ and TecTech repairs
fill empty smoothness and reflectance only on selected unlit surfaces,
preserving the original blue and alpha channels. The original animated colour images stay in the source packs.
The generator processes Chisel CTM tiles and Railcraft gauges independently
to avoid sampling across sprite boundaries.
For linked square MyCTMLib sheets, the generator verifies the namespace,
case-sensitive path and 2× width before updating both the base and connected
normals. The GT++ controller checks use 32× S2X, with Restore disabled.
Only four-frame faces with a fixed glow mask and matching silhouettes share
relief. Glow overlays use the union of visible lamp locations across frames.

Include `ProceduralNormals-CoilHD-64x-v1.zip` to reproduce the 64 px surface
maps at both MCPatcher locations. Its colour frames keep animating. The build
uses the median colour for relief, checks alpha across frames and retains
the original surface values. Without that source the legacy coil layers
are copied as a fallback.

QA checks archive CRCs, entry uniqueness, reported counts, exact module
precedence, legacy map retention, PNG validity and paired dimensions. It
checks new paths for native conflicts, verifies dimensions against the base or
reviewed frame and rejects new specular images with empty surface channels.
It also checks each module's author, version, description and distinct icon.

### Optional EMT display

The Ethereal Macerator in EMT 1.7.27 uses different designs for its two
fronts when S2X supplies only the idle face. Full gives both states the
same shallow relief. To also match the colours, set `GTNH_ROOT` as above
and run `python src/build_emt.py`. Copy the resulting
`build/local/EMT-S2X-Controller-Fix-1.0.zip` into `resourcepacks/` and
enable it directly below Full and above S2X. The script checks the idle
pixels and changes only the display in the active face. This ZIP contains
locally derived S2X artwork. Keep it private.

QA compares the source and width of each matching active/idle PNG under
`textures/blocks/`, including glow pairs. It reports the optional EMT
patch status and checks its active image against the standby design.
File naming alone cannot establish which sprites a renderer uses.

### Vanilla materials

`src/vanilla.py` restricts the final pass to paired sprites listed in the
Minecraft client JAR. Colour and opacity masks separate ore from rock,
track from sleepers, glass rims from panes and light sources from their
housing. The pass preserves ambient occlusion, height and the blue channel
of the active specular map. Metal and light overrides go in their own modules.
Plant stages, destruction overlays and fully transparent sprites stay untouched.

For a direct comparison, keep the previous local Full 2.0.0 archive built
from the same inputs. The following commands write a per-sprite report and
four additional plates combined in `dist/preview/vanilla.png`.

```powershell
$previous = "dist/Modernity-GTNH-LabPBR-Full-2.0.0.zip"
python src/audit_vanilla.py --baseline $previous
python src/render_v2.py --overview --vanilla-baseline $previous
```

The audit checks decoded surface and emission values after all overrides,
the preserved channels and all vanilla map CRCs against the 2.1.0 baseline.
For a 2.0.0 baseline it checks the original vanilla pass counts instead.
The previews simulate lighting offline. Glass shows the front surface only.

### Cover and pack icons

The pack list shows the module name, version and author `Imgood`.
Each archive uses a 256 × 256 `pack.png` from `assets/icon-*.png`.
The 2400 × 1350 cover lives in `assets/cover.png`. Building the packs uses
the supplied artwork. To redraw it, run `python src/cover.py` before building.
The script reads Arial Bold and Consolas Regular and Bold from Windows Fonts.
Use `--fonts` to select another directory containing those typefaces.

### Coverage audit

`audit_coverage.py` reads the active list from `options.txt` and compares it
with a hypothetical replacement of the enabled LabPBR packs by the new Full.
Both sides include resources supplied by the client, mods and other available
active packs. Missing configured archives are listed in the summary.
Counts refer to exact, case-sensitive base PNG paths under `textures/blocks/`.
Multiple paths can belong to one block and some assets may never render.

| File under `dist/` | Contents |
|---|---|
| `coverage_summary.json` | Overall coverage, Full alone, previous stack, gains, losses and unavailable packs |
| `coverage_by_mod.csv` | Counts per resource namespace, including partial pairs |
| `coverage_changes.csv` | Before and after counts for priority groups |
| `coverage_missing.csv` | All remaining gaps with source, dimensions and alpha classification |
| `coverage_focus.csv` | Unresolved priority paths, header only when all are paired |
| `coverage_vanilla_1.7.10.csv` | Client block PNGs, layer coverage across three builds and pixel changes from the selected baseline |
| `coverage_vanilla_summary.json` | Client-only totals for missing pairs, empty channels, changes and opaque square textures |

`compatibility.py` produces the public per-archive and per-namespace manifest.
It records archive names relative to the client folder, separates nested
caches from mod archives, and lists each unresolved path in
`docs/compatibility-gaps.csv`. Metadata comes from `mcmod.info` when available.
The script compares the installed stack, the 2.1.0 stack, Full alone and the
replacement stack. It rejects lost effective pairs and checks final layer dimensions
against each other and against the base or its square animation frame. The release overview
is maintained in `docs/compatibility-2.2.2.md`.

## Historical v1 build

The following scripts use Python 3.9+ and the standard library. Run from the
instance root containing `mods/`, `resourcepacks/`, `build/` and `src/`.
Allow roughly 2 GB of RAM and 400 MB of working disk space. The publishing
step writes v1 archives directly to the instance.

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
| `build_metals.py` | `build/Normals.zip` + albedo | only rewrites `R/G`, keeps the paired size |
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
| `POLISH`, `SOFT`, `MINERAL` | `finishes.py` | smoothness and dielectric profiles |
| `relight` profiles | `lighting.py` | indicator, panel and accent-light tuning |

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

This is a historical repair tool. Leave its output disabled for the 2.2.2 S2X stack. Restoring individual 16× overlays can split controller states across two designs.

## Historical v1 pack naming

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

## Regenerating the historical `Full` only

If you changed one module and only need the combined pack:

```bash
python src/publish_packs.py --go
```

It re-wraps all three modules, so this is cheap (~1 min) compared with a full rebuild.
