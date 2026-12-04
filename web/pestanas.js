/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — las pestañas del panel derecho (fase 20): Clip, Efectos y Archivos.
   Las secciones siguen en el mismo lugar del HTML (con sus id de siempre); cada una dice en qué pestaña va
   (clases solo-clip, solo-efectos, solo-archivos) y el CSS esconde las otras según #props[data-pestana].
   La pestaña elegida se recuerda entre una sesión y otra.
   ============================================================ */
'use strict';

const pest = {
  panel: $('props'),
  botones: [...document.querySelectorAll('#props .pestana')],
  nEfectos: $('pest-efectos-n'),
  nArchivos: $('pest-archivos-n')
};

function elegirPestana(nombre, foco) {
  if (!pest.botones.some((b) => b.dataset.pestana === nombre)) nombre = 'clip';
  pest.panel.dataset.pestana = nombre;
  pest.botones.forEach((b) => {
    const si = b.dataset.pestana === nombre;
    b.setAttribute('aria-selected', si ? 'true' : 'false');
    b.tabIndex = si ? 0 : -1;
    if (si && foco) b.focus();
  });
  pest.panel.scrollTop = 0;
  try { localStorage.setItem('moviola.pestana', nombre); } catch (e) { /* sin almacenamiento: no se recuerda */ }
}

pest.botones.forEach((b, i) => {
  b.addEventListener('click', () => elegirPestana(b.dataset.pestana));
  b.addEventListener('keydown', (ev) => {
    let j = null;
    if (ev.key === 'ArrowRight') j = (i + 1) % pest.botones.length;
    else if (ev.key === 'ArrowLeft') j = (i - 1 + pest.botones.length) % pest.botones.length;
    else if (ev.key === 'Home') j = 0;
    else if (ev.key === 'End') j = pest.botones.length - 1;
    if (j === null) return;
    ev.preventDefault();
    elegirPestana(pest.botones[j].dataset.pestana, true);
  });
});

/* cuántos efectos tiene el clip elegido y cuántos archivos el proyecto: se ve sin abrir la pestaña */
function contarPestanas() {
  const n = document.querySelectorAll('#fx-video .fx, #fx-audio .fx').length;
  pest.nEfectos.textContent = n ? String(n) : '';
  const m = $('medios-lista') ? $('medios-lista').children.length : 0;
  pest.nArchivos.textContent = m ? String(m) : '';
}
const _vigia = new MutationObserver(contarPestanas);
['fx-video', 'fx-audio', 'medios-lista'].forEach((id) => { if ($(id)) _vigia.observe($(id), { childList: true }); });

let _guardada = 'clip';
try { _guardada = localStorage.getItem('moviola.pestana') || 'clip'; } catch (e) { /* idem */ }
elegirPestana(_guardada);
contarPestanas();
