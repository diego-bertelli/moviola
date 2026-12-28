// Aerografo (nombre provisorio) · SPDX-License-Identifier: GPL-3.0-or-later
'use strict';

const BASE = location.pathname.replace(/[^/]*$/, '');
const $ = (s, r = document) => r.querySelector(s);
const DENTRO = new URLSearchParams(location.search).get('dentro') === '1';
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const clonar = o => JSON.parse(JSON.stringify(o));

// ------------------------------------------------------------------------------------------------ ajustes
const AJUSTES = {
  luz: [
    { k: 'exposicion', n: 'Exposición', min: -3, max: 3, paso: 0.01, f: v => (v > 0 ? '+' : '') + decimales(v, 2) + ' EV' },
    { k: 'contraste', n: 'Contraste', min: -1, max: 1, paso: 0.01 },
    { k: 'luces', n: 'Luces', min: -1, max: 1, paso: 0.01 },
    { k: 'sombras', n: 'Sombras', min: -1, max: 1, paso: 0.01 },
  ],
  color: [
    { k: 'temperatura', n: 'Temperatura', min: -1, max: 1, paso: 0.01 },
    { k: 'tinte', n: 'Tinte', min: -1, max: 1, paso: 0.01 },
    { k: 'saturacion', n: 'Saturación', min: -1, max: 1, paso: 0.01 },
    { k: 'vibracion', n: 'Vibración', min: -1, max: 1, paso: 0.01 },
  ],
  detalle: [
    { k: 'nitidez', n: 'Nitidez', min: 0, max: 1, paso: 0.01 },
    { k: 'vineta', n: 'Viñeta', min: -1, max: 1, paso: 0.01 },
  ],
};
// Como en el resto de Moviola: coma decimal, salvo en los idiomas que escriben punto (los mismos que en web/i18n.js)
function decimales(v, n) {
  const s = v.toFixed(n);
  return ['en', 'zh-CN', 'ja'].includes(window.idiomaActual) ? s : s.replace('.', ',');
}
const pct = v => (v > 0 ? '+' : '') + Math.round(v * 100);

let P = null;        // lo que el servidor sabe de la foto abierta
let est = null;      // el estado que se está editando (puede ir por delante del servidor mientras se arrastra)
let pestana = 'luz';
let rc = null;       // marco de recorte en fracciones de la imagen entera
let verOriginal = false;

// ------------------------------------------------------------------------------------------------ red
async function api(op, cuerpo = {}) {
  const r = await fetch(BASE + 'api/' + op, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) });
  const d = await r.json();
  if (!d.ok) throw new Error(d.error || 'Algo salió mal.');
  return d;
}
let cola = Promise.resolve();
function enCola(f) { const p = cola.then(f); cola = p.catch(() => {}); return p; }

// El traductor de Moviola (i18n.js) define window.t; muchas funciones de acá tienen una variable local `t`, que lo taparía.
const tr = (texto, ...datos) => {
  if (typeof window.t === 'function') return window.t(texto, ...datos);
  let i = 0;
  return texto.replace(/\{\}/g, () => (() => { const d = datos[i++]; return String(d == null ? '' : d); })());
};
function avisar(texto, error = false) {
  const a = $('#aviso');
  a.textContent = texto; a.className = 'aviso' + (error ? ' error' : ''); a.hidden = false;
  clearTimeout(avisar.t); avisar.t = setTimeout(() => { a.hidden = true; }, error ? 6000 : 2500);
}

// ------------------------------------------------------------------------------------------------ abrir
// La última carpeta de exportación es una sola para los dos modos: dentro de Moviola la recuerda su página (window.CarpetaExport).
function carpetaCompartida() {
  try { return window.parent !== window && window.parent.CarpetaExport ? window.parent.CarpetaExport.leer() : ''; } catch (_) { return ''; }
}
function guardarCarpetaCompartida(ruta) {
  try { if (window.parent !== window && window.parent.CarpetaExport) window.parent.CarpetaExport.poner(ruta.replace(/[\\/][^\\/]*$/, '')); } catch (_) { /* sin Moviola arriba */ }
}
// Elegir una carpeta: dentro de Moviola, con su selector (el del sistema, o el de la página en Android)
async function elegirCarpeta(inicial, para) {
  const arriba = DENTRO && window.parent !== window ? window.parent : null;
  if (arriba && arriba.llamar) {
    const r = await arriba.llamar('elegir_carpeta');
    if (r && r.error) throw new Error(r.error);
    return { ruta: r && r.ruta };
  }
  return api('elegir_carpeta', { inicial, para });
}
// «Usar en el video»: exporta la foto (PNG si tiene transparencia, JPG si no) a `carpeta` y devuelve la ruta. No toca la carpeta de exportación recordada.
async function exportarPara(carpeta) {
  if (!P) throw new Error(tr('No hay ninguna foto abierta.'));
  const d = await api('exportar', { carpeta, formato: P.alfa ? 'png' : 'jpg', calidad: 95, metadatos: false });
  return d.ruta;
}

// la ruta de una foto de esta computadora (la elige Moviola con su «Abrir…», o la suelta alguien en la ventana)
// Abrir otra foto reemplaza a la de ahora: si tiene cambios que no se exportaron, se pregunta antes.
async function puedeCambiarDeFoto() {
  if (!P) return true;
  let d;
  try { d = await api('estado'); } catch (_) { return true; }
  if (!d.proyecto || !d.proyecto.sin_exportar) return true;
  const dlg = $('#d-descartar');
  if (dlg.open) return false;
  return new Promise((resolver) => {
    dlg.returnValue = '';
    dlg.addEventListener('close', () => resolver(dlg.returnValue === 'abrir'), { once: true });
    dlg.showModal();
  });
}
async function abrirRuta(ruta) {
  if (!(await puedeCambiarDeFoto())) return;
  $('#cargando').hidden = false;
  try {
    const r = await fetch(BASE + 'api/abrir_ruta', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ruta }) });
    const d = await r.json();
    if (!d.ok) throw new Error(d.error);
    rc = null; elegirPestana('luz');
    ponerProyecto(d.proyecto);
  } catch (e) { avisar(e.message, true); }
  $('#cargando').hidden = true;
}
async function subir(archivo) {
  if (!archivo) return;
  if (archivo.size > 400 * 1024 * 1024) return avisar('La foto pesa más de 400 MB.', true);
  if (!(await puedeCambiarDeFoto())) return;
  $('#cargando').hidden = false;
  try {
    const r = await fetch(BASE + 'api/subir', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream', 'X-Nombre': encodeURIComponent(archivo.name) }, body: archivo });
    const d = await r.json();
    if (!d.ok) throw new Error(d.error);
    rc = null; elegirPestana('luz');
    ponerProyecto(d.proyecto);
  } catch (e) { avisar(e.message, true); }
  $('#cargando').hidden = true;
}

function ponerProyecto(info) {
  P = info; est = clonar(info.estado); editorClave = null;
  $('#vacio').hidden = true; $('#lienzo').hidden = false;
  refrescarControles(); pedirVista();
}

// ------------------------------------------------------------------------------------------------ vista previa
let ticket = 0, enVuelo = false, pendiente = false;
function urlVista() {
  const lado = Math.min(2000, Math.max(500, Math.ceil(Math.max($('#escenario').clientWidth, $('#escenario').clientHeight) * (window.devicePixelRatio || 1))));
  let u = BASE + 'vista?lado=' + lado + '&v=' + (P ? P.version : 0);
  if (verOriginal) return u + '&orig=1';
  u += '&s=' + encodeURIComponent(JSON.stringify(est));
  if (pestana === 'recortar') u += '&sinrec=1';
  if (pestana === 'borrar' || pestana === 'objeto') u += '&neutra=1';
  return u;
}
function pedirVista() {
  if (!P) return;
  if (enVuelo) { pendiente = true; return; }
  enVuelo = true; pendiente = false;
  const mio = ++ticket, img = new Image();
  const fin = () => { enVuelo = false; if (pendiente) pedirVista(); };
  let url = urlVista();
  const listo = () => {
    img.onload = () => {
      if (mio === ticket) { $('#foto').src = url; histograma(img); colocarMarco(); pintarTrazos(); pintarToques(); pedirCajas(); }
      if (url.startsWith('blob:') && urlBlob && urlBlob !== url) URL.revokeObjectURL(urlBlob);
      if (url.startsWith('blob:')) urlBlob = url;
      fin();
    };
    img.onerror = () => { avisar('No pude preparar la vista previa.', true); fin(); };
    img.src = url;
  };
  if (url.length < 6000) { listo(); return; }
  // con muchas capas la dirección se pasa del límite del servidor: se pide por POST
  const q = new URL(url, location.href).searchParams, cuerpo = { lado: +q.get('lado') };
  if (q.get('s')) cuerpo.s = JSON.parse(q.get('s'));
  for (const k of ['orig', 'sinrec', 'neutra']) if (q.get(k)) cuerpo[k] = q.get(k);
  fetch(BASE + 'api/vista', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) })
    .then(async r => { if (!r.ok) throw new Error(); return r.blob(); })
    .then(b => { url = URL.createObjectURL(b); listo(); })
    .catch(() => { avisar('No pude preparar la vista previa.', true); fin(); });
}
let urlBlob = null;

