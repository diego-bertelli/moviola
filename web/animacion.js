/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
'use strict';

/* Las animaciones Lottie del efecto «Animación encima».

   Las dibuja lottie-web (terceros/lottie_light_canvas.min.js, la versión sin motor de expresiones), en un lienzo:
     - en el visor, mientras se edita: el cuadro que toca según la línea roja, encima del video (web/efectos.js la ubica
       y la deja arrastrar igual que al logo);
     - antes de exportar: todos los cuadros, al tamaño exacto de la salida, que se mandan al programa como PNG. FFmpeg no
       sabe leer una animación Lottie; lo que pone encima del video son esas imágenes (motor/animaciones.py).

   Cuidados, todos por lo mismo: lottie-web confía en lo que lee y corre en el hilo de la ventana.
     - Nunca recibe el archivo que eligió la persona: recibe lo que revisó y volvió a escribir el programa (motor/lottie.py),
       que es lo que acota cuánto trabajo puede pedir una animación. Acá se acota el reloj: un cuadro que tarda demasiado
       corta la preparación.
     - Math.random se cambia por uno de semilla fija mientras lottie-web trabaja: hay animaciones que hacen aparecer las
       letras en un orden al azar, y la vista previa y lo exportado tienen que salir iguales.
     - Un error de lottie-web con una animación rara no cuelga, pero ese cuadro sale mal: se escucha y se dice. */

const anim = {
  biblioteca: null,          // la promesa de lottie-web ya cargada (se baja del propio programa la primera vez que hace falta)
  cola: Promise.resolve(),   // las animaciones se abren de a una
  datos: new Map(),          // ruta del archivo -> { pidiendo } | { info } | { error, cuando }
  vivos: new Map(),          // id del efecto -> lo que hay en el visor: { ruta, lienzo, info, ficha, cuadro, costo, ultimo, mal, aviso }
  anotado: false,            // ya se le enseñó a lottie-web a anotar los errores al armar (animAnotarErrores)
  preparando: false,         // se están dibujando cuadros para exportar
  cortar: false,             // se pidió cancelar eso
  // el reloj de la preparación: un cuadro que tarda más de `msCuadro` la corta, y también si, al paso que va, toda la
  // serie tardaría más de `segundos`
  topes: { msCuadro: 4000, segundos: 900 }
};
const ANIM_EN_MEMORIA = 4;            // animaciones revisadas que se guardan (pueden pesar varios MB cada una)
const ANIM_EN_VISOR = 6;
const ANIM_ESPERA_ABRIR = 15000;      // ms: lo que se espera a que lottie-web termine de armar una
const ANIM_ANCHO_VISOR = 1600;
const ANIM_TEXTO_CUADRO = 12 * 1024 * 1024;     // lo más que puede pesar un cuadro en base64 (motor/animaciones.py: MAX_TEXTO_CUADRO)

function animBiblioteca() {
  if (!anim.biblioteca) {
    anim.biblioteca = new Promise((listo, mal) => {
      if (window.lottie) { animAnotarErrores(window.lottie); listo(window.lottie); return; }
      const s = document.createElement('script');
      s.src = 'terceros/lottie_light_canvas.min.js';
      s.onload = () => { if (window.lottie) { animAnotarErrores(window.lottie); listo(window.lottie); } else mal(new Error('lottie-web no cargó')); };
      s.onerror = () => { anim.biblioteca = null; mal(new Error('lottie-web no cargó')); };
      document.head.appendChild(s);
    });
  }
  return anim.biblioteca;
}

/* Si lottie-web no puede ARMAR una animación (le falta un dato que da por escrito), avisa con un evento que dispara antes de
   devolver el objeto: no hay cómo escucharlo, y la animación queda sin armar para siempre, sin decir nada más. Para enterarse,
   se envuelve esa función en la clase de los objetos que devuelve loadAnimation (una vez, con una animación vacía): el error
   queda anotado en el objeto y animAbrir lo mira. */
