# Load order

Minecraft 1.7.10 displays the highest priority first in the selected pack
list. In `options.txt` the same pack comes last in `resourcePacks`.

## Full 2.2.2

The audited GTNH 2.9.3 client uses this order, from top to bottom.

```
Modernity-GTNH-LabPBR-Full-2.2.2.zip
EMT-S2X-Controller-Fix-1.0.zip
ProceduralNormals-CoilHD-64x-v1.zip
Modernity-32x-S2X-v2.zip
AE2-Dark-Mode.v.1.24.zip
Modernity-GTNH-Dark-UI-2026-11-02.zip
Modernity-2.9.x-2026-10-26.zip
1UU-Tex-2.9x
```

Full contains only normal and specular maps for block textures. It leaves the
colour images and their animation metadata to the source packs. None of
the seven other packs above overlaps a Full map in the audited instance.

The EMT entry is an [optional local patch](building.md#optional-emt-display).
It adds one S2X running face for the Ethereal Macerator. Skip that entry
if you have not built it. Full works independently of this patch.

Keep older LabPBR packs and `Modernity32x-Restore-v1.zip` disabled. Restore
replaces some 32× standby panels with 16× animations. The GTNotLeisure Large
Centrifuge uses one of these panels. With Restore disabled, deliberately
empty S2X overlays stay transparent.

## Separate modules

To use modules, replace Full with the following three entries, keeping
the rest of the list in order.

```
Modernity-GTNH-LabPBR-Emissive-3.2.2.zip
Modernity-GTNH-LabPBR-Metals-2.2.2.zip
Modernity-GTNH-LabPBR-Normals-2.2.2.zip
```

Emissive supplies the light masks. Metals adjusts the underlying reflective
surfaces. Normals fills the remaining paths. The build checks that the merged
files are byte-identical to Full.

## Confirm in game

Apply the selection or restart the client after an external change to
`options.txt`. Press F3+T to reload resources after updating files in an
already selected pack. On the centrifuge, check that the frame stays in
place as the screen and warning strip light up. Compare a flat row of
casings with edges next to hatches. See [troubleshooting](troubleshooting.md).
