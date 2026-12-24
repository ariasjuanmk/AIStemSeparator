# -*- coding: utf-8 -*-
"""Carga el modelo de cine (BandIt Plus) sin instalar torchaudio, spafe ni pytorch_lightning.

El código original importa esas bibliotecas para entrenar. Para separar alcanza con
las pocas funciones de abajo, equivalentes a las de torchaudio.
"""
import sys
import types

import torch
from torch import nn


class Espectro(nn.Module):
    def __init__(self, n_fft, win_length, hop_length, window_fn, center, pad_mode, onesided, normalized,
                 wkwargs=None, pad=0, power=None):
        super().__init__()
        self.register_buffer("window", window_fn(win_length, **(wkwargs or {})))
        self.normalized = normalized
        self.opciones = dict(n_fft=n_fft, hop_length=hop_length, win_length=win_length, center=center,
                             onesided=onesided)
        self.pad_mode = pad_mode

    def forward(self, x):
        forma = x.shape
        s = torch.stft(x.reshape(-1, forma[-1]), window=self.window, pad_mode=self.pad_mode,
                       return_complex=True, **self.opciones)
        if self.normalized:
            s = s / self.window.pow(2).sum().sqrt()
        return s.reshape(forma[:-1] + s.shape[-2:])


class EspectroInverso(Espectro):
    def forward(self, s, length=None):
        forma = s.shape
        s = s.reshape(-1, forma[-2], forma[-1])
        if self.normalized:
            s = s * self.window.pow(2).sum().sqrt()
        x = torch.istft(s, window=self.window, length=length, **self.opciones)
        return x.reshape(forma[:-2] + x.shape[-1:])


def filtros_triangulares(frecuencias, puntos):
    saltos = puntos[1:] - puntos[:-1]
    pendientes = puntos.unsqueeze(0) - frecuencias.unsqueeze(1)
    baja = -pendientes[:, :-2] / saltos[:-1]
    sube = pendientes[:, 2:] / saltos[1:]
    return torch.clamp(torch.min(baja, sube), min=0)


def _no_disponible(*_, **__):
    raise NotImplementedError("Esta variante del modelo no está incluida.")


def _modulo(nombre, **atributos):
    m = types.ModuleType(nombre)
    m.__dict__.update(atributos)
    return m


def crear(config, carpeta_codigo):
    """Arma el modelo a partir de su configuración."""
    transformadas = _modulo("torchaudio.transforms", Spectrogram=Espectro, InverseSpectrogram=EspectroInverso)
    interna = _modulo("torchaudio.functional.functional", _create_triangular_filterbank=filtros_triangulares)
    funciones = _modulo("torchaudio.functional", __path__=[], functional=interna, melscale_fbanks=_no_disponible)
    bark = _modulo("spafe.fbanks.bark_fbanks", bark_filter_banks=_no_disponible)
    conversor = _modulo("spafe.utils.converters", erb2hz=_no_disponible, hz2bark=_no_disponible,
                        hz2erb=_no_disponible)
    reemplazos = [
        _modulo("torchaudio", __path__=[], transforms=transformadas, functional=funciones),
        transformadas, funciones, interna,
        _modulo("spafe", __path__=[]), _modulo("spafe.fbanks", __path__=[], bark_fbanks=bark), bark,
        _modulo("spafe.utils", __path__=[]), conversor,
        _modulo("pytorch_lightning", LightningModule=nn.Module),
    ]
    # Paquetes cuyo __init__ carga las herramientas de entrenamiento: se saltean
    base = carpeta_codigo / "models" / "bandit"
    for nombre, ruta in (("models.bandit", base), ("models.bandit.core", base / "core"),
                         ("models.bandit.core.model", base / "core" / "model")):
        reemplazos.append(_modulo(nombre, __path__=[str(ruta)]))

    previos = {m.__name__: sys.modules.get(m.__name__) for m in reemplazos}
    sys.modules.update({m.__name__: m for m in reemplazos})
    # Las versiones nuevas de torch ya no traen torch.jit.script, que acá es solo un acelerador
    sin_jit = not hasattr(torch.jit, "script")
    if sin_jit:
        torch.jit.script = lambda funcion, *_, **__: funcion
    try:
        from models.bandit.core.model.bsrnn.wrapper import MultiMaskMultiSourceBandSplitRNNSimple
        return MultiMaskMultiSourceBandSplitRNNSimple(**config.model)
    finally:
        if sin_jit:
            del torch.jit.script
        for nombre, previo in previos.items():
            if previo is None:
                sys.modules.pop(nombre, None)
            else:
                sys.modules[nombre] = previo
