/* Moviola
 * Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
 */
/* ============================================================
   Moviola — la franja de herramientas se adapta al lugar que hay (fase 20).
   No usa cortes fijos por resolución: mide si los botones entran en la franja y, si no, les va sacando el rótulo de a
   tandas, de lo menos necesario a lo más. Así anda igual en el TV de 1360×768, en una ventana sin maximizar o con la
   escala de Windows en 125 % o 150 % (que achica los píxeles que ve la página).
   Orden: 1) los de ícono conocido (sacar marcas, deshacer, rehacer); 2) medidores; 3) marcar y cortar; 4) Fotos;
   5) los dos de borrar; 6) todos.
   Si ni con íconos entra, la franja se desplaza de costado.
   ============================================================ */
'use strict';

const franja = {
  mesa: document.querySelector('.mesa'),
  caja: $('edicion'),
  botones: $('herramientas'),
  tandas: [
    ['btn-limpiar-marcas', 'btn-deshacer', 'btn-rehacer'],
    ['btn-medidores'],
    ['btn-entrada', 'btn-salida', 'btn-dividir', 'btn-recortar'],
    ['btn-cuadro-fotos'],
    ['btn-borrar', 'btn-negro'],               // juntos: solo el ícono no dice en qué se diferencian
    null                                      // null: todos los que quedan
  ],
  nivel: -1,
  pedido: 0
};

function plegarFranja(nivel) {
  const todos = [...franja.botones.querySelectorAll('.herr')];
  const plegar = new Set();
  for (let i = 0; i < nivel; i++) {
    const t = franja.tandas[i];
    (t ? t.map((id) => $(id)).filter(Boolean) : todos).forEach((b) => plegar.add(b));
  }
  todos.forEach((b) => b.classList.toggle('herr--solo-icono', plegar.has(b)));
  franja.caja.dataset.plegado = String(nivel);
}

function sobraEnFranja() { return franja.botones.scrollWidth - franja.caja.clientWidth; }

function ajustarFranja() {
  franja.pedido = 0;
  if (!franja.caja || franja.caja.hidden || !franja.caja.offsetParent) return;
  let nivel = 0;
  plegarFranja(0);
  while (sobraEnFranja() > 1 && nivel < franja.tandas.length) plegarFranja(++nivel);
  franja.nivel = nivel;
  marcarMasEnFranja();
}

// ¿La franja sigue hacia la derecha? Con el dedo se desliza, y la flecha del borde (estilo.css) avisa mientras queda más
function marcarMasEnFranja() {
  if (!franja.caja) return;
  const mas = franja.caja.scrollLeft + franja.caja.clientWidth < franja.caja.scrollWidth - 2;
  franja.caja.dataset.mas = mas ? '1' : '0';
}

function pedirAjusteFranja() {
  if (!franja.pedido) franja.pedido = requestAnimationFrame(ajustarFranja);
}

// En el teléfono (estilo.css) la franja es una grilla: cuatro herramientas y «Más». Quien abre el resto lo encuentra abierto la próxima vez.
function abrirHerramientas(abierta) {
  const boton = $('btn-mas-herr');
  franja.botones.classList.toggle('abierta', abierta);
  boton.setAttribute('aria-expanded', String(abierta));
  $('btn-mas-herr-txt').textContent = abierta ? 'Menos' : 'Más';
}

if (franja.mesa && franja.caja) {
  let abierta = false;
  try { abierta = localStorage.getItem('herramientas-abiertas') === '1'; } catch (e) { /* sin almacenamiento: empieza cerrada */ }
  abrirHerramientas(abierta);
  $('btn-mas-herr').addEventListener('click', () => {
    const ahora = !franja.botones.classList.contains('abierta');
    abrirHerramientas(ahora);
    try { localStorage.setItem('herramientas-abiertas', ahora ? '1' : '0'); } catch (e) { /* ídem */ }
  });
  // la mesa cambia de tamaño con la ventana, y de alto cuando la franja aparece (al abrir un proyecto)
  if (typeof ResizeObserver === 'function') new ResizeObserver(pedirAjusteFranja).observe(franja.mesa);
  window.addEventListener('resize', pedirAjusteFranja);
  franja.caja.addEventListener('scroll', marcarMasEnFranja, { passive: true });
  // un rótulo que cambia (Borrar → Borrar tramo) puede hacer que deje de entrar
  new MutationObserver(pedirAjusteFranja).observe(franja.botones, { subtree: true, characterData: true, childList: true });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(pedirAjusteFranja);
  pedirAjusteFranja();
}
