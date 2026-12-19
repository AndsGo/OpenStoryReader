"""Optional Windows system tray icon using pure ctypes (zero extra dependencies)."""
from pathlib import Path
import sys
from threading import Thread
import webbrowser


def start_tray(url, on_quit):
    """Start a Windows tray icon on a daemon thread. Returns a stop() callable."""
    if sys.platform != 'win32':
        return lambda: None
    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:
        return lambda: None

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    shell32 = ctypes.windll.shell32

    WM_DESTROY = 0x0002
    WM_CLOSE = 0x0010
    WM_COMMAND = 0x0111
    WM_USER = 0x0400
    WM_TRAY = WM_USER + 20
    WM_LBUTTONUP = 0x0202
    WM_LBUTTONDBLCLK = 0x0203
    WM_RBUTTONUP = 0x0205
    NIM_ADD = 0x00000000
    NIM_DELETE = 0x00000002
    NIF_MESSAGE = 0x00000001
    NIF_ICON = 0x00000002
    NIF_TIP = 0x00000004
    IMAGE_ICON = 1
    LR_LOADFROMFILE = 0x0010
    LR_DEFAULTSIZE = 0x0040
    MF_STRING = 0x0000
    TPM_RIGHTBUTTON = 0x0002
    TPM_BOTTOMALIGN = 0x0020
    ID_OPEN = 1001
    ID_QUIT = 1002

    WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    class GUID(ctypes.Structure):
        _fields_ = [('Data1', wintypes.DWORD), ('Data2', wintypes.WORD),
                    ('Data3', wintypes.WORD), ('Data4', ctypes.c_ubyte * 8)]

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [
            ('style', wintypes.UINT), ('lpfnWndProc', WNDPROC),
            ('cbClsExtra', ctypes.c_int), ('cbWndExtra', ctypes.c_int),
            ('hInstance', wintypes.HINSTANCE), ('hIcon', wintypes.HICON),
            ('hCursor', wintypes.HICON), ('hbrBackground', wintypes.HBRUSH),
            ('lpszMenuName', wintypes.LPCWSTR), ('lpszClassName', wintypes.LPCWSTR),
        ]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [
            ('cbSize', wintypes.DWORD), ('hWnd', wintypes.HWND),
            ('uID', wintypes.UINT), ('uFlags', wintypes.UINT),
            ('uCallbackMessage', wintypes.UINT), ('hIcon', wintypes.HICON),
            ('szTip', wintypes.WCHAR * 128), ('dwState', wintypes.DWORD),
            ('dwStateMask', wintypes.DWORD), ('szInfo', wintypes.WCHAR * 256),
            ('uTimeout', wintypes.UINT), ('szInfoTitle', wintypes.WCHAR * 64),
            ('dwInfoFlags', wintypes.DWORD), ('guidItem', GUID),
            ('hBalloonIcon', wintypes.HICON),
        ]

    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    state = {'hwnd': None}

    def run():
        try:
            hinst = kernel32.GetModuleHandleW(None)
            cls_name = f'OpenStoryReaderTray_{id(state)}'
            ico_path = Path(__file__).resolve().parent / 'static/icon.ico'
            hicon = 0
            if ico_path.is_file():
                hicon = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
            if not hicon:
                hicon = user32.LoadIconW(None, 32512)  # IDI_APPLICATION

            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.uID = 1
            nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = WM_TRAY
            nid.hIcon = hicon
            nid.szTip = 'OpenStoryReader'

            def wndproc(hwnd, msg, wparam, lparam):
                if msg == WM_TRAY:
                    ev = lparam & 0xFFFF
                    if ev in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                        webbrowser.open(url)
                    elif ev == WM_RBUTTONUP:
                        menu = user32.CreatePopupMenu()
                        user32.AppendMenuW(menu, MF_STRING, ID_OPEN, 'Open / 打开阅读器')
                        user32.AppendMenuW(menu, MF_STRING, ID_QUIT, 'Quit / 退出')
                        pt = wintypes.POINT()
                        user32.GetCursorPos(ctypes.byref(pt))
                        user32.SetForegroundWindow(hwnd)
                        user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_BOTTOMALIGN, pt.x, pt.y, 0, hwnd, None)
                        user32.DestroyMenu(menu)
                    return 0
                if msg == WM_COMMAND:
                    cmd = wparam & 0xFFFF
                    if cmd == ID_OPEN:
                        webbrowser.open(url)
                    elif cmd == ID_QUIT:
                        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                        Thread(target=on_quit, daemon=True).start()
                    return 0
                if msg == WM_CLOSE:
                    shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
                    user32.DestroyWindow(hwnd)
                    return 0
                if msg == WM_DESTROY:
                    user32.PostQuitMessage(0)
                    return 0
                return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

            proc = WNDPROC(wndproc)
            wc = WNDCLASSW()
            wc.lpfnWndProc = proc
            wc.hInstance = hinst
            wc.lpszClassName = cls_name
            user32.RegisterClassW(ctypes.byref(wc))
            hwnd = user32.CreateWindowExW(0, cls_name, 'OpenStoryReader', 0, 0, 0, 0, 0, None, None, hinst, None)
            if not hwnd:
                return
            state['hwnd'] = hwnd
            nid.hWnd = hwnd
            shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception:
            pass
        finally:
            state['hwnd'] = None

    Thread(target=run, daemon=True).start()

    def stop():
        hwnd = state.get('hwnd')
        if hwnd:
            try:
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            except Exception:
                pass

    return stop
