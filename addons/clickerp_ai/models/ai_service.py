"""Layanan AI terpusat untuk modul-modul ClickERP di luar percakapan asisten.

Semua pemanggilan model AI dari modul lain (urut dokumen, spreadsheet, pemasaran, digitalisasi faktur, dst.)
WAJIB lewat sini agar: (1) tercatat di `clickerp.ai.log` (jenis llm_call/llm_error, tanpa isi percakapan),
(2) tunduk pada batas pemakaian per jam yang sama dengan asisten, dan (3) data pribadi yang mudah dikenali
disamarkan sebelum dikirim ke penyedia AI.
"""
import json
import re
from datetime import timedelta

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import config

from .ai_core import MAX_CALLS_PER_HOUR, NOT_CONFIGURED
from .ai_provider import AiProviderError

# Urutan penting: pola yang lebih spesifik lebih dulu.
PII_PATTERNS = [
    ('[EMAIL]', re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')),
    ('[NPWP]', re.compile(r'\b\d{2}\.\d{3}\.\d{3}\.\d-\d{3}\.\d{3}\b')),
    ('[TELEPON]', re.compile(r'(?<!\d)(?:\+62|62|0)8\d{1,3}[\s\-]?\d{3,4}[\s\-]?\d{2,5}(?!\d)')),
    ('[NOMOR]', re.compile(r'(?<!\d)\d{12,19}(?!\d)')),   # NIK (16), NPWP polos (15-16), kartu (13-19), rekening panjang
]


def redact_text(text):
    """Samarkan email, telepon, NPWP, dan deret angka panjang. Mengembalikan (teks, jumlah penyamaran)."""
    count = 0
    for label, pattern in PII_PATTERNS:
        text, n = pattern.subn(label, text)
        count += n
    return text, count


class AiService(models.AbstractModel):
    _name = 'clickerp.ai.service'
    _description = 'Layanan AI Terpusat'

    @api.model
    def _redact_messages(self, messages):
        total = 0
        clean = []
        for msg in messages:
            content = msg.get('content')
            if isinstance(content, str):
                content, n = redact_text(content)
                total += n
            elif isinstance(content, list):
                blocks = []
                for block in content:
                    if isinstance(block, dict) and block.get('type') == 'text' and isinstance(block.get('text'), str):
                        text, n = redact_text(block['text'])
                        total += n
                        block = dict(block, text=text)
                    blocks.append(block)
                content = blocks
            clean.append(dict(msg, content=content))
        return clean, total

    @api.model
    def _log(self, kind, purpose, meta, result):
        """Catat di transaksi terpisah: log tetap tersimpan walau transaksi pemanggil dibatalkan (mis. UserError)."""
        uid = self.env.uid
        if config['test_enable']:
            # mode uji: satu transaksi bersama (kursor terpisah tidak melihat data uji yang belum di-commit)
            self.env['clickerp.ai.log'].sudo().with_context(log_user_id=uid)._record(None, kind, purpose, meta, result)
            return
        with self.env.registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            env['clickerp.ai.log'].with_context(log_user_id=uid)._record(None, kind, purpose, meta, result)
            env.flush_all()

    @api.model
    def _check_quota(self):
        if self.env.su:
            return
        icp = self.env['ir.config_parameter'].sudo()
        limit = icp.get_int('clickerp_ai.max_calls_per_hour', MAX_CALLS_PER_HOUR)
        since = fields.Datetime.now() - timedelta(hours=1)
        used = self.env['clickerp.ai.log'].sudo().search_count(
            [('user_id', '=', self.env.uid), ('kind', '=', 'llm_call'), ('create_date', '>=', since)])
        if limit and used >= limit:
            raise UserError(self.env._('Batas pemakaian AI per jam tercapai. Coba lagi nanti.'))

    @api.model
    def is_configured(self):
        """True bila AI aktif dan penyedianya sudah diatur; untuk menampilkan atau menyembunyikan tombol AI."""
        return self.env['clickerp.ai.conversation']._get_provider() is not None

    @api.model
    def supports_images(self):
        """True bila penyedia yang aktif menerima gambar; False bila tidak, atau bila AI belum diatur."""
        provider = self.env['clickerp.ai.conversation']._get_provider()
        return provider is not None and bool(getattr(provider, 'caps', {'vision': True}).get('vision'))

    @api.model
    def complete(self, purpose, system, messages, tools=None, max_tokens=2048, redact=None):
        """Panggil model AI. `purpose` (mis. 'documents.ai_sort') dicatat di log. Mengembalikan respons mentah penyedia."""
        provider = self.env['clickerp.ai.conversation']._get_provider()
        if provider is None:
            raise UserError(NOT_CONFIGURED)
        self._check_quota()
        icp = self.env['ir.config_parameter'].sudo()
        if redact is None:
            redact = icp.get_bool('clickerp_ai.redact_pii', True)
        redacted = 0
        if redact:
            messages, redacted = self._redact_messages(messages)
        size = len(json.dumps(messages, ensure_ascii=False, default=str))
        meta = {'chars': size, 'redacted': redacted}
        try:
            resp = provider.complete(system, messages, tools or [], max_tokens=max_tokens)
        except AiProviderError as exc:
            self._log('llm_error', purpose, meta, str(exc))
            raise UserError(str(exc)) from exc
        self._log('llm_call', purpose, meta, resp.get('stop_reason') or '')
        return resp

    @api.model
    def ask_text(self, purpose, system, user_text, max_tokens=2048, redact=None):
        resp = self.complete(purpose, system, [{'role': 'user', 'content': [{'type': 'text', 'text': user_text}]}],
                             max_tokens=max_tokens, redact=redact)
        return ''.join(b.get('text', '') for b in resp.get('content', []) if b.get('type') == 'text')

    @api.model
    def ask_json(self, purpose, system, user_text, max_tokens=3000, redact=None):
        """Seperti ask_text, tetapi mengurai objek JSON pertama dalam jawaban; UserError bila tidak terbaca."""
        text = self.ask_text(purpose, system, user_text, max_tokens=max_tokens, redact=redact)
        match = re.search(r'\{.*\}', text, re.S)
        if not match:
            raise UserError(self.env._('AI tidak mengembalikan jawaban yang bisa dibaca.'))
        try:
            return json.loads(match.group(0))
        except ValueError:
            raise UserError(self.env._('Jawaban AI bukan JSON yang valid.'))
