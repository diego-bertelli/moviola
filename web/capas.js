/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — un video encima de otro (2.0): las capas en el visor y su «lugar en la imagen»
   Un clip de una pista de video de arriba («Video 2», «Video 3») se ve encima de lo que haya abajo mientras dura: a pantalla
   completa o en un recuadro (c.capa: params y claves, con la forma de un efecto; lo define motor/efectos.py, CAPA).
   Acá está:
     - el visor: por cada pista de arriba, lo que se ve en el cursor. En pausa es una imagen (el cuadro que toca de ese archivo,
       pedido al motor como el de la principal); reproduciendo, un <video> mudo que se mantiene en hora (su sonido sale por el
       audio enlazado, como la música: web/edicion.js, previaTick). El recuadro se arrastra, como el logo;
     - el panel: la sección «Lugar en la imagen» de la pestaña Clip, armada con lo que dice el motor (fx.capa), con sus claves
       y «Pegar a un objeto» (el objeto es del video de ABAJO).
   Un fundido o una transición de un clip de arriba se ve acá mientras pasa el cursor (transicionDeCapa).
   La cuenta del recuadro es la del exportador (motor/efectos.py: fraccion_capa, claves_capa, lugar_capa). El visor muestra el
   archivo, no el encuadre final ni los efectos del clip de arriba: lo exacto es «Vista previa» (P).
   Se carga después de objetos.js y usa lo de edicion.js, claves.js y efectos.js (S, fx, operar, valorAnimado, medioVisor...).
   ============================================================ */
'use strict';

const cp = {
  zona: $('capas-visor'),
  seccion: $('sec-capa'),
  cuerpo: $('capa-cuerpo'),
  capas: new Map(),       // 'V2' | 'V3' -> {pid, caja, img, video, clip, ...}: lo que se ve de esa pista
  arrastre: null,         // {k, cid, dx, dy, x0, y0, movio, params}: el recuadro que se está arrastrando en el visor
  soltado: null,          // {cid, params}: lo que se soltó, hasta que vuelve el proyecto con el cambio
  sobre: null             // {cid, id, valor}: un deslizador del panel que se está moviendo
};

/* ---------- la cuenta del recuadro (la del motor) ---------- */

/** (ancho, alto) del recuadro como fracción de la imagen: `tamano` % del ancho, con la forma del clip; si así quedara más alto
 *  que la imagen (un video parado, grande, sobre uno acostado), se achica hasta entrar. motor/efectos.py, fraccion_capa. */
function fraccionCapa(tamano, aspecto, forma) {
  let wf = tamano / 100, hf = wf * aspecto / forma;
  if (hf > 1) { wf = forma / aspecto; hf = 1; }
  return [wf, hf];
}

/** Las claves del lugar que CUENTAN: la opacidad, siempre; el tamaño, solo en un recuadro; x e y, solo en un recuadro ubicado
 *  a mano. Las otras pueden haber quedado de antes: no se borran, pero no se usan. motor/efectos.py, claves_capa. */
function clavesCapa(capa) {
  const p = capa.params, cuentan = ['opacidad'], out = {};
  if (p.modo === 'recuadro') {
    cuentan.push('tamano');
    if (p.posicion === 'libre') cuentan.push('x', 'y');
  }
  cuentan.forEach((id) => { const l = (capa.claves || {})[id]; if (l && l.length) out[id] = l; });
  return out;
}

/** Los ajustes del lugar del clip c en el segundo tl: lo animado ya resuelto, y encima lo que se está moviendo a mano. */
function paramsCapa(c, tl) {
  const p = Object.assign({}, c.capa.params);
  const claves = clavesCapa(c.capa);
  Object.keys(claves).forEach((id) => { p[id] = valorAnimado(c, c.capa, id, tl, p[id]); });
  if (cp.soltado && cp.soltado.cid === c.id) Object.assign(p, cp.soltado.params);
  if (cp.arrastre && cp.arrastre.cid === c.id && cp.arrastre.params) Object.assign(p, cp.arrastre.params);
  if (cp.sobre && cp.sobre.cid === c.id) p[cp.sobre.id] = cp.sobre.valor;
  return p;
}

