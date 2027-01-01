"""Background process that keeps the printer connected between print jobs.

A Bluetooth connection lives only as long as the process that opened it. The
client starts this process with the first job. It runs until it is told to
disconnect or until the printer goes away.

A request is a command byte, 4 bytes of payload length (big endian) and the
payload. The reply is one of the constants below, or an error message.
"""
import fcntl
import os
import select
import socket
import sys
import tempfile
import time
from pathlib import Path


PRINT = b'P'
DISCONNECT = b'D'

OK = 'ok'
GONE = 'gone'           # the connection was lost before the job has started

CHECK_INTERVAL = 1      # seconds
KEEP_ALIVE_INTERVAL = 30
LOCK_TIMEOUT = 5


def socket_path(mac: str) -> Path:
    base = os.environ.get('XDG_RUNTIME_DIR')
    if base:
        folder = Path(base) / 'cat-printer'
    else:
        folder = Path(tempfile.gettempdir()) / f'cat-printer-{os.getuid()}'
    folder.mkdir(mode=0o700, exist_ok=True)
    if folder.stat().st_uid != os.getuid():
        raise PermissionError(f'{folder} belongs to another user')
    return folder / (mac.upper().replace(':', '').replace('/', '') + '.sock')


def receive(conn, size: int) -> bytes:
    data = b''
    while len(data) < size:
        part = conn.recv(size - len(data))
        if not part:
            raise ConnectionError('incomplete request')
        data += part
    return data


def client_left(conn) -> bool:
    # A client sends nothing after the request, so only a hangup is readable
    return bool(select.select([conn], [], [], 0)[0])


def handle(conn, printer, errors) -> tuple:
    """Process one request. Returns the reply and whether to keep running."""
    conn.settimeout(10)
    cmd = receive(conn, 1)
    payload = receive(conn, int.from_bytes(receive(conn, 4), 'big'))
    if cmd == DISCONNECT:
        return OK, False
    if cmd != PRINT:
        return 'unknown command', True

    try:
        printer.start_job()
    except errors:
        return GONE, False
    try:
        for _ in printer.send(payload):
            if client_left(conn):
                # The printer got a part of the job and maybe half of a command.
                # Disconnect to start the next job from a clean state.
                return OK, False
    except errors as err:
        return f'connection lost while printing: {err}', False
    return OK, True


def serve(listener, printer, errors):
    """Process requests until it is time to disconnect.

    Returns the client waiting for the last reply and the reply, if any.
    """
    listener.settimeout(CHECK_INTERVAL)
    last_used = time.monotonic()
    while True:
        try:
            conn, _ = listener.accept()
        except socket.timeout:
            try:
                printer.check()
                if time.monotonic() - last_used >= KEEP_ALIVE_INTERVAL:
                    printer.keep_alive()
                    last_used = time.monotonic()
            except errors:
                return None, ''
            continue

        try:
            reply, keep_running = handle(conn, printer, errors)
        except OSError:     # bad client
            conn.close()
            continue
        if not keep_running:
            return conn, reply
        last_used = time.monotonic()
        answer(conn, reply)


def answer(conn, reply: str) -> None:
    with conn:
        try:
            conn.sendall(reply.encode())
        except OSError:
            pass    # the client did not wait


def lock(path: Path):
    """Allow one server per printer. The lock is released with the process."""
    lock_file = open(path.with_suffix('.lock'), 'w')
    deadline = time.monotonic() + LOCK_TIMEOUT
    while True:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lock_file
        except BlockingIOError:
            if time.monotonic() > deadline:
                raise RuntimeError('the printer is in use, try again') from None
            time.sleep(0.1)


def run(mac: str) -> None:
    from .ble import ERRORS, Printer

    path = socket_path(mac)
    with lock(path):
        printer = Printer(mac)
        conn = None
        try:
            path.unlink(missing_ok=True)    # left by a killed server
            with socket.socket(socket.AF_UNIX) as listener:
                listener.bind(str(path))
                listener.listen()
                print(OK, flush=True)
                # The client stops reading here
                devnull = os.open(os.devnull, os.O_WRONLY)
                os.dup2(devnull, 1)
                os.dup2(devnull, 2)
                conn, reply = serve(listener, printer, ERRORS)
        finally:
            path.unlink(missing_ok=True)
            printer.close()
    # Reply when everything is released, so the client can start a new server
    if conn:
        answer(conn, reply)


if __name__ == '__main__':
    try:
        run(sys.argv[1])
    except Exception as err:
        print(err or type(err).__name__, flush=True)
        sys.exit(1)
