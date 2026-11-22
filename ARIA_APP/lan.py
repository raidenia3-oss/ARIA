# -*- coding: utf-8 -*-
"""ARIA <-> ASAGI por WiFi (LAN) y Bluetooth, sin internet ni tokens.

Misma criptografia y misma clave que enlace.py (el CODIGO de enlace ya compartido).
Quien no tenga la clave NO puede hablar ni siquiera recibir respuesta: un dispositivo
ajeno es ignorado en silencio (esto es el "es mio / es ajeno" en la red).

  WiFi : UDP 47831 (descubrimiento: el celular pregunta, ARIA responde cifrado)
         TCP 47832 (una linea JSON cifrada por mensaje; respuesta cifrada)
  BT   : RFCOMM canal 4 (mismo protocolo de lineas), si el Python de Windows lo permite.

Solo biblioteca estandar. Corre en hilos dentro del proceso de ARIA (sin HTTP).
Uso:  srv = Servidor(clave, al_recibir); srv.iniciar()   /  srv.detener()
      al_recibir(carga: dict) -> dict   (la respuesta que vuelve al celular)
"""
from __future__ import annotations

import json
import os
import queue
import secrets
import socket
import threading
import time
from typing import Any, Callable, Dict, List, Optional

import enlace

PUERTO_UDP = 47831
PUERTO_TCP = 47832
CANAL_BT = 4
SAL_LAN = "6c616e2d7631" + "00" * 10        # fija: los dos lados parten solo de la clave
VENTANA_MS = 120_000                        # tolerancia de reloj / anti-repeticion
MAX_LINEA = 64 * 1024
PROTO_VERSION = 2                           # v2: añade cola push ARIA->ASAGI

YO = "aria"
OTRO = "asagi"


def claves_de(clave: str):
    return enlace.derivar(clave, SAL_LAN)


def sellar(claves, de: str, carga: Dict[str, Any]) -> str:
    ts = int(time.time() * 1000)
    mid = "%s-%d-%s" % (de, ts, secrets.token_hex(4))
    # Protocolo v2: añade campo 'v' en la carga para versión
    if isinstance(carga, dict) and "v" not in carga:
        carga = dict(carga, v=PROTO_VERSION)
    return json.dumps({"id": mid, "de": de, "ts": ts, "c": enlace.cifrar(claves, mid, de, ts, carga)},
                      separators=(",", ":"))


def ips_locales() -> List[str]:
    """IPv4 de esta PC en redes privadas (para que el celular, vía Bluetooth, sepa dónde llamar por WiFi)."""
    ips: List[str] = []
    try:
        t = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        t.connect(("10.255.255.255", 1)); ips.append(t.getsockname()[0]); t.close()
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return [i for i in ips if not i.startswith("127.") and not i.startswith("169.254.")][:6]


# ---------------------------------------------------------------- emparejar sin cable (como audifonos)
# Diffie-Hellman (RFC 3526, grupo 14, 2048 bits) con la biblioteca estandar. Los dos lados
# calculan la MISMA clave sin que viaje por la red. Codigo de 6 cifras para comprobar a ojo.
DH_P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F"
    "83655D23DCA3AD961C62F356208552BB9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6955817183995497CEA956AE515D2261898FA0510"
    "15728E5A8AACAA68FFFFFFFFFFFFFFFF", 16)
DH_G = 2
VENTANA_EMPAREJAR_S = 600            # tras arrancar ARIA, 10 min para (re)emparejar un celular


# ---------------------------------------------------------------- ¿es MI celular?
# .aria_mi_celular.json junto a este archivo. Campos (todos opcionales):
#   {"androidId": "...", "modelo": "...", "fabricante": "...", "nombre": "..."}
# - Si hay androidId: solo ese equipo (ID unico de Android para esta app).
# - Si no, pero hay modelo/fabricante/nombre: deben coincidir los que esten puestos.
# - Si el archivo no existe: el primer celular que se empareja queda registrado (como audifonos).
ARCH_MI_CEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".aria_mi_celular.json")


def _norm(x: Any) -> str:
    return str(x or "").strip().lower()


