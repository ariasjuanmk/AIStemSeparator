# AI Stems Separator

[Español](README.es.md)

Separate songs into stems on your own NVIDIA graphics card. A free, open-source Windows application with a VST3 plugin.

It can extract lead and backing vocals, individual drum pieces, bass, guitars, piano, strings, winds and many other instruments. It can also split film audio into dialogue, music and effects.

The interface is currently in Spanish. Button names below are shown as they appear in the app.

## Installation

1. Run `AI_Stems_Separator_Instalador.exe` with your DAW closed. While there is no published release, you can get it from the latest successful run in [Actions](https://github.com/ariasjuanmk/AIStemsSeparator/actions) (a GitHub account is required).
2. Open **AI Stems Separator**. The first launch downloads about 3 GB (Python and PyTorch). Models are downloaded as you use them.

Requires 64-bit Windows. It also runs without an NVIDIA card, using the processor, but that can take hours.

The installer is not digitally signed yet, so Windows may show a warning.

## VST3 plugin

Insert it as an effect on a track. It does not change the sound.

1. If it says "Motor apagado" (engine off), click **Encender motor** (start engine).
2. Drop in an audio file, choose one with **Elegir archivo**, or click **Grabar pista** (record track) and press play in your DAW.
3. Pick the stems and click **Separar** (separate).
4. Drag each result onto a track in your DAW.

The plugin uses the application's engine, so the application must be installed.

## Quality modes

| Mode | What it does |
|---|---|
| Rápida (fast) | Less overlap, backing vocals by subtraction and a single pass for specific instruments |
| Normal | Recommended |
| Máxima (maximum) | Two averaged passes. Much slower, for a small improvement |

## Where files are stored

- Stems: `Music\AI Stems Separator`
- Models, engine and error log: `%LOCALAPPDATA%\AIStemsSeparator`

## Privacy

Audio is processed on your computer. The only exception is lead and rhythm guitar separation, which is optional: it uploads the guitar track to [MVSEP](https://mvsep.com) using your own API key.

The application connects to the internet to download its components and models.

## Models

The models are not included in the application. They are downloaded from where they were published. They are free to download, but **not all of them are open source**. Each has its own terms, which this project's license does not change.

| Model | Used for | Author | Weights license |
|---|---|---|---|
| [BS-RoFormer SW](https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed) | Vocals, drums, bass, guitars, piano, other and backing vocals | Original author not identified; version published by enerjazzer | Unknown, according to its page |
| [Mel-Band RoFormer Karaoke v1](https://huggingface.co/gilliaan/Stem-Separation-Models) | Lead vocals | gilliaan | CC BY-NC-SA 4.0: **no commercial use** |
| [MVSep Mega 53 Stems](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21) | Specific instruments and automatic detection | ZFTurbo / MVSEP | Published in an MIT repository, with no separate license for the weights |
| [DrumSep MDX23C](https://github.com/openmirlab/mdxnet-infer) | Kick, snare, toms, hi-hat, ride and crash | aufr33 and jarredou | No documented license |
| [BS-RoFormer Male/Female](https://huggingface.co/Politrees/UVR_resources) | Female and male vocals | aufr33 | Copy published as MIT by Politrees; not confirmed with the author |
| [BandIt Plus](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/main/docs/pretrained_models.md) | Dialogue, music and effects | Published by ZFTurbo | Published in an MIT repository, with no separate license for the weights |

For commercial use, check each model's terms with its author first.

## Project layout

- `motor/`: separation engine, local server and interface
- `plugin/`: VST3 plugin (JUCE 7.0.12)
- `instalador/`: launcher, first-run setup and installer (NSIS)

To build it on Linux, follow the steps in `.github/workflows/instalador.yml`. Every build is installed on a Windows runner, where the plugin is checked with [pluginval](https://github.com/Tracktion/pluginval).

## License

This project's code is licensed under [GPLv3](LICENSE).

It also uses:

- [Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training) by Roman Solovyev (ZFTurbo), MIT license: the code that runs the models
- [JUCE](https://juce.com) 7, used here under GPLv3: the plugin
- [PyTorch](https://pytorch.org), [librosa](https://librosa.org) and [uv](https://github.com/astral-sh/uv)
