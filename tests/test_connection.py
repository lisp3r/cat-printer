"""Runs the real background process with a fake bluepy."""
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from cat_printer import client, server
from cat_printer.protocol import handshake

MAC = '00:00:00:00:7E:57'     # not a real one: a test kills its process
ROOT = Path(__file__).parent


class TestConnection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        path = [str(ROOT / 'fake_bluepy'), str(ROOT.parent / 'src')]
        env = mock.patch.dict(os.environ, {
            'XDG_RUNTIME_DIR': tmp.name, 'FAKE_PRINTER': tmp.name,
            'PYTHONPATH': os.pathsep.join(path)})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(client.disconnect, MAC)

    def log(self):
        return (self.folder / 'log').read_text().splitlines()

    def count(self, event):
        return sum(line.startswith(event) for line in self.log())

    def wait_for(self, condition):
        deadline = time.monotonic() + 10
        while not condition():
            self.assertLess(time.monotonic(), deadline, 'timeout')
            time.sleep(0.02)

    def test_stays_connected_between_jobs(self):
        job = bytes(range(100))
        client.send(MAC, job)
        time.sleep(server.CHECK_INTERVAL + 0.5)
        client.send(MAC, job)
        writes = [f'write {p.hex()}' for p in (*handshake(), job[:56], job[56:])]
        self.assertEqual(self.log(), [f'connect {MAC}'] + writes * 2)

        self.assertTrue(client.disconnect(MAC))
        self.assertEqual(self.log()[-1], 'disconnect')
        self.assertFalse(client.disconnect(MAC))

    def test_printer_turned_off_and_on(self):
        client.send(MAC, b'1')
        (self.folder / 'off').touch()
        # The background process notices it and exits
        self.wait_for(lambda: not server.socket_path(MAC).exists())
        with self.assertRaisesRegex(client.PrinterError, 'printer is off'):
            client.send(MAC, b'2')
        (self.folder / 'off').unlink()
        client.send(MAC, b'3')
        self.assertEqual(self.count('connect'), 2)

    def test_lost_while_printing(self):
        client.send(MAC, b'1')
        printing = self.start_print(size=56 * 100)
        (self.folder / 'off').touch()
        _, err = printing.communicate(timeout=10)
        self.assertIn('connection lost while printing', err)

    def test_stop_printing(self):
        printing = self.start_print(size=56 * 100)
        printing.send_signal(signal.SIGINT)
        printing.communicate(timeout=10)
        self.wait_for(lambda: self.log()[-1] == 'disconnect')
        self.assertLess(self.count('write'), 50)
        client.send(MAC, b'next')
        self.assertEqual(self.count('connect'), 2)

    def test_killed_server(self):
        client.send(MAC, b'1')
        subprocess.run(['pkill', '-KILL', '-f', f'cat_printer.server {MAC}'], check=True)
        self.wait_for(lambda: not client.disconnect(MAC))
        self.assertTrue(server.socket_path(MAC).exists())
        client.send(MAC, b'2')
        self.assertEqual(self.count('connect'), 2)

    def start_print(self, size):
        """Print from another process, returns when the job has started."""
        process = subprocess.Popen(
            # Background jobs of a shell ignore SIGINT, and so would this process
            [sys.executable, '-c', 'import signal, sys; '
             'signal.signal(signal.SIGINT, signal.default_int_handler); '
             'from cat_printer import client; '
             'client.send(sys.argv[1], bytes(int(sys.argv[2])))', MAC, str(size)],
            stderr=subprocess.PIPE, text=True)
        chunk = f'write {"00" * 56}'
        self.wait_for(lambda: (self.folder / 'log').exists() and chunk in self.log())
        return process
