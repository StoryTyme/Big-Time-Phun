"""Background music for the window: loops assets/music.mp3.

Windows plays it through the system's MCI player (no extra packages). macOS
uses afplay; Linux the first of ffplay, mpv, mpg123 or cvlc that is installed.
With none of those it stays silent.
"""
import os
import shutil
import subprocess
import threading

from . import common as C

MUSIC = os.path.join(C.TOOLS_DIR, 'assets', 'music.mp3')


class Music:
    def __init__(self, path=MUSIC):
        self.path = path
        self.playing = False
        self._proc = None
        self._stop = threading.Event()
        self._mci = None
        self.available = os.path.exists(path) and (C.IS_WINDOWS or self._player() is not None)

    # ------------------------------------------------------------ Windows (MCI)
    def _send(self, cmd):
        buf = self._ct.create_unicode_buffer(256)
        return self._mci(cmd, buf, 256, None)

    def _win_start(self):
        if self._mci is None:
            import ctypes
            self._ct = ctypes
            self._mci = ctypes.windll.winmm.mciSendStringW
            self._mci.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
            if self._send(f'open "{self.path}" type mpegvideo alias romtools_music') != 0:
                self.available = False
                return
        self._send('play romtools_music from 0 repeat')

    # ------------------------------------------------------- macOS and Linux
    @staticmethod
    def _player():
        if C.IS_MAC and shutil.which('afplay'):
            return ['afplay'], False
        for cmd, loops in ((['ffplay', '-nodisp', '-loglevel', 'quiet', '-loop', '0'], True),
                           (['mpv', '--no-video', '--really-quiet', '--loop=inf'], True),
                           (['mpg123', '-q', '--loop', '-1'], True),
                           (['cvlc', '--play-and-exit', '--quiet'], False)):
            if shutil.which(cmd[0]):
                return cmd, loops
        return None

    def _loop(self, cmd, loops):
        while not self._stop.is_set():
            try:
                self._proc = subprocess.Popen(cmd + [self.path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                return
            self._proc.wait()
            if loops:
                return

    # ------------------------------------------------------------------ public
    def play(self):
        if not self.available or self.playing:
            return
        self.playing = True
        if C.IS_WINDOWS:
            self._win_start()
            self.playing = self.available
            return
        self._stop.clear()
        cmd, loops = self._player()
        threading.Thread(target=self._loop, args=(cmd, loops), daemon=True).start()

    def stop(self):
        if not self.playing:
            return
        self.playing = False
        if C.IS_WINDOWS:
            self._send('stop romtools_music')
            return
        self._stop.set()
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()

    def close(self):
        self.stop()
        if self._mci is not None:
            self._send('close romtools_music')
            self._mci = None
