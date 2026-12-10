/*
 * bitmap_utility -- mirror an uncompressed BMP image vertically (flip rows).
 *
 * Usage: bitmap_utility <input.bmp> [output.bmp]
 *        (output defaults to "output.bmp")
 *
 * The whole file is loaded into memory, the pixel rows are swapped in place
 * and the file is written back unchanged otherwise, so palettes, extended
 * DIB headers (V4/V5) and trailing data (e.g. ICC profiles) are preserved.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#pragma pack(push, 1)
typedef struct BMPHeader {      // Total: 54 bytes
    uint16_t  type;             // Magic identifier: 0x4d42 ("BM")
    uint32_t  size;             // File size in bytes
    uint16_t  reserved1;        // Not used
    uint16_t  reserved2;        // Not used
    uint32_t  offset;           // Offset to image data in bytes from beginning of file
    uint32_t  dib_header_size;  // DIB Header size in bytes (40 for BITMAPINFOHEADER)
    int32_t   width_px;         // Width of the image
    int32_t   height_px;        // Height of image (negative = top-down)
    uint16_t  num_planes;       // Number of color planes
    uint16_t  bits_per_pixel;   // Bits per pixel
    uint32_t  compression;      // Compression type
    uint32_t  image_size_bytes; // Image size in bytes
    int32_t   x_resolution_ppm; // Pixels per meter
    int32_t   y_resolution_ppm; // Pixels per meter
    uint32_t  num_colors;       // Number of colors
    uint32_t  important_colors; // Important colors
} BMPHeader;
#pragma pack(pop)

#define HEADER_SIZE   54
#define BMP_MAGIC     0x4d42
#define BI_RGB        0
#define BI_BITFIELDS  3

static int die(const char *msg, const char *arg) {
    fprintf(stderr, "error: %s%s%s\n", msg, arg ? ": " : "", arg ? arg : "");
    return 1;
}

int main(int argc, char **argv) {
    if (argc < 2 || argc > 3) {
        fprintf(stderr, "usage: %s <input.bmp> [output.bmp]\n", argv[0]);
        return 1;
    }
    const char *in_path = argv[1];
    const char *out_path = argc == 3 ? argv[2] : "output.bmp";

    /* Read the whole input file. */
    FILE *in = fopen(in_path, "rb");
    if (!in)
        return die("cannot open input file", in_path);
    if (fseek(in, 0, SEEK_END) != 0) {
        fclose(in);
        return die("cannot seek input file", in_path);
    }
    long file_len = ftell(in);
    rewind(in);
    if (file_len < HEADER_SIZE) {
        fclose(in);
        return die("file too small to be a BMP", in_path);
    }
    unsigned char *buf = malloc((size_t)file_len);
    if (!buf) {
        fclose(in);
        return die("out of memory", NULL);
    }
    size_t got = fread(buf, 1, (size_t)file_len, in);
    fclose(in);
    if (got != (size_t)file_len) {
        free(buf);
        return die("short read", in_path);
    }

    BMPHeader bh;
    memcpy(&bh, buf, sizeof bh);

    /* Validate the format we know how to handle. */
    const char *err = NULL;
    if (bh.type != BMP_MAGIC)
        err = "not a BMP file (missing 'BM' signature)";
    else if (bh.dib_header_size < 40)
        err = "unsupported DIB header (OS/2 BITMAPCOREHEADER)";
    else if (bh.compression != BI_RGB && bh.compression != BI_BITFIELDS)
        err = "compressed BMPs (RLE/JPEG/PNG) are not supported";
    else if (bh.width_px <= 0 || bh.height_px == 0)
        err = "invalid image dimensions";
    else if (bh.bits_per_pixel != 1 && bh.bits_per_pixel != 4 &&
             bh.bits_per_pixel != 8 && bh.bits_per_pixel != 16 &&
             bh.bits_per_pixel != 24 && bh.bits_per_pixel != 32)
        err = "unsupported bits per pixel";
    if (err) {
        free(buf);
        return die(err, in_path);
    }

    /* Each row is padded to a multiple of 4 bytes. */
    uint64_t row_size = (((uint64_t)bh.width_px * bh.bits_per_pixel + 31) / 32) * 4;
    uint64_t rows = bh.height_px < 0 ? -(int64_t)bh.height_px : bh.height_px;
    /* Divide instead of multiplying so a hostile header cannot overflow. */
    if (bh.offset > (uint64_t)file_len ||
        rows > ((uint64_t)file_len - bh.offset) / row_size) {
        free(buf);
        return die("pixel data is truncated", in_path);
    }

    /* Swap row i with row (rows - 1 - i). */
    unsigned char *pixels = buf + bh.offset;
    unsigned char *tmp = malloc((size_t)row_size);
    if (!tmp) {
        free(buf);
        return die("out of memory", NULL);
    }
    for (uint64_t i = 0; i < rows / 2; i++) {
        unsigned char *top = pixels + i * row_size;
        unsigned char *bottom = pixels + (rows - 1 - i) * row_size;
        memcpy(tmp, top, (size_t)row_size);
        memcpy(top, bottom, (size_t)row_size);
        memcpy(bottom, tmp, (size_t)row_size);
    }
    free(tmp);

    FILE *out = fopen(out_path, "wb");
    if (!out) {
        free(buf);
        return die("cannot open output file", out_path);
    }
    size_t written = fwrite(buf, 1, (size_t)file_len, out);
    free(buf);
    if (fclose(out) != 0 || written != (size_t)file_len)
        return die("failed to write output file", out_path);

    return 0;
}
