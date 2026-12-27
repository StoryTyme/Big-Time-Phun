"""The little tunes for a badge, played as an old game console would (square waves, made here: there is no sound file). One for the very
first badge, a short one for each after it, and a fanfare for a full case. Where no sound can be played it stays silent."""
import io
import os
import shutil
import subprocess
import tempfile
import threading
import wave

from . import common as C

RATE, LOUD = 22050, 20   # (of 127: well under the music)
NOTE = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
# notes with how long each one is, in sixteenths; a low voice goes under it
TUNES = {'first': ('G4 1 C5 1 E5 1 G5 2 E5 1 A5 2 G5 1 C6 5', 'C3 3 E3 3 F3 3 C3 5'),
         'badge': ('E5 1 A5 1 E6 3', ''),
         'full': ('C5 2 C5 1 C5 1 E5 2 G5 2 F5 2 A5 2 G5 1 A5 1 B5 1 G5 1 C6 2 G5 1 E6 1 D6 1 E6 1 C6 8', 'C3 4 C3 4 F3 4 G3 4 C3 2 G3 2 G3 2 C3 8')}
STEP = 0.075             # seconds of a sixteenth


def _voice(notes, out, loud, duty):
    at, parts = 0, notes.split()
    for note, long in zip(parts[::2], parts[1::2]):
        n = int(int(long) * STEP * RATE)
        pitch = 440 * 2 ** ((NOTE[note[0]] - 9) / 12 + int(note[-1]) - 4)
        for i in range(min(n, len(out) - at)):
            fade = min(1, i / 60) * (1 - i / n) ** 0.6   # (no click at the start; it dies away)
            out[at + i] += loud * fade * (1 if i * pitch / RATE % 1 < duty else -1)
        at += n


def tune(which):
    """The tune as a wav file, in memory."""
    high, low = TUNES[which]
    long = max(sum(int(x) for x in v.split()[1::2]) for v in (high, low))
    out = [0.0] * int(long * STEP * RATE + 1)
    _voice(high, out, LOUD, 0.25)
    if low:
        _voice(low, out, LOUD * 0.7, 0.5)
    f = io.BytesIO()
    with wave.open(f, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(RATE)
        w.writeframes(bytes(max(0, min(255, round(128 + v))) for v in out))
    return f.getvalue()


def _play(which):
    try:
        data = tune(which)
        if C.IS_WINDOWS:
            import winsound
            winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
            return
        cmd = next((c for c in (['afplay'], ['pw-play'], ['paplay'], ['aplay', '-q'], ['ffplay', '-nodisp', '-autoexit', '-loglevel', 'quiet']) if shutil.which(c[0])), None)
        if cmd:
            fd, path = tempfile.mkstemp('.wav')
            try:
                with os.fdopen(fd, 'wb') as f:
                    f.write(data)
                subprocess.run(cmd + [path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
            finally:
                os.remove(path)
    except (OSError, RuntimeError, ImportError, subprocess.SubprocessError):
        pass   # (no sound here)


def play(which):
    """Plays it while the window goes on."""
    threading.Thread(target=_play, args=(which,), daemon=True).start()
