/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — claves (keyframes)
   Un ajuste animable (los que el catalogo marca con "animable", y el volumen de un clip de audio) puede cambiar con el
   tiempo: se le ponen claves en la linea roja y entre una y otra el valor va en linea recta, o con la curva que se le
   elija a la clave de la que sale (motor/claves.py).
   Las claves se guardan en SEGUNDOS DE LA FUENTE: aca se pasa de la linea de tiempo a la fuente con la velocidad y la
   reversa del clip, igual que el motor (Proyecto.a_fuente).
   Se carga despues de edicion.js y antes de efectos.js.
   ============================================================ */
'use strict';

const kf = {
  vivos: new Set()          // controles de claves en el panel: se actualizan cuando se mueve la linea roja
};

function fuenteEn(c, tl) {
  const v = c.velocidad || 1;
  return c.reversa ? c.hasta - (tl - c.inicio) * v : c.desde + (tl - c.inicio) * v;
}

/* Las curvas: como avanza el valor entre una clave y la siguiente. Una clave [s, valor, curva] dice con que curva se sale de
   ella; sin tercer dato es la recta. Es la misma cuenta que motor/claves.py (avance, valor_en) y que la expresion que evalua
   FFmpeg al exportar: si se cambia aca, se cambia en los tres lados (pruebas/prueba_claves_curvas.py los compara). */
const CURVAS_CLAVE = ['recta', 'entra', 'sale', 'suave', 'resorte'];
const RESORTE_FRENO = 3.5, RESORTE_GIRO = 7.853982;      // 2,5 x pi con seis decimales, igual que en el motor

function avanceDeCurva(curva, w) {
  if (curva === 'entra') return w * w;
  if (curva === 'sale') return w * (2 - w);
  if (curva === 'suave') return w * w * (3 - 2 * w);
  if (curva === 'resorte') return 1 - (1 - w) * Math.exp(-RESORTE_FRENO * w) * Math.cos(RESORTE_GIRO * w);
  return w;
}

/* minimo y maximo: el rango del ajuste. Solo el resorte se pasa del valor de la clave; lo que se pase del rango se recorta */
function valorEnClaves(lista, s, fijo, minimo, maximo) {
  if (!lista || !lista.length) return fijo;
  if (s <= lista[0][0]) return lista[0][1];
  const ult = lista[lista.length - 1];
  if (s >= ult[0]) return ult[1];
  for (let i = 0; i + 1 < lista.length; i++) {
    const a = lista[i][0], va = lista[i][1], b = lista[i + 1][0], vb = lista[i + 1][1];
    if (a <= s && s <= b) {
      if (b <= a) return vb;
      const curva = lista[i][2] || 'recta';
      if (curva === 'recta') return va + (vb - va) * (s - a) / (b - a);
      let v = va + (vb - va) * avanceDeCurva(curva, (s - a) / (b - a));
      if (curva === 'resorte') {
        if (minimo != null && v < minimo) v = minimo;
        if (maximo != null && v > maximo) v = maximo;
      }
      return v;
    }
  }
  return ult[1];
}

/* como se le dice a cada curva (los nombres guardados son los de CURVAS_CLAVE) */
const NOMBRE_CURVA = { recta: 'Recta', entra: 'Suave al empezar', sale: 'Suave al terminar', suave: 'Suave en las dos puntas', resorte: 'Resorte' };

/* el rango de un ajuste, para recortar el resorte igual que el motor: [min, max] o [null, null] si no se sabe.
   dueno: el efecto (tiene tipo y esta en el catalogo), el lugar en la imagen de un video de encima (tiene params y no tiene
   tipo: sus ajustes los manda el motor en fx.capa) o el clip (su volumen va de 0 a 4) */
function rangoDeAjuste(dueno, id) {
  if (dueno && (dueno.tipo || dueno.params)) {
    const def = typeof fx === 'undefined' ? null : (dueno.tipo ? (fx.catalogo ? fx.catalogo[dueno.tipo] : null) : fx.capa);
    const spec = def ? (def.params || []).find((s) => s.id === id) : null;
    return spec && typeof spec.min === 'number' && typeof spec.max === 'number' ? [spec.min, spec.max] : [null, null];
  }
  return id === 'volumen' ? [0, 4] : [null, null];
}

