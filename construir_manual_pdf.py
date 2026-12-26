# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""Arma el manual en PDF, en castellano y en inglés: docs/MANUAL.md y docs/MANUAL.en.md -> HTML para imprimir -> PDF con Microsoft
Edge sin ventana (--headless).

    python construir_manual_pdf.py            # deja dist/Manual-de-Moviola-<versión>.pdf y dist/Moviola-Manual-<versión>-EN.pdf
    python construir_manual_pdf.py CARPETA    # los deja en CARPETA

Solo Windows (usa el Edge que trae el sistema). Necesita el paquete markdown (pip install markdown).
Los enlaces internos se revisan: si alguno no tiene destino, lo dice."""
import os, re, subprocess, sys, tempfile
import markdown
from markdown.extensions.toc import slugify_unicode

RAIZ = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(RAIZ, "docs")
VERSION = re.search(r"^VERSION = '([^']+)'", open(os.path.join(RAIZ, "api", "base.py"), encoding="utf-8").read(), re.M).group(1)
CARPETA = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "dist"))
# (texto, PDF, idioma, título, id del índice)
MANUALES = (("MANUAL.md", "Manual-de-Moviola-%s.pdf", "es", "Manual de Moviola", "índice"),
            ("MANUAL.en.md", "Moviola-Manual-%s-EN.pdf", "en", "Moviola User Manual", "contents"))

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
:root { --violeta: #5B4BC4; --violeta-claro: #EEEBFF; --coral: #E8553F; --tinta: #1E1B2E; --gris: #5E5A70; --borde: #DDD9EA; }
html { font-family: "Segoe UI", "Segoe UI Variable Text", Arial, sans-serif; font-size: 10.5pt; line-height: 1.5; color: var(--tinta); }
body { margin: 0; }
h1 { font-size: 30pt; line-height: 1.1; margin: 0 0 6mm; color: var(--violeta); letter-spacing: -.02em; }
h2 { font-size: 17pt; color: var(--violeta); margin: 0 0 4mm; padding-bottom: 2mm; border-bottom: 2px solid var(--coral);
     break-before: page; letter-spacing: -.01em; }
h3 { font-size: 12.5pt; color: var(--tinta); margin: 6mm 0 2mm; }
p, li { orphans: 3; widows: 3; }
a { color: var(--violeta); text-decoration: none; }
strong { color: #141122; }
code { font-family: "Cascadia Mono", Consolas, monospace; font-size: 9pt; background: var(--violeta-claro); padding: 0 3px; border-radius: 3px; }
pre { background: var(--violeta-claro); padding: 3mm 4mm; border-radius: 4px; break-inside: avoid; }
pre code { padding: 0; background: none; }
blockquote { margin: 4mm 0; padding: 2mm 4mm; border-left: 3px solid var(--coral); background: #FFF4F1; color: #3A3346; break-inside: avoid; }
blockquote p { margin: 1mm 0; }
table { border-collapse: collapse; width: 100%; margin: 3mm 0 5mm; font-size: 9.5pt; break-inside: auto; }
th { text-align: left; background: var(--violeta); color: white; font-weight: 600; padding: 1.6mm 2.4mm; }
td { padding: 1.6mm 2.4mm; border-bottom: 1px solid var(--borde); vertical-align: top; }
tr { break-inside: avoid; }
img { display: block; max-width: 100%; margin: 3mm auto 5mm; border: 1px solid var(--borde); border-radius: 4px; break-inside: avoid; }
ol, ul { padding-left: 6mm; }
.portada { height: 245mm; display: flex; flex-direction: column; justify-content: center; }
.portada img { width: 34mm; border: 0; margin: 0 0 8mm; }
.portada .sub { font-size: 14pt; color: var(--gris); margin: 0 0 10mm; }
"""

edge = next((p for p in (os.path.join(os.environ.get(v, ""), "Microsoft", "Edge", "Application", "msedge.exe")
             for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")) if os.path.isfile(p)), None)
if not edge:
    sys.exit("No encontré Microsoft Edge: hace falta para imprimir el PDF.")


def armar(texto, pdf, idioma, titulo, indice):
    trabajo = tempfile.mkdtemp(prefix="moviola-manual-")
    tmp = os.path.join(trabajo, "manual.html")
    salida = os.path.join(CARPETA, pdf % VERSION)
    md = open(os.path.join(DOCS, texto), encoding="utf-8").read()
    cuerpo = markdown.markdown(md, extensions=["tables", "fenced_code", "toc", "sane_lists"],
                               extension_configs={"toc": {"slugify": slugify_unicode}})
    # imágenes con ruta absoluta (el html vive en otra carpeta)
    cuerpo = re.sub(r'src="manual/', 'src="file:///' + DOCS.replace("\\", "/") + '/manual/', cuerpo)
    # cada capítulo (h2) empieza en página nueva, salvo el índice que sigue a la portada
    cuerpo = cuerpo.replace("<hr />", "")
    # la portada: el h1 y los párrafos hasta el índice, con el logo
    partes = cuerpo.split('<h2 id="%s">' % indice, 1)
    portada = partes[0].replace("<h1", '<img src="file:///%s/web/logo-256.png" alt=""><h1' % RAIZ.replace("\\", "/"), 1)
    html = ("<!DOCTYPE html><html lang='%s'><head><meta charset='utf-8'><title>%s</title><style>%s</style></head>"
            "<body><section class='portada'>%s</section><h2 id='%s'>%s</body></html>") % (idioma, titulo, CSS, portada, indice, partes[1])
    open(tmp, "w", encoding="utf-8").write(html)

    # enlaces internos que no tienen destino
    ids = set(re.findall(r'id="([^"]+)"', html)) | set(re.findall(r"id='([^']+)'", html))
    rotos = [h for h in re.findall(r'href="#([^"]+)"', html) if h not in ids]
    if rotos:
        print("Enlaces internos sin destino en %s:" % texto, rotos)

    perfil = os.path.join(trabajo, "edge")            # un perfil aparte: no toca el Edge de quien lo corre
    subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + perfil,
                    "--no-pdf-header-footer", "--print-to-pdf=" + salida, "file:///" + tmp.replace("\\", "/")],
                   check=True, timeout=120)
    print("Listo: %s  (%.1f MB)" % (salida, os.path.getsize(salida) / 1e6))


os.makedirs(CARPETA, exist_ok=True)
for manual in MANUALES:
    armar(*manual)
