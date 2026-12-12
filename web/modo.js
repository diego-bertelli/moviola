// Moviola
// SPDX-License-Identifier: GPL-3.0-or-later
// El conmutador Video | Fotos. El modo Fotos es otra página de este mismo servidor (aerografo/), que se muestra en un marco debajo de la
// barra: la página de video no se recarga nunca, así que no se pierde nada de lo que hay abierto. El marco se crea la primera vez que se entra.
(function () {
  'use strict';
  let marco = null;
  const $ = (id) => document.getElementById(id);
  const tr = (texto) => (typeof window.t === 'function' ? window.t(texto) : texto);

  // La barra es una sola. En Fotos, «Abrir…», «Exportar…» y el nombre son de la foto; lo del video se guarda y vuelve al regresar.
  const guardado = {};
  function guardarDelVideo() {
    guardado.nombre = $('nombre-archivo').textContent;
    guardado.exportar = $('btn-exportar').disabled;
  }
  function devolverAlVideo() {
    $('nombre-archivo').textContent = guardado.nombre;
    $('btn-exportar').disabled = guardado.exportar;
  }
  function pintarFoto(e) {
    $('nombre-archivo').textContent = e.hay ? e.nombre : tr('Ninguna foto abierta');
    $('btn-exportar').disabled = !e.hay;
  }
  function delMarco() { try { return marco && marco.contentWindow && marco.contentWindow.Fotos; } catch (_) { return null; } }

  window.addEventListener('message', (e) => {
    if (e.origin !== location.origin || !marco || e.source !== marco.contentWindow) return;
    const d = e.data;
    if (!d || d.tipo !== 'fotos-estado' || typeof d.hay !== 'boolean') return;
    estadoFoto = { hay: d.hay, nombre: String(d.nombre || ''), cambios: !!d.cambios };
    if (document.body.classList.contains('modo-fotos')) pintarFoto(estadoFoto);
  });
  let estadoFoto = { hay: false, nombre: '', cambios: false };

  // «Abrir…» y «Exportar…» de la barra actúan sobre la foto mientras se ve Fotos (se corta antes de que lleguen al código del video)
  window.addEventListener('click', (e) => {
    if (!document.body.classList.contains('modo-fotos') || !e.target.closest) return;
    const b = e.target.closest('#btn-exportar');       // «Abrir…» es uno solo: elige el modo por el tipo de archivo
    if (!b) return;
    e.stopImmediatePropagation(); e.preventDefault();
    const f = delMarco();
    if (f) f.exportar();
  }, true);

  // Una foto que eligió «Abrir…» (o se soltó, o vino por la línea de comandos): se pasa a Fotos y se abre ahí
  function esperarFotos(tiempo) {
    return new Promise((resolver, rechazar) => {
      const t0 = Date.now();
      (function ver() {
        const f = delMarco();
        if (f && typeof f.abrirRuta === 'function') return resolver(f);
        if (Date.now() - t0 > tiempo) return rechazar(new Error('Fotos no terminó de cargar.'));
        setTimeout(ver, 80);
      })();
    });
  }
  async function abrirFoto(ruta) {
    poner('fotos');
    const f = await esperarFotos(15000);
    return f.abrirRuta(ruta);
  }

  function poner(modo) {
    const fotos = modo === 'fotos';
    const estaba = document.body.classList.contains('modo-fotos');
    if (fotos && !estaba) guardarDelVideo();
    if (!fotos && estaba) devolverAlVideo();
    if (fotos && !marco) {
      marco = document.createElement('iframe');
      marco.id = 'modo-fotos';
      marco.title = tr('Editor de fotos');
      marco.src = 'aerografo/?dentro=1';
      document.body.insertBefore(marco, $('dlg-fotos'));
    }
    if (fotos && typeof pausar === 'function') pausar();         // el video que se estaba viendo no sigue sonando detrás
    document.body.classList.toggle('modo-fotos', fotos);
    if (marco) marco.hidden = !fotos;
    $('modo-video').setAttribute('aria-pressed', String(!fotos));
    $('modo-fotos-btn').setAttribute('aria-pressed', String(fotos));
    if (fotos && !estaba) pintarFoto(estadoFoto);
    if (fotos && marco) marco.focus();                           // las teclas van a Fotos, no a los atajos del video
  }

  // el conmutador y el botón de la bienvenida solo aparecen si esta copia trae el modo Fotos
  llamar('hay_modo_fotos').then((hay) => {
    if (!hay || hay.hay !== true) return;
    $('modos').hidden = false;
    if ($('btn-editar-foto')) $('btn-editar-foto').hidden = false;
  }).catch(() => {});

  $('modo-video').addEventListener('click', () => poner('video'));
  $('modo-fotos-btn').addEventListener('click', () => poner('fotos'));
  const editar = $('btn-editar-foto');
  if (editar) editar.addEventListener('click', () => poner('fotos'));

  // con Fotos a la vista, los atajos del video (espacio, Ctrl+E, flechas…) no actúan sobre lo que no se ve
  window.addEventListener('keydown', (e) => { if (document.body.classList.contains('modo-fotos')) e.stopImmediatePropagation(); }, true);

  window.Modo = { poner, abrirFoto, actual: () => (document.body.classList.contains('modo-fotos') ? 'fotos' : 'video') };
})();