/** La forma (ancho/alto) con que se ve el clip: la manda el motor (ya con los efectos que la cambian); si no, la del archivo. */
function formaDeClip(c, k) {
  if (typeof c.forma === 'number' && c.forma > 0) return c.forma;
  const f = S.proy ? S.proy.fuentes[c.fuente] : null;
  if (f && f.ancho > 0 && f.alto > 0) return f.ancho / f.alto;
  if (k && k.img.naturalWidth) return k.img.naturalWidth / k.img.naturalHeight;
  return 16 / 9;
}

/* El exportador pone un clip de arriba desde el cuadro de su «inicio» hasta el de su final, sin incluirlo, y el cuadro de un
   segundo es el más cercano (los medios justos, para arriba). La misma cuenta acá, con los cuadros por segundo del proyecto. */
function cuadroDeReloj(t) { return Math.floor(t * (S.fps || 25) + 0.5 + 1e-9); }
function capaActivaEn(c, tl) {
  const n = cuadroDeReloj(tl);
  return n >= cuadroDeReloj(c.inicio) && n < cuadroDeReloj(finClip(c));
}

/** Cuánto se ve el clip por sus fundidos (0 a 1): van hacia transparente y son rectos, como los arma el exportador. */
function fundidoDeCapa(c, tl) {
  const largo = largoClip(c);
  const pos = Math.min(Math.max(tl - c.inicio, 0), largo);
  let g = 1;
  if (c.fade_in > 1e-6 && pos < c.fade_in) g *= pos / c.fade_in;
  if (c.fade_out > 1e-6 && pos > largo - c.fade_out) g *= (largo - pos) / c.fade_out;
  return clamp01(g);
}

/** Cómo se ve el clip en el segundo tl por sus transiciones (c.transicion al entrar, c.transicion_salida al salir):
 *  {opacidad, tinta: cuánto se ve la imagen sobre el color, fondo, corrido: en % de su ancho, recorte: [izquierda, derecha] en %,
 *  mascara}. Las mismas cuentas del exportador (motor/exportar.py; las de xfade), salvo «Granulado», que acá es un fundido. */
function transicionDeCapa(c, tl) {
  const r = { opacidad: 1, tinta: 1, fondo: '', corrido: 0, recorte: [0, 0], mascara: '' };
  const largo = largoClip(c);
  const pos = Math.min(Math.max(tl - c.inicio, 0), largo);
  [[c.transicion, pos, true], [c.transicion_salida, largo - pos, false]].forEach(([t, hecho, entra]) => {
    if (!t || !(t.duracion > 0) || hecho >= t.duracion) return;
    const q = clamp01(hecho / t.duracion);                // 0: no se ve nada del clip; 1: ya está entero
    const falta = (1 - q) * 100;
    if (t.tipo === 'fundido_negro' || t.tipo === 'fundido_blanco') {
      r.fondo = t.tipo === 'fundido_negro' ? '#000' : '#fff';
      r.tinta *= entra ? q * clamp01(q / 0.7) : clamp01(1 - (1 - q) / 0.18);
      r.opacidad *= entra ? clamp01(q / 0.18) : clamp01(1 - (0.78 - q) / 0.76);
    } else if (t.tipo === 'cortina_izquierda') {          // se corre de derecha a izquierda: al entrar lo descubre, al salir lo tapa
      r.recorte[entra ? 0 : 1] = Math.max(r.recorte[entra ? 0 : 1], falta);
    } else if (t.tipo === 'deslizar_izquierda' || t.tipo === 'deslizar_derecha') {
      const derecha = (t.tipo === 'deslizar_izquierda') === entra;        // de qué lado queda corrido
      r.corrido = derecha ? falta : -falta;
      r.recorte = derecha ? [0, falta] : [falta, 0];
    } else if (t.tipo === 'circulo') {                    // al entrar se abre desde el centro; al salir, un agujero que crece
      const p = (entra ? 0.5 - q : q - 0.5) * 300;
      r.mascara = 'radial-gradient(circle farthest-corner at center, ' + (entra ? '#000 ' + (-p) + '%, transparent ' + (100 - p) + '%'
        : 'transparent ' + (-p) + '%, #000 ' + (100 - p) + '%') + ')';
    } else {
      r.opacidad *= q;
    }
  });
  return r;
}

/* ---------- el visor ---------- */

