import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from PIL import Image

from cat_printer import cli, client, protocol

from .helpers import decode_rows


class TestCli(unittest.TestCase):
    def setUp(self):
        # No real printing in tests
        for name in ('send', 'disconnect'):
            patch = mock.patch.object(client, name)
            setattr(self, name, patch.start())
            self.addCleanup(patch.stop)

    def test_print_text(self):
        cli.main(['text', '-m', 'AA:BB', 'hello', 'world'])
        mac, job = self.send.call_args.args
        self.assertEqual(mac, 'AA:BB')
        rows = decode_rows(job)
        self.assertTrue(any(map(any, rows)))
        self.assertEqual(job, protocol.encode_job(rows, text=True))

    def test_empty_last_line(self):
        for lines in (['hello'], ['hello', '']):
            cli.main(['text', '-m', 'AA:BB', *lines])
        one, two = (len(decode_rows(c.args[1])) for c in self.send.call_args_list)
        self.assertEqual(two, one * 2)

    def test_no_margin(self):
        cli.main(['text', '-m', 'AA:BB', '-n', 'hello'])
        job = self.send.call_args.args[1]
        self.assertEqual(job, protocol.encode_job(decode_rows(job), text=True,
                                                  margin=False))

    def test_text_from_stdin(self):
        with mock.patch('sys.stdin', io.StringIO('hello\n')):
            cli.main(['text', '-m', 'AA:BB'])
        self.send.assert_called_once()

    def test_image_preview_does_not_print(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / 'in.png', Path(tmp) / 'out.png'
            Image.new('L', (100, 50), 100).save(src)
            cli.main(['image', str(src), '-p', str(out)])
            with Image.open(out) as img:
                self.assertEqual(img.size, (384, 192))
        self.send.assert_not_called()

    def test_disconnect(self):
        for connected in (True, False):
            self.disconnect.return_value = connected
            with redirect_stdout(io.StringIO()) as out:
                cli.main(['disconnect', '-m', 'AA:BB'])
            self.disconnect.assert_called_with('AA:BB')
            self.assertEqual('not connected' in out.getvalue(), not connected)

    def test_errors(self):
        self.send.side_effect = client.PrinterError('no device')
        for argv in (['text', '-m', 'AA:BB', 'hello'],
                     ['text', '-m', 'AA:BB', ''],
                     ['image', '-m', 'AA:BB', 'missing.png']):
            with self.subTest(argv), self.assertRaisesRegex(SystemExit, 'cat-printer: '):
                cli.main(argv)

    def test_mac_is_required(self):
        with mock.patch.dict('os.environ'), redirect_stderr(io.StringIO()):
            cli.os.environ.pop(cli.MAC_VARIABLE, None)
            with self.assertRaises(SystemExit):
                cli.main(['text', 'hello'])