/* el valor de un ajuste en el segundo tl de la linea de tiempo. dueno: el efecto (params) o el clip (volumen) */
function valorAnimado(c, dueno, id, tl, fijo) {
  const lista = dueno && dueno.claves ? dueno.claves[id] : null;
  if (!lista || !lista.length || !c) return fijo;
  const [minimo, maximo] = rangoDeAjuste(dueno, id);
  return valorEnClaves(lista, fuenteEn(c, Math.min(Math.max(tl, c.inicio), finClip(c))), fijo, minimo, maximo);
}

/* los params de un efecto con lo animado ya resuelto en tl (para la vista previa) */
function paramsAnimados(c, e, tl) {
  if (!e.claves) return e.params;
  const p = Object.assign({}, e.params);
  Object.keys(e.claves).forEach((k) => { p[k] = valorAnimado(c, e, k, tl, p[k]); });
  return p;
}

function lineaRoja() { return S.proy && S.info ? tiempoDe(S.cuadro) : 0; }

/* la clave que esta en la linea roja (a menos de medio cuadro de la linea de tiempo), o -1 */
function claveEnLinea(c, lista, tl) {
  if (!lista) return -1;
  const s = fuenteEn(c, tl), tol = 0.5 / (S.fps || 25) * (c.velocidad || 1) + 1e-4;
  let mejor = -1, dist = Infinity;
  lista.forEach((p, i) => { const d = Math.abs(p[0] - s); if (d < dist) { dist = d; mejor = i; } });
  return dist <= tol ? mejor : -1;
}

/* los segundos de la LINEA DE TIEMPO de cada clave que cae dentro del clip, en orden */
function clavesEnLinea(c, lista) {
  const v = c.velocidad || 1, fin = finClip(c);
  return (lista || []).map((p) => (c.reversa ? c.inicio + (c.hasta - p[0]) / v : c.inicio + (p[0] - c.desde) / v))
    .filter((t) => t >= c.inicio - 1e-6 && t <= fin + 1e-6).sort((a, b) => a - b);
}

function dentroDelClip(c, tl) { return tl >= c.inicio - 1e-6 && tl <= finClip(c) + 1e-6; }

/* ---------- el control: ◆ (poner o quitar la clave de la linea roja), ◀ ▶ (ir a la clave anterior o siguiente),
   cuantas hay, la curva de la clave de la linea roja (solo si despues de ella hay otra) y «Sin claves» ---------- */
