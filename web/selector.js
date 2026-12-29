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
  sistema: $('sel-sistema'), truncada: $('sel-truncada'), ruta: $('sel-ruta'), vista: $('sel-vista'),
  pc: false, marcado: null, ancla: null, enLista: false, ordenado: 'fecha', enfocar: false, volverA: null, tipeo: '', tipeoPlazo: 0,
  pedido: null, carpeta: null, subir: null, elegidos: [], reemplazar: false, alTerminar: null, ocupado: false, enCarpeta: 0,
  entradas: [], pendientes: [], dibujadas: 0,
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
  sel.aceptar.hidden = p.modo === 'uno' && !sel.pc;          // en el teléfono se toca el archivo; en la PC se marca y se abre con «Abrir» o doble clic
  sel.aceptar.textContent = p.modo === 'carpeta' ? 'Elegir esta carpeta' : p.modo === 'guardar' ? (sel.reemplazar ? 'Reemplazar' : 'Guardar') : 'Abrir';
  sel.aceptar.disabled = sel.ocupado || (p.modo === 'varios' ? !sel.elegidos.length : p.modo === 'uno' ? !sel.marcado
    : p.modo === 'carpeta' ? !sel.carpeta : !sel.carpeta || !sel.nombre.value.trim());
  sel.arriba.disabled = sel.ocupado || !sel.carpeta;
  sel.ruta.disabled = sel.ocupado;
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
  b.selRuta = e.ruta;
  b.className = 'sel__fila' + (e.carpeta ? ' sel__fila--carpeta' : '') + (conMini ? ' sel__fila--mini' : '');
  if (conMini) {
    li.className = 'sel__celda';
    const caja = document.createElement('span');
    caja.className = 'sel__mini sel__mini--' + e.clase;
    b.appendChild(caja);
    if (e.nube) {
      /* Solo en la nube (OneDrive «Archivos a petición»): pedirle la miniatura obligaría a Windows a bajarlo entero. Abrirlo, sí. */
      const nube = document.createElement('span');
      nube.className = 'sel__nube';
      nube.textContent = '☁';
      nube.setAttribute('aria-hidden', 'true');
      nube.setAttribute('data-sin-traducir', '');
      caja.appendChild(nube);
      b.setAttribute('title', 'En la nube: se baja al abrirlo');
    } else {
      selMirar(caja, e);
    }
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
    else if (sel.pedido.modo === 'uno' && sel.pc) b.setAttribute('aria-pressed', sel.marcado === e.ruta ? 'true' : 'false');
  }
  b.addEventListener('click', (ev) => { if (selEsRebote(e, ev)) return; if (e.carpeta) selIr(e.ruta); else selTocarArchivo(e, b, ev); });
  if (!e.carpeta) b.addEventListener('dblclick', () => { if (!sel.enCarpeta) selDoble(e); });
  li.appendChild(b);
  return li;
}

/* Doble clic en una carpeta: el primer clic entra y el segundo cae sobre lo que haya quedado debajo del mouse, que es otra cosa. No cuenta
   (elegía o abría un archivo cualquiera). Es el segundo de un doble clic si el navegador lo cuenta así (`detail` 2 o más) o si llegó
   enseguida (con el dedo, dos toques son dos clics sueltos). `detail` 0 es el teclado, que no apunta a ningún lugar. */
const SEL_REBOTE = 300;              // ms
function selEsRebote(e, ev) {
  if (sel.enCarpeta && (ev.detail > 1 || (ev.detail === 1 && ev.timeStamp - sel.enCarpeta < SEL_REBOTE))) return true;
  sel.enCarpeta = e.carpeta && ev.detail > 0 ? ev.timeStamp : 0;       // cuándo se tocó la carpeta; 0: el último clic no fue en una
  return false;
}

