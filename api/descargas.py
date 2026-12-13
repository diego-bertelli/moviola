# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
"""La API: bajar un video de YouTube (con yt-dlp). Se movió de app.py sin cambios (fase D del plan)."""
from api.base import *  # noqa: F401,F403


class DescargasAPI:
    # --- bajar un video de YouTube (con el yt-dlp que ya este instalado: ver motor/descargas.py) ---

    def _carpeta_descargas(self):
        return os.environ.get('MOVIOLA_DESCARGAS') or descargas_mod.carpeta_por_defecto()

    def _carpeta_descargas_audio(self):
        """En el teléfono el audio va a «Música» (la carpeta de videos no lo admite); en el resto, con los videos."""
        return os.environ.get('MOVIOLA_DESCARGAS_AUDIO') or self._carpeta_descargas()

    def descarga_herramienta(self):
        """Si esta PC puede bajar videos (yt-dlp instalado), con el motivo si no, las calidades y la carpeta donde se guardan."""
        if descargas_mod is None:
            return {'error': 'La descarga de videos no está disponible.'}
        e = descargas_mod.estado()
        e['calidades'] = [{'valor': k, 'nombre': v[0]} for k, v in descargas_mod.CALIDADES.items()]
        e['carpeta'] = self._carpeta_descargas()
        e['carpeta_audio'] = self._carpeta_descargas_audio()
        return e

    def descargar_iniciar(self, url, calidad='1080', tengo_derecho=False):
        """Baja UN video de YouTube en segundo plano. Exige que la persona haya confirmado que tiene derecho a usarlo."""
        if descargas_mod is None:
            return {'error': 'La descarga de videos no está disponible.'}
        if tengo_derecho is not True:
            return {'error': 'Antes de bajarlo tenés que confirmar que tenés derecho a usar ese video.'}
        if not descargas_mod.estado()['disponible']:
            return {'error': descargas_mod.estado()['motivo']}
        try:
            limpia = descargas_mod.validar_url(url)
        except descargas_mod.ErrorDescarga as e:
            return {'error': str(e)}
        if calidad not in descargas_mod.CALIDADES:
            return {'error': 'Esa calidad no está en la lista.'}
        return self.tr_descarga.iniciar(self._descargar, limpia, calidad) or {'ok': True}

    def _descargar(self, trabajo, evento, url, calidad):
        carpeta = self._carpeta_descargas_audio() if calidad == 'audio' else self._carpeta_descargas()
        r = descargas_mod.descargar(url, carpeta, calidad, evento, trabajo.avance)
        self._ultima_descarga = r['archivo']
        avisar_a_la_galeria(r['archivo'])
        return {'archivo': r['archivo'], 'nombre': r['nombre'], 'es_audio': calidad == 'audio'}

    def descargar_estado(self):
        return self.tr_descarga.estado()

    def descargar_cancelar(self):
        return self.tr_descarga.cancelar()

    def descarga_mostrar(self):
        """Abre el explorador con el ULTIMO video bajado seleccionado (no recibe ninguna ruta de la interfaz)."""
        ruta = self._ultima_descarga
        if not ruta or not os.path.isfile(ruta):
            return {'error': 'No encuentro el archivo bajado.'}
        try:
            abrir_con_el_sistema(ruta, seleccionar=True)
            return {'ok': True}
        except Exception as e:
            _registrar('mostrar descarga fallo: ' + repr(e))
            return {'error': 'No pude abrir la carpeta.'}
