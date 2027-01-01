"""Talk to the background process that holds the connection to the printer."""
import socket
import subprocess
import sys

from . import server


class PrinterError(Exception):
    pass


def _request(mac: str, cmd: bytes, payload: bytes = b''):
    """Returns the reply, or None if there is no background process."""
    with socket.socket(socket.AF_UNIX) as sock:
        try:
            sock.connect(str(server.socket_path(mac)))
        except (FileNotFoundError, ConnectionRefusedError):
            return None
        try:
            sock.sendall(cmd + len(payload).to_bytes(4, 'big') + payload)
            reply = sock.recv(4096).decode()
        except ConnectionError:
            reply = ''
    return reply or 'the background process has stopped unexpectedly'


def _start_server(mac: str) -> None:
    """Connect to the printer. Returns when the connection is ready."""
    process = subprocess.Popen(
        [sys.executable, '-m', 'cat_printer.server', mac],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True,
        start_new_session=True)     # survive Ctrl+C and the closed terminal
    try:
        reply = process.stdout.readline().strip()
    except KeyboardInterrupt:
        process.terminate()
        process.wait()
        raise
    finally:
        process.stdout.close()
    if reply != server.OK:
        process.wait()
        raise PrinterError(reply or 'cannot start the background process')
    process.returncode = 0      # it is meant to outlive us, do not warn


def send(mac: str, job: bytes) -> None:
    """Print a job, connecting to the printer first if needed."""
    reply = _request(mac, server.PRINT, job)
    if reply in (None, server.GONE):
        _start_server(mac)
        reply = _request(mac, server.PRINT, job)
    if reply == server.GONE or reply is None:
        reply = 'connection lost'
    if reply != server.OK:
        raise PrinterError(reply)


def disconnect(mac: str) -> bool:
    """Returns False if the printer was not connected."""
    return _request(mac, server.DISCONNECT) is not None
