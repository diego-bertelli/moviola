/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — edicion
   La linea de tiempo con clips, las herramientas (dividir, borrar, marcas, deshacer), el inspector
   (fundidos, volumen) y la vista previa de los fundidos y del audio extra.
   Se carga despues de app.js y usa su estado (S, L, el, llamar, avisar...).
   El modelo de edicion vive en el motor (motor/proyecto.py): aca solo se piden operaciones y se
   dibuja el proyecto que vuelve. NUNCA se guardan referencias a clips: despues de cada operacion
   (y de cada error) el motor manda el proyecto completo.
   ============================================================ */
'use strict';

const ed = {
  barra:       $('edicion'),
  btnEntrada:  $('btn-entrada'),
  btnSalida:   $('btn-salida'),
  btnLimpiar:  $('btn-limpiar-marcas'),
  btnDividir:  $('btn-dividir'),
  btnBorrar:   $('btn-borrar'),
  btnRecortar: $('btn-recortar'),
  btnNegro:    $('btn-negro'),
  btnNegroImagen: $('btn-negro-imagen'),
  btnPasarArriba: $('btn-pasar-arriba'),
  btnAPrincipal: $('btn-a-principal'),
  btnCerrarHueco: $('btn-cerrar-hueco'),
  huecoPanel:  $('hueco-panel'),
  btnDeshacer: $('btn-deshacer'),
  btnRehacer:  $('btn-rehacer'),
  btnAudio:    $('btn-agregar-audio'),
  inspector:   $('inspector'),
  titulo:      $('inspector-titulo'),
  fadeIn:      $('fade-in'),
  fadeInVal:   $('fade-in-valor'),
  fadeOut:     $('fade-out'),
  fadeOutVal:  $('fade-out-valor'),
  curva:       $('fade-curva'),
  campoColor:  $('campo-color'),
  color:       $('fade-color'),
  campoVol:    $('campo-volumen'),
  volumen:     $('volumen'),
  volumenVal:  $('volumen-valor'),
  btnSilenciar: $('btn-silenciar'),
  btnSeparar:  $('btn-separar'),
  btnMoverAntes: $('btn-mover-antes'),
  btnMoverDespues: $('btn-mover-despues'),
  btnSubirPista: $('btn-subir-pista'),
  btnBajarPista: $('btn-bajar-pista'),
  marcas:      $('marcas'),
  extras:      $('extras'),
  arriba:      $('arriba'),
  fundido:     $('fundido-visor'),
  pistaA1:     $('pista-audio')
};

/* ============================================================
   consultas sobre el proyecto
   ============================================================ */
function pistaDe(id) {
  return S.proy ? S.proy.pistas.find((p) => p.id === id) : null;
}

// Un clip dura en la linea de tiempo el tramo de la fuente dividido por la velocidad.
function finClip(c) { return c.inicio + (c.hasta - c.desde) / (c.velocidad || 1); }
function largoClip(c) { return (c.hasta - c.desde) / (c.velocidad || 1); }
function largoFuente(c) { return c.hasta - c.desde; }          // lo que usa de la fuente (para las miniaturas y el espectro)
function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }

/** Clip de una pista en el segundo t de la linea de tiempo (o null si hay un hueco). */
function clipEn(pista, t) {
  if (!pista) return null;
  for (const c of pista.clips) {
    if (t >= c.inicio - 1e-6 && t < finClip(c) - 1e-6) return c;
  }
  const u = pista.clips[pista.clips.length - 1];
  return (u && Math.abs(t - finClip(u)) < 1e-6) ? u : null;
}

function buscarClip(id) {
  if (!S.proy) return null;
  for (const p of S.proy.pistas) {
    for (const c of p.clips) if (c.id === id) return { pista: p, clip: c };
  }
  return null;
}

function clipsDelGrupo(grupo) {
  const out = [];
  if (!S.proy) return out;
  for (const p of S.proy.pistas) {
    for (const c of p.clips) if (c.grupo === grupo) out.push({ pista: p, clip: c });
  }
  return out;
}

/* ---------- los tramos en negro de la pista principal (2.1) ----------
   Un hueco es la FALTA de un clip en V1 (motor/proyecto.py). Lo que sigue despues de su ultimo clip no es uno: no hay nada que cerrar. */
/** Los huecos de la pista principal, en orden: [{inicio, fin}]. */
function huecosDePrincipal() {
  const v1 = pistaDe('V1');
  const out = [];
  let t = 0;
  (v1 ? v1.clips : []).forEach((c) => {
    if (c.inicio - t > HUECO_MINIMO) out.push({ inicio: t, fin: c.inicio });
    t = finClip(c);
  });
  return out;
}

function hayHuecos() { return S.segs.some((s) => s.negro); }

/** El hueco de la pista principal donde cae el segundo t, o null. */
function huecoEn(t) { return huecosDePrincipal().find((h) => t >= h.inicio - 1e-6 && t < h.fin - 1e-6) || null; }

/** Si mientras dura el clip c hay algun tramo negro en la pista principal. */
function tocaUnHueco(c) { return S.segs.some((s) => s.negro && s.inicio < finClip(c) - 1e-3 && s.fin > c.inicio + 1e-3); }

/** Los clips que estan elegidos (el video y su audio, o un audio extra). */
function elegidos() {
  if (!S.sel) return [];
  const g = clipsDelGrupo(S.sel.grupo);
  return g.length ? g : (buscarClip(S.sel.clip) ? [buscarClip(S.sel.clip)] : []);
}

/* ============================================================
   fundidos: la misma cuenta para dibujar la onda y para la vista previa
   (aproximada: el resultado exportado usa las curvas de ffmpeg)
   ============================================================ */
function curva(x, nombre) {
  x = clamp01(x);
  switch (nombre) {
    case 'qsin': return Math.sin(x * Math.PI / 2);
    case 'hsin': return (1 - Math.cos(x * Math.PI)) / 2;
    case 'log': return Math.log10(1 + 9 * x);
    case 'exp': return (Math.pow(10, x) - 1) / 9;
    case 'par': return x * x;
    case 'cub': return x * x * x;
    case 'squ': return Math.sqrt(x);
    default: return x;
  }
}

/** Ganancia (0 a 1) que le aplican los fundidos al clip c en el segundo t de la linea de tiempo. */
function gananciaFundido(c, t) {
  const largo = largoClip(c);
  const pos = Math.min(Math.max(t - c.inicio, 0), largo);
  let g = 1;
  if (c.fade_in > 1e-6 && pos < c.fade_in) g *= curva(pos / c.fade_in, c.curva_in);
  if (c.fade_out > 1e-6 && pos > largo - c.fade_out) g *= curva((largo - pos) / c.fade_out, c.curva_out);
  return g;
}

/* ============================================================
   carril de video: un bloque por clip, con sus miniaturas
   ============================================================ */
/** Las miniaturas del archivo `fid` (el principal, o uno de los otros videos del proyecto), o null si no hay. */
function tiraDe(fid) {
  if (!fid || fid === S.fidPrincipal) {
    return (S.tira && S.tiraCantidad && S.tiraAnchoMini)
      ? { img: S.tira, cant: S.tiraCantidad, ancho: S.tiraAnchoMini, alto: S.tiraAltoMini, dur: S.srcDuracion } : null;
  }
  const m = S.medios[fid];
  return (m && m.tira && m.tira_cantidad && m.tira_ancho_mini)
    ? { img: m.tira, cant: m.tira_cantidad, ancho: m.tira_ancho_mini, alto: Math.max(1, m.tira_alto_mini), dur: m.duracion } : null;
}

/* ---------- las pistas de video de arriba (2.0): «Video 2» y «Video 3» ----------
   La pista principal es V1. Un clip de V2 o V3 se ve ENCIMA de lo que haya abajo mientras dura (a pantalla completa o en un
   recuadro: su «lugar en la imagen», c.capa). Son pistas sueltas, como la música: un clip se pone donde uno quiere. */
function esPistaDeArriba(pista) { return !!pista && pista.tipo === 'video' && pista.id !== 'V1'; }

/** Las pistas de video de arriba que tienen algo, de la más baja a la más alta (V2, V3). */
function pistasDeArriba() {
  return S.proy ? S.proy.pistas.filter((p) => esPistaDeArriba(p) && p.clips.length).sort((a, b) => (a.id < b.id ? -1 : 1)) : [];
}

/** Cómo se le dice a una pista de video: «Video 2», «Video 3» (la principal es V1). */
function nombreDePista(id) { return id === 'V2' ? 'Video 2' : (id === 'V3' ? 'Video 3' : id); }

/** Si el grupo es de una pista de arriba (un video puesto encima, con o sin su audio enlazado). */
function esGrupoDeArriba(grupo) { return clipsDelGrupo(grupo).some((x) => esPistaDeArriba(x.pista)); }

/** El bloque de un clip de video para su carril: miniaturas, velocidad, transición, efectos, claves y fundidos.
 *  `caja`: el carril; `ancho`, `alto`: sus medidas; `dur`: lo que dura el proyecto. `arriba`: es de una pista de arriba. */
