# -*- coding: utf-8 -*-
"""Motor de separación: encadena varios modelos abiertos y calcula solo lo pedido."""
import gc
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
# Con el instalador, los datos van aparte porque Archivos de programa no se puede escribir
DATOS = Path(os.environ.get("AISTEMS_DATOS") or BASE)
MODELOS = DATOS / "modelos"
# Carpetas de versiones anteriores: si ya están los modelos, se copian en vez de bajarlos
ANTERIORES = [Path.home() / "Downloads" / "Separador_de_stems" / "modelos"]
SR = 44100

# Código de los modelos (repositorio de ZFTurbo), fijado a una versión probada
COMMIT = "dfb586a162cf498a7e2b16ae9bf14c58d8b5ec3e"
MSST = DATOS / f"Music-Source-Separation-Training-{COMMIT}"

HF = "https://huggingface.co"
GH = "https://github.com"
KARAOKE = f"{HF}/gilliaan/Stem-Separation-Models/resolve/main/Karaoke/MelBandRoformer"
UVR = f"{HF}/Politrees/UVR_resources/resolve/main/models/Roformer/BandSplit"
DRUMSEP = "aufr33-jarredou_DrumSep_model_mdx23c_ep_141_sdr_10.8059"

# nombre: (tipo, (url config, sha256), (url pesos, sha256))
CATALOGO = {
    "sw": ("bs_roformer",
           (f"{HF}/enerjazzer/BS-ROFO-SW-Fixed/resolve/main/BS-Rofo-SW-Fixed.yaml",
            "f9fada9f94e5ba2d2e4600196299459294bc5f532b314c209cc156ac63e4329b"),
           (f"{HF}/enerjazzer/BS-ROFO-SW-Fixed/resolve/main/BS-Rofo-SW-Fixed.ckpt",
            "24e7d35ee9c64415673d3fd33e06a67cac2c103c5df6267ba1576459c775916e")),
    "drumsep": ("mdx23c",
                (f"{GH}/openmirlab/mdxnet-infer/releases/download/weights-drumsep-v1/{DRUMSEP}.yaml",
                 "17d1649a227f841165bdb4c11a42082898192a1ea3ceab7e7e0b9293d6589dd6"),
                (f"{GH}/openmirlab/mdxnet-infer/releases/download/weights-drumsep-v1/{DRUMSEP}.ckpt",
                 "d2a4aa53eb584d21eead358a4e66d1882ad182911be018f052b5da73be9096d0")),
    "cine": ("bandit",
             (f"{GH}/ZFTurbo/Music-Source-Separation-Training/releases/download/v.1.0.3/"
              "config_dnr_bandit_bsrnn_multi_mus64.yaml",
              "c62d316a8ac066b78120f648665b81d33b507d25e2d9096f048ccc1bd91b1a78"),
             (f"{GH}/ZFTurbo/Music-Source-Separation-Training/releases/download/v.1.0.3/"
              "model_bandit_plus_dnr_sdr_11.47.chpt",
              "c48284779f7d1258a6527d3aaa18a532d45c1f506e2dcc25d5ab179a8c5e2573")),
    "karaoke": ("mel_band_roformer",
                (f"{KARAOKE}/gilliaan_melroformer_karaoke_v1.yaml", None),
                (f"{KARAOKE}/gilliaan_melroformer_karaoke_v1.ckpt",
                 "6aee6813b27f5f27d81c9be46f17c0db34fa7194e5e57276211a76477506061f")),
    "genero": ("bs_roformer",
               (f"{UVR}/config_bs_roformer_chorus_male_female.yaml",
                "363ef6bef5f0fd89b69e6e0f90dcc102dec6aaeb6e55790cae1796bebdf5097e"),
               (f"{UVR}/bs_roformer_male_female_by_aufr33_sdr_7.2889.ckpt",
                "3cf11736d1b42a11ae55d8299316585921477dd2a671b24b663660846ca9861b")),
    "mega": ("bs_roformer",
             (f"{GH}/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.21/"
              "mvsep_mega_model_bs_roformer_53_stems.yaml", "7e198062a251587088adb91215a4f44ab59e67bd62fcc805cf54d6e7dfc51103"),
             (f"{GH}/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.21/"
              "mvsep_mega_model_bs_roformer_53_stems_v1.ckpt", "c62820893bbf86d4e734f966bd142d9157cfc8bb8e79e9d8f9ea553f3ff3519f")),
}
MVSEP = "https://mvsep.com/api/separation"



class Cancelado(Exception):
    """La persona pidió frenar la separación."""


class Aviso:
    """Por acá el motor informa el avance y se entera de si tiene que frenar."""
    detalle = staticmethod(lambda texto: None)
    avance = staticmethod(lambda fraccion: None)
    cancelar = staticmethod(lambda: False)
    tiempo = staticmethod(lambda texto: None)
    maxima = False      # calidad máxima: más solapamiento y dos pasadas promediadas
    descarga = 0.0      # segundos bajando modelos en el paso actual
    sin_limite = False  # si ya hubo que permitir memoria compartida
    rapida = False      # menos solapamiento y segundas voces por resta


def revisar():
    if Aviso.cancelar():
        raise Cancelado()


# ---------------------------------------------------------------- descargas

