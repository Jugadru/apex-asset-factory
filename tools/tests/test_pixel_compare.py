import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from asset_factory.pixel_compare import compare_pngs


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def png(rows, filters=None, color=6, level=6, text=b""):
    channels = 4 if color == 6 else 3
    width = len(rows[0]) // channels
    header = struct.pack(">IIBBBBB", width, len(rows), 8, color, 0, 0, 0)
    payload = bytearray()
    previous = bytes(len(rows[0]))
    for i, row in enumerate(rows):
        mode = filters[i] if filters else 0
        payload.append(mode)
        for j, v in enumerate(row):
            a = row[j - channels] if j >= channels else 0
            b = previous[j]
            c = previous[j - channels] if j >= channels else 0
            p = a + b - c
            pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
            paeth = a if pa <= pb and pa <= pc else b if pb <= pc else c
            predictor = (0, a, b, (a + b) // 2, paeth)[mode]
            payload.append((v - predictor) & 255)
        previous = row
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + (chunk(b"tEXt", b"Comment\x00" + text) if text else b"")
            + chunk(b"IDAT", zlib.compress(payload, level)) + chunk(b"IEND", b""))


class PixelCompareTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.a = Path(self.temp.name).resolve() / "a.png"
        self.b = Path(self.temp.name).resolve() / "b.png"
        self.rows = [bytes((i * 73 + y * 47) % 256 for i in range(8)) for y in range(5)]

    def test_equal_pixels_different_encoding_all_filters(self):
        self.a.write_bytes(png(self.rows, level=1))
        self.b.write_bytes(png(self.rows, filters=[0, 1, 2, 3, 4], level=9, text=b"other"))
        result = compare_pngs(self.a, self.b, 2, 5)
        self.assertEqual(result["pixel_identity"], "PASS")
        self.assertFalse(result["png_sha256_equal"])
        self.assertEqual(result["changed_pixels"], 0)
        self.assertEqual(result["rgba_sha256_a"], result["rgba_sha256_b"])

    def test_negative_control_one_pixel(self):
        self.a.write_bytes(png(self.rows))
        changed = list(self.rows)
        changed[3] = changed[3][:4] + bytes([changed[3][4] ^ 1]) + changed[3][5:]
        self.b.write_bytes(png(changed))
        result = compare_pngs(self.a, self.b, 2, 5)
        self.assertEqual(result["pixel_identity"], "FAIL")
        self.assertEqual(result["changed_pixels"], 1)
        self.assertEqual(result["max_channel_delta"], 1)

    def test_rgb_and_opaque_rgba_are_equal(self):
        self.a.write_bytes(png([bytes([1, 2, 3])], color=2))
        self.b.write_bytes(png([bytes([1, 2, 3, 255])]))
        self.assertEqual(compare_pngs(self.a, self.b, 1, 1)["pixel_identity"], "PASS")

    def test_corrupt_crc_is_rejected(self):
        data = bytearray(png(self.rows))
        data[29] ^= 1
        self.a.write_bytes(data)
        self.b.write_bytes(png(self.rows))
        with self.assertRaisesRegex(ValueError, "CRC"):
            compare_pngs(self.a, self.b, 2, 5)

    def test_wrong_size_is_rejected(self):
        self.a.write_bytes(png(self.rows))
        self.b.write_bytes(png(self.rows))
        with self.assertRaisesRegex(ValueError, "dimensions"):
            compare_pngs(self.a, self.b, 3, 5)


if __name__ == "__main__":
    unittest.main()
