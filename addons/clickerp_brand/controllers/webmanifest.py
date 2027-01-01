"""Nama, ikon, dan warna ClickERP saat dipasang sebagai aplikasi di ponsel atau komputer."""
import json

from odoo import http

from odoo.addons.web.controllers import webmanifest

ICON = 'clickerp_brand/static/img/ikon-%s.png'
# Warna utama tema (--ck-primary-strong) untuk bilah atas, dan putih di belakang ikon saat aplikasinya dibuka.
BRAND = {'theme_color': '#6552c8', 'background_color': '#ffffff'}


class WebManifest(webmanifest.WebManifest):

    def _icon_path(self):
        return ICON % '192x192'

    def _get_webmanifest(self):
        icons = [{'src': '/' + ICON % size, 'sizes': size, 'type': 'image/png'} for size in ('192x192', '512x512')]
        return {**super()._get_webmanifest(), **BRAND, 'icons': icons}

    @http.route()
    def scoped_app_manifest(self, app_id, path, app_name=''):
        response = super().scoped_app_manifest(app_id, path, app_name=app_name)
        response.data = json.dumps({**json.loads(response.data), **BRAND})
        return response
