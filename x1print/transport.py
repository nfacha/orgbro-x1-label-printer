"""Direct Bluetooth serial connection to a paired X1. No COM port needed."""
import socket
import time

from .protocol import STATUS, PacketBuilder, Status, split_frames
from .system import paired_printers

CHANNEL = 1
CHUNK, PAUSE = 255, 0.03


class PrinterError(Exception):
    pass


class Printer:
    def __init__(self, address=None):
        if not address:
            found = paired_printers()
            if not found:
                raise PrinterError("No X1 is paired. Pair it in the Bluetooth settings first.")
            address = found[0][1]
        self.address = address
        self.packet = PacketBuilder()
        self.buf = b""
        self.sock = None

    def __enter__(self):
        if not hasattr(socket, "AF_BLUETOOTH"):
            raise PrinterError("This Python was built without Bluetooth support. Use your system's own Python 3.")
        for attempt in range(3):
            sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
            sock.settimeout(12)
            try:
                sock.connect((self.address, CHANNEL))
                self.sock = sock
                return self
            except OSError as e:
                sock.close()
                error = e
                time.sleep(0.7)
        raise PrinterError("Could not connect to the X1. Check that it is on and that the phone app is closed. "
                           f"({error})")

    def __exit__(self, *_):
        self.sock.close()

    def send(self, data):
        self.sock.settimeout(30)     # long jobs wait here while the printer catches up
        try:
            for i in range(0, len(data), CHUNK):
                self.sock.sendall(data[i:i + CHUNK])
                time.sleep(PAUSE)
        except OSError as e:
            raise PrinterError(f"Lost the connection while sending. ({e})") from e

    def replies(self, wait):
        """Yield (cmd, payload) for up to `wait` seconds."""
        end = time.monotonic() + wait
        while (left := end - time.monotonic()) > 0:
            self.sock.settimeout(left)
            try:
                data = self.sock.recv(1024)
            except TimeoutError:
                return
            except OSError as e:
                raise PrinterError(f"Lost the connection. ({e})") from e
            if not data:
                raise PrinterError("The printer closed the connection.")
            frames, self.buf = split_frames(self.buf + data)
            yield from frames

    def ask(self, cmd, payload=b"", wait=1.5):
        self.send(self.packet(cmd, payload))
        return next(self.replies(wait), None)

    def poll(self):
        """Ask for the status once. None if there is no answer."""
        for _ in self.replies(0.05):      # throw away late answers to earlier requests
            pass
        self.send(self.packet(STATUS))
        for cmd, p in self.replies(2):
            if cmd == 0xFF and len(p) >= 7:
                return Status.parse(p)
        return None

    def status(self):
        status = self.poll() or self.poll()
        if not status:
            raise PrinterError("The printer did not answer. Turn it off and on, then try again.")
        return status

    def print_job(self, commands, timeout=60):
        status = self.status()
        if status.problem():
            raise PrinterError(status.problem())
        self.send(b"".join(self.packet(c, p) for c, p in commands))
        end = time.monotonic() + timeout
        idle = 0
        while time.monotonic() < end:
            time.sleep(0.4)
            status = self.poll()
            if not status:                # busy printing: the X1 stays silent during longer jobs
                idle = 0
                continue
            if status.problem():
                raise PrinterError(status.problem())
            idle = 0 if status.printing else idle + 1
            if idle >= 2:
                return status
        raise PrinterError("The label was sent, but the printer did not confirm that it finished. "
                           "Check the paper before printing again.")
