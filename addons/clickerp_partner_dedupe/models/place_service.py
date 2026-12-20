import logging
import threading
import time
from collections import defaultdict, deque

import requests

from odoo import api, models

from ..services import normalizer as nz
from ..services.place_providers import GooglePlacesProvider, OsmPhotonProvider, PlaceProviderError, SessionTokenStore

_logger = logging.getLogger(__name__)
PARAM = 'clickerp_dedupe.'
_TOKENS = SessionTokenStore()
_HITS = defaultdict(deque)       # uid → cap waktu panggilan (jendela 60 detik)
_PROVIDERS = {}                  # (nama, url) → instans (Photon menahan cache TTL pendek)
_LOCK = threading.Lock()
MESSAGES = {
    'no_config': 'Lookup Maps belum dikonfigurasi. Isi data secara manual.',
    'rate_limited': 'Terlalu banyak pencarian atau kuota penyedia habis. Isi manual atau coba lagi sebentar.',
    'timeout': 'Layanan peta tidak merespons. Isi data secara manual.',
    'http_error': 'Layanan peta sedang bermasalah. Isi data secara manual.',
    'bad_response': 'Respons layanan peta tidak valid. Isi data secara manual.',
    'expired': 'Hasil pencarian kedaluwarsa. Cari ulang.',
}
DISCLAIMER = 'Pastikan nama sesuai legalitas NPWP/Faktur Pajak dan pilih tipe alamat yang tepat.'


class PartnerPlaceService(models.AbstractModel):
    _name = 'partner.place.service'
    _description = 'Lookup perusahaan online (opsional, BYOK) — default nonaktif'

    @api.model
    def _settings(self):
        P = self.env['ir.config_parameter'].sudo()
        return {
            'provider': P.get_str(PARAM + 'place_provider', 'none'),
            'api_key': P.get_str(PARAM + 'google_places_api_key'),
            'google_base_url': P.get_str(PARAM + 'google_places_base_url'),
            'field_mask': P.get_str(PARAM + 'google_places_field_mask'),
            'photon_url': P.get_str(PARAM + 'osm_photon_url'),
            'country': (P.get_str(PARAM + 'place_default_country') or 'ID').upper(),
            'timeout': max(1, P.get_int(PARAM + 'place_timeout', 5)),
            'rate_limit': P.get_int(PARAM + 'place_rate_limit', 20),
        }

    @api.model
    def public_config(self):
        """Aman untuk klien: tidak pernah memuat API key."""
        s = self._settings()
        usable = s['provider'] == 'google_places' and bool(s['api_key']) or s['provider'] == 'osm_photon' and bool(s['photon_url'])
        return {'provider': s['provider'] if usable else 'none', 'enabled': bool(usable), 'country': s['country'],
                'disclaimer': DISCLAIMER, 'min_chars': 3}

    @api.model
    def _provider(self, s=None, http=None):
        s = s or self._settings()
        http = http or requests
        if s['provider'] == 'google_places' and s['api_key']:
            return GooglePlacesProvider(s['api_key'], http, s['google_base_url'], s['field_mask'], s['timeout'])
        if s['provider'] == 'osm_photon' and s['photon_url']:
            key = ('photon', s['photon_url'])
            with _LOCK:
                if key not in _PROVIDERS:
                    _PROVIDERS[key] = OsmPhotonProvider(s['photon_url'], http, s['timeout'])
                prov = _PROVIDERS[key]
                prov.timeout = s['timeout']
            return prov
        return None

    @api.model
    def _rate_ok(self, s):
        limit = s['rate_limit']
        if limit <= 0:
            return True
        now = time.monotonic()
        with _LOCK:
            q = _HITS[self.env.uid]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    @api.model
    def _fail(self, code, token=''):
        return {'ok': False, 'error': code, 'message': MESSAGES.get(code, MESSAGES['http_error']), 'results': [], 'manual': True}

    @api.model
    def autocomplete(self, query, http=None):
        s = self._settings()
        prov = self._provider(s, http)
        q = (query or '').strip()
        if not prov:
            return self._fail('no_config')
        if len(q) < 3:
            return {'ok': True, 'results': [], 'message': ''}
        if not self._rate_ok(s):
            return self._fail('rate_limited')
        token = _TOKENS.get(self.env.uid)
        try:
            results = prov.autocomplete(q, token, s['country'])
        except PlaceProviderError as e:
            _logger.info('Place autocomplete gagal: %s', e.code)  # tanpa query/kunci/payload
            return self._fail(e.code)
        return {'ok': True, 'results': results, 'message': ''}

    @api.model
    def details(self, place_id, http=None):
        s = self._settings()
        prov = self._provider(s, http)
        if not prov or not place_id:
            return self._fail('no_config')
        if not self._rate_ok(s):
            return self._fail('rate_limited')
        token = _TOKENS.get(self.env.uid)
        try:
            d = prov.get_details(place_id, token)
        except PlaceProviderError as e:
            _logger.info('Place details gagal: %s', e.code)
            return self._fail(e.code)
        _TOKENS.rotate(self.env.uid)  # satu sesi berakhir di details
        return {'ok': True, 'draft': self._to_draft(d, s), 'disclaimer': DISCLAIMER}

    @api.model
    def _to_draft(self, d, s):
        """Detail penyedia → DRAF nilai form (dikonfirmasi user). Tidak ada yang ditulis ke database di sini."""
        c = d.get('components') or {}
        street = c.get('street', '')
        if c.get('number') and street:
            street = f"{street} No. {c['number']}"
        e164 = nz.normalize_phone_e164(d.get('phone'), s['country']) if d.get('phone') else ''
        draft = {'name': d.get('name', ''), 'street': street, 'zip': c.get('zip', ''), 'city': c.get('city', ''),
                 'phone': e164 or d.get('phone', ''), 'external_place_id': d['place_id'], 'external_place_provider': d['provider'],
                 'lat': d.get('lat'), 'lng': d.get('lng')}
        draft['address_status'] = 'needs_review'
        addr = self.env.get('clickerp.address.service')
        if addr is not None and d.get('formatted_address'):
            try:  # integrasi opsional dengan Mesin Alamat (bila terpasang)
                parsed = addr.parse_raw_address(d['formatted_address'])
                v = parsed['values']
                for src, dst in (('state_id', 'state_id'), ('city_id', 'city_id'), ('country_id', 'country_id'),
                                 ('district_id', 'clickerp_district_id'), ('subdistrict_id', 'clickerp_subdistrict_id'),
                                 ('rt', 'clickerp_rt'), ('rw', 'clickerp_rw')):
                    if v.get(src):
                        draft[dst] = v[src]
                complete = parsed['level'] == 'high' and not parsed['unmatched'] and 'clickerp_district_id' in draft \
                    and 'clickerp_subdistrict_id' in draft
                draft['address_status'] = 'needs_review'  # kecamatan/kelurahan tak pasti → tinjau
                draft['address_match'] = {'level': parsed['level'], 'unmatched': parsed['unmatched'], 'complete': complete}
            except Exception:  # noqa: BLE001 - mapping gagal tidak boleh memblokir input manual
                _logger.info('Pemetaan ke Mesin Alamat gagal; draf dikirim apa adanya.')
        return draft