function capaDe(pid) {
  let k = cp.capas.get(pid);
  if (k) return k;
  const caja = document.createElement('div');
  caja.className = 'capa-visor';
  caja.dataset.pista = pid;
  caja.hidden = true;
  const img = document.createElement('img');
  img.alt = '';
  img.draggable = false;
  caja.appendChild(img);
  k = { pid, caja, img, video: null, clip: null, pedido: null, pendiente: null, pidiendo: false, url: null, videoCid: null, videoUrl: '', quieta: 0 };
  img.addEventListener('load', () => { if (!S.reproduciendo) pintarCapasVisor(); });
  engancharArrastreDeCapa(k);
  // «Video 3» tapa a «Video 2»: va después en la página
  cp.zona.insertBefore(caja, pid === 'V2' ? cp.zona.querySelector('.capa-visor[data-pista="V3"]') : null);
  cp.capas.set(pid, k);
  return k;
}

function esconderCapa(k) {
  k.caja.hidden = true;
  k.clip = null;
  k.pedido = null;
  k.pendiente = null;
  if (k.video && !k.video.paused) k.video.pause();
  k.videoCid = null;
  k.videoVisto = null;
}

/** El cuadro del archivo del clip c que toca en el segundo tl de la línea de tiempo. */
function cuadroDeCapa(c, tl) {
  const F = ctxFuente(c.fuente);
  const lo = Math.min(c.desde, c.hasta), hi = Math.max(c.desde, c.hasta);
  const ts = Math.min(Math.max(fuenteEn(c, Math.min(Math.max(tl, c.inicio), finClip(c))), lo), hi - 1e-6);
  return cuadroFuente(ts, F);
}

/** Pide al motor la imagen quieta de una capa. Uno solo en vuelo por capa; si mientras tanto se pidió otro, ese es el que vale. */
function pedirCuadroDeCapa(k, c, tl, ancho) {
  const pedido = { cid: c.id, fid: c.fuente, n: cuadroDeCapa(c, tl), ancho };
  if (k.pedido && k.pedido.fid === pedido.fid && k.pedido.n === pedido.n && k.pedido.ancho >= pedido.ancho && !k.pendiente) return;
  k.pendiente = pedido;
  if (k.pidiendo) return;
  k.pidiendo = true;
  (async () => {
    while (k.pendiente) {
      const p = k.pendiente;
      k.pendiente = null;
      let r = null;
      try { r = await puenteLocal.cuadro(p.n, p.ancho, p.fid); } catch (e) { r = null; }
      if (!r || !r.jpg) continue;
      if (k.pendiente || !k.clip || k.clip.id !== p.cid) { URL.revokeObjectURL(r.jpg); continue; }     // ya hay uno más nuevo, o la capa cambió de clip
      const anterior = k.url;
      k.url = r.jpg;
      k.img.src = r.jpg;
      k.pedido = p;
      if (typeof k.img.decode === 'function') { try { await k.img.decode(); } catch (e) { /* cambió mientras decodificaba */ } }
      if (anterior && anterior !== k.url) URL.revokeObjectURL(anterior);
    }
    k.pidiendo = false;
  })();
}

/** Pone la caja de una capa en su lugar sobre la imagen (rm: la imagen del visor; rv: el visor). */
function colocarCapa(k, c, tl, rm, rv) {
  const p = paramsCapa(c, tl);
  let x = 0, y = 0, w = rm.width, h = rm.height;
  const recuadro = p.modo === 'recuadro';
  if (recuadro) {
    const [wf, hf] = fraccionCapa(p.tamano, rm.width / rm.height, formaDeClip(c, k));
    w = rm.width * wf;
    h = rm.height * hf;
    const m = rm.width * (p.margen || 0) / 100;
    if (p.posicion === 'libre') {
      x = (rm.width - w) * p.x / 100;
      y = (rm.height - h) * p.y / 100;
    } else {
      const [vert, horiz] = p.posicion === 'centro' ? ['centro', 'centro'] : p.posicion.split('_');
      x = horiz === 'izquierda' ? m : (horiz === 'derecha' ? rm.width - w - m : (rm.width - w) / 2);
      y = vert === 'arriba' ? m : (vert === 'abajo' ? rm.height - h - m : (rm.height - h) / 2);
    }
  }
  const s = k.caja.style;
  s.left = (rm.left - rv.left + x) + 'px';
  s.top = (rm.top - rv.top + y) + 'px';
  s.width = w + 'px';
  s.height = h + 'px';
  const t = transicionDeCapa(c, tl);
  s.opacity = String(clamp01(p.opacidad * fundidoDeCapa(c, tl) * t.opacidad));
  s.background = t.fondo;
  s.setProperty('--tinta', String(t.tinta));
  s.transform = t.corrido ? 'translateX(' + t.corrido.toFixed(2) + '%)' : '';
  s.clipPath = t.recorte[0] || t.recorte[1] ? 'inset(0 ' + t.recorte[1].toFixed(2) + '% 0 ' + t.recorte[0].toFixed(2) + '%)' : '';
  s.webkitMaskImage = t.mascara;
  s.maskImage = t.mascara;
  k.caja.classList.toggle('capa-visor--recuadro', recuadro);
  k.caja.classList.toggle('capa-visor--sel', !!(S.sel && S.sel.grupo === c.grupo));
  k.caja.title = recuadro ? 'Arrastralo para ponerlo donde quieras' : '';
  k.caja.dataset.cid = c.id;
  k.caja.hidden = false;
}

