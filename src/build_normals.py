# -*- coding: utf-8 -*-
"""Build ``build/Normals.zip`` — pair every ``_n`` / ``_s`` to its albedo's real size.

Two stages
    1. ``normals-{16,32,64}x.zip`` hold the base maps rendered at 16, 32 and
       64 px. They are produced separately and dropped into ``build/``.
    2. This script picks, for every sprite path, the base variant closest to the
       albedo's actual pixel width and merges the chosen files into one pack.

The pairing rule matters more than it looks:
    ``AtlasPBRLoader`` resamples every ``_n`` / ``_s`` to its albedo's size. A
    map larger than the albedo is downsampled (wasted atlas space), smaller is
    upsampled (blurry). Identical is the only size that passes through 1:1, so
    the packs cannot ship one fixed resolution — a 16 px and a 32 px albedo need
    different files at the same path.

About 48 % of GT sprites only exist inside a mod jar. For those the real PNG
width is read from the jar's central directory instead of assuming 16 px.

Usage
    python src/build_normals.py            # dry run, counts only
    python src/build_normals.py --go       # write the pack
"""
import io
import os
import re
import struct
import sys
import zipfile

RP = "resourcepacks"
MODS = "mods"
BUILD = "build"
OUT = os.path.join(BUILD, "Normals.zip")
MERGED = {v: os.path.join(BUILD, "normals-%dx.zip" % v) for v in (16, 32, 64)}

# Albedo sources, lowest priority first — later entries win.
ALBEDO_PACKS = [
    ("Modernity-32x-S2X-v2.zip", "zip"),
    ("AE2-Dark-Mode.v.1.24.zip", "zip"),
    ("Modernity-GTNH-Dark-UI-2026-11-02.zip", "zip"),
    ("Modernity-2.9.x-2026-10-26.zip", "zip"),
    ("1UU-Tex-2.9x", "dir"),
]


def png_dims(buf):
    return struct.unpack(">II", buf[16:24])


def zdims(z, n):
    with z.open(n) as f:
        return png_dims(f.read(26))


def build_albedo_sources():
    """Return [(name, zipobj|None, nameset|None, path)]."""
    out = []
    for name, kind in ALBEDO_PACKS:
        p = os.path.join(RP, name)
        if not os.path.exists(p):
            print("  [skip] missing %s" % name)
            continue
        if kind == "zip":
            z = zipfile.ZipFile(p)
            out.append((name, z, set(z.namelist()), p))
        else:
            s = set()
            for r, d, fs in os.walk(p):
                for f in fs:
                    s.add(os.path.relpath(os.path.join(r, f), p).replace("\\", "/"))
            out.append((name, None, s, p))
    return out


def albedo_width(base, srcs):
    """Return (frame width or None, source label)."""
    for name, z, names, path in srcs:
        if base not in names:
            continue
        if z is not None:
            try:
                return zdims(z, base)[0], name
            except Exception:
                return None, name
        fp = os.path.join(path, base)
        try:
            with io.open(fp, "rb") as f:
                return png_dims(f.read(26))[0], name
        except Exception:
            return None, name
    return None, None


def build_jar_index(targets):
    """Scan mods/*.jar central directories for the real width of each target."""
    idx = {}
    if not os.path.isdir(MODS):
        return idx
    jars = sorted(f for f in os.listdir(MODS) if f.lower().endswith(".jar"))
    done = 0
    for fn in jars:
        jp = os.path.join(MODS, fn)
        try:
            with zipfile.ZipFile(jp) as z:
                for n in z.namelist():
                    if n in targets and n not in idx:
                        try:
                            idx[n] = zdims(z, n)[0]
                        except Exception:
                            pass
        except Exception:
            continue
        done += 1
        if done % 50 == 0:
            print("    jar index %d/%d, %d hits" % (done, len(jars), len(idx)))
    return idx


