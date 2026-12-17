// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
//
// Lo que se baja desde la app: los modelos de subtítulos y los de las otras funciones de IA (caras, quitar el fondo, seguir un
// objeto, separar voz y música, y en Fotos quitar el fondo y borrar). Solo en el teléfono: en la computadora los instala el
// instalador, y ahí este archivo no muestra nada (modelos_estado contesta que no está disponible). Se llega desde Subtítulos
// («Cambiar el modelo…») y desde «Acerca de Moviola» («Bajar funciones de IA…»).
// El motor es motor/componentes.py: la lista, de dónde se baja cada modelo y su suma están allá, no acá.
'use strict';

const mo = {
  dlg:      $('dlg-modelos'),
  lista:    $('mo-lista'),
  ia:       $('mo-ia'),
  iaBloque: $('mo-ia-bloque'),
  estado:   $('mo-estado'),
  riel:     $('mo-riel'),
  barra:    $('mo-barra'),
  error:    $('mo-error'),
  cancelar: $('mo-cancelar'),
  cerrar:   $('mo-cerrar'),
  linea:    $('sub-modelo'),
  uso:      $('sub-modelo-uso'),
  cambiar:  $('sub-modelo-cambiar'),
  datos:    null,        // lo último que contestó modelos_estado
  bajando:  '',          // la clave del que se está bajando
  temporizador: 0,
  porBorrar: '',         // la clave del que pidió confirmación para borrarse
};

// Cómo se llama cada modelo para la persona. El que trae la app es el «base».
const MO_NOMBRES = { 'small': 'Mediano', 'turbo-q5': 'Grande' };
const MO_NOTAS = {
  'small': 'Se equivoca menos que el que trae la app, y tarda más.',
  'turbo-q5': 'El que usa Moviola en la computadora: el que mejor entiende y el más lento. Para teléfonos con mucha memoria.',
};
const MO_ARCHIVOS = { 'ggml-small.bin': 'Mediano', 'ggml-large-v3-turbo-q5_0.bin': 'Grande', 'ggml-base.bin': 'Chico (el que trae la app)' };

function moNombreEnUso(archivo) {
  return MO_ARCHIVOS[archivo] || archivo || 'Chico (el que trae la app)';
}

function moError(texto) {
  mo.error.hidden = !texto;
  mo.error.textContent = texto || '';
}

// La línea del diálogo de subtítulos: qué modelo se usa y el botón para cambiarlo. Solo donde se puede.
async function moPrepararLinea() {
  let r = null;
  try { r = await llamar('modelos_estado'); } catch (e) { /* sin esto, nada */ }
  mo.datos = (r && r.disponible) ? r : null;
  mo.linea.hidden = !mo.datos;
  if (mo.datos) mo.uso.textContent = 'Modelo: ' + moNombreEnUso(mo.datos.en_uso) + '.';
}

// El nombre para la persona de lo que tiene esa clave (un modelo de subtítulos o una función de IA).
function moNombre(clave) {
  if (MO_NOMBRES[clave]) return MO_NOMBRES[clave];
  const f = ((mo.datos && mo.datos.ia) || []).find((x) => x.clave === clave);
  return f ? f.nombre : clave;
}

function moFila(clave, nombreTexto, megas, notaTexto, instalado, aMedias) {
  const li = document.createElement('li');
  li.className = 'mo__fila';
  const texto = document.createElement('div');
  texto.className = 'mo__texto';
  const nombre = document.createElement('strong');
  nombre.textContent = nombreTexto;
  const peso = document.createElement('span');
  peso.className = 'mo__peso';
  peso.textContent = megas + ' MB';
  const nota = document.createElement('span');
  nota.className = 'mo__nota';
  nota.textContent = notaTexto;
  texto.append(nombre, peso, nota);
  const boton = document.createElement('button');
  boton.type = 'button';
  boton.className = 'boton boton--chico';
  boton.dataset.clave = clave;
  if (instalado) {
    boton.dataset.que = 'borrar';
    boton.textContent = mo.porBorrar === clave ? 'Sí, borrarlo' : 'Borrar';
  } else {
    boton.dataset.que = 'bajar';
    boton.textContent = aMedias ? 'Seguir bajando' : 'Bajar el modelo';
  }
  boton.disabled = !!mo.bajando;
  li.append(texto, boton);
  return li;
}

