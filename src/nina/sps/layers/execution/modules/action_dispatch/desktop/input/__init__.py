"""Windows input for an explicitly selected visible window."""

import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass


class MouseEvent(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_int32),
        ("dy", ctypes.c_int32),
        ("data", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("extra", ctypes.c_size_t),
    ]


class KeyEvent(ctypes.Structure):
    _fields_ = [
        ("vk", ctypes.c_uint16),
        ("scan", ctypes.c_uint16),
        ("flags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("extra", ctypes.c_size_t),
    ]


class HardwareEvent(ctypes.Structure):
    _fields_ = [("message", ctypes.c_uint32), ("low", ctypes.c_uint16), ("high", ctypes.c_uint16)]


class InputPayload(ctypes.Union):
    _fields_ = [("mouse", MouseEvent), ("keyboard", KeyEvent), ("hardware", HardwareEvent)]


class WinInput(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint32), ("payload", InputPayload)]


def validate_text(text):
    if not text.strip() or len(text) > 256 or not text.isprintable():
        raise ValueError("Enter up to 256 printable characters on one line.")
    return text


def send_text(api, text):
    text = validate_text(text)
    data = text.encode("utf-16-le")
    events = []
    for i in range(0, len(data), 2):
        unit = int.from_bytes(data[i : i + 2], "little")
        for flags in (4, 6):  # KEYEVENTF_UNICODE, followed by KEYUP.
            events.append(WinInput(1, InputPayload(keyboard=KeyEvent(0, unit, flags, 0, 0))))
    payload = (WinInput * len(events))(*events)
    api.SendInput.argtypes = [ctypes.c_uint32, ctypes.POINTER(WinInput), ctypes.c_int]
    api.SendInput.restype = ctypes.c_uint32
    sent = api.SendInput(len(events), payload, ctypes.sizeof(WinInput))
    if sent != len(events):
        raise ValueError(
            "Windows did not accept all keyboard input. Check the target before retrying."
        )


def windows():
    if sys.platform != "win32":
        return {}
    api = ctypes.windll.user32
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found = {}

    @callback
    def visit(hwnd, _):
        title = ctypes.create_unicode_buffer(512)
        handle = wintypes.HWND(hwnd)
        pid = wintypes.DWORD()
        api.GetWindowThreadProcessId(handle, ctypes.byref(pid))
        if api.IsWindowVisible(handle) and api.GetWindowTextW(handle, title, 512):
            found[hwnd] = (pid.value, title.value)
        return True

    api.EnumWindows(visit, 0)
    return found


@dataclass(frozen=True)
class Input:
    kind: str
    hwnd: int
    identity: tuple
    x: int
    y: int
    text: str = ""

    @property
    def target(self):
        suffix = (
            f" at client coordinates ({self.x}, {self.y})"
            if self.kind in ("Move pointer", "Left click")
            else ""
        )
        if self.kind == "Type text":
            suffix = " · insert text: " + self.text
        return self.identity[1] + suffix

    def apply(self):
        if windows().get(self.hwnd) != self.identity:
            raise ValueError("Window changed. Refresh and review again.")
        api = ctypes.windll.user32
        api.GetForegroundWindow.restype = wintypes.HWND
        api.WindowFromPoint.restype = wintypes.HWND
        api.GetAncestor.restype = wintypes.HWND
        handle = wintypes.HWND(self.hwnd)
        api.SetForegroundWindow(handle)
        if api.GetForegroundWindow() != self.hwnd:
            raise ValueError("Could not focus the selected window.")
        if self.kind in ("Move pointer", "Left click"):
            rect = wintypes.RECT()
            point = wintypes.POINT(self.x, self.y)
            if not api.GetClientRect(handle, ctypes.byref(rect)) or not (
                0 <= self.x < rect.right and 0 <= self.y < rect.bottom
            ):
                raise ValueError("Point outside the selected window.")
            if not api.ClientToScreen(handle, ctypes.byref(point)):
                raise ValueError("Cannot locate point.")
            hit = api.WindowFromPoint(point)
            if not hit or api.GetAncestor(wintypes.HWND(hit), 2) != self.hwnd:
                raise ValueError("Point covered by another window.")
            if not api.SetCursorPos(point.x, point.y):
                raise ValueError("Cannot move pointer.")
            if self.kind == "Left click":
                actual = wintypes.POINT()
                if (
                    not api.GetCursorPos(ctypes.byref(actual))
                    or (actual.x, actual.y) != (point.x, point.y)
                    or api.WindowFromPoint(actual) != hit
                    or api.GetForegroundWindow() != self.hwnd
                ):
                    raise ValueError("Click target changed. Review again.")
                if any(api.GetAsyncKeyState(k) & 0x8000 for k in (16, 17, 18, 91, 92)):
                    raise ValueError("Release modifier keys first.")
                api.mouse_event(2, 0, 0, 0, 0)
                api.mouse_event(4, 0, 0, 0, 0)
        else:
            if any(api.GetAsyncKeyState(k) & 0x8000 for k in (16, 17, 18, 91, 92)):
                raise ValueError("Release modifier keys first.")
            if api.GetForegroundWindow() != self.hwnd:
                raise ValueError("Window focus changed.")
            if self.kind == "Type text":
                send_text(api, self.text)
            else:
                key = {"Page up": 33, "Page down": 34, "Home": 36, "End": 35}[self.kind]
                api.keybd_event(key, 0, 1, 0)
                api.keybd_event(key, 0, 3, 0)