function histograma(img) {
  const c = document.createElement('canvas'), w = 200, h = Math.max(1, Math.round(200 * img.naturalHeight / img.naturalWidth));
  c.width = w; c.height = h;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(img, 0, 0, w, h);
  const d = g.getImageData(0, 0, w, h).data, R = new Float32Array(256), G = new Float32Array(256), B = new Float32Array(256);
  for (let i = 0; i < d.length; i += 4) { R[d[i]]++; G[d[i + 1]]++; B[d[i + 2]]++; }
  const H = $('#histo'), x = H.getContext('2d'), W = H.width, A = H.height;
  x.clearRect(0, 0, W, A);
  let tope = 1; for (const a of [R, G, B]) for (let i = 1; i < 255; i++) tope = Math.max(tope, a[i]);
  x.globalCompositeOperation = 'lighter';
  [[R, '#c8402a'], [G, '#3a9a46'], [B, '#3a6fd0']].forEach(([a, col]) => {
    x.fillStyle = col; x.beginPath(); x.moveTo(0, A);
    for (let i = 0; i < 256; i++) x.lineTo(i / 255 * W, A - Math.min(1, a[i] / tope) * (A - 4));
    x.lineTo(W, A); x.closePath(); x.fill();
  });
  x.globalCompositeOperation = 'source-over';
}

// ------------------------------------------------------------------------------------------------ controles
function armarSliders() {
  for (const [grupo, lista] of Object.entries(AJUSTES)) {
    const caja = $('.grupo[data-p="' + grupo + '"]');
    for (const a of lista) {
      const d = document.createElement('div'); d.className = 'ctl'; d.dataset.k = a.k;
      d.innerHTML = '<div class="ctl__cab"><span></span><span class="ctl__valor" title="Doble clic: volver a cero"></span></div><input type="range">';
      $('span', d).textContent = a.n;
      const r = $('input', d); r.min = a.min; r.max = a.max; r.step = a.paso; r.value = 0; r.setAttribute('aria-label', a.n);
      r.addEventListener('input', () => { est.aj[a.k] = +r.value; pintarSlider(a, d); pedirVista(); });
      r.addEventListener('change', () => cambiar({ aj: { [a.k]: +r.value } }));
      const reset = () => { r.value = 0; est.aj[a.k] = 0; pintarSlider(a, d); cambiar({ aj: { [a.k]: 0 } }); pedirVista(); };
      $('.ctl__valor', d).addEventListener('dblclick', reset); r.addEventListener('dblclick', reset);
      caja.append(d);
    }
    if (grupo === 'color') {
      const l = document.createElement('label'); l.className = 'casilla';
      l.innerHTML = '<input type="checkbox" id="bn"> Blanco y negro';
      $('input', l).addEventListener('change', e => { est.aj.blanco_negro = e.target.checked; cambiar({ aj: { blanco_negro: e.target.checked } }); pedirVista(); });
      caja.append(l);
    }
  }
}
function pintarSlider(a, d) {
  const v = est.aj[a.k], r = $('input', d);
  r.value = v;
  $('.ctl__valor', d).textContent = a.f ? a.f(v) : pct(v);
  d.classList.toggle('cambiado', v !== 0);
}
function estadoParaArriba() {
  return { hay: !!P, nombre: P ? P.nombre : '', cambios: !!(P && est && JSON.stringify(est) !== JSON.stringify(P.defecto)) };
}
function avisarArriba() {
  if (window.parent !== window) window.parent.postMessage({ tipo: 'fotos-estado', ...estadoParaArriba() }, location.origin);
}
function refrescarControles() {
  for (const lista of Object.values(AJUSTES)) for (const a of lista) pintarSlider(a, $('.ctl[data-k="' + a.k + '"]'));
  $('#bn').checked = est.aj.blanco_negro;
  const ang = $('.ctl[data-rango="angulo"]'); $('input', ang).value = est.geo.angulo;
  $('.ctl__valor', ang).textContent = decimales(+est.geo.angulo, 1) + '°'; ang.classList.toggle('cambiado', est.geo.angulo !== 0);
  $('#b-deshacer').disabled = !P.puede_deshacer; $('#b-rehacer').disabled = !P.puede_rehacer;
  $('#b-antes').disabled = $('#b-restablecer').disabled = $('#b-exportar').disabled = false;
  const hay = JSON.stringify(est) !== JSON.stringify(P.defecto);
  $('#b-restablecer').disabled = !hay;
  pintarFondo(); pintarBorrar(); pintarObjeto(); pintarCapas(); pintarRecortePreset();
  const r = est.geo.recorte;
  avisarArriba();
  $('#r-info').textContent = r ? 'Recorte aplicado. Podés ajustarlo o quitarlo.' : 'Arrastrá el marco para elegir qué conservar.';
}

async function cambiar(parcial) {
  return enCola(async () => {
    try {
      const d = await api('cambiar', parcial);
      P = d.proyecto; refrescarControles();
    } catch (e) { avisar(e.message, true); P && ponerProyecto(P); }
  });
}
async function simple(op) {
  return enCola(async () => {
    try { const d = await api(op); ponerProyecto(d.proyecto); } catch (e) { avisar(e.message, true); }
  });
}

// ------------------------------------------------------------------------------------------------ fondo
const AJ_FONDO = { cuanto: ['Desenfoque', 0, 1, v => Math.round(v * 100)], borde: ['Borde (achicar / agrandar)', -1, 1, pct], suavizado: ['Suavizado del borde', 0, 1, v => Math.round(v * 100)] };
function armarFondo() {
  for (const [k, [nombre, min, max, f]] of Object.entries(AJ_FONDO)) {
    const d = $('.ctl[data-f="' + k + '"]');
    d.innerHTML = '<div class="ctl__cab"><span></span><span class="ctl__valor" title="Doble clic: volver al valor inicial"></span></div><input type="range" step="0.01">';
    $('span', d).textContent = nombre;
    const r = $('input', d); r.min = min; r.max = max; r.setAttribute('aria-label', nombre);
    const poner = v => { est.fondo[k] = v; $('.ctl__valor', d).textContent = f(v); d.classList.toggle('cambiado', v !== P.defecto.fondo[k]); };
    r.addEventListener('input', () => { poner(+r.value); pedirVista(); });
    r.addEventListener('change', () => cambiar({ fondo: { [k]: +r.value } }));
    const reset = () => { r.value = P.defecto.fondo[k]; poner(P.defecto.fondo[k]); cambiar({ fondo: { [k]: P.defecto.fondo[k] } }); pedirVista(); };
    $('.ctl__valor', d).addEventListener('dblclick', reset); r.addEventListener('dblclick', reset);
    d._poner = v => { r.value = v; poner(v); };
  }
  $('#f-modo').onchange = () => {
    if ($('#f-modo').value === 'imagen' && est.fondo.img == null) { $('#f-archivo').click(); pintarFondo(); return; }   // primero hay que elegir la imagen
    est.fondo.modo = $('#f-modo').value; pintarFondo(); cambiar({ fondo: { modo: est.fondo.modo } }); pedirVista();
  };
  $('#f-imagen').onclick = () => $('#f-archivo').click();
  $('#f-archivo').onchange = async e => {
    const f = e.target.files[0]; e.target.value = '';
    if (!f || !est) { pintarFondo(); return; }
    if (f.size > 40 * 1024 * 1024) { avisar('Esa imagen pesa más de 40 MB.', true); pintarFondo(); return; }
    try {
      const r = await fetch(BASE + 'api/subir_capa', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: f });
      const d = await r.json();
      if (!d.ok) throw new Error(d.error);
      P.imagenes = d.proyecto.imagenes;
      est.fondo.modo = 'imagen'; est.fondo.img = d.id;
      await cambiar({ fondo: { modo: 'imagen', img: d.id } }); pintarFondo(); pedirVista();
    } catch (err) { avisar(err.message, true); pintarFondo(); }
  };
  $('#f-color').addEventListener('input', e => { est.fondo.color = e.target.value; pedirVista(); });
  $('#f-color').addEventListener('change', e => cambiar({ fondo: { color: e.target.value } }));
  $('#f-tipo').onchange = () => { pintarFondo.tocado = true; pintarFondo(); };
  $('#f-quitar').onclick = async () => {
    const b = $('#f-quitar'); b.disabled = true; b.textContent = 'Separando…'; $('#cargando').hidden = false;
    await enCola(async () => { try { const d = await api('quitar_fondo', { modelo: $('#f-tipo').value, recalcular: true }); ponerProyecto(d.proyecto); } catch (e) { avisar(e.message, true); } });
    $('#cargando').hidden = true; pintarFondo();
  };
}
/* «Bajar ahora» junto al aviso de que falta un modelo: Moviola (la página de arriba) sabe bajarlos; acá solo se le pide. Sin
   Moviola arriba (o en la computadora, donde no se bajan desde la app) no aparece nada. */