def pick_variant(w):
    """Closest base variant at or above the target width.

    Downsampling a larger map beats upsampling a smaller one, so the bucket
    rounds up: anything up to 16 uses 16, up to 32 uses 32, the rest uses 64.
    """
    if w <= 16:
        return 16
    if w <= 32:
        return 32
    return 64


def _ensure(dirp):
    if not os.path.isdir(dirp):
        os.makedirs(dirp, exist_ok=True)


def main(go):
    if not os.path.exists(MERGED[32]):
        print("missing %s" % MERGED[32])
        return 1
    MZ = {v: zipfile.ZipFile(p) for v, p in MERGED.items() if os.path.exists(p)}

    mg = MZ[32]
    bases = sorted(set(
        re.sub(r"_[ns]\.png$", ".png", n)
        for n in mg.namelist() if n.endswith(("_n.png", "_s.png"))
    ))
    print("sprite paths: %d" % len(bases))

    srcs = build_albedo_sources()
    print("albedo sources: %s" % ", ".join(s[0] for s in srcs))

    # Resolve from the resource packs first, then fall back to the jars.
    width = {}
    fromp = {}
    for b in bases:
        w, s = albedo_width(b, srcs)
        if w is not None:
            width[b] = w
            fromp[b] = s
    print("resolved in packs: %d, remaining for jar scan: %d"
          % (len(width), len(bases) - len(width)))

    rest = set(b for b in bases if b not in width)
    jaridx = build_jar_index(rest) if rest else {}
    for b, w in jaridx.items():
        width[b] = w
        fromp[b] = "jar"
    unknown = [b for b in bases if b not in width]
    for b in unknown:
        width[b] = 16          # not in any jar: assume the GT default of 16 px
        fromp[b] = "assume16"
    print("jar hits: %d, assumed 16 px: %d" % (len(jaridx), len(unknown)))

    plan = {}
    for b in bases:
        plan[b] = pick_variant(width[b])

    import collections
    print()
    print("variant picked:", collections.Counter(plan.values()).most_common())
    print("albedo widths:", collections.Counter(width.values()).most_common(12))
    print("sources:", collections.Counter(fromp.values()).most_common(8))

    odd = [(b, width[b], plan[b]) for b in bases if width[b] not in (16, 32, 64)]
    print("paths outside 16/32/64: %d" % len(odd))
    for b, w, v in odd[:10]:
        print("   %-64s albedo %d -> map %d" % (b.split("/")[-1][:62], w, v))

    if not go:
        print()
        print("[dry run] pass --go to write the pack")
        return 0

    n_ok = s_ok = mc_ok = 0
    fallback = 0
    _ensure(BUILD)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zo:
        zo.writestr("pack.mcmeta", '''{
  "pack": {
    "pack_format": 1,
    "description": "\\u00a7bGTNH PBR\\u00a7r \\u00a77Normals\\u00a7r"
  }
}''')
        for b in bases:
            v = plan[b]
            zs = [v] + [x for x in (32, 16, 64) if x != v]
            for suf in ("_n.png", "_s.png"):
                n = b[:-4] + suf
                got = None
                for cand in zs:
                    z = MZ.get(cand)
                    if z and n in z.namelist():
                        got = cand
                        break
                if got is None:
                    continue
                if got != v:
                    fallback += 1
                zo.writestr(n, MZ[got].read(n))
                if suf == "_n.png":
                    n_ok += 1
                else:
                    s_ok += 1
                m = n + ".mcmeta"
                if m in MZ[got].namelist():
                    zo.writestr(m, MZ[got].read(m))
                    mc_ok += 1
    sz = os.path.getsize(OUT) / 1048576.0
    print()
    print("wrote %s  %.1f MB" % (os.path.basename(OUT), sz))
    print("  _n %d  _s %d  mcmeta %d  cross-variant fallback %d"
          % (n_ok, s_ok, mc_ok, fallback))
    return 0


if __name__ == "__main__":
    sys.exit(main("--go" in sys.argv))
