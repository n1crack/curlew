"""The server's side of a WebSocket, for tests. It says every message back, and does odd things when told to."""
import base64, hashlib, struct


def accept(key): return base64.b64encode(hashlib.sha1(key.encode() + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest()).decode()


def frame(kind, data, end=True):
    size = len(data)
    head = struct.pack("!BB", 128 * end | kind, size) if size < 126 else struct.pack("!BBH", 128 * end | kind, 126, size) if size < 65536 else struct.pack("!BBQ", 128 * end | kind, 127, size)
    return head + data


def talk(read, write, seen):
    """`read(n)` gives exactly n bytes or fails. Everything the client says is added to `seen`."""
    write(frame(1, b"hello"))
    while True:
        a, b = read(2)
        kind, size = a & 15, b & 127
        assert b & 128, "a client's message must be masked"
        if size == 126: size = struct.unpack("!H", read(2))[0]
        elif size == 127: size = struct.unpack("!Q", read(8))[0]
        mask, data = read(4), read(size)
        data = bytes(c ^ mask[i % 4] for i, c in enumerate(data)) if size < 1 << 16 else data
        seen.append((kind, data))
        if kind == 8: write(frame(1, b"last words") + frame(8, data)); return
        if kind != 1: continue
        if data == b"bye": write(frame(8, struct.pack("!H", 4000) + b"enough")); return
        elif data == b"cut": return
        elif data == b"binary": write(frame(2, bytes(range(8))))
        elif data == b"ping": write(frame(9, b"are you there"))
        elif data == b"big": write(frame(1, b"x" * 3_000_000))
        elif data == b"split": write(frame(1, b"in ", False) + frame(9, b"?") + frame(0, b"two ", False) + frame(0, b"parts"))
        elif data == b"noise": write(b"\xff" * 40)
        elif data == b"bad": write(frame(1, b"\xff\xfe"))
        else: write(frame(1, data))
