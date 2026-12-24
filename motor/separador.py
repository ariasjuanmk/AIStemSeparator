# -*- coding: utf-8 -*-
"""Separador de stems: servidor local que muestra la interfaz y maneja la separación."""
import json
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import motor

BASE = Path(__file__).resolve().parent
DATOS = motor.DATOS
INSTALADO = DATOS != BASE
RESULTADOS = Path.home() / "Music" / "AI Stem Separator" if INSTALADO else BASE / "Resultados"
CLAVE = DATOS / "clave_mvsep.txt"
PUERTO = 8791
DIRECCION = f"http://127.0.0.1:{PUERTO}"

candado = threading.Lock()
frenar = threading.Event()
archivos = {}      # clave de stem -> ruta
ultimo_uso = time.time()
carpeta = None     # carpeta del último trabajo
estado = {"app": "separador-stems", "fase": "libre", "placa": None, "trabajo": 0, "tema": "",
          "etapa": "", "detalle": "", "avance": 0.0, "pedidos": [], "listos": [],
          "avisos": [], "tiempos": [], "error": "", "inicio": 0, "duracion": 0, "detectados": None}


def poner(**cambios):
    with candado:
        estado.update(cambios)


def buscar_placa():
    try:
        import torch
        poner(placa=torch.cuda.get_device_name(0) if torch.cuda.is_available() else "")
    except Exception:
        traceback.print_exc()
        poner(placa="")


def carpeta_nueva(nombre):
    limpio = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", nombre).strip(" .")[:80].rstrip(" .") or "Tema"
    destino, n = RESULTADOS / limpio, 2
    while destino.exists():
        destino, n = RESULTADOS / f"{limpio} ({n})", n + 1
    return destino


def leer_version():
    archivo = BASE / "version.txt"
    return archivo.read_text(encoding="utf-8").strip() if archivo.exists() else "desarrollo"


VERSION = leer_version()      # se lee al encender: muestra la que está andando, no la recién instalada


def leer_clave():
    return CLAVE.read_text(encoding="utf-8").strip() if CLAVE.exists() else ""


def detectar(entrada):
    motor.Aviso.detalle = lambda texto: poner(detalle=texto)
    motor.Aviso.avance = lambda f: poner(avance=f)
    motor.Aviso.cancelar = frenar.is_set
    try:
        poner(fase="libre", detectados=motor.detectar(entrada))
    except motor.Cancelado:
        poner(fase="libre")
    except Exception as e:
        traceback.print_exc()
        poner(fase="libre", error=f"No se pudo detectar: {e}")
    finally:
        entrada.unlink(missing_ok=True)


def trabajar(entrada, elegidos, destino, formato, calidad):
    ubicacion = {"n": 0, "de": 1}

    def al_empezar(n, de, titulo):
        ubicacion.update(n=n, de=de)
        poner(etapa=f"Paso {n + 1} de {de}: {titulo}", avance=n / de)

    def al_guardar(clave, ruta):
        with candado:
            archivos[clave] = ruta
            estado["listos"] = estado["listos"] + [clave]

    def al_medir(texto):
        print(texto, flush=True)
        with candado:
            estado["tiempos"] = estado["tiempos"] + [texto]

    def al_fallar(texto):
        with candado:
            estado["avisos"] = estado["avisos"] + [texto]

    motor.Aviso.detalle = lambda texto: poner(detalle=texto)
    motor.Aviso.maxima, motor.Aviso.rapida = calidad == "maxima", calidad == "rapida"
    motor.Aviso.sin_limite = False
    motor.Aviso.tiempo = al_medir
    motor.Aviso.avance = lambda f: poner(avance=(ubicacion["n"] + f) / ubicacion["de"])
    motor.Aviso.cancelar = frenar.is_set
    inicio = time.time()
    try:
        motor.procesar(entrada, elegidos, destino, formato, leer_clave(),
                       al_empezar, al_guardar, al_fallar)
        poner(fase="listo", avance=1.0, detalle="", duracion=round(time.time() - inicio))
    except motor.Cancelado:
        poner(fase="cancelado", detalle="")
    except Exception as e:
        traceback.print_exc()
        poner(fase="error", detalle="", error=f"{e}" or type(e).__name__)
    finally:
        entrada.unlink(missing_ok=True)