/** Pone en su lugar lo que se ve de cada pista de arriba en el segundo tl. Devuelve las capas que quedaron a la vista. */
function colocarCapas(tl) {
  const vivas = [];
  if (!cp.zona) return vivas;
  const medio = medioVisor();
  const rm = medio.getBoundingClientRect(), rv = $('visor').getBoundingClientRect();
  // mientras se marca un objeto del video de abajo, lo de arriba no lo tiene que tapar
  const marcando = typeof obj !== 'undefined' && !!obj.marca;
  if (S.proy && S.info && !S.soloAudio && rm.height >= 20 && !marcando) {
    pistasDeArriba().forEach((p) => {
      let c = p.clips.find((x) => capaActivaEn(x, tl));
      // lo que se está arrastrando no desaparece aunque el cursor se salga de su clip
      if (!c && cp.arrastre && cp.arrastre.k.pid === p.id) c = p.clips.find((x) => x.id === cp.arrastre.cid);
      if (!c || !c.capa) return;
      const k = capaDe(p.id);
      if (k.clip && k.clip.id !== c.id) { k.pedido = null; k.img.removeAttribute('src'); }       // entró otro clip: la imagen del anterior no sirve
      k.clip = c;
      colocarCapa(k, c, tl, rm, rv);
      vivas.push(k);
    });
  }
  cp.capas.forEach((k) => { if (!vivas.includes(k)) esconderCapa(k); });
  return vivas;
}

/** En pausa: cada capa muestra la imagen del cuadro que le toca. */
function pintarCapasVisor() {
  if (!cp.zona || S.reproduciendo) return;
  const tl = S.proy && S.info ? tiempoDe(S.cuadro) : 0;
  colocarCapas(tl).forEach((k) => {
    if (k.video) { if (!k.video.paused) k.video.pause(); k.video.hidden = true; }
    k.img.hidden = false;
    pedirCuadroDeCapa(k, k.clip, tl, S.arrastrando ? ANCHO_LIVIANO : ANCHO_NITIDO);
  });
}

/* ---------- reproduciendo: un <video> mudo por capa, mantenido en hora ---------- */

/** Cuántas capas se mueven a la vez mientras se reproduce: en el teléfono una sola (las demás se ven quietas). */
function capasEnMovimiento() { return (fx.pistasDeVideo || 3) <= 2 ? 1 : 2; }

function videoDeCapa(k) {
  if (k.video) return k.video;
  const v = document.createElement('video');
  v.muted = true;
  v.defaultMuted = true;
  v.playsInline = true;
  v.setAttribute('playsinline', '');
  v.preload = 'auto';
  v.hidden = true;
  k.caja.appendChild(v);
  k.video = v;
  return v;
}

/** La capa se queda con una imagen quieta que se renueva cada tanto: un clip al revés, un archivo que no se puede reproducir
 *  acá, o una capa de más en el teléfono. */
function capaQuieta(k, c, tl) {
  if (k.video) { if (!k.video.paused) k.video.pause(); k.video.hidden = true; }
  k.videoCid = null;
  k.videoVisto = null;
  k.img.hidden = false;
  const ahora = performance.now();
  if (ahora - k.quieta < 400 && k.pedido && k.pedido.cid === c.id) return;
  k.quieta = ahora;
  pedirCuadroDeCapa(k, c, tl, ANCHO_LIVIANO);
}