function bloqueDeClip(c, caja, ancho, alto, dur, arriba) {
    const x0 = Math.round(c.inicio / dur * ancho);
    const x1 = Math.round(finClip(c) / dur * ancho);
    const w = Math.max(1, x1 - x0);
    const bloque = document.createElement('div');
    bloque.className = 'clip clip--video' + (arriba ? ' clip--arriba' : '');
    bloque.dataset.clip = c.id;
    bloque.dataset.grupo = c.grupo;
    bloque.style.left = x0 + 'px';
    bloque.style.width = w + 'px';
    if (S.sel && S.sel.grupo === c.grupo) bloque.classList.add('clip--sel');

    const T = tiraDe(c.fuente);            // cada clip usa las miniaturas de SU archivo
    if (T) {
      const fondo = 'url("' + T.img + '")';
      const ideal = Math.max(8, T.ancho * (alto / T.alto));
      const celdas = Math.max(1, Math.round(w / ideal));
      const anchoCelda = w / celdas;
      const tam = (T.cant * anchoCelda).toFixed(2) + 'px 100%';
      for (let k = 0; k < celdas; k++) {
        // el cuadro de la fuente que esta en el centro de esta celda
        const frac = (k + 0.5) / celdas;
        const ts = c.desde + (c.reversa ? 1 - frac : frac) * largoFuente(c);
        const indice = Math.min(T.cant - 1, Math.max(0, Math.floor(ts / Math.max(T.dur, 1e-6) * T.cant)));
        const d = document.createElement('div');
        d.className = 'mini';
        d.style.width = (Math.round((k + 1) * anchoCelda) - Math.round(k * anchoCelda)) + 'px';
        d.style.backgroundImage = fondo;
        d.style.backgroundSize = tam;
        d.style.backgroundPosition = (-indice * anchoCelda).toFixed(2) + 'px 0';
        bloque.appendChild(d);
      }
    } else if (!arriba && !caja.querySelector('.tira__vacia')) {
      const p = document.createElement('p');
      p.className = 'tira__vacia';
      p.textContent = 'Sin miniaturas';
      caja.appendChild(p);
    }
    if ((c.velocidad || 1) !== 1 || c.reversa) {
      const ve = document.createElement('span');
      ve.className = 'clip__vel';
      ve.textContent = (c.reversa ? '◀ ' : '') + ((c.velocidad || 1) !== 1 ? String(Number((c.velocidad).toFixed(2))).replace('.', ',') + '×' : 'reversa');
      ve.title = 'Velocidad ' + String(Number((c.velocidad || 1).toFixed(2))).replace('.', ',') + '×' + (c.reversa ? ', al revés' : '');
      bloque.appendChild(ve);
    }
    [['in', c.transicion], ['out', c.transicion_salida]].forEach(([lado, t]) => {
      if (!t) return;
      const tr = document.createElement('span');
      tr.className = 'clip__trans' + (lado === 'out' ? ' clip__trans--sale' : '');
      tr.textContent = '⇄';
      const nombre = typeof fx !== 'undefined' && fx.transiciones && fx.transiciones[t.tipo] ? fx.transiciones[t.tipo].nombre : String(t.tipo).replace(/_/g, ' ');
      tr.title = (lado === 'in' ? 'Transición de entrada: ' : 'Transición de salida: ') + nombre + ', ' + t.duracion.toFixed(1).replace('.', ',') + ' s';
      bloque.appendChild(tr);
    });
    if (c.efectos && c.efectos.length) {
      const fx = document.createElement('span');
      fx.className = 'clip__fx';
      fx.textContent = 'fx';
      fx.title = c.efectos.length + (c.efectos.length === 1 ? ' efecto' : ' efectos');
      bloque.appendChild(fx);
    }
    if (arriba && c.capa && c.capa.params.modo === 'recuadro') {
      const r = document.createElement('span');
      r.className = 'clip__recuadro';
      r.textContent = '▣';
      r.title = 'En un recuadro';
      bloque.appendChild(r);
    }
    // las claves (keyframes) de sus efectos y de su lugar en la imagen: un rombo chico abajo, en el lugar de cada una. Del lugar,
    // solo las que cuentan (las de un recuadro que volvió a una de las nueve posiciones quedan guardadas pero no se usan: capas.js)
    const largo = Math.max(largoClip(c), 1e-6);
    const marcas = new Set();
    const delLugar = c.capa && typeof clavesCapa === 'function' ? [{ claves: clavesCapa(c.capa) }] : [];
    (c.efectos || []).concat(delLugar).forEach((e) => Object.values(e.claves || {}).forEach((l) => clavesEnLinea(c, l).forEach((t) => marcas.add(Math.round((t - c.inicio) * 1000)))));
    marcas.forEach((ms) => {
      const k = document.createElement('span');
      k.className = 'clip__kf';
      k.style.left = Math.min(100, Math.max(0, ms / 1000 / largo * 100)).toFixed(2) + '%';
      bloque.appendChild(k);
    });
    // el triángulo abre los carriles de claves del clip (y de su audio) debajo de la película (claves.js, fase 20)
    if (typeof botonCarrilesClaves === 'function') {
      const abrir = botonCarrilesClaves(c);
      if (abrir) bloque.appendChild(abrir);
    }
    // los fundidos se ven como un degradado en el borde del clip (el de un clip de arriba va hacia transparente, no a un color)
    ['in', 'out'].forEach((lado) => {
      // la transición de un clip de arriba pasa adentro del clip: se dibuja como un fundido
      const t = arriba ? (lado === 'in' ? c.transicion : c.transicion_salida) : null;
      const seg = t ? t.duracion : (lado === 'in' ? c.fade_in : c.fade_out);
      if (seg > 1e-6) {
        const f = document.createElement('div');
        f.className = 'clip__fundido clip__fundido--' + lado + (!arriba && c.color_fundido === 'blanco' ? ' clip__fundido--blanco' : '');
        f.style.width = (seg / largo * 100).toFixed(2) + '%';
        bloque.appendChild(f);
      }
    });
    return bloque;
}

function renderizarVideo() {
  renderizarArriba();
  const caja = el.tira;
  caja.textContent = '';
  const v1 = pistaDe('V1');
  if (!v1 || !v1.clips.length) return;

  const ancho = caja.clientWidth;
  const alto = caja.clientHeight;
  if (ancho < 8 || alto < 4) return;
  const dur = Math.max(S.duracion, 1e-6);

  const rotulo = document.createElement('span');
  rotulo.className = 'carril__rotulo';
  rotulo.textContent = 'V1';

  const fragmento = document.createDocumentFragment();
  v1.clips.forEach((c) => fragmento.appendChild(bloqueDeClip(c, caja, ancho, alto, dur, false)));
  huecosDePrincipal().forEach((h) => {
    const x0 = Math.round(h.inicio / dur * ancho), w = Math.max(1, Math.round(h.fin / dur * ancho) - x0);
    const d = document.createElement('div');
    d.className = 'hueco' + (S.hueco && Math.abs(S.hueco.inicio - h.inicio) < 1e-3 ? ' hueco--sel' : '');
    d.dataset.inicio = String(h.inicio);
    d.style.left = x0 + 'px';
    d.style.width = w + 'px';
    d.title = 'Tramo en negro: ' + (h.fin - h.inicio).toFixed(1).replace('.', ',') + ' s';
    if (w >= 46) d.textContent = 'Negro';
    fragmento.appendChild(d);
  });
  caja.appendChild(fragmento);
  caja.appendChild(rotulo);
}

/** Los carriles de las pistas de arriba, encima de la película: el de más arriba es la pista que tapa a las demás. */
function renderizarArriba() {
  const zona = ed.arriba;
  if (!zona) return;
  const pistas = pistasDeArriba().reverse();                 // V3 arriba, V2 abajo: como se ven en la imagen
  const existentes = new Map();
  // los carriles «destino» son los que se muestran vacíos mientras se arrastra un clip (linea-tiempo.js): no son de acá
  const habiaDestinos = !!zona.querySelector('.pista-arriba--destino');
  zona.querySelectorAll('.pista-arriba:not(.pista-arriba--destino)').forEach((d) => existentes.set(d.dataset.carril, d));
  existentes.forEach((d, id) => { if (!pistas.find((p) => p.id === id)) d.remove(); });
  const dur = Math.max(S.duracion, 1e-6);
  let antes = null;
  pistas.forEach((p) => {
    let d = existentes.get(p.id);
    if (!d) {
      d = document.createElement('div');
      d.className = 'pista-arriba';
      d.dataset.carril = p.id;
    }
    // en el orden de la lista (un carril nuevo puede ir antes de uno que ya estaba)
    if (antes ? antes.nextSibling !== d : zona.firstChild !== d) zona.insertBefore(d, antes ? antes.nextSibling : zona.firstChild);
    antes = d;
    d.textContent = '';
    const ancho = d.clientWidth, alto = d.clientHeight;
    const fragmento = document.createDocumentFragment();
    if (ancho >= 8 && alto >= 4) p.clips.forEach((c) => fragmento.appendChild(bloqueDeClip(c, d, ancho, alto, dur, true)));
    d.appendChild(fragmento);
    const rotulo = document.createElement('span');
    rotulo.className = 'carril__rotulo';
    rotulo.textContent = nombreDePista(p.id);
    d.appendChild(rotulo);
  });
  zona.hidden = !pistas.length;
  // si se redibuja en medio de un arrastre (la ventana cambió de tamaño), los carriles vacíos vuelven a su lugar
  if (habiaDestinos && typeof mostrarCarrilesDestino === 'function') mostrarCarrilesDestino(true);
}

/* ============================================================
   carriles de audio: el espectro de cada clip, con volumen y fundidos
   ============================================================ */
function picosDe(fid) {
  if (S.proy && S.proy.fuentes[fid] && fid === primeraFuente()) return S.picos;
  return S.picosFuente[fid] || null;
}

function primeraFuente() {
  return S.proy ? Object.keys(S.proy.fuentes)[0] : null;
}

async function cargarPicos(fid) {
  if (S.picosFuente[fid] !== undefined) return;
  S.picosFuente[fid] = null;
  try {
    const r = await llamar('picos_fuente', [fid]);
    S.picosFuente[fid] = Array.isArray(r.picos) ? r.picos : [];
  } catch (e) {
    S.picosFuente[fid] = [];
  }
  renderizarAudios();
}