async function selIr(carpeta) {
  let r;
  sel.ocupado = true; selBotones();
  try { r = await llamar('selector_listar', [carpeta || null]); } catch (err) { r = { error: 'No pude leer esa carpeta.' }; }
  sel.ocupado = false;
  if (!r || r.error) { selAviso((r && r.error) || 'No pude leer esa carpeta.'); sel.ruta.value = sel.carpeta || ''; selBotones(); return false; }
  selAviso('');
  sel.pc = !!r.pc;
  sel.carpeta = r.carpeta; sel.subir = r.arriba; sel.reemplazar = false;      // lo elegido queda: se juntan cosas de varias carpetas
  sel.raices.textContent = '';
  (r.raices || []).forEach((raiz) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'boton boton--chico';
    b.textContent = raiz.nombre;
    const adentro = !!r.carpeta && (selDentro(r.carpeta, raiz.ruta));
    b.setAttribute('aria-pressed', adentro ? 'true' : 'false');
    b.addEventListener('click', () => { sel.enfocar = true; selIr(raiz.ruta); });
    sel.raices.appendChild(b);
  });
  // la carpeta se muestra desde su raíz («Videos / Viaje»), no con la ruta entera del teléfono
  const raiz = (r.raices || []).find((x) => r.carpeta && (selDentro(r.carpeta, x.ruta)));
  sel.donde.textContent = raiz ? r.carpeta.slice(raiz.ruta.length).split(/[\\/]/).filter(Boolean).join(' / ') : '';
  sel.donde.hidden = sel.pc;                            // en la PC se ve la ruta entera, y se puede escribir o pegar otra
  sel.ruta.hidden = !sel.pc;
  sel.ruta.value = r.carpeta || '';
  sel.entradas = r.carpeta ? r.entradas : (r.raices || []).map((x) => ({ nombre: x.nombre, ruta: x.ruta, carpeta: true, raiz: true }));
  selDibujar();
  // la aclaración del permiso es para cuando no se ve ningún archivo: con archivos a la vista le saca lugar a las miniaturas
  sel.permiso.hidden = !r.telefono || sel.entradas.some((e) => !e.carpeta);
  sel.truncada.hidden = !r.truncada;
  sel.sistema.hidden = !r.pc;                          // en la PC siempre se puede pasar al selector del sistema
  // lo que Moviola no ve por su ruta (la nube, otra app, un proyecto traído de la PC) se busca con el selector de Android
  sel.traer.hidden = !r.traer || !sel.pedido || (sel.pedido.modo !== 'uno' && sel.pedido.modo !== 'varios');
  selBotones();
  return true;
}

/* Dibuja lo que hay en la carpeta. Las carpetas van primero, por nombre; los archivos, los más nuevos primero (como la galería del
   teléfono) o por nombre, según el botón. Si hay fotos o videos se ven en cuadrícula, con su miniatura. */