function ponerBajar(idFalta, clave, hay) {
  const p = $('#' + idFalta);
  let b = p.nextElementSibling;
  if (b && !b.classList.contains('bajar-ia')) b = null;
  let origen = null;
  try { origen = hay && window.parent !== window && typeof window.parent.moAcceso === 'function' ? window.parent.moAcceso(clave) : null; } catch (_) { origen = null; }
  if (!origen) { if (b) b.remove(); return; }
  if (!b) {
    b = document.createElement('button');
    b.type = 'button'; b.className = 'bajar-ia';
    b.addEventListener('click', () => { if (b._origen) b._origen.click(); });
    p.after(b);
  }
  b._origen = origen;
  const tr = window.parent && window.parent.t;                  // el texto sale traducido de Moviola: las dos listas de frases no se mezclan
  b.textContent = typeof tr === 'function' ? tr(origen.textContent) : origen.textContent;
}
/* Cuando Moviola termina de bajar un modelo, se vuelve a pedir lo que el servidor sabe de la foto. */
try {
  if (window.parent !== window) window.parent.document.addEventListener('moviola:modelo-listo', () => {
    api('estado').then((d) => { if (d.proyecto) ponerProyecto(d.proyecto); }).catch(() => {});
  });
} catch (_) { /* sin Moviola arriba */ }

function pintarFondo() {
  if (!P) return;
  const f = est.fondo, hay = P.tiene_mascara, tipo = $('#f-tipo');
  if (hay && !pintarFondo.tocado) tipo.value = P.mascara_modelo;
  const falta = P.falta_fondo[tipo.value];
  [...tipo.options].forEach(o => { o.disabled = !!P.falta_fondo[o.value]; });
  const mismo = hay && P.mascara_modelo === tipo.value && tipo.value !== 'objeto';
  $('#f-quitar').textContent = mismo ? 'Volver a calcular' : (hay ? 'Calcular con este modelo' : 'Quitar el fondo');
  $('#f-quitar').disabled = !!falta || tipo.value === 'objeto';
  $('#f-falta').hidden = !falta; $('#f-falta').textContent = falta || '';
  ponerBajar('f-falta', tipo.value === 'general' ? 'u2net' : 'fondo', !!falta && tipo.value !== 'objeto');
  $('#f-ctl').hidden = !hay;
  $('#f-modo').value = f.modo; $('#f-color').value = f.color;
  $('#f-color-caja').hidden = f.modo !== 'color';
  $('#f-imagen-caja').hidden = f.modo !== 'imagen';
  for (const k of Object.keys(AJ_FONDO)) {
    const d = $('.ctl[data-f="' + k + '"]'); d._poner(f[k]);
    d.hidden = (k === 'cuanto' && f.modo !== 'difuminar') || f.modo === 'ninguno';
  }
}

// ------------------------------------------------------------------------------------------------ borrar objetos
let trazos = [];     // cada uno: { r: radio en fracciones del ancho de la foto, p: [[x, y], ...] en fracciones }
let pintando = null;
function pintarTrazos() {
  const c = $('#pintura'), f = $('#foto');
  if (pestana !== 'borrar' || c.hidden || !f.clientWidth) return;
  const k = window.devicePixelRatio || 1;
  c.width = Math.round(f.clientWidth * k); c.height = Math.round(f.clientHeight * k);
  const g = c.getContext('2d');
  g.clearRect(0, 0, c.width, c.height);
  g.lineCap = g.lineJoin = 'round'; g.strokeStyle = g.fillStyle = 'rgba(255, 80, 60, 0.55)';
  for (const t of trazos) dibujarTrazo(g, t, c.width, c.height);
  const hay = trazos.length > 0;
  $('#b-trazo').disabled = $('#b-limpiar').disabled = !hay;
  $('#b-borrar').disabled = !hay || !!(P && P.falta_borrar);
}
function dibujarTrazo(g, t, W, H) {
  g.lineWidth = 2 * t.r * W;
  if (t.p.length === 1) { g.beginPath(); g.arc(t.p[0][0] * W, t.p[0][1] * H, t.r * W, 0, 7); g.fill(); return; }
  g.beginPath(); t.p.forEach(([x, y], i) => (i ? g.lineTo(x * W, y * H) : g.moveTo(x * W, y * H))); g.stroke();
}
function punto(e) {
  const r = $('#pintura').getBoundingClientRect();
  return [Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), Math.min(1, Math.max(0, (e.clientY - r.top) / r.height))];
}
function empezarTrazo(e) {
  if (pestana !== 'borrar') return;
  e.preventDefault(); { const p = $('#pintura'); if (p.setPointerCapture) p.setPointerCapture(e.pointerId); }
  pintando = { r: (+$('#b-pincel').value / 2) / $('#foto').clientWidth, p: [punto(e)] };
  trazos.push(pintando); pintarTrazos();
}
function seguirTrazo(e) {
  if (pestana !== 'borrar' || !pintando) return;
  const p = punto(e), u = pintando.p[pintando.p.length - 1];
  if (Math.hypot(p[0] - u[0], p[1] - u[1]) * $('#foto').clientWidth < 2) return;
  pintando.p.push(p); pintarTrazos();
}
function mascaraPNG() {
  const f = $('#foto'), W = f.naturalWidth, H = f.naturalHeight, c = document.createElement('canvas');
  c.width = W; c.height = H;
  const g = c.getContext('2d');
  g.fillStyle = '#000'; g.fillRect(0, 0, W, H);
  g.lineCap = g.lineJoin = 'round'; g.strokeStyle = g.fillStyle = '#fff';
  for (const t of trazos) dibujarTrazo(g, t, W, H);
  return c.toDataURL('image/png');
}
function armarBorrar() {
  const d = $('.ctl[data-b="pincel"]');
  d.innerHTML = '<div class="ctl__cab"><span>Tamaño del pincel</span><span class="ctl__valor">36</span></div><input type="range" id="b-pincel" min="6" max="160" step="1" value="36" aria-label="Tamaño del pincel">';
  $('#b-pincel').addEventListener('input', e => { $('.ctl__valor', d).textContent = e.target.value; });
  const c = $('#pintura');
  c.addEventListener('pointerdown', empezarTrazo); c.addEventListener('pointermove', seguirTrazo);
  c.addEventListener('pointerup', () => { pintando = null; }); c.addEventListener('pointercancel', () => { pintando = null; });
  $('#b-trazo').onclick = () => { trazos.pop(); pintarTrazos(); };
  $('#b-limpiar').onclick = () => { trazos = []; pintarTrazos(); };
  $('#b-borrar').onclick = async () => {
    if (!trazos.length) return;
    const b = $('#b-borrar'), cargando = $('#cargando'), texto = cargando.textContent;
    b.disabled = true; cargando.textContent = 'Rellenando…'; cargando.hidden = false;
    const mascara = mascaraPNG();
    await enCola(async () => {
      try { const r = await api('borrar', { mascara }); trazos = []; ponerProyecto(r.proyecto); avisar('Listo. Si no te gusta, Ctrl+Z.'); }
      catch (e) { avisar(e.message, true); }
    });
    cargando.hidden = true; cargando.textContent = texto; pintarTrazos();
  };
  addEventListener('resize', pintarTrazos);
}
function pintarBorrar() {
  if (!P) return;
  $('#b-falta').hidden = !P.falta_borrar; $('#b-falta').textContent = P.falta_borrar || '';
  ponerBajar('b-falta', 'lama', !!P.falta_borrar);
  pintarTrazos();
}

