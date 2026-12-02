# Troubleshooting

## Nothing changed at all

Work down this list in order:

1. **Is Angelica installed?** Without `AtlasPBRLoader` nothing reads `_n` / `_s`. OptiFine will not do it.
2. **Is a shader pack enabled?** PBR maps only matter when the shader uses them. Complementary with `RP_SUPPORT=3`.
3. **Check `RP_SUPPORT`.** In `shaders.properties` it must be `3`. `0` / `1` / `2` use different channel layouts and will misread the maps — smoothness lands in the wrong channel and everything looks either dead or blindingly glossy.
4. **Is the pack above your texture packs?** Last entry in `resourcePacks` wins. See [load-order.md](load-order.md).
5. **`F3+T`.** Adding a pack while the world is loaded does not always rebuild the atlas.

## Magenta and black squares on GTNL machines

Not a missing texture, and not this pack. `sciencenotleisure` ships those pixels magenta on purpose:

- `meta_block_glow/23.png` — 71 % magenta with a grey frame
- `meta_block_glow/24.png` — 100 % magenta

Verified pixel-by-pixel against the jar: 1UU, Modernity and the 32× pack all contain the same magenta. To confirm in ten seconds, disable every Modernity LabPBR pack and press `F3+T` — the magenta stays.

## `IndexOutOfBoundsException` on `_s` in the log

```
Unable to parse metadata from xxx_s.png : IndexOutOfBoundsException: Index: N, Size: N
```

`N` always equals `height / width`, i.e. the animation frame count. Angelica's `AtlasPBRLoader` cannot parse a **multi-frame** `_s` / `_n`; single-frame maps never trigger it.

Every map in this project is single-frame, so this pack cannot cause that error. If you see it, the offending file comes from another pack. To find which, list the `_s.png` entries in your packs and look for one whose height is a multiple of its width and larger than it:

```bash
python - <<'EOF'
import struct, zipfile, glob
for p in glob.glob('resourcepacks/*.zip'):
    with zipfile.ZipFile(p) as z:
        for n in z.namelist():
            if n.endswith('_s.png'):
                w, h = struct.unpack('>II', z.read(n)[16:24])
                if h > w and h % w == 0:
                    print(p, n, w, h)
EOF
```

## Glow is too strong / too weak / on the wrong part

Emissive is generated from content heuristics, so some sprites will be wrong. Two knobs in `src/build_emissive.py`:

```python
OVERLAY_FAMILIES = [ (regex, gain, tag), ... ]   # per-family brightness
GRAY_FLOOR = {'muffler': 0.30, 'maint': 0.50}    # grey plates: luminance needed to count as a lamp
```

and in the region classifier:

```python
hot = lum >= 0.55 or (sat >= 0.28 and lum >= 0.06)
```

Raise `0.55` to kill pale panels being lit; lower `0.28` to catch dimmer colour markers. Rebuild and compare with `src/preview_glow.py`, which renders a dark-scene preview of every map without launching the game.

If you report an issue, include the sprite path from the zip (e.g. `assets/gregtech/textures/blocks/iconsets/OVERLAY_PIPE_IN_s.png`) — with the path the mask can be inspected pixel by pixel.

## Specular looks like plastic wrap

Check that `f0` is in a sane range. Real dielectrics are 0.02–0.08; `G = 127` (f0 = 0.5) is a common hand-authoring mistake and produces a uniformly shiny, soapy look. Metals need `G = 255` — anything between 230 and 254 gets remapped to one of eight hard-coded metal tints in `ggx.glsl`, which is why a red casing would reflect grey.

## Some blocks have no normal map

Three causes:

- the albedo only exists inside a mod jar and the jar was not scanned (the build reports a count)
- the sprite is animated — see the Angelica bug above
- the sprite is a flat colour with no luminance structure, so the height field is empty and the map is dropped

## A 32× pack made things darker / killed indicator lights

Some 32× packs (Modernity 32×-S2X among them) override glow and indicator layers with transparent or single-frame versions. The layers do not disappear from the block — they are replaced by an empty image, so the light goes out.

Fix locally with `src/build_repair.py`, which compares every top-priority override against the jar and restores the erased / frozen / shrunken ones from the best lower-priority source. It writes `build/restore.zip` — **that output contains third-party pixels, so it is never distributed**. Keep it directly above the 32× pack it repairs, and keep it out of any release.

## Performance

`Normals` is 47,473 PNGs. Angelica uploads them into the atlas, so VRAM use scales with your albedo resolution, not with the number of maps. If you are short on VRAM:

- use `Normals` + `Emissive` and skip `Metals`
- or run 16× albedo packs; the maps pair down to 16× automatically
