"""The sounds of "What should I play next?" (a flying saucer) and "What should I get next?" (a claw machine), made here as an old game
console would: squares, triangles and noise. There is no sound file. They go with the pictures of nextwin.py, 20 of those a second.
Where no sound can be played it stays silent."""
import io
import math
import os
import random
import shutil
import subprocess
import tempfile
import threading
import wave

from . import common as C
from .chime import NOTE

RATE = 22050
PER = 20               # pictures a second
CATCH = 46             # pictures for one catch of the claw
END_UFO, END_CLAW = 3.9, 3 / PER   # seconds: where the last notes begin (of the claw: after its last catch)


def _hz(note):
    return 440 * 2 ** ((NOTE[note[0]] - 9 + (note[1:-1] == '#') - (note[1:-1] == 'b')) / 12 + int(note[-1]) - 4)


def _square(part):
    return lambda p: 1 if p % 1 < part else -1


def _triangle(p):
    return 4 * abs(p % 1 - 0.5) - 1


def _sine(p):
    return math.sin(2 * math.pi * p)


class Sound:
    def __init__(self, seconds):
        self.out = [0.0] * int(seconds * RATE)

    def tone(self, at, long, pitch, loud=18, voice=None, attack=0.004, fade=0.6):
        """pitch: hertz, or what it is at a moment from 0 to 1."""
        out, n, a, p, voice = self.out, int(long * RATE), int(at * RATE), 0, voice or _square(0.25)
        rise = attack * RATE
        for i in range(min(n, len(out) - a)):
            t = i / n
            p += (pitch(t) if callable(pitch) else pitch) / RATE
            out[a + i] += loud * min(1, i / rise) * (1 - t) ** fade * voice(p)

    def noise(self, at, long, loud=18, hold=6, fade=1.5):
        n, a, dice, v = int(long * RATE), int(at * RATE), random.Random(1), 0
        for i in range(min(n, len(self.out) - a)):
            if i % hold == 0:
                v = dice.uniform(-1, 1)
            self.out[a + i] += loud * (1 - i / n) ** fade * v

    def tune(self, at, notes, step, loud=18, voice=None, fade=0.6, waver=0):
        parts = notes.split()
        for note, long in zip(parts[::2], parts[1::2]):
            long = int(long) * step
            if note != '-':
                f = _hz(note)
                self.tone(at, long, (lambda t, f=f, long=long: f * (1 + waver * math.sin(t * long * 2 * math.pi * 6))) if waver else f, loud, voice, fade=fade)
            at += long

    def echo(self, after=0.17, part=0.35):
        d = int(after * RATE)
        for i in range(d, len(self.out)):
            self.out[i] += part * self.out[i - d]

    def thunk(self, at, loud=24):
        self.tone(at, 0.12, lambda t: 150 - 90 * t, loud, _triangle, fade=1)
        self.noise(at, 0.05, loud * 0.6, 9)

    def wav(self, start=0):
        f = io.BytesIO()
        with wave.open(f, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(1)
            w.setframerate(RATE)
            w.writeframes(bytes(max(0, min(255, round(128 + v))) for v in self.out[int(start * RATE):]))
        return f.getvalue()


def ufo():
    """The shelf ticks past, the saucer wavers in, its beam climbs, and a strange chord turns friendly."""
    s, last = Sound(7.2), 0
    for i in range(440):
        x = int(12 * (1 - (1 - i / 440) ** 3))
        if x != last:
            last = x
            s.tone(i / 200, 0.03, 520, 7, _square(0.5))
    s.tone(0.7, 1.7, lambda t: (330 + 150 * math.sin(t * math.pi)) * (1 + 0.035 * math.sin(t * 1.7 * 2 * math.pi * 6.5)), 15, _sine, 0.25, 0.25)
    s.tone(2.3, 1.6, lambda t: 220 * 2 ** (t * 1.5) * (1 + 0.06 * math.sin(t * 1.6 * 2 * math.pi * 11)), 11, _triangle, 0.05, 0.2)
    for i in range(16):
        s.tone(2.35 + i * 0.095, 0.09, _hz(('E4', 'Bb4', 'E5', 'Bb5')[i % 4]) * 2 ** (i // 4 / 12), 7, _square(0.125))
    s.tune(END_UFO, 'E5 2 Bb5 2 A5 2 E6 7', 0.13, 15, _triangle, 0.45, 0.012)
    s.tune(END_UFO, 'E3 2 E3 2 F3 2 A2 7', 0.13, 14, _square(0.5), 0.7)
    s.tune(END_UFO + 0.78, 'C#5 7', 0.13, 8, _square(0.125), 0.8, 0.01)
    s.echo()
    return s


def claw(catches):
    """Motors, clunks, and for each catch the bling of a coin, a step higher every time; the last notes when it has them all."""
    one = Sound(CATCH / PER)

    def hum(a, b, low, high):
        for i in range(b - a):
            f = low + (high - low) * i / (b - a) + (18 if i % 2 else 0)
            one.tone((a + i) / PER, 0.05, lambda t, f=f: f, 6, _square(0.5), fade=0.1)
    hum(0, 12, 110, 118)
    one.thunk(12 / PER, 12)
    hum(12, 20, 190, 95)
    one.thunk(20 / PER)
    one.noise(20.8 / PER, 0.04, 12, 3)
    hum(22, 30, 95, 190)
    hum(30, 38, 118, 110)
    one.noise(38 / PER, 0.03, 10, 3)
    one.tone(38.4 / PER, 0.27, lambda t: 900 - 520 * t, 8, _square(0.25), fade=0.3)
    one.thunk(44 / PER, 20)
    s = Sound(CATCH / PER * catches + 1.7)
    for k in range(catches):
        at = int(k * CATCH / PER * RATE)
        for i, v in enumerate(one.out):
            s.out[at + i] += v
        up = 2 ** (2 * k / 12)
        s.tone((k * CATCH + 44.6) / PER, 0.07, _hz('B5') * up, 13)
        s.tone((k * CATCH + 44.6) / PER + 0.07, 0.28, _hz('E6') * up, 13)
    end = catches * CATCH / PER + END_CLAW
    s.tune(end, 'E5 1 G#5 1 B5 1 E6 1 - 1 B5 1 E6 5', 0.085, 15)
    s.tune(end, 'E3 2 B3 2 E3 1 B2 1 E3 5', 0.085, 13, _square(0.5))
    return s


_made = {}


def made(kind, catches=0, end=False):
    """The sound as a wav file, in memory. end: only its last notes."""
    key = (kind, catches, end)
    if key not in _made:
        s = ufo() if kind == 'ufo' else claw(catches)
        _made[kind, catches, False] = s.wav()
        _made[kind, catches, True] = s.wav(END_UFO if kind == 'ufo' else catches * CATCH / PER + END_CLAW)
    return _made[key]


class Player:
    """Plays one sound at a time, and can stop it."""
    def __init__(self):
        self.now, self.turn = None, 0

    def play(self, data):
        self.stop()
        if C.IS_WINDOWS:
            try:
                import ctypes
                ctypes.windll.winmm.PlaySoundW.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_uint]
                self.now = data   # (kept: it plays from there)
                ctypes.windll.winmm.PlaySoundW(data, None, 0x0004 | 0x0001 | 0x0002)   # (from memory, meanwhile, no other sound instead)
            except (OSError, AttributeError):
                pass
            return
        threading.Thread(target=self._elsewhere, args=(data, self.turn), daemon=True).start()

    def _elsewhere(self, data, turn):
        cmd = next((c for c in (['afplay'], ['pw-play'], ['paplay'], ['aplay', '-q'], ['ffplay', '-nodisp', '-autoexit', '-loglevel', 'quiet']) if shutil.which(c[0])), None)
        if not cmd:
            return
        try:
            fd, path = tempfile.mkstemp('.wav')
            try:
                with os.fdopen(fd, 'wb') as f:
                    f.write(data)
                if turn != self.turn:   # (stopped before it began)
                    return
                self.now = p = subprocess.Popen(cmd + [path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                p.wait(timeout=30)
            finally:
                os.remove(path)
        except (OSError, subprocess.SubprocessError):
            pass   # (no sound here)

    def stop(self):
        self.turn += 1
        if self.now is None:
            return
        try:
            if C.IS_WINDOWS:
                import ctypes
                ctypes.windll.winmm.PlaySoundW(None, None, 0)
            else:
                self.now.terminate()
        except (OSError, AttributeError):
            pass
        self.now = None