// ------------------------------------------------------------------------------------------------ elegir objetos
let acc = [];         // lo que hizo la persona, en orden: {t:'toque', x, y, pos} o {t:'trazo', r, mas, p:[[x, y], ...]}
let mascaraSel = null;   // la máscara que devolvió el servidor, como imagen
let herr = 'suma';    // suma | resta (toques) · pincel+ | pincel- (pincel de refinado)
let vivo = null;      // el trazo que se está haciendo
let vivaCaja = null;  // la caja que se está arrastrando: [x0, y0, x1, y1] en fracciones
const toquesDe = () => acc.filter(a => a.t === 'toque').map(a => [a.x, a.y, a.pos]);
const cajaDe = () => { const c = acc.filter(a => a.t === 'caja'); return c.length ? c[c.length - 1].c : null; };
const trazosDe = () => acc.filter(a => a.t === 'trazo').map(a => ({ r: a.r, mas: a.mas, p: a.p }));
function pintarToques() {
  const c = $('#pintura'), f = $('#foto');
  if (pestana !== 'objeto' || c.hidden || !f.clientWidth) return;
  const k = window.devicePixelRatio || 1;
  c.width = Math.round(f.clientWidth * k); c.height = Math.round(f.clientHeight * k);
  const g = c.getContext('2d');
  g.clearRect(0, 0, c.width, c.height);
  if (mascaraSel && acc.length) g.drawImage(mascaraSel, 0, 0, c.width, c.height);
  if (vivo) {      // el trazo en curso se ve mientras se arrastra
    g.lineCap = g.lineJoin = 'round'; g.strokeStyle = g.fillStyle = vivo.mas ? 'rgba(60, 200, 110, 0.6)' : 'rgba(230, 60, 50, 0.6)';
    dibujarTrazo(g, vivo, c.width, c.height);
  }
  const caja = vivaCaja || cajaDe();
  if (caja) {
    const [x0, y0, x1, y1] = [Math.min(caja[0], caja[2]), Math.min(caja[1], caja[3]), Math.max(caja[0], caja[2]), Math.max(caja[1], caja[3])];
    g.lineWidth = 2 * k; g.setLineDash([8 * k, 5 * k]); g.strokeStyle = '#fff';
    g.strokeRect(x0 * c.width, y0 * c.height, (x1 - x0) * c.width, (y1 - y0) * c.height); g.setLineDash([]);
  }
  for (const a of acc) {
    if (a.t !== 'toque') continue;
    g.beginPath(); g.arc(a.x * c.width, a.y * c.height, 7 * k, 0, 7);
    g.fillStyle = a.pos ? '#2faa55' : '#d23b2e'; g.fill(); g.lineWidth = 2 * k; g.strokeStyle = '#fff'; g.stroke();
  }
  const hay = acc.length > 0 && !!mascaraSel;
  $('#o-deshacer').disabled = $('#o-limpiar').disabled = !acc.length;
  $('#o-fondo').disabled = !hay; $('#o-borrar').disabled = !hay || !!(P && P.falta_borrar);
}
function pintarObjeto() {
  if (!P) return;
  $('#o-falta').hidden = !P.falta_objeto; $('#o-falta').textContent = P.falta_objeto || '';
  ponerBajar('o-falta', 'objetos', !!P.falta_objeto);
  pintarToques();
}
async function calcularToques() {
  if (!acc.length) { mascaraSel = null; pintarToques(); return; }
  const cargando = $('#cargando'), texto = cargando.textContent;
  cargando.textContent = 'Mirando la foto…'; cargando.hidden = false;
  const pedido = { toques: toquesDe(), trazos: trazosDe(), caja: cajaDe() }, n = acc.length;
  await enCola(async () => {
    try {
      const r = await api('seleccionar', pedido);
      const img = new Image();
      await new Promise((ok, mal) => { img.onload = ok; img.onerror = mal; img.src = r.mascara; });
      mascaraSel = img; P = r.proyecto;
    } catch (e) { avisar(e.message || 'No pude elegir ese objeto.', true); if (acc.length === n) acc.pop(); }
  });
  cargando.hidden = true; cargando.textContent = texto; pintarToques();
}
function limpiarObjeto() { acc = []; mascaraSel = null; vivo = null; vivaCaja = null; pintarToques(); }
function armarObjeto() {
  const botones = { caja: '#o-caja', suma: '#o-suma', resta: '#o-resta', 'pincel+': '#o-pmas', 'pincel-': '#o-pmenos' };
  const modo = h => {
    herr = h;
    for (const [k, id] of Object.entries(botones)) { $(id).classList.toggle('activa', k === h); $(id).setAttribute('aria-pressed', String(k === h)); }
    $('#o-pincel-caja').hidden = !h.startsWith('pincel');
  };
  for (const [k, id] of Object.entries(botones)) $(id).onclick = () => modo(k);
  const d = $('.ctl[data-o="pincel"]');
  d.innerHTML = '<div class="ctl__cab"><span>Tamaño del pincel</span><span class="ctl__valor">24</span></div><input type="range" id="o-pincel" min="4" max="120" step="1" value="24" aria-label="Tamaño del pincel de refinado">';
  $('#o-pincel').addEventListener('input', e => { $('.ctl__valor', d).textContent = e.target.value; });
  const c = $('#pintura');
  c.addEventListener('pointerdown', e => {
    if (pestana !== 'objeto' || (P.falta_objeto && !herr.startsWith('pincel'))) return;
    e.preventDefault();
    if (acc.length >= 120) return avisar('Son muchos pasos: empezá de nuevo.', true);
    if (herr === 'caja') {
      if (c.setPointerCapture) c.setPointerCapture(e.pointerId);
      const q = punto(e); vivaCaja = [q[0], q[1], q[0], q[1]]; pintarToques();
      return;
    }
    if (herr.startsWith('pincel')) {
      if (c.setPointerCapture) c.setPointerCapture(e.pointerId);
      vivo = { t: 'trazo', r: (+$('#o-pincel').value / 2) / $('#foto').clientWidth, mas: herr === 'pincel+', p: [punto(e)] };
      pintarToques();
      return;
    }
    if (acc.filter(a => a.t === 'toque').length >= 24) return avisar('Son muchos toques: empezá de nuevo.', true);
    const [x, y] = punto(e);
    acc.push({ t: 'toque', x, y, pos: !(herr === 'resta' || e.shiftKey) });
    calcularToques();
  });
  c.addEventListener('pointermove', e => {
    if (vivaCaja) { const q = punto(e); vivaCaja[2] = q[0]; vivaCaja[3] = q[1]; pintarToques(); return; }
    if (!vivo) return;
    const q = punto(e), u = vivo.p[vivo.p.length - 1];
    if (Math.hypot(q[0] - u[0], q[1] - u[1]) * $('#foto').clientWidth < 2 || vivo.p.length >= 3000) return;
    vivo.p.push(q); pintarToques();
  });
  const soltar = () => {
    if (vivaCaja) {
      const [a, b, c2, d2] = vivaCaja; vivaCaja = null;
      const r = [Math.min(a, c2), Math.min(b, d2), Math.max(a, c2), Math.max(b, d2)];
      if (r[2] - r[0] >= 0.01 && r[3] - r[1] >= 0.01) { acc.push({ t: 'caja', c: r }); calcularToques(); } else pintarToques();
      return;
    }
    if (!vivo) return; const t = vivo; vivo = null; acc.push(t); calcularToques(); };
  c.addEventListener('pointerup', soltar); c.addEventListener('pointercancel', soltar);
  $('#o-deshacer').onclick = () => { acc.pop(); calcularToques(); };
  $('#o-limpiar').onclick = limpiarObjeto;
  const aplicar = (op, texto) => async () => {
    const cargando = $('#cargando'), t0 = cargando.textContent;
    cargando.textContent = texto; cargando.hidden = false;
    await enCola(async () => {
      try { const r = await api(op); limpiarObjeto(); ponerProyecto(r.proyecto); if (op === 'seleccion_fondo') elegirPestana('fondo'); else avisar('Listo. Si no te gusta, Ctrl+Z.'); }
      catch (e) { avisar(e.message, true); }
    });
    cargando.hidden = true; cargando.textContent = t0;
  };
  $('#o-fondo').onclick = aplicar('seleccion_fondo', 'Sacando el fondo…');
  $('#o-borrar').onclick = aplicar('seleccion_borrar', 'Rellenando…');
  addEventListener('resize', pintarToques);
}

// ------------------------------------------------------------------------------------------------ capas
let sel = null;            // id de la capa elegida
let cajasCapas = [];       // cajas [x0, y0, x1, y1] (fracciones de la foto) en el orden de est.capas
let editorClave = null, tPersistir = null, arrastre = null;
const NUEVA = {
  texto: { tipo: 'texto', texto: 'Texto', tam: 0.08, sombra: 0.4 },
  rect: { tipo: 'rect', ancho: 0.3, alto: 0.2 },
  elipse: { tipo: 'elipse', ancho: 0.3, alto: 0.2 },
};
const nombreCapa = c => c.tipo === 'texto' ? (c.texto.trim().split('\n')[0].slice(0, 22) || tr('(texto vacío)')) : c.tipo === 'rect' ? tr('Rectángulo') : c.tipo === 'imagen' ? tr('Imagen {}', c.img) : tr('Elipse');
const capaSel = () => est && est.capas.find(c => c.id === sel);

