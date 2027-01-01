"""Bluetooth Low Energy connection to the printer."""
import time

from bluepy import btle

from .protocol import CMD_GET_STATE, command, handshake


MTU = 123
WRITE_HANDLE = 6        # characteristic 0xae01
CHUNK_SIZE = 56
CHUNK_DELAY = 0.1       # seconds between chunks

# OSError: bluepy lost its helper process. ValueError: malformed address.
ERRORS = (btle.BTLEException, OSError, ValueError)


class Printer:
    """Every method except close() raises one of ERRORS if the connection is lost."""

    def __init__(self, mac: str):
        self._peripheral = btle.Peripheral(deviceAddr=mac)
        try:
            self._peripheral.setMTU(MTU)
        except ERRORS:
            self.close()
            raise

    def _write(self, data: bytes) -> None:
        self._peripheral.writeCharacteristic(WRITE_HANDLE, data)

    def check(self) -> None:
        """Notice a lost connection without sending anything."""
        self._peripheral.waitForNotifications(0.01)

    def keep_alive(self) -> None:
        self._write(command(CMD_GET_STATE, b'\x00'))

    def start_job(self) -> None:
        self.check()
        for packet in handshake():
            self._write(packet)

    def send(self, job: bytes):
        """Send a job chunk by chunk. Yields after each one, so it can be stopped."""
        for i in range(0, len(job), CHUNK_SIZE):
            self._write(job[i:i + CHUNK_SIZE])
            time.sleep(CHUNK_DELAY)
            yield

    def close(self) -> None:
        try:
            self._peripheral.disconnect()
        except ERRORS:
            pass    # already disconnected
