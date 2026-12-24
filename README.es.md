# AI Stems Separator

[English](README.md)

Separa canciones en stems en tu propia placa NVIDIA. Aplicación gratuita y de código abierto para Windows, con plugin VST3.

## Instalar

1. Bajá `AI_Stems_Separator_Instalador.exe` de [Releases](https://github.com/ariasjuanmk/AIStemsSeparator/releases) y ejecutalo con el DAW cerrado.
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

## Modelos que usa

La app no incluye los modelos: los descarga de donde los publicaron sus autores. Son de descarga libre, pero **no todos son de código abierto**. Cada uno tiene sus propias condiciones, que la licencia de este proyecto no cambia.

| Modelo | Para qué se usa | Autoría | Licencia de los pesos |
|---|---|---|---|
| [BS-RoFormer SW](https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed) | Voz, batería, bajo, guitarras, piano, otros y segundas voces | Autor original sin identificar; versión publicada por enerjazzer | Desconocida, según su página |
| [Mel-Band RoFormer Karaoke v1](https://huggingface.co/gilliaan/Stem-Separation-Models) | Voz principal | gilliaan | CC BY-NC-SA 4.0: **sin uso comercial** |
| [MVSep Mega 53 Stems](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21) | Instrumentos específicos y detección automática | ZFTurbo / MVSEP | Publicado en un repositorio MIT, sin licencia aparte para los pesos |
| [DrumSep MDX23C](https://github.com/openmirlab/mdxnet-infer) | Bombo, caja, toms, hi-hat, ride y crash | aufr33 y jarredou | Sin licencia documentada |
| [BS-RoFormer Male/Female](https://huggingface.co/Politrees/UVR_resources) | Voces femeninas y masculinas | aufr33 | Copia publicada como MIT por Politrees; sin confirmar con el autor |
| [BandIt Plus](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md) | Diálogo, banda sonora y efectos | Publicado por ZFTurbo | Publicado en un repositorio MIT, sin licencia aparte para los pesos |

Guitarra líder y rítmica no usan un modelo local: se separan en [MVSEP](https://mvsep.com) con tu propia clave, y esa pista sale de tu computadora.

Para uso comercial, consultá antes las condiciones de cada modelo con su autor.

## Licencia

El código de este proyecto es [GPLv3](LICENSE).

Usa además:

- [Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training), de Roman Solovyev (ZFTurbo), con licencia MIT: el código que ejecuta los modelos
- [JUCE](https://juce.com) 7, con licencia GPLv3 en este proyecto: el plugin
- [PyTorch](https://pytorch.org), [librosa](https://librosa.org) y [uv](https://github.com/astral-sh/uv)
