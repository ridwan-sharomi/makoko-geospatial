"""Reads one window of a cloud-optimised GeoTIFF from saved byte ranges (reclamation measurement).

Pure functions of the bytes: no network, no clock, no randomness.
- parse_header(b): the first image (IFD0) of a classic TIFF: size, tiles, compression, predictor, georeference.
- plan(h, bbox, res_out): which pixels and tiles cover a bounding box; checks that the grid is aligned.
- decode_window(h, plan, tiles): the window as a numpy array (DEFLATE, horizontal predictor), own decoder.
- gdal_window(header_bytes, h, plan, tiles): the same window decoded by GDAL (rasterio) from the same bytes,
  used as a second, established decoder (check C5)."""
import math
import struct
import zlib

import numpy as np

TAGS = {256: "width", 257: "height", 258: "bits", 259: "compression", 277: "spp", 284: "planar",
        317: "predictor", 322: "tile_w", 323: "tile_h", 324: "tile_offsets", 325: "tile_counts",
        339: "sample_format", 33550: "pixel_scale", 33922: "tiepoint", 34735: "geokeys", 42113: "nodata"}
TYPES = {1: ("B", 1), 2: ("s", 1), 3: ("H", 2), 4: ("I", 4), 11: ("f", 4), 12: ("d", 8)}


def parse_header(b):
    bo = "<" if b[:2] == b"II" else ">"
    if b[:2] not in (b"II", b"MM") or struct.unpack(bo + "H", b[2:4])[0] != 42:
        raise ValueError("not a classic TIFF")
    off = struct.unpack(bo + "I", b[4:8])[0]
    n = struct.unpack(bo + "H", b[off:off + 2])[0]
    h = {"byteorder": bo, "ifd0": off, "n_entries": n, "array_pos": {}}
    for i in range(n):
        e = b[off + 2 + 12 * i: off + 14 + 12 * i]
        tag, typ, cnt = struct.unpack(bo + "HHI", e[:8])
        if tag not in TAGS:
            continue
        if typ not in TYPES:
            raise ValueError(f"tag {tag}: type {typ} not supported")
        fmt, size = TYPES[typ]
        total = size * cnt
        if total <= 4:
            raw, pos = e[8:8 + total], off + 2 + 12 * i + 8
        else:
            pos = struct.unpack(bo + "I", e[8:12])[0]
            if pos + total > len(b):
                raise ValueError(f"tag {tag} lies beyond the saved header ({pos + total} > {len(b)} bytes)")
            raw = b[pos:pos + total]
        if typ == 2:
            val = raw.rstrip(b"\x00").decode("ascii")
        else:
            val = list(struct.unpack(bo + fmt * cnt, raw))
            if cnt == 1 and tag not in (324, 325):
                val = val[0]
        h[TAGS[tag]] = val
        h["array_pos"][tag] = (pos, typ, cnt)
    for k in ("width", "height", "bits", "compression", "tile_w", "tile_h", "tile_offsets", "tile_counts",
              "pixel_scale", "tiepoint", "geokeys"):
        if k not in h:
            raise ValueError(f"missing TIFF field {k}")
    if h.get("spp", 1) != 1:
        raise ValueError("more than one sample per pixel")
    if h["compression"] not in (8, 32946):
        raise ValueError(f"compression {h['compression']} not supported (DEFLATE only)")
    if h.get("predictor", 1) not in (1, 2):
        raise ValueError(f"predictor {h['predictor']} not supported")
    if h.get("sample_format", 1) != 1 or h["bits"] not in (8, 16):
        raise ValueError("only unsigned 8- or 16-bit integers are supported")
    gk = h["geokeys"]
    keys = {gk[4 + 4 * i]: (gk[5 + 4 * i], gk[7 + 4 * i]) for i in range(gk[3])}
    if keys.get(1025, (0, 1))[1] != 1:
        raise ValueError("raster is not PixelIsArea")
    h["epsg"] = keys.get(3072, (0, 0))[1]
    sx, sy = h["pixel_scale"][0], h["pixel_scale"][1]
    i0, j0, x0, y0 = h["tiepoint"][0], h["tiepoint"][1], h["tiepoint"][3], h["tiepoint"][4]
    h["x0"], h["y0"], h["res"] = x0 - i0 * sx, y0 + j0 * sy, sx
    if sx != sy:
        raise ValueError("pixels are not square")
    h["tiles_across"] = math.ceil(h["width"] / h["tile_w"])
    h["dtype"] = np.dtype(("u1" if h["bits"] == 8 else "u2")).newbyteorder(bo)
    return h


