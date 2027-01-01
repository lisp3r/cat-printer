import unittest

from PIL import ImageFont

from cat_printer import text as pt


class TestText(unittest.TestCase):
    def setUp(self):
        self.font = ImageFont.load_default(24)

    def test_wrap(self):
        text = 'the quick brown fox jumps over the lazy dog ' * 3
        lines = pt.wrap_line(text.strip(), self.font)
        self.assertGreater(len(lines), 1)
        self.assertEqual(' '.join(lines), text.strip())
        for line in lines:
            self.assertLessEqual(self.font.getlength(line), 384)

    def test_wrap_long_word(self):
        lines = pt.wrap_line('x' * 200, self.font)
        self.assertEqual(''.join(lines), 'x' * 200)
        for line in lines:
            self.assertLessEqual(self.font.getlength(line), 384)

    def test_wrap_font_wider_than_paper(self):
        self.assertEqual(pt.wrap_line('WWW', ImageFont.load_default(900)), list('WWW'))

    def test_line_breaks_and_indent(self):
        one = pt.render_text('a', self.font)
        rows = pt.render_text('a\n\n  a\n', self.font)
        height = len(one)
        self.assertEqual(len(rows), 3 * height)
        self.assertEqual(rows[:height], one)
        self.assertFalse(any(map(any, rows[height:2 * height])))
        self.assertNotEqual(rows[2 * height:], one)

    def test_align(self):
        def margins(align):
            columns = [any(c) for c in zip(*pt.render_text('hello', self.font, align))]
            return columns.index(True), columns[::-1].index(True)
        self.assertLess(margins('left')[0], 5)
        self.assertLess(margins('right')[1], 5)
        left, right = margins('center')
        self.assertLess(abs(left - right), 5)

    def test_empty(self):
        for text in ('', ' \n\n'):
            with self.assertRaises(ValueError):
                pt.render_text(text, self.font)
