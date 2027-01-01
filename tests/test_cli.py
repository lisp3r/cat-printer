import io
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

from PIL import Image

from cat_printer import cli, protocol

from .helpers import decode_rows


class FakeBTLEException(Exception):
    pass


class TestCli(unittest.TestCase):
    def setUp(self):
        # No real Bluetooth in tests
        self.btle = mock.MagicMock(BTLEException=FakeBTLEException)
        self.peripheral = self.btle.Peripheral.return_value
        sys.modules.pop('cat_printer.ble', None)
        self.addCleanup(sys.modules.pop, 'cat_printer.ble', None)
        fake = types.SimpleNamespace(btle=self.btle)
        for patch in (mock.patch.dict(sys.modules, {'bluepy': fake}),
                      mock.patch('time.sleep')):
            patch.start()
            self.addCleanup(patch.stop)

    def test_print_text(self):
        cli.main(['text', '-m', 'AA:BB', 'hello', 'world'])
        self.btle.Peripheral.assert_called_once_with(deviceAddr='AA:BB')
        sent = [c.args[1] for c in self.peripheral.writeCharacteristic.call_args_list]
        self.assertEqual(sent[:2], protocol.handshake())
        rows = decode_rows(b''.join(sent[2:]))
        self.assertTrue(any(map(any, rows)))
        self.assertEqual(b''.join(sent[2:]), protocol.encode_job(rows, text=True))
        self.peripheral.disconnect.assert_called_once()

    def test_text_from_stdin(self):
        with mock.patch('sys.stdin', io.StringIO('hello\n')):
            cli.main(['text', '-m', 'AA:BB'])
        self.peripheral.writeCharacteristic.assert_called()

    def test_image_preview_does_not_print(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / 'in.png', Path(tmp) / 'out.png'
            Image.new('L', (100, 50), 100).save(src)
            cli.main(['image', str(src), '-p', str(out)])
            with Image.open(out) as img:
                self.assertEqual(img.size, (384, 192))
        self.btle.Peripheral.assert_not_called()

    def test_errors(self):
        self.btle.Peripheral.side_effect = FakeBTLEException('no device')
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
