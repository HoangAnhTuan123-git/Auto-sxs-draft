"""The phone window: finding it, taking pictures of it, tapping it, and recognising the screen.

This is the file to change for another phone or another way of showing the phone on the PC.
Every coordinate in this project is a pixel in a W x H picture of the WHOLE window, title bar
included. shot() must return such a picture and tap() takes such coordinates. See CHO-AI.md.
"""
import ctypes
import time
from ctypes import wintypes
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
WINDOW_PROCESS = "YourPhoneAppProxyHost"   # program that owns the phone screen window (Phone Link)
W, H = 586, 1278                           # reference picture size
MINIMAP = (470, 275)                       # opens the big map
BACK = (70, 1217)                          # closes the big map
VK_F8 = 0x77


class Stop(Exception):
    """Ends the run with a message for the user."""


def read_png(path):
    """cv2.imread can't open paths with Vietnamese letters, so read the bytes ourselves."""
    if not Path(path).exists():
        raise Stop(f"Thiếu file: {path}")
    img = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise Stop(f"Không đọc được ảnh: {path}")
    return img


def write_png(path, img):
    cv2.imencode(".png", img)[1].tofile(str(path))


user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32
user32.SetProcessDPIAware()
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetWindowDC.argtypes = [wintypes.HWND]
user32.GetWindowDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.mouse_event.argtypes = [wintypes.DWORD] * 4 + [ctypes.c_void_p]
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                            ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def process_name(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return ""
    buf = ctypes.create_unicode_buffer(1024)
    size = wintypes.DWORD(1024)
    ok = kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
    kernel32.CloseHandle(handle)
    return Path(buf.value).stem if ok else ""


class Phone:
    def __init__(self):
        self.hwnd = None
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def visit(hwnd, _):
            if user32.IsWindowVisible(wintypes.HWND(hwnd)) and not user32.IsIconic(wintypes.HWND(hwnd)):
                r = self.rect(hwnd)
                if r[2] > 200 and r[3] > 400 and process_name(hwnd) == WINDOW_PROCESS:
                    found.append(hwnd)
            return True

        user32.EnumWindows(visit, 0)
        if not found:
            raise Stop("Không tìm thấy cửa sổ màn hình điện thoại. Hãy mở màn hình điện thoại trong Phone Link.")
        self.hwnd = found[0]
        _, _, w, h = self.rect(self.hwnd)
        if abs(w / h - W / H) > 0.02:
            raise Stop(f"Cửa sổ điện thoại có tỉ lệ lạ ({w}x{h}). Hãy để điện thoại dọc. Nếu vẫn lỗi, xem file CHO-AI.md.")

    @staticmethod
    def rect(hwnd):
        r = wintypes.RECT()
        user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))
        return r.left, r.top, r.right - r.left, r.bottom - r.top

    def shot(self):
        _, _, w, h = self.rect(self.hwnd)
        if w < 200 or h < 400:
            raise Stop("Cửa sổ điện thoại đã bị đóng hoặc thu nhỏ.")
        wdc = user32.GetWindowDC(self.hwnd)
        mdc = gdi32.CreateCompatibleDC(wdc)
        bmp = gdi32.CreateCompatibleBitmap(wdc, w, h)
        old = gdi32.SelectObject(mdc, bmp)
        ok = user32.PrintWindow(self.hwnd, mdc, 2)
        gdi32.SelectObject(mdc, old)
        header = np.array([40, w, -h, 1 | (32 << 16), 0, 0, 0, 0, 0, 0], dtype=np.int32)
        data = np.zeros((h, w, 4), np.uint8)
        gdi32.GetDIBits(mdc, bmp, 0, h, data.ctypes.data, header.ctypes.data, 0)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(self.hwnd, wdc)
        if not ok:
            raise Stop("Không chụp được cửa sổ điện thoại.")
        img = data[:, :, :3].copy()
        return img if (w, h) == (W, H) else cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)

    def tap(self, x, y):
        check_stop_key()
        left, top, w, h = self.rect(self.hwnd)
        px, py = left + round(x * w / W), top + round(y * h / H)
        user32.SetForegroundWindow(self.hwnd)
        time.sleep(0.25)
        under = user32.WindowFromPoint(wintypes.POINT(px, py))
        if y < 70 or not under or user32.GetAncestor(under, 2) != self.hwnd:
            raise Stop("Có cửa sổ khác che màn hình điện thoại nên script không bấm.")
        old = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(old))
        user32.SetCursorPos(px, py)
        time.sleep(0.08)
        user32.mouse_event(2, 0, 0, 0, None)
        time.sleep(0.08)
        user32.mouse_event(4, 0, 0, 0, None)
        time.sleep(0.08)
        user32.SetCursorPos(old.x, old.y)


def check_stop_key():
    if user32.GetAsyncKeyState(VK_F8) & 0x8000:
        raise Stop("Bạn đã bấm F8.")


# Pictures that prove which screen is open: (screen, file, box to search in x1, y1, x2, y2)
MARKS = [
    ("view", "mark_view.png", (415, 1035, 495, 1092)),   # yellow emote button: walking view
    ("map", "mark_map.png", (522, 870, 566, 908)),       # "+" of the zoom slider: big map
    ("map", "mark_map2.png", (462, 277, 534, 307)),      # search bar: big map, if a label hides the "+"
]
_images = {}


def picture(name):
    if name not in _images:
        _images[name] = read_png(HERE / name)
    return _images[name]


def mark_scores(img):
    return [(kind, name, float(cv2.matchTemplate(img[y1:y2, x1:x2], picture(name), cv2.TM_CCOEFF_NORMED).max()))
            for kind, name, (x1, y1, x2, y2) in MARKS]


def screen_kind(img):
    """"view" (walking), "map" (big map) or "other". The script never taps on "other"."""
    return next((kind for kind, _, score in mark_scores(img) if score > 0.8), "other")