def reintentar():
    inicio = time.time()
    motor.Aviso.avance = lambda f: None
    try:
        motor.reintentar_guitarras(leer_clave())
        poner(avisos=[])
    except motor.Cancelado:
        pass
    except Exception as e:
        traceback.print_exc()
        poner(avisos=[f"Guitarra líder y rítmica: {e}"])
    poner(fase="listo", detalle="", duracion=round(time.time() - inicio))


class Pedido(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def responder(self, datos, codigo=200, tipo="application/json; charset=utf-8"):
        cuerpo = datos if isinstance(datos, bytes) else json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def rechazar(self, codigo, mensaje):
        self.close_connection = True
        self.responder({"error": mensaje}, codigo)

    def permitido(self):
        """Solo atiende a la propia interfaz, no a otras páginas abiertas en el navegador."""
        return (self.headers.get("Host") == f"127.0.0.1:{PUERTO}"
                and self.headers.get("Origin", DIRECCION) == DIRECCION)

    def do_GET(self):
        global ultimo_uso
        ultimo_uso = time.time()
        if not self.permitido():
            return self.rechazar(403, "No permitido")
        ruta = urlparse(self.path).path
        if ruta == "/":
            return self.responder((BASE / "interfaz.html").read_bytes(), tipo="text/html; charset=utf-8")
        if ruta == "/archivos":      # lo usa el plugin para arrastrar los stems al DAW
            with candado:
                return self.responder({"trabajo": estado["trabajo"], "carpeta": str(carpeta or ""),
                                       "archivos": {c: str(p) for c, p in archivos.items()}})
        if ruta == "/catalogo":
            return self.responder({"familias": motor.FAMILIAS, "padre": motor.PADRE, "online": motor.ONLINE,
                                   "cine": list(motor.CINE)})
        if ruta == "/estado":
            with candado:
                copia = dict(estado)
            copia["reintento"] = motor.Pendiente.guitarras is not None and copia["fase"] != "trabajando"
            copia["clave"] = bool(leer_clave())
            copia["version"] = VERSION
            copia["transcurrido"] = round(time.time() - copia["inicio"]) if copia["inicio"] else 0
            return self.responder(copia)
        if ruta.startswith("/audio/"):
            archivo = archivos.get(ruta.rsplit("/", 1)[1])
            if archivo and archivo.exists():
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg" if archivo.suffix == ".mp3" else "audio/wav")
                self.send_header("Content-Length", str(archivo.stat().st_size))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                with open(archivo, "rb") as f:
                    while bloque := f.read(1 << 20):
                        self.wfile.write(bloque)
                return None
        return self.rechazar(404, "No existe")

    def do_POST(self):
        global carpeta
        if not self.permitido():
            return self.rechazar(403, "No permitido")
        url = urlparse(self.path)
        if url.path == "/cancelar":
            frenar.set()
            poner(detalle="Frenando")
            return self.responder({})
        if url.path == "/abrir":
            if carpeta and carpeta.exists():
                if sys.platform == "win32":
                    os.startfile(carpeta)
                else:
                    subprocess.Popen(["xdg-open", str(carpeta)])
            return self.responder({})
        if url.path == "/reintentar":
            with candado:
                puede = estado["fase"] not in ("trabajando", "detectando") and motor.Pendiente.guitarras is not None
                if puede:
                    frenar.clear()
                    estado.update(fase="trabajando", etapa="Guitarra líder y rítmica", detalle="", avance=0.5,
                                  error="", inicio=time.time())
            if not puede:
                return self.rechazar(409, "No hay guitarras para reintentar.")
            threading.Thread(target=reintentar, daemon=True).start()
            return self.responder({})
        if url.path == "/clave":
            texto = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 500)).decode().strip()
            if texto:
                CLAVE.write_text(texto, encoding="utf-8")
            else:
                CLAVE.unlink(missing_ok=True)
            return self.responder({})
        if url.path not in ("/separar", "/detectar"):
            return self.rechazar(404, "No existe")

        separa = url.path == "/separar"
        q = parse_qs(url.query)
        nombre = Path(q.get("nombre", ["Tema"])[0].replace("\\", "/")).name
        pedidos = q.get("stems", [""])[0].split(",")
        elegidos = [s for s in motor.NOMBRES if s in pedidos]
        formato = "mp3" if q.get("formato") == ["mp3"] else "wav"
        falta = int(self.headers.get("Content-Length") or 0)
        if not falta or (separa and not elegidos):
            return self.rechazar(400, "Falta la canción o los stems.")
        if separa and set(elegidos) & set(motor.ONLINE) and not leer_clave():
            return self.rechazar(400, "Falta la clave de MVSEP para separar guitarra líder y rítmica.")
        with candado:
            ocupado = estado["fase"] in ("trabajando", "detectando")
            if not ocupado:
                frenar.clear()
                estado.update(fase="trabajando" if separa else "detectando", detalle="", avance=0.0,
                              error="", detectados=None, inicio=time.time())
                if separa:
                    estado.update(trabajo=estado["trabajo"] + 1, tema=Path(nombre).stem, etapa="Preparando",
                                  pedidos=elegidos, listos=[], avisos=[], tiempos=[], duracion=0)
                    archivos.clear()
        if ocupado:
            return self.rechazar(409, "Ya hay una separación en marcha.")
        try:
            entrada = DATOS / f"_entrada{Path(nombre).suffix[:8]}"
            with open(entrada, "wb") as f:
                while falta:
                    bloque = self.rfile.read(min(falta, 1 << 20))
                    if not bloque:
                        raise ConnectionError("La canción no llegó completa.")
                    f.write(bloque)
                    falta -= len(bloque)
            if separa:
                RESULTADOS.mkdir(parents=True, exist_ok=True)
                carpeta = carpeta_nueva(Path(nombre).stem)
        except Exception as e:
            poner(fase="error" if separa else "libre", error=str(e))
            return self.rechazar(500, str(e))
        tarea, datos = (trabajar, (entrada, elegidos, carpeta, formato, q.get("calidad", ["normal"])[0])) if separa else (detectar, (entrada,))
        threading.Thread(target=tarea, args=datos, daemon=True).start()
        return self.responder({"trabajo": estado["trabajo"]})


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    # En Windows, reusar la dirección dejaría abrir dos copias a la vez
    allow_reuse_address = sys.platform != "win32"

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def cerrar_si_nadie_usa(servidor):
    """Instalado no hay ventana negra para cerrar: se apaga solo a los 15 minutos sin uso."""
    while True:
        time.sleep(30)
        if estado["fase"] not in ("trabajando", "detectando") and time.time() - ultimo_uso > 900:
            servidor.shutdown()
            return