def mi_celular() -> Dict[str, Any]:
    try:
        with open(ARCH_MI_CEL, "r", encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def es_mi_celular(disp: Dict[str, Any]):
    reg = mi_celular()
    if not reg:
        return True, "primera vez"
    if reg.get("androidId"):
        return (_norm(reg["androidId"]) == _norm(disp.get("androidId")), "ID de equipo distinto")
    for k in ("modelo", "fabricante", "nombre"):
        if reg.get(k) and _norm(reg[k]) not in _norm(disp.get(k)) and _norm(disp.get(k)) not in _norm(reg[k]):
            return False, "%s distinto (%s)" % (k, disp.get(k) or "?")
    return True, "coincide"


def recordar_mi_celular(disp: Dict[str, Any]) -> None:
    """Completa el registro con lo que el celular informó (sin borrar lo que puso Daniel)."""
    reg = mi_celular()
    cambio = False
    for k in ("androidId", "modelo", "fabricante", "marca", "nombre", "android"):
        if disp.get(k) and not reg.get(k):
            reg[k] = str(disp[k])[:80]
            cambio = True
    if cambio:
        try:
            with open(ARCH_MI_CEL, "w", encoding="utf-8") as f:
                json.dump(reg, f, ensure_ascii=False, indent=1)
        except OSError:
            pass


def dh_par():
    a = secrets.randbits(256) | 1
    return a, pow(DH_G, a, DH_P)


def dh_clave(privado: int, publico_otro: int):
    """Devuelve (clave_enlace, codigo_6_cifras) a partir del secreto compartido."""
    import base64
    import hashlib
    if not (1 < publico_otro < DH_P - 1):
        raise ValueError("publico invalido")
    sec = pow(publico_otro, privado, DH_P).to_bytes(256, "big")
    h = hashlib.sha256(b"asagi-aria-par1" + sec).digest()
    clave = base64.b32encode(h[:15]).decode().lower()
    codigo = "%06d" % (int.from_bytes(hashlib.sha256(b"sas" + sec).digest()[:4], "big") % 1000000)
    return clave, codigo


def _exclusivo(s: socket.socket) -> None:
    """Windows: un solo dueño del puerto (si ARIA ya escucha, otro proceso falla limpio). Linux: reuse."""
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)  # type: ignore[attr-defined]
    else:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)


class Antirrepeticion:
    def __init__(self) -> None:
        self._vistos: Dict[str, int] = {}
        self._l = threading.Lock()

    def nuevo(self, mid: str, ts: int, ahora_ms: int) -> bool:
        if abs(ahora_ms - ts) > VENTANA_MS:
            return False
        with self._l:
            for k in [k for k, v in self._vistos.items() if ahora_ms - v > 2 * VENTANA_MS]:
                del self._vistos[k]
            if mid in self._vistos:
                return False
            self._vistos[mid] = ts
            return True


def abrir(claves, linea: str, anti: Antirrepeticion, de_esperado: str = OTRO) -> Optional[Dict[str, Any]]:
    """Devuelve la carga si es de un dispositivo con la clave, reciente y no repetido; si no, None."""
    try:
        m = json.loads(linea)
        if m.get("de") != de_esperado:
            return None
        mid, ts = str(m["id"]), int(m["ts"])
        carga = enlace.descifrar(claves, mid, de_esperado, ts, str(m["c"]))
        if carga is None or not anti.nuevo(mid, ts, int(time.time() * 1000)):
            return None
        return carga
    except Exception:
        return None


