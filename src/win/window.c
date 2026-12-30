// The Windows side of the window: Win32 on the main thread, and nothing Curlew decides.
//
// It shows the pixels Curlew draws and passes on keys, clicks and the clipboard, in the messages of src/mac/window.m: two u32,
// kind and length, then that many bytes. Both sides share a process, so the messages wait in memory instead of a socket.
// The other end is src/window/win.blood.
#define UNICODE
#define WINVER 0x0A00
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <windowsx.h>
#include <commdlg.h>
#include <dwmapi.h>
#include <shellapi.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

enum { HELLO, SIZE_IS, KEY, PRESS, RELEASE, MOVE, LEAVE, FOCUS, PASTED, CLOSE, WHEEL, PICKED, FILE_AT, FILES, EXPOSE, LOOK, FRAME };  // To Curlew
enum { OPEN, DRAW, TITLE, COPY, PASTE, CURSOR, MENU, ASK_FILE, TABS, REST, DRESS, END };                                 // From Curlew
enum { SHIFT = 1, CTRL = 2, ALT = 4 };
enum { TEXT, ENTER, TAB, ESCAPE, BACK, DEL, LEFT, RIGHT, UP, DOWN, HOME, END_KEY, PAGE_UP, PAGE_DOWN, FUNCTION = 100 };

#define OBEY (WM_APP + 1)  // wParam is the kind, lParam the data

typedef struct { uint32_t length; uint8_t bytes[]; } Data;

static DWORD main_thread;
static HWND window;
static HCURSOR cursor;
static int least_w, least_h, wheel;
static BOOL cloaked, inside;
static int parts[5];        // From where to where the title bar has tabs, and the environment; and its height
static int hot, held, told;  // The button of the title bar under the pointer, the one that is held down, and what Curlew knows
static WCHAR half;  // The first part of a character that Windows sends in two

// ---------------------------------------------------------------- messages to Curlew

static CRITICAL_SECTION lock;
static HANDLE said, drawn, opened;
static uint8_t *queue;
static size_t queued, room;
static volatile LONG over;
static volatile LONG picture_w, picture_h;

static void tell(uint32_t kind, const int32_t *numbers, uint32_t count, const void *bytes, uint32_t length) {
    uint32_t head[2] = {kind, count * 4 + length};
    size_t all = sizeof head + head[1];
    EnterCriticalSection(&lock);
    if (queued + all > room) {
        size_t more = (queued + all) * 2 + 1024;
        uint8_t *next = realloc(queue, more);
        if (!next) {
            LeaveCriticalSection(&lock);
            return;
        }
        queue = next;
        room = more;
    }
    memcpy(queue + queued, head, sizeof head);
    if (count) memcpy(queue + queued + sizeof head, numbers, count * 4);
    if (length) memcpy(queue + queued + sizeof head + count * 4, bytes, length);
    queued += all;
    LeaveCriticalSection(&lock);
    SetEvent(said);
}

/// `count` UTF-16 units of `text`, or up to its end when that's -1.
static void tell_text(uint32_t kind, const int32_t *numbers, uint32_t n, const WCHAR *text, int count) {
    if (count < 0) count = (int)wcslen(text);
    int size = count ? WideCharToMultiByte(CP_UTF8, 0, text, count, NULL, 0, NULL, NULL) : 0;
    char *bytes = malloc((size_t)size + 1);
    if (!bytes) return;
    if (size) WideCharToMultiByte(CP_UTF8, 0, text, count, bytes, size, NULL, NULL);
    tell(kind, numbers, n, bytes, (uint32_t)size);
    free(bytes);
}

/// UTF-8 as UTF-16 that ends with a 0; the caller frees it.
static WCHAR *wide(const uint8_t *bytes, uint32_t length) {
    int n = length ? MultiByteToWideChar(CP_UTF8, 0, (const char *)bytes, (int)length, NULL, 0) : 0;
    WCHAR *out = malloc(((size_t)n + 1) * sizeof *out);
    if (!out) return NULL;
    if (n) MultiByteToWideChar(CP_UTF8, 0, (const char *)bytes, (int)length, out, n);
    out[n] = 0;
    return out;
}

