@echo off
chcp 65001 >nul
title AI Stems Separator - primera preparacion
echo.
echo   AI Stems Separator
echo   Primera vez: se descarga lo necesario para usar tu placa de video.
echo   Son unos 3 GB. Podes seguir usando la compu; no cierres esta ventana.
echo.
set "UV=%~dp0uv.exe"
set "UV_CACHE_DIR=%AISTEMS_DATOS%\cache"
set "UV_PYTHON_INSTALL_DIR=%AISTEMS_DATOS%\python"
set "UV_PYTHON_PREFERENCE=only-managed"
set "UV_LINK_MODE=copy"
set "UV_HTTP_TIMEOUT=300"
set "ENTORNO=%AISTEMS_DATOS%\env"

echo [1/3] Python
"%UV%" venv --python 3.12 --allow-existing "%ENTORNO%" || goto error
echo [2/3] PyTorch, la parte mas pesada
"%UV%" pip install --python "%ENTORNO%\Scripts\python.exe" torch --index-url https://download.pytorch.org/whl/cu128 || goto error
echo [3/3] Bibliotecas de audio
"%UV%" pip install --python "%ENTORNO%\Scripts\python.exe" -r "%~dp0requisitos.txt" || goto error
"%ENTORNO%\Scripts\python.exe" -c "import torch, librosa, soundfile; print('Placa:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'no se detecto una NVIDIA, va a usar el procesador')" || goto error
echo listo> "%ENTORNO%\listo-1.txt"
rd /s /q "%UV_CACHE_DIR%" 2>nul
exit /b 0

:error
echo.
echo No se pudo completar. Saca una captura de esta ventana antes de cerrarla.
pause
exit /b 1
