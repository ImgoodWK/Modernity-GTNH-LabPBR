# Modernity LabPBR

![Modernity LabPBR 2.2.2 by Imgood](assets/cover.png)

**Full 2.2.2 · Imgood**

Full 2.2.2 aligns the idle and running faces of the GTNotLeisure Large Centrifuge and ten other GT++ controller designs. It also corrects connected casing normals and CoilHD map sizes. Vanilla maps match 2.1.0 byte for byte.

[Offline centrifuge comparison](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/download/v2.2.2/centrifuge.png)

[Download Full 2.2.2](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/download/v2.2.2/Modernity-GTNH-LabPBR-Full-2.2.2.zip) · [Compatibility](docs/compatibility-2.2.2.md) · [All 305 mod archives](docs/compatibility-mods.csv) · [Remaining paths](docs/compatibility-gaps.csv) · [Build](docs/building.md#local-v22-packages) · [中文](README.zh-CN.md)

Procedurally generated **normal, specular and emissive maps** for [Modernity-GTNH](https://github.com/ModernityGTNH/Modernity-GTNH). On the audited GTNH 2.9.3-official client, the installed Full 2.2.2 stack pairs **34,523 / 38,712 (89.18%)** block texture paths, up 5,075 from 2.1.0. Full alone pairs 75.30%. These figures come from an offline file audit. In-game rendering remains untested.

Modernity redraws the albedo but ships no `_n` / `_s`, so every casing still reads flat under shaders. This project generates those maps from Modernity's own textures, at the resolution Modernity resolves to, so machine casings pick up real bevels, metal reflections and glowing indicator lights.

> **The packs contain no albedo.** Only `_n` (normal) and `_s` (specular / emissive) files. Modernity stays untouched and keeps its resolution.
>
> **Unofficial addon.** Not affiliated with or endorsed by the ModernityGTNH team. The build reads Modernity's textures from your own installation and redistributes none of them.

---

## Resource packs · 2.2.2

Every file is named `Modernity-GTNH-LabPBR-<module>-<version>.zip`.

| | Pack | Contents | Size |
|---|---|---|---|
| <img src="assets/icon-full.png" width="40"> | **Full 2.2.2** | Everything below, stacked in priority order. Install just this one. | 63.4 MB |
| <img src="assets/icon-normals.png" width="40"> | **Normals 2.2.2** | 33,101 `_n` + 29,232 `_s`, paired to the albedo resolution in your pack stack | 61.7 MB |
| <img src="assets/icon-metals.png" width="40"> | **Metals 2.2.2** | 5,167 `_s` for metal surface properties | 3.6 MB |
| <img src="assets/icon-emissive.png" width="40"> | **Emissive 3.2.2** | 980 `_s` for indicator lights, screens, hatch accents and light strips | 0.5 MB |

Use **Full** unless you want to toggle one layer independently. For a modular installation, arrange the packs from highest to lowest priority as `Emissive → Metals → Normals` (see [docs/load-order.md](docs/load-order.md)).

## Requirements

- GTNH, Minecraft 1.7.10 (`pack_format: 1`). This release's client texture audit used 2.9.3-official
- [Modernity-GTNH](https://github.com/ModernityGTNH/Modernity-GTNH) 32× — what the maps were built and tuned against
- [Angelica](https://github.com/GTNewHorizons/Angelica) — provides `AtlasPBRLoader`
- Complementary Shaders (r5.5+) with **`RP_SUPPORT=3`**

The released maps use the resolutions of the Modernity stack at build time. Check dimensions before using other albedo packs.

This corrective build uses the 32× S2X albedo. Leave `Modernity32x-Restore-v1.zip` disabled because it replaces some 32× standby panels with unrelated 16× animations. Blank layers supplied by S2X remain transparent. The optional CoilHD pack supplies the 64× animated coil colours.

The EMT Ethereal Macerator shares one surface across both states. To match its colours as well, [generate the optional local display patch](docs/building.md#optional-emt-display) from your own S2X pack and enable it below Full.

## Install

1. Download `Modernity-GTNH-LabPBR-Full-2.2.2.zip` from the [2.2.2 release](https://github.com/ImgoodWK/Modernity-GTNH-LabPBR/releases/tag/v2.2.2) into `.minecraft/resourcepacks/`
2. Options → Resource Packs → disable older Full and modular packs. Enable the new Full **at the top** of the selected list. Keep S2X above Modernity and leave Restore disabled.
3. `F3+T` to reload

## What it looks like

<!--
Screenshot slots — four left/right composites, 1500 px wide, 16:9:

  assets/compare-casing.png    machine casing at a grazing angle
  assets/compare-hatch.png     energy hatch in a dark room
  assets/compare-ae2.png       AE2 controller status lights
  assets/compare-room.png      whole machine room

Left half = packs disabled, right half = Modernity-GTNH-LabPBR-Full enabled.
Same camera position, same time of day, same FOV, HUD hidden with F1.
Once the files exist, replace this comment with one image per section below
and keep the table as the fallback text.
-->

| | Without the packs | With |
|---|---|---|
| Machine casing | flat, no specular | bevels + metal reflection |
| Energy hatch | dead panel | colour block + indicator lit |
| AE2 controller | uniform | status lights glow |

The emissive layer is the one people notice first, because GT does not draw hatch lights as separate glow sprites — the whole panel simply goes dark in a dim room until this pack is installed.

## How it works

Everything is generated from the albedo that is already on disk, at the albedo's own resolution:

- **Normals** — a tangent-space normal derived from the albedo's luminance structure; `z` also feeds `materialAO`, so recessed detail darkens on its own.
- **Specular** — smoothness from local contrast, `f0` classified as metal / non-metal. GT casings are hard-set to `G = 255` because Complementary only uses the texture's own colour for reflections when `f0 == 1.0`; anything below that is remapped to one of eight hard-coded metal tints.
- **Emissive** — the hard part. GT does not draw lights as `_GLOW` sprites on hatches; a hatch face is four *independent* sprites stacked in one pass (`base`, `OVERLAY_PIPE_IN`, `OVERLAY_PIPE_COLORS[n]`, `FLUID_IN_SIGN`). Only writing those overlays' own `_s` makes the indicators glow. Emissive strength is written through the inverse of Complementary's `pow(a, 2.5 + 2a)` curve, capped at `A = 254` (255 disables emission entirely).

Full details, including the channel semantics and the pairing rule: [docs/how-it-works.md](docs/how-it-works.md).

## Known limitations

| Symptom | Cause |
|---|---|
| Magenta/black blocks on some GTNL machines | `sciencenotleisure` ships those pixels magenta on purpose — not a missing texture, not this pack |
| Animated `_s` maps `IndexOutOfBoundsException` in the log | Angelica bug with multi-frame `_s`. Check the source animation metadata and the winning layer for that path |
| Glow looks wrong on a mod we do not know | Generated from content heuristics; open an issue with the sprite path |

More: [docs/troubleshooting.md](docs/troubleshooting.md).

## Build the original modules from source

The scripts build every pack from your own instance — no third-party assets are distributed with this repo, and nothing is upscaled.

```bash
cd .minecraft/versions/<your-instance>/
python src/build_normals.py  --go     # -> build/Normals.zip
python src/build_metals.py   --go     # -> build/Metals.zip
python src/build_emissive.py --go     # -> build/Emissive.zip
python src/publish_packs.py  --go     # -> resourcepacks/Modernity-GTNH-LabPBR-*.zip
```

Requires Python 3.9+, standard library only. `build_normals.py` is the pairing
stage: it expects the base maps at 16, 32 and 64 px in `build/normals-{16,32,64}x.zip`
and merges the right variant per sprite. See [docs/building.md](docs/building.md).

## Credits

- GTNH, GregTech, Applied Energistics 2 and every other mod whose textures these maps were derived from
- Angelica for `AtlasPBRLoader`
- Complementary for the shader-side channel layout this project targets

Not affiliated with or endorsed by the GTNH team, Modernity, Neon, or Complementary.

## License

- Code (`src/`, scripts): **MIT**
- Generated maps (`.zip` releases): **CC BY-SA 4.0**

You may redistribute and modify the packs with attribution and the same license. Commercial resale is not permitted.
