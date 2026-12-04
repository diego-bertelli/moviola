/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — medidores de imagen
   Forma de onda, vectorscopio e histograma del cuadro que esta bajo el cursor, CON los efectos (los arma el motor:
   motor/medidores.py, por la API «medidor»). El panel no es modal: se sigue moviendo el cursor y se actualiza solo.
   Se pide de a un medidor por vez; si el cursor se mueve mientras se calcula, al terminar se pide el ultimo lugar.
   Se carga despues de edicion.js (encadena alMoverCursor).
   ============================================================ */
'use strict';

const med = {
  boton:   $('btn-medidores'),
  dlg:     $('dlg-medidores'),
  cerrar:  $('med-cerrar'),
  tabs:    Array.from(document.querySelectorAll('#dlg-medidores [role="tab"]')),
  cuerpo:  $('med-cuerpo'),
  imagen:  $('med-imagen'),
  estado:  $('med-estado'),
  nota:    $('med-nota'),
  que:     'onda',
  pidiendo: false,
  pendiente: false,
  hecho:   null,            // {que, t, version} de la imagen que se ve
  version: 0,             // sube cuando cambia el proyecto (un efecto nuevo cambia lo que se mide)
  espera:  null
};

const NOTAS_MED = {
  onda: 'El brillo de cada columna de la imagen, de 0 (negro) a 100 (blanco). Lo que se pega arriba de 100 o abajo de 0 se perdió: no tiene detalle.',
  vectorscopio: 'El color: cuanto más lejos del centro, más saturado; hacia qué letra apunta, qué tono (R rojo, Yl amarillo, G verde, Cy cian, B azul, Mg magenta). Los tonos de piel caen entre R y Yl.',
  histograma: 'Cuántos puntos hay de cada brillo, por canal: oscuros a la izquierda, claros a la derecha. Una montaña pegada a un borde quiere decir negros o blancos quemados.'
};

function tiempoMed() {
  return (S.info && S.proy) ? tiempoDe(S.cuadro) : 0;
}

function estadoMed(texto, aviso) {
  med.estado.textContent = texto || '';
  med.estado.classList.toggle('es-aviso', !!aviso);
}

function elegirMed(que, enfocar) {
  med.que = que;
  med.tabs.forEach((b) => {
    const si = b.dataset.medidor === que;
    b.setAttribute('aria-selected', si ? 'true' : 'false');
    b.tabIndex = si ? 0 : -1;
    if (si) {
      med.cuerpo.setAttribute('aria-labelledby', b.id);
      if (enfocar) b.focus();
    }
  });
  med.nota.textContent = NOTAS_MED[que];
  med.imagen.alt = 'Medidor: ' + (med.tabs.find((b) => b.dataset.medidor === que) || {}).textContent;
  pedirMed();
}

async function pedirMed() {
  if (!med.dlg.open || !S.info || !S.proy) return;
  if (med.pidiendo) { med.pendiente = true; return; }
  const que = med.que, t = tiempoMed(), version = med.version;
  if (med.hecho && med.hecho.que === que && Math.abs(med.hecho.t - t) < 1e-4 && med.hecho.version === version) return;
  med.pidiendo = true;
  med.pendiente = false;
  if (med.estado.classList.contains('es-aviso') || !med.imagen.src) estadoMed('Midiendo…');
  let r;
  try {
    r = await llamar('medidor', [que, t]);
  } catch (e) {
    r = { error: 'No pude medir: ' + mensajeDe(e) };
  }
  med.pidiendo = false;
  if (!med.dlg.open) return;
  if (r && r.png) {
    med.imagen.src = r.png;
    med.hecho = { que, t, version };
    estadoMed(formatoTiempo(t));
  } else {
    med.hecho = null;
    med.imagen.removeAttribute('src');
    estadoMed((r && r.error) || 'No pude medir este cuadro.', true);
  }
  if (med.pendiente) pedirMed();
}

/** Reproduciendo, se mide como mucho dos veces por segundo; quieto, apenas para el cursor. */
function programarMed() {
  if (!med.dlg.open) return;
  clearTimeout(med.espera);
  med.espera = setTimeout(pedirMed, S.reproduciendo ? 500 : 120);
}

function abrirMed() {
  if (!S.info || !S.proy) return;
  if (!med.dlg.open) med.dlg.show();
  med.boton.setAttribute('aria-pressed', 'true');
  elegirMed(med.que, false);
}

function cerrarMed() {
  clearTimeout(med.espera);
  if (med.dlg.open) med.dlg.close();
  med.boton.setAttribute('aria-pressed', 'false');
}

med.boton.addEventListener('click', () => { if (med.dlg.open) cerrarMed(); else abrirMed(); med.boton.blur(); });
med.cerrar.addEventListener('click', cerrarMed);
med.dlg.addEventListener('close', () => med.boton.setAttribute('aria-pressed', 'false'));
med.tabs.forEach((b) => b.addEventListener('click', () => elegirMed(b.dataset.medidor, false)));
med.dlg.querySelector('[role="tablist"]').addEventListener('keydown', (e) => {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
  e.preventDefault();
  e.stopPropagation();                      // las flechas aca cambian de pestaña, no de cuadro
  const i = med.tabs.findIndex((b) => b.dataset.medidor === med.que);
  const j = (i + (e.key === 'ArrowRight' ? 1 : med.tabs.length - 1)) % med.tabs.length;
  elegirMed(med.tabs[j].dataset.medidor, true);
});
med.dlg.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.preventDefault(); cerrarMed(); } });

const _alMoverCursorMed = typeof alMoverCursor === 'function' ? alMoverCursor : null;
// eslint-disable-next-line no-global-assign
alMoverCursor = function () {
  if (_alMoverCursorMed) _alMoverCursorMed();
  programarMed();
};

const _alActualizarProyectoMed = typeof window.alActualizarProyecto === 'function' ? window.alActualizarProyecto : null;
window.alActualizarProyecto = function () {
  if (_alActualizarProyectoMed) _alActualizarProyectoMed();
  const hay = !!(S.proy && S.proy.pistas.some((p) => p.id === 'V1' && p.clips.length));
  med.boton.disabled = !hay;
  if (!hay) { cerrarMed(); return; }
  med.version++;                            // pudo cambiar un efecto: se vuelve a medir
  programarMed();
};
med.boton.disabled = true;
med.nota.textContent = NOTAS_MED.onda;
