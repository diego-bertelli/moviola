/* Moviola
   Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
   SPDX-License-Identifier: GPL-3.0-or-later
   Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.

   Ritmo: las marcas del pulso de una música, para cortar al compás.
   Con un clip con sonido elegido, el motor le busca el pulso (motor/ritmo.py) y deja una marca en cada uno. Las marcas son del
   archivo, en segundos de la fuente (S.proy.ritmo[fuente].marcas): acá se las pasa a la línea de tiempo con el lugar, el recorte,
   la velocidad y el sentido de cada clip, así que lo siguen si se lo mueve o se lo corta.
   - Se dibujan sobre los carriles (#lt-ritmo), raleadas cuando con el zoom quedarían pegadas.
   - El imán se pega a ellas (linea-tiempo.js las pide con ritmoPuntos), y también el cursor (app.js, con ritmoCuadroPegado).
   - «Doble» y «Mitad» arreglan el error típico de un detector: marcar al doble o a la mitad de lo que se marca con el pie.
   - M pone o saca una marca en el cursor: sirve para corregir una, o para marcar a mano mientras suena.
   Los nombres llevan el prefijo «ritmo» (los scripts de web/ comparten el espacio global). */

const ritmo = { ocupado: false, ultimo: null, capa: document.getElementById('lt-ritmo'), deQuien: null, porClip: [] };
const RITMO_SEPARACION_PX = 5;          // con menos lugar que esto entre marca y marca, se dibuja una de cada dos, de cada cuatro...

/** [{clip, grupo, tiempos: [segundos de la línea, crecientes], indices: [lugar de cada marca en la lista del archivo]}] de los clips
 *  con sonido que tienen marcas. Se arma una vez por proyecto recibido. */
function ritmoClips() {
  if (ritmo.deQuien === S.proy) return ritmo.porClip;
  ritmo.deQuien = S.proy;
  ritmo.porClip = [];
  const todo = S.proy && S.proy.ritmo;
  if (!todo) return ritmo.porClip;
  S.proy.pistas.forEach((p) => {
    if (p.tipo !== 'audio') return;
    p.clips.forEach((c) => {
      const marcas = todo[c.fuente] && todo[c.fuente].marcas;
      if (!marcas || !marcas.length) return;
      const v = c.velocidad || 1;
      const tiempos = [], indices = [];
      for (let i = 0; i < marcas.length; i++) {
        const m = marcas[i];
        if (m < c.desde - 1e-4) continue;
        if (m > c.hasta + 1e-4) break;
        tiempos.push(c.reversa ? c.inicio + (c.hasta - m) / v : c.inicio + (m - c.desde) / v);
        indices.push(i);
      }
      if (c.reversa) { tiempos.reverse(); indices.reverse(); }
      if (tiempos.length) ritmo.porClip.push({ clip: c, grupo: c.grupo, tiempos, indices });
    });
  });
  return ritmo.porClip;
}

/** Las marcas de ritmo en la línea de tiempo, sin las del grupo dado (un clip no se pega a sus propias marcas, que van con él). */
function ritmoPuntos(grupo) {
  const out = [];
  ritmoClips().forEach((x) => { if (x.grupo !== grupo) x.tiempos.forEach((t) => out.push(t)); });
  return out;
}

/** El paso típico entre marcas, en segundos de la línea: la mediana y, sobre la tirada más larga de pasos parecidos a ella, la
 *  recta que mejor pasa por sus marcas (la misma cuenta que ritmo_paso en motor/proyecto.py: así el error de cada marca casi no pesa). */
function ritmoPaso(tiempos) {
  if (tiempos.length < 2) return 0;
  const pasos = [];
  for (let i = 1; i < tiempos.length; i++) pasos.push(tiempos[i] - tiempos[i - 1]);
  const mediana = pasos.slice().sort((a, b) => a - b)[pasos.length >> 1];
  let mejor = [0, 0], desde = -1;
  for (let i = 0; i <= pasos.length; i++) {
    const parecido = i < pasos.length && pasos[i] >= 0.75 * mediana && pasos[i] <= 1.34 * mediana;
    if (parecido && desde < 0) desde = i;
    if (!parecido && desde >= 0) { if (i - desde > mejor[1] - mejor[0]) mejor = [desde, i]; desde = -1; }
  }
  if (mejor[1] - mejor[0] < 2) return mediana;
  const n = mejor[1] - mejor[0] + 1, centro = (n - 1) / 2;
  let medio = 0, arriba = 0, abajo = 0;
  for (let i = 0; i < n; i++) medio += tiempos[mejor[0] + i] / n;
  for (let i = 0; i < n; i++) { arriba += (i - centro) * (tiempos[mejor[0] + i] - medio); abajo += (i - centro) * (i - centro); }
  return arriba / abajo;
}