class Servidor:
    def __init__(self, clave: str, al_recibir: Callable[[Dict[str, Any]], Dict[str, Any]],
                 nombre: str = "ARIA", puerto_udp: int = PUERTO_UDP, puerto_tcp: int = PUERTO_TCP,
                 usar_bluetooth: bool = True) -> None:
        self.claves = claves_de(clave) if clave else None
        self.al_recibir = al_recibir
        self.inicio = time.time()
        self.al_emparejar: Optional[Callable[[str, str], None]] = None   # (clave, codigo) -> guardar
        self.nombre = nombre
        self.pu, self.pt = puerto_udp, puerto_tcp
        self.usar_bt = usar_bluetooth
        self.anti = Antirrepeticion()
        self._activo = threading.Event()
        self._socks: List[socket.socket] = []
        self.estado: Dict[str, Any] = {"wifi": False, "bluetooth": False, "ultimo": None}
        # Cola de mensajes push ARIA -> ASAGI (protocolo v2)
        self._push_queue: "queue.Queue[Dict[str, Any]]" = queue.Queue(maxsize=200)

    # ------------------------------------------------------------ WiFi
    def _udp(self) -> None:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        _exclusivo(s)
        s.bind(("", self.pu)); s.settimeout(1.0); self._socks.append(s)
        while self._activo.is_set():
            try:
                datos, dir_ = s.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            texto = datos.decode("utf-8", "ignore")
            if '"emparejar"' in texto:
                r = self._emparejar(texto)
                if r:
                    try:
                        s.sendto(r.encode(), dir_)
                    except OSError:
                        pass
                continue
            c = abrir(self.claves, texto, self.anti) if self.claves else None
            if c and c.get("t") == "hola":
                resp = sellar(self.claves, YO, self._aqui())
                try:
                    s.sendto(resp.encode(), dir_)
                except OSError:
                    pass                    # ajenos: ni una respuesta

    def _tcp(self) -> None:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _exclusivo(s)
        s.bind(("", self.pt)); s.listen(4); s.settimeout(1.0); self._socks.append(s)
        self.estado["wifi"] = True
        while self._activo.is_set():
            try:
                con, _ = s.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._atender, args=(con,), daemon=True).start()

    # ------------------------------------------------------------ comun
    def puede_emparejar(self) -> bool:
        return self.claves is None or (time.time() - self.inicio) < VENTANA_EMPAREJAR_S

    def _emparejar(self, texto: str) -> Optional[str]:
        """Celular nuevo en la red: si ARIA esta en ventana de emparejar, crean la clave juntos."""
        try:
            m = json.loads(texto)
            if m.get("t") != "emparejar" or not self.puede_emparejar():
                return None
            disp = m.get("disp") if isinstance(m.get("disp"), dict) else {}
            ok, motivo = es_mi_celular(disp)
            if not ok:
                return json.dumps({"t": "rechazado", "motivo": motivo})
            A = int(str(m["A"]), 16)
            b, B = dh_par()
            clave, codigo = dh_clave(b, A)
        except Exception:
            return None
        self.claves = claves_de(clave)
        self.anti = Antirrepeticion()
        recordar_mi_celular(disp)
        self.estado["emparejado"] = {"codigo": codigo, "nombre": str(m.get("nombre", "ASAGI"))[:40], "cuando": int(time.time())}
        if self.al_emparejar:
            try:
                self.al_emparejar(clave, codigo)
            except Exception:
                pass
        return json.dumps({"t": "emparejado", "B": format(B, "x"), "tcp": self.pt, "nombre": self.nombre, "ips": ips_locales()})

    def _aqui(self) -> Dict[str, Any]:
        return {"t": "aqui", "tcp": self.pt, "nombre": self.nombre, "ips": ips_locales(), "v": PROTO_VERSION}

    def _atender(self, con: socket.socket) -> None:
        try:
            con.settimeout(10.0)
            buf = b""
            while self._activo.is_set() and len(buf) < MAX_LINEA:
                trozo = con.recv(4096)
                if not trozo:
                    return
                buf += trozo
                while b"\n" in buf:
                    linea, buf = buf.split(b"\n", 1)
                    c = abrir(self.claves, linea.decode("utf-8", "ignore"), self.anti)
                    if c is None:
                        return              # ajeno o alterado: se corta sin decir nada
                    self.estado["ultimo"] = int(time.time())
                    if c.get("t") == "hola":          # por TCP o Bluetooth: dice donde esta en el WiFi
                        con.sendall((sellar(self.claves, YO, self._aqui()) + "\n").encode())
                        continue
                    if c.get("t") == "poll":          # protocolo v2: solicita mensajes push pendientes
                        pushes = []
                        try:
                            while True:
                                pushes.append(self._push_queue.get_nowait())
                        except queue.Empty:
                            pass
                        r = {"ok": True, "push": pushes} if pushes else {"ok": True}
                        con.sendall((sellar(self.claves, YO, r) + "\n").encode())
                        continue
                    try:
                        r = self.al_recibir(c) or {"ok": True}
                    except Exception as e:  # el manejador nunca tumba el enlace
                        r = {"ok": False, "error": str(e)[:120]}
                    con.sendall((sellar(self.claves, YO, r) + "\n").encode())
                # Enviar mensajes push pendientes (protocolo v2)
                try:
                    while True:
                        push = self._push_queue.get_nowait()
                        con.sendall((sellar(self.claves, YO, {"t": "push", **push}) + "\n").encode())
                except queue.Empty:
                    pass
        except OSError:
            pass
        finally:
            try:
                con.close()
            except OSError:
                pass

    # API pública: encola un mensaje push para enviar al celular en la próxima conexión
    def empujar(self, carga: Dict[str, Any]) -> bool:
        """Añade un mensaje a la cola de push (no bloqueante).
        Devuelve True si se encoló, False si la cola está llena.
        La carga debe ser un dict; se le añade t='push' si no tiene tipo."""
        if not isinstance(carga, dict):
            return False
        if "t" not in carga:
            carga = dict(carga, t="push")
        try:
            self._push_queue.put_nowait(carga)
            return True
        except queue.Full:
            return False

    def _bt(self) -> None:
        try:
            s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)  # type: ignore[attr-defined]
            s.bind((socket.BDADDR_ANY, CANAL_BT)); s.listen(2); s.settimeout(1.0)               # type: ignore[attr-defined]
        except Exception:
            return                          # este Python/Windows no da RFCOMM: queda solo WiFi
        self._socks.append(s); self.estado["bluetooth"] = True
        while self._activo.is_set():
            try:
                con, _ = s.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._atender, args=(con,), daemon=True).start()

    def iniciar(self) -> Dict[str, Any]:
        if self._activo.is_set():
            return self.estado
        self._activo.set()
        for f in (self._udp, self._tcp) + ((self._bt,) if self.usar_bt else ()):
            threading.Thread(target=f, daemon=True).start()
        time.sleep(0.3)
        return self.estado

    def detener(self) -> None:
        self._activo.clear()
        for s in self._socks:
            try:
                s.close()
            except OSError:
                pass
        self._socks = []
        self.estado.update({"wifi": False, "bluetooth": False})