function llevarVideoDeCapa(k, c, tl, url) {
  const v = videoDeCapa(k);
  const vel = c.velocidad || 1;
  const ts = Math.min(Math.max(c.desde + (tl - c.inicio) * vel, c.desde), Math.max(c.desde, c.hasta - 0.02));
  if (k.videoUrl !== url) {
    k.videoUrl = url;
    k.videoCid = null;
    v.src = url;
    v.load();
  }
  if (k.videoCid !== c.id) {                     // entró este clip: a su segundo, con su velocidad
    k.videoCid = c.id;
    try { v.currentTime = ts; } catch (e) { /* todavía no cargó: lo vuelve a llevar el control de abajo */ }
    try { v.playbackRate = vel; } catch (e) { /* una velocidad que este WebView no admite: el control de abajo lo mantiene en hora a saltos */ }
  } else if (!v.seeking && v.readyState >= 1 && Math.abs(v.currentTime - ts) > 0.3 * Math.max(1, vel)) {
    try { v.currentTime = ts; } catch (e) { /* idem */ }      // se corrió más de unas décimas: se lo vuelve a llevar
  }
  if (v.paused && performance.now() >= (k.reintentar || 0)) {        // también si está buscando su lugar: arranca cuando llega
    const pr = v.play();
    if (pr && pr.catch) pr.catch(() => { k.reintentar = performance.now() + 1000; });      // si no lo dejan arrancar, no se insiste en cada vuelta
  }
  // se muestra cuando ya tiene la imagen de su lugar; hasta entonces queda la imagen quieta. Una vez que se mostró se queda,
  // aunque después tenga que buscar de nuevo (si no, en cada búsqueda parpadearía la imagen quieta de cuando entró)
  if (v.readyState >= 2 && !v.seeking && !v.paused) k.videoVisto = c.id;
  const mostrar = k.videoVisto === c.id && v.readyState >= 2;
  v.hidden = !mostrar;
  k.img.hidden = mostrar;
  if (!mostrar && !(k.pedido && k.pedido.cid === c.id)) pedirCuadroDeCapa(k, c, tl, ANCHO_LIVIANO);
}

/** Cada vuelta de la reproducción (lo llama previaTick): las capas en su lugar y sus videos en hora. */
function capasTick(tl) {
  if (!cp.zona) return;
  const vivas = colocarCapas(tl);
  let moviendose = 0;
  // de arriba hacia abajo: si no se pueden mover todas, se mueve la de más arriba, que es la que tapa
  vivas.slice().reverse().forEach((k) => {
    const c = k.clip;
    const url = urlDeFuente(c.fuente);
    if (!url || c.reversa || moviendose >= capasEnMovimiento()) { capaQuieta(k, c, tl); return; }
    moviendose += 1;
    llevarVideoDeCapa(k, c, tl, url);
  });
}

/** Se saltó a otro lugar mientras se reproduce: los videos de las capas se vuelven a llevar. */
function capasInicio() {
  cp.capas.forEach((k) => { k.videoCid = null; k.videoVisto = null; k.pedido = null; });
}

/** Se frenó la reproducción: las capas vuelven a ser imágenes, con el cuadro exacto. */
function capasFin() {
  cp.capas.forEach((k) => {
    if (k.video) { k.video.pause(); k.video.hidden = true; }
    k.videoCid = null;
    k.videoVisto = null;
    k.img.hidden = false;
    k.pedido = null;
  });
}

/* WebKitGTK (Linux) solo deja arrancar un medio dentro de un gesto de la persona, y a uno que ya arrancó una vez lo deja seguir
   después (ver previaCebar en web/edicion.js). Los videos de las capas arrancan más tarde, desde el bucle: por las dudas se
   ceban igual que los audios, mudos, dentro del clic o la tecla de reproducir. */
function capasCebar() {
  if (!S.proy || !cp.zona) return;
  const tl = tiempoDe(S.cuadro);
  pistasDeArriba().forEach((p) => {
    const c = p.clips.find((x) => finClip(x) > tl && !x.reversa);
    const url = c ? urlDeFuente(c.fuente) : '';
    if (!url) return;
    const k = capaDe(p.id);
    const v = videoDeCapa(k);
    if (v.cebado || v.cebando) return;
    if (k.videoUrl !== url) { k.videoUrl = url; k.videoCid = null; v.src = url; v.load(); }
    v.cebando = true;
    let promesa = null;
    try { promesa = v.play(); } catch (e) { promesa = null; }
    const listo = (anduvo) => { v.cebando = false; v.cebado = anduvo; if (anduvo && !(S.reproduciendo && k.videoCid)) v.pause(); };
    if (promesa && promesa.then) promesa.then(() => listo(true), () => listo(false)); else listo(false);
  });
}