def abrir_ventana():
    """Edge o Chrome en modo aplicación. Si no están, el navegador de siempre."""
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
        for programa in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            ruta = Path(os.environ.get(variable, "")) / programa
            if os.environ.get(variable) and ruta.exists():
                subprocess.Popen([str(ruta), f"--app={DIRECCION}", "--window-size=1240,860"])
                return
    webbrowser.open(DIRECCION)


def main():
    if INSTALADO:
        DATOS.mkdir(parents=True, exist_ok=True)
        for anterior in motor.ANTERIORES:      # la clave de la versión en ZIP
            previa = anterior.parent / CLAVE.name
            if not CLAVE.exists() and previa.is_file():
                CLAVE.write_bytes(previa.read_bytes())
        sys.stdout = sys.stderr = open(DATOS / "registro.txt", "w", encoding="utf-8", buffering=1)
    try:
        servidor = Servidor(("127.0.0.1", PUERTO), Pedido)
    except OSError:
        try:
            with urllib.request.urlopen(f"{DIRECCION}/estado", timeout=5) as r:
                if json.load(r).get("app") == "separador-stems":
                    return None if "--sin-ventana" in sys.argv else abrir_ventana()   # ya estaba abierto
        except (OSError, ValueError):
            pass
        sys.exit(f"Otro programa está usando el puerto {PUERTO}. Cerralo y probá de nuevo.")
    threading.Thread(target=buscar_placa, daemon=True).start()
    if INSTALADO:
        threading.Thread(target=cerrar_si_nadie_usa, args=(servidor,), daemon=True).start()
    print("AI Stem Separator en marcha.\nDejá esta ventana abierta mientras lo usás. Para salir, cerrala.")
    if "--sin-ventana" not in sys.argv:
        abrir_ventana()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
