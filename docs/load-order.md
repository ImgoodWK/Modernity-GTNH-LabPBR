# Load order

The pack list is ordered **highest priority first**: the entry at the top of the list wins, and anything it does not define falls through to the entries below it. `options.txt` stores the same array in the same order, first entry first.

## Recommended: one pack

```
# top of the list — your albedo
1UU-Tex / Modernity / AE2-Dark / …

# bottom — this project
Modernity-GTNH-LabPBR-Full-2.1.0.zip
```

Nothing else to think about. The build check verifies that Full is an exact
merge of the three modules in priority order.

## Modular: three packs

```
# top of the list — your albedo
1UU-Tex / Modernity / AE2-Dark / …

# then, in this exact order
Modernity-GTNH-LabPBR-Normals-2.1.0.zip    # 28,032 _n + 26,857 _s
Modernity-GTNH-LabPBR-Metals-2.1.0.zip     # 5,167 _s, overrides Normals
Modernity-GTNH-LabPBR-Emissive-3.1.0.zip   # 969 _s, takes highest priority
```

Why this order:

| step | effect |
|---|---|
| Normals | fills in every `_n` / `_s` that has no better source |
| Metals | provides the tuned metal surfaces in its 5,167 `_s` maps |
| Emissive | provides the highest-priority `_s` maps, including emissive accents |

Emissive has to be last so its light masks and surface values win on overlapping paths.

Full 2.1.0 combines the three modules with their intended priority. The offline build check verifies its exact map set against that modular stack.

## Local-only module

If you built `build/restore.zip` yourself (see [building.md](building.md)), it goes directly above the 32× pack it repairs:

```
Modernity-32x-S2X-v2.zip
restore.zip                              # glow layers the 32x pack erased or froze
Modernity-GTNH-LabPBR-Full-2.1.0.zip
```

It must sit above the damaged pack, or the pack's blank layer still wins.

## Checking that it took effect

1. `F3+T` to reload
2. Look at any GT machine casing at a grazing angle — flat before, bevels and reflection after
3. `latest.log` should have no `AtlasPBRLoader` lines mentioning `_s` unless you are running an animated-map pack from elsewhere
