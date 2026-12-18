/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — proyectos
   Guardar (Ctrl+S) y "Guardar como…", abrir un proyecto .moviola, la lista de abiertos hace poco y la recuperacion del
   trabajo que quedo sin guardar, en la pantalla de inicio; y el aviso "hay cambios sin guardar" antes de abrir otra cosa
   desde un boton o arrastrando un archivo. El motor lleva la cuenta de los cambios (S.proy.sin_guardar).
   Se carga despues de subtitulos.js y usa su estado (S, llamar, avisar, abrir, nombreDe...).
   ============================================================ */
'use strict';

const pr = {
  guardar:    $('btn-guardar'),
  guardarComo: $('btn-guardar-como'),
  marca:      $('marca-proyecto'),
  abrirVideo: $('btn-abrir'),
  abrirBarra: $('btn-abrir-barra'),
  abrirProyecto: $('btn-abrir-proyecto'),
  crearProyecto: $('btn-crear-proyecto'),
  recientes:  $('recientes'),
  lista:      $('recientes-lista'),
  recuperar:  $('recuperar'),
  recuperarTexto: $('recuperar-texto'),
  btnRecuperar: $('btn-recuperar'),
  btnDescartarRecup: $('btn-descartar-recup'),
  dlg:        $('dlg-confirmar'),
  confTexto:  $('conf-texto'),
  confCancelar: $('conf-cancelar'),
  confDescartar: $('conf-descartar'),
  confGuardar: $('conf-guardar'),
  ocupado:    false,
};

/* ---------- la marca del encabezado ---------- */
function pintarMarcaProyecto() {
  const p = S.proy;
  pr.guardar.hidden = !p;
  pr.guardarComo.hidden = !p;
  if (!p) { pr.marca.hidden = true; return; }
  pr.marca.hidden = false;
  const nombre = p.archivo_proyecto || 'Proyecto sin guardar';
  pr.marca.textContent = nombre + (p.sin_guardar && p.archivo_proyecto ? '  •' : '');
  pr.marca.title = p.ruta_proyecto || 'Todavía no se guardó: Guardar (Ctrl+S) te pregunta dónde.';
  pr.marca.classList.toggle('marca-proyecto--sin', !!p.sin_guardar);
  pr.guardar.textContent = p.sin_guardar ? 'Guardar •' : 'Guardar';
}

/* ---------- guardar ---------- */
async function guardarProyecto(como) {
  if (!S.proy || pr.ocupado) return false;
  pr.ocupado = true;
  let r;
  try { r = await llamar(como ? 'guardar_proyecto_como' : 'guardar_proyecto'); }
  catch (e) { r = { error: 'No pude guardar: ' + mensajeDe(e) }; }
  pr.ocupado = false;
  if (!r || r.cancelado) return false;
  if (r.error) { avisar(r.error); return false; }
  if (r.proyecto && S.proy) {
    S.proy.archivo_proyecto = r.proyecto.archivo_proyecto;
    S.proy.ruta_proyecto = r.proyecto.ruta_proyecto;
    S.proy.sin_guardar = false;
  }
  pintarMarcaProyecto();
  avisar('Proyecto guardado: ' + r.nombre, 'info');
  return true;
}

/* ---------- cambios sin guardar ---------- */
function preguntarCambios(texto) {
  return new Promise((resolver) => {
    pr.confTexto.textContent = texto || 'Si seguís, se pierden las ediciones que hiciste en este proyecto.';
    let listo = false;
    const fin = (v) => {
      if (listo) return;
      listo = true;
      pr.confCancelar.removeEventListener('click', alCancelar);
      pr.confDescartar.removeEventListener('click', alDescartar);
      pr.confGuardar.removeEventListener('click', alGuardar);
      pr.dlg.removeEventListener('cancel', alCancelar);
      if (pr.dlg.open) pr.dlg.close();
      resolver(v);
    };
    const alCancelar = (e) => { if (e && e.preventDefault) e.preventDefault(); fin('cancelar'); };
    const alDescartar = () => fin('descartar');
    const alGuardar = async () => {
      pr.confGuardar.disabled = true;
      const bien = await guardarProyecto(false);
      pr.confGuardar.disabled = false;
      if (bien) fin('guardar');
    };
    pr.confCancelar.addEventListener('click', alCancelar);
    pr.confDescartar.addEventListener('click', alDescartar);
    pr.confGuardar.addEventListener('click', alGuardar);
    pr.dlg.addEventListener('cancel', alCancelar);
    pr.dlg.showModal();
    pr.confGuardar.focus();
  });
}

