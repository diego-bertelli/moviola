# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Las carpetas de partida del selector de archivos en la PC (motor/carpetas.py), sin ventana.

Uso:  python -I pruebas/prueba_carpetas.py

En Windows se comprueba contra la PC de verdad (que estén las carpetas del usuario y los discos, y ninguna unidad de red); en
Linux, contra una carpeta personal armada para la prueba, con ~/.config/user-dirs.dirs en castellano. Lo del otro sistema se
anota como «no corre acá».
"""

import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
TMP = tempfile.mkdtemp(prefix="prueba-carpetas-")

fallos = []


def ok(cond, etiqueta, extra=""):
    print(("  OK    " if cond else "  FALLA ") + etiqueta + (f"   {extra}" if extra else ""), flush=True)
    if not cond:
        fallos.append(etiqueta)


def salida_de_fotos():
    """La carpeta donde el modo Fotos guarda si no se elige otra (aerografo/servidor.py)."""
    os.environ.pop("AEROGRAFO_SALIDA", None)
    if os.path.join(RAIZ, "aerografo") not in sys.path:
        sys.path.append(os.path.join(RAIZ, "aerografo"))
    import servidor
    return servidor.Estado().salida


def main():
    if os.name == "nt":
        from motor import carpetas
        from motor.proyecto import es_ruta_de_red
        lista = carpetas.de_partida()
        nombres = [n for n, _ in lista]
        print("  DATO  " + str(lista))
        ok(all(os.path.isdir(r) for _, r in lista), "cada carpeta de partida existe")
        ok(not any(es_ruta_de_red(r) for _, r in lista), "ninguna es de red")
        ok("Documentos" in nombres and "Descargas" in nombres, "están las del usuario que da Windows (Documentos, Descargas)", str(nombres))
        ok(any(len(n) >= 2 and n[1] == ":" for n in nombres), "y los discos, con su letra", str(nombres))
        ok(len({os.path.normcase(r) for _, r in lista}) == len(lista), "sin repetir")
        conmas = carpetas.de_partida([("Carpeta del proyecto", TMP), ("No existe", os.path.join(TMP, "nada")), ("Vacía", "")])
        ok(("Carpeta del proyecto" in [n for n, _ in conmas]) and "No existe" not in [n for n, _ in conmas], "las de más se suman si existen")
        ok(carpetas._carpeta_conocida("00000000-0000-0000-0000-000000000000") is None, "una carpeta conocida que no existe da None, no falla")
        ok(carpetas.del_usuario("Imágenes") == dict(lista).get("Imágenes") or os.path.samefile(carpetas.del_usuario("Imágenes"), dict(lista)["Imágenes"]),
           "del_usuario da la misma carpeta «Imágenes» que muestra el selector", str(carpetas.del_usuario("Imágenes")))
        # con OneDrive, «Imágenes» no está en la carpeta personal: Windows dice dónde
        nube = os.path.join(TMP, "OneDrive", "Imágenes")
        os.makedirs(nube)
        real_ck = carpetas._carpeta_conocida
        try:
            carpetas._carpeta_conocida = lambda guid: nube
            ok(carpetas.del_usuario("Imágenes") == nube, "si «Imágenes» está en OneDrive, es esa")
            ok(salida_de_fotos() == os.path.join(nube, "Aerografo"), "y Fotos guarda ahí", salida_de_fotos())
            carpetas._carpeta_conocida = lambda guid: "\\\\servidor\\imagenes"
            ok(carpetas.del_usuario("Imágenes") is None, "una de la red no se usa (ni se la toca)")
        finally:
            carpetas._carpeta_conocida = real_ck
    # la parte de Linux (user-dirs.dirs en castellano) se corre en cualquier sistema: lee archivos y no llama a nada del sistema
    casa = os.path.join(TMP, "casa")
    for d in ("Escritorio", "Vídeos", "Descargas", "Música"):
        os.makedirs(os.path.join(casa, d))
    os.makedirs(os.path.join(casa, ".config"))
    with open(os.path.join(casa, ".config", "user-dirs.dirs"), "w", encoding="utf-8") as f:
        f.write('# comentario\nXDG_DESKTOP_DIR="$HOME/Escritorio"\nXDG_VIDEOS_DIR="$HOME/Vídeos"\nXDG_DOWNLOAD_DIR="$HOME/Descargas"\n'
                'XDG_MUSIC_DIR="$HOME/Música"\nXDG_PICTURES_DIR="$HOME/Imágenes"\nXDG_DOCUMENTS_DIR="$HOME"\nXDG_RARO="no es ruta"\n')
    os.environ["HOME"] = casa
    os.environ["USERPROFILE"] = casa
    os.environ.pop("XDG_CONFIG_HOME", None)
    from motor import carpetas
    lista = carpetas._linux()
    nombres = [n for n, _ in lista]
    ok(nombres[0] == "Carpeta personal", "Linux: la carpeta personal va primero", str(nombres))
    ok(set(nombres) >= {"Escritorio", "Videos", "Descargas", "Música"}, "las del usuario, aunque se llamen «Vídeos» en el disco", str(nombres))
    ok("Imágenes" not in [n for n, _ in carpetas.de_partida() if os.name != "nt"] and "Documentos" not in nombres,
       "una que es la personal misma no se repite")
    ok(os.path.basename(dict(lista)["Videos"]) == "Vídeos", "y la ruta es la real, con su nombre")
    ok(carpetas._user_dirs(os.path.join(TMP, "no-hay")) == {}, "sin user-dirs.dirs no falla")
    if os.name != "nt":
        # Fotos guardaba en ~/Pictures, escrito a mano: en un Linux en castellano la foto no aparecía en «Imágenes»
        ok(carpetas.del_usuario("Videos") == os.path.join(casa, "Vídeos"), "del_usuario: la carpeta con su nombre de verdad")
        ok(carpetas.del_usuario("Documentos") is None and carpetas.del_usuario("Imágenes") is None, "la que es la personal misma, o no existe, no")
        ok(salida_de_fotos() == os.path.join(casa, "Pictures", "Aerografo"), "sin «Imágenes», Fotos guarda en Pictures, como antes", salida_de_fotos())
        os.makedirs(os.path.join(casa, "Imágenes"))
        ok(salida_de_fotos() == os.path.join(dict(carpetas._linux())["Imágenes"], "Aerografo"), "Fotos guarda en la «Imágenes» que muestra el selector", salida_de_fotos())
        os.environ["AEROGRAFO_SALIDA"] = os.path.join(TMP, "telefono")
        import servidor
        ok(servidor.Estado().salida == os.path.join(TMP, "telefono"), "y en el teléfono, donde dice su arranque")
        del os.environ["AEROGRAFO_SALIDA"]
        os.rmdir(os.path.join(casa, "Imágenes"))
    # lo montado por la red no entra (se lee un /proc/self/mounts de mentira: corre en cualquier sistema)
    mnt = os.path.join(TMP, "mnt")
    for d in ("disco", "nas", "nube sshfs", "usb", "atajo-al-nas-destino", ".oculta", "nube rclone", "bucket", "gcs"):
        os.makedirs(os.path.join(mnt, d))
    afuera = os.path.join(TMP, "afuera-nas")
    os.makedirs(afuera)
    enlace = os.path.join(mnt, "atajo")
    try:
        os.symlink(afuera, enlace)
        con_enlace = True
    except OSError:
        con_enlace = False                                           # Windows sin privilegio para enlaces simbólicos
    real = lambda p: os.path.realpath(p).replace("\\", "/")           # noqa: E731
    lineas = ["/dev/sda1 / ext4 rw 0 0",
              "//servidor/pelis %s cifs rw 0 0" % real(os.path.join(mnt, "nas")),
              "usuario@host:/datos %s fuse.sshfs rw 0 0" % real(os.path.join(mnt, "nube sshfs")).replace(" ", "\\040"),
              "servidor:/export %s nfs4 rw 0 0" % real(afuera),
              "drive: %s fuse.rclone rw,nosuid,nodev 0 0" % real(os.path.join(mnt, "nube rclone")).replace(" ", "\\040"),
              "s3fs %s fuse.s3fs rw 0 0" % real(os.path.join(mnt, "bucket")),
              "gcsfuse %s fuse.gcsfuse rw 0 0" % real(os.path.join(mnt, "gcs")),
              "mergerfs %s fuse.mergerfs rw 0 0" % real(os.path.join(mnt, "disco")),
              "/dev/sdb1 %s vfat rw 0 0" % real(os.path.join(mnt, "usb")),
              "tmpfs /run tmpfs rw 0 0",
              "malformada",
              "//otro/recurso / cifs rw 0 0"]                         # un montaje de red en «/»: no se toma por todo el disco
    falso = os.path.join(TMP, "mounts")
    with open(falso, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    de_red = carpetas._montajes_de_red(falso)
    ok(de_red == [real(os.path.join(mnt, "nas")), real(os.path.join(mnt, "nube sshfs")), real(afuera), real(os.path.join(mnt, "nube rclone")),
                  real(os.path.join(mnt, "bucket")), real(os.path.join(mnt, "gcs")), "/"],
       "se leen los montajes de red (cifs, sshfs, nfs4, rclone, s3fs, gcsfuse), con el espacio escapado como \\040, y no los de disco, tmpfs ni mergerfs (local)", str(de_red))
    nombres = [n for n, _ in carpetas._linux(bases=[mnt], montajes=falso)]
    esperados = {"disco", "usb", "atajo-al-nas-destino"}
    ok("nas" not in nombres and "nube sshfs" not in nombres, "lo montado por red (cifs, sshfs) no aparece entre las carpetas de partida", str(nombres))
    ok(not {"nube rclone", "bucket", "gcs"} & set(nombres), "ni lo de rclone, s3fs y gcsfuse (las nubes montadas)", str(nombres))
    if con_enlace:
        ok("atajo" not in nombres, "ni un atajo que lleva a un montaje de red", str(nombres))
    ok(set(nombres) >= esperados and ".oculta" not in nombres, "y lo demás (discos, un pendrive) sí; las ocultas no", str(nombres))
    ok(carpetas._montajes_de_red(os.path.join(TMP, "no-hay")) == [] and carpetas._es_de_red("/mnt/x", ["/"]) is False,
       "sin /proc/self/mounts no falla (otro sistema), y un montaje de red en «/» no deja a todo el disco afuera")
    ok("disco" in [n for n, _ in carpetas._linux(bases=[mnt], montajes=os.path.join(TMP, "no-hay"))], "sin poder leer los montajes, no se saca nada")
    print("  (lo de Windows no corre en este sistema)" if os.name != "nt" else "  (los discos y las carpetas conocidas de Linux no corren en Windows; sí su lector de user-dirs.dirs)")


try:
    main()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print()
print("TODO BIEN" if not fallos else "FALLARON: " + ", ".join(fallos))
sys.exit(1 if fallos else 0)