function dibujarPistaAudio(lienzo, pista, vista) {
  const caja = lienzo.getBoundingClientRect();
  const w = Math.max(1, Math.floor(caja.width));
  const h = Math.max(1, Math.floor(caja.height));
  const dpr = window.devicePixelRatio || 1;
  lienzo.width = Math.round(w * dpr);
  lienzo.height = Math.round(h * dpr);
  const ctx = lienzo.getContext('2d');
  if (!ctx) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const cero = colorCss('--onda-cero', '#3E463A');
  ctx.fillStyle = cero;
  ctx.fillRect(0, Math.round(h / 2), w, 1);

  const dur = Math.max(S.duracion, 1e-6);
  const v0 = vista ? vista.ini : 0;                              // sin ventana, todo el proyecto a lo ancho; con ella (la onda grande con zoom), solo ese tramo
  const esc = w / (vista ? vista.largo : dur);
  const alta = colorCss('--onda-alta', '#AABDA2');
  const baja = colorCss('--onda-baja', '#67775F');
  const degradado = (y0, y1) => {
    const g = ctx.createLinearGradient(0, y0, 0, y1);
    g.addColorStop(0, alta);
    g.addColorStop(0.5, baja);
    g.addColorStop(1, alta);
    return g;
  };
  const filo = colorCss('--filo', '#14170F');
  const lampara = colorCss('--coral', '#FF6D5A');

  pista.clips.forEach((c) => {
    const f = S.proy.fuentes[c.fuente];
    const x0 = (c.inicio - v0) * esc;
    const x1 = (finClip(c) - v0) * esc;
    if (x1 < 0 || x0 > w) return;                                // fuera de la ventana
    const bloque = vista ? bloqueDeOnda(c, f, vista, w) : { picos: picosDe(c.fuente), s0: 0, span: f ? Math.max(f.duracion, 1e-6) : 1 };
    const picos = bloque.picos;
    const sel = !!(S.sel && (S.sel.grupo === c.grupo || S.sel.clip === c.id));

    if (picos && picos.length && f) {
      const largo = largoFuente(c);
      const ancho = Math.max(x1 - x0, 1e-6);
      ctx.globalAlpha = pista.silenciada ? 0.25 : 1;
      // estéreo: el canal izquierdo arriba y el derecho abajo, cada uno con su línea de cero; si no, una sola onda
      const carriles = bloque.canales ? [[bloque.canales[0], 0, h / 2], [bloque.canales[1], h / 2, h]] : [[picos, 0, h]];
      carriles.forEach(([losPicos, y0, y1]) => {
      const P = losPicos.length;
      const medio = (y0 + y1) / 2;
      const amp = (y1 - y0) / 2 - 2;
      if (bloque.canales) { ctx.fillStyle = cero; ctx.fillRect(0, Math.round(medio), w, 1); }
      ctx.fillStyle = degradado(y0, y1);
      for (let x = Math.max(0, Math.floor(x0)); x < Math.ceil(x1) && x < w; x++) {
        let f0 = clamp01((x - x0) / ancho);
        let f1 = clamp01((x + 1 - x0) / ancho);
        if (c.reversa) { const g0 = 1 - f1; f1 = 1 - f0; f0 = g0; }        // al revés, el espectro se lee de atras para adelante
        let i0 = Math.floor((c.desde + f0 * largo - bloque.s0) / bloque.span * P);
        let i1 = Math.ceil((c.desde + f1 * largo - bloque.s0) / bloque.span * P);
        if (i1 <= i0) i1 = i0 + 1;
        if (i0 < 0) i0 = 0;
        if (i1 > P) i1 = P;
        let mx = 0;
        let mn = 0;
        for (let i = i0; i < i1; i++) {
          const par = losPicos[i];
          if (!par) continue;
          if (par[1] > mx) mx = par[1];
          if (par[0] < mn) mn = par[0];
        }
        // la altura refleja el volumen y los fundidos del clip
        const tg = c.inicio + ((c.reversa ? 1 - (f0 + f1) / 2 : (f0 + f1) / 2)) * largoClip(c);
        const g = Math.min(valorAnimado(c, c, 'volumen', tg, c.volumen), 1.6) * gananciaFundido(c, tg);
        const arriba = Math.min(1, mx * g) * amp;
        const abajo = Math.min(1, -mn * g) * amp;
        ctx.fillRect(x, medio - arriba, 1, Math.max(1, arriba + abajo));
      }
      });
      ctx.globalAlpha = 1;
    }
    // borde del clip
    ctx.fillStyle = filo;
    ctx.fillRect(Math.round(x0), 0, 1, h);
    if (c.efectos && c.efectos.length && x1 - x0 > 26) {
      ctx.font = '700 10px "Segoe UI Variable Text", "Segoe UI", sans-serif';
      ctx.fillStyle = lampara;
      ctx.fillText('fx', x1 - 18, 14);
    }
    if (c.ancla === 'fijo' && !S.soloAudio && x1 - x0 > 44) {       // una chinche: este audio está fijo en la película (ancla.js)
      const px = x1 - (c.efectos && c.efectos.length ? 28 : 12);
      ctx.fillStyle = lampara;
      ctx.beginPath();
      ctx.arc(px, 7, 3.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillRect(px - 0.75, 9, 1.5, 7);
    }
    if (sel) {
      ctx.fillStyle = 'rgba(255, 109, 90, 0.16)';
      ctx.fillRect(x0, 0, x1 - x0, h);
      ctx.strokeStyle = lampara;
      ctx.lineWidth = 2;
      ctx.strokeRect(x0 + 1, 1, Math.max(0, x1 - x0 - 2), h - 2);
    }
  });
}

/* ============================================================
   zoom real de la onda grande (solo audio)
   La onda del carril trae 2000 picos de todo el archivo: en un audio largo cada columna resume segundos y acercar no muestra nada nuevo.
   Acá la onda grande tiene su propia ventana de tiempo (ini, largo) y, cuando se acerca, pide al motor los picos de ESE tramo
   (picos_rango: decodifica solo eso, con la frecuencia que haga falta). Mientras llegan, se dibuja con los picos de siempre.
   ============================================================ */
const ondaVista = { zoom: 1, ini: 0, arrastrando: false, cache: [], cola: new Map(), temporizador: null };
const ONDA_VENTANA_MIN = 0.02;             // segundos: a 48 kHz, unas mil muestras en pantalla

function ondaZoomMaximo() { return Math.max(1, S.duracion / ONDA_VENTANA_MIN); }

/** El tramo del proyecto que muestra la onda grande, siempre dentro de [0, duración]. */
function ventanaOnda() {
  const dur = Math.max(S.duracion, 1e-6);
  const zoom = Math.min(Math.max(ondaVista.zoom, 1), ondaZoomMaximo());
  const largo = dur / zoom;
  const ini = Math.min(Math.max(ondaVista.ini, 0), Math.max(0, dur - largo));
  return { ini, largo, fin: ini + largo, zoom };
}

function ondaReiniciar() {
  ondaVista.zoom = 1;
  ondaVista.ini = 0;
  ondaVista.cache = [];
  ondaVista.cola.clear();
}

/** Cambia el zoom dejando quieto el instante `t` en la fracción `fx` (0 a 1) del ancho. */
function ondaAplicarZoom(nuevo, t, fx) {
  if (!S.proy || !S.soloAudio) return;
  const v = ventanaOnda();
  if (t === undefined) { t = tiempoDe(S.cuadro); fx = (t - v.ini) / v.largo; if (fx < 0 || fx > 1) { t = v.ini + v.largo / 2; fx = 0.5; } }
  nuevo = Math.min(Math.max(nuevo, 1), ondaZoomMaximo());
  ondaVista.zoom = nuevo;
  ondaVista.ini = t - fx * (S.duracion / nuevo);
  renderizarOndaGrande();
}

function ondaDesplazar(fraccionDeVentana) {
  const v = ventanaOnda();
  ondaVista.ini = v.ini + fraccionDeVentana * v.largo;
  renderizarOndaGrande();
}

/* la regla de tiempo de la onda grande: de milésimas (cuando se mira una fracción de segundo) a horas */
const PASOS_REGLA_ONDA = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600, 7200];

/** «m:ss», con décimas, centésimas o milésimas según el paso (y horas, si el audio las tiene). */
function etiquetaReglaOnda(t, paso) {
  const dec = paso >= 1 ? 0 : (paso >= 0.1 ? 1 : (paso >= 0.01 ? 2 : 3));
  const mil = Math.round(t * 1000);
  const entero = Math.floor(mil / 1000);
  const h = Math.floor(entero / 3600);
  const m = Math.floor((entero % 3600) / 60);
  const s = entero % 60;
  let fin = String(s).padStart(2, '0');
  if (dec) fin += ',' + String(mil % 1000).padStart(3, '0').slice(0, dec);
  return (h ? h + ':' + String(m).padStart(2, '0') : String(m)) + ':' + fin;
}

/** Las marcas de la regla para una ventana y un ancho en píxeles: {paso, marcas: [{t, x, mayor, etiqueta}]}. */
function marcasReglaOnda(v, w) {
  const pxSeg = w / Math.max(v.largo, 1e-9);
  const paso = PASOS_REGLA_ONDA.find((p) => p * pxSeg >= 80) || PASOS_REGLA_ONDA[PASOS_REGLA_ONDA.length - 1];
  const sub = paso >= 5 ? 5 : (paso >= 1 ? 4 : 5);
  const chico = paso / sub;
  const marcas = [];
  for (let k = Math.ceil(v.ini / chico - 1e-9); k * chico <= v.fin + 1e-9 && marcas.length < 2000; k++) {
    const t = k * chico;
    const mayor = Math.abs(t / paso - Math.round(t / paso)) < 1e-6;
    marcas.push({ t, x: (t - v.ini) / v.largo * w, mayor, etiqueta: mayor ? etiquetaReglaOnda(t, paso) : '' });
  }
  return { paso, marcas };
}

function dibujarReglaOnda(v) {
  const c = $('onda-regla');
  if (!c) return;
  const w = Math.max(1, c.clientWidth), h = 18;
  const dpr = window.devicePixelRatio || 1;
  c.width = Math.round(w * dpr);
  c.height = Math.round(h * dpr);
  const ctx = c.getContext('2d');
  if (!ctx) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = colorCss('--texto-3', '#7A7599');
  ctx.strokeStyle = colorCss('--borde-fuerte', '#4A4470');
  ctx.font = '10px "Cascadia Mono", "Consolas", monospace';
  ctx.textBaseline = 'top';
  ctx.lineWidth = 1;
  const { marcas } = marcasReglaOnda(v, w);
  ctx.beginPath();
  marcas.forEach((m) => {
    const x = Math.round(m.x) + 0.5;
    ctx.moveTo(x, h);
    ctx.lineTo(x, m.mayor ? h - 9 : h - 4);
  });
  ctx.stroke();
  marcas.forEach((m) => { if (m.mayor) ctx.fillText(m.etiqueta, Math.min(Math.round(m.x) + 3, w - 52), 0); });
}

function pintarControlesOnda(v) {
  dibujarReglaOnda(v);
  const txt = $('ov-zoom');
  if (!txt) return;
  const z = v.zoom;
  txt.textContent = z <= 1.001 ? 'Ajustado' : (z < 10 ? z.toFixed(1).replace('.', ',') : String(Math.round(z))) + '×';
  $('ov-menos').disabled = z <= 1.001;
  $('ov-mas').disabled = z >= ondaZoomMaximo() - 0.001;
  const res = $('onda-resumen');
  res.hidden = z <= 1.001;
  if (z > 1.001) {
    const dur = Math.max(S.duracion, 1e-6);
    const ven = $('onda-resumen-ventana');
    ven.style.left = (v.ini / dur * 100) + '%';
    ven.style.width = Math.max(0.6, v.largo / dur * 100) + '%';
  }
}

