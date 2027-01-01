"""Convert images to rows of dots, where 1 is black."""
from PIL import Image, ImageOps

from .protocol import PRINT_WIDTH


def load_image(path) -> Image.Image:
    """Open an image as grayscale, scaled to the width of the paper."""
    with Image.open(path) as src:
        img = ImageOps.exif_transpose(src).convert('RGBA')
    # Transparent areas must stay white, otherwise they are printed black
    white = Image.new('RGBA', img.size, 'white')
    img = Image.alpha_composite(white, img).convert('RGB')

    height = max(1, round(img.height * PRINT_WIDTH / img.width))
    img = img.resize((PRINT_WIDTH, height), Image.Resampling.BILINEAR)
    # Rec. 709 brightness weights
    return img.convert('L', (0.213, 0.715, 0.072, 0))


def _rows(pixels, width: int) -> list:
    return [pixels[i:i + width] for i in range(0, len(pixels), width)]


def dither(img: Image.Image) -> list:
    """Floyd-Steinberg dithering.

    Returns rows of dots, 1 is black.
    """
    width, height = img.size
    src = list(img.tobytes())
    dots = bytearray(len(src))

    def spread(idx, error, weight):
        # Round towards zero, // alone would round negative errors down
        part = abs(error) * weight // 16
        src[idx] += part if error >= 0 else -part

    for y in range(height):
        has_next_row = y < height - 1
        for x in range(width):
            idx = y * width + x
            error = src[idx]
            if error >= 128:
                error -= 255
            else:
                dots[idx] = 1

            if x < width - 1:
                spread(idx + 1, error, 7)
            if has_next_row:
                if x > 0:
                    spread(idx + width - 1, error, 3)
                spread(idx + width, error, 5)
                if x < width - 1:
                    spread(idx + width + 1, error, 1)
    return _rows(dots, width)


def threshold(img: Image.Image) -> list:
    """Cut by average brightness. Good for text.

    Returns rows of dots, 1 is black.
    """
    width, height = img.size
    pixels = img.tobytes()
    limit = sum(pixels) // height // width - 13
    return _rows(bytes(p == 0 or p <= limit for p in pixels), width)


def preview(rows) -> Image.Image:
    """Show rows of dots the way they will look on paper."""
    data = bytes(0 if dot else 255 for row in rows for dot in row)
    return Image.frombytes('L', (len(rows[0]), len(rows)), data)