function persistirCapas(ya) {
  clearTimeout(tPersistir);
  const f = () => cambiar({ capas: clonar(est.capas) });
  if (ya) f(); else tPersistir = setTimeout(f, 400);
}
function cambioCapas(ya) { pedirVista(); persistirCapas(ya); pintarListaCapas(); }
function agregarCapa(tipo) {
  const id = est.capas.reduce((m, c) => Math.max(m, c.id || 0), 0) + 1;
  if (est.capas.length >= 50) return avisar('Ya hay 50 capas: es el máximo.', true);
  est.capas.push({ ...NUEVA[tipo], id, x: 0.5, y: 0.5 });
  sel = id; editorClave = null; cambioCapas(true); pintarEditorCapas();
}
function borrarCapa() {
  if (!capaSel()) return;
  est.capas = est.capas.filter(c => c.id !== sel); sel = null; editorClave = null; cajasCapas = [];
  cambioCapas(true); pintarEditorCapas();
}
function mover(id, delta) {
  const i = est.capas.findIndex(c => c.id === id), j = i + delta;
  if (i < 0 || j < 0 || j >= est.capas.length) return;
  [est.capas[i], est.capas[j]] = [est.capas[j], est.capas[i]];
  cambioCapas(true);
}
function duplicarCapa() {
  const c = capaSel(); if (!c || est.capas.length >= 50) return;
  const id = est.capas.reduce((m, k) => Math.max(m, k.id || 0), 0) + 1;
  est.capas.push({ ...clonar(c), id, x: Math.min(1, c.x + 0.03), y: Math.min(1, c.y + 0.03) });
  sel = id; editorClave = null; cambioCapas(true); pintarEditorCapas();
}
function pintarListaCapas() {
  const ul = $('#c-lista'); ul.innerHTML = '';
  if (!est) return;
  [...est.capas].reverse().forEach(c => {            // la de arriba, primero
    const li = document.createElement('li');
    li.className = (c.id === sel ? 'sel ' : '') + (c.visible === false ? 'oculta' : '');
    const b = (txt, tit, fn, off) => { const x = document.createElement('button'); x.className = 'mini'; x.textContent = txt; x.title = tit; x.disabled = !!off; x.onclick = fn; return x; };
    const n = document.createElement('button'); n.className = 'nombre'; n.textContent = (c.tipo === 'texto' ? 'T · ' : c.tipo === 'rect' ? '▭ · ' : c.tipo === 'imagen' ? '▣ · ' : '◯ · ') + nombreCapa(c);
    n.onclick = () => { sel = c.id; editorClave = null; pintarListaCapas(); pintarEditorCapas(); pintarSel(); };
    const i = est.capas.indexOf(c);
    li.append(n, b(c.visible === false ? '○' : '●', c.visible === false ? 'Mostrar' : 'Ocultar', () => { c.visible = c.visible === false; cambioCapas(true); }),
      b('↑', 'Subir (pasa por encima)', () => mover(c.id, 1), i === est.capas.length - 1), b('↓', 'Bajar', () => mover(c.id, -1), i === 0));
    ul.append(li);
  });
}
function campoRangoCapa(c, k, etiqueta, min, max, paso, fmt) {
  const d = document.createElement('div'); d.className = 'ctl';
  const v = c[k] == null ? 0 : c[k];
  d.innerHTML = '<div class="ctl__cab"><span></span><span class="ctl__valor"></span></div><input type="range">';
  $('span', d).textContent = etiqueta;
  const r = $('input', d); r.min = min; r.max = max; r.step = paso; r.value = v; r.setAttribute('aria-label', etiqueta);
  const val = $('.ctl__valor', d); val.textContent = fmt(+v);
  r.addEventListener('input', () => { c[k] = +r.value; val.textContent = fmt(c[k]); pedirVista(); persistirCapas(false); });
  r.addEventListener('change', () => persistirCapas(true));
  return d;
}
function campoColorCapa(c, k, etiqueta) {
  const l = document.createElement('label'); l.className = 'campo'; l.append(etiqueta);
  const i = document.createElement('input'); i.type = 'color'; i.value = c[k] || ({ color_contorno: '#000000', color: c.tipo === 'texto' ? '#ffffff' : '#ff6a4a' })[k] || '#ffffff';
  i.addEventListener('input', () => { c[k] = i.value; pedirVista(); persistirCapas(false); });
  i.addEventListener('change', () => persistirCapas(true));
  l.append(i); return l;
}
function selectCapa(c, k, etiqueta, opciones) {
  const l = document.createElement('label'); l.className = 'campo'; l.append(etiqueta);
  const s = document.createElement('select');
  opciones.forEach(([v, t]) => { const o = document.createElement('option'); o.value = v; o.textContent = t; s.append(o); });
  s.value = c[k]; s.onchange = () => { c[k] = s.value; pedirVista(); persistirCapas(true); };
  l.append(s); return l;
}
function casillaCapa(c, k, etiqueta) {
  const l = document.createElement('label'); l.className = 'casilla';
  const i = document.createElement('input'); i.type = 'checkbox'; i.checked = !!c[k];
  i.onchange = () => { c[k] = i.checked; pedirVista(); persistirCapas(true); };
  l.append(i, etiqueta); return l;
}
const pctv = v => Math.round(v * 100);
function pintarEditorCapas() {
  const caja = $('#c-edit'), c = capaSel();
  const clave = c ? c.id + '|' + c.tipo : null;
  if (clave === editorClave) return;                 // no se rearma mientras se escribe
  editorClave = clave; caja.innerHTML = '';
  if (!c) { caja.innerHTML = '<p class="chico">Elegí una capa de la lista o tocala en la foto, o agregá una nueva.</p>'; return; }
  if (c.tipo === 'texto') {
    const l = document.createElement('label'); l.className = 'campo'; l.append('Texto');
    const t = document.createElement('textarea'); t.value = c.texto; t.maxLength = 600; t.spellcheck = false;
    t.addEventListener('input', () => { c.texto = t.value; pedirVista(); persistirCapas(false); pintarListaCapas(); });
    l.append(t); caja.append(l);
    const dos = document.createElement('div'); dos.className = 'dos';
    dos.append(selectCapa(c, 'fuente', 'Fuente', (P.fuentes || ['Arial']).map(f => [f, f])), selectCapa(c, 'alin', 'Alineación', [['izq', 'Izquierda'], ['centro', 'Centro'], ['der', 'Derecha']]));
    caja.append(dos, casillaCapa(c, 'negrita', 'Negrita'), casillaCapa(c, 'cursiva', 'Cursiva'),
      campoRangoCapa(c, 'tam', 'Tamaño', 0.01, 0.5, 0.005, v => pctv(v)), campoColorCapa(c, 'color', 'Color'),
      campoRangoCapa(c, 'contorno', 'Contorno', 0, 0.15, 0.005, v => pctv(v / 0.15)), campoColorCapa(c, 'color_contorno', 'Color del contorno'),
      campoRangoCapa(c, 'sombra', 'Sombra', 0, 1, 0.01, pctv));
  } else if (c.tipo === 'imagen') {
    caja.append(campoRangoCapa(c, 'ancho', 'Tamaño', 0.02, 1.5, 0.005, pctv));
  } else {
    caja.append(campoColorCapa(c, 'color', 'Relleno'),
      campoRangoCapa(c, 'ancho', 'Ancho', 0.02, 1.5, 0.005, pctv), campoRangoCapa(c, 'alto', 'Alto', 0.02, 1.5, 0.005, pctv),
      campoRangoCapa(c, 'borde', 'Borde', 0, 0.1, 0.002, v => pctv(v / 0.1)), campoColorCapa(c, 'color_borde', 'Color del borde'));
    if (c.tipo === 'rect') caja.append(campoRangoCapa(c, 'redondeo', 'Esquinas redondeadas', 0, 0.5, 0.01, v => pctv(v / 0.5)));
  }
  caja.append(campoRangoCapa(c, 'rotacion', 'Girar', -180, 180, 1, v => Math.round(v) + '°'), campoRangoCapa(c, 'opacidad', 'Opacidad', 0, 1, 0.01, pctv));
  const f = document.createElement('div'); f.className = 'fila-botones';
  const d = document.createElement('button'); d.textContent = 'Duplicar'; d.onclick = duplicarCapa;
  const x = document.createElement('button'); x.textContent = 'Borrar capa'; x.onclick = borrarCapa;
  f.append(d, x); caja.append(f);
}
async function pedirCajas() {
  if (pestana !== 'capas' || !est || !est.capas.length) { cajasCapas = []; return pintarSel(); }
  const mio = JSON.stringify(est.capas);
  try { const d = await api('cajas', { estado: est }); if (mio === JSON.stringify(est.capas)) cajasCapas = d.cajas; } catch (e) { cajasCapas = []; }
  pintarSel();
}
function pintarSel() {
  const caja = $('#capas-caja'), i = est ? est.capas.findIndex(c => c.id === sel) : -1;
  if (pestana !== 'capas' || i < 0 || !cajasCapas[i] || verOriginal) { caja.hidden = true; return; }
  const [x0, y0, x1, y1] = cajasCapas[i];
  Object.assign(caja.style, { left: x0 * 100 + '%', top: y0 * 100 + '%', width: (x1 - x0) * 100 + '%', height: (y1 - y0) * 100 + '%' });
  caja.hidden = false;
}
function puntoCapas(e) {
  const r = $('#capas-sel').getBoundingClientRect();
  return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height];
}
function armarCapas() {
  $('#c-imagen').onclick = () => $('#c-archivo').click();
  $('#c-archivo').onchange = async e => {
    const f = e.target.files[0]; e.target.value = '';
    if (!f || !est) return;
    if (f.size > 40 * 1024 * 1024) return avisar('Esa imagen pesa más de 40 MB.', true);
    if (est.capas.length >= 50) return avisar('Ya hay 50 capas: es el máximo.', true);
    try {
      const r = await fetch(BASE + 'api/subir_capa', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: f });
      const d = await r.json();
      if (!d.ok) throw new Error(d.error);
      P.imagenes = d.proyecto.imagenes;
      const id = est.capas.reduce((m, c) => Math.max(m, c.id || 0), 0) + 1;
      est.capas.push({ tipo: 'imagen', img: d.id, ancho: 0.3, id, x: 0.5, y: 0.5, rotacion: 0, opacidad: 1, visible: true });
      sel = id; editorClave = null; cambioCapas(true); pintarEditorCapas();
    } catch (err) { avisar(err.message, true); }
  };
  $('#c-texto').onclick = () => agregarCapa('texto'); $('#c-rect').onclick = () => agregarCapa('rect'); $('#c-elipse').onclick = () => agregarCapa('elipse');
  const s = $('#capas-sel');
  s.addEventListener('pointerdown', e => {
    e.preventDefault(); const [x, y] = puntoCapas(e);
    let i = -1;                                          // la de más arriba que contenga el punto (con 6 px de margen para tocar fino)
    const m = 6 / s.getBoundingClientRect().width;
    for (let k = est.capas.length - 1; k >= 0; k--) {
      const b = cajasCapas[k], c = est.capas[k];
      if (c.visible !== false && b && x >= b[0] - m && x <= b[2] + m && y >= b[1] - m && y <= b[3] + m) { i = k; break; }
    }
    if (i < 0) { sel = null; editorClave = null; pintarListaCapas(); pintarEditorCapas(); pintarSel(); return; }
    const c = est.capas[i]; sel = c.id; editorClave = null; pintarListaCapas(); pintarEditorCapas();
    if (s.setPointerCapture) s.setPointerCapture(e.pointerId);
    arrastre = { c, x, y, x0: c.x, y0: c.y, caja: cajasCapas[i].slice(), movio: false };
    s.classList.add('mover'); pintarSel();
  });
  s.addEventListener('pointermove', e => {
    if (!arrastre) return;
    const [x, y] = puntoCapas(e), dx = x - arrastre.x, dy = y - arrastre.y;
    arrastre.movio = arrastre.movio || Math.hypot(dx, dy) * s.getBoundingClientRect().width > 3;
    if (!arrastre.movio) return;
    arrastre.c.x = Math.round((arrastre.x0 + dx) * 10000) / 10000; arrastre.c.y = Math.round((arrastre.y0 + dy) * 10000) / 10000;
    const i = est.capas.indexOf(arrastre.c), b = arrastre.caja;
    cajasCapas[i] = [b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy];   // la caja acompaña al dedo sin esperar al servidor
    pintarSel(); pedirVista();
  });
  const soltar = () => { if (!arrastre) return; const m = arrastre.movio; arrastre = null; s.classList.remove('mover'); if (m) persistirCapas(true); };
  s.addEventListener('pointerup', soltar); s.addEventListener('pointercancel', soltar);
}
function pintarCapas() {
  if (!est) return;
  if (sel !== null && !est.capas.some(c => c.id === sel)) { sel = null; editorClave = null; }
  pintarListaCapas(); pintarEditorCapas(); pintarSel();
}