/* ---------- el dibujo ---------- */
function ritmoDibujar() {
  const capa = ritmo.capa;
  if (!capa) return;
  capa.textContent = '';
  const clips = ritmoClips();
  const dur = S.duracion;
  if (!clips.length || !(dur > 0)) return;
  const pxPorSegundo = Math.max(1, el.carriles.clientWidth) / dur;
  let d = '';
  clips.forEach((x) => {
    const paso = ritmoPaso(x.tiempos);
    let cada = 1;
    while (paso > 0 && paso * cada * pxPorSegundo < RITMO_SEPARACION_PX && cada < 1024) cada *= 2;
    for (let i = 0; i < x.tiempos.length; i++) {
      if (x.indices[i] % cada === 0) d += 'M' + x.tiempos[i].toFixed(3) + ' 0V1';
    }
  });
  if (!d) return;
  ['lt-ritmo__lineas', 'lt-ritmo__puntas'].forEach((clase) => {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', clase);
    svg.setAttribute('viewBox', '0 0 ' + dur.toFixed(3) + ' 1');
    svg.setAttribute('preserveAspectRatio', 'none');
    const trazo = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    trazo.setAttribute('d', d);
    svg.appendChild(trazo);
    capa.appendChild(svg);
  });
}

/* ---------- el cursor se pega a las marcas ---------- */
/** El cuadro de la marca de ritmo que está a menos de UMBRAL_IMAN_PX del segundo t, o null. Lo usa app.js al mover el cursor con el
 *  puntero; con el imán apagado o con Alt apretado no pega. */
function ritmoCuadroPegado(t, e) {
  if (typeof lt === 'undefined' || !lt.imanOn || (e && e.altKey) || !S.info) return null;
  const clips = ritmoClips();
  if (!clips.length) return null;
  const umbral = UMBRAL_IMAN_PX / Math.max(pxPorSeg(), 1e-6);
  let mejor = null;
  clips.forEach((x) => x.tiempos.forEach((m) => { const dist = Math.abs(m - t); if (dist <= umbral && (mejor === null || dist < Math.abs(mejor - t))) mejor = m; }));
  if (mejor === null) return null;
  // el cuadro que empieza más cerca de la marca (no el que la contiene: el corte cae al principio del cuadro del cursor)
  const k = cuadroDe(mejor);
  return (k + 1 < S.totalCuadros && Math.abs(tiempoDe(k + 1) - mejor) < Math.abs(tiempoDe(k) - mejor)) ? k + 1 : k;
}

/* ---------- el panel ---------- */
/** Los pulsos por minuto como se dicen: «120», y con un decimal solo si de verdad no es un número redondo («127,5»). */
function ritmoNumero(n) { return Math.abs(n - Math.round(n)) < 0.15 ? String(Math.round(n)) : n.toFixed(1).replace('.', ','); }

function ritmoBoton(id, texto, ayuda, hacer, ancho) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'herr' + (ancho ? ' herr--ancho' : '');
  b.id = id;
  b.textContent = texto;
  b.title = ayuda;
  b.disabled = ritmo.ocupado;
  b.addEventListener('click', hacer);
  return b;
}

/** El clip con sonido de lo elegido (la música, o el audio del video elegido). */
function ritmoClipElegido() {
  const cs = typeof elegidos === 'function' ? elegidos() : [];
  const x = cs.find((y) => y.pista.tipo === 'audio');
  return x ? x.clip : null;
}

