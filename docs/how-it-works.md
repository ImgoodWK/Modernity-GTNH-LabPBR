# How it works

Everything here targets one specific stack: **Angelica `AtlasPBRLoader` + Complementary `RP_SUPPORT = 3`**. The channel maths below comes from reading those two, not from documentation.

## 1. Resolution pairing

`AtlasPBRLoader` resamples any `_n` / `_s` to the size of its albedo sprite. So:

| `_s` size vs albedo | Result |
|---|---|
| larger | downsampled — wasted atlas space and VRAM |
| smaller | upsampled — soft, blocky specular |
| **identical** | straight 1:1 pass, zero resampling |

Every map in this project is generated at **exactly** the albedo's pixel size. That is also why the packs cannot simply ship one fixed resolution: a 16× albedo and a 32× albedo need different `_n` / `_s` files for the same path.

Where the albedo only exists inside a mod jar (~48 % of GT sprites), the build scans the jar's central directory for the real PNG header instead of assuming 16×.

## 2. Specular channel layout (`RP_SUPPORT = 3`)

```glsl
smoothness       = specularMap.r;
f0               = specularMap.g;
metalness        = f0 >= 0.9 ? 1.0 : 0.0;      // hard threshold
materialAO       = normalMap.z;
materialEmissive = specularMap.a < 1.0 ? specularMap.a : 0.0;
```

Two consequences that are easy to get wrong:

**Metals must use `G = 255`.** In `ggx.glsl`, when `metalness > 0.5`:

```glsl
if (f0 < 1.0)  specularColor *= GetMetalCol(f0);   // 8 hard-coded tints
else           specularColor *= rawAlbedo;         // the texture's own colour
```

`GetMetalCol` only knows eight colours. Any GT casing dyed red, purple or green would reflect the wrong hue. Setting `G = 255` is the only way to get the texture's own colour into the reflection.

**Non-metal `f0` is 0.02–0.08.** Real dielectrics sit in that range. A common mistake in hand-made packs is `G = 127` (f0 = 0.5), which is physically absurd and produces a plasticky sheen.

## 3. Emissive gamma

```glsl
materialEmissive = pow(a, 2.5 + 2 * a);   // a = specularMap.a / 255, only if a < 1.0
```

The curve is steeply non-linear and **`A = 255` disables emission entirely** (`a < 1.0` is false). So the target emissive value `e` must be inverse-gamma'd before it is written:

```
A = inv_gamma(e),  capped at 254
```

Writing `e` linearly means a desired 0.2 lands at `0.2^(4.5) = 0.0014` — invisible. The build solves the inverse with an 18-step bisection per intensity level and caches the table.

## 4. Where emissive actually goes

GT does not put a `_GLOW` sprite on hatches. `javap MTEHatchInput#getTexturesActive` shows a hatch face is **four independent sprites drawn in one pass**:

```
[ base casing ] + [ OVERLAY_PIPE_IN ] + [ OVERLAY_PIPE_COLORS[n] ] + [ FLUID_IN_SIGN ]
   machine hull      in/out frame            16 colour stripe            in/out lamp
```

None of them ends in `_GLOW`, so an emissive pass that only looks for `_GLOW` / `_Bright` misses every hatch, bus, maintenance hatch and muffler in the pack.

Worse: giving the **base** casing an `A` channel is wrong. The glow sprite is drawn on top at full brightness; adding emission to the base makes the dark casing itself glow and double-exposes where the two overlap. The `A` channel must be written on the **overlay's own** `_s`.

The build classifies overlay families by name (`OVERLAY_ENERGY_*`, `OVERLAY_PIPE_(IN|OUT)`, `FLUID_*_SIGN`, `OVERLAY_ME_*`, …) and assigns each a gain:

| family | gain | why |
|---|---|---|
| sign / wireless | 1.00 | actual indicator lamps |
| pipe-color | 0.95 | 16 colour stripes |
| energy | 0.92 | tier blocks, laser windows |
| me | 0.90 | status lights, crafting grid |
| pipe | 0.85 | in/out frames |
| automation / detector | 0.70–0.85 | small panel marks |
| maintenance | 0.62 | a plate, not a lamp |
| muffler | 0.72 | hot vent |

## 5. Mask generation

### Normals

Luminance → blur → gradient → tangent-space normal. `normalMap.z` doubles as `materialAO`, so recessed areas darken automatically.

### Specular

Local contrast → smoothness (`R`). Metal classification is content-based for GT (opaque fraction, mean luminance, saturation) and name-based for other mods, because GT casing names (`block3`, `FUSIONI_3`, `pipeTiny`) carry no semantic information.

### Emissive

Per-pixel thresholds produce speckled results: shading inside one light face, colour seams and anti-aliased edges all fall below the cutoff, leaving a glowing shape full of dark dots. The build therefore classifies by **colour region**:

1. quantise opaque pixels to 3 bits/channel, accumulate `(area, mean luminance, mean saturation)` per bucket;
2. decide once per bucket — `lum ≥ 0.55`, or `sat ≥ 0.28 && lum ≥ 0.06`;
3. neutral grey (`sat < 0.12`) counts as casing, not as a lamp, unless the whole sprite is grey;
4. drop single-pixel buckets (anti-aliasing), then close 1 px seams;
5. **fill enclosed holes** — anything fully surrounded by lit pixels and not connected to the sprite border, within `min(max(24, 0.45·lit), max(24, 0.25·opaque))`, is filled with the mean of its lit neighbours.

Step 5 is what keeps the lightning bolt on a wireless energy hatch from having a black notch in the middle, and the maintenance hatch icon from reading as a hole. The area cap is what keeps genuine openings dark — ME crafting screens, pipe hatch mouths and energy hatch bores are far larger than the cap.

`qa_holes.py` reports the remainder; anything left is a real opening.

## 6. Why no albedo

The packs contain **only** `_n` and `_s`. Three reasons:

1. **Legal** — shipping modified copies of other people's textures is redistribution. Generated maps are data *about* the albedo, useless without it.
2. **Compatibility** — you keep your own texture pack, at its own resolution. Nothing is overwritten.
3. **Size** — the albedo in a full stack is 200 MB+; the maps are 80 MB and compress well.

The one module that does need albedo — the 32× restore pass — ships as a build
script only and is generated locally from your own jars. Its output is never
distributed, because it would contain third-party pixels copied verbatim.
