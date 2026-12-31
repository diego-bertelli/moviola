/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — objetos seguidos (fase 19, motor/objetos.py)
   Marcar un objeto con clics en el visor (con Mayús, lo que NO es), ver su máscara, seguirlo en todo el clip
   (en segundo plano: SAM 2 tarda unos segundos por cuadro) y guardarlo en el proyecto. Lo usan «Difuminar un
   objeto» (el ajuste de tipo "objeto" de la tarjeta) y el logo o la animación («Pegar a un objeto»).
   La vista previa dibuja la mancha donde va a ir (aproximada: el difuminado de verdad se hace al exportar).
   Se carga después de efectos.js.
   ============================================================ */
'use strict';

const obj = {
  capa: $('objetos-visor'),
  marca: null,         // {cid, fid, s, puntos: [[x, y, positivo]], caja, png, alTerminar(oid)}
  siguiendo: false,
  pedido: 0            // para descartar una máscara que llega tarde (se hizo otro clic mientras tanto)
};

/* la caja del objeto en el segundo s de la fuente (la misma cuenta que motor/objetos.py caja_en) */
function cajaEn(pista, s) {
  if (!pista || !pista.length) return null;
  let lo = 0, hi = pista.length;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (pista[m][0] < s) lo = m + 1; else hi = m;
  }
  if (lo === 0) { const p = pista[0]; return p.length === 5 && s >= p[0] - 0.5 ? p.slice(1) : null; }
  if (lo >= pista.length) { const p = pista[pista.length - 1]; return p.length === 5 && s <= p[0] + 0.5 ? p.slice(1) : null; }
  const a = pista[lo - 1], b = pista[lo];
  const cerca = s - a[0] <= b[0] - s ? a : b;
  if (cerca.length < 5) return null;
  if (a.length < 5 || b.length < 5 || b[0] - a[0] < 1e-9) return cerca.slice(1);
  const f = (s - a[0]) / (b[0] - a[0]);
  return [1, 2, 3, 4].map((k) => a[k] + (b[k] - a[k]) * f);
}

function objetosDeFuente(fid) {
  const todos = (S.proy && S.proy.objetos) || {};
  return Object.keys(todos).map((k) => todos[k]).filter((o) => o.fuente === fid)
    .sort((a, b) => Number(a.id.slice(1)) - Number(b.id.slice(1)));
}

function vistosDe(o) {
  const n = o.pista.filter((q) => q.length === 5).length;
  return n + ' de ' + o.pista.length + ' cuadros';
}

/* ---------- en la tarjeta del efecto ---------- */

/* el ajuste de tipo "objeto": qué objeto (de este video) y el botón para marcar uno nuevo */
function campoObjeto(campo, cid, e, spec, valor) {
  campo.classList.add('campo--objeto');
  const hallado = buscarClip(cid);
  const fid = hallado ? hallado.clip.fuente : null;
  const lista = document.createElement('select');
  lista.dataset.fxk = e.id + ':' + spec.id;
  const ninguno = document.createElement('option');
  ninguno.value = '';
  ninguno.textContent = 'Ninguno todavía';
  lista.appendChild(ninguno);
  objetosDeFuente(fid).forEach((o) => {
    const op = document.createElement('option');
    op.value = o.id;
    op.textContent = o.nombre + ' (visto en ' + vistosDe(o) + ')';
    lista.appendChild(op);
  });
  lista.value = valor || '';
  lista.addEventListener('change', () => operar('cambiar_efecto', [cid, e.id, { [spec.id]: lista.value }]));
  campo.appendChild(lista);
  const nuevo = document.createElement('button');
  nuevo.type = 'button';
  nuevo.className = 'boton boton--chico fx__aca';
  nuevo.textContent = 'Marcar uno nuevo en el visor…';
  nuevo.dataset.fxk = e.id + ':' + spec.id + ':marcar';
  nuevo.disabled = !!fx.faltaObjetos;
  nuevo.title = fx.faltaObjetos || 'Hacé clic sobre el objeto en el visor; después se sigue solo en todo el clip';
  nuevo.addEventListener('click', (ev) => {
    ev.preventDefault();
    empezarMarca(cid, (oid) => operar('cambiar_efecto', [cid, e.id, { [spec.id]: oid }]));
  });
  campo.appendChild(nuevo);
  if (fx.faltaObjetos) {                       // en una pantalla táctil no hay «title»: el motivo se escribe
    const motivo = document.createElement('p');
    motivo.className = 'fx__nota';
    motivo.textContent = fx.faltaObjetos;
    campo.appendChild(motivo);
  }
  if (fx.faltaObjetos && typeof moAcceso === 'function') { const acceso = moAcceso('objetos'); if (acceso) campo.appendChild(acceso); }
}