/* ---------- arrastrar el recuadro en el visor (como el logo) y elegir el clip con un clic ---------- */

function engancharArrastreDeCapa(k) {
  const caja = k.caja;
  caja.addEventListener('pointerdown', (ev) => {
    if (ev.button !== 0 || !k.clip) return;
    ev.preventDefault();
    const r = caja.getBoundingClientRect();
    cp.arrastre = { k, cid: k.clip.id, grupo: k.clip.grupo, dx: ev.clientX - r.left, dy: ev.clientY - r.top, x0: ev.clientX, y0: ev.clientY, movio: false, params: null,
                    recuadro: k.clip.capa.params.modo === 'recuadro' };
    try { caja.setPointerCapture(ev.pointerId); } catch (err) { /* sin captura igual anda dentro del visor */ }
  });
  caja.addEventListener('pointermove', (ev) => {
    const a = cp.arrastre;
    if (!a || a.k !== k || !a.recuadro) return;
    if (!a.movio && Math.hypot(ev.clientX - a.x0, ev.clientY - a.y0) < 3) return;
    if (!a.movio) { a.movio = true; if (S.reproduciendo) pausar(); caja.classList.add('capa-visor--arrastrando'); }
    const rm = medioVisor().getBoundingClientRect(), r = caja.getBoundingClientRect();
    const sobraX = rm.width - r.width, sobraY = rm.height - r.height;
    const pct = (pos, sobra) => (sobra > 0.5 ? Math.round(Math.min(100, Math.max(0, pos / sobra * 100)) * 2) / 2 : 50);
    a.params = { posicion: 'libre', x: pct(ev.clientX - a.dx - rm.left, sobraX), y: pct(ev.clientY - a.dy - rm.top, sobraY) };
    pintarCapasVisor();
  });
  const soltar = () => {
    const a = cp.arrastre;
    if (!a || a.k !== k) return;
    cp.arrastre = null;
    caja.classList.remove('capa-visor--arrastrando');
    if (!a.movio) {                               // un clic: se elige ese clip, y el panel muestra su lugar en la imagen
      if (!(S.sel && S.sel.grupo === a.grupo)) { S.sel = { grupo: a.grupo, clip: a.cid }; actualizarSeleccion(); }
      return;
    }
    if (a.params) {
      // hasta que el motor confirma, se queda donde se soltó (si no, saltaría un instante al lugar viejo)
      cp.soltado = { cid: a.cid, params: a.params };
      const h = buscarClip(a.cid);
      const capa = h ? h.clip.capa : null;
      // si el lugar tiene claves, soltar pone (o cambia) la clave de x e y en la línea roja, en un solo paso de «Deshacer»
      const animado = capa && capa.params.posicion === 'libre' && capa.claves && (capa.claves.x || capa.claves.y);
      const pedido = animado ? operar('claves_poner', [a.cid, 'capa', lineaRoja(), { x: a.params.x, y: a.params.y }])
                             : operar('capa_cambiar', [a.cid, a.params]);
      Promise.resolve(pedido).finally(() => {
        if (cp.soltado && cp.soltado.params === a.params) cp.soltado = null;
        pintarCapasVisor();
      });
    }
    pintarCapasVisor();
  };
  caja.addEventListener('pointerup', soltar);
  caja.addEventListener('pointercancel', soltar);
}

/* ---------- el panel: «Lugar en la imagen» ---------- */

/** El video de encima elegido, o null. */
function capaElegida() {
  const v = elegidos().find((x) => esPistaDeArriba(x.pista));
  return v && v.clip.capa ? v : null;
}

