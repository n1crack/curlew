// curlew-window.exe: opens the window from the Start menu, where curlew.exe itself would bring a console along.
#define UNICODE
#include <windows.h>

void start(void) {
    static WCHAR path[32768], line[] = L"curlew window";
    DWORD n = GetModuleFileNameW(NULL, path, 32700);
    while (n && path[n - 1] != '\\') n--;
    lstrcpyW(path + n, L"curlew.exe");
    STARTUPINFOW how = {.cb = sizeof how};
    PROCESS_INFORMATION it;
    AllowSetForegroundWindow(ASFW_ANY);
    if (!CreateProcessW(path, line, NULL, NULL, FALSE, DETACHED_PROCESS, NULL, NULL, &how, &it)) {
        MessageBoxW(NULL, L"curlew.exe has to be in the same folder.", L"Curlew", MB_ICONERROR);
        ExitProcess(1);
    }
    ExitProcess(0);
}
