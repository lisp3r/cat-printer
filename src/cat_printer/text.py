"""Draw text as rows of dots, where 1 is black.

The printer has no known command for sending characters, so text is printed
as a picture.
"""
from PIL import Image, ImageDraw, ImageFont

from .protocol import PRINT_WIDTH


FONT_SIZE = 24
# The font bundled with Pillow is the last resort: it is Latin only
DEFAULT_FONTS = ('DejaVuSans.ttf', 'NotoSans-Regular.ttf',
                 'LiberationSans-Regular.ttf', 'Arial.ttf')


def load_font(path=None, size: int = FONT_SIZE):
    if path:
        return ImageFont.truetype(path, size)
    for name in DEFAULT_FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def wrap_line(line: str, font, width: int = PRINT_WIDTH) -> list:
    """Split a line to fit the paper, between words where possible."""
    res = []
    while font.getlength(line) > width:
        end = 1
        while font.getlength(line[:end + 1]) <= width:
            end += 1
        # The space right after the last fitting character is a break point too
        space = line.rfind(' ', 0, end + 1)
        if line[:max(space, 0)].strip():
            end = space
        res.append(line[:end].rstrip())
        line = line[end:].lstrip()
    if line or not res:
        res.append(line)
    return res


def render_text(text: str, font, align: str = 'left') -> list:
    """Draw text. Returns rows of dots, 1 is black."""
    lines = []
    for line in text.expandtabs(4).splitlines():
        lines += wrap_line(line.rstrip(), font)
    if not any(lines):
        raise ValueError('nothing to print')

    ascent, descent = font.getmetrics()
    line_height = ascent + descent
    img = Image.new('1', (PRINT_WIDTH, line_height * len(lines)))
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        free = PRINT_WIDTH - font.getlength(line)
        x = {'left': 0, 'center': free // 2, 'right': free}[align]
        draw.text((x, i * line_height), line, fill=1, font=font)

    dots = img.convert('L').point(lambda p: p and 1).tobytes()
    return [dots[i:i + PRINT_WIDTH] for i in range(0, len(dots), PRINT_WIDTH)]