function moDibujar() {
  const d = mo.datos;
  mo.lista.textContent = '';
  mo.ia.textContent = '';
  mo.iaBloque.hidden = !(d && d.ia && d.ia.length);
  if (!d) return;
  for (const f of d.ia || []) {
    mo.ia.appendChild(moFila(f.clave, f.nombre, f.megas, f.instalado ? 'Instalado.' : f.para, f.instalado, f.a_medias));
  }
  for (const m of d.modelos) {
    const li = document.createElement('li');
    li.className = 'mo__fila';
    const texto = document.createElement('div');
    texto.className = 'mo__texto';
    const nombre = document.createElement('strong');
    nombre.textContent = MO_NOMBRES[m.clave] || m.archivo;
    const peso = document.createElement('span');
    peso.className = 'mo__peso';
    peso.textContent = m.megas + ' MB';
    const nota = document.createElement('span');
    nota.className = 'mo__nota';
    nota.textContent = m.instalado ? (d.en_uso === m.archivo ? 'Instalado. Es el que se usa.' : 'Instalado.') : (MO_NOTAS[m.clave] || '');
    texto.append(nombre, peso, nota);
    const boton = document.createElement('button');
    boton.type = 'button';
    boton.className = 'boton boton--chico';
    boton.dataset.clave = m.clave;
    if (m.instalado) {
      boton.dataset.que = 'borrar';
      boton.textContent = mo.porBorrar === m.clave ? 'Sí, borrarlo' : 'Borrar';
    } else {
      boton.dataset.que = 'bajar';
      boton.textContent = m.a_medias ? 'Seguir bajando' : 'Bajar el modelo';
    }
    boton.disabled = !!mo.bajando;
    li.append(texto, boton);
    mo.lista.appendChild(li);
  }
}

function moMostrarAvance(e) {
  const activa = !!(e && e.estado === 'bajando');
  mo.bajando = activa ? (e.clave || mo.bajando || '?') : '';
  mo.estado.hidden = !activa;
  mo.riel.hidden = !activa;
  mo.cancelar.hidden = !activa;
  if (activa) {
    const pct = Math.round((e.progreso || 0) * 100);
    mo.estado.textContent = 'Bajando ' + moNombre(mo.bajando) + ': ' + pct + ' %. Podés cerrar esta ventana: sigue bajando.';
    mo.barra.style.width = pct + '%';
  }
}

async function moActualizar() {
  let r = null;
  try { r = await llamar('modelos_estado'); } catch (e) { /* queda lo de antes */ }
  if (r && r.disponible) {
    mo.datos = r;
    mo.uso.textContent = 'Modelo: ' + moNombreEnUso(r.en_uso) + '.';
  }
  moDibujar();
  return r;
}

async function moSondear() {
  clearTimeout(mo.temporizador);
  mo.temporizador = 0;
  let e;
  try { e = await llamar('modelo_bajar_estado'); } catch (err) { e = { estado: 'error', error: 'Perdí la conexión con el motor.' }; }
  if (e.estado === 'bajando') {
    moMostrarAvance(e);
    mo.temporizador = setTimeout(moSondear, 700);
    return;
  }
  const clave = e.clave || mo.bajando;
  const cual = MO_NOMBRES[clave] || '';
  const funcion = MO_NOMBRES[clave] ? '' : moNombre(clave);
  moMostrarAvance(null);
  await moActualizar();
  if (e.estado === 'listo' && funcion) moRefrescarAvisos();
  if (e.estado === 'listo' && cual) avisar('Listo: desde ahora los subtítulos se hacen con el modelo «' + cual + '».', 'info');
  else if (e.estado === 'listo' && funcion) avisar('Listo: «' + funcion + '» ya se puede usar.', 'info');
  else if (e.estado === 'error') moError(e.error || 'No pude bajar el modelo.');
}

async function moBajar(clave) {
  moError('');
  mo.porBorrar = '';
  let r;
  try { r = await llamar('modelo_bajar', [clave]); } catch (e) { r = { error: 'No pude empezar: ' + mensajeDe(e) }; }
  if (!r || r.error) { moError((r && r.error) || 'No pude empezar a bajar.'); return; }
  moMostrarAvance({ estado: 'bajando', progreso: 0, clave });
  moDibujar();
  moSondear();
}