function animAnotarErrores(lottie) {
  if (anim.anotado) return;
  anim.anotado = true;
  try {
    const vacia = lottie.loadAnimation({
      renderer: 'canvas', loop: false, autoplay: false,
      animationData: { v: '5.7.4', fr: 30, ip: 0, op: 1, w: 2, h: 2, layers: [] },
      rendererSettings: { context: document.createElement('canvas').getContext('2d'), clearCanvas: true, dpr: 1 }
    });
    const clase = Object.getPrototypeOf(vacia);
    const avisar = clase.triggerConfigError;
    const terminarDeArmar = clase.checkLoaded;
    if (typeof avisar === 'function') {
      clase.triggerConfigError = function (error) {
        this.moviolaError = (error && error.message) || 'error';
        return avisar.call(this, error);
      };
      // Si la animación trae imágenes adentro, lottie-web termina de armarla más tarde, cuando cargan, y ahí un error ya no
      // lo ataja nadie: quedaría como un error suelto de la página y la animación, esperando para siempre. Se lo lleva al
      // mismo aviso.
      if (typeof terminarDeArmar === 'function') {
        clase.checkLoaded = function () {
          try { return terminarDeArmar.apply(this, arguments); } catch (error) { this.triggerConfigError(error); return undefined; }
        };
      }
    }
    vacia.addEventListener('DOMLoaded', () => { try { vacia.destroy(); } catch (e) { /* nada */ } });
  } catch (e) { /* sin esto, un error al armar se nota recién cuando se cumple la espera de animAbrir */ }
}

