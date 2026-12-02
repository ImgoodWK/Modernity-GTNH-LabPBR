"""Minimal PNG decode/encode built on the standard library only.

Decodes 8-bit greyscale, RGB, palette, greyscale+alpha and RGBA, honouring tRNS
and all four filter types; every decode returns an RGBA ``bytearray``. There is
no resampling beyond nearest-neighbour, which is all a pixel-art build needs.
"""
import struct, zlib

def _read_chunks(b):
    pos = 8; ihdr = None; idat = b''; plte = None; trns = None
    while pos + 8 <= len(b):
        ln = struct.unpack('>I', b[pos:pos+4])[0]
        typ = b[pos+4:pos+8]
        data = b[pos+8:pos+8+ln]
        if typ == b'IHDR': ihdr = struct.unpack('>IIBBBBB', data)
        elif typ == b'IDAT': idat += data
        elif typ == b'PLTE': plte = data
        elif typ == b'tRNS': trns = data
        elif typ == b'IEND': break
        pos += 12 + ln
    return ihdr, idat, plte, trns

def _unfilter(raw, w, h, nch, bpp_bits=8):
    stride = (w * nch * bpp_bits + 7) // 8
    bpp = max(1, nch * bpp_bits // 8)
    out = bytearray(); prev = bytearray(stride); p = 0
    for _ in range(h):
        f = raw[p]; p += 1
        line = bytearray(raw[p:p+stride]); p += stride
        if f == 1:
            for i in range(bpp, stride): line[i] = (line[i] + line[i-bpp]) & 255
        elif f == 2:
            for i in range(stride): line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i-bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i-bpp] if i >= bpp else 0
                c = prev[i-bpp] if i >= bpp else 0
                pp = a + prev[i] - c
                pa, pb, pc = abs(pp-a), abs(pp-prev[i]), abs(pp-c)
                pr = a if (pa <= pb and pa <= pc) else (prev[i] if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        out += line; prev = line
    return bytes(out), stride

def decode(b):
    """Return (w, h, rgba: bytearray), or (w, h, None) for an unsupported format."""
    ihdr, idat, plte, trns = _read_chunks(b)
    if not ihdr: return None, None, None
    w, h, bd, ct, comp, filt, il = ihdr
    if il != 0: return w, h, None
    try: raw = zlib.decompress(idat)
    except Exception: return w, h, None
    if bd == 8 and ct in (0, 2, 3, 4, 6):
        nch = {0:1, 2:3, 3:1, 4:2, 6:4}[ct]
        px, stride = _unfilter(raw, w, h, nch)
        out = bytearray(w*h*4)
        for y in range(h):
            row = y*stride
            for x in range(w):
                o = (y*w+x)*4; s = row + x*nch
                if ct == 0:
                    v = px[s]; out[o:o+4] = bytes((v,v,v,255))
                elif ct == 2:
                    out[o:o+3] = px[s:s+3]; out[o+3] = 255
                elif ct == 3:
                    idx = px[s]; p3 = idx*3
                    out[o:o+3] = plte[p3:p3+3]
                    out[o+3] = trns[idx] if (trns and idx < len(trns)) else 255
                elif ct == 4:
                    v = px[s]; out[o:o+3] = bytes((v,v,v)); out[o+3] = px[s+1]
                else:
                    out[o:o+4] = px[s:s+4]
        return w, h, out
    if bd in (1, 2, 4) and ct == 3:
        per = 8 // bd; mask = (1 << bd) - 1
        px, stride = _unfilter(raw, w, h, 1, bd)
        out = bytearray(w*h*4)
        for y in range(h):
            for x in range(w):
                byte = px[y*stride + x//per]
                sh = 8 - bd*(x % per + 1)
                idx = (byte >> sh) & mask
                o = (y*w+x)*4; p3 = idx*3
                out[o:o+3] = plte[p3:p3+3]
                out[o+3] = trns[idx] if (trns and idx < len(trns)) else 255
        return w, h, out
    if bd in (1, 2, 4) and ct == 0:
        per = 8 // bd; mask = (1 << bd) - 1; scale = 255 // mask
        px, stride = _unfilter(raw, w, h, 1, bd)
        out = bytearray(w*h*4)
        for y in range(h):
            for x in range(w):
                byte = px[y*stride + x//per]
                sh = 8 - bd*(x % per + 1)
                v = ((byte >> sh) & mask) * scale
                o = (y*w+x)*4; out[o:o+4] = bytes((v,v,v,255))
        return w, h, out
    if bd == 4 and ct == 3:
        rowbytes = (w+1)//2
        px, stride = _unfilter(raw, w, h, 1, 4)
        out = bytearray(w*h*4)
        for y in range(h):
            for x in range(w):
                byte = px[y*stride + x//2]
                idx = (byte >> 4) if x % 2 == 0 else (byte & 15)
                o = (y*w+x)*4; p3 = idx*3
                out[o:o+3] = plte[p3:p3+3]
                out[o+3] = trns[idx] if (trns and idx < len(trns)) else 255
        return w, h, out
    return w, h, None

def encode(w, h, rgba):
    rows = b''.join(b'\x00' + bytes(rgba[y*w*4:(y+1)*w*4]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t+d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 6))
            + chunk(b'IEND', b''))

def scale_nn(w, h, rgba, z):
    out = bytearray(w*z*h*z*4)
    for y in range(h):
        row = rgba[y*w*4:(y+1)*w*4]
        for k in range(z):
            o = ((y*z+k)*w*z)*4
            for x in range(w):
                out[o+x*z*4:o+x*z*4+4] = row[x*4:x*4+4]
                for j in range(1, z):
                    out[o+x*z*4+j*4:o+x*z*4+j*4+4] = row[x*4:x*4+4]
    return out

def magenta_ratio(w, h, rgba, th=200):
    n = 0; tot = 0
    for i in range(0, len(rgba), 4):
        a = rgba[i+3]
        if a < 8: continue
        tot += 1
        r, g, b = rgba[i], rgba[i+1], rgba[i+2]
        if r > th and g < 60 and b > th: n += 1
    return (n/tot if tot else 0.0), tot, n
