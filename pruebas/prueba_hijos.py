# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Los programas que lanza Moviola y sus carpetas temporales cuando Moviola se corta de golpe (auditoría, L5).

- Las carpetas moviola-<tipo>-<pid>-* de una Moviola que ya no está se borran al arrancar; las de una que sigue abierta, y las
  recién creadas, no.
- En Linux: un programa lanzado con motor.popen muere si Moviola muere de golpe (kill -9), y NO muere cuando termina el hilo que
  lo lanzó (PR_SET_PDEATHSIG mira el hilo: por eso se lanzan desde un hilo fijo). En Windows eso lo hace el Job Object.

Uso:  python -I pruebas/prueba_hijos.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
import motor  # noqa: E402

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def pid_muerto():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def vivo(pid):
    return motor._proceso_vivo(pid)


def main():
    print("=== 1. el nombre de lo temporal lleva el proceso ===")
    ok(motor.prefijo_temporal("export") == "moviola-export-%d-" % os.getpid(), "moviola-<tipo>-<pid>-")

    print("=== 2. se borra lo que quedó de una Moviola que ya no está ===")
    tmp = tempfile.mkdtemp(prefix="prueba-hijos-")
    try:
        muerto = pid_muerto()
        viejo = time.time() - 3600

        def crear(nombre, carpeta=True, edad=viejo):
            ruta = os.path.join(tmp, nombre)
            if carpeta:
                os.makedirs(os.path.join(ruta, "adentro"))
                open(os.path.join(ruta, "adentro", "x.mkv"), "wb").write(b"x")
            else:
                open(ruta, "wb").write(b"x")
            os.utime(ruta, (edad, edad))
            return ruta
        huerfana = crear("moviola-export-%d-abc" % muerto)
        grafo = crear("moviola-grafo-%d-abc.txt" % muerto, carpeta=False)
        mia = crear("moviola-export-%d-abc" % os.getpid())
        reciente = crear("moviola-voz-%d-abc" % muerto, edad=time.time())
        ajena = crear("otra-cosa-%d" % muerto)
        n = motor.limpiar_temporales_huerfanos(tmp)
        ok(not os.path.exists(huerfana) and not os.path.exists(grafo), "borra la carpeta y el archivo de un proceso que no existe")
        ok(n == 2, "y cuenta lo que borró", str(n))
        ok(os.path.isdir(mia), "deja las de la Moviola que está abierta")
        ok(os.path.isdir(reciente), "deja las recién creadas (podrían ser de una Moviola que recién arranca)")
        ok(os.path.isdir(ajena), "no toca lo que no es de Moviola")
        ok(vivo(os.getpid()) and not vivo(muerto), "sabe qué proceso está vivo")
        ok(motor.limpiar_temporales_huerfanos(os.path.join(tmp, "no-existe")) == 0, "sin la carpeta no revienta")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=== 3. los programas mueren con Moviola ===")
    if not sys.platform.startswith("linux"):
        ok(motor._atar_a_moviola() is None, "fuera de Linux no se usa prctl (Windows: Job Object)")
    else:
        atar = motor._atar_a_moviola()
        ok(isinstance(atar, list) and "--pdeathsig" in atar and os.path.isabs(atar[0]),
           "en Linux se ata con PR_SET_PDEATHSIG (setpriv, sin preexec_fn)", repr(atar))
        import inspect
        ok("preexec_fn" not in inspect.getsource(motor.popen),
           "popen no usa preexec_fn (con hilos vivos puede colgar al hijo antes de arrancar)")
        # el hilo que lanzó el programa termina: el programa tiene que seguir
        caja = {}
        h = threading.Thread(target=lambda: caja.update(p=motor.popen(["sleep", "30"])))
        h.start()
        h.join()
        time.sleep(0.5)
        ok(caja["p"].poll() is None, "no muere cuando termina el hilo que lo lanzó")
        caja["p"].kill()
        caja["p"].wait()
        # una «Moviola» que lanza un programa y muere de golpe
        guion = ("import sys, time; sys.path.insert(0, %r); import motor; p = motor.popen(['sleep', '60']); "
                 "print(p.pid, flush=True); time.sleep(60)" % RAIZ)
        padre = subprocess.Popen([sys.executable, "-I", "-c", guion], stdout=subprocess.PIPE)
        hijo = int(padre.stdout.readline())
        ok(vivo(hijo), "el programa arrancó")
        # El aviso «morí con mi padre» lo pone setpriv, y recién después se convierte en el programa. Matar a «Moviola» antes
        # de eso (pasa con la máquina cargada) no prueba nada: se espera a que el programa sea el programa.
        for _ in range(50):
            try:
                if open("/proc/%d/comm" % hijo).read().strip() == "sleep":
                    break
            except OSError:
                break
            time.sleep(0.1)
        padre.kill()
        padre.wait()
        for _ in range(50):
            if not vivo(hijo) or open("/proc/%d/stat" % hijo).read().split()[2] == "Z":
                break
            time.sleep(0.1)
        try:
            estado = open("/proc/%d/stat" % hijo).read().split()[2]
        except OSError:
            estado = "no está"
        ok(estado in ("no está", "Z"), "si Moviola muere de golpe (kill -9), el programa también", estado)

    print()
    print("TODO BIEN" if not fallos else "FALLARON %d: %s" % (len(fallos), ", ".join(fallos)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