function selDibujar() {
  const foco = document.activeElement;              // si estaba en la lista (o en nada), después de dibujar vuelve a quedar en la lista
  const robar = sel.enfocar || sel.lista.contains(foco) || foco === document.body;
  sel.tanda++;                                       // lo que quedaba en la cola de la carpeta anterior ya no se pide
  sel.cola = [];
  if (sel.mirador) sel.mirador.disconnect();
  const carpetas = sel.entradas.filter((e) => e.carpeta);
  let archivos = sel.entradas.filter((e) => !e.carpeta);
  if (sel.ordenado === 'fecha') archivos = archivos.slice().sort((a, b) => (b.fecha || 0) - (a.fecha || 0));      // el motor ya los manda por nombre
  else if (sel.ordenado === 'tamano') archivos = archivos.slice().sort((a, b) => (b.tamano || 0) - (a.tamano || 0));
  sel.lista.textContent = '';
  const hayMinis = archivos.some(selConMiniatura);
  sel.lista.classList.toggle('sel__lista--cuadricula', hayMinis && !sel.enLista);
  sel.pendientes = carpetas.concat(archivos);          // una carpeta con miles de archivos se dibuja de a tandas, mientras se baja
  sel.dibujadas = 0;
  selMasFilas();
  sel.vacia.hidden = sel.entradas.length > 0;
  sel.orden.hidden = archivos.length < 2;
  sel.orden.textContent = sel.ordenado === 'fecha' ? 'Más nuevos primero' : sel.ordenado === 'tamano' ? 'Más grandes primero' : 'Por nombre';
  sel.vista.hidden = !hayMinis;
  sel.vista.textContent = sel.enLista ? 'Ver en cuadrícula' : 'Ver en lista';
  sel.lista.scrollTop = 0;
  if (sel.pc && robar) {                             // con el teclado: el foco queda en la lista (o en la carpeta de la que se subió)
    sel.enfocar = false;
    const filas = selFilas();
    const f = (sel.volverA && filas.find((b) => b.querySelector('.sel__nombre-fila').textContent === sel.volverA)) || filas[0];
    sel.volverA = null;
    if (f) f.focus();
  }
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

function selFilas() { return [...sel.lista.querySelectorAll('.sel__fila')]; }
function selArchivos() { return selFilas().filter((b) => b.selRuta && !b.classList.contains('sel__fila--carpeta')); }

function selMarcar(ruta) {
  sel.marcado = ruta;
  selArchivos().forEach((b) => b.setAttribute('aria-pressed', b.selRuta === ruta ? 'true' : 'false'));
  selBotones();
}

function selTocarArchivo(e, boton, ev) {
  const p = sel.pedido;
  if (p.modo === 'uno') { if (sel.pc) selMarcar(e.ruta); else selContestar(e.ruta); return; }
  if (p.modo === 'guardar') { sel.nombre.value = e.nombre; sel.reemplazar = false; selAviso(''); selBotones(); return; }
  if (ev && ev.shiftKey && sel.ancla && sel.ancla !== e.ruta) {          // Mayús + clic: todo lo que hay entre el último que se tocó y este
    const archivos = selArchivos();
    const a = archivos.findIndex((b) => b.selRuta === sel.ancla), z = archivos.indexOf(boton);
    if (a >= 0 && z >= 0) {
      archivos.slice(Math.min(a, z), Math.max(a, z) + 1).forEach((b) => {
        if (!sel.elegidos.includes(b.selRuta)) sel.elegidos.push(b.selRuta);
        b.setAttribute('aria-pressed', 'true');
      });
      selBotones();
      return;
    }
  }
  sel.ancla = e.ruta;
  const i = sel.elegidos.indexOf(e.ruta);
  if (i >= 0) sel.elegidos.splice(i, 1); else sel.elegidos.push(e.ruta);
  boton.setAttribute('aria-pressed', i >= 0 ? 'false' : 'true');
  selBotones();
}

/* Doble clic en un archivo (solo en la PC): lo abre. Con varios, abre lo elegido más este. Para guardar, intenta guardar con ese nombre
   (si ya existe, pide confirmar el reemplazo como siempre). */
function selDoble(e) {
  const p = sel.pedido;
  if (!p || sel.ocupado || !sel.pc) return;
  if (p.modo === 'uno') selContestar(e.ruta);
  else if (p.modo === 'varios') { if (!sel.elegidos.includes(e.ruta)) sel.elegidos.push(e.ruta); selContestar(sel.elegidos.slice()); }
  else if (p.modo === 'guardar' && !sel.aceptar.disabled) selAceptar();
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
  (r.rutas || [r.ruta]).forEach((ruta) => { if (!sel.elegidos.includes(ruta)) sel.elegidos.push(ruta); });
  await selIr(r.carpeta);                             // se muestra dónde quedó, ya marcado
  if (r.faltan && sel.pedido === p) selAviso('No pude traer alguno de esos archivos.');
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
  if (p.modo === 'uno') { if (sel.marcado) selContestar(sel.marcado); }
  else if (p.modo === 'varios') selContestar(sel.elegidos.slice());
  else if (p.modo === 'carpeta') selContestar(sel.carpeta);
  else if (p.modo === 'guardar') selContestar({ carpeta: sel.carpeta, nombre: sel.nombre.value, reemplazar: sel.reemplazar });
}

function selMostrar(pedido) {
  return new Promise((listo) => {
    sel.pedido = pedido; sel.alTerminar = listo; sel.elegidos = []; sel.marcado = null; sel.ancla = null; sel.reemplazar = false; sel.ocupado = false;
    sel.enfocar = true;
    sel.titulo.textContent = pedido.titulo;
    sel.campo.hidden = pedido.modo !== 'guardar';
    sel.nombre.value = pedido.modo === 'guardar' ? pedido.nombre || '' : '';
    selAviso('');
    if (!sel.dlg.open) sel.dlg.showModal();
    selIr(pedido.carpeta || null);
  });
}

sel.orden.addEventListener('click', () => {
  const ciclo = sel.pc ? ['fecha', 'nombre', 'tamano'] : ['fecha', 'nombre'];
  sel.ordenado = ciclo[(ciclo.indexOf(sel.ordenado) + 1) % ciclo.length];
  selDibujar();
});
sel.vista.addEventListener('click', () => { sel.enLista = !sel.enLista; selDibujar(); });
sel.traer.addEventListener('click', selTraer);
sel.sistema.addEventListener('click', selDelSistema);
// desde una carpeta permitida vuelve al punto de partida; el foco queda en la carpeta de la que se subió
function selSubir() {
  if (sel.arriba.disabled) return;
  sel.volverA = sel.carpeta ? sel.carpeta.split(/[\\/]/).filter(Boolean).pop() : null;
  sel.enfocar = true;
  selIr(sel.subir);
}
sel.arriba.addEventListener('click', selSubir);
sel.aceptar.addEventListener('click', selAceptar);
sel.cancelar.addEventListener('click', () => selContestar(null));
sel.dlg.addEventListener('cancel', (ev) => { ev.preventDefault(); selContestar(null); });      // Esc
// Si el diálogo se cierra por otro camino (en Android, el botón «atrás» lo cierra directamente), el pedido tiene que quedar
// contestado igual: si no, el «Elegir…» que lo pidió queda esperando y no se vuelve a mostrar ningún selector.
sel.dlg.addEventListener('close', () => { if (sel.pedido) selContestar(null); });
sel.nombre.addEventListener('input', () => { sel.reemplazar = false; selAviso(''); selBotones(); });
sel.nombre.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); if (!sel.aceptar.disabled) selAceptar(); } });

