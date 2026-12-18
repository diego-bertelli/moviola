/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — el selector de archivos de la página
   En Windows y Linux los «Elegir…» abren el selector del sistema y esto no hace nada. En Android no hay un selector que
   entregue rutas: el motor deja el pedido (api/selector.py) y esta parte lo muestra, recorre las carpetas permitidas y
   contesta. Los botones que piden un archivo no cambian: siguen esperando la respuesta de su «elegir_…» de siempre.
   Se carga al final y usa $, llamar y t.
   ============================================================ */
'use strict';

const sel = {
  dlg: $('dlg-selector'), titulo: $('sel-titulo'), raices: $('sel-raices'), arriba: $('sel-arriba'), donde: $('sel-carpeta'),
  lista: $('sel-lista'), vacia: $('sel-vacia'), permiso: $('sel-permiso'), campo: $('sel-nombre-campo'), nombre: $('sel-nombre'), error: $('sel-error'),
  cancelar: $('sel-cancelar'), aceptar: $('sel-aceptar'), cuantos: $('sel-cuantos'), orden: $('sel-orden'), traer: $('sel-traer'),
  sistema: $('sel-sistema'), truncada: $('sel-truncada'),
  pedido: null, carpeta: null, subir: null, elegidos: [], reemplazar: false, alTerminar: null, ocupado: false,
  entradas: [], porFecha: true, pendientes: [], dibujadas: 0,
  // las miniaturas: se piden solo para lo que se ve, de a pocas, y lo ya pedido se recuerda mientras Moviola está abierta
  minis: new Map(), cola: [], pidiendo: 0, tanda: 0, mirador: null
};
const SEL_A_LA_VEZ = 3;
const SEL_MAX_RECORDADAS = 400;

function selAviso(texto) {
  sel.error.textContent = texto || '';
  sel.error.hidden = !texto;
}

function selTamano(bytes) {
  if (!(bytes >= 0)) return '';
  if (bytes < 1048576) return Math.max(1, Math.round(bytes / 1024)) + ' KB';
  const mb = bytes / 1048576;
  if (mb < 1024) return (mb < 100 ? Math.round(mb * 10) / 10 : Math.round(mb)).toLocaleString() + ' MB';
  return (Math.round(mb / 102.4) / 10).toLocaleString() + ' GB';
}

function selBotones() {
  const p = sel.pedido;
  if (!p) return;
  sel.aceptar.hidden = p.modo === 'uno';
  sel.aceptar.textContent = p.modo === 'carpeta' ? 'Elegir esta carpeta' : p.modo === 'guardar' ? (sel.reemplazar ? 'Reemplazar' : 'Guardar') : 'Abrir';
  sel.aceptar.disabled = sel.ocupado || (p.modo === 'varios' ? !sel.elegidos.length
    : p.modo === 'carpeta' ? !sel.carpeta : !sel.carpeta || !sel.nombre.value.trim());
  sel.arriba.disabled = sel.ocupado || !sel.carpeta;
  sel.traer.disabled = sel.ocupado;
  sel.sistema.disabled = sel.ocupado;
  const n = p.modo === 'varios' ? sel.elegidos.length : 0;      // puede haber elegidos en carpetas que ahora no se ven
  sel.cuantos.hidden = !n;
  sel.cuantos.textContent = n === 1 ? '1 elegido' : n ? n + ' elegidos' : '';
}

function selFecha(segundos) {
  if (!(segundos > 0)) return '';
  try {
    return new Date(segundos * 1000).toLocaleDateString(document.documentElement.lang || undefined, { day: '2-digit', month: '2-digit', year: '2-digit' });
  } catch (err) { return ''; }
}

function selConMiniatura(e) {
  return !e.carpeta && (e.clase === 'video' || e.clase === 'imagen' || e.clase === 'audio');
}

/* Una miniatura: la clave lleva el tamaño y la fecha, así que si el archivo cambia se pide de nuevo. null = no hay imagen. */
function selClaveMini(e) { return e.ruta + '|' + e.tamano + '|' + e.fecha; }

/* datos: {direccion, duracion}. Un audio sin tapa lleva un ícono de nota y cuánto dura; con tapa, su imagen. */
function selTiempo(segundos) {
  const s = Math.round(segundos);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(r).padStart(2, '0');
}

function selPonerMini(caja, datos) {
  if (!datos || caja.firstChild) return;
  const audio = caja.classList.contains('sel__mini--audio');
  if (datos.direccion) {
    const img = document.createElement('img');
    img.alt = '';
    img.decoding = 'async';
    img.src = datos.direccion;
    caja.appendChild(img);
  } else if (audio) {
    const nota = document.createElement('span');
    nota.className = 'sel__nota';
    nota.textContent = '♪';
    nota.setAttribute('aria-hidden', 'true');
    caja.appendChild(nota);
  }
  if (audio && datos.duracion > 0) {
    const tiempo = document.createElement('span');
    tiempo.className = 'sel__duracion';
    tiempo.setAttribute('data-sin-traducir', '');
    tiempo.textContent = selTiempo(datos.duracion);
    caja.appendChild(tiempo);
  }
}

