"""Penyedia AI yang dapat diganti (BYOK). Kunci tidak pernah dicatat ke log.

Format internal pesan = format Anthropic (blok text/tool_use/tool_result/image/document). Penyedia lain diterjemahkan
oleh adaptor protokol, sehingga seluruh modul ClickERP tidak perlu tahu penyedia apa yang dipakai.
Protokol: `anthropic` (Messages API) dan `openai` (Chat Completions — dipakai OpenAI, Gemini, Mistral, Groq, DeepSeek,
xAI, OpenRouter, Together, Fireworks, Cerebras, Qwen, Moonshot, Azure OpenAI, Ollama, LM Studio, dan server kompatibel lain).
"""
import json
import logging
import os
from urllib.parse import urlparse

import requests

_logger = logging.getLogger(__name__)

TIMEOUT = 90


class AiProviderError(Exception):
    """Galat dari penyedia AI dengan pesan aman ditampilkan ke pengguna."""


# Katalog penyedia. URL dasar dan model bawaan dapat diubah di Pengaturan AI (data katalog ini berasal dari dokumentasi
# publik penyedia dan dapat berubah; periksa dokumentasi penyedia bila ada penolakan).
PROVIDERS = {
    'anthropic': {'label': 'Anthropic (Claude)', 'protocol': 'anthropic', 'base_url': 'https://api.anthropic.com/v1',
                  'env': ['ANTHROPIC_API_KEY'], 'model': 'claude-sonnet-5-5', 'vision': True, 'pdf': True},
    'openai': {'label': 'OpenAI (GPT)', 'protocol': 'openai', 'base_url': 'https://api.openai.com/v1',
               'env': ['OPENAI_API_KEY'], 'model': 'gpt-4.1', 'vision': True, 'pdf': True, 'max_tokens_param': 'max_completion_tokens'},
    'gemini': {'label': 'Google Gemini', 'protocol': 'openai', 'base_url': 'https://generativelanguage.googleapis.com/v1beta/openai',
               'env': ['GEMINI_API_KEY', 'GOOGLE_API_KEY'], 'model': 'gemini-2.5-pro', 'vision': True, 'pdf': False},
    'mistral': {'label': 'Mistral AI', 'protocol': 'openai', 'base_url': 'https://api.mistral.ai/v1',
                'env': ['MISTRAL_API_KEY'], 'model': 'mistral-large-latest', 'vision': True, 'pdf': False},
    'groq': {'label': 'Groq', 'protocol': 'openai', 'base_url': 'https://api.groq.com/openai/v1',
             'env': ['GROQ_API_KEY'], 'model': 'llama-3.3-70b-versatile', 'vision': False, 'pdf': False},
    'deepseek': {'label': 'DeepSeek', 'protocol': 'openai', 'base_url': 'https://api.deepseek.com/v1',
                 'env': ['DEEPSEEK_API_KEY'], 'model': 'deepseek-chat', 'vision': False, 'vision_models': ('deepseek-flash', 'vision'), 'pdf': False},
    'xai': {'label': 'xAI (Grok)', 'protocol': 'openai', 'base_url': 'https://api.x.ai/v1',
            'env': ['XAI_API_KEY'], 'model': 'grok-4', 'vision': True, 'pdf': False},
    'openrouter': {'label': 'OpenRouter (ratusan model)', 'protocol': 'openai', 'base_url': 'https://openrouter.ai/api/v1',
                   'env': ['OPENROUTER_API_KEY'], 'model': 'anthropic/claude-sonnet-4.5', 'vision': True, 'pdf': False,
                   'headers': {'X-Title': 'ClickERP'}},
    'together': {'label': 'Together AI', 'protocol': 'openai', 'base_url': 'https://api.together.xyz/v1',
                 'env': ['TOGETHER_API_KEY'], 'model': 'meta-llama/Llama-3.3-70B-Instruct-Turbo', 'vision': False, 'pdf': False},
    'fireworks': {'label': 'Fireworks AI', 'protocol': 'openai', 'base_url': 'https://api.fireworks.ai/inference/v1',
                  'env': ['FIREWORKS_API_KEY'], 'model': 'accounts/fireworks/models/llama-v3p3-70b-instruct', 'vision': False, 'pdf': False},
    'cerebras': {'label': 'Cerebras', 'protocol': 'openai', 'base_url': 'https://api.cerebras.ai/v1',
                 'env': ['CEREBRAS_API_KEY'], 'model': 'llama-3.3-70b', 'vision': False, 'pdf': False},
    'qwen': {'label': 'Alibaba Qwen (DashScope)', 'protocol': 'openai', 'base_url': 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1',
             'env': ['DASHSCOPE_API_KEY'], 'model': 'qwen-plus', 'vision': False, 'pdf': False},
    'moonshot': {'label': 'Moonshot (Kimi)', 'protocol': 'openai', 'base_url': 'https://api.moonshot.ai/v1',
                 'env': ['MOONSHOT_API_KEY'], 'model': 'kimi-k2-0905-preview', 'vision': False, 'pdf': False},
    'azure_openai': {'label': 'Azure OpenAI', 'protocol': 'openai', 'base_url': '', 'env': ['AZURE_OPENAI_API_KEY'], 'model': '',
                     'vision': True, 'pdf': False, 'azure': True, 'needs_base_url': True, 'max_tokens_param': 'max_completion_tokens'},
    'ollama': {'label': 'Ollama (lokal, tanpa kunci)', 'protocol': 'openai', 'base_url': 'http://host.docker.internal:11434/v1',
               'env': [], 'model': 'llama3.1', 'vision': False, 'pdf': False, 'no_key': True},
    'lmstudio': {'label': 'LM Studio (lokal, tanpa kunci)', 'protocol': 'openai', 'base_url': 'http://host.docker.internal:1234/v1',
                 'env': [], 'model': '', 'vision': False, 'pdf': False, 'no_key': True},
    'custom': {'label': 'Kompatibel OpenAI (URL kustom)', 'protocol': 'openai', 'base_url': '', 'env': ['CLICKERP_AI_CUSTOM_API_KEY'],
               'model': '', 'vision': False, 'pdf': False, 'needs_base_url': True},
}
PROVIDER_SELECTION = [(code, p['label']) for code, p in PROVIDERS.items()]
DEFAULT_PROVIDER = 'anthropic'