/** Los picos que sirven para dibujar este clip en la ventana: los del tramo si ya llegaron, y si no, los de siempre. */
function bloqueDeOnda(c, f, vista, w) {
  const base = { picos: picosDe(c.fuente), s0: 0, span: f ? Math.max(f.duracion, 1e-6) : 1 };
  if (!base.picos || !f) return base;                                  // aun sin acercarse se pide: así se sabe si el audio es estéreo y se dibujan los dos canales
  const vel = c.velocidad || 1;
  const t0 = Math.max(c.inicio, vista.ini);
  const t1 = Math.min(finClip(c), vista.fin);
  if (t1 <= t0) return base;
  const largo = largoFuente(c);
  const fa = (t0 - c.inicio) / largoClip(c);
  const fb = (t1 - c.inicio) / largoClip(c);
  // el tramo de la fuente que se ve (al revés, se lee de atrás para adelante)
  const a = c.desde + (c.reversa ? 1 - fb : fa) * largo;
  const b = c.desde + (c.reversa ? 1 - fa : fb) * largo;
  const densidad = w / (vista.largo * vel);                            // columnas por segundo de la fuente
  const hit = ondaVista.cache.find((k) => k.fid === c.fuente && k.s0 <= a + 1e-6 && k.s1 >= b - 1e-6 && k.cubre >= densidad * 0.7);
  if (hit) return hit.picos.length ? { picos: hit.picos, canales: hit.canales, s0: hit.s0, span: hit.s1 - hit.s0 } : base;
  pedirPicosOnda(c.fuente, a, b, densidad, f.duracion);
  return base;
}

function pedirPicosOnda(fid, a, b, densidad, durF) {
  const margen = (b - a) * 0.5;                                          // un poco de más a cada lado: mover la ventana no pide de nuevo
  const s0 = Math.max(0, a - margen);
  const s1 = Math.min(durF, b + margen);
  if (s1 <= s0) return;
  const n = Math.min(8000, Math.max(50, Math.round(densidad * (s1 - s0))));
  ondaVista.cola.set(fid + '|' + s0.toFixed(3) + '|' + s1.toFixed(3) + '|' + n, { fid, s0, s1, n, cubre: densidad });
  clearTimeout(ondaVista.temporizador);
  ondaVista.temporizador = setTimeout(vaciarColaOnda, 120);              // mientras se gira la rueda, se pide solo lo último
}

async function vaciarColaOnda() {
  const pedidos = Array.from(ondaVista.cola.values());
  ondaVista.cola.clear();
  if (!S.soloAudio || !pedidos.length) return;
  await Promise.all(pedidos.map(async (p) => {
    let picos = [];
    let canales = null;
    let s0 = p.s0;
    let s1 = p.s1;
    try {
      const r = await llamar('picos_rango', [p.fid, p.s0, p.s1, p.n]);
      if (r && Array.isArray(r.picos)) {
        picos = r.picos; s0 = r.desde; s1 = r.hasta;
        if (Array.isArray(r.canales) && r.canales.length === 2) canales = r.canales;     // audio estéreo: izquierdo y derecho por separado
      }
    } catch (e) { /* queda con los picos de siempre */ }
    // si falló o vino vacío igual se anota (con picos vacíos): así no se pide una y otra vez lo mismo
    ondaVista.cache = ondaVista.cache.filter((k) => !(k.fid === p.fid && k.s0 === s0 && k.s1 === s1));
    ondaVista.cache.push({ fid: p.fid, s0, s1, picos, canales, cubre: p.cubre });
    if (ondaVista.cache.length > 12) ondaVista.cache.shift();
  }));
  renderizarOndaGrande();
}

/** Teclas de la onda grande: + y = acercan, − aleja, 0 ajusta. Devuelve true si la tecla era suya. */
function ondaTecla(e) {
  if (!S.soloAudio || !S.proy) return false;
  if (e.key === '+' || e.key === '=' || e.code === 'NumpadAdd') { ondaAplicarZoom(ventanaOnda().zoom * 1.5); return true; }
  if (e.key === '-' || e.code === 'NumpadSubtract') { ondaAplicarZoom(ventanaOnda().zoom / 1.5); return true; }
  if (e.key === '0' || e.code === 'Numpad0') { ondaAplicarZoom(1); return true; }
  return false;
}

(function () {
  const caja = $('onda-grande');
  $('ov-menos').addEventListener('click', (e) => { ondaAplicarZoom(ventanaOnda().zoom / 1.5); e.currentTarget.blur(); });
  $('ov-mas').addEventListener('click', (e) => { ondaAplicarZoom(ventanaOnda().zoom * 1.5); e.currentTarget.blur(); });
  caja.addEventListener('wheel', (e) => {
    if (!S.soloAudio || !S.proy) return;
    e.preventDefault();
    const r = caja.getBoundingClientRect();
    const fx = Math.min(1, Math.max(0, (e.clientX - r.left) / Math.max(r.width, 1)));
    const v = ventanaOnda();
    if (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) ondaDesplazar((e.deltaX || e.deltaY) > 0 ? 0.2 : -0.2);
    else ondaAplicarZoom(v.zoom * (e.deltaY < 0 ? 1.25 : 0.8), v.ini + fx * v.largo, fx);
  }, { passive: false });
  // el resumen de abajo: tocar o arrastrar lleva la ventana a ese lugar (su centro, donde se toca)
  const res = $('onda-resumen');
  let moviendo = false;
  const centrar = (e) => {
    const r = res.getBoundingClientRect();
    const f = Math.min(1, Math.max(0, (e.clientX - r.left) / Math.max(r.width, 1)));
    ondaVista.ini = f * S.duracion - ventanaOnda().largo / 2;
    renderizarOndaGrande();
  };
  res.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    moviendo = true;
    try { res.setPointerCapture(e.pointerId); } catch (err) { /* sin captura, igual anda */ }
    centrar(e);
  });
  res.addEventListener('pointermove', (e) => { if (moviendo) centrar(e); });
  ['pointerup', 'pointercancel'].forEach((n) => res.addEventListener(n, () => { moviendo = false; }));
})();

/* solo audio: la onda grande del visor. Es el carril A1 dibujado en grande (mismos cortes, volumen, fundidos y selección),
   más las marcas de entrada y salida; el cursor es un elemento aparte, así reproducir no redibuja la onda */
function renderizarOndaGrande() {
  if (!S.soloAudio || !S.proy) return;
  el.panelAudioDatos.textContent = formatoTiempo(S.duracion);       // con cortes, lo que dura es lo editado
  const lienzo = $('onda-grande-lienzo');
  const a1 = pistaDe('A1');
  const vista = ventanaOnda();
  dibujarPistaAudio(lienzo, a1 && S.picos.length ? a1 : { clips: [] }, vista);
  pintarControlesOnda(vista);
  moverCursorOndaGrande(true);
  const a = S.marcaIn;
  const b = S.marcaOut;
  const ctx = lienzo.getContext('2d');
  if (!ctx || (a == null && b == null)) return;
  const w = lienzo.clientWidth;
  const h = lienzo.clientHeight;
  const x = (t) => (t - vista.ini) / vista.largo * w;
  ctx.fillStyle = 'rgba(183, 171, 255, 0.18)';
  if (a != null && b != null) ctx.fillRect(x(Math.min(a, b)), 0, Math.abs(x(b) - x(a)), h);
  ctx.fillStyle = colorCss('--onda-alta', '#B7ABFF');
  [a, b].forEach((t) => { if (t != null && t >= vista.ini && t <= vista.fin) ctx.fillRect(Math.round(x(t)) - 1, 0, 2, h); });
}

function moverCursorOndaGrande(sinSeguir) {
  if (!S.soloAudio) return;
  const t = tiempoDe(S.cuadro);
  let v = ventanaOnda();
  if (!sinSeguir && ondaVista.zoom > 1.001 && (t < v.ini || t > v.fin) && !ondaVista.arrastrando) {
    // con zoom el cursor no se pierde de vista: al reproducir se pasa de «pagina»; al saltar, se lo trae al medio
    ondaVista.ini = S.reproduciendo ? t - v.largo * 0.08 : t - v.largo / 2;
    requestAnimationFrame(renderizarOndaGrande);
    v = ventanaOnda();
  }
  const cur = $('onda-grande-cursor');
  const f = (t - v.ini) / v.largo;
  cur.hidden = f < -0.001 || f > 1.001;
  cur.style.left = (Math.min(1, Math.max(0, f)) * 100) + '%';
}

