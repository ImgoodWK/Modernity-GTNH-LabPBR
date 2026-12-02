# Load order

The pack list is ordered **highest priority first**: the entry at the top of the list wins, and anything it does not define falls through to the entries below it. `options.txt` stores the same array in the same order, first entry first.

## Recommended: one pack

```
# top of the list — your albedo
1UU-Tex / Modernity / AE2-Dark / …

# bottom — this project
Modernity-GTNH-LabPBR-Full-1.0.0.zip
```

Nothing else to think about. `Full` is byte-identical to stacking the three modules, verified by sampling 300 files against each source pack.

## Modular: three packs

```
# top of the list — your albedo
1UU-Tex / Modernity / AE2-Dark / …

# then, in this exact order
Modernity-GTNH-LabPBR-Normals-1.0.0.zip    # 23,789 _n + 23,684 _s
Modernity-GTNH-LabPBR-Metals-1.0.0.zip     # 5,144 _s, overrides Normals
Modernity-GTNH-LabPBR-Emissive-2.1.0.zip   # 939 _s, overrides both
```

Why this order:

| step | effect |
|---|---|
| Normals | fills in every `_n` / `_s` that has no better source |
| Metals | rewrites `R/G/B` of 5,144 `_s` so GT casings become `f0 = 1.0` |
| Emissive | replaces 939 `_s` outright with `R=G=B=0, A=emissive` |

Emissive has to be last. Its files are matte by design (`R = 0`, `G = 0`); if Metals sat on top of them, every indicator lamp would become chrome instead of a lamp.

The 412 files that Metals and Emissive both claim are all indicator sprites — `AUTOMATION_*` panels, `BlockQRingCornerLight`, `OVERLAY_*_GLOW`. Metals classifies them as metal because they are bright and hit the GT iconset path; the correct answer for a light is non-metal, which is exactly what Emissive's version gives.

## Local-only module

If you built `build/restore.zip` yourself (see [building.md](building.md)), it goes directly above the 32× pack it repairs:

```
Modernity-32x-S2X-v2.zip
restore.zip                              # glow layers the 32x pack erased or froze
Modernity-GTNH-LabPBR-Full-1.0.0.zip
```

It must sit above the damaged pack, or the pack's blank layer still wins.

## Checking that it took effect

1. `F3+T` to reload
2. Look at any GT machine casing at a grazing angle — flat before, bevels and reflection after
3. `latest.log` should have no `AtlasPBRLoader` lines mentioning `_s` unless you are running an animated-map pack from elsewhere