static BOOL down(int key) { return GetKeyState(key) < 0; }
static int mods(void) { return (down(VK_SHIFT) ? SHIFT : 0) | (down(VK_CONTROL) ? CTRL : 0) | (down(VK_MENU) ? ALT : 0); }
static void key(int code, int with, const WCHAR *text, int count) { tell_text(KEY, (int32_t[]){with, code}, 2, text, count); }

/// In quarters: 4 is 100%, 5 is 125%.
static int scale_of(UINT dpi) { return max(4, min(8, (int)(dpi + 12) / 24)); }

/// The buttons at the right of the title bar, which Curlew draws: 1 is minimize, 2 maximize, 3 close.
static void tell_frame(void) {
    int now = 1 | hot << 1 | (held && held == hot) << 3 | !!IsZoomed(window) << 4 | (GetActiveWindow() == window) << 5;
    if (now == told) return;
    told = now;
    tell(FRAME, (int32_t[]){hot, now >> 3 & 1, now >> 4 & 1, now >> 5 & 1}, 4, NULL, 0);
}

static int edge(UINT dpi) { return GetSystemMetricsForDpi(SM_CYSIZEFRAME, dpi) + GetSystemMetricsForDpi(SM_CXPADDEDBORDER, dpi); }

/// The system's frame without its title bar; ours has the tabs in it.
static void frame(RECT *r) {
    int top = r->top;
    DefWindowProcW(window, WM_NCCALCSIZE, FALSE, (LPARAM)r);
    r->top = top;
    if (!IsZoomed(window)) return;
    // A maximized window reaches over the screen's edges
    r->top += edge(GetDpiForWindow(window));
    MONITORINFO m = {.cbSize = sizeof m};
    if (!GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &m)) return;
    // A taskbar that hides itself needs a line to be found again
    for (UINT side = ABE_LEFT; side <= ABE_BOTTOM; side++) {
        APPBARDATA bar = {.cbSize = sizeof bar, .uEdge = side, .rc = m.rcMonitor};
        if (!SHAppBarMessage(ABM_GETAUTOHIDEBAREX, &bar)) continue;
        if (side == ABE_LEFT) r->left += 2;
        if (side == ABE_TOP) r->top += 2;
        if (side == ABE_RIGHT) r->right -= 2;
        if (side == ABE_BOTTOM) r->bottom -= 2;
    }
}

/// What is at a place of the screen. Windows moves the window, snaps it and shows its layouts by this answer.
static LRESULT place(LPARAM l) {
    LRESULT at = DefWindowProcW(window, WM_NCHITTEST, 0, l);
    if (at != HTCLIENT) return at;
    POINT p = {GET_X_LPARAM(l), GET_Y_LPARAM(l)};
    RECT r;
    ScreenToClient(window, &p);
    GetClientRect(window, &r);
    int bar = parts[4], button = bar * 46 / 36;
    if (p.y >= bar) return HTCLIENT;
    if (!IsZoomed(window) && p.y < edge(GetDpiForWindow(window)) - 2) return HTTOP;
    if (p.x >= r.right - 3 * button) return p.x >= r.right - button ? HTCLOSE : p.x >= r.right - 2 * button ? HTMAXBUTTON : HTMINBUTTON;
    return (p.x >= parts[0] && p.x < parts[1]) || (p.x >= parts[2] && p.x < parts[3]) ? HTCLIENT : HTCAPTION;
}

static int button_of(WPARAM at) { return at == HTMINBUTTON ? 1 : at == HTMAXBUTTON ? 2 : at == HTCLOSE ? 3 : 0; }

static void tell_size(void) {
    RECT r;
    if (IsIconic(window) || !GetClientRect(window, &r) || r.right <= 0 || r.bottom <= 0) return;
    ResetEvent(drawn);
    tell(SIZE_IS, (int32_t[]){r.right, r.bottom, scale_of(GetDpiForWindow(window))}, 3, NULL, 0);
    // Without this wait the new edge shows nothing for a moment. A picture that takes too long comes later
    ULONGLONG limit = GetTickCount64() + 40;
    while (!cloaked && !over && (picture_w < r.right || picture_w > r.right + 2 || picture_h < r.bottom || picture_h > r.bottom + 2)) {
        ULONGLONG now = GetTickCount64();
        if (now >= limit || WaitForSingleObject(drawn, (DWORD)(limit - now)) != WAIT_OBJECT_0) break;
    }
}