/** Si hay cambios sin guardar, pregunta antes de seguir. true = se puede seguir. */
async function puedeSeguir() {
  if (!S.proy || !S.proy.sin_guardar) return true;
  if (S.reproduciendo) { try { await pausar(); } catch (e) { /* sigue */ } }
  const r = await preguntarCambios();
  return r !== 'cancelar';
}

/** Abrir algo desde la interfaz (botones, recientes, arrastrar): pregunta por los cambios y despues abre. */
async function pedirAbrir(ruta) {
  let suelta = false;
  try { suelta = (await llamar('es_foto_suelta', [ruta])).foto === true; } catch (e) { /* ante la duda, se pregunta */ }
  if (!suelta && !(await puedeSeguir())) return;          // una foto sola va a Fotos: el video no se toca
  await abrir(ruta);
}

async function elegirProyectoYAbrir() {
  if (!(await puedeSeguir())) return;
  let r;
  try { r = await llamar('elegir_proyecto'); } catch (e) { r = { error: 'No pude abrir el selector de archivos.' }; }
  if (!r || r.cancelado) return;
  if (r.error) { avisar(r.error); return; }
  await abrir(r.ruta);
}

// Los botones de abrir un video preguntan antes: se engancha ANTES que los de app.js (fase de captura)
/** «Crear un proyecto»: se eligen videos, fotos y audios. Los videos y las fotos van en la línea de tiempo uno detrás de otro, en el orden
 *  elegido; los audios, también seguidos, en una pista de audio. Si solo hay audios, es un proyecto de audio. Al final se ofrece guardarlo. */
