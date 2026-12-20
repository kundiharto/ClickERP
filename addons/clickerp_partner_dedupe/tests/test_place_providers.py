import logging
import uuid

from odoo.tests import tagged
from odoo.tests.common import BaseCase, TransactionCase

from ..services.place_providers import GooglePlacesProvider, OsmPhotonProvider, PlaceProviderError, SessionTokenStore

SECRET = 'AIza-SECRET-KEY-DO-NOT-LOG'


class FakeResp:
    def __init__(self, status=200, data=None):
        self.status_code, self._data = status, data or {}

    def json(self):
        return self._data


class FakeHttp:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def request(self, method, url, timeout=None, **kw):
        self.calls.append({'method': method, 'url': url, 'timeout': timeout, **kw})
        r = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(r, Exception):
            raise r
        return r


class Timeout(Exception):
    pass


GOOGLE_AC = {'suggestions': [{'placePrediction': {'placeId': 'ChIJabc', 'text': {'text': 'PT Maju, Jakarta'},
                                                  'structuredFormat': {'mainText': {'text': 'PT Maju'}, 'secondaryText': {'text': 'Jakarta'}}}}]}
GOOGLE_DET = {'id': 'ChIJabc', 'displayName': {'text': 'PT Maju'}, 'formattedAddress': 'Jl. Sudirman No. 5, Jakarta 12190',
              'addressComponents': [{'longText': 'Jalan Sudirman', 'types': ['route']}, {'longText': '5', 'types': ['street_number']},
                                    {'longText': 'Jakarta Selatan', 'types': ['administrative_area_level_2']},
                                    {'longText': '12190', 'types': ['postal_code']}, {'longText': 'Indonesia', 'shortText': 'ID', 'types': ['country']}],
              'internationalPhoneNumber': '+62 812-3456-7890', 'location': {'latitude': -6.2, 'longitude': 106.8}}


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe', 'standard')
class TestPlaceProviders(BaseCase):

    def test_session_token_consistent_then_rotated(self):
        store = SessionTokenStore()
        t1 = store.get('u1')
        self.assertEqual(uuid.UUID(t1).version, 4)
        self.assertEqual(store.get('u1'), t1)
        t2 = store.rotate('u1')
        self.assertNotEqual(t1, t2)
        self.assertEqual(store.get('u1'), t2)
        self.assertNotEqual(store.get('u2'), t2)

    def test_google_request_shape(self):
        http = FakeHttp(FakeResp(200, GOOGLE_AC))
        prov = GooglePlacesProvider(SECRET, http, field_mask='id,displayName', timeout=5)
        res = prov.autocomplete('maju', 'tok-1', 'ID')
        call = http.calls[0]
        self.assertEqual((call['method'], call['url']), ('POST', 'https://places.googleapis.com/v1/places:autocomplete'))
        self.assertEqual(call['json']['sessionToken'], 'tok-1')
        self.assertEqual(call['json']['includedRegionCodes'], ['id'])
        self.assertEqual(call['headers']['X-Goog-Api-Key'], SECRET)
        self.assertEqual(res[0]['place_id'], 'ChIJabc')
        http2 = FakeHttp(FakeResp(200, GOOGLE_DET))
        prov = GooglePlacesProvider(SECRET, http2, field_mask='id,displayName,formattedAddress')
        d = prov.get_details('ChIJabc', 'tok-1')
        c = http2.calls[0]
        self.assertEqual((c['method'], c['url']), ('GET', 'https://places.googleapis.com/v1/places/ChIJabc'))
        self.assertEqual(c['headers']['X-Goog-FieldMask'], 'id,displayName,formattedAddress')
        self.assertEqual(c['params']['sessionToken'], 'tok-1')
        self.assertEqual(d['components']['zip'], '12190')
        self.assertEqual(d['name'], 'PT Maju')

    def test_google_errors_are_typed(self):
        for resp, code in ((FakeResp(429), 'rate_limited'), (Timeout('x'), 'timeout'), (FakeResp(500), 'http_error'),
                           (FakeResp(403), 'no_config')):
            prov = GooglePlacesProvider(SECRET, FakeHttp(resp))
            with self.assertRaises(PlaceProviderError) as cm:
                prov.autocomplete('maju', 't')
            self.assertEqual(cm.exception.code, code)
            self.assertNotIn(SECRET, cm.exception.message)
        with self.assertRaises(PlaceProviderError):
            GooglePlacesProvider('', FakeHttp(FakeResp())).autocomplete('maju', 't')

    def test_photon(self):
        feat = {'type': 'Feature', 'geometry': {'coordinates': [106.8, -6.2]},
                'properties': {'osm_id': 42, 'osm_type': 'N', 'name': 'PT Maju', 'street': 'Jl. Sudirman', 'housenumber': '5',
                               'city': 'Jakarta', 'postcode': '12190', 'countrycode': 'ID'}}
        http = FakeHttp(FakeResp(200, {'features': [feat]}))
        prov = OsmPhotonProvider('http://photon.local/', http)
        res = prov.autocomplete('maju', 'ignored', 'ID')
        self.assertEqual(http.calls[0]['url'], 'http://photon.local/api')
        self.assertEqual(res[0]['place_id'], 'N42')
        d = prov.get_details('N42', 'x')
        self.assertEqual(d['components']['zip'], '12190')
        with self.assertRaises(PlaceProviderError):
            prov.get_details('N999', 'x')


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe', 'standard')
class TestPlaceService(TransactionCase):

    def setUp(self):
        super().setUp()
        self.P = self.env['ir.config_parameter'].sudo()
        self.svc = self.env['partner.place.service']

    def _cfg(self, **kw):
        base = {'place_provider': 'google_places', 'google_places_api_key': SECRET, 'place_rate_limit': '0'}
        base.update(kw)
        for k, v in base.items():
            self.P.set_str('clickerp_dedupe.' + k, v)

    def test_default_off_and_no_key_exposed(self):
        self.P.set_str('clickerp_dedupe.place_provider', 'none')
        cfg = self.svc.public_config()
        self.assertFalse(cfg['enabled'])
        self.assertEqual(self.svc.autocomplete('maju')['error'], 'no_config')
        self._cfg()
        cfg = self.svc.public_config()
        self.assertTrue(cfg['enabled'])
        self.assertNotIn(SECRET, str(cfg))
        self._cfg(google_places_api_key='')
        self.assertFalse(self.svc.public_config()['enabled'])  # tombol Maps hilang tanpa kunci

    def test_token_flow_through_service(self):
        self._cfg()
        http = FakeHttp(FakeResp(200, GOOGLE_AC), FakeResp(200, GOOGLE_AC), FakeResp(200, GOOGLE_DET), FakeResp(200, GOOGLE_AC))
        http.responses = [FakeResp(200, GOOGLE_AC), FakeResp(200, GOOGLE_AC), FakeResp(200, GOOGLE_DET), FakeResp(200, GOOGLE_AC)]
        self.svc.autocomplete('maju', http=http)
        self.svc.autocomplete('maju j', http=http)
        det = self.svc.details('ChIJabc', http=http)
        self.svc.autocomplete('baru', http=http)
        t = [c['json']['sessionToken'] if 'json' in c else c['params']['sessionToken'] for c in http.calls]
        self.assertEqual(t[0], t[1])
        self.assertEqual(t[1], t[2])
        self.assertNotEqual(t[2], t[3])  # dirotasi setelah details
        self.assertTrue(det['ok'])
        self.assertEqual(det['draft']['phone'], '+6281234567890')
        self.assertEqual(det['draft']['external_place_id'], 'ChIJabc')
        self.assertEqual(det['draft']['address_status'], 'needs_review')
        self.assertIn('NPWP', det['disclaimer'])

    def test_failures_do_not_block_manual(self):
        self._cfg()
        for resp in (FakeResp(429), Timeout('t'), FakeResp(500)):
            res = self.svc.autocomplete('maju', http=FakeHttp(resp))
            self.assertFalse(res['ok'])
            self.assertTrue(res['manual'])
            self.assertEqual(res['results'], [])
        self.assertFalse(self.svc.details('x', http=FakeHttp(FakeResp(429)))['ok'])

    def test_rate_limit(self):
        self._cfg(place_rate_limit='2')
        http = FakeHttp(FakeResp(200, GOOGLE_AC))
        self.assertTrue(self.svc.autocomplete('maju', http=http)['ok'])
        self.assertTrue(self.svc.autocomplete('maju', http=http)['ok'])
        self.assertEqual(self.svc.autocomplete('maju', http=http)['error'], 'rate_limited')
        self.assertEqual(len(http.calls), 2)

    def test_api_key_never_logged(self):
        self._cfg()

        class Capture(logging.Handler):
            def __init__(s):
                super().__init__(logging.DEBUG)
                s.lines = []

            def emit(s, record):
                s.lines.append(record.getMessage())
        h = Capture()
        root = logging.getLogger()
        old = root.level
        root.addHandler(h)
        root.setLevel(logging.DEBUG)
        try:
            self.svc.autocomplete('maju', http=FakeHttp(Timeout('boom')))
            self.svc.autocomplete('maju', http=FakeHttp(FakeResp(429)))
            self.svc.autocomplete('maju', http=FakeHttp(FakeResp(200, GOOGLE_AC)))
            self.svc.details('ChIJabc', http=FakeHttp(FakeResp(200, GOOGLE_DET)))
        finally:
            root.removeHandler(h)
            root.setLevel(old)
        self.assertTrue(all(SECRET not in line for line in h.lines))
