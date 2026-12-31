/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — «Vista previa»
   La vista previa corta: unos segundos desde el cursor, armados por el exportador de verdad (motor/previa.py), así que
   se ven los efectos, las transiciones, los subtítulos y los fundidos como van a salir. No guarda nada.
   Se carga después de exportar.js y usa su estado (S, llamar, avisar, tiempoDe, pausar).
   ============================================================ */
'use strict';

const pv = {
  boton:    $('btn-previa'),
  dlg:      $('dlg-previa'),
  armando:  $('vp-armando'),
  lista:    $('vp-lista'),
  fallo:    $('vp-fallo'),
  aviso:    $('vp-aviso'),
  sinAgrandar: $('vp-sin-agrandar'),
  avisoTexto: $('vp-aviso-texto'),
  seguir:   $('vp-seguir'),
  no:       $('vp-no'),
  momento: 0,
  estado:   $('vp-estado'),
  barra:    $('vp-barra'),
  cancelar: $('vp-cancelar'),
  video:    $('vp-video'),
  repetir:  $('vp-repetir'),
  cerrar:   $('vp-cerrar'),
  falloTexto: $('vp-fallo-texto'),
  falloCerrar: $('vp-fallo-cerrar'),
  temporizador: 0,
  rutaAlAbrir: null,
  desde: 0,
  hasta: 0,
  generacion: 0       // cada vez que se arma una, la anterior deja de importar (su sondeo no pisa a la nueva)
};

function previaPaso(paso) {
  pv.aviso.hidden = paso !== 'aviso';
  pv.armando.hidden = paso !== 'armando';
  pv.lista.hidden = paso !== 'lista';
  pv.fallo.hidden = paso !== 'fallo';
}

function previaFallo(texto) {
  pv.falloTexto.textContent = texto;
  previaPaso('fallo');
  pv.falloCerrar.focus();
}

function previaDetenerVideo() {
  pv.video.pause();
  pv.video.removeAttribute('src');
  pv.video.load();
}

function previaCerrar() {
  clearTimeout(pv.temporizador);
  pv.temporizador = 0;
  pv.generacion += 1;
  previaDetenerVideo();
  if (pv.dlg.open) pv.dlg.close();
}

function previaVolver() {
  pv.video.currentTime = pv.desde;
  const p = pv.video.play();
  if (p && p.catch) p.catch(() => { /* el navegador no dejó arrancar solo: queda en pausa y se toca play */ });
}

function previaMostrar(r) {
  pv.desde = Math.max(0, Number(r.desde) || 0);
  pv.hasta = Number(r.hasta) || 0;
  previaPaso('lista');
  pv.video.addEventListener('loadedmetadata', previaVolver, { once: true });
  pv.video.src = r.url;
  pv.repetir.focus();
}

async function previaSondear(gen) {
  clearTimeout(pv.temporizador);
  let e;
  try { e = await llamar('previa_estado'); }
  catch (err) { if (gen === pv.generacion && pv.dlg.open) pv.temporizador = setTimeout(() => previaSondear(gen), 800); return; }
  if (gen !== pv.generacion || !pv.dlg.open) return;
  if (e.estado === 'armando') {
    const pct = Math.max(0, Math.min(100, Math.round((e.progreso || 0) * 100)));
    pv.barra.style.width = pct + '%';
    pv.estado.textContent = (e.progreso || 0) < 0.005 ? 'Armando la vista previa…' : 'Armando la vista previa… ' + pct + ' %';
    pv.temporizador = setTimeout(() => previaSondear(gen), 250);
    return;
  }
  if (e.estado === 'listo' && e.url) { previaMostrar(e); return; }
  if (e.estado === 'cancelado') { previaCerrar(); return; }
  if (e.estado === 'error') { previaFallo(e.error || 'No pude armar la vista previa.'); return; }
  previaFallo('No pude armar la vista previa.');
}

async function abrirPrevia() {
  if (!S.info || !S.proy || pv.dlg.open) return;
  if (document.querySelector('dialog[open]')) return;
  if (S.reproduciendo) { try { await pausar(); } catch (e) { /* sigue */ } }
  pv.momento = tiempoDe(S.cuadro);
  previaPedir(false);
}

// Con efectos de IA el motor no arranca solo: dice cuánto calcula y la persona decide
function previaAvisar(segundos) {
  pv.avisoTexto.textContent = segundos < 90
    ? 'Armar esta vista previa puede tardar unos ' + Math.max(10, Math.ceil(segundos / 10) * 10) + ' segundos.'
    : 'Armar esta vista previa puede tardar unos ' + Math.ceil(segundos / 60) + ' minutos.';
  previaDetenerVideo();
  previaPaso('aviso');
  if (!pv.dlg.open) pv.dlg.showModal();
  pv.no.focus();
}

async function previaPedir(confirmado) {
  let r;
  // las animaciones del tramo que todavía no están dibujadas a este tamaño se dibujan primero (web/animacion.js)
  try { r = await animIniciar('previa_iniciar', [pv.momento, confirmado], avancePreviaAnimaciones); }
  catch (e) { previaCerrar(); avisar('No pude armar la vista previa: ' + mensajeDe(e)); return; }
  if (r && r.cancelado) { previaCerrar(); return; }
  if (r && r.error) { previaCerrar(); avisar(r.error); return; }
  pv.rutaAlAbrir = S.ruta;
  pv.sinAgrandar.hidden = !(r && r.sin_agrandar);
  if (r && r.confirmar) { previaAvisar(r.segundos); return; }
  previaDetenerVideo();
  pv.barra.style.width = '0%';
  pv.estado.textContent = 'Armando la vista previa…';
  previaPaso('armando');
  if (!pv.dlg.open) pv.dlg.showModal();
  pv.cancelar.focus();
  pv.generacion += 1;
  previaSondear(pv.generacion);
}