def plan(h, bbox, res_out=10.0):
    """Pixels of this file that cover bbox = (x0, y0, x1, y1), and the tiles that hold them.
    The output grid has res_out pixels; a file pixel must cover a whole number of output pixels."""
    x0, y0, x1, y1 = bbox
    r = h["res"]
    f = r / res_out
    if abs(f - round(f)) > 1e-9 or round(f) < 1:
        raise ValueError(f"file resolution {r} m is not a multiple of {res_out} m")
    f = int(round(f))
    c_out = (x0 - h["x0"]) / res_out
    r_out = (h["y0"] - y1) / res_out
    if abs(c_out - round(c_out)) > 1e-6 or abs(r_out - round(r_out)) > 1e-6:
        raise ValueError("window is not aligned with the file's pixel grid")
    c_out, r_out = int(round(c_out)), int(round(r_out))
    W, H = int(round((x1 - x0) / res_out)), int(round((y1 - y0) / res_out))
    col0, row0 = c_out // f, r_out // f
    col1, row1 = (c_out + W + f - 1) // f, (r_out + H + f - 1) // f
    if col0 < 0 or row0 < 0 or col1 > h["width"] or row1 > h["height"]:
        raise ValueError("window extends beyond the file")
    tw, th = h["tile_w"], h["tile_h"]
    tiles = [tr * h["tiles_across"] + tc for tr in range(row0 // th, (row1 - 1) // th + 1)
             for tc in range(col0 // tw, (col1 - 1) // tw + 1)]
    ranges = []                       # contiguous byte ranges, each [start, end_inclusive, [tile ids]]
    for t in tiles:
        o, c = h["tile_offsets"][t], h["tile_counts"][t]
        if c == 0:
            raise ValueError(f"tile {t} is empty")
        if ranges and ranges[-1][1] + 1 == o:
            ranges[-1][1] = o + c - 1
            ranges[-1][2].append(t)
        else:
            ranges.append([o, o + c - 1, [t]])
    return {"factor": f, "col0": col0, "row0": row0, "col1": col1, "row1": row1, "sub_c": c_out - col0 * f,
            "sub_r": r_out - row0 * f, "W": W, "H": H, "tiles": tiles, "ranges": ranges}


def tile_bytes(h, p, blobs):
    """blobs: {(start, end): bytes} for every range in the plan. Returns {tile id: compressed bytes}."""
    out = {}
    for s, e, ids in p["ranges"]:
        b = blobs[(s, e)]
        if len(b) != e - s + 1:
            raise ValueError("saved range has the wrong length")
        for t in ids:
            o, c = h["tile_offsets"][t] - s, h["tile_counts"][t]
            out[t] = b[o:o + c]
    return out


def _decode_tile(h, raw):
    a = np.frombuffer(zlib.decompress(raw), dtype=h["dtype"])
    if a.size != h["tile_w"] * h["tile_h"]:
        raise ValueError("tile has the wrong size")
    a = a.reshape(h["tile_h"], h["tile_w"]).astype(h["dtype"].newbyteorder("="))
    if h.get("predictor", 1) == 2:
        a = np.cumsum(a, axis=1, dtype=a.dtype)          # undo horizontal differencing (wraps like the encoder)
    return a


def _assemble(h, p, tile_arrays):
    tw, th = h["tile_w"], h["tile_h"]
    out = np.zeros((p["row1"] - p["row0"], p["col1"] - p["col0"]), dtype=h["dtype"].newbyteorder("="))
    for t, a in tile_arrays.items():
        tr, tc = divmod(t, h["tiles_across"])
        r0, c0 = tr * th, tc * tw
        rs, re_ = max(r0, p["row0"]), min(r0 + th, p["row1"])
        cs, ce = max(c0, p["col0"]), min(c0 + tw, p["col1"])
        out[rs - p["row0"]:re_ - p["row0"], cs - p["col0"]:ce - p["col0"]] = a[rs - r0:re_ - r0, cs - c0:ce - c0]
    return _to_output_grid(out, p)


def _to_output_grid(a, p):
    f = p["factor"]
    if f > 1:
        a = np.repeat(np.repeat(a, f, axis=0), f, axis=1)
    return a[p["sub_r"]:p["sub_r"] + p["H"], p["sub_c"]:p["sub_c"] + p["W"]]


def decode_window(h, p, tiles):
    return _assemble(h, p, {t: _decode_tile(h, tiles[t]) for t in p["tiles"]})


def gdal_window(header_bytes, h, p, tiles):
    """Second decoder: a compact TIFF (saved header, offsets pointing at the saved tiles, overviews cut off)
    read by GDAL through rasterio, in memory. Same bytes, independent code."""
    import rasterio
    from rasterio.io import MemoryFile
    from rasterio.windows import Window
    bo = h["byteorder"]
    hb = bytearray(header_bytes)
    pos_o, _, n = h["array_pos"][324]
    pos_c, typ_c, _ = h["array_pos"][325]
    if h["array_pos"][324][1] != 4:
        raise ValueError("tile offsets are not 32-bit")
    body, new_off = bytearray(), {}
    for t in p["tiles"]:
        new_off[t] = len(hb) + len(body)
        body += tiles[t]
    cfmt = "I" if typ_c == 4 else "H"
    for t in range(n):
        struct.pack_into(bo + "I", hb, pos_o + 4 * t, new_off.get(t, 0))
        struct.pack_into(bo + cfmt, hb, pos_c + (4 if cfmt == "I" else 2) * t, h["tile_counts"][t] if t in new_off else 0)
    struct.pack_into(bo + "I", hb, h["ifd0"] + 2 + 12 * h["n_entries"], 0)      # no further images (overviews)
    with MemoryFile(bytes(hb) + bytes(body)) as mf, mf.open() as src:
        a = src.read(1, window=Window(p["col0"], p["row0"], p["col1"] - p["col0"], p["row1"] - p["row0"]))
        geo = (src.crs.to_epsg(), src.transform.c, src.transform.f, src.transform.a)
    return _to_output_grid(a, p), geo