function crearControlClaves(o) {
  // o: {cid, eid ('' para el volumen), id, nombre, dueno: () => efecto o clip actual, valor: () => numero del deslizador,
  //     al_mover: (v) => pinta el deslizador con el valor de la linea roja}
  const caja = document.createElement('div');
  caja.className = 'kf';
  const mk = (txt, ayuda, clase) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'kf__btn' + (clase ? ' ' + clase : '');
    b.textContent = txt;
    b.title = ayuda;
    b.setAttribute('aria-label', ayuda + ': ' + o.nombre);
    caja.appendChild(b);
    return b;
  };
  const ant = mk('◀', 'Ir a la clave anterior');
  const rombo = mk('◆', 'Poner una clave en la línea roja', 'kf__rombo');
  const sig = mk('▶', 'Ir a la clave siguiente');
  const cuenta = document.createElement('span');
  cuenta.className = 'kf__cuenta';
  caja.appendChild(cuenta);
  const curva = document.createElement('select');
  curva.className = 'kf__curva';
  curva.title = 'Cómo va el valor desde esta clave hasta la siguiente';
  curva.setAttribute('aria-label', 'Curva desde esta clave hasta la siguiente: ' + o.nombre);
  CURVAS_CLAVE.forEach((k) => {
    const op = document.createElement('option');
    op.value = k;
    op.textContent = NOMBRE_CURVA[k];
    curva.appendChild(op);
  });
  curva.hidden = true;
  caja.appendChild(curva);
  const borrar = mk('Sin claves', 'Quitar todas las claves (vuelve al valor fijo)', 'kf__borrar');
  rombo.dataset.fxk = (o.eid || o.cid) + ':' + o.id + ':clave';
  curva.dataset.fxk = (o.eid || o.cid) + ':' + o.id + ':curva';
  const ctl = { caja, o, actualizar: null };

  function hallado() {
    const h = buscarClip(o.cid);
    return h ? h.clip : null;
  }
  function lista() { const d = o.dueno(); return d && d.claves ? d.claves[o.id] : null; }

  ctl.actualizar = () => {
    const c = hallado();
    if (!c) return;
    const l = lista(), tl = lineaRoja();
    const tiempos = clavesEnLinea(c, l);
    const aca = claveEnLinea(c, l, tl) >= 0 && dentroDelClip(c, tl);
    caja.classList.toggle('kf--con', !!(l && l.length));
    rombo.classList.toggle('kf__rombo--aca', aca);
    rombo.title = aca ? 'Quitar la clave de la línea roja' : 'Poner una clave en la línea roja';
    rombo.setAttribute('aria-pressed', aca ? 'true' : 'false');
    ant.disabled = !tiempos.some((t) => t < tl - 1e-3);
    sig.disabled = !tiempos.some((t) => t > tl + 1e-3);
    ant.hidden = sig.hidden = borrar.hidden = !(l && l.length);
    cuenta.textContent = l && l.length ? (l.length === 1 ? '1 clave' : l.length + ' claves') : '';
    // la curva es de la clave que esta en la linea roja y vale hasta la siguiente: en la ultima no hay nada que elegir
    const i = aca ? claveEnLinea(c, l, tl) : -1;
    const conCurva = i >= 0 && i < l.length - 1;
    curva.hidden = !conCurva;
    if (conCurva && document.activeElement !== curva) curva.value = l[i][2] || 'recta';
    if (l && l.length && o.al_mover) o.al_mover(valorAnimado(c, o.dueno(), o.id, tl, null));
  };

  rombo.addEventListener('click', (ev) => {
    ev.preventDefault();
    const c = hallado();
    if (!c) return;
    const tl = lineaRoja();
    if (!dentroDelClip(c, tl)) { avisar('La línea roja no está sobre este clip: llevala adonde querés la clave.', 'ojo'); return; }
    if (claveEnLinea(c, lista(), tl) >= 0) operar('clave_quitar', [o.cid, o.eid, o.id, tl]);
    else operar('clave_poner', [o.cid, o.eid, o.id, tl, o.valor()]);
  });
  const saltar = (dir) => {
    const c = hallado();
    if (!c) return;
    const tl = lineaRoja();
    const ts = clavesEnLinea(c, lista());
    const t = dir < 0 ? ts.filter((x) => x < tl - 1e-3).pop() : ts.find((x) => x > tl + 1e-3);
    if (t !== undefined) irA(cuadroDe(t));
  };
  ant.addEventListener('click', (ev) => { ev.preventDefault(); saltar(-1); });
  sig.addEventListener('click', (ev) => { ev.preventDefault(); saltar(1); });
  borrar.addEventListener('click', (ev) => { ev.preventDefault(); operar('claves_borrar', [o.cid, o.eid, o.id]); });
  curva.addEventListener('change', () => {
    const c = hallado();
    if (!c) return;
    const tl = lineaRoja(), l = lista(), i = claveEnLinea(c, l, tl);
    if (i < 0 || (l[i][2] || 'recta') === curva.value) { ctl.actualizar(); return; }
    curva.blur();                    // asi el control vuelve a mostrar lo que quedo guardado (tambien si el motor lo rechaza)
    operar('clave_curva', [o.cid, o.eid, o.id, tl, curva.value]);
  });
  kf.vivos.add(ctl);
  ctl.actualizar();
  return ctl;
}

/* con claves, mover el deslizador pone (o cambia) la clave de la linea roja; sin claves cambia el valor fijo.
   Devuelve false si no hizo nada (la linea roja esta fuera del clip). */