/* La ruta de arriba (solo en la PC): se puede escribir o pegar otra carpeta y Enter. El motor sigue dejando pasar solo las permitidas. */
sel.ruta.addEventListener('keydown', (ev) => {
  if (ev.key !== 'Enter') return;
  ev.preventDefault();
  if (!sel.ocupado) { sel.enfocar = false; selIr(sel.ruta.value.trim()); }
});

/* El teclado (en la PC; en el teléfono las flechas y las letras no hacen daño). Con el selector abierto, ninguna tecla llega a los atajos
   del editor que hay detrás (flechas = cuadro anterior, espacio = reproducir…). */
const SEL_FLECHAS = ['ArrowDown', 'ArrowUp', 'ArrowLeft', 'ArrowRight', 'Home', 'End'];

function selMasHastaElFinal() { while (sel.dibujadas < sel.pendientes.length) selMasFilas(); }

function selVecino(actual, tecla) {
  const filas = selFilas();
  const i = filas.indexOf(actual);
  if (i < 0) return filas[0] || null;
  if (tecla === 'Home') return filas[0];
  if (tecla === 'End') { selMasHastaElFinal(); return selFilas().pop(); }
  const enCuadricula = sel.lista.classList.contains('sel__lista--cuadricula');
  if (tecla === 'ArrowLeft') return enCuadricula ? (filas[i - 1] || actual) : actual;
  if (tecla === 'ArrowRight') {
    if (!enCuadricula) return actual;
    if (i === filas.length - 1 && sel.dibujadas < sel.pendientes.length) { selMasFilas(); return selFilas()[i + 1] || actual; }
    return filas[i + 1] || actual;
  }
  const abajo = tecla === 'ArrowDown';
  const r = actual.getBoundingClientRect();
  let mejor = null, mejorDy = Infinity, mejorDx = Infinity;
  filas.forEach((f) => {
    const q = f.getBoundingClientRect();
    const dy = abajo ? q.top - r.top : r.top - q.top;
    if (dy < 4) return;                                   // en la misma fila, o del otro lado
    const dx = Math.abs((q.left + q.width / 2) - (r.left + r.width / 2));
    if (dy < mejorDy - 4 || (Math.abs(dy - mejorDy) <= 4 && dx < mejorDx)) { mejor = f; mejorDy = dy; mejorDx = dx; }
  });
  if (!mejor && abajo && sel.dibujadas < sel.pendientes.length) { selMasFilas(); return selVecino(actual, tecla); }
  return mejor || actual;
}

