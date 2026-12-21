# Load order

The in-game list shows **highest priority first**. The topmost pack defining a file wins. Minecraft 1.7.10 stores the selected packs in `options.txt` from lowest to highest priority. The examples below follow the in-game list.

## Recommended: one pack

```
# top of the list — your albedo
1UU-Tex / Modernity / AE2-Dark / …

# bottom — this project
Modernity-GTNH-LabPBR-Full-2.2.0.zip
```

Nothing else to think about. The build check verifies that Full is an exact
merge of the three modules in priority order.

## Modular: three packs

```
# top of the list — your albedo
1UU-Tex / Modernity / AE2-Dark / …

# then, from highest to lowest priority
Modernity-GTNH-LabPBR-Emissive-3.2.0.zip   # 969 _s, highest priority
Modernity-GTNH-LabPBR-Metals-2.2.0.zip     # 5,167 _s, above Normals
Modernity-GTNH-LabPBR-Normals-2.2.0.zip    # 33,101 _n + 29,232 _s
```

Why this order:

| step | effect |
|---|---|
| Emissive | provides the highest-priority `_s` maps, including emissive accents |
| Metals | provides tuned metal surfaces in its 5,167 `_s` maps |
| Normals | fills in `_n` and `_s` paths that higher-priority packs do not define |

Emissive belongs at the top so its light masks and surface values win on overlapping paths.

Full 2.2.0 combines the three modules with their intended priority. The offline build check verifies its exact map set against that modular stack.

## Local-only module

If you built `build/restore.zip` yourself (see [building.md](building.md)), it goes directly above the 32× pack it repairs:

```
restore.zip                              # repaired glow layers, highest priority
Modernity-32x-S2X-v2.zip
Modernity-GTNH-LabPBR-Full-2.2.0.zip
```

It must sit above the damaged pack, or the pack's blank layer still wins.

## Checking that it took effect

1. `F3+T` to reload
2. Look at any GT machine casing at a grazing angle — flat before, bevels and reflection after
3. `latest.log` should have no `AtlasPBRLoader` lines mentioning `_s` unless you are running an animated-map pack from elsewhere
