; Uso: makensis -DVERSION=1.0.0 -DARMADO=<carpeta con los archivos> -DSALIDA=<instalador.exe> instalador.nsi
Unicode true
!include MUI2.nsh
!include x64.nsh
!define NOMBRE "AI Stem Separator"
!define REG_DESINSTALAR "Software\Microsoft\Windows\CurrentVersion\Uninstall\AIStemSeparator"

Name "${NOMBRE}"
OutFile "${SALIDA}"
InstallDir "$PROGRAMFILES64\${NOMBRE}"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
BrandingText "${NOMBRE} ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=0 "ProductName" "${NOMBRE}"
VIAddVersionKey /LANG=0 "FileDescription" "Instalador de ${NOMBRE}"
VIAddVersionKey /LANG=0 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=0 "LegalCopyright" ""

!define MUI_ICON "icono.ico"
!define MUI_UNICON "icono.ico"
!define MUI_ABORTWARNING
!define MUI_COMPONENTSPAGE_SMALLDESC
!define MUI_WELCOMEPAGE_TEXT "Este asistente instala la aplicación y el plugin VST3.$\r$\n$\r$\nLa primera vez que abras la aplicación se descargan unos 3 GB (Python y PyTorch), y después los modelos a medida que los uses.$\r$\n$\r$\nCerrá tu DAW antes de seguir."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Abrir ${NOMBRE} y preparar el motor"
!define MUI_FINISHPAGE_RUN_FUNCTION abrir
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Spanish"

; A través del Explorador, para que no quede abierta como administrador (así no se podría arrastrar archivos)
Function abrir
  Exec '"$WINDIR\explorer.exe" "$INSTDIR\${NOMBRE}.exe"'
FunctionEnd

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Hace falta Windows de 64 bits." /SD IDOK
    Abort
  ${EndIf}
  SetRegView 64
FunctionEnd
Function un.onInit
  SetRegView 64
FunctionEnd

Section "Aplicación (necesaria)" sec_app
  SectionIn RO
  SetShellVarContext all
  ; El motor queda encendido un rato en segundo plano: si no se apaga, seguiría andando la versión anterior
  DetailPrint "Cerrando el motor si está encendido"
  ; Sysnative: el instalador es de 32 bits, y el PowerShell de 32 no ve la ruta de los programas de 64
  nsExec::Exec `"$WINDIR\Sysnative\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "Get-Process python -ErrorAction SilentlyContinue | Where-Object { $$_.Path -like '*\AIStemSeparator\*' -or $$_.Path -like '*\AIStemsSeparator\*' } | Stop-Process -Force"`
  Pop $0
  ; Quita la versión que se llamaba en plural. Los modelos y los stems no se tocan
  !define VIEJO "AI Stems Separator"
  ReadRegStr $0 HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\AIStemsSeparator" "UninstallString"
  ${If} $0 != ""
    Delete "$SMPROGRAMS\${VIEJO}.lnk"
    Delete "$DESKTOP\${VIEJO}.lnk"
    RMDir /r "$COMMONFILES64\VST3\${VIEJO}.vst3"
    RMDir /r "$PROGRAMFILES64\${VIEJO}\motor"
    Delete "$PROGRAMFILES64\${VIEJO}\*.*"
    RMDir "$PROGRAMFILES64\${VIEJO}"
    DeleteRegKey HKLM "Software\AIStemsSeparator"
    DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\AIStemsSeparator"
  ${EndIf}
  SetOutPath "$INSTDIR"
  File "${ARMADO}\${NOMBRE}.exe"
  File "${ARMADO}\uv.exe"
  File "${ARMADO}\preparar.cmd"
  File "${ARMADO}\requisitos.txt"
  File "${ARMADO}\LICENSE"
  SetOutPath "$INSTDIR\motor"
  File "${ARMADO}\motor\*.*"
  SetOutPath "$INSTDIR"
  CreateShortcut "$SMPROGRAMS\${NOMBRE}.lnk" "$INSTDIR\${NOMBRE}.exe"
  WriteRegStr HKLM "Software\AIStemSeparator" "Lanzador" "$INSTDIR\${NOMBRE}.exe"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKLM "${REG_DESINSTALAR}" "DisplayName" "${NOMBRE}"
  WriteRegStr HKLM "${REG_DESINSTALAR}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKLM "${REG_DESINSTALAR}" "DisplayIcon" "$INSTDIR\${NOMBRE}.exe"
  WriteRegStr HKLM "${REG_DESINSTALAR}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegDWORD HKLM "${REG_DESINSTALAR}" "NoModify" 1
  WriteRegDWORD HKLM "${REG_DESINSTALAR}" "NoRepair" 1
SectionEnd

Section "Plugin VST3" sec_vst
  SetOutPath "$COMMONFILES64\VST3\${NOMBRE}.vst3\Contents\x86_64-win"
  File "${ARMADO}\${NOMBRE}.vst3\Contents\x86_64-win\${NOMBRE}.vst3"
SectionEnd

Section "Acceso directo en el escritorio" sec_escritorio
  SetShellVarContext all
  SetOutPath "$INSTDIR"
  CreateShortcut "$DESKTOP\${NOMBRE}.lnk" "$INSTDIR\${NOMBRE}.exe"
SectionEnd

LangString d_app ${LANG_SPANISH} "La aplicación y el motor que separa con la placa de video."
LangString d_vst ${LANG_SPANISH} "Para usarlo dentro del DAW. Necesita la aplicación."
LangString d_esc ${LANG_SPANISH} "Un acceso directo en el escritorio."
!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${sec_app} $(d_app)
  !insertmacro MUI_DESCRIPTION_TEXT ${sec_vst} $(d_vst)
  !insertmacro MUI_DESCRIPTION_TEXT ${sec_escritorio} $(d_esc)
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  SetShellVarContext all
  Delete "$SMPROGRAMS\${NOMBRE}.lnk"
  Delete "$DESKTOP\${NOMBRE}.lnk"
  RMDir /r "$COMMONFILES64\VST3\${NOMBRE}.vst3"
  RMDir /r "$INSTDIR\motor"
  Delete "$INSTDIR\${NOMBRE}.exe"
  Delete "$INSTDIR\uv.exe"
  Delete "$INSTDIR\preparar.cmd"
  Delete "$INSTDIR\requisitos.txt"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKLM "Software\AIStemSeparator"
  DeleteRegKey HKLM "${REG_DESINSTALAR}"
  SetShellVarContext current
  MessageBox MB_YESNO|MB_ICONQUESTION "¿Borrar también los modelos y el motor descargados (varios GB)?$\r$\n$\r$\nTus stems en la carpeta Música no se tocan." /SD IDNO IDNO fin
    RMDir /r "$LOCALAPPDATA\AIStemSeparator"
  fin:
SectionEnd
