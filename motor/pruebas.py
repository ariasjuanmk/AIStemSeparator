# -*- coding: utf-8 -*-
"""Pruebas del manejo de archivos. Se corren en Windows, que es más estricto que Linux."""
import functools
import hashlib
import http.server
import os
import tempfile
import threading
from pathlib import Path

base = Path(tempfile.mkdtemp())
os.environ["AISTEMS_DATOS"] = str(base / "datos")
import motor  # noqa: E402

contenido = os.urandom(9_000_000)
sha = hashlib.sha256(contenido).hexdigest()
for carpeta in ("previa/sw", "web"):
    (base / carpeta).mkdir(parents=True)
    (base / carpeta / "modelo.ckpt").write_bytes(contenido)
motor.ANTERIORES = [base / "previa"]


class Callado(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Callado, directory=base / "web"))
threading.Thread(target=servidor.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{servidor.server_port}/modelo.ckpt"

copiado = motor.bajar("http://127.0.0.1:1/no-existe", motor.MODELOS / "sw" / "modelo.ckpt", sha)
assert copiado.read_bytes() == contenido, "no copió el modelo de la versión anterior"

(base / "previa/sw/roto.ckpt").write_bytes(b"incompleto")
(base / "web/roto.ckpt").write_bytes(contenido)
bajado = motor.bajar(url.replace("modelo", "roto"), motor.MODELOS / "sw" / "roto.ckpt", sha)
assert bajado.read_bytes() == contenido, "no volvió a bajar un modelo anterior dañado"

nuevo = motor.bajar(url, motor.MODELOS / "otro" / "modelo.ckpt", sha)
assert nuevo.read_bytes() == contenido, "no bajó el modelo"
assert not list(motor.MODELOS.rglob("*.part")), "quedaron descargas a medias"
print("Archivos: todo bien")