// ------------------------------------------------------------------------------------------------ pestañas
function elegirPestana(p) {
  pestana = p;
  $$('.pestanas button').forEach(b => b.classList.toggle('activa', b.dataset.p === p));
  $$('.grupo').forEach(g => { g.hidden = g.dataset.p !== p; });
  if (p === 'lote') pintarRecortePreset();
  if (p === 'resolucion') pintarResolucion();
  if (p === 'recortar' && est) rc = est.geo.recorte ? est.geo.recorte.slice() : [0, 0, 1, 1];
  $('#recorte').hidden = p !== 'recortar' || !est;
  $('#pintura').hidden = (p !== 'borrar' && p !== 'objeto') || !est;
  if (p !== 'objeto') limpiarObjeto(); else pintarToques();
  $('#capas-sel').hidden = p !== 'capas' || !est; pintarSel();
  if (p !== 'borrar') pintando = null;
  if (P) { pedirVista(); }
}

// ------------------------------------------------------------------------------------------------ presets y lote
async function cargarPresets(elegir) {
  try {
    const d = await api('presets'), s = $('#l-preset'); s.innerHTML = '';
    d.presets.forEach(n => { const o = document.createElement('option'); o.value = o.textContent = n; s.append(o); });
    if (elegir) s.value = elegir;
    $('#l-aplicar').disabled = $('#l-borrar').disabled = !d.presets.length;
  } catch (e) { avisar(e.message, true); }
}
function pintarRecortePreset() {
  const c = $('#l-con-recorte'), hay = !!(est && est.geo.recorte);
  c.disabled = !hay; if (!hay) c.checked = false;
  c.title = hay ? '' : 'Esta foto no está recortada';
}
let tLote = null;
function pintarLote(l) {
  $('#l-ir').disabled = l.activo; $('#l-parar').hidden = !l.activo;
  const b = $('#l-barra'); b.hidden = !l.activo && !l.total; b.max = l.total || 1; b.value = l.hechas;
  let texto = l.activo ? tr('Procesando {} de {}: {}', l.hechas + 1, l.total, l.actual)
    : l.total ? tr(l.cancelado ? 'Parado: {} de {} fotos en {}.' : 'Listo: {} de {} fotos en {}.', l.hechas - l.fallas.length, l.total, l.salida) : '';
  if (!l.activo && l.fallas.length) texto += ' ' + tr('No pude con: {}', l.fallas.map(f => f[0] + ' (' + tr(f[1]) + ')').join('; '));
  $('#l-info').textContent = texto;
}
async function vigilarLote() {
  clearTimeout(tLote);
  try { const d = await api('lote_estado'); pintarLote(d.lote); if (d.lote.activo) tLote = setTimeout(vigilarLote, 700); } catch (e) { /* sin servidor */ }
}
function armarLote() {
  cargarPresets();
  $('#l-guardar').onclick = async () => {
    try { const d = await api('preset_guardar', { nombre: $('#l-nombre').value, con_recorte: $('#l-con-recorte').checked && !$('#l-con-recorte').disabled }); $('#l-nombre').value = ''; await cargarPresets(d.nombre); avisar(tr('Preset «{}» guardado.', d.nombre)); }
    catch (e) { avisar(e.message, true); }
  };
  $('#l-aplicar').onclick = async () => {
    try { const d = await api('preset_aplicar', { nombre: $('#l-preset').value }); ponerProyecto(d.proyecto); avisar('Preset aplicado.'); } catch (e) { avisar(e.message, true); }
  };
  $('#l-borrar').onclick = async () => {
    const n = $('#l-preset').value; if (!n || !confirm(tr('¿Borrar el preset «{}»?', n))) return;
    try { await api('preset_borrar', { nombre: n }); await cargarPresets(); } catch (e) { avisar(e.message, true); }
  };
  $('#l-ir').onclick = async () => {
    const lado = $('#l-lado').value;
    try {
      const d = await api('lote_iniciar', { entrada: $('#l-entrada').value.trim(), salida: $('#l-salida').value.trim(), preset: $('#l-preset').value || null,
        formato: $('#l-formato').value, calidad: 92, lado_max: lado ? +lado : null,
        ampliar: (am => am === '1' ? null : { factor: parseInt(am, 10), modelo: am.endsWith('d') ? 'dibujo' : 'foto' })($('#l-ampliar').value) });
      pintarLote(d.lote); vigilarLote();
    } catch (e) { avisar(e.message, true); }
  };
  const elegir = (btn, campo, para) => { $(btn).onclick = async () => {
    const b = $(btn); b.disabled = true;
    try { const d = await elegirCarpeta($(campo).value.trim(), para); if (d.ruta) $(campo).value = d.ruta; }
    catch (e) { avisar(e.message, true); }
    b.disabled = false;
  }; };
  elegir('#l-elegir-e', '#l-entrada', 'entrada'); elegir('#l-elegir-s', '#l-salida', 'salida');
  $('#l-ampliar').onchange = () => { $('#l-amp-info').hidden = $('#l-ampliar').value === '1'; };
  $('#l-parar').onclick = () => api('lote_cancelar').then(vigilarLote).catch(e => avisar(e.message, true));
  vigilarLote();
}