// ---------------------------------------------------------------- the keyboard

static int named(WPARAM vk) {
    switch (vk) {
        case VK_RETURN: return ENTER;
        case VK_TAB: return TAB;
        case VK_ESCAPE: return ESCAPE;
        case VK_BACK: return BACK;
        case VK_DELETE: return DEL;
        case VK_LEFT: return LEFT;
        case VK_RIGHT: return RIGHT;
        case VK_UP: return UP;
        case VK_DOWN: return DOWN;
        case VK_HOME: return HOME;
        case VK_END: return END_KEY;
        case VK_PRIOR: return PAGE_UP;
        case VK_NEXT: return PAGE_DOWN;
        default: return vk >= VK_F1 && vk <= VK_F12 ? FUNCTION + 1 + (int)(vk - VK_F1) : TEXT;
    }
}

/// A key that isn't simply typed. Typed text comes as WM_CHAR, after dead keys and input methods.
static void pressed(WPARAM vk, LPARAM about) {
    int with = mods(), code = named(vk);
    if (code != TEXT) return key(code, with, L"", 0);
    BOOL ctrl = with & CTRL, alt = with & ALT;
    // Both together are AltGr, which types
    if (ctrl == alt || vk == VK_PROCESSKEY || vk == VK_PACKET) return;
    // Alt and the number pad make a character by its number
    if (alt && vk >= VK_NUMPAD0 && vk <= VK_NUMPAD9) return;
    WCHAR text[4];
    int n = 1;
    // These are the Latin letters on every keyboard layout
    if (vk >= 'A' && vk <= 'Z') text[0] = (WCHAR)(with & SHIFT ? vk : vk + 32);
    else {
        BYTE state[256] = {0};
        if (with & SHIFT) state[VK_SHIFT] = 0x80;
        n = ToUnicodeEx((UINT)vk, (about >> 16) & 0xff, state, text, 4, 4, GetKeyboardLayout(0));  // 4: change nothing
    }
    if (n > 0 && text[0] >= 32) key(TEXT, with, text, n);
}

static void typed(WCHAR c) {
    int with = mods();
    if (c < 32 || c == 127 || !(with & CTRL) != !(with & ALT)) return;
    if (IS_HIGH_SURROGATE(c)) half = c;
    else if (IS_LOW_SURROGATE(c)) {
        if (half) key(TEXT, 0, (WCHAR[]){half, c}, 2);
        half = 0;
    } else key(TEXT, 0, &c, 1);
}

// ---------------------------------------------------------------- the clipboard, menus and files

static BOOL open_clipboard(void) {
    // Another program can have it open for a moment
    for (int i = 0; i < 10; i++) {
        if (OpenClipboard(window)) return TRUE;
        Sleep(5);
    }
    return FALSE;
}

static void copy(const WCHAR *text) {
    size_t n = 1;
    for (const WCHAR *p = text; *p; p++) n += *p == '\n' && (p == text || p[-1] != '\r') ? 2 : 1;
    HGLOBAL block = GlobalAlloc(GMEM_MOVEABLE, n * sizeof(WCHAR));
    if (!block) return;
    WCHAR *to = GlobalLock(block);
    for (const WCHAR *p = text; *p; p++) {
        if (*p == '\n' && (p == text || p[-1] != '\r')) *to++ = '\r';
        *to++ = *p;
    }
    *to = 0;
    GlobalUnlock(block);
    if (!open_clipboard()) {
        GlobalFree(block);
        return;
    }
    EmptyClipboard();
    if (!SetClipboardData(CF_UNICODETEXT, block)) GlobalFree(block);
    CloseClipboard();
}

static void paste(void) {
    if (!open_clipboard()) return;
    HANDLE block = GetClipboardData(CF_UNICODETEXT);
    const WCHAR *from = block ? GlobalLock(block) : NULL;
    if (from) {
        size_t most = GlobalSize(block) / sizeof *from, n = 0;
        WCHAR *text = malloc((most + 1) * sizeof *text);
        for (size_t i = 0; text && i < most && from[i]; i++) if (from[i] != '\r' || i + 1 >= most || from[i + 1] != '\n') text[n++] = from[i];
        if (text) tell_text(PASTED, NULL, 0, text, (int)n);
        free(text);
        GlobalUnlock(block);
    }
    CloseClipboard();
}

