import tempfile
import unittest
from pathlib import Path

from PIL import Image

from cat_printer.image import dither, load_image, threshold


class TestImage(unittest.TestCase):
    def load(self, img):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'img.png'
            img.save(path)
            return load_image(path)

    def test_solid_colors(self):
        for convert in (dither, threshold):
            for color, dot in (('white', 0), ('black', 1)):
                with self.subTest(color=color, convert=convert.__name__):
                    rows = convert(self.load(Image.new('RGB', (100, 50), color)))
                    self.assertEqual(rows, [bytes([dot]) * 384] * 192)

    def test_transparent_is_white(self):
        rows = dither(self.load(Image.new('RGBA', (384, 5), (0, 0, 0, 0))))
        self.assertEqual(rows, [bytes(384)] * 5)

    def test_orientation(self):
        img = Image.new('L', (384, 10), 255)
        img.paste(0, (0, 0, 20, 3))  # top left corner
        rows = dither(self.load(img))
        self.assertEqual(rows, [b'\1' * 20 + bytes(364)] * 3 + [bytes(384)] * 7)

    def test_dither_keeps_brightness(self):
        rows = dither(Image.new('L', (384, 100), 64))
        self.assertAlmostEqual(sum(map(sum, rows)) / 38400, 0.75, delta=0.02)