function pintarCapaPanel() {
  if (!cp.seccion) return;
  const v = capaElegida();
  cp.seccion.hidden = !(v && fx.capa);
  cp.cuerpo.textContent = '';
  if (cp.seccion.hidden) return;
  const c = v.clip, cid = c.id, capa = c.capa;
  fx.capa.params.forEach((spec) => {
    const campo = document.createElement('label');
    campo.className = 'campo';
    campo.appendChild(document.createTextNode(spec.nombre));
    const valor = capa.params[spec.id] !== undefined ? capa.params[spec.id] : spec.defecto;
    if (spec.tipo === 'opcion') {
      campo.classList.add('campo--lista');
      const lista = document.createElement('select');
      lista.dataset.fxk = 'capa:' + spec.id;
      spec.opciones.forEach((o) => {
        const op = document.createElement('option');
        op.value = o.valor;
        op.textContent = o.nombre;
        lista.appendChild(op);
      });
      lista.value = valor;
      lista.addEventListener('change', () => operar('capa_cambiar', [cid, { [spec.id]: lista.value }]));
      campo.appendChild(lista);
    } else {
      const rango = document.createElement('input');
      rango.type = 'range';
      rango.min = String(spec.min);
      rango.max = String(spec.max);
      rango.step = String(spec.paso);
      const conClaves = !!(spec.animable && clavesCapa(capa)[spec.id]);
      // con claves, el deslizador muestra el valor en la línea roja
      const visto = conClaves ? valorAnimado(c, capa, spec.id, lineaRoja(), valor) : valor;
      rango.value = String(visto);
      rango.dataset.fxk = 'capa:' + spec.id;
      const salida = document.createElement('output');
      salida.textContent = formatoNumero(visto, spec);
      // mientras se arrastra: solo el número y el visor; se guarda UN cambio al soltar (no llenar el historial)
      rango.addEventListener('input', () => {
        salida.textContent = formatoNumero(rango.value, spec);
        cp.sobre = { cid, id: spec.id, valor: Number(rango.value) };
        pintarCapasVisor();
      });
      rango.addEventListener('change', () => {
        cp.sobre = null;
        const n = Number(rango.value);
        const h = buscarClip(cid);
        // con claves que cuentan, mover el deslizador pone (o cambia) la clave de la línea roja
        const dueno = h ? { claves: clavesCapa(h.clip.capa) } : null;
        if (!guardarAjuste(cid, 'capa', spec.id, dueno, n, () => operar('capa_cambiar', [cid, { [spec.id]: n }]))) pintarCapaPanel();
      });
      campo.appendChild(salida);
      campo.appendChild(rango);
      if (spec.animable) {
        campo.classList.add('campo--kf');
        const ctl = crearControlClaves({
          cid, eid: 'capa', id: spec.id, nombre: spec.nombre,
          dueno: () => { const h = buscarClip(cid); return h ? h.clip.capa : null; },
          valor: () => Number(rango.value),
          al_mover: (x) => {
            if (x === null || document.activeElement === rango) return;
            rango.value = String(x);
            salida.textContent = formatoNumero(x, spec);
          }
        });
        campo.appendChild(ctl.caja);
      }
    }
    // un ajuste que solo cuenta con cierta opción (el lugar a mano, el tamaño del recuadro) se esconde con las otras
    if (spec.solo_si && Object.keys(spec.solo_si).some((id) => capa.params[id] !== spec.solo_si[id])) campo.hidden = true;
    cp.cuerpo.appendChild(campo);
  });
  if (capa.params.modo === 'recuadro') cp.cuerpo.appendChild(filaPegarCapa(c));
  const nota = document.createElement('p');
  nota.className = 'fx__nota';
  nota.textContent = capa.params.modo === 'recuadro'
    ? 'El recuadro también se arrastra en el visor. El visor muestra el archivo: los efectos de este clip se ven en «Vista previa» (P) y al exportar.'
    : 'Tapa lo de abajo mientras dura; el sonido de abajo sigue. Los efectos de este clip se ven en «Vista previa» (P) y al exportar.';
  cp.cuerpo.appendChild(nota);
}

/* «Pegar a un objeto»: el recuadro sigue a algo que se mueve en el video de ABAJO (claves de lugar). El objeto se elige entre
   los del archivo que está debajo en la línea roja, o se marca ahí mismo en el visor (web/objetos.js). */