function selPedirMinis() {
  while (sel.pidiendo < SEL_A_LA_VEZ && sel.cola.length) {
    const p = sel.cola.shift();
    if (p.tanda !== sel.tanda || !p.caja.isConnected) continue;        // se cambió de carpeta antes de que le tocara
    const clave = selClaveMini(p.e);
    if (sel.minis.has(clave)) { selPonerMini(p.caja, sel.minis.get(clave)); continue; }
    sel.pidiendo++;
    llamar('selector_miniatura', [p.e.ruta]).then((r) => (r && !r.error ? { direccion: r.imagen || null, duracion: r.duracion || 0 } : null), () => undefined).then((direccion) => {
      sel.pidiendo--;
      if (direccion !== undefined) {                 // undefined: falló el pedido (no el archivo); se puede volver a intentar
        if (sel.minis.size >= SEL_MAX_RECORDADAS) sel.minis.delete(sel.minis.keys().next().value);
        sel.minis.set(clave, direccion);
        if (p.caja.isConnected) selPonerMini(p.caja, direccion);
      }
      selPedirMinis();
    });
  }
}

function selMirar(caja, e) {
  const clave = selClaveMini(e);
  if (sel.minis.has(clave)) { selPonerMini(caja, sel.minis.get(clave)); return; }
  const tanda = sel.tanda;
  if (!sel.mirador) {
    if (typeof IntersectionObserver !== 'function') { sel.cola.push({ caja, e, tanda }); selPedirMinis(); return; }
    sel.mirador = new IntersectionObserver((vistas) => {
      vistas.forEach((v) => {
        if (!v.isIntersecting) return;
        sel.mirador.unobserve(v.target);
        if (v.target.selEntrada) sel.cola.push({ caja: v.target, e: v.target.selEntrada, tanda: sel.tanda });
      });
      selPedirMinis();
    }, { root: sel.lista, rootMargin: '160px' });
  }
  caja.selEntrada = e;
  sel.mirador.observe(caja);
}

function selFila(e) {
  const li = document.createElement('li');
  const b = document.createElement('button');
  b.type = 'button';
  const conMini = selConMiniatura(e);
  b.className = 'sel__fila' + (e.carpeta ? ' sel__fila--carpeta' : '') + (conMini ? ' sel__fila--mini' : '');
  if (conMini) {
    li.className = 'sel__celda';
    const caja = document.createElement('span');
    caja.className = 'sel__mini sel__mini--' + e.clase;
    b.appendChild(caja);
    selMirar(caja, e);
  }
  const nombre = document.createElement('span');
  nombre.className = 'sel__nombre-fila';
  nombre.textContent = e.nombre;
  if (!e.raiz) nombre.setAttribute('data-sin-traducir', '');      // el nombre de un archivo no se traduce; «Videos», «Descargas»… sí
  b.appendChild(nombre);
  if (!e.carpeta) {
    const peso = document.createElement('span');
    peso.className = 'sel__peso';
    peso.setAttribute('data-sin-traducir', '');
    const fecha = selFecha(e.fecha);
    peso.textContent = selTamano(e.tamano) + (fecha ? ' · ' + fecha : '');
    b.appendChild(peso);
    if (sel.pedido.modo === 'varios') b.setAttribute('aria-pressed', sel.elegidos.includes(e.ruta) ? 'true' : 'false');
  }
  b.addEventListener('click', () => { if (e.carpeta) selIr(e.ruta); else selTocarArchivo(e, b); });
  li.appendChild(b);
  return li;
}

