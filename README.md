# bitmap_utility

A small C command-line tool that mirrors a BMP image vertically (flips it
upside down).

This is a first-year university assignment (Applied Mathematics and Computer
Science, Far Eastern Federal University, 2019): read a `.bmp` file by hand,
without any image library, and write out a vertically mirrored copy. In 2026
it was tidied up: the row-padding bug was fixed, error handling, a Makefile
and tests were added.

## Build

Requires a C99 compiler and `make` (macOS: Xcode Command Line Tools; Linux:
`build-essential`). Tests need Python 3 (standard library only).

```sh
make          # builds ./bitmap_utility
make test     # end-to-end tests
make demo     # mirrors examples/sample.bmp -> examples/sample_mirrored.bmp
make clean
```

## Usage

```sh
./bitmap_utility <input.bmp> [output.bmp]
```

If the output path is omitted, the result is written to `output.bmp` in the
current directory (the original behaviour).

```console
$ ./bitmap_utility examples/sample.bmp examples/sample_mirrored.bmp
$ ./bitmap_utility
usage: ./bitmap_utility <input.bmp> [output.bmp]
$ ./bitmap_utility README.md
error: not a BMP file (missing 'BM' signature): README.md
```

`examples/sample.bmp` is a 101x67 24-bit image (101 is deliberately not a
multiple of 4, so rows are padded). On macOS you can look at the result with
`open examples/sample_mirrored.bmp`.

## How it works

1. The whole file is read into memory and the 54-byte header
   (`BITMAPFILEHEADER` + `BITMAPINFOHEADER`) is parsed.
2. The row stride is computed as `((width * bits_per_pixel + 31) / 32) * 4`,
   because every BMP row is padded to a multiple of 4 bytes.
3. Starting at the pixel-data offset from the header, row `i` is swapped with
   row `height - 1 - i`.
4. The buffer is written back. Everything else (palette, extended headers,
   trailing data) is copied unchanged.

Since entire rows are swapped, the pixel format does not matter.

## Supported input

| Supported | Not supported |
|---|---|
| 1, 4, 8, 16, 24, 32 bits per pixel | RLE4 / RLE8, JPEG and PNG compressed BMPs (rejected with an error) |
| Uncompressed (`BI_RGB`) and `BI_BITFIELDS` | OS/2 `BITMAPCOREHEADER` (12-byte DIB header) |
| `BITMAPINFOHEADER`, V4 and V5 headers, palettes | |
| Bottom-up and top-down (negative height) images | |

## Tests

`tests/test_mirror.py` generates BMPs in the formats listed above (odd widths,
odd heights, 1x1, palettes, a V5 header with trailing data, top-down),
runs the binary on each one and checks that the rows are reversed byte for
byte with everything else unchanged, and that mirroring twice gives back the
original file. It also checks that compressed, truncated, non-BMP and missing
inputs, as well as unsupported bit depths and oversized dimensions, are
rejected.

```console
$ make test
python3 tests/test_mirror.py ./bitmap_utility
PASS  24bpp odd width (row padding)
PASS  24bpp 1x1
...
PASS  rejects missing input file
all tests passed
```

The script can also regenerate the sample image:
`python3 tests/test_mirror.py --write-sample examples/sample.bmp`.

## Project structure

```
main.c                 the whole tool
Makefile               build / test / demo targets
tests/test_mirror.py   end-to-end tests and sample generator
examples/sample.bmp    sample input image
```
