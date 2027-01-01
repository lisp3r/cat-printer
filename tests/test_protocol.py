import unittest
from pathlib import Path

from cat_printer import protocol

from .helpers import decode_rows


class TestProtocol(unittest.TestCase):
    def test_known_good_job(self):
        # A job made by the official app, with both raw and RLE lines
        job = (Path(__file__).parent / 'data' / 'print_job.bin').read_bytes()
        rows = decode_rows(job)
        self.assertEqual(len(rows), 597)
        self.assertEqual(protocol.encode_job(rows), job)

    def test_handshake(self):
        self.assertEqual([p.hex() for p in protocol.handshake()],
                         ['5178a80001000000ff5178a30001000000ff',
                          '5178bb0001000107ff'])

    def test_text_mode(self):
        job = protocol.encode_job([bytes(384)], text=True)
        self.assertIn(bytes.fromhex('5178be0001000107ff'), job)

    def test_no_margin(self):
        feed = bytes.fromhex('5178a10002003000f9ff')
        job = protocol.encode_job([bytes(384)], text=True)
        self.assertEqual(job.count(feed), 2)
        self.assertEqual(protocol.encode_job([bytes(384)], text=True, margin=False),
                         job.replace(feed, b''))

    def test_wrong_input(self):
        with self.assertRaises(ValueError):
            protocol.encode_line(bytes(100))
        for energy in (0, 65536):
            with self.assertRaises(ValueError):
                protocol.encode_job([], energy=energy)