(function () {
  const caja = $('onda-grande');
  let arrastrando = false;
  const dedos = new Map();                               // los dedos apoyados: pointerId -> x. Con dos, se pellizca (zoom y desplazamiento)
  let pellizco = null;                                   // {d0, z0, t, cuadro}: distancia y zoom al empezar, y el instante que estaba entre los dedos
  let seleccion = null;                                  // con Mayús, arrastrar marca el tramo (Entrada y Salida) en vez de mover el cursor
  const tiempoEn = (e) => {
    const r = caja.getBoundingClientRect();
    const f = Math.min(1, Math.max(0, (e.clientX - r.left) / Math.max(r.width, 1)));
    const v = ventanaOnda();
    return Math.min(S.duracion, v.ini + f * v.largo);
  };
  const seleccionar = (e) => {
    const t = tiempoEn(e);
    if (Math.abs(t - seleccion) < 1e-3) return;
    S.marcaIn = Math.min(seleccion, t);
    S.marcaOut = Math.max(seleccion, t);
    pintarMarcas();
    actualizarHerramientas();
  };
  const ir = (e) => {
    const r = caja.getBoundingClientRect();
    const f = Math.min(1, Math.max(0, (e.clientX - r.left) / Math.max(r.width, 1)));
    const v = ventanaOnda();
    irA(cuadroDe(Math.min(S.duracion, v.ini + f * v.largo)), ANCHO_LIVIANO);
  };
  const entreDedos = () => {
    const xs = Array.from(dedos.values());
    const r = caja.getBoundingClientRect();
    return { d: Math.max(1, Math.abs(xs[0] - xs[1])), fx: ((xs[0] + xs[1]) / 2 - r.left) / Math.max(r.width, 1) };
  };
  // Con dos dedos: separarlos acerca, juntarlos aleja, y moverlos juntos desplaza. El instante que estaba entre los dedos
  // sigue entre los dedos, así que no hace falta ningún otro control en el teléfono.
  const pellizcar = () => {
    if (!pellizco || dedos.size < 2) return;
    const { d, fx } = entreDedos();
    const zoom = Math.min(Math.max(pellizco.z0 * d / pellizco.d0, 1), ondaZoomMaximo());
    ondaVista.zoom = zoom;
    ondaVista.ini = pellizco.t - Math.min(1, Math.max(0, fx)) * (S.duracion / zoom);
    if (!pellizco.cuadro) pellizco.cuadro = requestAnimationFrame(() => { if (pellizco) pellizco.cuadro = 0; renderizarOndaGrande(); });
  };
  caja.addEventListener('pointerdown', (e) => {
    if (!S.info || e.button !== 0) return;
    e.preventDefault();
    dedos.set(e.pointerId, e.clientX);
    try { caja.setPointerCapture(e.pointerId); } catch (err) { /* sin captura, igual anda */ }
    ondaVista.arrastrando = true;                        // mientras se arrastra el cursor, la ventana no se mueve sola
    if (dedos.size === 2) {                              // el segundo dedo: deja de ser «ir a un lugar» y pasa a ser pellizco
      arrastrando = false;
      seleccion = null;
      const { d, fx } = entreDedos();
      const v = ventanaOnda();
      pellizco = { d0: d, z0: v.zoom, t: v.ini + Math.min(1, Math.max(0, fx)) * v.largo, cuadro: 0 };
      return;
    }
    if (dedos.size > 2) return;
    arrastrando = true;
    if (e.shiftKey) { seleccion = tiempoEn(e); seleccionar(e); return; }
    seleccion = null;
    ir(e);
  });
  caja.addEventListener('pointermove', (e) => {
    if (dedos.has(e.pointerId)) dedos.set(e.pointerId, e.clientX);
    if (pellizco) { pellizcar(); return; }
    if (arrastrando) { if (seleccion != null) seleccionar(e); else ir(e); }
  });
  ['pointerup', 'pointercancel'].forEach((n) => caja.addEventListener(n, (e) => {
    dedos.delete(e.pointerId);
    if (dedos.size < 2) pellizco = null;                 // el dedo que queda no mueve el cursor: hay que volver a tocar
    arrastrando = false;
    if (!dedos.size) ondaVista.arrastrando = false;
  }));
  if (typeof ResizeObserver === 'function') new ResizeObserver(() => requestAnimationFrame(renderizarOndaGrande)).observe(caja);
})();

function renderizarAudios() {
  if (!S.proy) return;
  renderizarOndaGrande();
  // A1: el carril de siempre
  const a1 = pistaDe('A1');
  el.sinAudio.hidden = S.soloAudio || !!(a1 && a1.clips.length && S.picos.length);
  el.onda.hidden = !(a1 && a1.clips.length && S.picos.length);
  if (a1 && a1.clips.length && S.picos.length) dibujarPistaAudio(el.onda, a1);

  // audios extra: un carril por pista
  const extras = S.proy.pistas.filter((p) => p.tipo === 'audio' && p.id !== 'A1');
  const existentes = new Map();
  ed.extras.querySelectorAll('.pista-extra').forEach((d) => existentes.set(d.dataset.carril, d));
  existentes.forEach((d, id) => { if (!extras.find((p) => p.id === id)) d.remove(); });
  extras.forEach((p) => {
    let d = existentes.get(p.id);
    if (!d) {
      d = document.createElement('div');
      d.className = 'pista-extra';
      d.dataset.carril = p.id;
      const lienzo = document.createElement('canvas');
      const r = document.createElement('span');
      r.className = 'carril__rotulo';
      d.appendChild(lienzo);
      d.appendChild(r);
      ed.extras.appendChild(d);
    }
    d.querySelector('.carril__rotulo').textContent = p.id + (p.silenciada ? ' · silenciada' : '');
    p.clips.forEach((c) => cargarPicos(c.fuente));
    dibujarPistaAudio(d.querySelector('canvas'), p);
  });
}

/* ============================================================
   seleccion de clips (clic en la linea de tiempo)
   ============================================================ */
function seleccionarEn(e) {
  if (!S.proy) return;
  const t = fraccionDeEvento(e) * S.duracion;
  const carril = e.target && e.target.closest ? e.target.closest('[data-carril]') : null;
  let c = null;
  if (carril) c = clipEn(pistaDe(carril.dataset.carril), t);
  S.sel = c ? { grupo: c.grupo, clip: c.id } : null;
  S.hueco = !c && carril && carril.dataset.carril === 'V1' ? huecoEn(t) : null;
  actualizarSeleccion();
}

function actualizarSeleccion() {
  if (S.sel) S.hueco = null;
  el.tira.querySelectorAll('.hueco').forEach((d) => { d.classList.toggle('hueco--sel', !!S.hueco && Math.abs(Number(d.dataset.inicio) - S.hueco.inicio) < 1e-3); });
  el.carriles.querySelectorAll('.clip').forEach((b) => {
    b.classList.toggle('clip--sel', !!(S.sel && b.dataset.grupo === S.sel.grupo));
  });
  renderizarAudios();
  pintarInspector();
  actualizarHerramientas();
}

/* ============================================================
   marcas de entrada y salida
   ============================================================ */
function pintarMarcas() {
  renderizarOndaGrande();
  ed.marcas.textContent = '';
  const dur = Math.max(S.duracion, 1e-6);
  const a = S.marcaIn;
  const b = S.marcaOut;
  if (a != null && b != null) {
    const d = document.createElement('div');
    d.className = 'rango';
    const i = Math.min(a, b);
    const o = Math.max(a, b);
    d.style.left = (i / dur * 100) + '%';
    d.style.width = ((o - i) / dur * 100) + '%';
    ed.marcas.appendChild(d);
  } else if (a != null || b != null) {
    const d = document.createElement('div');
    d.className = 'marca-corte';
    d.style.left = ((a != null ? a : b) / dur * 100) + '%';
    d.textContent = a != null ? 'E' : 'S';
    ed.marcas.appendChild(d);
  }
}

function marcarEntrada() {
  if (!S.proy) return;
  S.marcaIn = tiempoDe(S.cuadro);
  if (S.marcaOut != null && S.marcaOut <= S.marcaIn) S.marcaOut = null;
  pintarMarcas();
  actualizarHerramientas();
}

function marcarSalida() {
  if (!S.proy) return;
  S.marcaOut = tiempoDe(S.cuadro);
  if (S.marcaIn != null && S.marcaIn >= S.marcaOut) S.marcaIn = null;
  pintarMarcas();
  actualizarHerramientas();
}

function limpiarMarcas() {
  S.marcaIn = S.marcaOut = null;
  pintarMarcas();
  actualizarHerramientas();
}

/* ============================================================
   operaciones
   ============================================================ */
// Las operaciones salen de a una y en orden: dos pedidos en vuelo podrian responder al reves y dejar en pantalla
// un proyecto viejo (pasa al mantener apretada una tecla).
let colaOperar = Promise.resolve();
/** Pone `fn` (que cambia el proyecto) en la misma fila que las ediciones: sacar un medio o sumar un audio no se adelantan a un
 *  Ctrl+Z que todavia esta esperando. */
function enCola(fn) {
  const hecho = colaOperar.then(fn);
  colaOperar = hecho.catch(() => {});
  return hecho;
}
function operar(nombre, args) {
  return enCola(() => operarYa(nombre, args));
}

async function operarYa(nombre, args) {
  let r;
  try {
    r = await llamar('editar_' + nombre, args || []);
  } catch (e) {
    avisar('No pude hacer ese cambio: ' + mensajeDe(e), 'ojo');
    return null;
  }
  if (r.proyecto) aplicarProyecto(r.proyecto);
  if (r.error) {
    avisar(r.error, 'ojo');
    return null;
  }
  return r;
}

async function accionDividir() {
  if (!S.proy) return;
  await operar('dividir', [tiempoDe(S.cuadro)]);
}

async function accionBorrar() {
  if (!S.proy) return;
  if (S.marcaIn != null && S.marcaOut != null) {
    const r = await operar('borrar_rango', [Math.min(S.marcaIn, S.marcaOut), Math.max(S.marcaIn, S.marcaOut)]);
    if (r) limpiarMarcas();
    return;
  }
  if (S.hueco) { await cerrarHueco(); return; }
  const clips = elegidos();
  if (!clips.length) {
    avisar('Tocá un clip en la línea de tiempo, o marcá una entrada (I) y una salida (O).', 'ojo');
    return;
  }
  const soloExtra = clips.length === 1 && clips[0].pista.id !== 'V1' && clips[0].pista.id !== 'A1';
  const r = soloExtra ? await operar('eliminar_clip', [clips[0].clip.id]) : await operar('borrar_grupo', [S.sel.grupo]);
  if (r) S.sel = null;
  actualizarSeleccion();
}

/** El clip elegido, si es de la pista principal (con su video): {pista, clip}, o null. */
function principalElegido() { return elegidos().find((x) => x.pista.id === 'V1') || null; }

/** «En negro»: saca el tramo marcado, o el clip elegido, y deja su lugar en negro. `que`: 'todo' o 'imagen' (el sonido sigue). */
async function accionNegro(que) {
  if (!S.proy || S.soloAudio) return;
  const rango = S.marcaIn != null && S.marcaOut != null;
  const v = principalElegido();
  if (!rango && !v) {
    avisar('Tocá un clip en la línea de tiempo, o marcá una entrada (I) y una salida (O).', 'ojo');
    return;
  }
  const r = rango ? await operar('dejar_en_negro_rango', [Math.min(S.marcaIn, S.marcaOut), Math.max(S.marcaIn, S.marcaOut), que])
                  : await operar('dejar_en_negro', [v.clip.grupo, que]);
  if (!r) return;
  if (rango) limpiarMarcas();
  // queda elegido el tramo que se hizo: el panel ofrece cerrarlo
  S.sel = null;
  S.hueco = huecoEn((r.resultado.desde + r.resultado.hasta) / 2);
  actualizarSeleccion();
  if (r.resultado.al_final) avisar('Era lo último de la película: ahora termina antes. «Deshacer» (Ctrl+Z) lo devuelve.', 'info');
}

