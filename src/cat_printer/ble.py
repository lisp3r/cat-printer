"""Send data to the printer over Bluetooth Low Energy."""
import time

from bluepy import btle

from .protocol import handshake


MTU = 123
WRITE_HANDLE = 6        # characteristic 0xae01
CHUNK_SIZE = 56
CHUNK_DELAY = 0.1       # seconds between chunks


class PrinterError(Exception):
    pass


def send(mac: str, job: bytes) -> None:
    """Connect to the printer and send it a print job."""
    try:
        printer = btle.Peripheral(deviceAddr=mac)
        try:
            printer.setMTU(MTU)
            for packet in handshake():
                printer.writeCharacteristic(WRITE_HANDLE, packet)
            for i in range(0, len(job), CHUNK_SIZE):
                printer.writeCharacteristic(WRITE_HANDLE, job[i:i + CHUNK_SIZE])
                time.sleep(CHUNK_DELAY)
        finally:
            printer.disconnect()
    except (btle.BTLEException, ValueError) as err:
        raise PrinterError(err) from err
