// Moviola
// SPDX-License-Identifier: GPL-3.0-or-later
// El conmutador Fotos | Audio | Video. Audio y Video son la misma página (se marca el que corresponde a lo abierto). El modo Fotos es otra página de este mismo servidor (aerografo/), que se muestra en un marco debajo de la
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
    pintarModo();
    if (fotos && !estaba) pintarFoto(estadoFoto);
    if (fotos && marco) marco.focus();                           // las teclas van a Fotos, no a los atajos del video
  }

  const hayAudio = () => typeof S !== 'undefined' && !!(S.proy && S.soloAudio);
  function pintarModo() {
    const activo = document.body.classList.contains('modo-fotos') ? 'fotos' : (hayAudio() ? 'audio' : 'video');
    for (const [id, modo] of [['modo-fotos-btn', 'fotos'], ['modo-audio-btn', 'audio'], ['modo-video', 'video']]) {
      $(id).setAttribute('aria-pressed', String(modo === activo));
    }
  }

  // el conmutador y el botón de la bienvenida solo aparecen si esta copia trae el modo Fotos
  llamar('hay_modo_fotos').then((hay) => {
    if (!hay || hay.hay !== true) return;
    hayModo = true;
    $('modos').hidden = false;
    if ($('btn-editar-foto')) $('btn-editar-foto').hidden = false;
  }).catch(() => {});

  // «Audio» y «Video»: si lo abierto es de la otra clase, piden el archivo (pedirAbrir pregunta antes si hay cambios sin guardar)
  $('modo-video').addEventListener('click', () => { poner('video'); if (hayAudio()) elegirYAbrir(); });
  $('modo-audio-btn').addEventListener('click', () => { poner('video'); if (!hayAudio()) elegirYAbrir('audio'); });
  $('modo-fotos-btn').addEventListener('click', () => poner('fotos'));
  const editar = $('btn-editar-foto');
  if (editar) editar.addEventListener('click', () => poner('fotos'));

  // con Fotos a la vista, los atajos del video (espacio, Ctrl+E, flechas…) no actúan sobre lo que no se ve
  window.addEventListener('keydown', (e) => { if (document.body.classList.contains('modo-fotos')) e.stopImmediatePropagation(); }, true);

  // ---- ida y vuelta entre video y fotos ----
  // «Editar en Fotos»: el cuadro que se ve (a tamaño completo) o, si el clip es una foto, la foto original
  async function editarEnFotos() {
    if (!S.proy || S.soloAudio) return;
    const n = S.cuadro;
    if (esCuadroNegro(n)) {
      if (huecoEn(tiempoDe(n))) avisar('Acá la pista principal está en negro: no hay un cuadro para abrir en Fotos.', 'ojo');
      else avisar('Acá la pista principal ya terminó: no hay un cuadro para abrir en Fotos.', 'ojo');
      return;
    }
    const fid = fidDe(n) || S.fidPrincipal;
    const fuente = S.proy.fuentes && S.proy.fuentes[fid];
    if (fuente && fuente.foto && fuente.foto.ruta) { await abrirFoto(fuente.foto.ruta); return; }
    let r;
    try { r = await llamar('cuadro_a_fotos', [fuenteDe(n), fid]); } catch (e) { r = { error: 'No pude sacar ese cuadro.' }; }
    if (!r || r.error) { avisar((r && r.error) || 'No pude sacar ese cuadro.', 'ojo'); return; }
    await abrirFoto(r.ruta);
  }

  // «Usar en el video»: la foto se exporta a la carpeta del proyecto y se pone como clip, al final
  async function usarEnVideo() {
    const f = delMarco();
    if (!f || !S.proy || S.soloAudio) return;
    const carpeta = await llamar('carpeta_del_proyecto');
    if (!carpeta || carpeta.error) { avisar((carpeta && carpeta.error) || 'Primero abrí un video o un proyecto.', 'ojo'); return; }
    let ruta;
    try { ruta = await f.exportarPara(carpeta.ruta); } catch (e) { avisar(e.message || 'No pude exportar la foto.', 'ojo'); return; }
    const m = await llamar('agregar_medio', [ruta]);
    if (m && m.proyecto) aplicarProyecto(m.proyecto);
    if (!m || m.error) { avisar((m && m.error) || 'No pude agregar esa foto.', 'ojo'); return; }
    poner('video');
    const ins = await operar('insertar_fuente', [m.fuente]);
    if (ins) {
      avisar('Se puso la foto en el video, al final. «Deshacer» (Ctrl+Z) la saca.', 'info');
      const res = ins.resultado || {};
      if (typeof res.inicio === 'number') {
        // la línea de tiempo se rehace cuando llegan los datos de la foto nueva: se espera a que el cursor pueda caer en ella
        for (let i = 0; i < 50 && fidDe(cuadroDe(res.inicio + 0.001)) !== m.fuente; i++) await new Promise((r) => setTimeout(r, 100));
        irA(cuadroDe(res.inicio + 0.001), ANCHO_NITIDO);
      }
    }
  }

  function pintarBotones() {
    pintarModo();
    const fotos = document.body.classList.contains('modo-fotos');
    const hayVideo = typeof S !== 'undefined' && !!(S.proy && !S.soloAudio);
    $('btn-usar-en-video').hidden = !(fotos && hayVideo);
    $('btn-usar-en-video').disabled = !estadoFoto.hay;
    $('btn-cuadro-fotos').hidden = !(hayModo && !fotos && hayVideo);
  }
  let hayModo = false;
  setInterval(pintarBotones, 400);                       // el proyecto cambia en muchos lados: se mira de vez en cuando, sin engancharse a todos
  $('btn-cuadro-fotos').addEventListener('click', () => { editarEnFotos(); $('btn-cuadro-fotos').blur(); });
  $('btn-usar-en-video').addEventListener('click', () => { usarEnVideo(); $('btn-usar-en-video').blur(); });

  window.Modo = { poner, abrirFoto, actual: () => (document.body.classList.contains('modo-fotos') ? 'fotos' : 'video') };
})();