async function moBorrar(clave) {
  moError('');
  if (mo.porBorrar !== clave) {              // la primera vez pregunta (en el mismo botón); la segunda borra
    mo.porBorrar = clave;
    moDibujar();
    return;
  }
  mo.porBorrar = '';
  let r;
  try { r = await llamar('modelo_borrar', [clave]); } catch (e) { r = { error: mensajeDe(e) }; }
  if (!r || r.error) moError((r && r.error) || 'No pude borrarlo.');
  await moActualizar();
}

async function moAbrir() {
  if (mo.dlg.open) return;
  moError('');
  mo.porBorrar = '';
  const r = await moActualizar();
  if (!r || !r.disponible) return;
  try { localStorage.setItem(MO_VISTO, '1'); } catch (e) { /* sin almacenamiento: el puntito vuelve cada vez */ }
  moPuntito();
  moMostrarAvance(r.bajando);
  moDibujar();
  mo.dlg.showModal();
  if (r.bajando && r.bajando.estado === 'bajando') moSondear();
}

mo.cambiar.addEventListener('click', moAbrir);
mo.cerrar.addEventListener('click', () => { mo.dlg.close(); });
mo.cancelar.addEventListener('click', () => { llamar('modelo_bajar_cancelar').catch(() => {}); });
function moClic(ev) {
  const b = ev.target.closest('button[data-clave]');
  if (!b || b.disabled) return;
  if (b.dataset.que === 'borrar') moBorrar(b.dataset.clave); else moBajar(b.dataset.clave);
}
mo.lista.addEventListener('click', moClic);
mo.ia.addEventListener('click', moClic);
$('ac-bajar').addEventListener('click', () => {                 // desde «Acerca de Moviola»
  const acerca = $('dlg-acerca');
  if (acerca.open) acerca.close();
  moAbrir();
});
mo.dlg.addEventListener('close', () => { clearTimeout(mo.temporizador); mo.temporizador = 0; });

/* ---------- avisos en el lugar de la función (solo en el teléfono) ----------
   Donde una función de IA avisa «falta el modelo» (efectos, exportar, objetos) se suma un botón que lo baja ahí mismo, y un
   puntito en «Acerca de» mientras haya funciones sin bajar, hasta que la persona abre la lista de modelos una vez. */
const MO_VISTO = 'moviola_modelos_visto';

// El botón «Bajar ahora» de la función `clave` (de componentes.IA), o null si no corresponde: en la computadora, si ese modelo ya
// está, o si no se baja desde la app.
function moAcceso(clave) {
  const f = ((mo.datos && mo.datos.ia) || []).find((x) => x.clave === clave);
  if (!f || f.instalado) return null;
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'boton boton--chico fx__aca';
  b.textContent = f.a_medias ? 'Seguir bajando' : 'Bajar ahora (' + f.megas + ' MB)';
  b.addEventListener('click', async (ev) => {
    ev.preventDefault();
    await moAbrir();                              // el avance se ve en el diálogo de modelos
    if (mo.dlg.open && !mo.bajando) moBajar(clave);
  });
  return b;
}

function moPuntito() {
  const falta = !!(mo.datos && (mo.datos.ia || []).some((x) => !x.instalado));
  let visto = false;
  try { visto = localStorage.getItem(MO_VISTO) === '1'; } catch (e) { /* sigue en falso */ }
  $('btn-acerca').classList.toggle('boton--punto', falta && !visto);
}

// Cuando se termina de bajar una función: los avisos «falta el modelo» de la pantalla se rehacen con lo nuevo.
async function moRefrescarAvisos() {
  if (typeof cargarCatalogoEfectos === 'function') await cargarCatalogoEfectos();
  document.dispatchEvent(new Event('moviola:modelo-listo'));
}

moActualizar().then(() => {                       // en el teléfono: qué falta, para los botones y el puntito
  moPuntito();
  if (typeof S !== 'undefined' && S.proy && typeof pintarEfectos === 'function') pintarEfectos();
}).catch(() => {});