_HTTP_HINTS = {400: 'Permintaan tidak dapat diproses (periksa nama model/ukuran masukan).', 401: 'Kunci API ditolak.',
               403: 'Akses ditolak untuk kunci/model ini.', 404: 'Model atau alamat tidak ditemukan.',
               408: 'Penyedia terlalu lama menjawab.', 413: 'Masukan terlalu besar.', 429: 'Batas pemakaian/kuota tercapai.'}


def _http_error(status, label):
    hint = _HTTP_HINTS.get(status) or ('Gangguan di sisi penyedia.' if status >= 500 else 'Permintaan ditolak.')
    return AiProviderError(f'{label} menjawab HTTP {status}. {hint}')


def validate_base_url(url):
    parsed = urlparse(url or '')
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        raise AiProviderError('URL dasar penyedia AI harus diawali http:// atau https://')
    return url.rstrip('/')


class AnthropicProvider:
    VERSION = '2023-06-01'
    code = 'anthropic'
    label = 'Anthropic (Claude)'

    def __init__(self, api_key, model, base_url=None):
        self._api_key = api_key
        self.model = model
        self.URL = (base_url or PROVIDERS['anthropic']['base_url']).rstrip('/') + '/messages'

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


def _to_openai_messages(system, messages, caps):
    """Terjemahkan pesan format Anthropic ke Chat Completions."""
    out = [{'role': 'system', 'content': system}] if system else []
    for msg in messages:
        content = msg.get('content')
        blocks = [{'type': 'text', 'text': content}] if isinstance(content, str) else (content or [])
        if msg['role'] == 'assistant':
            text = ''.join(b.get('text', '') for b in blocks if b.get('type') == 'text')
            calls = [{'id': b['id'], 'type': 'function', 'function': {'name': b['name'], 'arguments': json.dumps(b.get('input') or {}, ensure_ascii=False)}}
                     for b in blocks if b.get('type') == 'tool_use']
            item = {'role': 'assistant', 'content': text or None}
            if calls:
                item['tool_calls'] = calls
            out.append(item)
            continue
        parts = []
        for b in blocks:
            kind = b.get('type')
            if kind == 'tool_result':
                body = b.get('content')
                if isinstance(body, list):
                    body = ''.join(x.get('text', '') for x in body if isinstance(x, dict))
                out.append({'role': 'tool', 'tool_call_id': b.get('tool_use_id'), 'content': str(body if body is not None else '')})
            elif kind == 'text':
                parts.append({'type': 'text', 'text': b.get('text', '')})
            elif kind == 'image':
                if not caps.get('vision'):
                    raise AiProviderError('Penyedia/model ini tidak mendukung gambar. Pilih penyedia dengan dukungan gambar (mis. Claude, GPT, Gemini).')
                src = b.get('source') or {}
                parts.append({'type': 'image_url', 'image_url': {'url': f"data:{src.get('media_type')};base64,{src.get('data')}"}})
            elif kind == 'document':
                if not caps.get('pdf'):
                    raise AiProviderError('Penyedia ini belum mendukung berkas PDF langsung. Pilih Claude atau OpenAI, atau unggah gambar.')
                src = b.get('source') or {}
                parts.append({'type': 'file', 'file': {'filename': 'dokumen.pdf', 'file_data': f"data:{src.get('media_type')};base64,{src.get('data')}"}})
        if parts:
            out.append({'role': 'user', 'content': parts if len(parts) > 1 or parts[0]['type'] != 'text' else parts[0]['text']})
    return out


def _parse_arguments(raw):
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw or '{}')
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


