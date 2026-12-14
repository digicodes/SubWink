// SPDX-License-Identifier: GPL-3.0-only
// SubWink desktop launcher, DigiCodes, 2026-12-14.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
DWORD _tls_index; /* Required symbol for the MinGW target without CRT startup. */
static WCHAR home[32768], shell[32768], python[32768];
static BOOL tr;
static void fail(LPCWSTR turkish, LPCWSTR english) {
    MessageBoxW(NULL,tr?turkish:english,L"SubWink",MB_OK|MB_ICONERROR);
    ExitProcess(1);
}
static BOOL exists(LPCWSTR p) {
    DWORD attrs=GetFileAttributesW(p);
    return attrs!=INVALID_FILE_ATTRIBUTES && !(attrs&FILE_ATTRIBUTE_DIRECTORY);
}
static DWORD run(LPCWSTR program, LPWSTR cmd, DWORD flags) {
    static STARTUPINFOW start;
    static PROCESS_INFORMATION pi;
    DWORD code=1;
    start.cb=sizeof(start);
    if(!CreateProcessW(program,cmd,NULL,NULL,FALSE,flags,NULL,home,&start,&pi)) return 1;
    CloseHandle(pi.hThread);
    if(WaitForSingleObject(pi.hProcess,INFINITE)==WAIT_OBJECT_0)
        GetExitCodeProcess(pi.hProcess,&code);
    CloseHandle(pi.hProcess);
    return code;
}
void WinMainCRTStartup(void) {
    tr=PRIMARYLANGID(GetUserDefaultUILanguage())==LANG_TURKISH;
    DWORD n=GetModuleFileNameW(NULL,home,32768);
    if(!n || n>32000) ExitProcess(1);
    while(n && home[n-1]!=L'\\') --n;
    home[n]=0;
    if(!n || !SetCurrentDirectoryW(home) || !exists(L"app\\main.py") || !exists(L"Start.bat"))
        fail(L"ZIP dosyasının tamamını yerel bir klasöre çıkarın.",L"Extract the entire ZIP to a local folder.");
    lstrcpyW(python,home);
    lstrcatW(python,L"app\\.venv\\Scripts\\python.exe");
    if(!exists(python) || !exists(L"app\\.venv\\.subwink-ready")) {
        if(MessageBoxW(NULL,tr?
          L"İlk kurulum için internet gerekir. Gerekirse Python 3.12 ve uygulama bileşenleri yüklenir. Kurulum penceresini açık bırakın. Devam edilsin mi?":
          L"First setup needs internet. Python 3.12 will be installed if needed, along with app dependencies. Keep the setup window open. Continue?",
          L"SubWink  |  Setup",MB_OKCANCEL|MB_ICONINFORMATION)!=IDOK) ExitProcess(0);
        HANDLE setup=CreateMutexW(NULL,TRUE,L"Local\\DigiCodes.SubWink.Setup");
        if(!setup || GetLastError()==ERROR_ALREADY_EXISTS)
            fail(L"Kurulum zaten çalışıyor veya başlatılamadı.",L"Setup is already running or unavailable.");
        UINT len=GetSystemDirectoryW(shell,32768);
        if(!len || len>32000) ExitProcess(1);
        lstrcatW(shell,L"\\cmd.exe");
        static WCHAR install[]=L"cmd.exe /d /c .\\Start.bat --setup-only";
        DWORD status=run(shell,install,CREATE_NEW_CONSOLE);
        ReleaseMutex(setup);
        CloseHandle(setup);
        if(status || !exists(python) || !exists(L"app\\.venv\\.subwink-ready"))
            fail(L"Kurulum tamamlanmadı. Ayrıntılar için Start.bat dosyasını çalıştırın.",L"Setup did not finish. Run Start.bat for diagnostics.");
    }
    static WCHAR command[]=L"python.exe -E -s app\\main.py";
    if(run(python,command,CREATE_NO_WINDOW))
        fail(L"SubWink açılamadı veya beklenmedik şekilde kapandı. Ayrıntılar için Start.bat dosyasını çalıştırın.",L"SubWink could not start or exited unexpectedly. Run Start.bat for diagnostics.");
    ExitProcess(0);
}