/// Rows of `title<tab>keys`; an empty one is a line. "Copy Request ▸ Address" is the row Address of the menu Copy Request.
static void menu(WCHAR *rows) {
    HMENU all = CreatePopupMenu(), inner = NULL;
    WCHAR *holder = NULL, *next;
    UINT id = 1;
    for (WCHAR *r = rows; r; r = next, id++) {
        next = wcschr(r, '\n');
        if (next) *next++ = 0;
        if (!*r) {
            AppendMenuW(all, MF_SEPARATOR, 0, NULL);
            continue;
        }
        HMENU into = all;
        WCHAR *deeper = wcsstr(r, L" \x25B8 ");
        if (deeper) {
            *deeper = 0;
            if (!holder || wcscmp(holder, r)) {
                inner = CreatePopupMenu();
                AppendMenuW(all, MF_POPUP, (UINT_PTR)inner, r);
                holder = r;
            }
            into = inner;
            r = deeper + 3;
        }
        // Windows writes Ctrl+S, and underlines what comes after a single &
        WCHAR label[256];
        size_t n = 0;
        BOOL keys = FALSE;
        for (const WCHAR *p = r; *p && n < 253; p++) {
            keys = keys || *p == '\t';
            if (*p == '&') label[n++] = '&';
            label[n++] = keys && *p == ' ' ? '+' : *p;
        }
        label[n] = 0;
        AppendMenuW(into, MF_STRING, id, label);
    }
    POINT p;
    GetCursorPos(&p);
    int chosen = TrackPopupMenu(all, TPM_RETURNCMD | TPM_RIGHTBUTTON, p.x, p.y, 0, window, NULL);
    DestroyMenu(all);
    if (chosen > 0) tell(PICKED, (int32_t[]){chosen - 1}, 1, NULL, 0);
}

static void ask_file(BOOL save, const WCHAR *name) {
    WCHAR path[4096];
    lstrcpynW(path, name, 4096);
    // A folder in the name of a collection isn't one on the disk
    for (WCHAR *p = path; *p; p++) if (wcschr(L"<>:\"/\\|?*", *p)) *p = '-';
    OPENFILENAMEW ask = {.lStructSize = sizeof ask, .hwndOwner = window, .lpstrFile = path, .nMaxFile = 4096, .lpstrDefExt = save ? L"json" : NULL,
        .lpstrFilter = L"JSON (*.json)\0*.json\0All files (*.*)\0*.*\0", .nFilterIndex = save ? 1 : 2,
        .Flags = OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_HIDEREADONLY | OFN_PATHMUSTEXIST | (save ? OFN_OVERWRITEPROMPT : OFN_FILEMUSTEXIST)};
    if (save ? GetSaveFileNameW(&ask) : GetOpenFileNameW(&ask)) tell_text(FILE_AT, (int32_t[]){save}, 1, path, -1);
}

// ---------------------------------------------------------------- the window

/// The title bar takes the colour of the window's top left corner, and light or dark with it. Windows 10 only does the second.
static void dress(uint32_t colour) {
    BOOL dark = ((colour >> 8) & 0xff) < 128;
    COLORREF bar = RGB((colour >> 16) & 0xff, (colour >> 8) & 0xff, colour & 0xff);
    DwmSetWindowAttribute(window, 20 /* DWMWA_USE_IMMERSIVE_DARK_MODE */, &dark, sizeof dark);
    DwmSetWindowAttribute(window, 35 /* DWMWA_CAPTION_COLOR */, &bar, sizeof bar);
}

/// Whether apps are dark or light in the settings of Windows.
static void tell_look(void) {
    DWORD light = 1, size = sizeof light;
    RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize", L"AppsUseLightTheme", RRF_RT_REG_DWORD, NULL, &light, &size);
    tell(LOOK, (int32_t[]){!light}, 1, NULL, 0);
}

static void cloak(BOOL on) {
    cloaked = on;
    DwmSetWindowAttribute(window, 13 /* DWMWA_CLOAK */, &on, sizeof on);
}

static LRESULT CALLBACK handle(HWND h, UINT what, WPARAM w, LPARAM l);