function filaPegarCapa(c) {
  const cid = c.id;
  const fila = document.createElement('div');
  fila.className = 'campo campo--objeto';
  fila.appendChild(document.createTextNode('Pegar a un objeto'));
  const tl = Math.min(Math.max(lineaRoja(), c.inicio), finClip(c) - 1e-3);
  const abajo = clipEn(pistaDe('V1'), tl);
  const objs = abajo ? objetosDeFuente(abajo.fuente) : [];
  const pegar = async (oid) => {
    let r;
    try { r = await llamar('objeto_pegar_capa', [cid, oid]); } catch (err) { r = { error: 'No pude pegar el recuadro: ' + mensajeDe(err) }; }
    if (r && r.proyecto) aplicarProyecto(r.proyecto);
    if (r && r.error) { avisar(r.error, 'ojo'); return; }
    S.sel = { grupo: c.grupo, clip: cid };
    actualizarSeleccion();
    avisar('El recuadro sigue al objeto: ' + r.resultado + ' claves de lugar. Se pueden retocar una por una.', 'info');
  };
  if (objs.length) {
    const lista = document.createElement('select');
    lista.dataset.fxk = 'capa:pegar';
    lista.setAttribute('aria-label', 'Objeto del video de abajo al que se pega el recuadro');
    objs.forEach((o) => {
      const op = document.createElement('option');
      op.value = o.id;
      op.textContent = o.nombre;
      lista.appendChild(op);
    });
    fila.appendChild(lista);
    const boton = document.createElement('button');
    boton.type = 'button';
    boton.className = 'boton boton--chico';
    boton.textContent = 'Pegar';
    boton.dataset.fxk = 'capa:pegar-ya';
    boton.title = 'El centro del recuadro va al centro del objeto en cada cuadro (las claves de lugar que haya se reemplazan)';
    boton.addEventListener('click', (ev) => { ev.preventDefault(); pegar(lista.value); });
    fila.appendChild(boton);
  }
  const nuevo = document.createElement('button');
  nuevo.type = 'button';
  nuevo.className = 'boton boton--chico fx__aca';
  nuevo.textContent = objs.length ? 'Marcar otro…' : 'Marcar uno en el visor…';
  nuevo.dataset.fxk = 'capa:pegar-marcar';
  nuevo.disabled = !!fx.faltaObjetos || !abajo;
  nuevo.title = fx.faltaObjetos || (abajo ? 'Hacé clic sobre el objeto del video de abajo en el visor; después se sigue solo y el recuadro va con él'
                                          : 'Llevá la línea roja a un momento donde este clip esté sobre el video de abajo');
  nuevo.addEventListener('click', (ev) => { ev.preventDefault(); if (abajo) empezarMarca(abajo.id, pegar); });
  fila.appendChild(nuevo);
  if (fx.faltaObjetos && typeof moAcceso === 'function') { const acceso = moAcceso('objetos'); if (acceso) fila.appendChild(acceso); }
  return fila;
}

/* ---------- enganches con el resto de la página ---------- */

// el panel: cada vez que se repinta el inspector (se eligió otro clip, volvió el proyecto), se repinta la sección
const _pintarInspectorCapas = window.pintarInspector;
window.pintarInspector = function () {
  const foco = claveFoco();
  _pintarInspectorCapas();
  pintarCapaPanel();
  if (foco && foco.indexOf('capa:') === 0) {
    const otra = document.querySelector('[data-fxk="' + foco.replace(/"/g, '') + '"]');
    if (otra) otra.focus();
  }
  pintarCapasVisor();
};

// el visor: las capas cambian con cada cuadro (se enganchan donde se pinta la posición, como el logo y los subtítulos)
const _pintarPosicionCapas = pintarPosicion;
pintarPosicion = function () {
  _pintarPosicionCapas();
  pintarCapasVisor();
};
window.addEventListener('resize', pintarCapasVisor);
if (typeof ResizeObserver === 'function') new ResizeObserver(() => { if (!S.reproduciendo) pintarCapasVisor(); }).observe($('visor'));

// la reproducción: las capas van con los audios extra
const _previaTickCapas = previaTick;
previaTick = function (tl) { _previaTickCapas(tl); capasTick(tl); };
const _previaInicioCapas = previaInicio;
previaInicio = function (t) { _previaInicioCapas(t); capasInicio(); };
const _previaFinCapas = previaFin;
previaFin = function () { _previaFinCapas(); capasFin(); pintarCapasVisor(); };
const _previaCebarCapas = previaCebar;
previaCebar = function () { _previaCebarCapas(); capasCebar(); };

// marcar un objeto del video de abajo: lo de arriba se esconde mientras tanto, y vuelve al terminar
const _pintarMarcaCapas = pintarMarca;
pintarMarca = function () { _pintarMarcaCapas(); pintarCapasVisor(); };
