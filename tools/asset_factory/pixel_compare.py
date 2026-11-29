"""Strict pixel comparator for bounded, non-interlaced 8-bit RGB/RGBA captures.

File hashes are deliberately reported separately from decoded pixel identity.
Unsupported encodings fail closed; no external decoder dependency is needed.
"""
import hashlib
import struct
import zlib
from apex_lab_graphics import inspect as inspect_png

MAX_PIXELS = 4 * 1024 * 1024


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _decode(path, width, height):
    if not (0 < width * height <= MAX_PIXELS and width > 0 and height > 0):
        raise ValueError("capture dimensions outside pixel budget")
    receipt = inspect_png(path, width, height)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt["sha256"]:
        raise ValueError("capture changed during pixel inspection")
    offset = 8
    channels = 0
    chunks = []
    ended = False
    after_idat = False
    while offset < len(raw):
        if offset + 12 > len(raw):
            raise ValueError("truncated PNG chunk")
        size = struct.unpack_from(">I", raw, offset)[0]
        kind = raw[offset + 4:offset + 8]
        end = offset + 8 + size
        if end + 4 > len(raw):
            raise ValueError("truncated PNG payload")
        data = raw[offset + 8:end]
        if zlib.crc32(kind + data) & 0xffffffff != struct.unpack_from(">I", raw, end)[0]:
            raise ValueError("PNG chunk CRC mismatch")
        if kind == b"IHDR":
            if offset != 8 or size != 13:
                raise ValueError("invalid PNG header")
            w, h, depth, color, compression, filters, interlace = struct.unpack(">IIBBBBB", data)
            if (w, h) != (width, height) or depth != 8 or color not in (2, 6) or compression or filters or interlace:
                raise ValueError("unsupported capture PNG encoding")
            channels = 3 if color == 2 else 4
        elif kind == b"IDAT":
            if not channels or after_idat:
                raise ValueError("invalid PNG IDAT ordering")
            chunks.append(data)
        elif kind == b"IEND":
            if size or not chunks or end + 4 != len(raw):
                raise ValueError("invalid PNG end")
            ended = True
            break
        else:
            if chunks:
                after_idat = True
            if kind == b"tRNS" or not (kind[0] & 32) and kind != b"PLTE":
                raise ValueError("unsupported PNG chunk")
        offset = end + 4
    if not ended:
        raise ValueError("missing PNG end")
    stride = width * channels
    expected = (stride + 1) * height
    decoder = zlib.decompressobj()
    try:
        filtered = decoder.decompress(b"".join(chunks), expected + 1)
    except zlib.error as exc:
        raise ValueError("invalid PNG compressed pixels") from exc
    if len(filtered) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("PNG decoded length mismatch")
    previous = bytearray(stride)
    rgba = bytearray(width * height * 4)
    for y in range(height):
        start = y * (stride + 1)
        mode = filtered[start]
        if mode > 4:
            raise ValueError("invalid PNG row filter")
        row = bytearray(filtered[start + 1:start + 1 + stride])
        if mode:
            for x in range(stride):
                a = row[x - channels] if x >= channels else 0
                b = previous[x]
                c = previous[x - channels] if x >= channels else 0
                predictor = a if mode == 1 else b if mode == 2 else (a + b) // 2 if mode == 3 else _paeth(a, b, c)
                row[x] = (row[x] + predictor) & 255
        target = y * width * 4
        if channels == 4:
            rgba[target:target + width * 4] = row
        else:
            for x in range(width):
                i, j = x * 3, target + x * 4
                rgba[j:j + 4] = row[i:i + 3] + b"\xff"
        previous = row
    return bytes(rgba), receipt["sha256"]


def compare_pngs(a, b, width, height):
    """Report exact RGBA8 equality and changed pixels, retaining file identity."""
    x, sha_a = _decode(a, width, height)
    y, sha_b = _decode(b, width, height)
    changed = 0
    max_delta = 0
    if x != y:
        for i in range(0, len(x), 4):
            left, right = x[i:i + 4], y[i:i + 4]
            if left != right:
                changed += 1
                max_delta = max(max_delta, *(abs(p - q) for p, q in zip(left, right)))
    return {
        "width": width, "height": height, "pixel_count": width * height,
        "changed_pixels": changed, "max_channel_delta": max_delta,
        "pixel_identity": "PASS" if changed == 0 else "FAIL",
        "png_sha256_equal": sha_a == sha_b,
        "rgba_sha256_a": hashlib.sha256(x).hexdigest(),
        "rgba_sha256_b": hashlib.sha256(y).hexdigest(),
    }
