# Changelog

All notable changes to this project are documented here.

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · Versioning: [SemVer](https://semver.org/)

## Versioning

- **MAJOR** — changes that alter how existing blocks look (new channel semantics, new gain scheme)
- **MINOR** — new coverage (more sprites, new module)
- **PATCH** — fixes to existing sprites (holes, wrong masks)

The modules are versioned independently so an issue report can be matched to the
exact pack that produced it. `Emissive` ships as `2.1.0` while the others are
`1.0.0`.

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
