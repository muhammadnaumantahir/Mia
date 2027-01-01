"""Adapted from OpenUltron 881ddba server/desktop_control.py, Apache-2.0.
Mia requires exact reviewed HWND, PID and title, and checks focus before input.
"""
import time
import ctypes

KEYS = {"Left":37, "Up":38, "Right":39, "Down":40, "Home":36, "End":35,
        "Page Up":33, "Page Down":34, "Tab":9}

def windows():
    import win32gui as gui
    import win32process
    rows=[]
    def visit(hwnd,_):
        title=gui.GetWindowText(hwnd)
        if title and gui.IsWindowVisible(hwnd) and not gui.GetWindowLong(hwnd,-20)&0x80:
            rows.append((hwnd,win32process.GetWindowThreadProcessId(hwnd)[1],title))
        return True
    gui.EnumWindows(visit,None)
    return rows

def confirm(summary):
    return ctypes.windll.user32.MessageBoxW(None,summary,"Mia · Allow this action?",0x10000|0x124)==6

def execute(window,action,value,x,y):
    import win32gui as gui
    import win32api as api
    user=ctypes.windll.user32
    hwnd=window[0]
    def guard():
        if (gui.GetForegroundWindow()!=hwnd or window not in windows()
                or any(api.GetAsyncKeyState(k)&0x8000 for k in (16,17,18,27,91,92))):
            raise ValueError("Window or keyboard state changed.")
    if window not in windows():
        raise ValueError()
    if gui.IsIconic(hwnd):
        gui.ShowWindow(hwnd,9)
    gui.SetForegroundWindow(hwnd)
    time.sleep(.15)
    guard()
    if action=="focus":
        return
    if action=="key":
        vk=KEYS[value]
        user.keybd_event(vk,0,0,0)
        user.keybd_event(vk,0,2,0)
        return
    if action=="type":
        import win32process
        import win32con
        import os
        proc=api.OpenProcess(win32con.PROCESS_QUERY_INFORMATION|win32con.PROCESS_VM_READ,False,window[1])
        try:
            exe=win32process.GetModuleFileNameEx(proc,0)
            if os.path.basename(exe).lower()!="notepad.exe":
                raise ValueError()
        finally:
            proc.Close()
        import win32com.client
        import pythoncom
        pythoncom.CoInitialize()
        try:
            shell=win32com.client.Dispatch("WScript.Shell")
            for char in value:
                guard()
                shell.SendKeys(char,True)
        finally:
            pythoncom.CoUninitialize()
        return
    if not (0<=x<gui.GetClientRect(hwnd)[2] and 0<=y<gui.GetClientRect(hwnd)[3]):
        raise ValueError()
    point=gui.ClientToScreen(hwnd,(x,y))
    api.SetCursorPos(point)
    time.sleep(.05)
    guard()
    if api.GetCursorPos()!=point or gui.GetAncestor(gui.WindowFromPoint(point),2)!=hwnd:
        raise ValueError()
    if action=="click":
        user.mouse_event(0x0002,0,0,0,0)
        user.mouse_event(0x0004,0,0,0,0)
    elif action=="scroll":
        notch=120 if value=="Up" else -120
        user.mouse_event(0x0800,0,0,notch,0)
