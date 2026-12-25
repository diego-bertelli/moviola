/* Moviola
   Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
   SPDX-License-Identifier: GPL-3.0-or-later
   Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.

   Versiones nuevas (motor/actualizaciones.py): el botón de «Acerca de» y el aviso de la pantalla de inicio, que no
   consulta nada hasta que la persona lo acepta.

   Sin «?.» ni «??»: el WebView de un teléfono sin actualizar no los entiende. */
'use strict';

(function () {
  const pedir = (nombre, args) => llamar(nombre, args).catch(() => ({ error: 'No pude preguntar si hay una versión nueva. Revisá la conexión a internet.' }));

  function ofrecer(ultima) {
    $('act-hay-texto').textContent = t('Hay una versión nueva de Moviola: {}.', ultima);
    $('act-hay').hidden = false;
  }

  async function alAbrir() {
    const r = await pedir('actualizaciones_al_abrir');
    if (r.hay) ofrecer(r.ultima);
  }

  async function elegir(activar) {
    const r = await pedir('actualizaciones_aviso', [activar]);
    $('act-pregunta').hidden = true;
    if (r.error) { $('ac-act-aviso').checked = !activar; avisar(t(r.error)); return; }
    $('ac-act-aviso').checked = activar;
    if (activar) alAbrir(); else $('act-hay').hidden = true;
  }

  function contestar(texto) {
    $('ac-act-texto').textContent = texto;
    $('ac-act-texto').hidden = false;
  }

  async function buscar() {
    const boton = $('ac-act-buscar');
    boton.disabled = true;
    $('ac-act-ver').hidden = true;
    contestar(t('Buscando…'));
    const r = await pedir('actualizaciones_buscar');
    boton.disabled = false;
    if (r.error) { contestar(t(r.error)); return; }
    contestar(r.hay ? t('Hay una versión nueva de Moviola: {}.', r.ultima) : t('Tenés la última versión.'));
    $('ac-act-ver').hidden = !r.hay;
  }

  async function verDescarga() {
    const r = await pedir('actualizaciones_abrir');
    if (r.enlace) window.location.href = r.enlace;          // en el teléfono: la app lo abre en el navegador
    else if (r.error) { if ($('dlg-acerca').open) contestar(t(r.error)); else avisar(t(r.error)); }
  }

  $('btn-act-si').addEventListener('click', () => elegir(true));
  $('btn-act-no').addEventListener('click', () => elegir(false));
  $('ac-act-aviso').addEventListener('change', (e) => elegir(e.target.checked));
  $('ac-act-buscar').addEventListener('click', buscar);
  $('ac-act-ver').addEventListener('click', verDescarga);
  $('btn-act-ver').addEventListener('click', verDescarga);

  pedir('actualizaciones_estado').then((r) => {
    if (r.error) return;
    $('ac-act-aviso').checked = r.aviso === true;
    if (r.aviso === null) $('act-pregunta').hidden = false;
    else if (r.aviso) alAbrir();
  });
})();
