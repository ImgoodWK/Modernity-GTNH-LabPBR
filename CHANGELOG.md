# Changelog

All notable changes to this project are documented here.

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · Versioning: [SemVer](https://semver.org/)

## Versioning

- **MAJOR** — changes that alter how existing blocks look (new channel semantics, new gain scheme)
- **MINOR** — new coverage (more sprites, new module)
- **PATCH** — fixes to existing sprites (holes, wrong masks)

The modules are versioned independently so an issue report can be matched to the
exact pack that produced it.

## [2.2.2] — 2026-12-21

- Rebuilt from the original modules and verified all vanilla map checksums against 2.1.0.
- Recalculated 427 CTM normals and 421 associated base normals. The casing and its connected sheet use the same relief strength.
- Checked 36 GT++ controller pairs and 68 glow masks against S2X. Eleven matched designs share a surface, including the face used by GTNotLeisure's Large Centrifuge.
- Checked the sources and widths of 956 active/idle pairs. Added shared EMT macerator surface maps and an optional [local display patch](docs/building.md#optional-emt-display).
- Matched 112 CoilHD sprites to 64 px companions in both MCPatcher locations. Restored coil checks to the dimension audit.
- Verified the installed GTNH 2.9.3 stack with Full at highest priority and Restore disabled. See the [compatibility report](docs/compatibility-2.2.2.md).

## [2.2.1] — 2026-12-21

This first CTM pass disabled Restore and isolated GT-family atlas tiles.
It reused processed modules and omitted CoilHD from the size check.
Use 2.2.2 for the corrected build and audit.

## [2.2.0] — 2026-12-21

Built for GTNH 2.9.3-official. The [compatibility report](docs/compatibility-2.2.0.md)
covers all 305 mod archives and two nested support archives. The simulated
client stack pairs 34,523 of 38,712 block texture paths (89.18%). That is
5,075 more than Full 2.1.0 and 9,413 more than the installed Full 1.0.0.

### Changed

- Full includes 62,343 maps. It adds 7,452 paths over Full 2.1.0 and removes
  four obsolete GTSteamReborn sprite pairs without bases in this client.
  It retains all Full 1.0.0 paths and adds 14,860 layers over that release.
- Filled empty smoothness and reflectance on 81 GT++ and 5 TecTech surfaces
  while preserving blue and alpha. Retained the 2.1.0 vanilla materials.
- Added coverage for GregTech casing and material overlays, GT Simple Wireless
  Network matrix states, Chisel, Structura, ProjectRed, signs and road markings.
- Generated 16 correctly sized layers for eight SeamLab panels with oversized
  native companions. Reviewed animated faces keep their original colour frames.
- Published archive and namespace lists, unresolved paths and a JSON summary.
- Clarified modular order from highest priority to lowest as Emissive 3.2.0,
  Metals 2.2.0 and Normals 2.2.0.

### Validation

- All 19 offline tests passed. Archive integrity, module precedence, legacy
  retention and paired-image dimensions passed. No effective pairs were lost.
- The configured Structura 128× pack was unavailable. The scan covers local
  files only. Actual rendering has not been tested in-game.

## [2.1.0] — 2026-12-21

Expanded the local build into an offline-verified release with a dedicated
pass for vanilla block materials. Full 2.1.0, Normals 2.1.0 and Metals 2.1.0
ship with Emissive 3.1.0. Module versions are recorded separately in each
archive.

### Changed

- Refined 249 vanilla sprite surfaces across stone, wood, ore, glass, metal,
  rails, pistons and lights. Filled previously empty smoothness and reflectance
  channels on 151 sprites. Updated normal detail on 238 sprites.
- Added emission to lit accents on 12 vanilla sprites. The build verifies that
  the vanilla refinement preserves AO, height and blue specular-mask channels.
- All 177 fully opaque square vanilla sprites that have a map pair now have
  surface parameters. Vanilla map coverage is 303 of 349 sprites. Plant, crop,
  fluid and fire sprites remain outside this focused pass.
- Confined vanilla changes to block texture paths present in the Minecraft
  client. A CRC comparison confirms no changes to mod or other non-vanilla
  maps relative to Full 2.0.0.
- Added an original cover, four individual pack icons and the author name
  **Imgood** to pack descriptions and project readmes.
- Added a repeatable vanilla coverage audit, offline render comparisons and
  regression tests.

### Verification

- Ten offline regression tests pass.
- Archive integrity, paired dimensions, module precedence and vanilla coverage
  checks pass.
- The renders are offline lighting simulations. No in-game result is claimed.

## [1.0.0] — 2026-12-02

First public release. Four packs, no albedo included.

### Added

- **Modernity-GTNH-LabPBR-Normals** — 23,789 `_n` + 23,684 `_s` generated at the albedo's own resolution, so Angelica's `AtlasPBRLoader` passes them 1:1 with no resampling. Where the albedo exists only inside a mod jar, the build scans the jar's central directory for the real PNG header instead of assuming 16×.
- **Modernity-GTNH-LabPBR-Metals** — 5,144 `_s` with `f0` forced to `1.0` (`G = 255`) on GT metal casings. Complementary only uses the texture's own colour for metal reflections when `f0 == 1.0`; below that it remaps to one of eight hard-coded tints.
- **Modernity-GTNH-LabPBR-Emissive** — 939 `_s` covering GT hatches, buses, single-block machines, multiblock controllers, AE2 light layers, GTNL screens and TecTech holograms.
- **Modernity-GTNH-LabPBR-Full** — the three modules stacked in priority order. Byte-identical to installing them separately.

### Emissive notes

- Hatch faces carry **no `_GLOW` sprite**. `MTEHatchInput#getTexturesActive` returns four independent sprites drawn in one pass (`base`, `OVERLAY_PIPE_IN`, `OVERLAY_PIPE_COLORS[n]`, `FLUID_IN_SIGN`). Emission is written onto those overlays' own `_s`, not onto the casing — otherwise the dark casing glows and double-exposes against the light layer.
- Intensity is written through the inverse of Complementary's `pow(a, 2.5 + 2a)` curve, capped at `A = 254`. Writing linearly makes a 0.2 target land at 0.0014; `A = 255` disables emission entirely.
- Masks are classified by **colour region** (3 bit/channel buckets, one decision per bucket) rather than per pixel. Per-pixel thresholds leave speckles wherever one light face has internal shading, colour seams or anti-aliased edges.
- Enclosed holes inside a lit region are filled — this is what stops the wireless energy hatch lightning bolt from having a black notch and the maintenance hatch icon from reading as a hole. The area cap keeps genuine openings dark: ME crafting screens, pipe hatch mouths and energy hatch bores stay open.
- Family gains: sign/wireless 1.00, pipe-colour 0.95, energy 0.92, ME 0.90, pipe 0.85, automation 0.70, muffler 0.72, maintenance 0.62.

### Known issues

- Angelica throws `IndexOutOfBoundsException` on **multi-frame** `_s` / `_n`. All maps here are single-frame, so this project never triggers it.
- GTNL ships some machine faces magenta on purpose (`meta_block_glow/23–24`). Not a missing texture.
- Animated CTM tiles (coils, fusion glass) get single-frame maps; animated normals are not supported by the loader.