async function selIr(carpeta) {
  let r;
  sel.ocupado = true; selBotones();
  try { r = await llamar('selector_listar', [carpeta || null]); } catch (err) { r = { error: 'No pude leer esa carpeta.' }; }
  sel.ocupado = false;
  if (!r || r.error) { selAviso((r && r.error) || 'No pude leer esa carpeta.'); selBotones(); return; }
  selAviso('');
  sel.carpeta = r.carpeta; sel.subir = r.arriba; sel.reemplazar = false;      // lo elegido queda: se juntan cosas de varias carpetas
  sel.raices.textContent = '';
  (r.raices || []).forEach((raiz) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'boton boton--chico';
    b.textContent = raiz.nombre;
    const adentro = !!r.carpeta && (selDentro(r.carpeta, raiz.ruta));
    b.setAttribute('aria-pressed', adentro ? 'true' : 'false');
    b.addEventListener('click', () => selIr(raiz.ruta));
    sel.raices.appendChild(b);
  });
  // la carpeta se muestra desde su raíz («Videos / Viaje»), no con la ruta entera del teléfono
  const raiz = (r.raices || []).find((x) => r.carpeta && (selDentro(r.carpeta, x.ruta)));
  sel.donde.textContent = raiz ? r.carpeta.slice(raiz.ruta.length).split(/[\\/]/).filter(Boolean).join(' / ') : '';
  sel.entradas = r.carpeta ? r.entradas : (r.raices || []).map((x) => ({ nombre: x.nombre, ruta: x.ruta, carpeta: true, raiz: true }));
  selDibujar();
  // la aclaración del permiso es para cuando no se ve ningún archivo: con archivos a la vista le saca lugar a las miniaturas
  sel.permiso.hidden = !r.telefono || sel.entradas.some((e) => !e.carpeta);
  sel.truncada.hidden = !r.truncada;
  sel.sistema.hidden = !r.pc;                          // en la PC siempre se puede pasar al selector del sistema
  // lo que Moviola no ve por su ruta (la nube, otra app, un proyecto traído de la PC) se busca con el selector de Android
  sel.traer.hidden = !r.traer || !sel.pedido || (sel.pedido.modo !== 'uno' && sel.pedido.modo !== 'varios');
  selBotones();
}

/* Dibuja lo que hay en la carpeta. Las carpetas van primero, por nombre; los archivos, los más nuevos primero (como la galería del
   teléfono) o por nombre, según el botón. Si hay fotos o videos se ven en cuadrícula, con su miniatura. */
function selDibujar() {
  sel.tanda++;                                       // lo que quedaba en la cola de la carpeta anterior ya no se pide
  sel.cola = [];
  if (sel.mirador) sel.mirador.disconnect();
  const carpetas = sel.entradas.filter((e) => e.carpeta);
  let archivos = sel.entradas.filter((e) => !e.carpeta);
  if (sel.porFecha) archivos = archivos.slice().sort((a, b) => (b.fecha || 0) - (a.fecha || 0));      // el motor ya los manda por nombre
  sel.lista.textContent = '';
  sel.lista.classList.toggle('sel__lista--cuadricula', archivos.some(selConMiniatura));
  sel.pendientes = carpetas.concat(archivos);          // una carpeta con miles de archivos se dibuja de a tandas, mientras se baja
  sel.dibujadas = 0;
  selMasFilas();
  sel.vacia.hidden = sel.entradas.length > 0;
  sel.orden.hidden = archivos.length < 2;
  sel.orden.textContent = sel.porFecha ? 'Más nuevos primero' : 'Por nombre';
  sel.lista.scrollTop = 0;
}

const SEL_TANDA = 300;
function selMasFilas() {
  const hasta = Math.min(sel.pendientes.length, sel.dibujadas + SEL_TANDA);
  for (; sel.dibujadas < hasta; sel.dibujadas++) sel.lista.appendChild(selFila(sel.pendientes[sel.dibujadas]));
}
sel.lista.addEventListener('scroll', () => {
  if (sel.dibujadas < sel.pendientes.length && sel.lista.scrollTop + sel.lista.clientHeight > sel.lista.scrollHeight - 600) selMasFilas();
});

// ¿esta carpeta es la base o está adentro de ella? (las rutas del teléfono llevan «/»; las de Windows, «\»)
function selDentro(carpeta, base) {
  return carpeta === base || carpeta.startsWith(base + '/') || carpeta.startsWith(base + '\\');
}

function selTocarArchivo(e, boton) {
  const p = sel.pedido;
  if (p.modo === 'uno') { selContestar(e.ruta); return; }
  if (p.modo === 'guardar') { sel.nombre.value = e.nombre; sel.reemplazar = false; selAviso(''); selBotones(); return; }
  const i = sel.elegidos.indexOf(e.ruta);
  if (i >= 0) sel.elegidos.splice(i, 1); else sel.elegidos.push(e.ruta);
  boton.setAttribute('aria-pressed', i >= 0 ? 'false' : 'true');
  selBotones();
}

async function selContestar(valor) {
  const p = sel.pedido;
  if (!p || sel.ocupado) return;
  let r;
  sel.ocupado = true; selBotones();
  try { r = await llamar('selector_responder', [p.id, valor]); } catch (err) { r = { error: 'No pude leer esa carpeta.' }; }
  sel.ocupado = false;
  if (r && r.existe) {
    sel.reemplazar = true;
    selAviso('Ya hay un archivo con ese nombre. Tocá «Reemplazar» para pisarlo.');
    selBotones();
    return;
  }
  if (r && r.error && valor !== null) { selAviso(r.error); selBotones(); return; }
  sel.pedido = null;
  if (sel.dlg.open) sel.dlg.close();
  const listo = sel.alTerminar;
  sel.alTerminar = null;
  if (listo) listo();
}