/* en la tarjeta del logo y en la de la animación: «Pegar a un objeto» (claves de lugar que lo siguen) */
function filaPegarLogo(cid, e) {
  // las mismas frases para los dos, cada una entera (así se traducen)
  const dice = e.tipo === 'animacion' ? {
    cual: 'Objeto al que se pega la animación',
    centro: 'El centro de la animación va al centro del objeto en cada cuadro (las claves de lugar que haya se reemplazan)',
    marcar: 'Hacé clic sobre el objeto en el visor; después se sigue solo y la animación va con él',
    antes: 'Elegí antes el archivo de la animación',
  } : {
    cual: 'Objeto al que se pega el logo',
    centro: 'El centro del logo va al centro del objeto en cada cuadro (las claves de lugar que haya se reemplazan)',
    marcar: 'Hacé clic sobre el objeto en el visor; después se sigue solo y el logo va con él',
    antes: 'Elegí antes la imagen del logo',
  };
  const fila = document.createElement('div');
  fila.className = 'campo campo--objeto';
  fila.appendChild(document.createTextNode('Pegar a un objeto'));
  const hallado = buscarClip(cid);
  const objs = objetosDeFuente(hallado ? hallado.clip.fuente : null);
  const lista = document.createElement('select');
  lista.dataset.fxk = e.id + ':pegar';
  lista.setAttribute('aria-label', dice.cual);
  objs.forEach((o) => {
    const op = document.createElement('option');
    op.value = o.id;
    op.textContent = o.nombre;
    lista.appendChild(op);
  });
  const pegar = async (oid) => {
    let r;
    try {
      r = await llamar('objeto_pegar_logo', [cid, e.id, oid]);
    } catch (err) {
      if (e.tipo === 'animacion') r = { error: 'No pude pegar la animación: ' + mensajeDe(err) };
      else r = { error: 'No pude pegar el logo: ' + mensajeDe(err) };
    }
    if (r && r.proyecto) aplicarProyecto(r.proyecto);
    if (r && r.error) { avisar(r.error, 'ojo'); return; }
    if (e.tipo === 'animacion') avisar('La animación sigue al objeto: ' + r.resultado + ' claves de lugar. Se pueden retocar una por una.', 'info');
    else avisar('El logo sigue al objeto: ' + r.resultado + ' claves de lugar. Se pueden retocar una por una.', 'info');
  };
  if (objs.length) {
    fila.appendChild(lista);
    const boton = document.createElement('button');
    boton.type = 'button';
    boton.className = 'boton boton--chico';
    boton.textContent = 'Pegar';
    boton.dataset.fxk = e.id + ':pegar-ya';
    boton.title = dice.centro;
    boton.addEventListener('click', (ev) => { ev.preventDefault(); pegar(lista.value); });
    fila.appendChild(boton);
  }
  const nuevo = document.createElement('button');
  nuevo.type = 'button';
  nuevo.className = 'boton boton--chico fx__aca';
  nuevo.textContent = objs.length ? 'Marcar otro…' : 'Marcar uno en el visor…';
  nuevo.dataset.fxk = e.id + ':pegar-marcar';
  nuevo.disabled = !!fx.faltaObjetos || !e.params.archivo;
  nuevo.title = fx.faltaObjetos || (e.params.archivo ? dice.marcar : dice.antes);
  nuevo.addEventListener('click', (ev) => { ev.preventDefault(); empezarMarca(cid, pegar); });
  fila.appendChild(nuevo);
  if (fx.faltaObjetos && typeof moAcceso === 'function') { const acceso = moAcceso('objetos'); if (acceso) fila.appendChild(acceso); }
  return fila;
}

/* ---------- marcar en el visor ---------- */

