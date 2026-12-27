"""Opens the window of Kid-Boffo's ROM Utilities. Double-click it (on Windows, without a console window)."""
# No #! line here: Windows' launcher would follow it to a python3.exe, which opens a command prompt behind the window.
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from romtools import selfupdate
    selfupdate.recover()   # (an update that was cut off)
    from romtools import gui
    gui.run(gui.argparse.Namespace(create_shortcut=False))
except BaseException as e:
    if isinstance(e, SystemExit) and not isinstance(e.code, str):
        raise
    # no console to print to: show the problem in a box
    text = e.code if isinstance(e, SystemExit) else ''.join(traceback.format_exception(type(e), e, e.__traceback__))[-1500:]
    try:
        import tkinter
        from tkinter import messagebox
        tkinter.Tk().withdraw()
        messagebox.showerror("Kid-Boffo's ROM Utilities", f'The window could not open:\n\n{text}')
    except Exception:
        print(text, file=sys.stderr)
    sys.exit(1)
