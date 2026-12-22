"""The window's "Report a bug" box: where to send a report, with the details that help (Start-RomGui.ps1 has the same)."""
import os
import platform
import shutil
import subprocess
import sys
import urllib.parse
import webbrowser

from . import __version__
from . import common as C

BUG_EMAIL = 'kid-boffo@proton.me'
ISSUES_URL = 'https://github.com/StoryTyme/Big-Time-Phun/issues/new'
LOG_LINES = 40
TEMPLATE = 'What I did:\n\n\nWhat happened:\n\n\nWhat I expected:\n\n\n'
ACCESS_NOTE = ('GitHub issues need access, as the project is private: email your GitHub user name to '
               f'{BUG_EMAIL} to be added, then accept the invitation GitHub sends you.')


def tools_version():
    """The version and commit of these tools: from git in a cloned copy, else version.txt in a shared zip."""
    git = shutil.which('git')
    if git and os.path.isdir(os.path.join(os.path.dirname(os.path.dirname(C.TOOLS_DIR)), '.git')):
        try:
            r = subprocess.run([git, '-C', C.TOOLS_DIR, 'log', '-1', '--format=%h %cs'], capture_output=True, text=True, timeout=10)
            if r.returncode == 0 and r.stdout.strip():
                return f'{__version__} ({r.stdout.strip()})'
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        with open(os.path.join(C.TOOLS_DIR, 'version.txt'), encoding='utf-8-sig') as f:
            return f.readline().strip() or __version__
    except OSError:
        return __version__


def details(log_text, lines=LOG_LINES):
    """What a report should say about this copy, and the end of the log."""
    log = [l for l in (log_text or '').rstrip().splitlines()][-lines:] if lines else []
    out = ["Kid-Boffo's ROM Utilities, Python version",
           f'Tools version: {tools_version()}',
           f'System: {platform.platform()}',
           f'Python: {platform.python_version()}']
    if log:
        out += ['', f'Last {len(log)} lines of the log:'] + log
    return '\n'.join(out)


def _fit(make, log_text, limit):
    """The longest report (fewest log lines dropped) whose link fits in limit characters."""
    n = LOG_LINES
    while True:
        url = make(TEMPLATE + '---\n' + details(log_text, n))
        if len(url) <= limit or n == 0:
            return url
        n = max(0, n - 5)


def mail_link(log_text):
    # mail programs on Windows cut links off at about 2,000 characters
    return _fit(lambda body: f'mailto:{BUG_EMAIL}?' + urllib.parse.urlencode(
        {'subject': "ROM Utilities bug: ", 'body': body}, quote_via=urllib.parse.quote), log_text, 1900)


def issue_link(log_text):
    return _fit(lambda body: ISSUES_URL + '?' + urllib.parse.urlencode({'title': 'Bug: ', 'body': body}, quote_via=urllib.parse.quote),
                log_text, 7000)


def open_link(url):
    try:
        if C.IS_WINDOWS:
            os.startfile(url)
            return True
        return webbrowser.open(url)
    except OSError:
        return False


def show(app):
    """The box itself, over the main window."""
    tk, theme = app.tk, app.theme
    log_text = app.log.get('1.0', 'end') if getattr(app, 'log', None) else ''
    full = details(log_text)
    w = tk.Toplevel(app.root, bg=theme['Surface'])
    w.title('Report a bug')
    w.resizable(False, False)
    w.transient(app.root)
    x = app.panel.winfo_rootx() + (574 - 520) // 2
    y = app.panel.winfo_rooty() + 40
    w.geometry(f'520x430+{x}+{y}')
    tk.Label(w, text='Report a bug', font=(app.font[0], 12, 'bold'), fg=theme['Gold'], bg=theme['Surface']).place(x=16, y=12)
    intro = ('Something not working right? Thanks for telling us. Say what you did, what happened and what you '
             'expected. The details below help us find it; look them over first, as they can show your folder names.')
    tk.Label(w, text=intro, font=app.font, fg=theme['Text'], bg=theme['Surface'], justify='left', anchor='w', wraplength=488).place(x=16, y=42, width=488)
    box = app.text(w, 16, 100, 488, 188)
    app.set_text(box, full)
    status = tk.Label(w, text='', font=app.font, fg=theme['Good'], bg=theme['Surface'], anchor='w')

    def copy():
        w.clipboard_clear()
        w.clipboard_append(full)
        status.configure(text='The details are on your clipboard.')

    def email():
        copy()
        if open_link(mail_link(log_text)):
            status.configure(text='Your email program should open. The full details are on your clipboard too.')
        else:
            status.configure(text=f'No email program opened: write to {BUG_EMAIL}. The details are on your clipboard.', fg=theme['Gold'])

    def issue():
        copy()
        open_link(issue_link(log_text))
        status.configure(text='GitHub should open in your browser. The details are on your clipboard too.')

    app.button(w, f'Email {BUG_EMAIL}', 16, 298, 200, 30, 'primary', command=email)
    app.button(w, 'Copy details', 222, 298, 110, 30, command=copy)
    app.button(w, 'Open a GitHub issue', 338, 298, 166, 30, command=issue)
    status.place(x=16, y=334, width=488)
    tk.Label(w, text=ACCESS_NOTE, font=app.font, fg=theme['Muted'], bg=theme['Surface'], justify='left', anchor='w', wraplength=488).place(x=16, y=356, width=488)
    app.button(w, 'Close', 414, 394, 90, 28, command=w.destroy)
    w.bind('<Escape>', lambda e: w.destroy())
    w.focus_set()
    return w
