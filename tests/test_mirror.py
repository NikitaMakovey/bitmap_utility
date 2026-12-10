#!/usr/bin/env python3
"""End-to-end tests for bitmap_utility (Python 3 standard library only).

Generates BMPs in several formats, runs the binary on them and checks that
the pixel rows come out in reverse order while everything else is untouched.

    python3 tests/test_mirror.py ./bitmap_utility
    python3 tests/test_mirror.py --write-sample examples/sample.bmp
"""
import os
import struct
import subprocess
import sys
import tempfile


def make_bmp(width, height, bpp, pixel, palette=None, dib_size=40,
             compression=0, top_down=False, trailer=b""):
    """Build a BMP file. pixel(x, y) returns the raw bytes of one pixel
    (or a palette index for bpp <= 8); y = 0 is the first stored row."""
    row_size = ((width * bpp + 31) // 32) * 4
    rows = []
    for y in range(height):
        if bpp >= 8:
            row = b"".join(pixel(x, y) for x in range(width))
        else:  # pack sub-byte indices, most significant bits first
            per_byte = 8 // bpp
            row = bytearray()
            for x0 in range(0, width, per_byte):
                b = 0
                for k in range(per_byte):
                    idx = pixel(x0 + k, y) if x0 + k < width else 0
                    b |= idx << (8 - bpp * (k + 1))
                row.append(b)
            row = bytes(row)
        rows.append(row.ljust(row_size, b"\0"))
    data = b"".join(rows)
    pal = b"".join(palette or [])
    offset = 14 + dib_size + len(pal)
    dib = struct.pack("<IiiHHIIiiII", dib_size, width,
                      -height if top_down else height, 1, bpp, compression,
                      len(data), 2835, 2835, len(palette or []), 0)
    dib = dib.ljust(dib_size, b"\0")
    size = offset + len(data) + len(trailer)
    header = struct.pack("<2sIHHI", b"BM", size, 0, 0, offset)
    return header + dib + pal + data + trailer, offset, row_size


def sample_pixel(width, height):
    """A gradient with a solid triangle in the first stored row, so the
    orientation is obvious when the image is viewed."""
    def px(x, y):
        if y < height // 3 and abs(x - width // 2) <= (height // 3 - y):
            return bytes((0, 0, 220))  # red (BGR), triangle
        return bytes((x * 255 // width, y * 255 // height, 64))
    return px


def cases():
    yield "24bpp odd width (row padding)", make_bmp(
        101, 67, 24, sample_pixel(101, 67))
    yield "24bpp 1x1", make_bmp(1, 1, 24, lambda x, y: b"\x01\x02\x03")
    yield "24bpp odd height", make_bmp(
        5, 7, 24, lambda x, y: bytes((x, y, x ^ y)))
    yield "32bpp", make_bmp(13, 9, 32, lambda x, y: bytes((x, y, 7, 255)))
    yield "16bpp odd width", make_bmp(7, 6, 16, lambda x, y: bytes((x, y)))
    pal8 = [bytes((i, i, i, 0)) for i in range(256)]
    yield "8bpp palette", make_bmp(
        11, 10, 8, lambda x, y: bytes(((x * 10 + y) & 0xFF,)), palette=pal8)
    pal1 = [b"\0\0\0\0", b"\xff\xff\xff\0"]
    yield "1bpp palette", make_bmp(
        19, 8, 1, lambda x, y: (x + y) & 1 if y else 1, palette=pal1)
    pal4 = [bytes((i * 16, 0, 0, 0)) for i in range(16)]
    yield "4bpp palette", make_bmp(9, 5, 4, lambda x, y: (x + y) % 16,
                                   palette=pal4)
    yield "V5 header + trailing data", make_bmp(
        6, 4, 24, lambda x, y: bytes((x, y, 1)), dib_size=124,
        trailer=b"ICC-PROFILE-BYTES")
    yield "top-down (negative height)", make_bmp(
        4, 3, 24, lambda x, y: bytes((x, y, 2)), top_down=True)


def expected(bmp, offset, row_size):
    height = abs(struct.unpack_from("<i", bmp, 22)[0])
    end = offset + row_size * height
    rows = [bmp[offset + i * row_size: offset + (i + 1) * row_size]
            for i in range(height)]
    return bmp[:offset] + b"".join(reversed(rows)) + bmp[end:]


def run(binary, path_in, path_out):
    return subprocess.run([binary, path_in, path_out],
                          capture_output=True, text=True)


def main(argv):
    if len(argv) == 3 and argv[1] == "--write-sample":
        bmp, _, _ = make_bmp(101, 67, 24, sample_pixel(101, 67))
        with open(argv[2], "wb") as f:
            f.write(bmp)
        print(f"wrote {argv[2]} ({len(bmp)} bytes)")
        return 0
    if len(argv) != 2:
        print(__doc__)
        return 2
    binary = os.path.abspath(argv[1])
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = os.path.join(tmp, "in.bmp"), os.path.join(tmp, "out.bmp")
        for name, (bmp, offset, row_size) in cases():
            with open(src, "wb") as f:
                f.write(bmp)
            if os.path.exists(dst):
                os.remove(dst)
            r = run(binary, src, dst)
            out = b""
            if r.returncode == 0 and os.path.exists(dst):
                with open(dst, "rb") as f:
                    out = f.read()
            ok = r.returncode == 0 and out == expected(bmp, offset, row_size)
            if ok:  # mirroring twice must give back the original
                r2 = run(binary, dst, src + ".2")
                ok = r2.returncode == 0 and os.path.exists(src + ".2")
                if ok:
                    with open(src + ".2", "rb") as f:
                        ok = f.read() == bmp
            print(f"{'PASS' if ok else 'FAIL'}  {name}")
            failures += not ok

        # Inputs that must be rejected with a non-zero exit code.
        rle, _, _ = make_bmp(4, 4, 8, lambda x, y: b"\0", compression=1,
                             palette=[b"\0\0\0\0"])
        bad = {
            "rejects RLE compression": rle,
            "rejects non-BMP input": b"GIF89a" + b"\0" * 100,
            "rejects truncated pixel data": make_bmp(
                10, 10, 24, lambda x, y: b"\0\0\0")[0][:200],
            # header claims a 2**26 x 2**26 image in a 118-byte file
            "rejects oversized dimensions": b"BM" + struct.pack(
                "<IHHIIiiHHIIiiII", 118, 0, 0, 54, 40, 1 << 26, 1 << 26,
                1, 32, 0, 0, 0, 0, 0, 0) + b"\0" * 64,
            "rejects invalid bits per pixel": make_bmp(
                4, 4, 24, lambda x, y: b"\0\0\0")[0][:28] + struct.pack(
                "<H", 0x8000) + make_bmp(
                4, 4, 24, lambda x, y: b"\0\0\0")[0][30:],
        }
        for name, data in bad.items():
            with open(src, "wb") as f:
                f.write(data)
            r = run(binary, src, dst)
            ok = r.returncode != 0 and r.stderr.startswith("error:")
            print(f"{'PASS' if ok else 'FAIL'}  {name}")
            failures += not ok

        r = run(binary, os.path.join(tmp, "missing.bmp"), dst)
        ok = r.returncode != 0
        print(f"{'PASS' if ok else 'FAIL'}  rejects missing input file")
        failures += not ok

    print("all tests passed" if not failures else f"{failures} test(s) failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
