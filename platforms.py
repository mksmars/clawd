import ctypes
from ctypes import wintypes as wt

user32 = ctypes.windll.user32
dwm = ctypes.windll.dwmapi
user32.SetProcessDPIAware()

user32.GetParent.argtypes = [wt.HWND]
user32.GetParent.restype = wt.HWND
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long

dwm.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, wt.LPVOID, wt.DWORD]
dwm.DwmGetWindowAttribute.restype = ctypes.c_long
dwm.DwmSetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, wt.LPVOID, wt.DWORD]
dwm.DwmSetWindowAttribute.restype = ctypes.c_long

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(
    wt.BOOL, wt.HANDLE, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM
)

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x20

GW_HWNDNEXT = 2
GA_ROOT = 2


class POINT(ctypes.Structure):
    _fields_ = [("x", wt.LONG), ("y", wt.LONG)]


user32.WindowFromPoint.argtypes = [POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetAncestor.restype = wt.HWND
user32.GetWindow.argtypes = [wt.HWND, wt.UINT]
user32.GetWindow.restype = wt.HWND


def _top_root_at(x, y, ignore):
    """Topmost root window at a screen point, skipping our own windows."""
    hwnd = user32.WindowFromPoint(POINT(int(x), int(y)))
    for _ in range(32):
        if not hwnd:
            return None
        root = user32.GetAncestor(hwnd, GA_ROOT) or hwnd
        if root not in ignore:
            return root
        hwnd = user32.GetWindow(root, GW_HWNDNEXT)
    return None


def window_on_top(hwnd, rect, ignore):
    """True when at least one point of the window's top edge is uncovered."""
    left, top, right, bottom = rect
    for frac in (0.22, 0.5, 0.78):
        x = left + (right - left) * frac
        if _top_root_at(x, top + 3, ignore) == hwnd:
            return True
    return False


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("rcMonitor", wt.RECT),
        ("rcWork", wt.RECT),
        ("dwFlags", wt.DWORD),
    ]


user32.EnumDisplayMonitors.argtypes = [
    wt.HDC, ctypes.POINTER(wt.RECT), MONITORENUMPROC, wt.LPARAM
]
user32.EnumDisplayMonitors.restype = wt.BOOL
user32.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.POINTER(MONITORINFO)]
user32.GetMonitorInfoW.restype = wt.BOOL


def dpi_scale():
    """System DPI relative to 96 DPI (1.0 = 100% scaling)."""
    try:
        user32.GetDpiForSystem.restype = wt.UINT
        dpi = int(user32.GetDpiForSystem())
    except (AttributeError, OSError):
        dpi = 96
    if dpi <= 0:
        dpi = 96
    return max(1.0, dpi / 96.0)


def acquire_single_instance(name="ClawdPet"):
    """Return a mutex handle, or None if another copy is already running."""
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.argtypes = [wt.LPVOID, wt.BOOL, wt.LPCWSTR]
    kernel32.CreateMutexW.restype = wt.HANDLE
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        return None
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return None
    return handle


def _colorref(color):
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return r | (g << 8) | (b << 16)


def style_window(win, bg, text_color):
    """Ask DWM for a dark title bar that matches the window body.

    Windows 11 paints the caption, border and title text with the given
    colours; Windows 10 only understands the dark-mode flag. Unsupported
    attributes fail silently and leave the default frame in place.
    """
    try:
        hwnd = user32.GetParent(win.winfo_id())
    except (AttributeError, OSError):
        return
    dark = ctypes.c_int(1)
    dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), 4)
    for attr, color in ((35, bg), (34, bg), (36, text_color)):
        value = ctypes.c_int(_colorref(color))
        dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(value), 4)


def get_platforms(ignore=()):
    ignore = set(ignore)
    res = {}

    @WNDENUMPROC
    def cb(hwnd, _):
        if hwnd in ignore or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        if user32.GetWindowTextLengthW(hwnd) == 0:
            return True
        cloaked = wt.DWORD()
        dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        r = wt.RECT()
        dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r))
        # Windows sitting on the very top edge (maximized/snapped) have no
        # visible edge above them, so there is nowhere for the pet to stand.
        if r.top <= 0 or r.right - r.left < 150 or r.bottom - r.top < 50:
            return True
        if not window_on_top(hwnd, (r.left, r.top, r.right, r.bottom), ignore):
            return True
        res[hwnd] = (r.left, r.top, r.right, r.bottom)
        return True

    user32.EnumWindows(cb, 0)
    return res


def get_monitors():
    res = []

    @MONITORENUMPROC
    def cb(hmon, hdc, lprc, data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcWork
            res.append((r.left, r.top, r.right, r.bottom))
        return True

    user32.EnumDisplayMonitors(None, None, cb, 0)
    if not res:
        res.append((0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)))
    return res


def virtual_bounds(monitors):
    left = min(m[0] for m in monitors)
    top = min(m[1] for m in monitors)
    right = max(m[2] for m in monitors)
    bottom = max(m[3] for m in monitors)
    return left, top, right, bottom


def set_click_through(hwnd, on):
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    if on:
        style |= WS_EX_TRANSPARENT
    else:
        style &= ~WS_EX_TRANSPARENT
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
