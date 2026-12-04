/* Moviola
   Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
   SPDX-License-Identifier: GPL-3.0-or-later
   Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.

   Sincronizar por el sonido: con un audio de una pista extra elegido (grabador, micrófono aparte, celular),
   el motor lo compara con el audio de la cámara (A1) y lo corre al lugar exacto. Después ofrece silenciar
   el audio de la cámara para quedarse con el del grabador. Todo se puede deshacer.
   Los nombres llevan el prefijo «sincro» (los scripts de web/ comparten el espacio global). */

const sincro = { ocupado: false, ultimo: null };

function sincroTexto(r) {
  const s = Math.abs(r.corrimiento).toFixed(3).replace('.', ',');
  let t = r.corrimiento === 0 ? 'Ya estaba en su lugar.' : 'Listo: lo corrí ' + s + ' s ' + (r.corrimiento > 0 ? 'más adelante.' : 'más atrás.');
  if (r.recortado > 0) t += ' Arrancó ' + r.recortado.toFixed(2).replace('.', ',') + ' s antes que la cámara: ese principio quedó afuera.';
  return t;
}

function sincroPintar(cs) {
  const seccion = document.getElementById('sec-sincro');
  const cuerpo = document.getElementById('sincro-cuerpo');
  if (!seccion || !cuerpo) return;
  const base = cs.length === 1 && cs[0].pista.tipo === 'audio' && cs[0].pista.id !== 'A1' ? cs[0] : null;
  seccion.hidden = !base;
  cuerpo.textContent = '';
  if (!base) return;

  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'herr herr--ancho';
  btn.id = 'btn-sincro';
  btn.textContent = sincro.ocupado ? 'Comparando los audios…' : 'Sincronizar con el audio de la cámara';
  btn.disabled = sincro.ocupado;
  btn.title = 'Compara este audio con el de la cámara (pista A1) y lo corre al lugar exacto';
  btn.addEventListener('click', () => sincroHacer(base.clip.id));
  cuerpo.appendChild(btn);

  const nota = document.createElement('p');
  nota.className = 'fx__nota';
  nota.id = 'sincro-nota';
  const hecho = sincro.ultimo && sincro.ultimo.clip === base.clip.id ? sincro.ultimo : null;
  nota.textContent = hecho ? sincroTexto(hecho) : 'Para un audio grabado aparte (grabador, micrófono corbatero, celular) de lo mismo que filmó la cámara.';
  cuerpo.appendChild(nota);

  const a1 = (S.proy.pistas || []).find((p) => p.id === 'A1');
  if (hecho && a1 && !a1.silenciada) {
    const silenciar = document.createElement('button');
    silenciar.type = 'button';
    silenciar.className = 'herr herr--ancho';
    silenciar.id = 'btn-sincro-silenciar';
    silenciar.textContent = 'Silenciar el audio de la cámara';
    silenciar.title = 'Deja solo el sonido del grabador (se puede volver a activar)';
    silenciar.addEventListener('click', () => operar('silenciar', ['A1', true]));
    cuerpo.appendChild(silenciar);
  }
}

function sincroHacer(cid) {
  if (sincro.ocupado) return null;
  sincro.ocupado = true;
  sincro.ultimo = null;
  pintarInspector();
  // en la misma fila que las demas operaciones: nada se cruza con un cambio en vuelo
  const hecho = colaOperar.then(async () => {
    let r;
    try {
      r = await llamar('sincronizar_audio', [cid]);
    } catch (e) {
      avisar('No pude comparar los audios: ' + mensajeDe(e), 'ojo');
      return null;
    }
    if (r.proyecto) aplicarProyecto(r.proyecto);
    if (r.error) {
      avisar(r.error, 'ojo');
      return null;
    }
    sincro.ultimo = Object.assign({ clip: cid }, r.sincro);
    return r;
  }).finally(() => {
    sincro.ocupado = false;
    pintarInspector();
  });
  colaOperar = hecho.catch(() => {});
  return hecho;
}

// Se engancha al panel, como efectos.js: cada vez que se repinta el inspector, se repinta esta sección.
const _sincroInspector = window.pintarInspector;
window.pintarInspector = function () {
  _sincroInspector();
  if (S.proy) sincroPintar(elegidos());
};
