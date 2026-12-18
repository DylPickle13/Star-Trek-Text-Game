#!/usr/bin/env python3
"""TTY smoke test: verifies the full-screen redraw mode works on a real
terminal (pseudo-TTY): screen clears between frames, the grid/status panel is
redrawn in place every turn, and the game exits cleanly on EOF.

Skipped automatically on platforms without pty (Windows)."""

import os
import select
import subprocess
import sys
import time
import unittest

try:
    import pty
    import fcntl
    import termios
    import struct
    HAVE_PTY = True
except ImportError:
    HAVE_PTY = False

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEAR = "\033[2J"


@unittest.skipUnless(HAVE_PTY and hasattr(termios, "TIOCSWINSZ"),
                     "needs a pty (POSIX)")
class TestTTYFullScreen(unittest.TestCase):

    def _play(self, inputs, cols=80, rows=24, timeout=20):
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack("HHHH", rows, cols, 0, 0))
        env = dict(os.environ, COLUMNS=str(cols), LINES=str(rows),
                   TERM="xterm-256color")
        proc = subprocess.Popen(
            [sys.executable, "star_trek_text_game.py"],
            stdin=slave, stdout=slave, stderr=slave,
            env=env, cwd=PROJECT_ROOT, close_fds=True)
        os.close(slave)
        out = bytearray()

        def drain(seconds):
            end = time.time() + seconds
            while time.time() < end:
                r, _, _ = select.select([master], [], [], 0.05)
                if r:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        return
                    if not chunk:
                        return
                    out.extend(chunk)

        try:
            drain(0.8)                                  # title screen
            for line in inputs:
                os.write(master, (line + "\n").encode())
                time.sleep(0.12)
                drain(0.4)
            os.write(master, b"\x04")                   # Ctrl-D -> EOF
            end = time.time() + timeout
            while time.time() < end and proc.poll() is None:
                drain(0.2)
            proc.wait(timeout=5)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            os.close(master)
        return proc.returncode, out.decode("utf-8", "replace")

    def test_full_screen_redraw(self):
        code, text = self._play(["",      # start
                                 "5",     # sensors
                                 "",      # back from sensors
                                 "1", "1", "2",   # impulse: up, 2 spaces
                                 "3", "5"])       # torpedo: up-left
        self.assertEqual(code, 0)
        self.assertGreaterEqual(text.count(CLEAR), 3,
                                "expected a screen clear per frame")
        last_frame = text.rsplit(CLEAR, 1)[-1]
        self.assertIn("=== Sector 5 ===", last_frame)
        self.assertIn("1  2  3  4  5  6  7  8", last_frame)   # grid header
        self.assertIn("Days left:", last_frame)                # status block
        self.assertIn("Power Left:", last_frame)
        # the whole frame must fit the 24-row terminal (grid + status + msgs)
        frame_lines = last_frame.split("Actions:")[0].strip().splitlines()
        self.assertLessEqual(len(frame_lines), 24)

    def test_docked_and_narrow_terminal_do_not_crash(self):
        # tiny terminal: layout must degrade, not explode
        code, text = self._play(["", "1", "2", "1"], cols=40, rows=12)
        self.assertEqual(code, 0)
        self.assertIn(CLEAR, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)