// Moviola
// SPDX-License-Identifier: GPL-3.0-or-later
// El conmutador Video | Fotos. El modo Fotos es otra página de este mismo servidor (aerografo/), que se muestra en un marco debajo de la
// barra: la página de video no se recarga nunca, así que no se pierde nada de lo que hay abierto. El marco se crea la primera vez que se entra.
(function () {
  'use strict';
  let marco = null;
  const $ = (id) => document.getElementById(id);
  const tr = (texto) => (typeof window.t === 'function' ? window.t(texto) : texto);

  function poner(modo) {
    const fotos = modo === 'fotos';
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
    if (fotos && marco) marco.focus();                           // las teclas van a Fotos, no a los atajos del video
  }

  // el conmutador y el botón de la bienvenida solo aparecen si esta copia trae el modo Fotos
  llamar('hay_modo_fotos').then((hay) => {
    if (hay !== true) return;
    $('modos').hidden = false;
    if ($('btn-editar-foto')) $('btn-editar-foto').hidden = false;
  }).catch(() => {});

  $('modo-video').addEventListener('click', () => poner('video'));
  $('modo-fotos-btn').addEventListener('click', () => poner('fotos'));
  const editar = $('btn-editar-foto');
  if (editar) editar.addEventListener('click', () => poner('fotos'));

  // con Fotos a la vista, los atajos del video (espacio, Ctrl+E, flechas…) no actúan sobre lo que no se ve
  window.addEventListener('keydown', (e) => { if (document.body.classList.contains('modo-fotos')) e.stopImmediatePropagation(); }, true);

  window.Modo = { poner, actual: () => (document.body.classList.contains('modo-fotos') ? 'fotos' : 'video') };
})();
