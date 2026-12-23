/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — respuestas parciales
   Una edición trae los clips y lo chico siempre, pero los subtítulos y los objetos seguidos solo si
   cambiaron (con una transcripción larga, eso es casi todo el peso). Cada parte viene con su versión: lo que no vino se toma de
   la copia que ya tiene la página, si es de la misma versión. Si no lo es (se perdió o se cruzó una respuesta), se usa lo que
   haya y se pide el proyecto entero con proyecto_estado.
   Sin nada de la página: se prueba solo con Node (pruebas/prueba_parcial.py). Se carga antes de app.js.
   ============================================================ */
'use strict';
const PARTES_PARCIALES = ['subtitulos', 'objetos', 'ritmo'];

/** Completa la respuesta parcial `p` con lo que tiene `local` (el proyecto que ya muestra la página).
 *  Devuelve {proyecto, falta}: falta = true si hay que pedir el proyecto entero. */
function completarParcial(p, local) {
  if (!p || !p.parcial) return { proyecto: p, falta: false };
  const q = Object.assign({}, p);
  delete q.parcial;
  q.versiones = Object.assign({}, p.versiones || {});
  let falta = false;
  for (const k of PARTES_PARCIALES) {
    if (k in p) continue;
    const mia = local && local.versiones ? local.versiones[k] : undefined;
    if (local && mia !== undefined && mia === q.versiones[k]) {
      q[k] = local[k];
    } else {
      falta = true;
      q[k] = (local && local[k]) || (k === 'objetos' || k === 'ritmo' ? {} : { frases: [], palabras: [], estilo: {} });
      q.versiones[k] = -1;          // no es la versión que dice el motor: la próxima parcial tampoco la va a dar por buena
    }
  }
  return { proyecto: q, falta: falta };
}

if (typeof module !== 'undefined') module.exports = { completarParcial, PARTES_PARCIALES };