async function crearProyecto() {
  if (!(await puedeSeguir())) return;
  let r;
  try { r = await llamar('elegir_medios'); } catch (e) { r = { error: 'No pude abrir el selector de archivos.' }; }
  if (!r || r.cancelado) return;
  if (r.error) { avisar(r.error); return; }
  let rutas = r.rutas || [];
  let dejadasAfuera = false;
  if (!rutas.length) return;
  let tipos = r.tipos || [];
  // Las HEIC y RAW solo se abren en el modo Fotos. Si es lo único que se eligió, se abre la primera; si no, se dejan afuera y se
  // dice (antes, con una de primera, se abría esa en Fotos y el resto se descartaba sin avisar).
  if (tipos.some((t) => t !== 'solo_fotos') && tipos.includes('solo_fotos')) {
    const quedan = rutas.map((_, i) => i).filter((i) => tipos[i] !== 'solo_fotos');
    rutas = quedan.map((i) => rutas[i]);
    tipos = quedan.map((i) => tipos[i]);
    dejadasAfuera = true;
  }
  const vistas = rutas.filter((_, i) => tipos[i] !== 'audio');
  let audios = rutas.filter((_, i) => tipos[i] === 'audio');
  let cursor = 0;                                     // dónde empieza el próximo audio
  if (vistas.length && tipos[rutas.indexOf(vistas[0])] === 'foto') {
    limpiarAvisos();
    const d = await proyectoConFotos(vistas);
    if (!d) return;                                   // se detuvo: lo que estaba abierto queda como estaba
    if (d.error) { avisar(d.error); return; }
    aplicarVideo(d.ruta, d);
    if (d.aviso) avisar(d.aviso, 'ojo');
  } else if (vistas.length) {
    // Si el primero no se puede abrir, lo que estaba abierto sigue ahí (abrir() no lo suelta): sin este corte, el resto de
    // los archivos se sumaba al proyecto anterior y se ofrecía guardarlo como si fuera el nuevo.
    if (!(await abrir(vistas[0]))) return;
    // con fotos entre lo que se suma, cada una tarda: se muestra por cuál va y se puede detener
    let detenido = false;
    const conAvance = vistas.slice(1).some((ruta) => tipos[rutas.indexOf(ruta)] === 'foto');
    for (const [i, ruta] of vistas.slice(1).entries()) {
      if (conAvance) {
        if (i === 0) { mostrarAvance(''); fo.detener = () => { detenido = true; fo.cancelar.disabled = true; }; }
        if (detenido) break;
        fo.barra.style.width = Math.round(i / (vistas.length - 1) * 100) + '%';              // lo ya sumado, sobre lo que hay que sumar
        fo.progresoTexto.textContent = 'Preparando… ' + (i + 1) + ' de ' + (vistas.length - 1);
      }
      let m;
      try { m = await llamar('agregar_medio', [ruta]); } catch (e) { m = { error: 'No pude agregar ese archivo.' }; }
      if (m && m.proyecto) aplicarProyecto(m.proyecto);
      if (!m || m.error) { avisar((m && m.error) || 'No pude agregar ese archivo.', 'ojo'); continue; }
      if (m.repetido) continue;
      await operar('insertar_fuente', [m.fuente]);
    }
    if (conAvance) { fo.barra.style.width = '100%'; cerrarAvance(); }
    if (detenido) { avisar('Se detuvo: el proyecto quedó con lo que se llegó a sumar.', 'ojo'); return; }
  } else {
    if (!(await abrir(audios[0]))) return;
    cursor = S.proy.duracion;
    audios = audios.slice(1);
  }
  if (!S.proy) return;
  for (const ruta of audios) {
    let m;
    try { m = await llamar('agregar_audio', [ruta, cursor]); } catch (e) { m = { error: 'No pude poner el audio.' }; }
    if (m && m.proyecto) aplicarProyecto(m.proyecto);
    if (!m || m.error) { avisar((m && m.error) || 'No pude poner el audio.', 'ojo'); continue; }
    cursor += m.proyecto.fuentes[m.fuente].duracion;
  }
  if (dejadasAfuera) avisar('Las fotos HEIC y RAW se abren en el modo Fotos; al video se suman en JPG o PNG.', 'ojo');
  avisar('Proyecto creado. Guardalo para no perder el trabajo.', 'info');
  await guardarProyecto(true);
}

/* ---------- pantalla de inicio: recientes y recuperacion ---------- */
/* La miniatura de un reciente: se pide de a una, para no frenar la pantalla de inicio; si no hay, queda el cuadro liso. */
const colaMinis = [];
let pidiendoMini = false;
function miniaturaReciente(caja, x) {
  colaMinis.push({ caja, ruta: x.ruta });
  if (!pidiendoMini) siguienteMini();
}
async function siguienteMini() {
  const p = colaMinis.shift();
  if (!p) { pidiendoMini = false; return; }
  pidiendoMini = true;
  try {
    const r = await llamar('reciente_miniatura', [p.ruta]);
    if (r && r.imagen && p.caja.isConnected) {
      const img = document.createElement('img');
      img.alt = '';
      img.src = r.imagen;
      p.caja.appendChild(img);
    } else if (r && r.falta && p.caja.isConnected) {
      /* el archivo (o el video de un proyecto) ya no está: se ve en la lista, y se puede sacar con la ✕ */
      p.caja.classList.add('reciente__mini--falta');
      p.caja.textContent = '?';
      p.caja.title = t('Falta el archivo');
    }
  } catch (e) { /* sin miniatura: queda el cuadro liso */ }
  siguienteMini();
}