def abrir(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "separar-stems/1.0"})
    return urllib.request.urlopen(pedido, timeout=60)


def renombrar(origen, destino):
    """En Windows el antivirus puede tener tomado un momento un archivo recién escrito."""
    for intento in range(20):
        try:
            origen.replace(destino)
            return
        except PermissionError:
            if intento == 19:
                raise
            time.sleep(0.5)


def bajar(url, destino, sha256=None):
    """Baja un archivo una sola vez y comprueba que haya llegado entero."""
    if destino.exists():
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".part")
    for carpeta in ANTERIORES:
        previo = carpeta / destino.parent.name / destino.name
        if previo != destino and previo.is_file():
            Aviso.detalle(f"Copiando {destino.name} de la versión anterior")
            shutil.copyfile(previo, parcial)
            with open(parcial, "rb") as f:
                sirve = not sha256 or hashlib.file_digest(f, "sha256").hexdigest() == sha256
            if sirve:      # con el archivo ya cerrado: Windows no deja renombrarlo abierto
                renombrar(parcial, destino)
                return destino
    resumen, hecho, comienzo = hashlib.sha256(), 0, time.time()
    with abrir(url) as r, open(parcial, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while bloque := r.read(1 << 20):
            f.write(bloque)
            resumen.update(bloque)
            hecho += len(bloque)
            revisar()
            if total > 5e6:
                Aviso.detalle(f"Bajando modelo, solo esta vez: {hecho / 1e6:.0f} de {total / 1e6:.0f} MB")
    if (total and hecho != total) or (sha256 and resumen.hexdigest() != sha256):
        parcial.unlink()
        raise RuntimeError(f"La descarga de {destino.name} llegó dañada o cambió en el servidor. "
                           "Probá de nuevo.")
    renombrar(parcial, destino)
    Aviso.descarga += time.time() - comienzo
    return destino


def preparar_codigo():
    if not (MSST / "inference.py").exists():
        Aviso.detalle("Bajando el código de los modelos")
        with abrir(f"{GH}/ZFTurbo/Music-Source-Separation-Training/archive/{COMMIT}.zip") as r:
            zipfile.ZipFile(io.BytesIO(r.read())).extractall(DATOS)
    if str(MSST) not in sys.path:
        sys.path.insert(0, str(MSST))


def archivos_de(nombre):
    """Devuelve (tipo, ruta config, ruta pesos) y baja lo que falte."""
    tipo, *remotos = CATALOGO[nombre]
    rutas = [bajar(url, MODELOS / nombre / url.rsplit("/", 1)[1], sha) for url, sha in remotos]
    return (tipo, *rutas)


# ---------------------------------------------------------------- modelos

def crear_modelo(tipo, config):
    if tipo == "mdx23c":
        from models.mdx23c_tfc_tdf_v3 import TFC_TDF_net
        return TFC_TDF_net(config)
    if tipo == "bandit":
        import cine
        return cine.crear(config, MSST)
    from models.bs_roformer import BSRoformer, MelBandRoformer
    clase = BSRoformer if tipo == "bs_roformer" else MelBandRoformer
    # Estos modelos exigen tuplas y algunas configuraciones traen listas
    opciones = {k: tuple(v) if isinstance(v, list) else v for k, v in config.model.items()}
    return clase(**opciones)


def recortar(config, pesos, quiero):
    """Deja solo las salidas pedidas: así el modelo de 53 stems entra en 12 GB."""
    todos = list(config.training.instruments)
    nuevos = {k: v for k, v in pesos.items() if not k.startswith("mask_estimators.")}
    for i, stem in enumerate(quiero):
        prefijo = f"mask_estimators.{todos.index(stem)}."
        nuevos.update({f"mask_estimators.{i}." + k[len(prefijo):]: v
                       for k, v in pesos.items() if k.startswith(prefijo)})
    config.model.num_stems = len(quiero)
    config.training.instruments = list(quiero)
    return nuevos


def limitar_memoria():
    """Evita que Windows pase datos de la placa a la RAM sin avisar, que vuelve todo lentísimo.

    Con el límite, si no entra, falla enseguida y se sigue con fragmentos más chicos.
    """
    import torch
    if not torch.cuda.is_available():
        return
    torch.cuda.empty_cache()
    libre, total = torch.cuda.mem_get_info(0)
    propia = torch.cuda.memory_reserved(0)
    parte = 1.0 if Aviso.sin_limite else (libre + propia - 4e8) / total
    if parte < 0.25:      # casi no hay lugar: mejor lento que imposible
        parte = 1.0
    torch.cuda.set_per_process_memory_fraction(min(parte, 1.0), 0)


class Pesos:
    """El modelo principal se usa dos veces por tema: se lee del disco una sola."""
    guardados = {}


class Lote:
    """Cuántos fragmentos procesar juntos. Lo decide midiendo en la placa, con trabajo que igual hay que hacer.

    Más memoria no siempre es más rápido: si la placa ya está al máximo, juntar fragmentos no ayuda.
    """
    elegidos = {}       # lo aprendido de cada modelo, para no medir de nuevo
    ultimo = 1

    def __init__(self, dispositivo, modelo):
        self.modelo = modelo
        self.actual = self.elegidos.get(modelo, 1)
        self.midiendo = dispositivo.type == "cuda" and modelo not in self.elegidos
        self.calentado = False
        self.mejor = None       # (segundos por fragmento, cantidad)
        self.tope = 8

    def cuantos(self, quedan):
        return min(self.actual, quedan)

    def fijar(self, cantidad):
        self.actual, self.midiendo = cantidad, False
        self.elegidos[self.modelo] = cantidad

    def no_entra(self, cantidad):
        self.tope = max(1, cantidad // 2)
        self.fijar(self.mejor[1] if self.mejor else self.tope)

    def anotar(self, cantidad, segundos):
        if not self.midiendo or cantidad != self.actual:
            return
        if not self.calentado:      # el primero de cada tamaño siempre es más lento
            self.calentado = True
            return
        cada_uno = segundos / cantidad
        if self.mejor and cada_uno > self.mejor[0] * 0.95:
            self.fijar(self.mejor[1])
            return
        self.mejor = (cada_uno, cantidad)
        if cantidad * 2 > self.tope:
            self.fijar(cantidad)
        else:
            self.actual, self.calentado = cantidad * 2, False


def recorrer(modelo, config, audio, avance, dispositivo, tipo, guia=None):
    """Pasa el audio por el modelo en fragmentos que se cruzan y los une con fundidos.

    guia: pista ya separada. Donde está en silencio no hay nada que buscar y el fragmento se saltea.
    """
    import torch
    from torch.nn.functional import pad
    from utils.settings import get_amp_dtype

    largo = config.inference.chunk_size
    # Medido con los modelos reales: avanzar 75 % da la misma calidad que 25 o 50 % y calcula menos.
    # Con los fragmentos cortos de la batería, pasar de 75 % sí empeora.
    salto = int(largo * avance)
    borde = largo - salto
    fundido = min(largo // 10, borde)
    x = torch.from_numpy(audio.copy())
    margen = borde if x.shape[1] > 2 * borde else 0
    x = pad(x, (margen, margen), mode="reflect") if margen else x
    referencia = x if guia is None else torch.from_numpy(guia.copy())
    if guia is not None and margen:
        referencia = pad(referencia, (margen, margen), mode="reflect")
    piso = 0.004 * float(np_max(audio))
    n = x.shape[1]

    salidas = len([config.training.target_instrument] if config.training.get("target_instrument")
                  else config.training.instruments)
    en_placa = dispositivo.type == "cuda" and (salidas + 1) * n * 8 < 1.5e9
    suma_en = dispositivo if en_placa else torch.device("cpu")
    total = torch.zeros((salidas,) + tuple(x.shape), device=suma_en)
    peso = torch.zeros(n, device=suma_en)
    ventana = torch.ones(largo, device=suma_en)
    ventana[:fundido] = torch.linspace(0, 1, fundido + 2)[1:-1]
    ventana[-fundido:] = torch.linspace(1, 0, fundido + 2)[1:-1]

    inicios = [0]
    while inicios[-1] + largo < n:
        inicios.append(inicios[-1] + salto)
    con_amp = dispositivo.type == "cuda" and config.training.get("use_amp", True)
    activos = []
    for k, i in enumerate(inicios):
        v = ventana.clone()
        if k == 0:
            v[:fundido] = 1
        if k == len(inicios) - 1:
            v[-fundido:] = 1
        m = min(largo, n - i)
        peso[i:i + m] += v[:m]
        if float(referencia[:, i:i + largo].abs().max()) > piso:
            activos.append((i, m, v))

    lote = Lote(dispositivo, (tipo, largo))
    hechos = 0
    with torch.no_grad(), torch.autocast("cuda", dtype=get_amp_dtype(config), enabled=con_amp):
        while hechos < len(activos):
            revisar()
            grupo = activos[hechos:hechos + lote.cuantos(len(activos) - hechos)]
            trozos = torch.stack([pad(x[:, i:i + m], (0, largo - m), mode="reflect" if m > largo // 2 else "constant")
                                  for i, m, _ in grupo])
            comienzo = time.perf_counter()
            sin_lugar = False
            try:
                y = modelo(trozos.to(dispositivo)).float().to(suma_en)
                if dispositivo.type == "cuda":
                    torch.cuda.synchronize()
            except torch.cuda.OutOfMemoryError:
                if len(grupo) == 1:
                    raise
                sin_lugar = True
            if sin_lugar:       # fuera del except, para que se libere lo del intento fallido
                lote.no_entra(len(grupo))
                gc.collect()
                torch.cuda.empty_cache()
                continue
            lote.anotar(len(grupo), time.perf_counter() - comienzo)
            y = y if y.ndim == 4 else y[:, None]
            for (i, m, v), una in zip(grupo, y):
                total[..., i:i + m] += una[..., :m] * v[:m]
            del y
            hechos += len(grupo)
            yield hechos / len(activos)
    Lote.ultimo = lote.actual
    total /= peso
    yield total[..., margen:margen + audio.shape[1]].nan_to_num_(nan=0.0).cpu().numpy()


def np_max(x):
    return max(abs(float(x.max())), abs(float(x.min())), 1e-6)


def pasar(modelo, config, audio, maxima, equipo, tipo, guia):
    if maxima:
        avance = 0.25 if tipo == "mdx23c" else 0.5
    else:
        avance = 0.85 if Aviso.rapida and tipo != "mdx23c" else 0.75
    pasadas = 2 if maxima else 1

    def una(numero, x, g):
        for dato in recorrer(modelo, config, x, avance, equipo, tipo, g):
            if isinstance(dato, float):
                Aviso.avance((numero + dato) / pasadas)
        return dato

    salida = una(0, audio, guia)
    if maxima:
        # Segunda pasada con canales cruzados y polaridad invertida: los errores
        # que no se repiten se compensan al promediar
        espejo = una(1, -audio[::-1], None if guia is None else guia[::-1])
        salida = (salida - espejo[:, ::-1]) / 2
    return salida


def separar(nombre, audio, quiero=None, fragmento=None, guia=None):
    """Pasa el audio (canales, muestras) por un modelo. Devuelve {stem: audio}."""
    import torch
    from utils.model_utils import prefer_target_instrument
    from utils.settings import load_config

    revisar()
    tipo, ruta_config, ruta_pesos = archivos_de(nombre)
    Aviso.detalle("Cargando modelo")
    comienzo = time.time()
    config = load_config(tipo, str(ruta_config))
    pesos = Pesos.guardados.get(nombre)
    if pesos is None:
        pesos = torch.load(ruta_pesos, map_location="cpu", weights_only=True)
        if nombre == "sw":
            Pesos.guardados[nombre] = pesos
    for clave in ("state", "state_dict", "model_state_dict"):
        if clave in pesos:
            pesos = pesos[clave]
    if quiero:
        pesos = recortar(config, pesos, quiero)

    maxima = Aviso.maxima and fragmento is None
    if "chunk_size" not in config.inference:
        config.inference.chunk_size = config.audio.chunk_size

    if fragmento:
        config.inference.chunk_size = fragmento

    limitar_memoria()
    torch.backends.cuda.matmul.allow_tf32 = True
    dispositivo = "cuda:0" if torch.cuda.is_available() else "cpu"
    modelo = crear_modelo(tipo, config)
    modelo.load_state_dict(pesos)
    del pesos
    modelo = modelo.eval().to(dispositivo)
    cargado = time.time()
    Aviso.detalle("Separando")

    try:
        while True:
            sin_memoria = False
            try:
                salida = pasar(modelo, config, audio, maxima, torch.device(dispositivo), tipo, guia)
                break
            except torch.cuda.OutOfMemoryError:
                sin_memoria = True
            # Fuera del except, para que se libere la memoria del intento fallido
            if sin_memoria:
                if not Aviso.sin_limite and (tipo == "mdx23c" or config.inference.chunk_size < 8 * SR):
                    # Último recurso: dejar que Windows use también la memoria común, más lenta
                    Aviso.sin_limite = True
                    limitar_memoria()
                    gc.collect()
                    torch.cuda.empty_cache()
                    continue
                if tipo == "mdx23c" or config.inference.chunk_size < 8 * SR:
                    raise RuntimeError("No alcanza la memoria de la placa. Cerrá otros programas "
                                       "que la usen y probá de nuevo.")
                config.inference.chunk_size //= 2
                gc.collect()
                torch.cuda.empty_cache()
                Aviso.detalle("Separando con fragmentos más chicos, por la memoria de la placa")
    finally:
        del modelo
        gc.collect()
        torch.cuda.empty_cache()
    print(f"  {nombre}: carga {cargado - comienzo:.1f} s, cálculo {time.time() - cargado:.1f} s, "
          f"fragmentos de {config.inference.chunk_size / SR:.1f} s, de a {Lote.ultimo}", flush=True)
    return dict(zip(prefer_target_instrument(config), salida))


def voz_lider(mezcla, voces=None):
    """Voz principal con el modelo de karaoke. Si falla, con el de 53 stems."""
    try:
        salida = separar("karaoke", mezcla, guia=voces)
        voces = [s for s in salida
                 if any(p in s.lower() for p in ("lead", "vocal", "karaoke"))
                 and not any(p in s.lower() for p in ("back", "inst", "other"))]
        if len(voces) != 1:
            raise RuntimeError(f"no reconozco cuál salida es la voz líder: {list(salida)}")
        return salida[voces[0]]
    except Cancelado:
        raise
    except Exception as e:
        print(f"El modelo de karaoke no se pudo usar ({e}). Uso el de 53 stems para la voz líder.")
        return separar("mega", mezcla, ["lead-vocal"], guia=voces)["lead-vocal"]


# ---------------------------------------------------------------- cadena

# (título, color, [(clave, nombre, ícono)]). La interfaz se arma con esta lista.
FAMILIAS = [
    ("Voz", "voz", [
        ("voces", "Voz", "mic"), ("lider", "Voz principal", "mic"), ("coros", "Segundas voces", "coro"),
        ("femenina", "Voces femeninas", "coro"), ("masculina", "Voces masculinas", "coro")]),
    ("Trastes", "gui", [
        ("bajo", "Bajo", "bajo"), ("guitarras", "Guitarras", "guitarra"),
        ("acusticas", "Guitarras acústicas", "guitarra"), ("electricas", "Guitarras eléctricas", "electrica"),
        ("glider", "Guitarra líder", "electrica"), ("gbase", "Guitarra rítmica", "electrica"),
        ("ukelele", "Ukelele", "guitarra"), ("mandolina", "Mandolina", "guitarra"),
        ("banjo", "Banjo", "guitarra"), ("dobro", "Dobro", "guitarra"), ("sitar", "Sitar", "guitarra")]),
    ("Batería y percusión", "bat", [
        ("bateria", "Batería", "bateria"), ("kick", "Bombo", "bombo"), ("snare", "Caja", "caja"),
        ("toms", "Toms", "caja"), ("hh", "Hi-hat", "plato"), ("platos", "Platos", "plato"),
        ("ride", "Ride", "plato"), ("crash", "Crash", "plato"), ("percusion", "Percusión", "conga"),
        ("congas", "Congas", "conga"), ("pandereta", "Pandereta", "bombo"), ("triangulo", "Triángulo", "triangulo"),
        ("timbales", "Timbales", "caja"), ("marimba", "Marimba", "laminas"),
        ("glocken", "Glockenspiel", "laminas"), ("campanas", "Campanas", "campana"),
        ("carillon", "Campanillas", "campana")]),
    ("Teclados", "tec", [
        ("piano", "Piano", "teclas"), ("epiano", "Piano eléctrico", "teclas"), ("organo", "Órgano", "teclas"),
        ("sinte", "Sintetizador", "onda"), ("acordeon", "Acordeón", "teclas"),
        ("clave", "Clavecín", "teclas")]),
    ("Cuerdas", "cue", [
        ("cuerdas", "Cuerdas", "violin"), ("violin", "Violín", "violin"), ("viola", "Viola", "violin"),
        ("cello", "Violonchelo", "violin"), ("contrabajo", "Contrabajo", "violin"), ("arpa", "Arpa", "arpa")]),
    ("Vientos", "vie", [
        ("vientos", "Vientos", "trompeta"), ("metales", "Metales", "trompeta"), ("maderas", "Maderas", "flauta"),
        ("saxo", "Saxo", "saxo"), ("trompeta", "Trompeta", "trompeta"), ("trombon", "Trombón", "trompeta"),
        ("corno", "Corno francés", "trompeta"), ("tuba", "Tuba", "trompeta"),
        ("flauta", "Flauta", "flauta"), ("clarinete", "Clarinete", "flauta"),
        ("oboe", "Oboe", "flauta"), ("fagot", "Fagot", "flauta"), ("armonica", "Armónica", "teclas")]),
    ("Audiovisual", "cine", [
        ("dialogo", "Diálogo", "dialogo"), ("banda", "Banda sonora", "pelicula"),
        ("efectos", "Efectos", "chispa")]),
    ("Mezcla", "resto", [
        ("otros", "Otros", "onda"), ("instrumental", "Instrumental sin voz", "onda")]),
]
NOMBRES = {c: n for _, _, stems in FAMILIAS for c, n, _ in stems}
ONLINE = ("glider", "gbase")
CINE = {"dialogo": "speech", "banda": "music", "efectos": "effects"}
PIEZAS = ("kick", "snare", "toms", "hh", "platos", "ride", "crash")

# Qué stem está contenido en cuál
PADRE = {
    "lider": "voces", "coros": "voces", "femenina": "voces", "masculina": "voces",
    "acusticas": "guitarras", "electricas": "guitarras", "glider": "guitarras", "gbase": "guitarras",
    "kick": "bateria", "snare": "bateria", "toms": "bateria", "hh": "bateria", "platos": "bateria",
    "ride": "platos", "crash": "platos",
    "violin": "cuerdas", "viola": "cuerdas", "cello": "cuerdas",
    "metales": "vientos", "maderas": "vientos", "armonica": "vientos",
    "saxo": "maderas", "flauta": "maderas", "clarinete": "maderas", "oboe": "maderas", "fagot": "maderas",
    "trompeta": "metales", "trombon": "metales", "corno": "metales", "tuba": "metales",
}

# clave: (salida del modelo de 53 stems, de qué stems principales se extrae)
GUITARRA, OTROS = ("guitar",), ("other",)
FINOS = {
    "acusticas": ("acoustic-guitar", GUITARRA), "electricas": ("electric-guitar", GUITARRA),
    "ukelele": ("ukulele", ("guitar", "other")), "mandolina": ("mandolin", ("guitar", "other")),
    "percusion": ("percussion", ("drums", "other")), "congas": ("congas", ("drums", "other")),
    "banjo": ("banjo", ("guitar", "other")), "dobro": ("dobro", ("guitar", "other")),
    "sitar": ("sitar", ("guitar", "other")),
    "pandereta": ("tambourine", ("drums", "other")), "triangulo": ("triangle", ("drums", "other")),
    "timbales": ("timpani", ("drums", "other")), "marimba": ("marimba", OTROS),
    "glocken": ("glockenspiel", OTROS), "campanas": ("bells", OTROS), "carillon": ("wind-chimes", OTROS),
    "clave": ("harpsichord", OTROS), "corno": ("french-horn", OTROS), "tuba": ("tuba", OTROS),
    "oboe": ("oboe", OTROS), "fagot": ("bassoon", OTROS),
    "contrabajo": ("double-bass", ("bass", "other")),
    "epiano": ("digital-piano", OTROS), "organo": ("organ", OTROS), "sinte": ("synth", OTROS),
    "acordeon": ("accordion", OTROS), "cuerdas": ("bowed_strings", OTROS), "violin": ("violin", OTROS),
    "viola": ("viola", OTROS), "cello": ("cello", OTROS), "arpa": ("harp", OTROS),
    "vientos": ("wind", OTROS), "metales": ("brass", OTROS), "maderas": ("woodwind", OTROS),
    "saxo": ("saxophone", OTROS), "trompeta": ("trumpet", OTROS), "trombon": ("trombone", OTROS),
    "flauta": ("flute", OTROS), "clarinete": ("clarinet", OTROS), "armonica": ("harmonica", OTROS),
}
# salida del modelo principal: stem que se guarda tal cual
DIRECTOS = {"vocals": "voces", "drums": "bateria", "bass": "bajo", "guitar": "guitarras", "piano": "piano"}


def ancestros(clave):
    while clave in PADRE:
        clave = PADRE[clave]
        yield clave


def leer(ruta):
    """Devuelve el audio en estéreo a 44,1 kHz."""
    import librosa
    import numpy as np
    import soundfile as sf
    try:
        sf.info(str(ruta))
        audio, _ = librosa.load(str(ruta), sr=SR, mono=False)
    except sf.LibsndfileError:
        # M4A, AAC, video y otros formatos
        import imageio_ffmpeg
        r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(ruta), "-vn",
                            "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
        if r.returncode or not r.stdout:
            raise RuntimeError("No pude leer ese archivo. Probá con un MP3, WAV, FLAC o M4A.")
        audio = np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).T.copy()
    audio = np.atleast_2d(audio)
    return np.repeat(audio, 2, axis=0) if audio.shape[0] == 1 else audio[:2]


def detectar(ruta):
    """Escucha tres fragmentos del tema y devuelve los stems que vale la pena separar."""
    import numpy as np
    preparar_codigo()
    Aviso.detalle("Leyendo la canción")
    audio = leer(ruta)
    largo, tramo = audio.shape[1], 14 * SR
    if largo > 4 * tramo:
        audio = np.concatenate([audio[:, int(largo * p):int(largo * p) + tramo] for p in (.25, .5, .72)], axis=1)
    solos = ("ukelele", "mandolina", "percusion", "epiano", "organo", "sinte", "acordeon",
             "cuerdas", "arpa", "vientos")
    salidas = separar("mega", audio, ["vocal", "back-vocal", "bass", "guitar", "acoustic-guitar",
                                      "electric-guitar", "drums", "toms", "piano",
                                      *(FINOS[c][0] for c in solos)], fragmento=10 * SR)
    referencia = float(np.sqrt((audio ** 2).mean())) + 1e-9
    nivel = {s: 20 * math.log10(float(np.sqrt((x ** 2).mean())) / referencia + 1e-9)
             for s, x in salidas.items()}
    hay = lambda salida, minimo=-26: nivel[salida] > minimo

    e = []
    if hay("vocal"):
        e += ["lider"] + (["coros"] if hay("back-vocal", -24) else [])
    if hay("bass"):
        e.append("bajo")
    tipos = [c for c, s in (("acusticas", "acoustic-guitar"), ("electricas", "electric-guitar")) if hay(s)]
    e += tipos or (["guitarras"] if hay("guitar") else [])
    if hay("drums"):
        e += ["kick", "snare", "hh", "platos"] + (["toms"] if hay("toms", -34) else [])
    if hay("piano"):
        e.append("piano")
    e += [c for c in solos if hay(FINOS[c][0])]
    return e + ["otros"]


# ---------------------------------------------------------------- guitarra líder y rítmica (MVSEP)

def mvsep(guitarras, clave_api, detalle=None):
    """Sube solo la pista de guitarras a mvsep.com y baja la líder y la rítmica."""
    import soundfile as sf
    detalle = detalle or Aviso.detalle
    memoria = io.BytesIO()
    sf.write(memoria, guitarras.T.clip(-1, 1), SR, format="FLAC", subtype="PCM_16")
    borde = uuid.uuid4().hex
    campos = {"api_token": clave_api, "sep_type": "101", "add_opt1": "0", "output_format": "2", "is_demo": "0"}
    cuerpo = b"".join(f'--{borde}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                      for k, v in campos.items())
    cuerpo += (f'--{borde}\r\nContent-Disposition: form-data; name="audiofile"; filename="pista.flac"\r\n'
               "Content-Type: audio/flac\r\n\r\n").encode() + memoria.getvalue() + f"\r\n--{borde}--\r\n".encode()

    def consultar(url, datos=None, tipo=None):
        pedido = urllib.request.Request(url, data=datos, headers={"User-Agent": "separar-stems/1.0"})
        if tipo:
            pedido.add_header("Content-Type", tipo)
        with urllib.request.urlopen(pedido, timeout=600) as resp:
            return json.load(resp)

    detalle("Subiendo la pista de guitarras a MVSEP")
    try:
        r = consultar(f"{MVSEP}/create", cuerpo, f"multipart/form-data; boundary={borde}")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise RuntimeError("MVSEP no aceptó la clave. Revisala con el botón Clave de MVSEP.") from None
        try:
            respuesta = e.read(4000).decode("utf-8", "replace")
            try:
                datos = json.loads(respuesta)
                motivo = (datos.get("data") or {}).get("message") or datos.get("message") or datos.get("errors") or respuesta
            except (ValueError, AttributeError):
                motivo = "sin explicación" if "<" in respuesta else respuesta
        except OSError:
            motivo = "sin explicación"
        raise RuntimeError(f"MVSEP rechazó el pedido (error {e.code}): {str(motivo).strip()[:300]}") from None
    if not r.get("success"):
        raise RuntimeError(f"MVSEP: {(r.get('data') or {}).get('message', 'no aceptó el pedido')}")
    consulta = f"{MVSEP}/get?" + urllib.parse.urlencode({"hash": r["data"]["hash"]})

    limite, fallos = time.time() + 3600, 0
    while time.time() < limite:
        for _ in range(8):
            revisar()
            time.sleep(1)
        try:
            r = consultar(consulta)
            fallos = 0
        except (OSError, ValueError):
            fallos += 1
            if fallos > 5:
                raise RuntimeError("Se cortó la conexión con MVSEP.") from None
            continue
        situacion, datos = r.get("status"), r.get("data") or {}
        if situacion == "done":
            break
        if situacion in ("failed", "not_found"):
            raise RuntimeError(f"MVSEP: {datos.get('message', 'la separación falló')}")
        puesto = datos.get("current_order")
        detalle(f"En la cola de MVSEP, puesto {puesto}" if situacion == "waiting" and puesto
                      else "MVSEP está separando las guitarras")
    else:
        raise RuntimeError("MVSEP tardó más de una hora. Probá más tarde.")

    salida = {}
    for clave, palabra in (("glider", "lead"), ("gbase", "rhythm")):
        archivo = next((a for a in datos.get("files", [])
                        if palabra in f"{a.get('download', '')} {a.get('url', '')}".lower()), None)
        if not archivo:
            raise RuntimeError("MVSEP no devolvió las dos guitarras.")
        url = archivo["url"]
        if not url.startswith("https://"):
            raise RuntimeError("MVSEP devolvió un enlace no seguro.")
        with abrir(url) as resp:
            temporal = DATOS / f"_mvsep_{clave}.flac"
            temporal.write_bytes(resp.read())
        try:
            salida[clave] = leer(temporal)
        finally:
            temporal.unlink(missing_ok=True)
    return salida


# ---------------------------------------------------------------- separación completa

def etapas_de(elegidos, rapida=False):
    """Qué pasos hacen falta para lo elegido, en orden."""
    e = set(elegidos)
    pasos = []
    if e & set(CINE):
        pasos.append(("cine", "Diálogo, banda sonora y efectos"))
    if e - {"lider", "coros", *CINE} or (rapida and "coros" in e):
        pasos.append(("base", "Instrumentos principales"))
    if e & {"lider", "coros"}:
        pasos.append(("lider", "Voz principal"))
    if "coros" in e and not rapida:
        pasos.append(("coros", "Segundas voces"))
    if e & {"femenina", "masculina"}:
        pasos.append(("genero", "Voces femeninas y masculinas"))
    if e & set(PIEZAS):
        pasos.append(("piezas", "Piezas de la batería"))
    titulos = {GUITARRA: "Tipos de guitarra", OTROS: "Instrumentos de la mezcla",
               ("drums", "other"): "Percusión", ("bass", "other"): "Contrabajo",
               ("guitar", "other"): "Cuerdas pulsadas"}
    if rapida and e & set(FINOS):
        pasos.append(("finos", "Instrumentos de la mezcla"))
        titulos = {}
    for fuente, titulo in titulos.items():
        if any(c in FINOS and FINOS[c][1] == fuente for c in e):
            pasos.append((fuente, titulo))
    if e & set(ONLINE):
        pasos.append(("mvsep", "Guitarra líder y rítmica"))
    return pasos


class Pendiente:
    """Pista de guitarras cuyo envío a MVSEP falló: permite reintentar sin separar todo de nuevo."""
    guitarras = None


def reintentar_guitarras(clave_api):
    audio, guardar = Pendiente.guitarras
    for clave, x in mvsep(audio, clave_api).items():
        guardar(clave, x)
    Pendiente.guitarras = None


class Envio(threading.Thread):
    """Manda las guitarras a MVSEP mientras la placa sigue con lo demás."""

    def __init__(self, audio, clave_api):
        super().__init__(daemon=True)
        self.datos, self.texto, self.salida, self.error = (audio, clave_api), "", None, None
        self.start()

    def anotar(self, texto):
        self.texto = texto

    def run(self):
        try:
            self.salida = mvsep(*self.datos, self.anotar)
        except Exception as e:
            self.error = e

    def esperar(self):
        while self.is_alive():
            Aviso.detalle(self.texto)
            self.join(0.5)
        if self.error:
            raise self.error
        return self.salida


def memoria_usada():
    import torch
    if not torch.cuda.is_available():
        return " (procesador)"
    pico = torch.cuda.max_memory_reserved(0) / 1e9
    torch.cuda.reset_peak_memory_stats(0)
    return f" (placa, {pico:.1f} GB de memoria)"


def procesar(ruta, elegidos, destino, formato="wav", clave_api="",
             al_empezar=None, al_guardar=None, al_fallar=None):
    """Separa la canción. Guarda en destino solo los stems elegidos.

    Si falla un paso secundario, avisa y sigue con los demás.
    """
    import soundfile as sf
    e = set(elegidos)
    Pendiente.guitarras = None
    orden = {c: n for n, c in enumerate(NOMBRES, 1)}
    preparar_codigo()
    Aviso.detalle("Leyendo la canción")
    mezcla = leer(ruta)
    destino.mkdir(parents=True, exist_ok=True)
    hechos = set()

    def guardar(clave, audio):
        if clave not in e:
            return
        archivo = destino / f"{orden[clave]:02d} {NOMBRES[clave]}.{formato}"
        if formato == "mp3":
            sf.write(archivo, audio.T.clip(-1, 1), SR, format="MP3", subtype="MPEG_LAYER_III",
                     bitrate_mode="CONSTANT", compression_level=0.0)
        else:
            # 32 bits flotante: no recorta aunque un stem pase de 0 dB
            sf.write(archivo, audio.T, SR, subtype="FLOAT")
        hechos.add(clave)
        if al_guardar:
            al_guardar(clave, archivo)

    necesita = {salida for salida, clave in DIRECTOS.items() if clave in e}
    if e & {"instrumental", "femenina", "masculina"} or e & {"lider", "coros"}:
        necesita.add("vocals")    # sirve también para saltear las partes sin voz
    if e & set(PIEZAS):
        necesita.add("drums")
    if e & set(ONLINE):
        necesita.add("guitar")
    if "otros" in e:
        necesita.add("other")
    for clave in e & set(FINOS):
        necesita.update(FINOS[clave][1])

    base, lider, finos = {}, None, {}

    def paso_base():
        base.update(separar("sw", mezcla, [s for s in (*DIRECTOS, "other") if s in necesita]))
        for salida, clave in DIRECTOS.items():
            if salida in base:
                guardar(clave, base[salida])
        if e & set(ONLINE):
            base["envio"] = Envio(base["guitar"], clave_api)
        if "instrumental" in e:
            guardar("instrumental", mezcla - base["vocals"])

    def paso_genero():
        for salida, audio in separar("genero", base["vocals"]).items():
            guardar("femenina" if "female" in salida.lower() else "masculina", audio)

    def paso_piezas():
        piezas = separar("drumsep", base["drums"])
        piezas["platos"] = piezas["ride"] + piezas["crash"]
        for clave, audio in piezas.items():
            guardar(clave, audio)

    def paso_finos(fuente):
        # En modo rápido van todos juntos en una pasada
        pedidos = {c: FINOS[c][0] for c in NOMBRES
                   if c in e and c in FINOS and fuente in ("finos", FINOS[c][1])}
        partes = sorted({s for c in pedidos for s in FINOS[c][1]})
        salida = separar("mega", sum(base[s] for s in partes), list(pedidos.values()))
        for clave, nombre in pedidos.items():
            finos[clave] = salida[nombre]
            guardar(clave, salida[nombre])

    Pesos.guardados.clear()
    pasos = etapas_de(e, Aviso.rapida)
    for n, (paso, titulo) in enumerate(pasos):
        if al_empezar:
            al_empezar(n, len(pasos), titulo)
        comienzo, Aviso.descarga = time.time(), 0.0
        try:
            if paso == "base":
                paso_base()
            elif paso == "lider":
                lider = voz_lider(mezcla, base.get("vocals"))
                guardar("lider", lider)
                if Aviso.rapida and "coros" in e:
                    guardar("coros", base["vocals"] - lider)
            elif paso == "coros":
                if lider is None:
                    raise RuntimeError("faltó la voz principal")
                guardar("coros", separar("sw", mezcla - lider, ["vocals"], guia=base.get("vocals"))["vocals"])
            elif paso == "cine":
                salida = separar("cine", mezcla)
                for clave, nombre in CINE.items():
                    guardar(clave, salida[nombre])
            elif paso == "genero":
                paso_genero()
            elif paso == "piezas":
                paso_piezas()
            elif paso == "mvsep":
                Pendiente.guitarras = (base["guitar"], guardar)
                for clave, audio in base["envio"].esperar().items():
                    guardar(clave, audio)
                Pendiente.guitarras = None
            else:
                paso_finos(paso)
        except Cancelado:
            raise
        except Exception as error:
            if paso == "base":
                raise
            traceback.print_exc()
            if al_fallar:
                al_fallar(f"{titulo}: {error}")
        Aviso.tiempo(f"{titulo}: {time.time() - comienzo - Aviso.descarga:.0f} s"
              + (f", más {Aviso.descarga:.0f} s de descarga" if Aviso.descarga >= 1 else "") + memoria_usada())

    if "otros" in e:
        # Lo que queda después de sacar lo elegido. Si están los vientos y también el saxo,
        # se resta una sola vez.
        resto = base["other"]
        for clave, audio in finos.items():
            if FINOS[clave][1] == OTROS and not any(a in finos for a in ancestros(clave)):
                resto = resto - audio
        guardar("otros", resto)
    Pesos.guardados.clear()
    if not hechos:
        raise RuntimeError("Ningún paso pudo terminar. El detalle está en la ventana negra.")