/// Width, height and the smallest of both, in points.
static void open_window(const int32_t *n) {
    HINSTANCE self = GetModuleHandleW(NULL);
    WNDCLASSEXW kind = {.cbSize = sizeof kind, .lpfnWndProc = handle, .hInstance = self, .lpszClassName = L"Curlew", .hCursor = LoadCursorW(NULL, IDC_ARROW),
        .hIcon = LoadImageW(self, MAKEINTRESOURCEW(1), IMAGE_ICON, 0, 0, LR_DEFAULTSIZE | LR_SHARED),
        .hIconSm = LoadImageW(self, MAKEINTRESOURCEW(1), IMAGE_ICON, GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_SHARED)};
    RegisterClassExW(&kind);
    cursor = kind.hCursor;
    UINT dpi = GetDpiForSystem();
    int k = scale_of(dpi);
    least_w = n[2];
    least_h = n[3];
    RECT r = {0, 0, n[0] * k / 4, n[1] * k / 4}, desk;
    AdjustWindowRectExForDpi(&r, WS_OVERLAPPEDWINDOW, FALSE, 0, dpi);
    r.top = 0;
    parts[4] = 9 * k;
    SystemParametersInfoW(SPI_GETWORKAREA, 0, &desk, 0);
    int wide = min(r.right - r.left, desk.right - desk.left), high = min(r.bottom - r.top, desk.bottom - desk.top);
    window = CreateWindowExW(WS_EX_ACCEPTFILES, L"Curlew", L"Curlew", WS_OVERLAPPEDWINDOW, desk.left + (desk.right - desk.left - wide) / 2,
        desk.top + (desk.bottom - desk.top - high) / 2, wide, high, NULL, NULL, self, NULL);
    if (!window) return;
    // It stays unseen until it has a picture
    cloak(TRUE);
    SetTimer(window, 1, 500, NULL);
    ShowWindow(window, SW_SHOWNORMAL);
    SetForegroundWindow(window);
}

static void obey(uint32_t kind, const Data *d) {
    WCHAR *text = kind == TITLE || kind == COPY || kind == MENU || kind == ASK_FILE ? wide(d->bytes, d->length) : NULL;
    int32_t first = 0;
    if (kind == TABS && d && d->length >= sizeof parts) memcpy(parts, d->bytes, sizeof parts);
    if (!text && d && d->length >= 4) memcpy(&first, d->bytes, 4);
    switch (kind) {
        case TITLE: if (text) SetWindowTextW(window, text); break;
        case COPY: if (text) copy(text); break;
        case PASTE: paste(); break;
        case CURSOR:
            cursor = LoadCursorW(NULL, first == 1 ? IDC_IBEAM : first == 2 ? IDC_HAND : first == 3 ? IDC_SIZEWE : first == 4 ? IDC_SIZENS : IDC_ARROW);
            if (inside) SetCursor(cursor);
            break;
        case MENU: if (text) menu(text); break;
        case ASK_FILE: if (text && *text) ask_file(*text == 's', text + 1); break;
        case DRESS:
            dress((uint32_t)first);
            if (cloaked) cloak(FALSE);
            break;
        case END:
            DestroyWindow(window);
            PostQuitMessage(0);
            break;
    }
    free(text);
}

static void mouse(uint32_t kind, int button, LPARAM at) { tell(kind, (int32_t[]){GET_X_LPARAM(at), GET_Y_LPARAM(at), button, mods()}, 4, NULL, 0); }

