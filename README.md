# AI Stems Separator

Separa canciones en stems con modelos abiertos, en tu propia placa NVIDIA. Aplicación para Windows y plugin VST3.

## Instalar

1. Bajá `AI_Stems_Separator_Instalador.exe` y ejecutalo con el DAW cerrado.
2. Abrí **AI Stems Separator**. La primera vez descarga unos 3 GB (Python y PyTorch). Los modelos se bajan a medida que los usás.

Hace falta Windows de 64 bits. Sin placa NVIDIA funciona con el procesador, pero puede tardar horas.

## Plugin VST3

Ponelo como efecto en una pista. No cambia el sonido.

1. Si dice "Motor apagado", tocá **Encender motor**.
2. Arrastrá un audio, elegí un archivo o tocá **Grabar pista** y dale play en el DAW.
3. Elegí los stems y tocá **Separar**.
4. Arrastrá cada resultado a una pista del DAW.

El plugin usa el motor de la aplicación, así que necesita que esté instalada.

## Calidad

| Modo | Qué hace |
|---|---|
| Rápida | Menos superposición, segundas voces por resta y una sola pasada para los instrumentos finos |
| Normal | Recomendada |
| Máxima | Dos pasadas promediadas. Mucho más lenta y la mejora es chica |

## Dónde queda cada cosa

- Stems: `Música\AI Stems Separator`
- Modelos, motor y registro de errores: `%LOCALAPPDATA%\AIStemsSeparator`

## Carpetas del proyecto

- `motor/`: separación, servidor local e interfaz
- `plugin/`: plugin VST3 (JUCE 7.0.12)
- `instalador/`: lanzador, preparación e instalador (NSIS)

Para compilar en Linux, seguí los pasos de `.github/workflows/instalador.yml`.

## Componentes de terceros

El código de los modelos es de [Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training). Los modelos se descargan de sus autores y cada uno tiene su licencia. El de karaoke, de gilliaan, es CC BY-NC-SA 4.0: **no permite uso comercial**.

El plugin usa [JUCE](https://juce.com), con licencia GPLv3 o comercial.

Guitarra líder y rítmica se separan en [MVSEP](https://mvsep.com) con tu propia clave. Esa pista sale de tu computadora.