/* «Buscar en otra app…»: el selector de Android. Lo que se elige llega como una ruta más (el motor lo ubica o lo copia) y se
   contesta igual que si se hubiera tocado en la lista. */
async function selTraer() {
  const p = sel.pedido;
  if (!p || sel.ocupado) return;
  let r;
  sel.ocupado = true; selAviso(''); selBotones();
  try { r = await llamar('selector_traer'); } catch (err) { r = { error: 'No pude traer ese archivo.' }; }
  sel.ocupado = false;
  if (sel.pedido !== p) return;                       // mientras tanto se cerró el selector
  if (!r || r.error) { selAviso((r && r.error) || 'No pude traer ese archivo.'); selBotones(); return; }
  if (r.cancelado || !r.ruta) { selBotones(); return; }
  if (p.modo === 'uno') { selContestar(r.ruta); return; }
  if (!sel.elegidos.includes(r.ruta)) sel.elegidos.push(r.ruta);
  selIr(r.carpeta);                                   // se muestra dónde quedó, ya marcado
}

/* «Usar el selector del sistema…» (solo en la PC): el pedido sigue, pero con el selector del sistema. El motor lo abre y contesta
   por su cuenta; acá solo se cierra este. */
async function selDelSistema() {
  const p = sel.pedido;
  if (!p || sel.ocupado) return;
  sel.ocupado = true; selBotones();
  let r;
  try { r = await llamar('selector_del_sistema', [p.id]); } catch (err) { r = { error: 'No pude abrir el selector del sistema.' }; }
  sel.ocupado = false;
  if (r && r.error) { selAviso(r.error); selBotones(); return; }
  sel.pedido = null;
  if (sel.dlg.open) sel.dlg.close();
  const listo = sel.alTerminar;
  sel.alTerminar = null;
  if (listo) listo();
}

function selAceptar() {
  const p = sel.pedido;
  if (!p) return;
  if (p.modo === 'varios') selContestar(sel.elegidos.slice());
  else if (p.modo === 'carpeta') selContestar(sel.carpeta);
  else if (p.modo === 'guardar') selContestar({ carpeta: sel.carpeta, nombre: sel.nombre.value, reemplazar: sel.reemplazar });
}

function selMostrar(pedido) {
  return new Promise((listo) => {
    sel.pedido = pedido; sel.alTerminar = listo; sel.elegidos = []; sel.reemplazar = false; sel.ocupado = false;
    sel.titulo.textContent = pedido.titulo;
    sel.campo.hidden = pedido.modo !== 'guardar';
    sel.nombre.value = pedido.modo === 'guardar' ? pedido.nombre || '' : '';
    selAviso('');
    if (!sel.dlg.open) sel.dlg.showModal();
    selIr(pedido.carpeta || null);
  });
}

sel.orden.addEventListener('click', () => { sel.porFecha = !sel.porFecha; selDibujar(); });
sel.traer.addEventListener('click', selTraer);
sel.sistema.addEventListener('click', selDelSistema);
sel.arriba.addEventListener('click', () => selIr(sel.subir));         // desde una carpeta permitida vuelve al punto de partida
sel.aceptar.addEventListener('click', selAceptar);
sel.cancelar.addEventListener('click', () => selContestar(null));
sel.dlg.addEventListener('cancel', (ev) => { ev.preventDefault(); selContestar(null); });      // Esc
// Si el diálogo se cierra por otro camino (en Android, el botón «atrás» lo cierra directamente), el pedido tiene que quedar
// contestado igual: si no, el «Elegir…» que lo pidió queda esperando y no se vuelve a mostrar ningún selector.
sel.dlg.addEventListener('close', () => { if (sel.pedido) selContestar(null); });
sel.nombre.addEventListener('input', () => { sel.reemplazar = false; selAviso(''); selBotones(); });
sel.nombre.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); if (!sel.aceptar.disabled) selAceptar(); } });

/* Siempre hay un pedido «¿hay algún selector para mostrar?» esperando en el motor: contesta apenas alguien toca un «Elegir…»
   (o a los 20 s con «nada», y se vuelve a preguntar). Donde el selector es el del sistema contesta que no hay y esto termina. */
(async function selEscuchar() {
  for (;;) {
    let r;
    try { r = await llamar('selector_esperar'); } catch (err) { await new Promise((s) => setTimeout(s, 3000)); continue; }
    if (!r || !r.activo) return;
    if (r.pedido) await selMostrar(r.pedido);
  }
})();