function ritmoPintar() {
  const seccion = document.getElementById('sec-ritmo');
  const cuerpo = document.getElementById('ritmo-cuerpo');
  if (!seccion || !cuerpo) return;
  const c = S.proy ? ritmoClipElegido() : null;
  seccion.hidden = !c;
  cuerpo.textContent = '';
  if (!c) return;
  const suyas = ritmoClips().find((x) => x.clip.id === c.id);
  const cuantas = suyas ? suyas.tiempos.length : 0;

  if (cuantas) {
    const dato = document.createElement('p');
    dato.className = 'ritmo__dato';
    dato.id = 'ritmo-dato';
    const paso = ritmoPaso(suyas.tiempos);
    dato.textContent = cuantas === 1 || !(paso > 0) ? '1 marca' : ritmoNumero(60 / paso) + ' pulsos por minuto · ' + cuantas + ' marcas';
    cuerpo.appendChild(dato);
    const fila = document.createElement('div');
    fila.className = 'ritmo__fila';
    fila.appendChild(ritmoBoton('btn-ritmo-mitad', 'Mitad', 'Deja una marca de cada dos: para cuando quedó marcado al doble. De las dos mitades queda la de la marca más cercana al cursor',
      () => operar('ritmo_mitad', [c.id, tiempoDe(S.cuadro)]), true));
    fila.appendChild(ritmoBoton('btn-ritmo-doble', 'Doble', 'Agrega una marca entre cada dos: para cuando quedó marcado a la mitad',
      () => operar('ritmo_doble', [c.id]), true));
    cuerpo.appendChild(fila);
  }
  cuerpo.appendChild(ritmoBoton('btn-ritmo-buscar', ritmo.ocupado ? 'Buscando el ritmo…' : (cuantas ? 'Buscar el ritmo de nuevo' : 'Buscar el ritmo'),
    'Escucha la música de este clip y pone una marca en cada pulso', () => ritmoBuscar(c.id), true));
  cuerpo.appendChild(ritmoBoton('btn-ritmo-marca', 'Poner o sacar una marca en el cursor',
    'Pone una marca de ritmo donde está el cursor; si ahí ya hay una, la saca (M). Con la música sonando, sirve para marcar el pulso a mano',
    () => ritmoMarca(c.id), true));
  if (cuantas) {
    cuerpo.appendChild(ritmoBoton('btn-ritmo-quitar', 'Quitar las marcas', 'Saca las marcas de ritmo de este clip', () => operar('ritmo_quitar', [c.id]), true));
  }
  const nota = document.createElement('p');
  nota.className = 'fx__nota';
  nota.id = 'ritmo-nota';
  const hecho = ritmo.ultimo && ritmo.ultimo.clip === c.id ? ritmo.ultimo : null;
  if (hecho && cuantas) nota.textContent = 'Listo. Si las marcas van al doble o a la mitad de lo que marcarías con el pie, usá «Mitad» o «Doble».';
  else if (cuantas) nota.textContent = 'Con el imán prendido, el cursor y los bordes de los clips se pegan a las marcas: los cortes caen justo en el pulso.';
  else nota.textContent = 'Pone una marca en cada pulso de la música, para cortar al compás: con el imán prendido, el cursor y los bordes de los clips se pegan a las marcas.';
  cuerpo.appendChild(nota);
}

function ritmoBuscar(cid) {
  if (ritmo.ocupado) return null;
  ritmo.ocupado = true;
  ritmo.ultimo = null;
  pintarInspector();
  // en la misma fila que las demás operaciones: nada se cruza con un cambio en vuelo
  const hecho = colaOperar.then(async () => {
    let r;
    try {
      r = await llamar('ritmo_buscar', [cid]);
    } catch (e) {
      avisar('No pude buscar el ritmo: ' + mensajeDe(e), 'ojo');
      return null;
    }
    if (r.proyecto) aplicarProyecto(r.proyecto);
    if (r.error) {
      avisar(r.error, 'ojo');
      return null;
    }
    ritmo.ultimo = Object.assign({ clip: cid }, r.ritmo);
    return r;
  }).finally(() => {
    ritmo.ocupado = false;
    pintarInspector();
  });
  colaOperar = hecho.catch(() => {});
  return hecho;
}

function ritmoMarca(cid) {
  return operar('ritmo_marca', [cid, tiempoDe(S.cuadro)]);
}

// M: una marca en el cursor, en el clip con sonido elegido (sin Ctrl, Alt ni Mayús, y no mientras se escribe en un campo)
window.addEventListener('keydown', (e) => {
  if (e.code !== 'KeyM' || e.ctrlKey || e.altKey || e.shiftKey || e.metaKey || e.repeat || !S.proy || !S.info) return;
  const foco = e.target;
  if (foco && (foco.tagName === 'INPUT' || foco.tagName === 'TEXTAREA' || foco.tagName === 'SELECT' || foco.isContentEditable)) return;
  if (document.querySelector('dialog[open]')) return;
  const c = ritmoClipElegido();
  if (!c) return;
  e.preventDefault();
  ritmoMarca(c.id);
});

// Se engancha al panel, como sincro.js: cada vez que se repinta el inspector, se repinta esta sección.
const _ritmoInspector = window.pintarInspector;
window.pintarInspector = function () {
  _ritmoInspector();
  ritmoPintar();
};

// Las marcas se redibujan cuando cambia el proyecto y cuando cambia el ancho de los carriles (el zoom, el tamaño de la ventana)
const _alActualizarProyectoRitmo = typeof window.alActualizarProyecto === 'function' ? window.alActualizarProyecto : null;
window.alActualizarProyecto = function () {
  if (_alActualizarProyectoRitmo) _alActualizarProyectoRitmo();
  ritmoDibujar();
};
if (typeof ResizeObserver === 'function') new ResizeObserver(() => requestAnimationFrame(ritmoDibujar)).observe(el.carriles);
