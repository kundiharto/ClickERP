"""Penyedia AI yang dapat diganti. Kunci tidak pernah dicatat ke log."""
import logging

import requests

_logger = logging.getLogger(__name__)


class AiProviderError(Exception):
    """Galat dari penyedia AI dengan pesan aman ditampilkan ke pengguna."""


class AnthropicProvider:
    URL = 'https://api.anthropic.com/v1/messages'
    VERSION = '2023-06-01'

    def __init__(self, api_key, model):
        self._api_key = api_key
        self.model = model

    def complete(self, system, messages, tools, max_tokens=2048):
        try:
            resp = requests.post(
                self.URL,
                headers={
                    'x-api-key': self._api_key,
                    'anthropic-version': self.VERSION,
                    'content-type': 'application/json',
                },
                json={
                    'model': self.model,
                    'max_tokens': max_tokens,
                    'system': system,
                    'tools': tools,
                    'messages': messages,
                },
                timeout=90,
            )
        except requests.RequestException as exc:
            _logger.warning('Penyedia AI tidak terjangkau: %s', type(exc).__name__)
            raise AiProviderError('Penyedia AI tidak dapat dihubungi. Periksa koneksi internet server.') from exc
        if resp.status_code != 200:
            _logger.warning('Penyedia AI menolak permintaan: HTTP %s', resp.status_code)
            hint = {401: 'Kunci API ditolak.', 404: 'Model tidak ditemukan.', 429: 'Batas pemakaian tercapai.'}.get(
                resp.status_code, 'Permintaan ditolak.')
            raise AiProviderError(f'Penyedia AI menjawab HTTP {resp.status_code}. {hint}')
        data = resp.json()
        return {'content': data.get('content', []), 'stop_reason': data.get('stop_reason')}


class ScriptedProvider:
    """Penyedia tiruan untuk tes: memutar jawaban yang sudah ditentukan."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def complete(self, system, messages, tools, max_tokens=2048):
        self.calls.append({'system': system, 'messages': messages, 'tools': tools})
        if not self.script:
            raise AiProviderError('Skrip tes habis.')
        return self.script.pop(0)
