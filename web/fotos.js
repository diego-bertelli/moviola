/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — video con fotos (fase 21).
   «Video con fotos» (pantalla de inicio): se eligen las fotos, el formato, cuánto dura cada una, el fondo, la transición y el
   zoom lento. El motor prepara el video de cada foto en segundo plano (fotos_iniciar / fotos_estado: motor/fotos.py) y
   después arma el proyecto (fotos_abrir), que se abre como cualquier video.
   Una foto suelta también se abre con «Editar un video» o soltándola en la ventana, y se suma a un proyecto con
   «Agregar videos o fotos…»: eso lo resuelve el motor solo.
   ============================================================ */
'use strict';

const fo = {
  dlg: $('dlg-fotos'),
  boton: $('btn-fotos'),
  cuantas: $('fo-cuantas'),
  campos: $('fo-campos'),
  formato: $('fo-formato'),
  segundos: $('fo-segundos'),
  segundosValor: $('fo-segundos-valor'),
  fondo: $('fo-fondo'),
  transicion: $('fo-transicion'),
  zoom: $('fo-zoom'),
  progreso: $('fo-progreso'),
  progresoTexto: $('fo-progreso-texto'),
  barra: $('fo-barra'),
  error: $('fo-error'),
  cancelar: $('fo-cancelar'),
  armar: $('fo-armar'),
  rutas: [],
  trabajando: false,
  sondeo: 0
};

const EXT_FOTOS = ['jpg', 'jpeg', 'png', 'bmp', 'gif', 'tif', 'tiff', 'webp'];   // las de motor/fotos.py

function esFotoPorNombre(ruta) {
  const m = /\.([^.\\/]+)$/.exec(String(ruta));
  return !!m && EXT_FOTOS.includes(m[1].toLowerCase());
}

/* «3 fotos y 2 videos», «una foto», «un video». */
function cuantasFotosYVideos(rutas) {
  const f = rutas.filter(esFotoPorNombre).length, v = rutas.length - f;
  const parte = (n, uno, varios) => n === 1 ? uno : n + ' ' + varios;
  const partes = [];
  if (f) partes.push(parte(f, 'una foto', 'fotos'));
  if (v) partes.push(parte(v, 'un video', 'videos'));
  return partes.join(' y ');
}

function textoSegundosFotos() {
  fo.segundosValor.textContent = String(Number(fo.segundos.value)).replace('.', ',') + ' s';
}

function errorFotos(texto) {
  fo.error.textContent = texto || '';
  fo.error.hidden = !texto;
}

function modoFotos(trabajando) {
  fo.trabajando = trabajando;
  fo.campos.hidden = trabajando;
  fo.progreso.hidden = !trabajando;
  fo.armar.disabled = trabajando;
  fo.cancelar.textContent = trabajando ? 'Detener' : 'Cancelar';
}

async function elegirFotos() {
  if (typeof puedeSeguir === 'function' && !(await puedeSeguir())) return;
  let r;
  try { r = await llamar('elegir_fotos'); } catch (e) { r = { error: 'No pude abrir el selector de archivos.' }; }
  if (!r || r.cancelado) return;
  if (r.error) { avisar(r.error); return; }
  fo.rutas = r.rutas || [];
  if (!fo.rutas.length) return;
  const que = cuantasFotosYVideos(fo.rutas);
  fo.cuantas.textContent = fo.rutas.length === 1
    ? que.charAt(0).toUpperCase() + que.slice(1) + ': ' + nombreDe(fo.rutas[0]) + '.'
    : que.charAt(0).toUpperCase() + que.slice(1) + ', en el orden en que los elegiste (después se pueden mover en la línea de tiempo).';
  errorFotos('');
  modoFotos(false);
  fo.barra.style.width = '0';
  if (!fo.dlg.open) fo.dlg.showModal();
  fo.armar.focus();
}

async function armarFotos() {
  errorFotos('');
  const opciones = {
    formato: fo.formato.value,
    segundos: Number(fo.segundos.value),
    fondo: fo.fondo.value,
    transicion: fo.transicion.value,
    zoom: fo.zoom.checked
  };
  let r;
  try { r = await llamar('fotos_iniciar', [fo.rutas, opciones]); } catch (e) { r = { error: 'No pude preparar las fotos.' }; }
  if (!r || r.error) { errorFotos((r && r.error) || 'No pude preparar las fotos.'); return; }
  modoFotos(true);
  fo.progresoTexto.textContent = 'Preparando… 0 de ' + r.total;
  vigilarFotos();
}

function vigilarFotos() {
  clearTimeout(fo.sondeo);
  fo.sondeo = setTimeout(async () => {
    let e;
    try { e = await llamar('fotos_estado'); } catch (err) { e = null; }
    if (!e) { vigilarFotos(); return; }
    if (e.estado === 'armando') {
      fo.barra.style.width = Math.round((e.progreso || 0) * 100) + '%';
      fo.progresoTexto.textContent = 'Preparando… ' + (e.hechas || 0) + ' de ' + (e.total || fo.rutas.length);
      vigilarFotos();
      return;
    }
    if (e.estado === 'listo') { await abrirFotos(); return; }
    modoFotos(false);
    if (e.estado === 'error') errorFotos(e.error || 'No pude preparar las fotos.');
  }, 300);
}

async function abrirFotos() {
  fo.barra.style.width = '100%';
  fo.progresoTexto.textContent = 'Armando el video…';
  let d;
  try { d = await llamar('fotos_abrir'); } catch (e) { d = { error: 'No pude armar el video.' }; }
  modoFotos(false);
  if (!d || d.error) { errorFotos((d && d.error) || 'No pude armar el video.'); return; }
  fo.dlg.close();
  limpiarAvisos();
  aplicarVideo(d.ruta, d);
  if (d.aviso) avisar(d.aviso, 'ojo');
  const n = fo.rutas.length;
  avisar((n === 1 && esFotoPorNombre(fo.rutas[0]) ? 'Video armado con la foto.' : 'Video armado con ' + cuantasFotosYVideos(fo.rutas) + '.') +
         ' Sumá música en Archivos y guardá el proyecto para no perder el trabajo.', 'info');
}

fo.boton.addEventListener('click', () => { elegirFotos(); fo.boton.blur(); });
fo.armar.addEventListener('click', armarFotos);
fo.cancelar.addEventListener('click', () => {
  if (fo.trabajando) { llamar('fotos_cancelar').catch(() => {}); return; }
  fo.dlg.close();
});
fo.dlg.addEventListener('cancel', (ev) => {
  if (fo.trabajando) { ev.preventDefault(); llamar('fotos_cancelar').catch(() => {}); }
});
fo.segundos.addEventListener('input', textoSegundosFotos);
textoSegundosFotos();
