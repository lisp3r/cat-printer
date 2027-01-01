from cat_printer import protocol


def decode_rows(job):
    """Restore the dots from the line commands of a print job."""
    rows = []
    pos = 0
    while pos < len(job):
        size = int.from_bytes(job[pos + 4:pos + 6], 'little')
        cmd, payload = job[pos + 2], job[pos + 6:pos + 6 + size]
        if cmd == protocol.CMD_RAW_LINE:
            rows.append(bytes(b >> i & 1 for b in payload for i in range(8)))
        elif cmd == protocol.CMD_RLE_LINE:
            rows.append(b''.join(bytes([b >> 7]) * (b & 127) for b in payload))
        pos += size + 8
    return rows
