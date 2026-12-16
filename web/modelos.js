// Moviola
// Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
// SPDX-License-Identifier: GPL-3.0-or-later
// Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
//
// Los modelos de subtítulos que se bajan desde la app. Solo en el teléfono: en la computadora los instala el instalador, y
// ahí este archivo no muestra nada (modelos_estado contesta que no está disponible).
// El motor es motor/componentes.py: la lista, de dónde se baja cada modelo y su suma están allá, no acá.
'use strict';

const mo = {
  dlg:      $('dlg-modelos'),
  lista:    $('mo-lista'),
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

function moDibujar() {
  const d = mo.datos;
  mo.lista.textContent = '';
  if (!d) return;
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
    mo.estado.textContent = 'Bajando ' + (MO_NOMBRES[mo.bajando] || mo.bajando) + ': ' + pct + ' %. Podés cerrar esta ventana: sigue bajando.';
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
  const cual = MO_NOMBRES[e.clave] || MO_NOMBRES[mo.bajando] || '';
  moMostrarAvance(null);
  await moActualizar();
  if (e.estado === 'listo' && cual) avisar('Listo: desde ahora los subtítulos se hacen con el modelo «' + cual + '».', 'info');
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
  moMostrarAvance(r.bajando);
  moDibujar();
  mo.dlg.showModal();
  if (r.bajando && r.bajando.estado === 'bajando') moSondear();
}

mo.cambiar.addEventListener('click', moAbrir);
mo.cerrar.addEventListener('click', () => { mo.dlg.close(); });
mo.cancelar.addEventListener('click', () => { llamar('modelo_bajar_cancelar').catch(() => {}); });
mo.lista.addEventListener('click', ev => {
  const b = ev.target.closest('button[data-clave]');
  if (!b || b.disabled) return;
  if (b.dataset.que === 'borrar') moBorrar(b.dataset.clave); else moBajar(b.dataset.clave);
});
mo.dlg.addEventListener('close', () => { clearTimeout(mo.temporizador); mo.temporizador = 0; });
