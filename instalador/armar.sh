#!/bin/sh
# Arma el instalador en Linux con mingw-w64 y NSIS.
# Uso: armar.sh <carpeta de compilación del plugin> <uv.exe> <versión> <salida>
set -e
AQUI=$(cd "$(dirname "$0")" && pwd); PLUGIN=$1; UV=$2; VERSION=$3; SALIDA=$4
A=$(mktemp -d); N="AI Stem Separator"
cd "$AQUI"
x86_64-w64-mingw32-windres lanzador.rc "$A/lanzador.o"
x86_64-w64-mingw32-g++-posix -O2 -std=c++17 -municode -mwindows -static -s lanzador.cpp "$A/lanzador.o" -o "$A/$N.exe" -lole32 -lshell32 -luuid
mkdir "$A/motor"; cp ../motor/motor.py ../motor/separador.py ../motor/cine.py ../motor/interfaz.html "$A/motor/"
echo "$VERSION ($(git -C .. rev-parse --short HEAD 2>/dev/null || echo local))" > "$A/motor/version.txt"
cp "$UV" "$A/uv.exe"; cp preparar.cmd requisitos.txt ../LICENSE "$A/"
cp -r "$PLUGIN/AIStemSeparator_artefacts/Release/VST3/$N.vst3" "$A/"
x86_64-w64-mingw32-strip "$A/$N.vst3/Contents/x86_64-win/$N.vst3"
makensis -V2 "-DVERSION=$VERSION" "-DARMADO=$A" "-DSALIDA=$SALIDA" instalador.nsi
rm -rf "$A"
