import logging

from .base import PlaceLookupProvider, PlaceProviderError, http_request

_logger = logging.getLogger(__name__)
DEFAULT_BASE = 'https://places.googleapis.com'
# Minimal & sengaja: telepon (internationalPhoneNumber) ditagih SKU Enterprise — buang dari mask bila tak perlu.
DEFAULT_FIELD_MASK = 'id,displayName,formattedAddress,addressComponents,location,internationalPhoneNumber'


class GooglePlacesProvider(PlaceLookupProvider):
    """Places API (New): POST {base}/v1/places:autocomplete ; GET {base}/v1/places/{id}?sessionToken=…
    Header: X-Goog-Api-Key (+ X-Goog-FieldMask; WAJIB untuk details)."""
    name = 'google_places'

    def __init__(self, api_key, http, base_url=DEFAULT_BASE, field_mask=DEFAULT_FIELD_MASK, timeout=5):
        self._key = api_key
        self._http = http
        self.base_url = (base_url or DEFAULT_BASE).rstrip('/')
        self.field_mask = field_mask or DEFAULT_FIELD_MASK
        self.timeout = timeout

    def _headers(self, mask=None):
        h = {'X-Goog-Api-Key': self._key, 'Content-Type': 'application/json'}
        if mask:
            h['X-Goog-FieldMask'] = mask
        return h

    def autocomplete(self, query, session_token, country_code='ID'):
        if not self._key:
            raise PlaceProviderError('no_config', 'Kunci API Google Places belum diisi.')
        body = {'input': query, 'sessionToken': session_token, 'languageCode': 'id'}
        if country_code:
            body['includedRegionCodes'] = [country_code.lower()]
        data = http_request(self._http, 'POST', f'{self.base_url}/v1/places:autocomplete', timeout=self.timeout,
                            headers=self._headers('suggestions.placePrediction.placeId,suggestions.placePrediction.text.text,'
                                                  'suggestions.placePrediction.structuredFormat'), json=body)
        out = []
        for s in (data.get('suggestions') or []):
            p = s.get('placePrediction') or {}
            pid = p.get('placeId') or (p.get('place') or '').replace('places/', '')
            if not pid:
                continue
            sf = p.get('structuredFormat') or {}
            out.append({'place_id': pid, 'primary_text': (sf.get('mainText') or {}).get('text') or (p.get('text') or {}).get('text', ''),
                        'secondary_text': (sf.get('secondaryText') or {}).get('text', ''),
                        'description': (p.get('text') or {}).get('text', '')})
        return out

    def get_details(self, place_id, session_token):
        if not self._key:
            raise PlaceProviderError('no_config', 'Kunci API Google Places belum diisi.')
        data = http_request(self._http, 'GET', f'{self.base_url}/v1/places/{place_id}', timeout=self.timeout,
                            headers=self._headers(self.field_mask), params={'sessionToken': session_token, 'languageCode': 'id'})
        comps = {}
        for c in data.get('addressComponents') or []:
            types = c.get('types') or []
            text = c.get('longText') or c.get('shortText') or ''
            for t, key in (('route', 'street'), ('street_number', 'number'), ('administrative_area_level_4', 'subdistrict'),
                           ('administrative_area_level_3', 'district'), ('administrative_area_level_2', 'city'),
                           ('administrative_area_level_1', 'state'), ('postal_code', 'zip')):
                if t in types:
                    comps[key] = text
            if 'country' in types:
                comps['country_code'] = c.get('shortText') or ''
        loc = data.get('location') or {}
        return {'place_id': data.get('id') or place_id, 'provider': self.name,
                'name': (data.get('displayName') or {}).get('text', ''), 'formatted_address': data.get('formattedAddress', ''),
                'components': comps, 'phone': data.get('internationalPhoneNumber') or data.get('nationalPhoneNumber') or '',
                'lat': loc.get('latitude'), 'lng': loc.get('longitude')}