async function cargarRecientes() {
  colaMinis.length = 0;
  let r;
  try { r = await llamar('recientes'); } catch (e) { return; }
  if (!r) return;
  const lista = r.recientes || [];
  pr.lista.textContent = '';
  pr.recientes.hidden = !lista.length;
  lista.forEach((x) => {
    const li = document.createElement('li');
    li.className = 'reciente';
    const abrirBtn = document.createElement('button');
    abrirBtn.type = 'button';
    abrirBtn.className = 'reciente__abrir';
    abrirBtn.dataset.ruta = x.ruta;
    const mini = document.createElement('span');
    mini.className = 'reciente__mini';
    mini.setAttribute('aria-hidden', 'true');
    miniaturaReciente(mini, x);
    const nombre = document.createElement('span');
    nombre.className = 'reciente__nombre';
    const tipo = document.createElement('span');
    tipo.className = 'reciente__tipo';
    tipo.textContent = x.tipo === 'proyecto' ? 'Proyecto' : x.tipo === 'audio' ? 'Audio' : 'Video';
    nombre.appendChild(tipo);
    const nombreTexto = document.createElement('span');
    nombreTexto.textContent = x.nombre;
    nombreTexto.dataset.sinTraducir = '';                  // el nombre de un archivo no se traduce (ver i18n.js)
    nombre.appendChild(nombreTexto);
    const carpeta = document.createElement('span');
    carpeta.className = 'reciente__carpeta';
    const amable = typeof rutaAmable === 'function' ? rutaAmable(x.carpeta) : x.carpeta;       // en el teléfono: «Cámara», no /storage/emulated/0/DCIM/Camera
    carpeta.textContent = amable;
    if (amable === x.carpeta) carpeta.dataset.sinTraducir = '';
    carpeta.title = x.ruta;
    abrirBtn.appendChild(mini);
    abrirBtn.appendChild(nombre);
    abrirBtn.appendChild(carpeta);
    abrirBtn.addEventListener('click', () => pedirAbrir(x.ruta));
    const olvidar = document.createElement('button');
    olvidar.type = 'button';
    olvidar.className = 'reciente__olvidar';
    olvidar.textContent = '✕';
    olvidar.title = 'Sacar de la lista (no borra el archivo)';
    olvidar.setAttribute('aria-label', 'Sacar ' + x.nombre + ' de la lista');
    olvidar.addEventListener('click', async () => { await llamar('olvidar_reciente', [x.ruta]); cargarRecientes(); });
    li.appendChild(abrirBtn);
    li.appendChild(olvidar);
    pr.lista.appendChild(li);
  });
  const rec = r.recuperacion;
  pr.recuperar.hidden = !rec;
  if (rec) pr.recuperarTexto.textContent = 'Quedó trabajo sin guardar de «' + rec.nombre + '» (' + rec.fecha + ').';
}

async function recuperarTrabajo() {
  if (!(await puedeSeguir())) return;          // con la pantalla de inicio delante puede haber un proyecto abierto
  limpiarAvisos();
  mostrarCargando('Recuperando el trabajo…');
  let d;
  try { d = await llamar('abrir_recuperacion'); }
  catch (e) { d = { error: 'No pude recuperar el trabajo: ' + mensajeDe(e) }; }
  finally { ocultarCargando(); }
  if (!d || d.error) { avisar((d && d.error) || 'No pude recuperar el trabajo.'); return; }
  if (d.solo_audio) aplicarAudio(d.ruta, d); else aplicarVideo(d.ruta, d);
}

/* ---------- conexiones ---------- */
pr.guardar.addEventListener('click', () => { guardarProyecto(false); pr.guardar.blur(); });
pr.guardarComo.addEventListener('click', () => { guardarProyecto(true); pr.guardarComo.blur(); });
pr.abrirProyecto.addEventListener('click', () => { elegirProyectoYAbrir(); pr.abrirProyecto.blur(); });
pr.crearProyecto.addEventListener('click', () => { crearProyecto(); pr.crearProyecto.blur(); });
pr.btnRecuperar.addEventListener('click', recuperarTrabajo);
pr.btnDescartarRecup.addEventListener('click', async () => { await llamar('descartar_recuperacion'); pr.recuperar.hidden = true; });

window.addEventListener('keydown', (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.code !== 'KeyS') return;
  e.preventDefault();
  if (document.querySelector('dialog[open]')) return;
  if (S.proy) guardarProyecto(e.shiftKey);
});

const _alActualizarProyectoPr = typeof window.alActualizarProyecto === 'function' ? window.alActualizarProyecto : null;
window.alActualizarProyecto = function () {
  if (_alActualizarProyectoPr) _alActualizarProyectoPr();
  pintarMarcaProyecto();
};
pintarMarcaProyecto();
cargarRecientes();