/* Escribir el principio de un nombre salta al primero que empieza así (las letras seguidas, con menos de un segundo entre una y otra). */
function selEscribir(letra) {
  clearTimeout(sel.tipeoPlazo);
  sel.tipeo += letra.toLowerCase();
  sel.tipeoPlazo = setTimeout(() => { sel.tipeo = ''; }, 900);
  const buscar = () => selFilas().find((b) => b.querySelector('.sel__nombre-fila').textContent.toLowerCase().startsWith(sel.tipeo));
  let f = buscar();
  while (!f && sel.dibujadas < sel.pendientes.length) { selMasFilas(); f = buscar(); }
  if (f) f.focus();
}

function selEnter(boton) {
  const p = sel.pedido;
  if (!p || sel.ocupado) return;
  if (boton.classList.contains('sel__fila--carpeta')) { boton.click(); return; }
  const ruta = boton.selRuta;
  if (p.modo === 'uno') selContestar(ruta);
  else if (p.modo === 'varios') {
    if (!sel.elegidos.includes(ruta)) { sel.elegidos.push(ruta); boton.setAttribute('aria-pressed', 'true'); selBotones(); }
    selContestar(sel.elegidos.slice());
  } else if (p.modo === 'guardar') { boton.click(); if (!sel.aceptar.disabled) selAceptar(); }
}

sel.dlg.addEventListener('keydown', (ev) => {
  ev.stopPropagation();
  const t = ev.target;
  if (ev.altKey && ev.key === 'ArrowUp') { ev.preventDefault(); selSubir(); return; }
  if (t instanceof HTMLInputElement || t instanceof HTMLTextAreaElement) return;       // el nombre y la ruta tienen lo suyo
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'a' && sel.pedido && sel.pedido.modo === 'varios') {
    ev.preventDefault();
    selMasHastaElFinal();
    selArchivos().forEach((b) => { if (!sel.elegidos.includes(b.selRuta)) sel.elegidos.push(b.selRuta); b.setAttribute('aria-pressed', 'true'); });
    selBotones();
    return;
  }
  if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
  if (ev.key === 'Backspace') { ev.preventDefault(); selSubir(); return; }
  const enFila = t instanceof Element && t.classList.contains('sel__fila') && sel.lista.contains(t);
  if (!enFila) return;
  if (SEL_FLECHAS.includes(ev.key)) { ev.preventDefault(); const f = selVecino(t, ev.key); if (f) f.focus(); return; }
  if (ev.key === 'Enter') { ev.preventDefault(); selEnter(t); return; }
  if (ev.key.length === 1 && !(ev.key === ' ' && !sel.tipeo)) { ev.preventDefault(); selEscribir(ev.key); }
});

/* Archivos soltados sobre el selector abierto (PC): se va a su carpeta y quedan marcados, en vez de abrirse en el editor que hay detrás.
   Sin argumentos útiles (null) solo dice si el selector está abierto. */
window.selSoltaron = function (rutas) {
  const p = sel.pedido;
  if (!sel.dlg.open || !p) return false;
  if (!Array.isArray(rutas) || !rutas.length || sel.ocupado) return true;
  const lista = rutas.filter((r) => typeof r === 'string' && r);
  if (!lista.length) return true;
  const primera = lista[0];
  let carpeta = primera.replace(/[\\/][^\\/]*$/, '');
  if (/^[A-Za-z]:$/.test(carpeta)) carpeta += '\\';
  else if (!carpeta) carpeta = '/';
  (async () => {
    if (p.modo === 'carpeta') { if (!(await selIr(primera))) await selIr(carpeta); return; }
    if (p.modo === 'varios') lista.forEach((r) => { if (!sel.elegidos.includes(r)) sel.elegidos.push(r); });
    else if (p.modo === 'uno') sel.marcado = primera;
    if (!(await selIr(carpeta))) return;
    if (p.modo === 'guardar') { sel.nombre.value = primera.split(/[\\/]/).pop(); sel.reemplazar = false; selBotones(); }
    const b = selArchivos().find((x) => x.selRuta === primera);
    if (b) b.scrollIntoView({ block: 'nearest' });
  })();
  return true;
};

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