static LRESULT CALLBACK handle(HWND h, UINT what, WPARAM w, LPARAM l) {
    if (!window) window = h;
    switch (what) {
        case OBEY:
            obey((uint32_t)w, (const Data *)l);
            free((void *)l);
            return 0;
        case WM_TIMER:
            KillTimer(h, 1);
            if (cloaked) cloak(FALSE);
            return 0;
        case WM_SETTINGCHANGE:
            if (l && !lstrcmpW((const WCHAR *)l, L"ImmersiveColorSet")) tell_look();
            break;
        case WM_ERASEBKGND: return 1;
        case WM_PAINT: {
            PAINTSTRUCT p;
            BeginPaint(h, &p);
            EndPaint(h, &p);
            RECT r = p.rcPaint;
            if (r.right > r.left && r.bottom > r.top) tell(EXPOSE, (int32_t[]){r.left, r.top, r.right - r.left, r.bottom - r.top}, 4, NULL, 0);
            return 0;
        }
        case WM_NCCALCSIZE: frame(w ? &((NCCALCSIZE_PARAMS *)l)->rgrc[0] : (RECT *)l); return 0;
        case WM_NCHITTEST: return place(l);
        case WM_NCMOUSEMOVE:
            TrackMouseEvent(&(TRACKMOUSEEVENT){sizeof(TRACKMOUSEEVENT), TME_LEAVE | TME_NONCLIENT, h, 0});
            hot = button_of(w);
            tell_frame();
            // Otherwise Windows may draw a button of its own
            if (hot) return 0;
            break;
        case WM_NCMOUSELEAVE:
            hot = held = 0;
            tell_frame();
            break;
        case WM_NCLBUTTONDOWN: case WM_NCLBUTTONDBLCLK:
            held = button_of(w);
            if (!held) break;
            hot = held;
            tell_frame();
            return 0;
        case WM_NCLBUTTONUP: {
            int was = held;
            held = 0;
            tell_frame();
            if (!button_of(w)) break;
            if (was != button_of(w)) return 0;
            if (was == 1) ShowWindow(h, SW_MINIMIZE);
            if (was == 2) ShowWindow(h, IsZoomed(h) ? SW_RESTORE : SW_MAXIMIZE);
            if (was == 3) PostMessageW(h, WM_CLOSE, 0, 0);
            return 0;
        }
        case WM_ACTIVATE: {
            LRESULT done = DefWindowProcW(h, what, w, l);
            tell_frame();
            return done;
        }
        case WM_SIZE:
            if (w == SIZE_MINIMIZED) hot = held = 0;
            tell_frame();
            tell_size();
            return 0;
        case WM_GETMINMAXINFO: {
            UINT dpi = GetDpiForWindow(h);
            RECT r = {0, 0, least_w * scale_of(dpi) / 4, least_h * scale_of(dpi) / 4};
            AdjustWindowRectExForDpi(&r, WS_OVERLAPPEDWINDOW, FALSE, 0, dpi);
            r.top = 0;
            ((MINMAXINFO *)l)->ptMinTrackSize = (POINT){r.right - r.left, r.bottom - r.top};
            return 0;
        }
        case WM_DPICHANGED: {
            const RECT *r = (const RECT *)l;
            SetWindowPos(h, NULL, r->left, r->top, r->right - r->left, r->bottom - r->top, SWP_NOZORDER | SWP_NOACTIVATE);
            tell_size();
            return 0;
        }
        case WM_SETFOCUS: tell(FOCUS, NULL, 0, NULL, 0); return 0;
        case WM_CLOSE: tell(CLOSE, NULL, 0, NULL, 0); return 0;  // Curlew decides, because there may be unsaved changes
        case WM_SETCURSOR:
            if (LOWORD(l) != HTCLIENT) break;
            SetCursor(cursor);
            return TRUE;
        case WM_LBUTTONDOWN: case WM_MBUTTONDOWN: case WM_RBUTTONDOWN:
            SetCapture(h);
            mouse(PRESS, what == WM_LBUTTONDOWN ? 1 : what == WM_MBUTTONDOWN ? 2 : 3, l);
            return 0;
        case WM_LBUTTONUP: case WM_MBUTTONUP: case WM_RBUTTONUP:
            if (!(w & (MK_LBUTTON | MK_MBUTTON | MK_RBUTTON))) ReleaseCapture();
            mouse(RELEASE, 0, l);
            return 0;
        case WM_MOUSEMOVE:
            if (!inside) inside = TrackMouseEvent(&(TRACKMOUSEEVENT){sizeof(TRACKMOUSEEVENT), TME_LEAVE, h, 0});
            mouse(MOVE, 0, l);
            return 0;
        case WM_MOUSELEAVE:
            inside = FALSE;
            tell(LEAVE, NULL, 0, NULL, 0);
            return 0;
        case WM_MOUSEWHEEL: {
            UINT lines = 3;
            SystemParametersInfoW(SPI_GETWHEELSCROLLLINES, 0, &lines, 0);
            wheel -= GET_WHEEL_DELTA_WPARAM(w) * (int)min(lines, 10);  // More than that is "one screen at a time"
            int by = wheel / WHEEL_DELTA;
            POINT p = {GET_X_LPARAM(l), GET_Y_LPARAM(l)};
            ScreenToClient(h, &p);
            wheel -= by * WHEEL_DELTA;
            if (by) tell(WHEEL, (int32_t[]){p.x, p.y, by}, 3, NULL, 0);
            return 0;
        }
        case WM_DROPFILES: {
            WCHAR path[4096];
            UINT count = DragQueryFileW((HDROP)w, 0xffffffff, NULL, 0);
            for (UINT i = 0; i < count; i++) if (DragQueryFileW((HDROP)w, i, path, 4096)) tell_text(FILE_AT, (int32_t[]){0}, 1, path, -1);
            DragFinish((HDROP)w);
            return 0;
        }
        case WM_KEYDOWN: pressed(w, l); return 0;
        case WM_CHAR: typed((WCHAR)w); return 0;
        case WM_SYSKEYDOWN:
            if (w == VK_F4 || w == VK_SPACE) break;  // Close, and the window's own menu
            pressed(w, l);
            return 0;
        case WM_SYSCHAR: if (w == ' ') break; return 0;  // Otherwise Windows beeps, looking for a menu
        case WM_SYSCOMMAND: if ((w & 0xfff0) == SC_KEYMENU && l != ' ') return 0; break;
    }
    return DefWindowProcW(h, what, w, l);
}