const avancePreviaAnimaciones = {
  empezar() {
    previaDetenerVideo();
    pv.barra.style.width = '0%';
    pv.estado.textContent = 'Preparando la animación…';
    previaPaso('armando');
    if (!pv.dlg.open) pv.dlg.showModal();
    pv.cancelar.disabled = false;
    pv.cancelar.focus();
  },
  avance(fraccion) {
    const pct = Math.max(0, Math.min(100, Math.round(fraccion * 100)));
    pv.barra.style.width = pct + '%';
    pv.estado.textContent = 'Preparando la animación… ' + pct + ' %';
  }
};

async function previaCancelar() {
  if (animPreparando()) { animCancelar(); return; }       // todavía no arrancó el motor: se corta el dibujo de las animaciones
  pv.cancelar.disabled = true;
  try { await llamar('previa_cancelar'); } catch (e) { /* el sondeo cuenta lo que pasó */ }
  pv.cancelar.disabled = false;
}

// El tramo se repite solo: al llegar al final del tramo vuelve al principio
pv.video.addEventListener('timeupdate', () => {
  if (pv.hasta > pv.desde && pv.video.currentTime >= pv.hasta && !pv.video.paused) previaVolver();
});
pv.video.addEventListener('ended', () => { if (pv.dlg.open && !pv.lista.hidden) previaVolver(); });

pv.boton.addEventListener('click', () => { abrirPrevia(); pv.boton.blur(); });
pv.cancelar.addEventListener('click', previaCancelar);
pv.no.addEventListener('click', previaCerrar);
pv.seguir.addEventListener('click', () => { previaPedir(true); });
pv.repetir.addEventListener('click', previaVolver);
pv.cerrar.addEventListener('click', previaCerrar);
pv.falloCerrar.addEventListener('click', previaCerrar);
pv.dlg.addEventListener('cancel', (e) => { if (!pv.armando.hidden) { e.preventDefault(); previaCancelar(); } });
// El aviso de «se cerró» puede llegar tarde, con el cuadro ya abierto de nuevo: ahí no tiene que cortar el sondeo de la vista nueva
pv.dlg.addEventListener('close', () => {
  if (pv.dlg.open) return;
  clearTimeout(pv.temporizador); pv.temporizador = 0; pv.generacion += 1; previaDetenerVideo();
});

// Con el cuadro abierto, ninguna tecla llega a los atajos del visor y la edición (Espacio, flechas, S...); el video tiene los suyos
window.addEventListener('keydown', (e) => {
  if (pv.dlg.open && e.key !== 'Escape' && e.target !== pv.video) e.stopImmediatePropagation();
}, true);

// P abre el cuadro (sin Ctrl, Alt ni Mayús, y no mientras se escribe en un campo)
window.addEventListener('keydown', (e) => {
  if (e.code !== 'KeyP' || e.ctrlKey || e.altKey || e.shiftKey || e.metaKey || e.repeat || pv.dlg.open) return;
  const foco = e.target;
  if (foco && (foco.tagName === 'INPUT' || foco.tagName === 'TEXTAREA' || foco.tagName === 'SELECT' || foco.isContentEditable)) return;
  if (pv.boton.hidden || pv.boton.disabled) return;
  e.preventDefault();
  abrirPrevia();
});

// El botón está con cualquier proyecto abierto. En uno de solo audio la muestra se escucha: cambian los textos y no hay cuadro
const _alActualizarProyectoPrevia = typeof alActualizarProyecto === 'function' ? alActualizarProyecto : null;
window.alActualizarProyecto = function () {
  if (_alActualizarProyectoPrevia) _alActualizarProyectoPrevia();
  pv.boton.hidden = !S.proy;
  pv.boton.disabled = !S.proy;
  pv.boton.title = S.soloAudio ? 'Escuchar unos segundos desde el cursor tal como van a salir al exportar, con los efectos (P)'
    : 'Ver unos segundos desde el cursor tal como van a salir al exportar, con los efectos, las transiciones y los subtítulos (P)';
  pv.dlg.classList.toggle('previa--audio', !!S.soloAudio);
  $('vp-nota-armando').textContent = S.soloAudio ? 'Son unos segundos desde donde está el cursor, con los efectos como van a salir. No guarda nada.'
    : 'Son unos segundos desde donde está el cursor, con los efectos, las transiciones y los subtítulos como van a salir. No guarda nada.';
  $('vp-nota-lista').textContent = S.soloAudio ? 'El tramo se repite solo.'
    : 'El tramo se repite solo. Acá se ve en calidad reducida: el archivo exportado se ve mejor.';
  pv.repetir.textContent = S.soloAudio ? 'Escuchar otra vez' : 'Ver otra vez';
  // Se abrió otro archivo con el cuadro abierto: lo que muestra ya es de otro proyecto
  if (pv.dlg.open && S.ruta !== pv.rutaAlAbrir) {
    if (!pv.armando.hidden) previaCancelar();          // lo que se estaba armando ya no le sirve a nadie
    previaCerrar();
  }
};
