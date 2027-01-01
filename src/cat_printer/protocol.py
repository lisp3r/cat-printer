"""GT01 printer protocol.

Every command has the same layout:

    51 78 | command | 00 | payload length (2 bytes, LE) | payload | crc8 | ff
"""

PRINT_WIDTH = 384                # dots per line
BYTES_PER_LINE = PRINT_WIDTH // 8
ENERGY = 12000                   # heat, i.e. how dark the print is
IMG_SPEED = 30
TEXT_SPEED = 25
FINAL_SPEED = 25
MAX_RUN = 127

CMD_FEED_PAPER = 0xA1
CMD_RAW_LINE = 0xA2
CMD_GET_STATE = 0xA3
CMD_QUALITY = 0xA4
CMD_LATTICE = 0xA6
CMD_GET_INFO = 0xA8
CMD_ENERGY = 0xAF
CMD_GET_ID = 0xBB
CMD_SPEED = 0xBD
CMD_PRINT_TYPE = 0xBE
CMD_RLE_LINE = 0xBF

LATTICE_START = bytes.fromhex('aa551738445f5f5f44382c')
LATTICE_END = bytes.fromhex('aa55170000000000000017')


def crc8(data: bytes) -> int:
    """CRC-8, polynomial 0x07."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc << 1 ^ 0x07 if crc & 0x80 else crc << 1) & 0xFF
    return crc


def command(cmd: int, payload: bytes) -> bytes:
    return (bytes([0x51, 0x78, cmd, 0]) + len(payload).to_bytes(2, 'little')
            + payload + bytes([crc8(payload), 0xFF]))


def pack_line(row) -> bytes:
    """One bit per dot, the leftmost dot is the least significant bit."""
    return bytes(sum(dot << bit for bit, dot in enumerate(row[i:i + 8]))
                 for i in range(0, len(row), 8))


def rle_line(row) -> bytes:
    """One byte per run: color in the high bit, run length in the other 7."""
    res = bytearray()
    start = 0
    for i in range(1, len(row) + 1):
        if i == len(row) or row[i] != row[start]:
            run = i - start
            while run > 0:
                res.append(row[start] << 7 | min(run, MAX_RUN))
                run -= MAX_RUN
            start = i
    return bytes(res)


def encode_line(row) -> bytes:
    """Encode a line with RLE, or as raw bits if RLE makes it longer."""
    if len(row) != PRINT_WIDTH:
        raise ValueError(f'expected {PRINT_WIDTH} dots in a line, got {len(row)}')
    rle = rle_line(row)
    if len(rle) > BYTES_PER_LINE:
        return command(CMD_RAW_LINE, pack_line(row))
    return command(CMD_RLE_LINE, rle)


def encode_job(rows, text: bool = False, energy: int = ENERGY,
               margin: bool = True) -> bytes:
    """Build the complete print job from rows of dots.

    The margin is blank paper fed at the end, so that the print can be torn off.
    """
    if not 0 < energy <= 0xFFFF:
        raise ValueError('energy must be in range 1..65535')

    get_state = command(CMD_GET_STATE, b'\x00')
    final_speed = command(CMD_SPEED, bytes([FINAL_SPEED]))
    feed_paper = command(CMD_FEED_PAPER, (48).to_bytes(2, 'little'))

    return b''.join([
        get_state,
        command(CMD_QUALITY, b'\x33'),
        command(CMD_LATTICE, LATTICE_START),
        command(CMD_ENERGY, energy.to_bytes(2, 'little')),
        command(CMD_PRINT_TYPE, bytes([text])),
        command(CMD_SPEED, bytes([TEXT_SPEED if text else IMG_SPEED])),
        *map(encode_line, rows),
        final_speed,
        *([feed_paper] * 2 if margin else []),
        final_speed,
        command(CMD_LATTICE, LATTICE_END),
        get_state,
    ])


def handshake() -> list:
    """Packets to be sent before a print job."""
    return [
        command(CMD_GET_INFO, b'\x00') + command(CMD_GET_STATE, b'\x00'),
        command(CMD_GET_ID, b'\x01'),
    ]