// ---------------------------------------------------------------- what Curlew calls

/// Gets ready, on the main thread. Curlew talks from another one while `curlew_win_run` is busy here.
int32_t curlew_win_start(void) {
    MSG m;
    main_thread = GetCurrentThreadId();
    PeekMessageW(&m, NULL, WM_USER, WM_USER, PM_NOREMOVE);  // Makes the queue that others post to
    InitializeCriticalSection(&lock);
    said = CreateEventW(NULL, FALSE, FALSE, NULL);
    drawn = CreateEventW(NULL, FALSE, FALSE, NULL);
    opened = CreateEventW(NULL, FALSE, FALSE, NULL);
    if (!said || !drawn || !opened) return -1;
    tell(HELLO, (int32_t[]){scale_of(GetDpiForSystem())}, 1, NULL, 0);
    tell_look();
    return 0;
}

/// Runs the window until Curlew stops it.
void curlew_win_run(void) {
    MSG m;
    while (GetMessageW(&m, NULL, 0, 0) > 0) {
        if (!m.hwnd && m.message == OBEY) {  // To the thread, from when there was no window
            if (m.wParam == OPEN) {
                open_window((const int32_t *)((const Data *)m.lParam)->bytes);
                free((void *)m.lParam);
                SetEvent(opened);
            } else if (m.wParam == END) break;
            continue;
        }
        TranslateMessage(&m);
        DispatchMessageW(&m);
    }
}

/// Sleeps until there is something to take. 0 at the end.
int32_t curlew_win_wait(void) {
    WaitForSingleObject(said, INFINITE);
    return !over;
}

/// Moves up to `n` bytes of what the window said, and says how many.
int32_t curlew_win_take(uint8_t *to, size_t n) {
    EnterCriticalSection(&lock);
    if (n > queued) n = queued;
    if (n) memcpy(to, queue, n);
    queued -= n;
    if (queued) memmove(queue, queue + n, queued);
    LeaveCriticalSection(&lock);
    return (int32_t)n;
}

static BOOL post(uint32_t kind, const uint8_t *bytes, uint32_t length) {
    Data *d = malloc(sizeof *d + length);
    if (!d) return FALSE;
    d->length = length;
    if (length) memcpy(d->bytes, bytes, length);
    if (window ? PostMessageW(window, OBEY, kind, (LPARAM)d) : PostThreadMessageW(main_thread, OBEY, kind, (LPARAM)d)) return TRUE;
    free(d);
    return FALSE;
}

/// Whole messages for the window.
void curlew_win_tell(const uint8_t *bytes, size_t n) {
    while (n >= 8) {
        uint32_t head[2];
        memcpy(head, bytes, 8);
        if (head[1] > n - 8 || (head[0] == OPEN && head[1] < 16)) return;
        // The first picture comes right after the window, and needs it
        if (post(head[0], bytes + 8, head[1]) && head[0] == OPEN) WaitForSingleObject(opened, INFINITE);
        bytes += 8 + head[1];
        n -= 8 + head[1];
    }
}