/* Un Math.random que da siempre la misma serie (mulberry32). Devuelve la función que deja el de verdad. */
function animAzarFijo() {
  const real = Math.random;
  let s = 0x2F6E2B1;
  Math.random = function () {
    s = (s + 0x6D2B79F5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return () => { Math.random = real; };
}

/* Abre una animación (lo que devuelve animacion_efecto) para dibujarla en `lienzo`. Promesa de { item, fallo }: `item` es
   el objeto de lottie-web y `fallo` queda con el último error que avise mientras dibuja. De a una: mientras se arma una,
   Math.random es el de semilla fija, y dos a la vez se pisarían. */
function animAbrir(info, lienzo) {
  const turno = anim.cola.then(() => animBiblioteca()).then((lottie) => new Promise((listo, mal) => {
    const soltarAzar = animAzarFijo();
    const ficha = { item: null, fallo: null };
    let terminado = false;
    const reloj = setTimeout(() => terminar(new Error('lottie-web no terminó de abrir la animación')), ANIM_ESPERA_ABRIR);
    function terminar(error) {
      if (terminado) return;
      terminado = true;
      clearTimeout(reloj);
      soltarAzar();
      if (!error) { listo(ficha); return; }
      try { if (ficha.item) ficha.item.destroy(); } catch (e) { /* ya estaba rota */ }
      mal(error);
    }
    try {
      ficha.item = lottie.loadAnimation({
        renderer: 'canvas', loop: false, autoplay: false,
        animationData: JSON.parse(info.texto),      // una copia para cada lienzo: lottie-web completa los datos que recibe
        rendererSettings: { context: lienzo.getContext('2d'), clearCanvas: true, dpr: 1, preserveAspectRatio: 'xMidYMid meet' }
      });
      ficha.item.addEventListener('error', (e) => {
        ficha.fallo = (e && e.nativeError && e.nativeError.message) || (e && e.type) || 'error';
        if (!terminado && e && e.type === 'configError') terminar(new Error(ficha.fallo));
      });
      ficha.item.addEventListener('data_failed', () => terminar(new Error('datos')));
      ficha.item.addEventListener('DOMLoaded', () => terminar(null));
      if (ficha.item.moviolaError) terminar(new Error(ficha.item.moviolaError));      // no se pudo armar (animAnotarErrores)
    } catch (e) { terminar(e); }
  }));
  anim.cola = turno.catch(() => {});
  return turno;
}

/* Dibuja un cuadro. false si lottie-web avisó de un error al dibujarlo.
   El lienzo se queda del tamaño con que se abrió la animación: lottie-web recuerda con qué color venía pintando y, si el
   lienzo cambia de tamaño (eso le borra el color al lienzo, no a lottie-web), el relleno siguiente sale negro. Para otro
   tamaño la animación se abre de nuevo. */
function animDibujar(ficha, cuadro) {
  const soltarAzar = animAzarFijo();
  ficha.fallo = null;
  try {
    ficha.item.goToAndStop(cuadro, true);
  } catch (e) {
    ficha.fallo = mensajeDe(e);
  } finally {
    soltarAzar();
  }
  return !ficha.fallo;
}

/* Qué cuadro de la animación toca a los `t` segundos de haber aparecido. La misma cuenta que hace el exportador: los
   cuadros van al ritmo de la animación (de a `paso` si es muy larga), cada uno un milésimo antes de su momento. */
function animCuadroEn(info, t, repetir) {
  const paso = info.paso || 1;
  const n = Math.max(1, Math.ceil(info.cuadros / paso));
  let j = Math.floor((Math.max(0, t) + 0.001) * info.fps / paso);
  j = repetir ? j % n : Math.min(j, n - 1);
  return j * paso;
}

/* ---------- los datos de la animación de un efecto ---------- */

function animDatos(cid, e) {
  const ruta = e.params.archivo;
  const hay = anim.datos.get(ruta);
  // un error no queda para siempre: el archivo pudo volver a su lugar (se pregunta de nuevo a los 5 segundos)
  if (hay && !(hay.error && performance.now() - hay.cuando > 5000)) {
    if (hay.info) { anim.datos.delete(ruta); anim.datos.set(ruta, hay); }       // la más usada, al final
    return hay;
  }
  const nuevo = { pidiendo: true, cuando: 0 };
  anim.datos.set(ruta, nuevo);
  llamar('animacion_efecto', [cid, e.id])
    .then((r) => { if (r && !r.error && r.texto) nuevo.info = r; else nuevo.error = (r && r.error) || 'No pude abrir la animación.'; })
    .catch((err) => { nuevo.error = 'No pude abrir la animación: ' + mensajeDe(err); })
    .finally(() => {
      nuevo.pidiendo = false;
      nuevo.cuando = performance.now();
      const listas = Array.from(anim.datos.keys()).filter((k) => anim.datos.get(k).info);
      while (listas.length > ANIM_EN_MEMORIA) anim.datos.delete(listas.shift());
      pintarLogosVisor();
      animPintarNotas();
    });
  return nuevo;
}

/* Al cambiar de archivo en un efecto, o al volver a elegir el mismo: lo que se sabía de esa ruta ya no vale. */
function animOlvidar(ruta) {
  anim.datos.delete(ruta);
  Array.from(anim.vivos.keys()).forEach((eid) => { if (anim.vivos.get(eid).ruta === ruta) animSoltarDelVisor(eid); });
}

/* ---------- en el visor ---------- */

function animSoltarDelVisor(eid) {
  const f = anim.vivos.get(eid);
  if (!f) return;
  anim.vivos.delete(eid);
  f.suelta = true;
  try { if (f.ficha) f.ficha.item.destroy(); } catch (e) { /* ya estaba rota */ }
  f.lienzo.remove();
}

/* El lienzo del efecto `e` para el visor (web/efectos.js lo ubica), o null mientras la animación no llegó o si no sirve. */
function animLienzoVisor(c, e) {
  let f = anim.vivos.get(e.id);
  if (f && f.ruta !== e.params.archivo) { animSoltarDelVisor(e.id); f = null; }
  if (!f) {
    const d = animDatos(c.id, e);
    if (!d.info) return null;
    const lienzo = crearLogo(e.id, 'canvas');
    lienzo.width = 2;
    lienzo.height = 2;
    lienzo.dataset.prop = String(d.info.alto / d.info.ancho);
    f = { ruta: e.params.archivo, lienzo, info: d.info, ficha: null, abriendo: false, cuadro: -1, costo: 0, ultimo: 0, mal: false, aviso: false, suelta: false };
    anim.vivos.set(e.id, f);
    // las que hace más que no se ven, afuera
    const viejas = Array.from(anim.vivos.keys()).filter((k) => k !== e.id && !anim.vivos.get(k).lienzo.isConnected);
    while (anim.vivos.size > ANIM_EN_VISOR && viejas.length) animSoltarDelVisor(viejas.shift());
  } else {
    anim.vivos.delete(e.id);
    anim.vivos.set(e.id, f);
  }
  if (f.mal) return null;
  if (!f.lienzo.isConnected) logos.capa.appendChild(f.lienzo);
  return f.lienzo;
}

/* Abre (o vuelve a abrir, a otro tamaño) la animación de un lienzo del visor. */
function animAbrirEnVisor(f, ancho) {
  if (f.ficha) { try { f.ficha.item.destroy(); } catch (e) { /* ya estaba rota */ } f.ficha = null; }
  f.abriendo = true;
  f.cuadro = -1;
  f.lienzo.width = ancho;
  f.lienzo.height = Math.max(2, Math.round(ancho * f.info.alto / f.info.ancho));
  animAbrir(f.info, f.lienzo).then((ficha) => {
    f.abriendo = false;
    if (f.suelta) { try { ficha.item.destroy(); } catch (e) { /* nada */ } return; }
    f.ficha = ficha;
    pintarLogosVisor();
  }, () => { f.abriendo = false; f.mal = true; animPintarNotas(); pintarLogosVisor(); });
}

/* Dibuja en el lienzo del visor el cuadro que toca. `local`: segundos desde el comienzo del clip. El lienzo ya está ubicado
   (colocarLogo): de ahí sale con cuántos píxeles se ve. */
function animPintarVisor(e, p, local) {
  const f = anim.vivos.get(e.id);
  if (!f || f.abriendo) return;
  const mide = parseFloat(f.lienzo.style.width) || 0;
  if (mide < 1) return;
  const hacenFalta = Math.max(64, Math.min(ANIM_ANCHO_VISOR, Math.round(mide * Math.min(2, window.devicePixelRatio || 1))));
  if (!f.ficha || hacenFalta > f.lienzo.width * 1.3 || hacenFalta < f.lienzo.width * 0.4) {
    animAbrirEnVisor(f, hacenFalta);          // la primera vez, o si ahora se ve bastante más grande o más chica
    return;
  }
  const cuadro = animCuadroEn(f.info, local - (p.desde || 0), p.repetir !== false);
  if (cuadro === f.cuadro) return;
  const ahora = performance.now();
  // una animación pesada no tiene que frenar la reproducción: mientras corre el video, saltea cuadros
  if (S.reproduciendo && f.costo > 12 && ahora - f.ultimo < f.costo * 3) return;
  if (!animDibujar(f.ficha, cuadro) && !f.aviso) {
    f.aviso = true;             // lottie-web falló en un cuadro: lo que se ve puede estar mal, y al exportar no va a salir
    animPintarNotas();
  }
  f.cuadro = cuadro;
  const tardo = performance.now() - ahora;
  f.costo = f.costo ? f.costo * 0.7 + tardo * 0.3 : tardo;
  f.ultimo = performance.now();
}

/* ---------- en la tarjeta del efecto: lo que hay que saber de esa animación ---------- */

function animNota(cid, e) {
  const nota = document.createElement('p');
  nota.className = 'fx__nota fx__nota--animacion';
  nota.dataset.cid = cid;
  nota.dataset.eid = e.id;
  nota.dataset.ruta = e.params.archivo || '';
  animEscribirNota(nota);
  return nota;
}

function animEscribirNota(nota) {
  const ruta = nota.dataset.ruta;
  const d = ruta ? anim.datos.get(ruta) : null;
  const f = anim.vivos.get(nota.dataset.eid);
  let partes = [];
  if (!ruta) partes = ['Elegí un archivo .json de animación Lottie. En LottieFiles, bajalo como «Lottie JSON».'];
  else if (d && d.error) partes = [d.error];
  else if (f && (f.mal || f.aviso)) partes = ['No pude dibujar esta animación.'];
  else if (d && d.info) partes = d.info.avisos || [];
  nota.textContent = partes.map((x) => window.t(x)).join(' ');
  nota.hidden = !partes.length;
}

function animPintarNotas() {
  document.querySelectorAll('.fx__nota--animacion').forEach(animEscribirNota);
}

/* ---------- antes de exportar: dibujar los cuadros que pide el programa ---------- */

function animPreparando() { return anim.preparando; }

function animCancelar() { anim.cortar = true; }

/* Dibuja una serie (lo que pide el programa: {cid, eid, huella, nombre, ancho, alto, cuadros, paso}) y manda cada cuadro.
   Devuelve null si salió bien, o { texto, cancelado } si no. */
async function animDibujarSerie(a, alAvanzar) {
  let info;
  try { info = await llamar('animacion_efecto', [a.cid, a.eid]); } catch (e) { info = { error: 'No pude abrir la animación: ' + mensajeDe(e) }; }
  if (!info || info.error) return { texto: (info && info.error) || 'No pude abrir la animación.' };
  if (info.huella !== a.huella) return { texto: 'La animación cambió mientras se preparaba: probá de nuevo.' };
  const lienzo = document.createElement('canvas');
  lienzo.width = a.ancho;
  lienzo.height = a.alto;
  let ficha;
  try { ficha = await animAbrir(info, lienzo); } catch (e) { return { texto: 'No pude dibujar la animación «' + a.nombre + '».' }; }
  try {
    const empezo = performance.now();
    for (let k = 0; k < a.cuadros; k++) {
      if (anim.cortar) return { texto: '', cancelado: true };
      const t0 = performance.now();
      if (!animDibujar(ficha, k * a.paso)) return { texto: 'No pude dibujar la animación «' + a.nombre + '».' };
      const png = lienzo.toDataURL('image/png');
      const tardo = performance.now() - t0;
      const pesada = { texto: 'La animación «' + a.nombre + '» es demasiado pesada para este equipo: probá con un tamaño más chico.' };
      if (!png.startsWith('data:image/png;base64,') || png.length > ANIM_TEXTO_CUADRO) return pesada;      // un lienzo que el navegador no pudo escribir, o enorme
      let r;
      try { r = await llamar('animacion_cuadro', [a.huella, a.ancho, k, png.slice(png.indexOf(',') + 1)]); }
      catch (e) { r = { error: 'No pude guardar los cuadros de la animación: ' + mensajeDe(e) }; }
      if (!r || r.error) return { texto: (r && r.error) || 'No pude guardar los cuadros de la animación.' };
      const alPaso = (performance.now() - empezo) / (k + 1) * a.cuadros / 1000;
      if (tardo > anim.topes.msCuadro || (k >= 4 && alPaso > anim.topes.segundos)) return pesada;
      alAvanzar();
    }
    return null;
  } finally {
    try { ficha.item.destroy(); } catch (e) { /* ya estaba rota */ }
  }
}

async function animPreparar(lista, ui) {
  anim.cortar = false;
  anim.preparando = true;
  const total = lista.reduce((s, a) => s + a.cuadros, 0) || 1;
  let hechos = 0;
  if (ui && ui.empezar) ui.empezar();
  try {
    for (let i = 0; i < lista.length; i++) {
      const mal = await animDibujarSerie(lista[i], () => { hechos += 1; if (ui && ui.avance) ui.avance(hechos / total); });
      if (mal) {
        // lo que quedó a medias (esta y las que no se empezaron) se tira del lado del programa
        for (let j = i; j < lista.length; j++) {
          try { await llamar('animacion_soltar', [lista[j].huella, lista[j].ancho]); } catch (e) { /* se limpia solo al arrancar */ }
        }
        return mal;
      }
    }
    return null;
  } finally {
    anim.preparando = false;
  }
}

/* llamar(nombre, args) para lo que arranca una exportación (exportar, la vista previa corta, un preset). Si el programa
   contesta que faltan animaciones por dibujar ({animaciones: [...]}), se dibujan y se vuelve a pedir lo mismo.
   ui: { empezar(), avance(fracción) } para mostrar el avance; la respuesta lleva `cancelado` si la persona lo cortó. */
async function animIniciar(nombre, args, ui) {
  let r = await llamar(nombre, args);
  for (let vuelta = 0; r && r.animaciones && vuelta < 2; vuelta++) {
    const mal = await animPreparar(r.animaciones, ui);
    if (mal) return { error: mal.texto, cancelado: !!mal.cancelado, animacion: true };
    r = await llamar(nombre, args);
  }
  if (r && r.animaciones) return { error: 'No pude preparar las animaciones.', animacion: true };
  return r;
}
