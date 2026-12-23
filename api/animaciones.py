# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La API: las animaciones Lottie del efecto «Animación encima».

La página las dibuja (web/animacion.js, con lottie-web): en el visor mientras se edita y, antes de exportar, cuadro por cuadro
para mandarlos acá. El archivo que eligió la persona nunca llega a la página tal cual: llega lo que revisó y volvió a escribir
motor/lottie.py. Y lo que vuelve de la página (los cuadros dibujados) lo revisa motor/animaciones.py antes de guardarlo."""
from api.base import *  # noqa: F401,F403


class AnimacionesAPI:
    def animacion_efecto(self, cid, eid):
        """La animación del efecto «Animación encima» `eid` del clip `cid`, revisada, para que la página la dibuje:
        {huella, texto, ancho, alto, fps, cuadros, paso, nombre, avisos}. `texto` es el JSON ya revisado; `paso`, cada cuántos
        cuadros se toma uno al exportar (más de 1 solo en animaciones muy largas). Solo sirve la del efecto de ESE clip del
        proyecto abierto (igual que imagen_efecto; la barrera de seguridad es el token, no esto)."""
        if not (isinstance(cid, str) and isinstance(eid, str)):
            return {'error': 'Pedido no válido.'}
        if animaciones_mod is None:
            return {'error': 'Esta instalación de Moviola no puede mostrar animaciones.'}
        with self._lock_proyecto:
            p = self.proyecto
            if p is None:
                return {'error': 'No hay un proyecto abierto.'}
            try:
                _, c = p.clip(cid)
            except Exception:
                return {'error': 'Ese clip ya no existe.'}
            e = next((x for x in c.get('efectos', []) if x.get('id') == eid), None)
            ruta = (e or {}).get('params', {}).get('archivo', '') if e and e.get('tipo') == 'animacion' else ''
        if not ruta:
            return {'error': 'Ese efecto no tiene animación.'}
        try:
            info = animaciones_mod.leer(ruta)
        except animaciones_mod.ErrorLottie as err:
            _registrar('animacion %s: %s' % (os.path.basename(ruta), err.detalle))
            return {'error': str(err)}
        total = animaciones_mod.cuadros_de(info)
        return {'huella': info['huella'], 'texto': info['texto'], 'ancho': info['ancho'], 'alto': info['alto'], 'fps': info['fps'],
                'cuadros': total, 'paso': max(1, -(-total // animaciones_mod.limites()['cuadros'])),
                'nombre': info['nombre'], 'avisos': list(info['avisos'])}

    def _animaciones_que_faltan(self, copia, formato, referencia=None):
        """Las animaciones de `copia` que todavía no están dibujadas al tamaño que pide una exportación en `formato`:
        [{cid, eid, huella, nombre, ancho, alto, cuadros, paso, fps}]. Para cada una queda abierto el pedido donde la página va a
        mandar los cuadros (animacion_cuadro). Lo que no se puede resolver acá (un archivo que falta, una animación que ya no
        pasa la revisión) no se anota: lo dice el exportador con su mensaje."""
        if animaciones_mod is None or exportar_mod is None or not animaciones_mod.de_un_proyecto(copia, 0):
            return []
        try:
            dims = exportar_mod.tamano_de_salida(copia, formato, referencia)
        except Exception as e:
            _registrar('animaciones: no pude saber el tamaño de salida: ' + repr(e))
            return []
        if not dims:
            return []
        faltan = []
        for uso in sorted(animaciones_mod.de_un_proyecto(copia, dims[0], dims[1]), key=lambda u: -u['ancho']):
            try:
                info = animaciones_mod.leer(uso['ruta'])
                plan = animaciones_mod.medidas(info, uso['ancho'])
                # una serie más ancha (guardada, o que ya se va a dibujar por otro efecto) sirve también para este
                if animaciones_mod.buscar(info['huella'], plan) is not None:
                    continue
                if any(f['huella'] == info['huella'] and f['ancho'] >= plan['ancho'] and f['paso'] <= plan['paso'] for f in faltan):
                    continue
                animaciones_mod.pedir(info, plan)
            except animaciones_mod.ErrorLottie as err:
                _registrar('animacion %s: %s' % (os.path.basename(uso['ruta']), err.detalle or err))
                continue
            except OSError as err:
                _registrar('animaciones: no pude abrir el lugar para los cuadros: ' + repr(err))
                continue
            faltan.append(dict(plan, cid=uso['cid'], eid=uso['eid'], huella=info['huella'], nombre=info['nombre']))
        return faltan

    def animacion_cuadro(self, huella, ancho, n, png):
        """Un cuadro dibujado por la página (PNG en base64) de una serie que pidió una exportación. {faltan: cuántos quedan}."""
        if animaciones_mod is None:
            return {'error': 'Esta instalación de Moviola no puede mostrar animaciones.'}
        try:
            return {'faltan': animaciones_mod.guardar_cuadro(huella, ancho, n, png)}
        except animaciones_mod.ErrorLottie as err:
            _registrar('animacion, cuadro %r: %s' % (n, err.detalle or err))
            return {'error': str(err)}

    def animacion_soltar(self, huella, ancho):
        """La página dejó de dibujar esa serie (se canceló, falló): se tira lo que había llegado."""
        if animaciones_mod is not None and isinstance(huella, str) and type(ancho) is int:
            animaciones_mod.soltar(huella, ancho)
        return {'ok': True}