# ---------------------------------------------------------------- cliente (para pruebas y para ARIA->ASAGI)
def descubrir(clave: str, direccion: str = "255.255.255.255", puerto: int = PUERTO_UDP,
              espera: float = 1.5) -> Optional[Dict[str, Any]]:
    claves = claves_de(clave)
    anti = Antirrepeticion()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1); s.settimeout(espera)
    try:
        s.sendto(sellar(claves, OTRO, {"t": "hola"}).encode(), (direccion, puerto))
        datos, dir_ = s.recvfrom(4096)
    except (socket.timeout, OSError):
        return None
    finally:
        s.close()
    c = abrir(claves, datos.decode("utf-8", "ignore"), anti, de_esperado=YO)
    return dict(c, host=dir_[0]) if c and c.get("t") == "aqui" else None


def enviar(clave: str, host: str, puerto: int, carga: Dict[str, Any], espera: float = 5.0) -> Optional[Dict[str, Any]]:
    """Cliente con el formato del CELULAR (de='asagi'); sirve de prueba del protocolo."""
    claves = claves_de(clave)
    try:
        with socket.create_connection((host, puerto), timeout=espera) as s:
            s.sendall((sellar(claves, OTRO, carga) + "\n").encode())
            buf = b""
            while b"\n" not in buf:
                t = s.recv(4096)
                if not t:
                    return None
                buf += t
        return abrir(claves, buf.split(b"\n", 1)[0].decode(), Antirrepeticion(), de_esperado=YO)
    except OSError:
        return None


# ---------------------------------------------------------------- consola
import os

ARCH_CLAVE = os.path.join(os.path.expanduser("~"), ".aria_lan_clave")


def guardar_clave(clave: str) -> None:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".aria_lan_clave"), "w", encoding="utf-8") as f:
        f.write(clave)


def clave_guardada() -> str:
    """1) .aria_lan_clave junto a este archivo, 2) la del script USB en el home, 3) la del enlace ENL1."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".aria_lan_clave"), "r", encoding="utf-8") as f:
            c = f.read().strip().lower()
            if c.startswith("lan1-"):
                c = c[5:]
            if c:
                return c
    except OSError:
        pass
    try:
        with open(ARCH_CLAVE, "r", encoding="utf-8") as f:
            c = f.read().strip()
            if c:
                return c
    except OSError:
        pass
    try:
        return enlace.cfg().get("clave", "")
    except Exception:
        return ""


def _main(argv: List[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "escuchar"
    if cmd == "vincular" and len(argv) > 2:
        cod = argv[2].strip()
        clave = cod[5:] if cod.upper().startswith("LAN1-") else (cod.split("-")[-1] if cod.upper().startswith("ENL1-") else "")
        if not clave:
            print("Codigo no valido. Usa el LAN1-... que muestra ASAGI con 'enlace pc'.")
            return 2
        with open(ARCH_CLAVE, "w", encoding="utf-8") as f:
            f.write(clave.lower())
        print("Vinculado. Ahora: python lan.py escuchar")
        return 0
    if cmd == "escuchar":
        clave = clave_guardada()
        if not clave:
            print("Sin clave aun: abre ASAGI con WiFi y se emparejan solas.")

        def al_recibir(c: Dict[str, Any]) -> Dict[str, Any]:
            print("[ASAGI]", c.get("t"), c.get("texto", ""))
            return {"ok": True, "recibido": True}

        srv = Servidor(clave, al_recibir)

        def _par(k: str, cod: str) -> None:
            guardar_clave(k)
            print("Emparejada con ASAGI. Codigo:", cod)
        srv.al_emparejar = _par
        est = srv.iniciar()
        print("ARIA escuchando. WiFi:", est["wifi"], "| Bluetooth:", est["bluetooth"], "(Ctrl+C para salir)")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            srv.detener()
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    import sys
    raise SystemExit(_main(sys.argv))