class OpenAICompatProvider:
    """Adaptor Chat Completions (tool calling) untuk semua penyedia berprotokol OpenAI."""

    def __init__(self, code, api_key, model, base_url, api_version=None):
        spec = PROVIDERS.get(code) or PROVIDERS['custom']
        self.code = code
        self.label = spec['label']
        # `vision_models`: penyedia yang hanya sebagian modelnya menerima gambar
        vision = spec.get('vision', False) or any(part in (model or '') for part in spec.get('vision_models', ()))
        self.caps = {'vision': vision, 'pdf': spec.get('pdf', False)}
        self._spec = spec
        self._api_key = api_key
        self.model = model
        self.base_url = validate_base_url(base_url)
        self.api_version = api_version

    def _request(self):
        headers = {'content-type': 'application/json', **(self._spec.get('headers') or {})}
        url = self.base_url + '/chat/completions'
        params = None
        if self._spec.get('azure'):
            if self._api_key:
                headers['api-key'] = self._api_key
            params = {'api-version': self.api_version or '2024-10-21'}
        elif self._api_key:
            headers['authorization'] = f'Bearer {self._api_key}'
        return url, headers, params

    def complete(self, system, messages, tools, max_tokens=2048):
        body = {'model': self.model, 'messages': _to_openai_messages(system, messages, self.caps),
                self._spec.get('max_tokens_param', 'max_tokens'): max_tokens}
        if tools:
            body['tools'] = [{'type': 'function', 'function': {'name': t['name'], 'description': t.get('description', ''),
                                                              'parameters': t.get('input_schema') or {'type': 'object', 'properties': {}}}} for t in tools]
        url, headers, params = self._request()
        try:
            resp = requests.post(url, headers=headers, params=params, json=body, timeout=TIMEOUT)
        except requests.RequestException as exc:
            _logger.warning('Penyedia AI %s tidak terjangkau: %s', self.code, type(exc).__name__)
            raise AiProviderError(f'{self.label} tidak dapat dihubungi. Periksa koneksi/URL penyedia dari server.') from exc
        if resp.status_code != 200:
            _logger.warning('Penyedia AI %s menolak permintaan: HTTP %s', self.code, resp.status_code)
            raise _http_error(resp.status_code, self.label)
        try:
            choice = (resp.json().get('choices') or [{}])[0]
        except ValueError as exc:
            raise AiProviderError(f'{self.label} mengirim jawaban yang tidak terbaca.') from exc
        message = choice.get('message') or {}
        content = []
        if message.get('content'):
            content.append({'type': 'text', 'text': message['content']})
        for call in message.get('tool_calls') or []:
            fn = call.get('function') or {}
            content.append({'type': 'tool_use', 'id': call.get('id') or f"call_{len(content)}", 'name': fn.get('name'),
                            'input': _parse_arguments(fn.get('arguments'))})
        finish = choice.get('finish_reason')
        stop = 'tool_use' if any(b['type'] == 'tool_use' for b in content) else {'length': 'max_tokens'}.get(finish, 'end_turn')
        return {'content': content, 'stop_reason': stop}


def build_provider(code, api_key, model, base_url=None, api_version=None):
    """Bangun penyedia dari konfigurasi. Mengembalikan None bila kunci wajib belum ada."""
    spec = PROVIDERS.get(code)
    if not spec:
        raise AiProviderError('Penyedia AI tidak dikenal.')
    if not api_key and not spec.get('no_key'):
        return None
    model = model or spec['model']
    if not model:
        raise AiProviderError('Isi nama model untuk penyedia ini.')
    if spec['protocol'] == 'anthropic':
        return AnthropicProvider(api_key, model, base_url or None)
    url = base_url or spec['base_url']
    if not url:
        raise AiProviderError('Isi URL dasar untuk penyedia ini.')
    return OpenAICompatProvider(code, api_key, model, url, api_version)


# ---- konfigurasi tersimpan (ir.config_parameter): satu set parameter per penyedia
def param_name(kind, code):
    return f'clickerp_ai.{kind}.{code}'


def env_key(code):
    """Kunci dari variabel lingkungan server (diprioritaskan atas yang tersimpan di database)."""
    for name in (PROVIDERS.get(code) or {}).get('env', []):
        if os.environ.get(name):
            return os.environ[name]
    return ''


def stored_key(icp, code):
    key = icp.get_str(param_name('api_key', code))
    if not key and code == 'anthropic':
        key = icp.get_str('clickerp_ai.api_key')   # kompatibilitas pengaturan lama
    return key


def stored_model(icp, code):
    model = icp.get_str(param_name('model', code))
    if not model and code == 'anthropic':
        model = icp.get_str('clickerp_ai.model')
    return model


def active_provider_code(icp):
    code = icp.get_str('clickerp_ai.provider') or DEFAULT_PROVIDER
    return code if code in PROVIDERS else DEFAULT_PROVIDER


def provider_from_config(icp):
    """Penyedia aktif sesuai pengaturan; None bila AI dimatikan atau kunci belum diisi."""
    if not icp.get_bool('clickerp_ai.enabled', True):
        return None
    code = active_provider_code(icp)
    key = env_key(code) or stored_key(icp, code)
    return build_provider(code, key, stored_model(icp, code), icp.get_str(param_name('base_url', code)) or None,
                          icp.get_str(param_name('api_version', code)) or None)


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
