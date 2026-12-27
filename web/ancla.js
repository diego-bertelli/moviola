/* Moviola
   Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
   SPDX-License-Identifier: GPL-3.0-or-later
   Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.

   Qué hace un audio suelto (la música, una voz, el sonido separado de su video) cuando se cambian los clips de lugar:
   va con el video, o queda fijo en la película (anclar_audio en motor/proyecto.py). Los nombres llevan el prefijo «ancla». */

const ANCLA_OPCIONES = [
  ['video', 'Va con el video', 'Acompaña a la imagen que tiene debajo: si movés ese clip, este sonido va con él',
    'Se mueve junto con la imagen, para no perder la sincronía. Si esa parte queda en negro, sigue sonando.'],
  ['fijo', 'Fijo en la película', 'Se queda en su momento de la película aunque cambies los clips de lugar',
    'Cambiar los clips de lugar o de largo no lo mueve. Solo se corta si borrás un tramo de la película.']
];

function anclaPintar(cs) {
  const seccion = document.getElementById('sec-ancla');
  const cuerpo = document.getElementById('ancla-cuerpo');
  if (!seccion || !cuerpo) return;
  const v1 = pistaDe('V1');
  const suelto = cs.length > 0 && cs.every((x) => x.pista.tipo === 'audio') && !!(v1 && v1.clips.length);
  seccion.hidden = !suelto;
  cuerpo.textContent = '';
  if (!suelto) return;
  const clip = cs[0].clip;
  const actual = clip.ancla === 'fijo' ? 'fijo' : 'video';
  const caja = document.createElement('div');
  caja.className = 'ancla';
  caja.setAttribute('role', 'group');
  caja.setAttribute('aria-label', 'Al mover los clips');
  const nota = document.createElement('p');
  nota.className = 'fx__nota';
  nota.id = 'ancla-nota';
  ANCLA_OPCIONES.forEach(([valor, texto, titulo, explica]) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'herr';
    b.id = 'btn-ancla-' + valor;
    b.textContent = texto;
    b.title = titulo;
    b.setAttribute('aria-pressed', String(valor === actual));
    if (valor === actual) nota.textContent = explica;
    b.addEventListener('click', async () => {
      if (valor !== actual) { await operar('anclar_audio', [clip.id, valor]); pintarInspector(); }
      const nuevo = document.getElementById('btn-ancla-' + valor);
      if (nuevo) nuevo.blur();
    });
    caja.appendChild(b);
  });
  cuerpo.appendChild(caja);
  cuerpo.appendChild(nota);
}

// Se engancha al panel, como sincro.js: cada vez que se repinta el inspector, se repinta esta sección.
const _anclaInspector = window.pintarInspector;
window.pintarInspector = function () {
  _anclaInspector();
  if (S.proy) anclaPintar(elegidos());
};
