import threading
import time

from .base import PlaceLookupProvider, PlaceProviderError, http_request


class OsmPhotonProvider(PlaceLookupProvider):
    """Photon self-hosted: GET {url}/api?q=…&limit=5&lang=id → GeoJSON. Photon tidak punya endpoint details terpisah,
    jadi hasil autocomplete ditahan sebentar (TTL pendek) dan dipakai untuk get_details."""
    name = 'osm_photon'

    def __init__(self, base_url, http, timeout=5, ttl=300, clock=time.monotonic):
        self.base_url = (base_url or '').rstrip('/')
        self._http, self.timeout, self._ttl, self._clock = http, timeout, ttl, clock
        self._seen, self._lock = {}, threading.Lock()

    @staticmethod
    def _pid(props):
        t = (props.get('osm_type') or '')[:1].upper()
        return f"{t}{props.get('osm_id')}" if t and props.get('osm_id') is not None else ''

    def autocomplete(self, query, session_token, country_code='ID'):
        if not self.base_url:
            raise PlaceProviderError('no_config', 'URL Photon belum diisi.')
        data = http_request(self._http, 'GET', f'{self.base_url}/api', timeout=self.timeout,
                            params={'q': query, 'limit': 5, 'lang': 'id'})
        out, now = [], self._clock()
        for f in data.get('features') or []:
            p = f.get('properties') or {}
            if country_code and p.get('countrycode') and p['countrycode'].upper() != country_code.upper():
                continue
            pid = self._pid(p)
            if not pid:
                continue
            sec = ', '.join(x for x in (p.get('street'), p.get('district') or p.get('county'), p.get('city'), p.get('state')) if x)
            with self._lock:
                self._seen = {k: v for k, v in self._seen.items() if now - v[1] < self._ttl}
                self._seen[pid] = (f, now)
            out.append({'place_id': pid, 'primary_text': p.get('name') or p.get('street') or '', 'secondary_text': sec,
                        'description': ', '.join(x for x in (p.get('name'), sec) if x)})
        return out

    def get_details(self, place_id, session_token):
        with self._lock:
            hit = self._seen.get(place_id)
        if not hit or self._clock() - hit[1] > self._ttl:
            raise PlaceProviderError('expired', 'Hasil pencarian kedaluwarsa; cari ulang.')
        f = hit[0]
        p = f.get('properties') or {}
        coords = (f.get('geometry') or {}).get('coordinates') or [None, None]
        street = ' '.join(x for x in (p.get('street'), p.get('housenumber') and f"No. {p['housenumber']}") if x)
        return {'place_id': place_id, 'provider': self.name, 'name': p.get('name') or '', 'formatted_address': ', '.join(
            x for x in (street, p.get('district'), p.get('city'), p.get('state'), p.get('postcode')) if x),
            'components': {'street': street, 'subdistrict': p.get('locality') or '', 'district': p.get('district') or '',
                           'city': p.get('city') or p.get('county') or '', 'state': p.get('state') or '', 'zip': p.get('postcode') or '',
                           'country_code': (p.get('countrycode') or '').upper()},
            'phone': '', 'lat': coords[1], 'lng': coords[0]}
