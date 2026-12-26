"""Usulan penyederhanaan dari pengguna. Satu-satunya tabel modul ini."""
import re
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

NOTE_MIN, NOTE_MAX = 10, 1000
LIMITS = ((timedelta(minutes=10), 5), (timedelta(days=1), 30))     # (rentang, jumlah usulan paling banyak per orang)
TAG = re.compile(r'<[/!?a-zA-Z][^>]*>?')
SCHEME = re.compile(r'\b(?:javascript|vbscript|data)\s*:', re.I)
CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]')


class TooManyRequests(UserError):
    http_status = 429


class HelpFeedback(models.Model):
    _name = 'clickerp.help.feedback'
    _table = 'tutorial_friction_feedback'
    _description = 'Usulan Penyederhanaan'
    _order = 'created_at desc, id desc'
    _rec_name = 'tutorial_id'

    tutorial_id = fields.Char('Kode Kasus', required=True, readonly=True, index=True)
    user_id = fields.Many2one('res.users', 'Pengusul', required=True, readonly=True, index=True, ondelete='cascade')
    note = fields.Text('Usulan', required=True, readonly=True)
    created_at = fields.Datetime('Waktu', required=True, readonly=True, default=fields.Datetime.now, index=True)

    @api.model
    def _clean(self, note):
        """Teks polos: tanpa tag, skema tautan yang bisa dijalankan, dan karakter tak terlihat."""
        text = CONTROL.sub('', str(note or '').replace('\r\n', '\n'))
        previous = None
        while previous != text:         # tag yang disusun dari potongan tag lain
            previous, text = text, SCHEME.sub('', TAG.sub('', text))
        return re.sub(r'\n{3,}', '\n\n', re.sub(r'[ \t]+', ' ', text)).strip()

    @api.model
    def _submit(self, code, note):
        """Dipanggil layanan setelah kasusnya terbukti boleh dibaca pengguna. Tidak ada grup yang boleh membuat baris langsung,
        jadi batas laju tidak bisa dilewati lewat RPC."""
        text = self._clean(note)
        if len(text) < NOTE_MIN:
            raise UserError(self.env._('Tuliskan bagian yang terasa ribet, sedikitnya %s huruf.', NOTE_MIN))
        if len(text) > NOTE_MAX:
            raise UserError(self.env._('Usulan terlalu panjang. Ringkas menjadi paling banyak %s huruf.', NOTE_MAX))
        # permintaan serentak dari orang yang sama mengantre, supaya hitungannya benar
        self.env.cr.execute('SELECT pg_advisory_xact_lock(%s, %s)', [0x48454C50, self.env.uid])
        own, now = self.sudo(), fields.Datetime.now()
        for window, limit in LIMITS:
            if own.search_count([('user_id', '=', self.env.uid), ('created_at', '>', now - window)]) >= limit:
                raise TooManyRequests(self.env._('Usulan Anda sudah cukup banyak dalam waktu singkat. Coba lagi beberapa menit lagi.'))
        if own.search_count([('user_id', '=', self.env.uid), ('tutorial_id', '=', code), ('note', '=', text)], limit=1):
            return own.browse()         # klik ganda tidak mencatat dua kali
        return own.create({'tutorial_id': code, 'user_id': self.env.uid, 'note': text})