/** Saca el tramo en negro elegido: lo que sigue se corre, en todas las pistas. */
async function cerrarHueco() {
  if (!S.hueco) return;
  const r = await operar('cerrar_hueco', [(S.hueco.inicio + S.hueco.fin) / 2]);
  if (r) S.hueco = null;
  actualizarSeleccion();
}

/** Pasa el clip elegido de la pista principal a una de arriba, en el mismo momento. */
async function pasarEncima() {
  const v = principalElegido();
  if (!v) return;
  const r = await operar('pasar_arriba', [v.clip.grupo]);
  if (r) { S.sel = { grupo: r.resultado.grupo, clip: r.resultado.clip }; actualizarSeleccion(); }
}

/** Pasa un video de encima a la pista principal. Sin `t`, donde está. */
async function bajarALaPrincipal(grupo, t) {
  const r = await operar('bajar_a_la_principal', t === undefined ? [grupo] : [grupo, t]);
  if (!r) return null;
  S.sel = { grupo: r.resultado.grupo, clip: r.resultado.clip };
  actualizarSeleccion();
  if (r.resultado.corrio) avisar('Ahí había otro clip: entró en el corte más cercano y se corrió lo que sigue. «Deshacer» (Ctrl+Z) lo devuelve.', 'info');
  if (r.resultado.perdio_lugar) avisar('En la pista principal se ve a pantalla completa: se sacaron su recuadro, su opacidad y las claves de su lugar. «Deshacer» (Ctrl+Z) lo devuelve.', 'info');
  if (r.resultado.perdio_transicion) avisar('En la pista principal las transiciones van entre dos clips pegados: se sacaron las que tenía este. «Deshacer» (Ctrl+Z) lo devuelve.', 'info');
  return r;
}

async function accionRecortar() {
  if (S.marcaIn == null || S.marcaOut == null) {
    avisar('Marcá una entrada (I) y una salida (O) para quedarte solo con ese tramo.', 'ojo');
    return;
  }
  const r = await operar('recortar_a', [Math.min(S.marcaIn, S.marcaOut), Math.max(S.marcaIn, S.marcaOut)]);
  if (r) limpiarMarcas();
}

async function accionAgregarAudio() {
  if (!S.proy) return;
  let r;
  try {
    r = await llamar('elegir_archivo');
  } catch (e) {
    avisar('No pude abrir el selector de archivos.');
    return;
  }
  if (!r || r.cancelado) return;
  if (r.error) { avisar(r.error); return; }
  try {
    r = await llamar('agregar_audio', [r.ruta, tiempoDe(S.cuadro)]);
  } catch (e) {
    avisar('No pude agregar ese audio: ' + mensajeDe(e));
    return;
  }
  if (r.proyecto) aplicarProyecto(r.proyecto);
  if (r.error) { avisar(r.error, 'ojo'); return; }
  const f = S.proy.fuentes[r.fuente];
  if (f && !f.web_compatible) {
    avisar('Ese audio (' + (f.codec || 'formato desconocido') + ') no se puede escuchar desde esta ventana, pero va a sonar en lo que exportes.', 'ojo');
  }
  S.sel = { grupo: r.proyecto.pistas.flatMap((p) => p.clips).find((c) => c.id === r.clip).grupo, clip: r.clip };
  actualizarSeleccion();
}

/* ============================================================
   herramientas
   ============================================================ */
function actualizarHerramientas() {
  const p = S.proy;
  const hay = !!p;
  const rango = S.marcaIn != null && S.marcaOut != null;
  ed.btnDividir.disabled = !hay;
  ed.btnBorrar.disabled = !hay || !(rango || S.sel || S.hueco);
  ed.btnNegro.hidden = S.soloAudio;
  ed.btnNegro.disabled = !hay || !(rango || principalElegido());
  ed.btnRecortar.disabled = !hay || !rango;
  ed.btnEntrada.classList.toggle('herr--activa', S.marcaIn != null);
  ed.btnSalida.classList.toggle('herr--activa', S.marcaOut != null);
  ed.btnLimpiar.disabled = S.marcaIn == null && S.marcaOut == null;
  ed.btnDeshacer.disabled = !hay || !p.puede_deshacer;
  ed.btnRehacer.disabled = !hay || !p.puede_rehacer;
  ed.btnAudio.disabled = !hay;
  const txt = $('btn-borrar-txt');          // el boton lleva un icono: solo cambia la etiqueta
  // «y juntar» solo cuando de verdad corre lo que sigue, para que se lea como par de «Borrar y dejar negro»: con un video de
  // encima o una música elegidos no corre nada, y en un proyecto de solo audio no hay par
  const junta = !S.soloAudio && !!(rango || S.hueco || !S.sel || principalElegido());
  if (txt) txt.textContent = rango ? (junta ? 'Borrar tramo y juntar' : 'Borrar tramo') : (junta ? 'Borrar y juntar' : 'Borrar');
  pintarTramo(rango);
}

/* ============================================================
   efectos sobre el tramo marcado (solo audio): silencio, volumen, fundidos, normalizar, invertir
   ============================================================ */
function pintarTramo(rango) {
  const caja = $('tramo-audio');
  if (!caja) return;
  caja.querySelectorAll('button').forEach((b) => { b.disabled = !rango; });
  $('tramo-aviso').hidden = !!rango;
}

/** Aplica una acción al tramo entre las marcas. Cambia el proyecto como cualquier edición (un solo «Deshacer»). */
async function accionTramo(accion, valor) {
  if (!S.proy || S.marcaIn == null || S.marcaOut == null) return;
  const a = Math.min(S.marcaIn, S.marcaOut);
  const b = Math.max(S.marcaIn, S.marcaOut);
  if (accion === 'normalizar') {
    await enCola(async () => {
      let r;
      try {
        r = await llamar('tramo_normalizar', [a, b, -1]);
      } catch (e) {
        avisar('No pude hacer ese cambio: ' + mensajeDe(e), 'ojo');
        return;
      }
      if (r.proyecto) aplicarProyecto(r.proyecto);
      if (r.error) avisar(r.error, 'ojo');
    });
    return;
  }
  await operar('aplicar_a_tramo', [a, b, accion, valor === undefined ? null : valor]);
}

(function () {
  const acciones = [['tr-silencio', 'silencio'], ['tr-fade-in', 'fundido_entrada'], ['tr-fade-out', 'fundido_salida'], ['tr-normalizar', 'normalizar'], ['tr-invertir', 'invertir']];
  acciones.forEach(([id, accion]) => $(id).addEventListener('click', (e) => { accionTramo(accion); e.currentTarget.blur(); }));
  $('tr-aplicar').addEventListener('click', (e) => {
    const db = parseFloat(String($('tr-db').value).replace(',', '.'));
    if (!Number.isFinite(db) || db < -40 || db > 12) { avisar('Poné un número de dB entre -40 y 12.', 'ojo'); return; }
    accionTramo('ganancia', Math.pow(10, db / 20));
    e.currentTarget.blur();
  });
})();

/* ============================================================
   inspector: fundidos y volumen del clip elegido
   ============================================================ */
function pintarInspector() {
  const cs = elegidos();
  ed.huecoPanel.hidden = !S.hueco;
  $('props-vacio').hidden = !!S.hueco;
  if (S.hueco) $('hueco-dura').textContent = 'Dura ' + (S.hueco.fin - S.hueco.inicio).toFixed(1).replace('.', ',') + ' s. Lo que haya encima se ve igual.';
  if (!cs.length) { ed.inspector.hidden = true; return; }
  ed.inspector.hidden = false;
  const video = cs.find((x) => x.pista.tipo === 'video');
  const audio = cs.find((x) => x.pista.tipo === 'audio');
  const base = (video || audio).clip;
  const largo = largoClip(base);
  const tope = Math.max(0.1, Math.min(10, largo));
  const arriba = !!(video && esPistaDeArriba(video.pista));          // un video puesto encima («Video 2» o «Video 3»)
  ed.titulo.textContent = arriba ? ('Clip de «' + nombreDePista(video.pista.id) + '»') : (video ? 'Clip de video y su audio' : ('Audio ' + audio.pista.id));
  [[ed.fadeIn, ed.fadeInVal, base.fade_in], [ed.fadeOut, ed.fadeOutVal, base.fade_out]].forEach((x) => {
    x[0].max = String(tope);
    x[0].value = String(x[2]);
    x[1].textContent = x[2].toFixed(1).replace('.', ',') + ' s';
  });
  ed.curva.value = base.curva_in;
  ed.campoColor.hidden = !video || arriba;              // el fundido de un video de encima va hacia transparente: no hay color que elegir
  ed.color.value = base.color_fundido || 'negro';
  ed.campoVol.hidden = !audio;
  if (ed.kfVol) { ed.kfVol.caja.remove(); ed.kfVol = null; }
  if (audio) {
    // con claves, el deslizador muestra el volumen en la linea roja (claves.js)
    const v = Math.round(valorAnimado(audio.clip, audio.clip, 'volumen', lineaRoja(), audio.clip.volumen) * 100);
    ed.volumen.value = String(v);
    ed.volumenVal.textContent = v + ' %';
    const cid = audio.clip.id;
    ed.kfVol = crearControlClaves({
      cid, eid: '', id: 'volumen', nombre: 'Volumen',
      dueno: () => { const h = buscarClip(cid); return h ? h.clip : null; },
      valor: () => parseInt(ed.volumen.value, 10) / 100,
      al_mover: (x) => {
        if (x === null || document.activeElement === ed.volumen) return;
        ed.volumen.value = String(Math.round(x * 100));
        ed.volumenVal.textContent = Math.round(x * 100) + ' %';
      }
    });
    ed.campoVol.classList.add('campo--kf');
    ed.campoVol.appendChild(ed.kfVol.caja);
    ed.btnSilenciar.hidden = audio.pista.id !== 'A1';
    ed.btnSilenciar.textContent = audio.pista.silenciada ? 'Activar el audio' : 'Silenciar el audio';
  } else {
    ed.btnSilenciar.hidden = true;
  }
  ed.btnSeparar.hidden = !(video && audio);
  // orden: un clip de V1 se puede pasar antes o despues de su vecino (cambia el orden de los videos)
  const v1 = pistaDe('V1');
  const ix = video && v1 ? v1.clips.findIndex((c) => c.grupo === video.clip.grupo) : -1;
  const ordenable = !!(video && v1 && v1.clips.length > 1 && ix >= 0 && video.pista.id === 'V1');
  const enPrincipal = !!(video && video.pista.id === 'V1');
  $('sec-orden').hidden = !(enPrincipal || arriba);
  ed.btnMoverAntes.hidden = ed.btnMoverDespues.hidden = arriba || !ordenable;
  ed.btnPasarArriba.hidden = !enPrincipal;
  ed.btnAPrincipal.hidden = !arriba;
  ed.btnNegroImagen.hidden = !(enPrincipal && audio);
  ed.btnMoverAntes.disabled = ix <= 0;
  ed.btnMoverDespues.disabled = ix < 0 || ix >= (v1 ? v1.clips.length : 0) - 1;
  // un video de encima cambia de pista: «Video 3» tapa a «Video 2». La tercera pista existe solo donde el motor la deja armar
  // (en el teléfono no), pero si el proyecto ya la trae se puede usar
  ed.btnSubirPista.hidden = ed.btnBajarPista.hidden = !arriba;
  if (arriba) {
    const hayTercera = (typeof topeDePistasDeVideo === 'function' ? topeDePistasDeVideo() : 3) >= 3 || !!(pistaDe('V3') && pistaDe('V3').clips.length);
    ed.btnSubirPista.disabled = video.pista.id !== 'V2' || !hayTercera;
    ed.btnBajarPista.disabled = video.pista.id !== 'V3';
  }
  // las secciones del panel se muestran solo si tienen algo que mostrar para este clip
  $('sec-audio').hidden = !audio;
  $('sec-enlace').hidden = !(video && audio);
}