function empezarMarca(cid, alTerminar) {
  if (fx.faltaObjetos) { avisar(fx.faltaObjetos, 'ojo'); return; }
  if (obj.siguiendo) { avisar('Ya se está siguiendo un objeto: esperá a que termine (o cancelalo).', 'ojo'); return; }
  const h = buscarClip(cid);
  if (!h) return;
  const c = h.clip, tl = lineaRoja();
  if (tl < c.inicio - 1e-6 || tl > c.inicio + largoClip(c) + 1e-6) {
    avisar('Llevá la línea roja a un momento de este clip donde se vea bien el objeto, y volvé a probar.', 'ojo');
    return;
  }
  if (S.reproduciendo) pausar();
  obj.marca = { cid, fid: c.fuente, s: fuenteEn(c, tl), puntos: [], caja: null, png: '', alTerminar };
  obj.capa.classList.add('objetos-visor--marcando');
  pintarManchas();          // mientras se marca, sin la mancha: se tiene que ver el objeto
  pintarMarca();
}

function salirDeMarca() {
  obj.marca = null;
  obj.pedido++;
  obj.capa.classList.remove('objetos-visor--marcando');
  pintarMarca();
  pintarManchas();
}

function fraccionEnVisor(ev) {
  const rm = medioVisor().getBoundingClientRect();
  const x = (ev.clientX - rm.left) / rm.width, y = (ev.clientY - rm.top) / rm.height;
  return x >= 0 && x <= 1 && y >= 0 && y <= 1 ? [x, y] : null;
}

async function probarMarca() {
  const m = obj.marca;
  if (!m) return;
  const n = ++obj.pedido;
  m.probando = true;
  pintarMarca();
  let r;
  try { r = await llamar('objeto_probar', [m.fid, m.s, m.puntos]); } catch (err) { r = { error: 'No pude marcar el objeto: ' + mensajeDe(err) }; }
  if (n !== obj.pedido || obj.marca !== m) return;
  m.probando = false;
  if (r && r.png) { m.png = r.png; m.caja = r.caja; m.error = r.caja ? '' : 'No encuentro un objeto ahí: probá más en el medio.'; }
  else { m.png = ''; m.caja = null; m.error = (r && r.error) || 'No pude marcar el objeto.'; }
  pintarMarca();
}

if (obj.capa) {
  obj.capa.addEventListener('pointerdown', (ev) => {
    if (!obj.marca || obj.siguiendo || ev.button !== 0) return;
    const p = fraccionEnVisor(ev);
    if (!p) return;
    ev.preventDefault();
    obj.marca.puntos.push([Math.round(p[0] * 1e5) / 1e5, Math.round(p[1] * 1e5) / 1e5, !ev.shiftKey]);
    if (obj.marca.puntos.length > 20) obj.marca.puntos.shift();
    if (!obj.marca.puntos.some((q) => q[2])) { obj.marca.error = 'El primer clic va sobre el objeto (sin Mayús).'; pintarMarca(); return; }
    probarMarca();
  });
}
document.addEventListener('keydown', (ev) => {
  if (ev.key === 'Escape' && obj.marca && !obj.siguiendo) salirDeMarca();
});

function estimado(c, tasa) {
  const n = Math.ceil(Math.abs(c.hasta - c.desde) * tasa) + 1;
  const seg = n * 4;        // SAM 2 en el procesador: unos 4 s por cuadro (con la placa de video, bastante menos)
  return n + ' cuadros: ' + (seg < 90 ? 'alrededor de un minuto' : 'unos ' + Math.round(seg / 60) + ' minutos') + ' en el procesador';
}

async function seguirMarca(tasa) {
  const m = obj.marca;
  if (!m || !m.caja) return;
  const h = buscarClip(m.cid);
  if (!h) { salirDeMarca(); return; }
  const c = h.clip;
  let r;
  try {
    r = await llamar('objeto_seguir_iniciar', [m.fid, m.s, m.puntos, Math.min(c.desde, c.hasta), Math.max(c.desde, c.hasta), tasa, null]);
  } catch (err) { r = { error: 'No pude empezar a seguirlo: ' + mensajeDe(err) }; }
  if (r && r.error) { m.error = r.error; pintarMarca(); return; }
  obj.siguiendo = true;
  m.progreso = 0;
  pintarMarca();
  for (;;) {
    await new Promise((ok) => setTimeout(ok, 500));
    let e;
    try { e = await llamar('objeto_seguir_estado'); } catch (err) { e = { estado: 'error', error: mensajeDe(err) }; }
    if (e.estado === 'siguiendo') { m.progreso = e.progreso || 0; pintarMarca(); continue; }
    obj.siguiendo = false;
    if (e.estado === 'listo') {
      const g = await operar('objeto_poner', [e.fid, { s: e.s, puntos: e.puntos }, e.pista, e.tasa, e.nombre]);
      salirDeMarca();
      if (g && g.resultado) {
        if (e.visto === 0) avisar('No encontré el objeto en ningún cuadro: probá marcarlo de nuevo.', 'ojo');
        else avisar('Listo: lo vi en ' + e.visto + ' de ' + e.total + ' cuadros.', 'info');
        if (m.alTerminar) await m.alTerminar(g.resultado);
      }
    } else if (e.estado === 'cancelado') {
      m.progreso = null;
      m.error = 'Cancelado. Podés volver a probar.';
      pintarMarca();
    } else {
      m.progreso = null;
      m.error = e.error || 'No pude seguir el objeto.';
      pintarMarca();
    }
    return;
  }
}

