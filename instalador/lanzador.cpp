// Lanzador de Windows: prepara el entorno la primera vez y enciende el motor sin ventana negra.
//   (sin argumentos)  abre la aplicación
//   --motor           enciende solo el motor; lo usa el plugin
#include <windows.h>
#include <shlobj.h>
#include <string>

static const wchar_t* TITULO = L"AI Stem Separator";

static bool existe (const std::wstring& r)  { return GetFileAttributesW (r.c_str()) != INVALID_FILE_ATTRIBUTES; }

static bool ejecutar (std::wstring orden, const std::wstring& carpeta, DWORD opciones, bool esperar, DWORD& codigo)
{
    STARTUPINFOW s {}; s.cb = sizeof (s);
    PROCESS_INFORMATION p {};
    if (! CreateProcessW (nullptr, orden.data(), nullptr, nullptr, FALSE, opciones, nullptr, carpeta.c_str(), &s, &p))
        return false;
    codigo = 0;
    if (esperar)
    {
        WaitForSingleObject (p.hProcess, INFINITE);
        GetExitCodeProcess (p.hProcess, &codigo);
    }
    CloseHandle (p.hThread);
    CloseHandle (p.hProcess);
    return true;
}

int WINAPI wWinMain (HINSTANCE, HINSTANCE, PWSTR argumentos, int)
{
    const bool soloMotor = wcsstr (argumentos, L"--motor") != nullptr;

    wchar_t ruta[MAX_PATH] {};
    GetModuleFileNameW (nullptr, ruta, MAX_PATH);
    std::wstring programa (ruta);
    programa.resize (programa.find_last_of (L'\\'));

    PWSTR local = nullptr;
    if (FAILED (SHGetKnownFolderPath (FOLDERID_LocalAppData, KF_FLAG_CREATE, nullptr, &local)))
        return 1;
    const std::wstring datos = std::wstring (local) + L"\\AIStemSeparator";
    // Hasta la primera versión la carpeta se llamaba en plural. Se conservan los modelos y lo ya descargado;
    // sin la marca, la preparación solo rehace los enlaces de Python a la carpeta nueva.
    const std::wstring anterior = std::wstring (local) + L"\\AIStemsSeparator";
    if (! existe (datos) && existe (anterior) && MoveFileW (anterior.c_str(), datos.c_str()))
        DeleteFileW ((datos + L"\\env\\listo-1.txt").c_str());
    CoTaskMemFree (local);
    CreateDirectoryW (datos.c_str(), nullptr);
    SetEnvironmentVariableW (L"AISTEMS_DATOS", datos.c_str());

    // Una sola preparación a la vez, aunque se abran la aplicación y el plugin juntos
    HANDLE turno = CreateMutexW (nullptr, FALSE, L"AIStemSeparator-preparacion");
    WaitForSingleObject (turno, INFINITE);
    const std::wstring marca = datos + L"\\env\\listo-1.txt";
    DWORD codigo = 0;
    if (! existe (marca))
    {
        const bool abrio = ejecutar (L"cmd.exe /d /c \"\"" + programa + L"\\preparar.cmd\"\"", datos, CREATE_NEW_CONSOLE, true, codigo);
        if (! abrio || ! existe (marca))
        {
            ReleaseMutex (turno);
            MessageBoxW (nullptr, L"No se terminó de preparar la aplicación.\n\nRevisá la conexión a internet y volvé a abrirla: sigue desde donde quedó.",
                         TITULO, MB_ICONWARNING | MB_OK);
            return 1;
        }
    }
    ReleaseMutex (turno);

    std::wstring orden = L"\"" + datos + L"\\env\\Scripts\\python.exe\" \"" + programa + L"\\motor\\separador.py\"";
    if (soloMotor)
        orden += L" --sin-ventana";
    if (! ejecutar (orden, datos, CREATE_NO_WINDOW, false, codigo))
    {
        DeleteFileW (marca.c_str());
        MessageBoxW (nullptr, L"No se pudo abrir el motor. Volvé a abrir la aplicación para prepararla de nuevo.", TITULO, MB_ICONERROR | MB_OK);
        return 1;
    }
    return 0;
}