async function aplicarFundido(lado) {
  const cs = elegidos();
  if (!cs.length) return;
  const campo = lado === 'in' ? ed.fadeIn : ed.fadeOut;
  const seg = parseFloat(campo.value) || 0;
  const g = S.sel.grupo;
  const hayVideo = cs.some((x) => x.pista.tipo === 'video');
  const color = hayVideo ? ed.color.value : null;
  if (hayVideo) await operar('fade_grupo', [g, lado, seg, ed.curva.value, color]);
  else await operar('fade', [cs[0].clip.id, lado, seg, ed.curva.value]);
  pintarInspector();
}

ed.fadeIn.addEventListener('input', () => { ed.fadeInVal.textContent = parseFloat(ed.fadeIn.value).toFixed(1).replace('.', ',') + ' s'; });
ed.fadeOut.addEventListener('input', () => { ed.fadeOutVal.textContent = parseFloat(ed.fadeOut.value).toFixed(1).replace('.', ',') + ' s'; });
// un cambio por vez que se suelta el control (no uno por cada pixel que se arrastra: llenaria el historial)
ed.fadeIn.addEventListener('change', () => { aplicarFundido('in'); });
ed.fadeOut.addEventListener('change', () => { aplicarFundido('out'); });
[ed.curva, ed.color].forEach((c) => c.addEventListener('change', async () => {
  const cs = elegidos();
  if (!cs.length) return;
  const base = cs[0].clip;
  if (base.fade_in > 0) await aplicarFundido('in');
  if (base.fade_out > 0) await aplicarFundido('out');
}));
ed.volumen.addEventListener('input', () => { ed.volumenVal.textContent = ed.volumen.value + ' %'; });
ed.volumen.addEventListener('change', async () => {
  const a = elegidos().find((x) => x.pista.tipo === 'audio');
  if (!a) return;
  const v = parseInt(ed.volumen.value, 10) / 100;
  // con claves pone (o cambia) la clave de la linea roja; sin claves cambia el volumen fijo
  let pedido = null;
  guardarAjuste(a.clip.id, '', 'volumen', a.clip, v, () => { pedido = operar('volumen', [a.clip.id, v]); });
  if (pedido) await pedido;
  pintarInspector();
});
ed.btnSilenciar.addEventListener('click', async () => {
  const a = elegidos().find((x) => x.pista.id === 'A1');
  if (a) { await operar('silenciar', ['A1', !a.pista.silenciada]); pintarInspector(); }
  ed.btnSilenciar.blur();
});
async function moverClip(direccion) {
  const v = elegidos().find((x) => x.pista.id === 'V1');
  const v1 = pistaDe('V1');
  if (!v || !v1) return;
  const ix = v1.clips.findIndex((c) => c.grupo === v.clip.grupo);
  const vecino = v1.clips[ix + direccion];
  if (!vecino) return;
  // el destino es el borde de clip del otro lado del vecino: antes de el (su inicio) o despues de el (su final)
  const destino = direccion < 0 ? vecino.inicio : finClip(vecino);
  const r = await operar('mover_grupo', [v.clip.grupo, destino + (direccion < 0 ? 0.0005 : -0.0005)]);
  if (r) {
    S.sel = { grupo: v.clip.grupo, clip: v.clip.id };
    if (typeof irA === 'function' && typeof r.resultado === 'number') irA(cuadroDe(r.resultado + 0.001), ANCHO_NITIDO);
    pintarInspector();
  }
}
ed.btnMoverAntes.addEventListener('click', () => { moverClip(-1); ed.btnMoverAntes.blur(); });
ed.btnMoverDespues.addEventListener('click', () => { moverClip(1); ed.btnMoverDespues.blur(); });
/** Pasa el video de encima elegido a la otra pista de arriba, en el mismo lugar del tiempo. */
async function cambiarDePista(destino) {
  const v = elegidos().find((x) => esPistaDeArriba(x.pista));
  if (!v || v.pista.id === destino) return;
  const r = await operar('mover_clip', [v.clip.id, v.clip.inicio, destino]);
  if (r) { S.sel = { grupo: v.clip.grupo, clip: v.clip.id }; actualizarSeleccion(); }
}
ed.btnSubirPista.addEventListener('click', () => { cambiarDePista('V3'); ed.btnSubirPista.blur(); });
ed.btnBajarPista.addEventListener('click', () => { cambiarDePista('V2'); ed.btnBajarPista.blur(); });
ed.btnPasarArriba.addEventListener('click', () => { pasarEncima(); ed.btnPasarArriba.blur(); });
ed.btnAPrincipal.addEventListener('click', () => { if (S.sel) bajarALaPrincipal(S.sel.grupo); ed.btnAPrincipal.blur(); });
ed.btnNegroImagen.addEventListener('click', () => { accionNegro('imagen'); ed.btnNegroImagen.blur(); });
ed.btnCerrarHueco.addEventListener('click', () => { cerrarHueco(); ed.btnCerrarHueco.blur(); });
ed.btnSeparar.addEventListener('click', async () => {
  if (S.sel) {
    await operar('desenlazar', [S.sel.grupo]);
    pintarInspector();
    avisar('Para guardar solo el audio, tocá «Exportar…» y elegí un formato de audio, como MP3.', 'info');
  }
  ed.btnSeparar.blur();
});

/* ============================================================
   botones y atajos
   ============================================================ */
[
  [ed.btnEntrada, marcarEntrada], [ed.btnSalida, marcarSalida], [ed.btnLimpiar, limpiarMarcas],
  [ed.btnDividir, accionDividir], [ed.btnBorrar, accionBorrar], [ed.btnNegro, () => accionNegro('todo')], [ed.btnRecortar, accionRecortar],
  [ed.btnDeshacer, () => operar('deshacer')], [ed.btnRehacer, () => operar('rehacer')],
  [ed.btnAudio, accionAgregarAudio]
].forEach(([boton, accion]) => boton.addEventListener('click', () => { accion(); boton.blur(); }));

/** Los puntos de edicion de la linea de tiempo, en segundos y de menor a mayor: donde empieza cada clip de la pista de video (o de la primera
 *  pista que tenga clips, en un proyecto de solo audio) y donde termina el ultimo. */
function puntosDeCorte() {
  const pista = pistaDe('V1') && pistaDe('V1').clips.length ? pistaDe('V1') : (S.proy ? S.proy.pistas.find((p) => p.clips.length) : null);
  if (!pista) return [];
  const ts = [0];
  pista.clips.forEach((c) => ts.push(c.inicio));
  if (pista.id === 'V1') huecosDePrincipal().forEach((h) => ts.push(h.inicio));       // donde empieza un tramo en negro tambien es un corte
  ts.push(finClip(pista.clips[pista.clips.length - 1]));
  return ts.sort((a, b) => a - b).filter((t, i, v) => i === 0 || t - v[i - 1] > 1e-6);
}

/** Flecha arriba (dir -1) o abajo (dir 1): el cursor salta al principio del corte anterior o siguiente, para revisar si un corte quedo bien.
 *  Desde adentro de un clip, arriba va al principio de ese clip; en el ultimo corte, abajo va al ultimo cuadro. */
function irAlCorte(dir) {
  const puntos = puntosDeCorte();
  if (!puntos.length) return;
  const margen = 0.5 / (S.fps || 25);                      // medio cuadro: estar parado en un corte no cuenta como estar «antes» o «despues»
  const t = tiempoDe(S.cuadro);
  let destino = null;
  if (dir < 0) { for (let i = puntos.length - 1; i >= 0; i--) if (puntos[i] < t - margen) { destino = puntos[i]; break; } }
  else { destino = puntos.find((p) => p > t + margen); }
  let cuadro;
  if (destino == null) cuadro = dir < 0 ? 0 : S.totalCuadros - 1;
  else cuadro = Math.min(cuadroDe(destino), S.totalCuadros - 1);
  irA(cuadro, ANCHO_NITIDO);
}

window.addEventListener('keydown', (e) => {
  const foco = e.target;
  if (foco && (foco.tagName === 'INPUT' || foco.tagName === 'TEXTAREA' || foco.tagName === 'SELECT' || foco.isContentEditable)) return;
  if (!S.info || !S.proy) return;
  if (e.ctrlKey || e.metaKey) {
    if (e.code === 'KeyZ' && !e.shiftKey) operar('deshacer');
    else if (e.code === 'KeyY' || (e.code === 'KeyZ' && e.shiftKey)) operar('rehacer');
    else return;
    e.preventDefault();
    return;
  }
  if (e.altKey) return;
  // mantener apretada S o Supr no tiene que repetir la operacion
  if (e.repeat && ['KeyI', 'KeyO', 'KeyS', 'Delete', 'Backspace'].includes(e.code)) { e.preventDefault(); return; }
  switch (e.code) {
    case 'KeyI': marcarEntrada(); break;
    case 'KeyO': marcarSalida(); break;
    case 'KeyS': accionDividir(); break;
    case 'ArrowUp':
    case 'ArrowDown':
      if (document.querySelector('dialog[open]')) return;      // con un cuadro abierto (opciones, exportar...) las flechas son suyas
      irAlCorte(e.code === 'ArrowUp' ? -1 : 1);
      break;
    case 'Delete':
    case 'Backspace': if (e.shiftKey && !S.soloAudio && !S.hueco) accionNegro('todo'); else accionBorrar(); break;
    case 'Escape':
      if (S.marcaIn == null && S.marcaOut == null && !S.sel && !S.hueco) return;
      S.sel = null;
      S.hueco = null;
      limpiarMarcas();
      actualizarSeleccion();
      break;
    default: return;
  }
  e.preventDefault();
});