// ------------------------------------------------------------------------------------------------ recorte
const PROP = { '1:1': 1, '4:5': 4 / 5, '3:2': 3 / 2, '16:9': 16 / 9, '9:16': 9 / 16, '2:3': 2 / 3 };
function razon() {
  const v = $('#proporcion').value;
  if (v === 'libre') return null;
  const f = $('#foto');
  return v === 'original' ? f.naturalWidth / f.naturalHeight : PROP[v];
}
function colocarMarco() {
  const m = $('#recorte');
  if (pestana !== 'recortar' || !rc) { m.hidden = true; return; }
  m.hidden = false;
  m.style.left = rc[0] * 100 + '%'; m.style.top = rc[1] * 100 + '%'; m.style.width = rc[2] * 100 + '%'; m.style.height = rc[3] * 100 + '%';
}
function ajustarProporcion() {
  const r = razon(), f = $('#foto'); if (!r || !f.naturalWidth) return;
  const k = r * f.naturalHeight / f.naturalWidth;   // ancho_f / alto_f que corresponde a esa proporción en píxeles
  let [x, y, w, h] = rc; const cx = x + w / 2, cy = y + h / 2;
  if (w / h > k) w = h * k; else h = w / k;
  if (w > 1) { w = 1; h = w / k; } if (h > 1) { h = 1; w = h * k; }
  x = Math.min(Math.max(0, cx - w / 2), 1 - w); y = Math.min(Math.max(0, cy - h / 2), 1 - h);
  rc = [x, y, w, h]; colocarMarco();
}
function arrastrarMarco(e) {
  const modo = e.target.dataset.m || 'mover', caja = $('#lienzo').getBoundingClientRect(), f = $('#foto');
  e.preventDefault(); if (e.currentTarget.setPointerCapture) e.currentTarget.setPointerCapture(e.pointerId);
  const ini = rc.slice(), px = e.clientX, py = e.clientY, r = razon();
  const k = r ? r * f.naturalHeight / f.naturalWidth : null, MIN = 0.03;
  const mover = ev => {
    const dx = (ev.clientX - px) / caja.width, dy = (ev.clientY - py) / caja.height;
    let [x, y, w, h] = ini;
    if (modo === 'mover') { x = Math.min(Math.max(0, x + dx), 1 - w); y = Math.min(Math.max(0, y + dy), 1 - h); }
    else {
      let x0 = x, y0 = y, x1 = x + w, y1 = y + h;
      if (modo.includes('w')) x0 = Math.min(Math.max(0, x0 + dx), x1 - MIN);
      if (modo.includes('e')) x1 = Math.max(Math.min(1, x1 + dx), x0 + MIN);
      if (modo.includes('n')) y0 = Math.min(Math.max(0, y0 + dy), y1 - MIN);
      if (modo.includes('s')) y1 = Math.max(Math.min(1, y1 + dy), y0 + MIN);
      w = x1 - x0; h = y1 - y0;
      if (k) {   // proporción fija: manda el lado que más se movió y el otro lo sigue
        const horizontal = modo.length === 2 || modo === 'e' || modo === 'w';
        if (horizontal) h = w / k; else w = h * k;
        if (modo.includes('w')) x0 = x1 - w; if (modo.includes('n')) y0 = y1 - h;
        if (modo === 'e' || modo === 'w') y0 = Math.min(Math.max(0, ini[1] + (ini[3] - h) / 2), 1 - h);
        if (modo === 'n' || modo === 's') x0 = Math.min(Math.max(0, ini[0] + (ini[2] - w) / 2), 1 - w);
        if (x0 < 0 || y0 < 0 || x0 + w > 1 || y0 + h > 1) return;   // no entra: se queda donde estaba
      }
      x = x0; y = y0;
    }
    rc = [x, y, w, h]; colocarMarco();
  };
  const soltar = () => { removeEventListener('pointermove', mover); removeEventListener('pointerup', soltar); infoMarco(); };
  addEventListener('pointermove', mover); addEventListener('pointerup', soltar);
}
function infoMarco() {
  const f = $('#foto'); if (!f.naturalWidth || !P) return;
  $('#r-info').textContent = tr('Marco: {}% × {}% de la foto.', Math.round(rc[2] * 100), Math.round(rc[3] * 100));
}

// ------------------------------------------------------------------------------------------------ exportar
// La mejora de resolución se elige acá (a la vista) o en Exportar: es UNA sola opción, el desplegable de Exportar, y el de esta pestaña la refleja.
function pintarResolucion() {
  const falta = P && P.falta_ampliar;
  $('#p-amp-falta').hidden = !falta; $('#p-amp-falta').textContent = falta || '';
  $('#p-ampliar').disabled = !!falta; if (falta) $('#x-ampliar').value = '1';
  $('#p-ampliar').value = $('#x-ampliar').value;
  $('#p-amp-info').hidden = $('#p-ampliar').value === '1';
}
function ponerMuestra() {
  const hay = $('#x-ampliar').value !== '1';
  $('#x-muestra-caja').hidden = !hay; $('#x-muestra-res').hidden = true; $('#x-muestra-otra').hidden = true; $('#x-muestra-info').hidden = true;
}
function abrirExportar() {
  api('estado').then(d => { $('#x-carpeta').value = carpetaCompartida() || d.salida; });
  $('#x-res').hidden = true; $('#x-mostrar').hidden = true;
  $('#x-amp-falta').hidden = !(P && P.falta_ampliar); $('#x-amp-falta').textContent = (P && P.falta_ampliar) || '';
  $('#x-ampliar').disabled = !!(P && P.falta_ampliar); if (P && P.falta_ampliar) $('#x-ampliar').value = '1';
  $('#x-amp-info').hidden = $('#x-ampliar').value === '1';
  ponerMuestra();
  $('#d-exportar').showModal();
}
async function exportar() {
  const boton = $('#x-ir'), res = $('#x-res'), prog = $('#x-prog'), barra = $('#x-barra'), parar = $('#x-parar');
  boton.disabled = true; boton.textContent = 'Exportando…'; res.hidden = true; $('#x-mostrar').hidden = true;
  barra.value = 0; $('#x-prog-txt').textContent = 'Preparando…'; prog.hidden = false; parar.hidden = false; parar.disabled = false; $('#x-cerrar').disabled = true;
  try {
    const f = $('#x-formato').value, lado = $('#x-lado').value;
    const am = $('#x-ampliar').value, ampliar = am === '1' ? null : { factor: parseInt(am, 10), modelo: am.endsWith('d') ? 'dibujo' : 'foto' };
    let d = await api('exportar_iniciar', { formato: f, calidad: +$('#x-cal').value, lado_max: lado ? +lado : null, carpeta: $('#x-carpeta').value, metadatos: $('#x-meta').checked, ampliar });
    let e = d.exportacion;
    while (e.activo) {
      barra.value = e.fraccion; $('#x-prog-txt').textContent = tr(e.texto || 'Trabajando…') + ' ' + Math.round(e.fraccion * 100) + ' %';
      await new Promise(r => setTimeout(r, 350));
      e = (await api('exportar_estado')).exportacion;
    }
    if (e.ruta) { guardarCarpetaCompartida(e.ruta); barra.value = 1; res.className = 'resultado'; res.textContent = tr('Listo: {}', e.ruta); $('#x-mostrar').hidden = false; }
    else if (e.cancelado) { res.className = 'resultado'; res.textContent = 'Exportación cancelada: no se guardó nada.'; }
    else { res.className = 'resultado error'; res.textContent = e.error || 'No se pudo exportar.'; }
    res.hidden = false;
  } catch (err) { res.className = 'resultado error'; res.textContent = err.message; res.hidden = false; }
  prog.hidden = true; parar.hidden = true; $('#x-cerrar').disabled = false;
  boton.disabled = false; boton.textContent = 'Exportar';
}

