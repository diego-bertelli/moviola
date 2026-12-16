/* Moviola
   Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
   SPDX-License-Identifier: GPL-3.0-or-later
   Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.

   Los idiomas de la interfaz (ver motor/idiomas.py).

   Moviola está escrita en castellano rioplatense y ese texto es la clave del diccionario. Esta parte mira la página entera
   (MutationObserver) y traduce cada texto que aparece: el del HTML, el que arma el JavaScript y los mensajes que vienen del
   motor. Así el resto del código no cambia. Se traducen los nodos de texto y los atributos title, placeholder, aria-label y
   alt. No se tocan los valores de los campos (lo que escribe la persona) ni el texto de adentro de un [data-sin-traducir]
   (la transcripción, los subtítulos, los nombres de archivo); los atributos de ese elemento sí se traducen.

   Una clave con {} es un molde: «Se encontraron {} silencios» traduce «Se encontraron 8 silencios». En la traducción, {1},
   {2}… eligen cuál dato va (o {} en orden).

   Con MOVIOLA_FALTANTES (pruebas) junta en window.MOVIOLA_FALTANTES los textos que no encontró. */
'use strict';

(function () {
  const cfg = window.MOVIOLA_I18N || { idioma: 'es-AR', textos: {}, lista: [] };
  const exactos = new Map();
  const moldes = [];
  const moldePorClave = new Map();      // para t('Se encontraron {} silencios', n)
  const escapar = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  for (const [clave, valor] of Object.entries(cfg.textos || {})) {
    if (clave.includes('{}')) {
      const re = new RegExp('^' + clave.split('{}').map(escapar).join('([\\s\\S]+?)') + '$');
      moldes.push({ re, valor, largo: clave.length });
      moldePorClave.set(clave, valor);
    } else {
      exactos.set(clave, valor);
    }
  }
  moldes.sort((a, b) => b.largo - a.largo);          // el molde más específico primero
  const activo = exactos.size > 0 || moldes.length > 0;
  const faltantes = cfg.registrar ? new Set() : null;
  const LETRA = /[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2}/;

  // en inglés, chino y japonés los decimales van con punto: «0,5 s» → «0.5 s»
  const conPunto = ['en', 'zh-CN', 'ja'].includes(cfg.idioma);
  // un dato que es una frase conocida (o que encaja en otro molde: «2 cambios de escena») también se traduce
  const dato = (d) => {
    const s = String(d);
    const t = buscar(s, false);
    if (t !== null) return t;
    return conPunto ? s.replace(/(\d),(\d)/g, '$1.$2') : s;
  };

  function rellenar(valor, datos) {
    let i = 0;
    return valor.replace(/\{(\d*)\}/g, (_, n) => {
      const k = n ? Number(n) - 1 : i++;
      return datos[k] !== undefined ? dato(datos[k]) : '';
    });
  }

  /* El texto traducido, o null si no hay traducción. Respeta los espacios de los bordes. */
  function buscar(texto, anotar = true) {
    const limpio = texto.trim().replace(/\s+/g, ' ');         // el HTML parte las frases en renglones con sangría
    if (!limpio || !LETRA.test(limpio)) return null;
    let t = exactos.get(limpio);
    if (t === undefined) {
      for (const m of moldes) {
        const r = m.re.exec(limpio);
        if (r) {
          // los datos de un molde también pueden ser frases conocidas («Apagar {}» con el nombre del efecto)
          t = rellenar(m.valor, r.slice(1));
          break;
        }
      }
    }
    if (t === undefined) {
      if (faltantes && anotar) faltantes.add(limpio);
      return null;
    }
    if (limpio === texto) return t;
    // los espacios de los bordes se respetan: separan el texto de una negrita o un ícono vecino
    return (/^\s/.test(texto) ? ' ' : '') + t + (/\s$/.test(texto) ? ' ' : '');
  }

  /* Para el código que necesita el texto ya traducido (un title armado a mano, un aviso): t('Se encontraron {} silencios', n). */
  window.t = function (texto, ...datos) {
    if (activo && moldePorClave.has(texto)) return rellenar(moldePorClave.get(texto), datos);
    if (activo && exactos.has(texto)) return datos.length ? rellenar(exactos.get(texto), datos) : exactos.get(texto);
    let i = 0;
    /* sin el operador de coalescencia nula: el WebView de un teléfono sin actualizar (Chrome 74 en Android 10) no lo entiende y la página entera deja de cargar */
    const armado = datos.length ? texto.replace(/\{\}/g, () => { const d = datos[i++]; return String(d == null ? '' : d); }) : texto;
    if (!activo) return armado;
    const hallado = buscar(armado);
    return hallado == null ? armado : hallado;
  };
  window.idiomaActual = cfg.idioma;
  window.idiomasDisponibles = cfg.lista || [];
  if (faltantes) {
    window.MOVIOLA_FALTANTES = faltantes;
    // cada tanto, los nuevos van al programa, que los anota en el archivo de MOVIOLA_FALTANTES
    let enviados = 0;
    setInterval(() => {
      if (faltantes.size > enviados && typeof window.llamar === 'function') {
        const nuevos = [...faltantes].slice(enviados);
        enviados = faltantes.size;
        window.llamar('idioma_faltantes', [nuevos]).catch(() => {});
      }
    }, 1500);
  }

  document.documentElement.lang = cfg.idioma;
  if (!activo && !faltantes) return;

  const ATRIBUTOS = ['title', 'placeholder', 'aria-label', 'alt'];
  const SALTAR = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'CODE']);

  function excluido(el) {
    for (let n = el; n; n = n.parentElement) {
      if (SALTAR.has(n.nodeName) || (n.hasAttribute && n.hasAttribute('data-sin-traducir'))) return true;
    }
    return false;
  }

  function texto(nodo) {
    if (!nodo.parentElement || excluido(nodo.parentElement)) return;
    if (nodo.parentElement.nodeName === 'KBD') {
      // una tecla tiene su propia entrada: «Inicio» como tecla es Home (Pos1 en alemán), no la pantalla de inicio
      const tecla = exactos.get('tecla ' + nodo.nodeValue.trim());
      if (tecla !== undefined && tecla !== nodo.nodeValue) nodo.nodeValue = tecla;
      return;
    }
    const t = buscar(nodo.nodeValue);
    if (t !== null && t !== nodo.nodeValue) nodo.nodeValue = t;
  }

  function atributos(el) {
    if (el.parentElement && excluido(el.parentElement)) return;      // [data-sin-traducir] cuida lo de adentro; sus atributos sí van
    for (const a of ATRIBUTOS) {
      const v = el.getAttribute(a);
      if (v) {
        const t = buscar(v);
        if (t !== null && t !== v) el.setAttribute(a, t);
      }
    }
  }

  function arbol(raiz) {
    if (raiz.nodeType === Node.TEXT_NODE) { texto(raiz); return; }
    if (raiz.nodeType !== Node.ELEMENT_NODE) return;
    atributos(raiz);
    if (excluido(raiz)) return;
    const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
      acceptNode: (n) => {
        if (n.nodeType !== Node.ELEMENT_NODE) return NodeFilter.FILTER_ACCEPT;
        if (SALTAR.has(n.nodeName)) return NodeFilter.FILTER_REJECT;
        if (n.hasAttribute('data-sin-traducir')) { atributos(n); return NodeFilter.FILTER_REJECT; }
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (n.nodeType === Node.TEXT_NODE) texto(n); else atributos(n);
    }
  }

  const observador = new MutationObserver((cambios) => {
    for (const c of cambios) {
      if (c.type === 'childList') c.addedNodes.forEach(arbol);
      else if (c.type === 'characterData') texto(c.target);
      else if (c.type === 'attributes' && !(c.target.parentElement && excluido(c.target.parentElement))) {
        const v = c.target.getAttribute(c.attributeName);
        const t = v ? buscar(v) : null;
        if (t !== null && t !== v) c.target.setAttribute(c.attributeName, t);
      }
    }
  });

  function empezar() {
    arbol(document.body);
    const titulo = buscar(document.title);
    if (titulo) document.title = titulo;
    observador.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATRIBUTOS });
  }
  if (document.body) empezar(); else document.addEventListener('DOMContentLoaded', empezar, { once: true });
})();