/* ============================================================
   al cambiar el proyecto o el cursor
   ============================================================ */
function alActualizarProyecto() {
  const p = S.proy;
  ed.barra.hidden = !p;
  $('props').hidden = !p;
  if (!p) return;
  // la seleccion puede haber desaparecido (se borro, se deshizo)
  if (S.sel && !(clipsDelGrupo(S.sel.grupo).length || buscarClip(S.sel.clip))) S.sel = null;
  if (S.hueco) S.hueco = huecoEn((S.hueco.inicio + S.hueco.fin) / 2);
  // las marcas tienen que caer dentro de lo que queda
  const dur = S.duracion;
  if (S.marcaIn != null && S.marcaIn > dur) S.marcaIn = null;
  if (S.marcaOut != null && S.marcaOut > dur) S.marcaOut = null;
  pintarMarcas();
  pintarInspector();
  actualizarHerramientas();
  // los audios que ya no estan dejan de sonar
  previa.extras.forEach((a, id) => { if (!buscarClip(id)) { a.pause(); previa.extras.delete(id); } });
}

function alMoverCursor() {
  moverCursorOndaGrande();
  if (!S.reproduciendo) previaEstatica(tiempoDe(S.cuadro));
}

/* ============================================================
   vista previa: fundido de video, volumen, fundido de audio y audios extra
   (el <video> reproduce el original; esto se le suma encima, aproximado)
   ============================================================ */
const previa = { extras: new Map() };

function aplicarFundidoVisor(tl) {
  const v1 = pistaDe('V1');
  const c = clipEn(v1, tl);
  const g = c ? gananciaFundido(c, tl) : 1;
  ed.fundido.style.opacity = String(1 - g);
  ed.fundido.style.background = (c && c.color_fundido === 'blanco') ? '#fff' : '#000';
  if (typeof aplicarEfectosVisor === 'function') aplicarEfectosVisor(c, null, tl);
}

function previaEstatica(tl) {
  if (!S.proy) return;
  aplicarFundidoVisor(tl);
}

function previaInicio(t) {
  // los audios extra se vuelven a sincronizar en el proximo tick
  previa.extras.forEach((a) => a.pause());
}

/** De dónde se escucha el archivo de un clip de una pista de audio extra: un audio agregado trae su dirección; el sonido de un
 *  video puesto encima (su audio enlazado va en una pista de audio extra) sale del mismo archivo con que se reproduce ese video. */
function urlDeAudioExtra(f) {
  if (!f) return '';
  if (f.tipo === 'video') return typeof urlDeFuente === 'function' ? urlDeFuente(f.id) : '';
  return f.url && f.web_compatible ? f.url : '';
}

function audioExtra(c, f) {
  let a = previa.extras.get(c.id);
  const url = urlDeAudioExtra(f);
  if (a && url && a.dataset.url !== url) {          // la copia para reproducir de ese video recién quedó lista: se cambia
    a.pause();
    previa.extras.delete(c.id);
    a = null;
  }
  if (!a && url) {
    a = new Audio(url);
    a.preload = 'auto';
    a.dataset.url = url;
    previa.extras.set(c.id, a);
  }
  return a || null;
}

/* WebKitGTK (Linux) solo deja sonar un <audio> si arranca dentro de un gesto de la persona (el clic o la tecla de reproducir).
   previaTick los arranca más tarde, desde el bucle, cuando ese permiso ya venció: el play() se rechazaba y la música agregada
   no sonaba en la vista previa. Pero a un <audio> que ya arrancó una vez dentro de un gesto, WebKit lo deja sonar después.
   Por eso reproducir() llama a esto ANTES de su primer await: cada audio extra que falta sonar arranca mudo, se pausa enseguida
   y queda habilitado. En WebView2 y Chromium no hacía falta y no cambia nada. Mientras se ceba, previaTick no lo toca. */
const CEBAR_MAX = 32;

function previaCebar() {
  if (!S.proy) return;
  const tl = tiempoDe(S.cuadro);
  let n = 0;
  S.proy.pistas.forEach((p) => {
    if (p.tipo !== 'audio') return;
    p.clips.forEach((c) => {
      if (n >= CEBAR_MAX || finClip(c) <= tl) return;          // los que ya pasaron no suenan en esta reproducción
      if (p.id === 'A1' && !suenaAparte(c)) return;            // el sonido del video lo da el <video>, menos cuando no es el suyo
      const a = audioExtra(c, S.proy.fuentes[c.fuente]);
      if (!a || a.cebado || a.cebando || !a.paused) return;
      n += 1;
      a.cebando = true;
      a.muted = true;
      let promesa;
      try { promesa = arrancarMedio(a); } catch (e) { promesa = null; }        // tiene el mismo problema que el <video>: ver arrancarMedio
      const listo = (anduvo) => { if (anduvo) a.pause(); a.muted = false; a.cebando = false; a.cebado = anduvo; };
      if (promesa && promesa.then) promesa.then(() => listo(true), () => listo(false));
      else listo(false);
    });
  });
}

/** Si el sonido `ca` de A1 es, en el segundo tl, el del video que se esta viendo (mismo archivo, mismo momento y misma velocidad):
 *  solo entonces lo puede dar el <video> de la principal. Un audio separado que se corrio, o que quedo debajo de una foto, no. */
function sonidoDelVideo(ca, tl) {
  const cv = clipEn(pistaDe('V1'), tl);
  if (!cv || cv.fuente !== ca.fuente) return false;
  const vv = cv.velocidad || 1, va = ca.velocidad || 1;
  return vv === va && Math.abs((cv.desde + (tl - cv.inicio) * vv) - (ca.desde + (tl - ca.inicio) * va)) < 0.05;
}

/** Si el clip `c` de A1 necesita su propio <audio> en algun tramo: pisa un negro, o hay un momento en que el video no es el suyo.
 *  Se pregunta por cada clip en cada cuadro de la reproduccion y la cuenta recorre toda la principal: con 600 cortes trababa la imagen.
 *  Se hace una vez por clip y se guarda hasta que cambie el proyecto (reconstruirLinea arma otra lista de tramos). */
const aparte = { segs: null, proy: null, de: new Map() };
function suenaAparte(c) {
  if (aparte.segs !== S.segs || aparte.proy !== S.proy) { aparte.segs = S.segs; aparte.proy = S.proy; aparte.de.clear(); }
  let r = aparte.de.get(c.id);
  if (r === undefined) { r = calcularAparte(c); aparte.de.set(c.id, r); }
  return r;
}

function calcularAparte(c) {
  if (tocaUnHueco(c)) return true;
  const v1 = pistaDe('V1');
  return !!v1 && v1.clips.some((cv) => {
    const a = Math.max(cv.inicio, c.inicio), b = Math.min(finClip(cv), finClip(c));
    return b - a > 1e-3 && !sonidoDelVideo(c, (a + b) / 2);
  });
}

/** Si el <video> de la principal va mudo en el segundo tl: donde A1 no tiene nada, esta silenciada, o su sonido no es el del video. Al salir de un tramo negro se lo
 *  llama ANTES de darle play: en WebKitGTK, cambiar «muted» mientras el <video> esta arrancando lo deja esperando para siempre. Por lo
 *  mismo no se lo toca adentro del negro (esta frenado: no suena). */
function previaSilencio(tl) {
  const a1 = pistaDe('A1');
  const ca = clipEn(a1, tl);
  const mudo = !ca || !!a1.silenciada || !sonidoDelVideo(ca, tl);
  if (el.capaVideo.muted !== mudo) el.capaVideo.muted = mudo;
}

function previaTick(tl) {
  if (!S.proy) return;
  aplicarFundidoVisor(tl);
  const video = el.capaVideo;
  // el audio del video (A1): volumen y fundidos. Lo da el <video> de la principal, salvo en un tramo negro: ahi esta frenado, y el
  // sonido que quedo solo («Dejar en negro solo la imagen») suena como un audio extra
  const a1 = pistaDe('A1');
  const ca = clipEn(a1, tl);
  if (!S.negro) previaSilencio(tl);
  if (ca) video.volume = clamp01(valorAnimado(ca, ca, 'volumen', tl, ca.volumen) * gananciaFundido(ca, tl));
  // los audios extra
  S.proy.pistas.forEach((p) => {
    if (p.tipo !== 'audio') return;
    p.clips.forEach((c) => {
      if (p.id === 'A1' && !suenaAparte(c)) return;
      const a = audioExtra(c, S.proy.fuentes[c.fuente]);
      if (!a || a.cebando) return;
      const activo = !p.silenciada && tl >= c.inicio && tl < finClip(c) && (p.id !== 'A1' || !!S.negro || !sonidoDelVideo(c, tl));
      if (activo) {
        a.volume = clamp01(valorAnimado(c, c, 'volumen', tl, c.volumen) * gananciaFundido(c, tl));
        if (a.paused) {
          const v = c.velocidad || 1;
          try { a.currentTime = c.desde + (tl - c.inicio) * v; } catch (e) { /* todavia no cargo */ }
          // con otra velocidad, a esa velocidad (antes sonaba a la normal y se corría respecto de lo exportado)
          try { a.playbackRate = v; a.preservesPitch = c.mantener_tono !== false; } catch (e) { /* una velocidad que este WebView no admite: suena a la normal */ }
          a.play().catch(() => {});
        }
      } else if (!a.paused) {
        a.pause();
      }
    });
  });
}

function previaFin() {
  previa.extras.forEach((a) => a.pause());
  const video = el.capaVideo;
  video.muted = false;
  video.volume = 1;
  if (S.proy) aplicarFundidoVisor(tiempoDe(S.cuadro));
}

/* ============================================================
   arranque
   ============================================================ */
ed.barra.hidden = true;
