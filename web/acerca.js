/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — «Acerca de»
   Version, quien lo hizo, la licencia y que herramientas hay en esta computadora (FFmpeg, whisper, yt-dlp). Se abre con el boton «i» del
   encabezado, con el enlace de la pantalla de inicio o con F1. Se carga antes de texto.js y usa su estado (llamar, avisar...).
   ============================================================ */
'use strict';

const ac = {
  dlg:        $('dlg-acerca'),
  abrirBarra: $('btn-acerca'),
  abrirInicio: $('btn-acerca-inicio'),
  version:    $('ac-version'),
  descripcion: $('ac-descripcion'),
  autores:    $('ac-autores'),
  licencia:   $('ac-licencia'),
  garantia:   $('ac-garantia'),
  herramientas: $('ac-herramientas'),
  componentes: $('ac-componentes'),
  error:      $('ac-error'),
  idioma:     $('ac-idioma'),
  ver:        $('ac-licencia-ver'),
  cerrar:     $('ac-cerrar')
};

function errorAc(texto) {
  ac.error.hidden = !texto;
  ac.error.textContent = texto || '';
}

async function abrirAcerca() {
  if (ac.dlg.open) return;
  let d;
  try { d = await llamar('acerca_de'); } catch (e) { d = { error: 'No pude leer los datos del programa.' }; }
  if (!d || d.error) { avisar((d && d.error) || 'No pude leer los datos del programa.', 'ojo'); return; }
  ac.version.textContent = 'Versión ' + d.version + ' · ' + d.anio;
  ac.descripcion.textContent = d.descripcion;
  ac.autores.textContent = d.autores;
  ac.licencia.textContent = d.licencia;
  ac.garantia.textContent = d.garantia;
  ac.herramientas.textContent = '';
  d.herramientas.forEach((h) => {
    const li = document.createElement('li');
    li.className = 'ac__item ac__item--' + (h.hay ? 'si' : 'no');
    const marca = document.createElement('span');
    marca.className = 'ac__marca';
    marca.textContent = h.hay ? '✓' : '–';
    marca.setAttribute('aria-label', h.hay ? 'Está instalado' : 'No está instalado');
    const nombre = document.createElement('b');
    nombre.textContent = h.nombre;
    const detalle = document.createElement('small');
    detalle.textContent = h.detalle;
    li.appendChild(marca);
    li.appendChild(nombre);
    li.appendChild(detalle);
    ac.herramientas.appendChild(li);
  });
  ac.componentes.textContent = d.componentes.map((c) => window.t(c.nombre) + ' (' + window.t(c.licencia) + ')').join(' · ');
  llenarIdiomas(ac.idioma);
  pintarSelector();
  errorAc('');
  // en el teléfono: el botón para bajar las funciones de IA (modelos.js). En la computadora las instala el instalador.
  const bajar = $('ac-bajar');
  bajar.hidden = true;
  llamar('modelos_estado').then((r) => { bajar.hidden = !(r && r.disponible); }).catch(() => {});
  ac.dlg.showModal();
  ac.cerrar.focus();
}

function cerrarAcerca() { if (ac.dlg.open) ac.dlg.close(); }

async function verLicencia() {
  errorAc('');
  let r;
  try { r = await llamar('acerca_licencia'); } catch (e) { r = { error: 'No pude abrir la licencia.' }; }
  if (r && r.error) errorAc(r.error);
  // en el teléfono no hay otra app que la abra: se lee acá mismo (otro toque la esconde)
  const pre = $('ac-licencia-texto');
  if (r && typeof r.texto === 'string') { pre.textContent = r.texto; pre.hidden = !pre.hidden; if (!pre.hidden) pre.scrollIntoView({ block: 'nearest' }); }
}

/* el idioma: se elige en la pantalla de inicio o acá; se guarda y la página se vuelve a cargar (el proyecto abierto sigue en el
   programa y vuelve igual) */
function llenarIdiomas(lista) {
  if (lista.options.length) return;
  (window.idiomasDisponibles || []).forEach((i) => {
    const op = document.createElement('option');
    op.value = i.codigo;
    op.textContent = i.nombre;
    op.lang = i.codigo;
    lista.appendChild(op);
  });
  lista.value = window.idiomaActual || 'es-AR';
}

async function cambiarIdioma(lista, mostrarError) {
  const codigo = lista.value;
  if (codigo === window.idiomaActual) return;
  lista.disabled = true;
  let r;
  try { r = await llamar('idioma_elegir', [codigo]); } catch (e) { r = { error: 'No pude guardar el idioma.' }; }
  if (r && r.error) {
    lista.disabled = false;
    lista.value = window.idiomaActual || 'es-AR';
    mostrarError(r.error);
    return;
  }
  location.reload();
}

ac.idioma.addEventListener('change', () => cambiarIdioma(ac.idioma, errorAc));
llenarIdiomas($('ini-idioma'));
$('ini-idioma').addEventListener('change', () => cambiarIdioma($('ini-idioma'), (e) => avisar(e, 'ojo')));

/* el selector de archivos (solo en la PC): el de Moviola, con miniaturas, o siempre el del sistema */
async function pintarSelector() {
  const fila = $('ac-selector-fila');
  fila.hidden = true;
  try {
    const r = await llamar('selector_preferencia');
    if (!r || !r.hay) return;
    $('ac-selector').checked = !!r.sistema;
    fila.hidden = false;
  } catch (e) { /* sin ese dato: la casilla no se muestra */ }
}

$('ac-selector').addEventListener('change', async (ev) => {
  let r;
  try { r = await llamar('selector_preferencia', [ev.target.checked]); } catch (e) { r = { error: 'No pude guardar el ajuste.' }; }
  if (r && r.error) { errorAc(r.error); ev.target.checked = !ev.target.checked; }
});

[ac.abrirBarra, ac.abrirInicio].forEach((b) => b.addEventListener('click', () => { abrirAcerca(); b.blur(); }));
ac.cerrar.addEventListener('click', cerrarAcerca);
ac.ver.addEventListener('click', verLicencia);

// F1 abre y cierra; con el dialogo abierto no llega ninguna otra tecla a los atajos.
window.addEventListener('keydown', (e) => {
  if (e.key === 'F1') {
    e.preventDefault();
    e.stopImmediatePropagation();
    if (ac.dlg.open) cerrarAcerca(); else abrirAcerca();
    return;
  }
  if (ac.dlg.open) e.stopImmediatePropagation();
}, true);
