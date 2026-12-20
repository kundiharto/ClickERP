"""Kontrak adapter lookup perusahaan online. Tanpa ORM; HTTP bisa disuntik agar mudah dites."""


class PlaceProviderError(Exception):
    """code: no_config | rate_limited | timeout | http_error | bad_response | expired.
    Pesan TIDAK boleh memuat API key atau payload mentah penyedia."""

    def __init__(self, code, message=''):
        super().__init__(message or code)
        self.code = code
        self.message = message or code


class PlaceLookupProvider:
    name = 'none'

    def autocomplete(self, query, session_token, country_code='ID'):
        """→ list[{place_id, primary_text, secondary_text, description}]"""
        raise NotImplementedError

    def get_details(self, place_id, session_token):
        """→ {place_id, provider, name, formatted_address, components{street,subdistrict,district,city,state,zip,country_code},
        phone, lat, lng}. Hanya untuk DRAF yang dikonfirmasi user — jangan disimpan selain place_id."""
        raise NotImplementedError


def http_request(http, method, url, *, timeout, **kw):
    """Bungkus HTTP: terjemahkan timeout/429/5xx menjadi PlaceProviderError tanpa membocorkan URL/header."""
    try:
        resp = http.request(method, url, timeout=timeout, **kw)
    except Exception as e:  # noqa: BLE001 - requests.Timeout/ConnectionError dll.
        name = type(e).__name__
        raise PlaceProviderError('timeout' if 'Timeout' in name else 'http_error', 'Layanan peta tidak merespons.') from None
    status = getattr(resp, 'status_code', 0)
    if status == 429:
        raise PlaceProviderError('rate_limited', 'Kuota layanan peta habis; coba lagi sebentar lagi.')
    if status in (401, 403):
        raise PlaceProviderError('no_config', 'Kunci API ditolak penyedia.')
    if status >= 400:
        raise PlaceProviderError('http_error', f'Layanan peta mengembalikan status {status}.')
    try:
        return resp.json()
    except Exception:  # noqa: BLE001
        raise PlaceProviderError('bad_response', 'Respons layanan peta tidak valid.') from None