function guardarAjuste(cid, eid, id, dueno, valor, fijo) {
  const lista = dueno && dueno.claves ? dueno.claves[id] : null;
  if (!lista || !lista.length) { fijo(); return true; }
  const h = buscarClip(cid);
  const tl = lineaRoja();
  if (!h || !dentroDelClip(h.clip, tl)) {
    avisar('Este ajuste tiene claves: llevá la línea roja sobre el clip para cambiar su valor ahí.', 'ojo');
    return false;
  }
  operar('clave_poner', [cid, eid, id, tl, valor]);
  return true;
}

function actualizarClaves() {
  kf.vivos.forEach((ctl) => {
    if (!ctl.caja.isConnected) { kf.vivos.delete(ctl); return; }
    ctl.actualizar();
  });
}

const _pintarPosicionClaves = pintarPosicion;
pintarPosicion = function () {
  _pintarPosicionClaves();
  actualizarClaves();
};

/* ============================================================
   Carriles de claves (fase 20): el triángulo de un clip de video abre, debajo de la película, un carril por ajuste animado
   de ese clip y de su audio (efectos y volumen; en un video de encima, también su lugar en la imagen). Cada clave es un rombo: arrastrarlo la cambia de lugar (un solo
   «Deshacer»), un clic lleva la línea roja hasta ella, y con el foco en el rombo las flechas lo corren de a un cuadro y
   Supr lo borra. El valor se sigue cambiando en el panel, con la línea roja sobre la clave.
   ============================================================ */
kf.abierto = null;                  // el grupo cuyos carriles se ven (o null)
kf.caja = $('kf-carriles');
kf.drag = null;
const KF_ALTO = 22;                 // alto de cada carril, en px
const KF_PUNTOS = 24;               // en cuantos pedazos se dibuja un tramo con curva

/* los ajustes animados de un grupo: [{c, eid, id, nombre, min, max, lista, dueno}] */
function ajustesAnimados(grupo) {
  const out = [];
  clipsDelGrupo(grupo).forEach(({ pista, clip: c }) => {
    (c.efectos || []).forEach((e) => {
      const def = fx.catalogo && fx.catalogo[e.tipo];
      Object.keys(e.claves || {}).forEach((k) => {
        const lista = e.claves[k];
        if (!lista || !lista.length) return;
        const spec = def ? (def.params || []).find((s) => s.id === k) : null;
        out.push({ c, eid: e.id, id: k, dueno: e, lista,
                   nombre: (spec ? spec.nombre : k) + ' · ' + (def ? def.nombre : e.tipo) + (pista.tipo === 'audio' ? ' (' + pista.id + ')' : ''),
                   min: spec ? spec.min : Math.min(...lista.map((p) => p[1])), max: spec ? spec.max : Math.max(...lista.map((p) => p[1])) });
      });
    });
    if (c.claves && c.claves.volumen && c.claves.volumen.length) {
      out.push({ c, eid: '', id: 'volumen', dueno: c, lista: c.claves.volumen, nombre: 'Volumen (' + pista.id + ')', min: 0, max: 4 });
    }
    // el lugar en la imagen de un video de encima: se anima como un efecto, con «capa» donde iria su id. Solo las claves que cuentan
    if (c.capa && typeof clavesCapa === 'function') {
      const cuentan = clavesCapa(c.capa);
      Object.keys(cuentan).forEach((k) => {
        const spec = fx.capa ? (fx.capa.params || []).find((s) => s.id === k) : null;
        const lista = cuentan[k];
        out.push({ c, eid: 'capa', id: k, dueno: c.capa, lista, nombre: (spec ? spec.nombre : k) + ' · ' + (fx.capa ? fx.capa.nombre : 'Lugar en la imagen'),
                   min: spec ? spec.min : Math.min(...lista.map((p) => p[1])), max: spec ? spec.max : Math.max(...lista.map((p) => p[1])) });
      });
    }
  });
  return out;
}

/* el segundo de la LINEA DE TIEMPO de una clave (en segundos de la fuente) */
function lineaDeClave(c, s) {
  const v = c.velocidad || 1;
  return c.reversa ? c.inicio + (c.hasta - s) / v : c.inicio + (s - c.desde) / v;
}