function boton(texto, alClic, clase) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'boton boton--chico' + (clase ? ' ' + clase : '');
  b.textContent = texto;
  b.addEventListener('click', (ev) => { ev.preventDefault(); ev.stopPropagation(); alClic(); });
  return b;
}

function pintarMarca() {
  const capa = obj.capa;
  if (!capa) return;
  // la barra va arriba de los mandos, debajo del visor (encima de la imagen taparía justo lo que se quiere marcar)
  let barra = document.querySelector('.marca-barra');
  let mascara = capa.querySelector('.marca-mascara');
  capa.querySelectorAll('.marca-punto').forEach((p) => p.remove());
  const m = obj.marca;
  $('transporte').classList.toggle('transporte--marcando', !!m);
  if (!m) {
    if (barra) barra.remove();
    if (mascara) mascara.remove();
    return;
  }
  const rm = medioVisor().getBoundingClientRect(), rv = $('visor').getBoundingClientRect();
  if (!mascara) {
    mascara = document.createElement('img');
    mascara.className = 'marca-mascara';
    mascara.alt = '';
    capa.appendChild(mascara);
  }
  mascara.hidden = !m.png;
  if (m.png && mascara.getAttribute('src') !== m.png) mascara.src = m.png;
  Object.assign(mascara.style, { left: (rm.left - rv.left) + 'px', top: (rm.top - rv.top) + 'px', width: rm.width + 'px', height: rm.height + 'px' });
  m.puntos.forEach((q) => {
    const p = document.createElement('span');
    p.className = 'marca-punto' + (q[2] ? '' : ' marca-punto--no');
    p.style.left = (rm.left - rv.left + q[0] * rm.width) + 'px';
    p.style.top = (rm.top - rv.top + q[1] * rm.height) + 'px';
    capa.appendChild(p);
  });
  if (!barra) {
    barra = document.createElement('div');
    barra.className = 'marca-barra';
    barra.setAttribute('role', 'group');
    barra.setAttribute('aria-label', 'Marcar un objeto');
    $('transporte').insertAdjacentElement('afterbegin', barra);
  }
  const tasaPrevia = barra.querySelector('select') ? Number(barra.querySelector('select').value) : null;
  barra.textContent = '';
  const texto = document.createElement('p');
  texto.className = 'marca-texto';
  texto.setAttribute('role', 'status');
  const h = buscarClip(m.cid);
  if (obj.siguiendo) {
    texto.textContent = 'Siguiendo el objeto… ' + Math.round((m.progreso || 0) * 100) + ' %';
    barra.appendChild(texto);
    const prog = document.createElement('progress');
    prog.max = 1;
    prog.value = m.progreso || 0;
    barra.appendChild(prog);
    barra.appendChild(boton('Cancelar', () => llamar('objeto_seguir_cancelar')));
    return;
  }
  texto.textContent = m.error ? m.error
    : (m.probando ? 'Buscando el objeto…'
      : (m.caja ? 'Lo pintado es lo que se va a seguir. Si sobra algo, tocalo con Mayús.'
        : 'Tocá el objeto. Con Mayús, lo que no es.'));
  barra.appendChild(texto);
  const tasas = fx.tasasObjetos && fx.tasasObjetos.length ? fx.tasasObjetos : [1, 2, 3, 5, 10];
  const lista = document.createElement('select');
  lista.setAttribute('aria-label', 'Cuántos cuadros por segundo se analizan');
  tasas.forEach((t) => {
    const o = document.createElement('option');
    o.value = String(t);
    o.textContent = t + (t === 1 ? ' cuadro' : ' cuadros') + ' por segundo' + (t === fx.tasaObjetos ? ' (recomendado)' : '');
    lista.appendChild(o);
  });
  lista.value = String(tasaPrevia || fx.tasaObjetos || 3);
  const cuanto = document.createElement('span');
  cuanto.className = 'marca-cuanto';
  const ponerCuanto = () => { cuanto.textContent = h ? estimado(h.clip, Number(lista.value)) : ''; };
  lista.addEventListener('change', ponerCuanto);
  ponerCuanto();
  barra.appendChild(lista);
  barra.appendChild(cuanto);
  const seguir = boton('Seguirlo en todo el clip', () => seguirMarca(Number(lista.value)), 'boton--primario');
  seguir.disabled = !m.caja || !!m.probando;
  barra.appendChild(seguir);
  const borrar = boton('Borrar los clics', () => { m.puntos = []; m.png = ''; m.caja = null; m.error = ''; obj.pedido++; pintarMarca(); });
  borrar.disabled = !m.puntos.length;
  barra.appendChild(borrar);
  barra.appendChild(boton('Cancelar', salirDeMarca));
}