/// Shows a part of the picture. `rows` are the whole rows it's in, `wide` pixels each: blue, green, red and an unused byte.
/// Windows keeps what is on the screen, so there is no second copy here.
void curlew_win_draw(const uint8_t *rows, size_t n, int32_t wide, int32_t high, int32_t x, int32_t y, int32_t w, int32_t h) {
    static uint32_t colour = 0xffffffff;
    if (!window || wide <= 0 || w <= 0 || h <= 0 || x < 0 || x + w > wide || n < (size_t)wide * h * 4) return;
    BITMAPINFO about = {.bmiHeader = {.biSize = sizeof(BITMAPINFOHEADER), .biWidth = wide, .biHeight = -h, .biPlanes = 1, .biBitCount = 32, .biCompression = BI_RGB}};
    HDC to = GetDC(window);
    SetDIBitsToDevice(to, x, y, (DWORD)w, (DWORD)h, x, 0, 0, (UINT)h, rows, &about, DIB_RGB_COLORS);
    GdiFlush();
    ReleaseDC(window, to);
    if (y == 0 && x == 0) {
        uint32_t corner;
        memcpy(&corner, rows, 4);
        corner &= 0xffffff;
        if (corner != colour) {
            colour = corner;
            post(DRESS, (const uint8_t *)&corner, 4);
        }
    }
    picture_w = wide;
    picture_h = high;
    SetEvent(drawn);
}

/// The end; the second time nothing happens.
void curlew_win_stop(void) {
    if (InterlockedExchange(&over, 1)) return;
    SetEvent(said);
    SetEvent(drawn);
    post(END, NULL, 0);
}

/// Starts the program at our place, which an update may have changed. Windows still knows us by the name we started with.
void curlew_win_again(void) {
    static WCHAR path[32768], line[] = L"curlew window";
    DWORD n = GetModuleFileNameW(NULL, path, 32768);
    if (!n || n == 32768) return;
    STARTUPINFOW how = {.cb = sizeof how};
    PROCESS_INFORMATION it;
    AllowSetForegroundWindow(ASFW_ANY);
    if (!CreateProcessW(path, line, NULL, NULL, FALSE, DETACHED_PROCESS, NULL, NULL, &how, &it)) return;
    CloseHandle(it.hThread);
    CloseHandle(it.hProcess);
}

/// Whether Explorer started us, rather than a terminal or another program that reads what we say.
/// The console that Windows made for us goes away.
int32_t curlew_win_from_explorer(void) {
    DWORD all[2];
    DWORD kind = GetFileType(GetStdHandle(STD_OUTPUT_HANDLE));
    if (GetConsoleProcessList(all, 2) > 1 || kind == FILE_TYPE_PIPE || kind == FILE_TYPE_DISK) return 0;
    FreeConsole();
    return 1;
}

// ---------------------------------------------------------------- news about files

static VOID CALLBACK changed(PVOID handle, BOOLEAN timeout) {
    (void)timeout;
    FindNextChangeNotification((HANDLE)handle);
    tell(FILES, NULL, 0, NULL, 0);
}

/// Hears about changes in a folder and everything inside. Asking twice changes nothing.
void curlew_win_watch(const char *path) {
    static WCHAR *known[8];
    WCHAR *folder = wide((const uint8_t *)path, (uint32_t)strlen(path));
    if (!folder) return;
    size_t i = 0;
    for (; i < 8 && known[i]; i++) {
        size_t n = wcslen(known[i]);
        if (!wcsncmp(known[i], folder, n) && (!folder[n] || folder[n] == '\\' || folder[n] == '/')) break;
    }
    if (i < 8 && !known[i]) {
        HANDLE h = FindFirstChangeNotificationW(folder, TRUE, FILE_NOTIFY_CHANGE_FILE_NAME | FILE_NOTIFY_CHANGE_DIR_NAME | FILE_NOTIFY_CHANGE_LAST_WRITE), wait;
        if (h != INVALID_HANDLE_VALUE) {
            if (RegisterWaitForSingleObject(&wait, h, changed, h, INFINITE, WT_EXECUTEDEFAULT)) {
                known[i] = folder;
                return;
            }
            FindCloseChangeNotification(h);
        }
    }
    free(folder);
}