/* el triángulo del clip, solo si el clip o su audio tienen claves */
function botonCarrilesClaves(c) {
  if (!ajustesAnimados(c.grupo).length) return null;
  const abierto = kf.abierto === c.grupo;
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'clip__kf-abrir' + (abierto ? ' clip__kf-abrir--on' : '');
  b.textContent = abierto ? '▾' : '▸';
  b.title = abierto ? 'Esconder las claves de este clip' : 'Ver las claves de este clip, una fila por ajuste';
  b.setAttribute('aria-expanded', abierto ? 'true' : 'false');
  b.setAttribute('aria-controls', 'kf-carriles');
  b.addEventListener('pointerdown', (ev) => { ev.stopPropagation(); });
  b.addEventListener('click', (ev) => {
    ev.stopPropagation();
    kf.abierto = abierto ? null : c.grupo;
    if (kf.abierto) { S.sel = { grupo: c.grupo, clip: c.id }; if (typeof actualizarSeleccion === 'function') actualizarSeleccion(); }
    construirTira();
    const otro = el.carriles.querySelector('.clip[data-clip="' + c.id + '"] .clip__kf-abrir');
    if (otro) otro.focus();
  });
  return b;
}

function pintarCarrilesClaves() {
  const caja = kf.caja;
  if (!caja || kf.drag) return;
  const ajustes = kf.abierto ? ajustesAnimados(kf.abierto) : [];
  if (!ajustes.length) { kf.abierto = null; caja.hidden = true; caja.textContent = ''; return; }
  caja.hidden = false;
  caja.textContent = '';
  const ancho = anchoLienzo();
  ajustes.forEach((a) => {
    const fila = document.createElement('div');
    fila.className = 'kf-carril';
    fila.style.height = KF_ALTO + 'px';
    const x0 = pxDe(a.c.inicio), x1 = pxDe(finClip(a.c));
    // el tramo del clip y la curva del valor: recta entre dos claves, o con varios puntos si la clave tiene otra curva
    const tramo = document.createElement('div');
    tramo.className = 'kf-carril__tramo';
    tramo.style.left = x0 + 'px';
    tramo.style.width = Math.max(1, x1 - x0) + 'px';
    fila.appendChild(tramo);
    const rango = Math.max(a.max - a.min, 1e-9);
    const yDe = (v) => (KF_ALTO - 4 - (v - a.min) / rango * (KF_ALTO - 8)).toFixed(1);
    const ts = [a.c.inicio, finClip(a.c)];
    a.lista.forEach((p, i) => {
      ts.push(lineaDeClave(a.c, p[0]));
      if (p.length > 2 && i + 1 < a.lista.length) {           // un tramo con curva: puntos intermedios para dibujarla
        const t0 = lineaDeClave(a.c, p[0]), t1 = lineaDeClave(a.c, a.lista[i + 1][0]);
        for (let k = 1; k < KF_PUNTOS; k++) ts.push(t0 + (t1 - t0) * k / KF_PUNTOS);
      }
    });
    const dentro = ts.filter((t) => t >= a.c.inicio - 1e-6 && t <= finClip(a.c) + 1e-6).sort((p, q) => p - q);
    const svgNS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNS, 'svg');
    svg.setAttribute('class', 'kf-carril__curva');
    svg.setAttribute('width', ancho);
    svg.setAttribute('height', KF_ALTO);
    svg.setAttribute('aria-hidden', 'true');
    const linea = document.createElementNS(svgNS, 'polyline');
    linea.setAttribute('points', dentro.map((t) => pxDe(t).toFixed(1) + ',' + yDe(valorAnimado(a.c, a.dueno, a.id, t, a.lista[0][1]))).join(' '));
    svg.appendChild(linea);
    fila.appendChild(svg);
    const rotulo = document.createElement('span');
    rotulo.className = 'carril__rotulo kf-carril__rotulo';
    rotulo.textContent = a.nombre;
    fila.appendChild(rotulo);
    a.lista.forEach((p) => {
      const t = lineaDeClave(a.c, p[0]);
      if (t < a.c.inicio - 1e-6 || t > finClip(a.c) + 1e-6) return;          // recortada: queda guardada, no se ve
      fila.appendChild(romboDeClave(a, t, p[1], p[2]));
    });
    caja.appendChild(fila);
  });
}

