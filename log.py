import os
import sys
import time
import traceback

APP_FOLDER = "Clawd"


def appdata_folder():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, APP_FOLDER)


def log_path():
    return os.path.join(appdata_folder(), "errors.log")


_last_write = 0.0
_suppressed = 0


def _write(text):
    try:
        os.makedirs(appdata_folder(), exist_ok=True)
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass


def log_exception(exc_info=None):
    """Write a traceback to %APPDATA%\\Clawd\\errors.log, rate limited."""
    global _last_write, _suppressed
    now = time.time()
    if now - _last_write < 5.0:
        _suppressed += 1
        return
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    if _suppressed:
        _write(f"[{stamp}] ({_suppressed} similar error(s) suppressed)\n")
        _suppressed = 0
    _last_write = now
    info = exc_info if exc_info is not None else sys.exc_info()
    text = "".join(traceback.format_exception(*info))
    _write(f"[{stamp}]\n{text}\n")


def install_tk_handler(root):
    """Keep Tk callback errors out of the void (console=False builds)."""

    def handler(exc_type, exc, tb):
        log_exception((exc_type, exc, tb))

    root.report_callback_exception = handler