// Modo navegador: cerrar la pestaña (o recargarla) con cambios sin guardar pide confirmación. En la ventana nativa lo pregunta
// el motor al cerrar (app.py, al_cerrar), que también sabe si hay una exportación en curso.
window.addEventListener('beforeunload', (e) => {
  if (window.pywebview) return;
  if (S.proy && S.proy.sin_guardar) { e.preventDefault(); e.returnValue = ''; }
});

/* ---------- volver a la pantalla de inicio con un proyecto abierto ----------
   «Inicio» (barra de arriba) muestra la pantalla de inicio sin cerrar nada: el proyecto sigue abierto en el motor y se vuelve con
   «Volver al proyecto» o Esc. Lo que se abra desde ahí pregunta por los cambios sin guardar, como siempre. Mientras se ve el inicio,
   los atajos del editor no actúan sobre el proyecto escondido (salvo F1). */
const ini = {
  ir: $('btn-ir-inicio'),
  volver: $('btn-volver-proyecto'),
  fila: $('volver-proyecto'),
  activo: false,
  ocultos: [],
};

function pintarBotonInicio() {
  ini.ir.hidden = !S.proy || ini.activo;
  ini.fila.hidden = !S.proy || !ini.activo;
}

async function irAlInicio() {
  if (!S.proy || ini.activo) return;
  if (S.reproduciendo) { try { await pausar(); } catch (e) { /* sigue */ } }
  ini.ocultos = [el.visor, el.transporte, el.zonaTiempo, $('props'), $('panel-texto')].filter((x) => x && !x.hidden);
  ini.ocultos.forEach((x) => { x.hidden = true; });
  el.bienvenida.hidden = false;
  ini.activo = true;
  pintarBotonInicio();
  cargarRecientes();
  ini.volver.focus();
}

function volverAlProyecto() {
  if (!ini.activo) return;
  ini.ocultos.forEach((x) => { x.hidden = false; });
  ini.ocultos = [];
  el.bienvenida.hidden = true;
  ini.activo = false;
  pintarBotonInicio();
  ini.ir.focus();
}

/** Se abrió otra cosa (desde el inicio o con «Abrir…»): la mesa ya la mostró app.js; acá solo se olvida el estado del inicio. */
function salirDelInicio() {
  ini.activo = false;
  ini.ocultos = [];
  pintarBotonInicio();
}

ini.ir.addEventListener('click', irAlInicio);
ini.volver.addEventListener('click', volverAlProyecto);
window.addEventListener('keydown', (e) => {
  if (!ini.activo) return;
  if (e.key === 'F1') return;
  const foco = e.target;
  if (foco && (foco.tagName === 'INPUT' || foco.tagName === 'TEXTAREA' || foco.tagName === 'SELECT' || foco.isContentEditable)) return;
  if (document.querySelector('dialog[open]')) return;          // un diálogo abierto (presets, YouTube…) maneja sus teclas
  e.stopImmediatePropagation();
  if (e.key === 'Escape') { e.preventDefault(); volverAlProyecto(); }
}, true);

const _alActualizarProyectoInicio = typeof window.alActualizarProyecto === 'function' ? window.alActualizarProyecto : null;
window.alActualizarProyecto = function () {
  if (_alActualizarProyectoInicio) _alActualizarProyectoInicio();
  if (ini.activo && el.bienvenida.hidden) {
    salirDelInicio();                                       // se abrió otra cosa: app.js ya mostró la mesa
  } else if (ini.activo) {
    // llegó una actualización con el inicio delante (terminó un trabajo): lo que mostró alActualizarProyecto se vuelve a esconder
    [$('props'), $('panel-texto')].forEach((x) => {
      if (x && !x.hidden) { x.hidden = true; if (!ini.ocultos.includes(x)) ini.ocultos.push(x); }
    });
  }
  pintarBotonInicio();
};
// La página pide el proyecto apenas arranca (app.js) y la respuesta puede llegar antes de que se cargue este archivo.
pintarBotonInicio();

