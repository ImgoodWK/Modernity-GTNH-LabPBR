# GTNH PBR

Procedurally generated **normal, specular and emissive maps** for GTNH 2.8.x / 2.9.0 (Minecraft 1.7.10).

Nearly 24,000 block sprites in GTNH have never had a PBR map. This project generates them from the albedo that ships with the modpack, so every machine casing, cable, pipe and hatch picks up real bevels, metal reflections and glowing indicator lights under Complementary shaders.

> **The packs contain no albedo.** Only `_n` (normal) and `_s` (specular / emissive) files. Your existing texture packs stay untouched and keep their own resolution.

---

## Packs

| | Pack | Contents | Size |
|---|---|---|---|
| <img src="assets/icon-full.png" width="40"> | **GTNH-PBR-Full** | Everything below, stacked in priority order. Install just this one. | 73 MB |
| <img src="assets/icon-normals.png" width="40"> | **GTNH-PBR-Normals** | 23,789 `_n` + 23,684 `_s`, paired 1:1 with the albedo resolution in your pack stack | 74 MB |
| <img src="assets/icon-metals.png" width="40"> | **GTNH-PBR-Metals** | 5,144 `_s`, forces `f0 = 1.0` (`G = 255`) on GT metal casings so reflections use the texture's own colour | 2.5 MB |
| <img src="assets/icon-emissive.png" width="40"> | **GTNH-PBR-Emissive** | 939 `_s`, runs indicator lights, screens, energy hatch colour blocks and light strips | 0.4 MB |

Use **Full** unless you want to toggle one layer independently. If you install the three modules separately, keep them in the order `Normals → Metals → Emissive`; load order matters (see [docs/load-order.md](docs/load-order.md)).

## Requirements

- GTNH 2.8.x or 2.9.0, Minecraft 1.7.10 (`pack_format: 1`)
- [Angelica](https://github.com/GTNewHorizons/Angelica) — provides `AtlasPBRLoader`
- Complementary Shaders (r5.5+) with **`RP_SUPPORT=3`**
- Any albedo pack you already like; Modernity / Neon are *not* required

## Install

1. Download `GTNH-PBR-Full-1.0.0.zip` from the [latest release](https://github.com/ImgoodWK/gtnh-pbr/releases/latest) into `.minecraft/resourcepacks/`
2. Options → Resource Packs → enable it. It must sit **below** your texture packs, not above — the packs here carry no albedo, so they only fill in the `_n` / `_s` your texture pack does not define.
3. `F3+T` to reload

## What it looks like

<!--
Screenshot slots — four left/right composites, 1500 px wide, 16:9:

  assets/compare-casing.png    machine casing at a grazing angle
  assets/compare-hatch.png     energy hatch in a dark room
  assets/compare-ae2.png       AE2 controller status lights
  assets/compare-room.png      whole machine room

Left half = packs disabled, right half = GTNH-PBR-Full enabled.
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
| Animated `_s` maps `IndexOutOfBoundsException` in the log | Angelica bug with multi-frame `_s`. Every map here is single-frame, so it never triggers |
| Glow looks wrong on a mod we do not know | Generated from content heuristics; open an issue with the sprite path |

More: [docs/troubleshooting.md](docs/troubleshooting.md).

## Build from source

The scripts build every pack from your own instance — no third-party assets are distributed with this repo, and nothing is upscaled.

```bash
cd .minecraft/versions/<your-instance>/
python src/build_normals.py  --go     # -> build/Normals.zip
python src/build_metals.py   --go     # -> build/Metals.zip
python src/build_emissive.py --go     # -> build/Emissive.zip
python src/publish_packs.py  --go     # -> resourcepacks/GTNH-PBR-*.zip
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