function textoValor(v) { return String(Number(Number(v).toFixed(2))).replace('.', ','); }

function romboDeClave(a, t, valor, curva) {
  const r = document.createElement('button');
  r.type = 'button';
  r.className = 'kf-rombo';
  r.style.left = pxDe(t).toFixed(1) + 'px';
  r.dataset.t = String(t);
  r.dataset.curva = curva || 'recta';
  const ayuda = a.nombre + ' = ' + textoValor(valor) + ' en ' + t.toFixed(2).replace('.', ',') + ' s';
  r.title = ayuda + '. Arrastrá para correrla; clic: llevar la línea roja; Supr: borrarla';
  r.setAttribute('aria-label', 'Clave de ' + ayuda);
  const mover = (desde, hasta) => {
    if (Math.abs(hasta - desde) < 1e-4) return;
    operar('clave_mover', [a.c.id, a.eid, a.id, desde, hasta]);
  };
  r.addEventListener('pointerdown', (ev) => {
    if (ev.button !== 0) return;
    ev.stopPropagation();
    ev.preventDefault();
    r.focus();
    kf.drag = { a, r, t0: t, t, x0: ev.clientX, movio: false, id: ev.pointerId };
    try { r.setPointerCapture(ev.pointerId); } catch (e) { /* sin captura, igual anda */ }
  });
  r.addEventListener('pointermove', (ev) => {
    const d = kf.drag;
    if (!d || d.r !== r) return;
    ev.stopPropagation();
    if (!d.movio && Math.abs(ev.clientX - d.x0) < 3) return;
    d.movio = true;
    r.classList.add('kf-rombo--arrastrando');
    let tn = tDeX(ev.clientX);
    tn = tiempoDe(cuadroDe(tn));                                              // de a cuadros, como el resto de la línea
    tn = Math.min(Math.max(tn, a.c.inicio), finClip(a.c));
    d.t = tn;
    r.style.left = pxDe(tn).toFixed(1) + 'px';
  });
  const soltar = (ev, cancelado) => {
    const d = kf.drag;
    if (!d || d.r !== r) return;
    ev.stopPropagation();
    kf.drag = null;
    r.classList.remove('kf-rombo--arrastrando');
    if (cancelado) { pintarCarrilesClaves(); return; }
    if (!d.movio) { irA(cuadroDe(d.t0)); return; }
    mover(d.t0, d.t);
  };
  r.addEventListener('pointerup', (ev) => soltar(ev, false));
  r.addEventListener('pointercancel', (ev) => soltar(ev, true));
  r.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && kf.drag && kf.drag.r === r) { ev.stopPropagation(); soltar(ev, true); return; }
    if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') {
      ev.preventDefault();
      ev.stopPropagation();
      const paso = (ev.shiftKey ? 10 : 1) / (S.fps || 25) * (ev.key === 'ArrowLeft' ? -1 : 1);
      const tn = Math.min(Math.max(t + paso, a.c.inicio), finClip(a.c));
      kf.foco = { cid: a.c.id, eid: a.eid, id: a.id, t: tn };
      mover(t, tn);
    } else if (ev.key === 'Delete' || ev.key === 'Backspace') {
      ev.preventDefault();
      ev.stopPropagation();
      operar('clave_quitar', [a.c.id, a.eid, a.id, t]);
    } else if (ev.key === 'Enter' || ev.key === ' ') {
      ev.preventDefault();
      ev.stopPropagation();
      irA(cuadroDe(t));
    }
  });
  r.dataset.kfk = a.c.id + ':' + a.eid + ':' + a.id;
  return r;
}

const _renderizarVideoClaves = renderizarVideo;
renderizarVideo = function () {
  _renderizarVideoClaves();
  pintarCarrilesClaves();
  // después de mover con las flechas, el foco vuelve al rombo que se movió
  if (kf.foco) {
    const f = kf.foco;
    kf.foco = null;
    const r = [...kf.caja.querySelectorAll('.kf-rombo')].find((n) => n.dataset.kfk === f.cid + ':' + f.eid + ':' + f.id && Math.abs(Number(n.dataset.t) - f.t) < 1e-3);
    if (r) r.focus();
  }
};