/* ---------- la mancha en el visor (vista previa de «Difuminar un objeto») ---------- */

function pintarManchas() {
  const capa = obj.capa;
  if (!capa) return;
  const vivas = new Set();
  const v1 = S.proy ? pistaDe('V1') : null;
  const tl = S.proy && S.info ? tiempoDe(S.cuadro) : 0;
  const c = v1 ? clipEn(v1, tl) : null;
  const rm = medioVisor().getBoundingClientRect(), rv = $('visor').getBoundingClientRect();
  if (c && rm.height >= 20 && !obj.marca) {
    const s = fuenteEn(c, tl);
    (c.efectos || []).forEach((e) => {
      if (!e.activo || e.tipo !== 'difuminar_objeto' || !e.params.objeto) return;
      const o = ((S.proy && S.proy.objetos) || {})[e.params.objeto];
      const k = o ? cajaEn(o.pista, s) : null;
      if (!k) return;
      let d = capa.querySelector('.mancha-objeto[data-eid="' + e.id + '"]');
      if (!d) {
        d = document.createElement('div');
        d.className = 'mancha-objeto';
        d.dataset.eid = e.id;
        capa.appendChild(d);
      }
      vivas.add(d);
      const mg = (e.params.margen !== undefined ? e.params.margen : 15) / 200;
      const w = k[2] - k[0], h = k[3] - k[1];
      const x0 = Math.max(0, k[0] - w * mg), y0 = Math.max(0, k[1] - h * mg);
      const x1 = Math.min(1, k[2] + w * mg), y1 = Math.min(1, k[3] + h * mg);
      d.className = 'mancha-objeto mancha-objeto--' + (e.params.forma || 'difuminar') + (e.params.ovalo ? ' mancha-objeto--ovalo' : '');
      Object.assign(d.style, {
        left: (rm.left - rv.left + x0 * rm.width) + 'px', top: (rm.top - rv.top + y0 * rm.height) + 'px',
        width: ((x1 - x0) * rm.width) + 'px', height: ((y1 - y0) * rm.height) + 'px'
      });
    });
  }
  capa.querySelectorAll('.mancha-objeto').forEach((d) => { if (!vivas.has(d)) d.remove(); });
}

const _pintarPosicionObjetos = pintarPosicion;
pintarPosicion = function () {
  _pintarPosicionObjetos();
  pintarManchas();
  const m = obj.marca;
  if (m && !obj.siguiendo) {
    // si se movió la línea roja, la marca es en el cuadro nuevo: los clics del otro cuadro ya no sirven
    const h = buscarClip(m.cid), tl = lineaRoja();
    if (h && tl >= h.clip.inicio - 1e-6 && tl <= h.clip.inicio + largoClip(h.clip) + 1e-6) {
      const s = fuenteEn(h.clip, tl);
      if (Math.abs(s - m.s) > 0.02) {
        Object.assign(m, { s, puntos: [], png: '', caja: null, error: '', probando: false });
        obj.pedido++;
      }
    }
    pintarMarca();
  }
};
window.addEventListener('resize', () => { pintarManchas(); pintarMarca(); });