// ------------------------------------------------------------------------------------------------ arranque
function iniciar() {
  armarSliders(); armarFondo(); armarBorrar(); armarObjeto(); armarCapas(); armarLote();
  $$('.ctl[data-rango="angulo"]').forEach(d => {
    d.innerHTML = '<div class="ctl__cab"><span>Enderezar</span><span class="ctl__valor" title="Doble clic: volver a cero">' + decimales(0, 1) + '°</span></div><input type="range" min="-45" max="45" step="0.1" value="0" aria-label="Enderezar">';
    const r = $('input', d);
    r.addEventListener('input', () => { est.geo.angulo = +r.value; $('.ctl__valor', d).textContent = decimales(+r.value, 1) + '°'; pedirVista(); });
    r.addEventListener('change', () => { est.geo.recorte = null; rc = [0, 0, 1, 1]; cambiar({ geo: { angulo: +r.value, recorte: null } }); });
    const reset = () => { r.value = 0; est.geo.angulo = 0; est.geo.recorte = null; rc = [0, 0, 1, 1]; cambiar({ geo: { angulo: 0, recorte: null } }); pedirVista(); };
    $('.ctl__valor', d).addEventListener('dblclick', reset); r.addEventListener('dblclick', reset);
  });
  $$('.pestanas button').forEach(b => b.addEventListener('click', () => elegirPestana(b.dataset.p)));

  // dentro de Moviola, «abrir» es el de Moviola (uno solo, con el selector que ande en cada sistema; en Android no hay <input type=file>)
  const abrir = () => {
    const boton = DENTRO && window.parent !== window ? window.parent.document.getElementById('btn-abrir-barra') : null;
    if (boton) boton.click(); else $('#archivo').click();
  };
  api('estado').then((d) => {
    if (!d.android) return;
    document.documentElement.classList.add('android');
    $('#x-mostrar').textContent = 'Ver';                       // en el teléfono no hay carpeta que mostrar: se abre
    $('.vacio__titulo').textContent = 'Abrí una foto';         // ni una ventana donde soltarla
    $('#b-abrir2').textContent = 'elegila de tus carpetas';
  }).catch(() => {});
  // lo que Moviola le pide a este marco (la barra de arriba es la suya) y lo que este marco le avisa
  window.Fotos = { abrir, abrirRuta, exportarPara, exportar: () => { if (P) abrirExportar(); }, estado: () => estadoParaArriba() };
  $('#b-abrir').onclick = $('#b-abrir2').onclick = abrir;
  $('#archivo').onchange = e => { subir(e.target.files[0]); e.target.value = ''; };
  $('#b-deshacer').onclick = () => simple('deshacer');
  $('#b-rehacer').onclick = () => simple('rehacer');
  $('#b-restablecer').onclick = () => simple('restablecer');
  $('#b-exportar').onclick = abrirExportar;

  const geo = (cambio) => () => { est.geo = Object.assign(est.geo, cambio(est.geo)); est.geo.recorte = null; rc = [0, 0, 1, 1]; cambiar({ geo: est.geo }); pedirVista(); };
  $('#g-izq').onclick = geo(g => ({ giro: (g.giro + 3) % 4 }));
  $('#g-der').onclick = geo(g => ({ giro: (g.giro + 1) % 4 }));
  $('#e-h').onclick = geo(g => ({ espejo_h: !g.espejo_h }));
  $('#e-v').onclick = geo(g => ({ espejo_v: !g.espejo_v }));
  $('#proporcion').onchange = () => { ajustarProporcion(); infoMarco(); };
  $('#r-aplicar').onclick = async () => { await cambiar({ geo: { recorte: rc[2] >= 0.999 && rc[3] >= 0.999 ? null : rc.map(n => +n.toFixed(5)) } }); est = clonar(P.estado); elegirPestana('luz'); refrescarControles(); pedirVista(); };
  $('#r-quitar').onclick = async () => { await cambiar({ geo: { recorte: null } }); est = clonar(P.estado); elegirPestana('luz'); refrescarControles(); pedirVista(); };
  $('#r-cancelar').onclick = () => elegirPestana('luz');
  $('#recorte').addEventListener('pointerdown', arrastrarMarco);

  const antes = (v) => () => { if (!P || verOriginal === v) return; verOriginal = v; $('#recorte').hidden = v || pestana !== 'recortar'; pedirVista(); };
  $('#b-antes').addEventListener('pointerdown', antes(true)); addEventListener('pointerup', antes(false));

  $('#x-formato').onchange = () => { $('#x-cal-caja').hidden = $('#x-formato').value === 'png'; };
  $('#x-cal').oninput = () => { $('#x-cal-v').textContent = $('#x-cal').value; };
  $('#x-ir').onclick = exportar;
  $('#x-elegir').onclick = async () => {                      // la carpeta de destino se elige con la ventana de Windows, sin escribir la ruta
    const b = $('#x-elegir'); b.disabled = true;
    try { const d = await elegirCarpeta($('#x-carpeta').value.trim(), 'salida'); if (d.ruta) $('#x-carpeta').value = d.ruta; }
    catch (e) { avisar(e.message, true); }
    b.disabled = false;
  };
  $('#x-ampliar').onchange = () => { $('#x-amp-info').hidden = $('#x-ampliar').value === '1'; ponerMuestra(); pintarResolucion(); };
  $('#p-ampliar').onchange = () => { $('#x-ampliar').value = $('#p-ampliar').value; $('#p-amp-info').hidden = $('#p-ampliar').value === '1'; };
  $('#p-amp-exportar').onclick = () => { if ($('#p-ampliar').value === '1') { $('#p-ampliar').value = '2'; $('#x-ampliar').value = '2'; $('#p-amp-info').hidden = false; } abrirExportar(); };
  const ZONAS = [[0.5, 0.5], [0.25, 0.3], [0.75, 0.3], [0.25, 0.7], [0.75, 0.7]];
  let zona = 0;
  const muestra = async () => {
    const am = $('#x-ampliar').value; if (am === '1') return;
    const b = $('#x-muestra'), o = $('#x-muestra-otra'), info = $('#x-muestra-info');
    b.disabled = o.disabled = true; b.textContent = 'Agrandando…'; info.hidden = true;
    try {
      const d = await api('muestra_ampliar', { ampliar: { factor: parseInt(am, 10), modelo: am.endsWith('d') ? 'dibujo' : 'foto' }, x: ZONAS[zona][0], y: ZONAS[zona][1] });
      $('#x-m-antes').src = d.antes; $('#x-m-despues').src = d.despues; $('#x-muestra-res').hidden = false; o.hidden = false;
      info.textContent = 'Es un pedacito de la foto final, para que veas la diferencia. La foto entera se agranda al exportar.'; info.hidden = false;
    } catch (e) { info.textContent = e.message; info.hidden = false; }
    b.disabled = o.disabled = false; b.textContent = 'Ver una muestra';
  };
  $('#x-muestra').onclick = () => { zona = 0; muestra(); };
  $('#x-muestra-otra').onclick = () => { zona = (zona + 1) % ZONAS.length; muestra(); };
  $('#x-mostrar').onclick = () => api('mostrar').catch(e => avisar(e.message, true));
  $('#x-cerrar').onclick = () => $('#d-exportar').close();
  $('#x-parar').onclick = () => { $('#x-parar').disabled = true; api('exportar_cancelar').catch(() => {}); };

  const esc = $('#escenario');
  // 'text/uri-list': en la ventana de Linux (GTK WebKit) un archivo arrastrado llega así, sin 'Files'. Si no se frena, la ventana
  // entera navega al archivo y Moviola desaparece.
  const traeArchivos = e => { const t = [...((e.dataTransfer && e.dataTransfer.types) || [])]; return t.includes('Files') || t.includes('text/uri-list'); };
  ['dragenter', 'dragover'].forEach(t => addEventListener(t, e => { if (traeArchivos(e)) { e.preventDefault(); esc.classList.add('suelta'); } }));
  addEventListener('dragleave', e => { if (!e.relatedTarget) esc.classList.remove('suelta'); });
  addEventListener('drop', e => {
    e.preventDefault(); esc.classList.remove('suelta');
    const archivo = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (archivo) { subir(archivo); return; }
    // La ventana de Linux no le entrega el archivo a la página: la ruta la anotó la ventana, y se le pide a Moviola (rutasSoltadas)
    const arriba = DENTRO && window.parent !== window ? window.parent : null;
    const noPude = () => avisar(tr('No pude leer la ruta del archivo soltado. Usá el botón Abrir.'), true);
    if (!arriba || typeof arriba.rutasSoltadas !== 'function' || typeof arriba.pedirAbrir !== 'function') { noPude(); return; }
    arriba.rutasSoltadas([]).then(r => { if (r.rutas.length) arriba.pedirAbrir(r.rutas[0]); else noPude(); }).catch(noPude);
  });

  addEventListener('keydown', e => {
    if (e.target.matches('input[type=text], select, textarea') || $('#d-exportar').open) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); if (pestana === 'borrar' && trazos.length && !e.shiftKey) { trazos.pop(); pintarTrazos(); } else simple(e.shiftKey ? 'rehacer' : 'deshacer'); }
    else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') { e.preventDefault(); simple('rehacer'); }
    else if (e.key === 'Escape' && pestana === 'recortar') { e.preventDefault(); elegirPestana('luz'); }
    else if (e.key === 'Delete' && pestana === 'capas' && capaSel()) { e.preventDefault(); borrarCapa(); }
    else if ((e.key === 'b' || e.key === 'B') && !e.repeat && !e.ctrlKey) antes(true)();
  });
  addEventListener('keyup', e => { if (e.key === 'b' || e.key === 'B') antes(false)(); });
  addEventListener('resize', () => { if (P) pedirVista(); });

  api('estado').then(d => { if (d.proyecto) ponerProyecto(d.proyecto); }).catch(() => {});
}
iniciar();

// El ícono animado se queda quieto si Windows pide menos animaciones (se ve el póster, icono.png).
(() => {
  const quieto = window.matchMedia('(prefers-reduced-motion: reduce)');
  const aplicar = () => document.querySelectorAll('video.logo-animado').forEach(v => {
    if (quieto.matches) { v.pause(); v.removeAttribute('autoplay'); v.load(); }
    else { v.play().catch(() => {}); }
  });
  aplicar();
  quieto.addEventListener('change', aplicar);
})();

if (DENTRO) document.documentElement.classList.add('dentro');
