import json

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .parsers import hasil

SCOPES = [('global', 'Semua rekaman'), ('category', 'Per kategori/jenis'), ('partner', 'Per mitra/pemasok'), ('last_used', 'Pemakaian terakhir saya')]
# urutan keutamaan: makin kecil makin diutamakan
RANK = {'partner': 0, 'category': 1, 'global': 2, 'last_used': 3}


class SmartFillPreset(models.Model):
    _name = 'clickerp.smartfill.preset'
    _description = 'Preset Isian Cepat'
    _order = 'res_model, sequence, id'

    name = fields.Char('Nama preset', required=True, help='Mis. "Inquiry dari WhatsApp — pengadaan rutin".')
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    res_model = fields.Char('Model', required=True, index=True,
                            help='Nama teknis model tujuan (mis. pi.inquiry). Hanya model yang menyatakan isian preset-nya yang diterima.')
    scope_kind = fields.Selection(SCOPES, 'Berlaku untuk', default='global', required=True,
                                  help='Preset yang lebih spesifik (mitra, kategori) diutamakan atas yang umum. '
                                       '"Pemakaian terakhir" disimpan otomatis dan hanya berlaku untuk pembuatnya.')
    scope_key = fields.Char('Kunci kategori', help='Untuk "Per kategori": nilai kategori yang dikirim modul (mis. asal inquiry: customer).')
    partner_id = fields.Many2one('res.partner', 'Mitra/pemasok', help='Untuk "Per mitra/pemasok".')
    values_json = fields.Text('Isian (JSON)', required=True, default='{}',
                              help='Pasangan nama field → nilai. Relasi disimpan sebagai id. Hanya field yang diizinkan model.')
    values_summary = fields.Char('Ringkasan isian', compute='_compute_summary')
    shared = fields.Boolean('Dibagikan ke semua pengguna', default=False,
                            help='Preset pribadi hanya terlihat dan dipakai pemiliknya. Hanya Pengelola Preset yang dapat membagikannya.')
    user_id = fields.Many2one('res.users', 'Pemilik', default=lambda s: s.env.user, ondelete='cascade',
                              help='Preset pribadi (pemakaian terakhir) hanya terlihat oleh pemiliknya.')
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)

    @api.depends('values_json', 'res_model')
    def _compute_summary(self):
        for rec in self:
            data = rec._values()
            labels = []
            Model = self.env.get(rec.res_model)
            for key in data:
                labels.append(Model._fields[key].string if Model is not None and key in Model._fields else key)
            rec.values_summary = ', '.join(labels) or '—'

    def _values(self):
        self.ensure_one()
        try:
            data = json.loads(self.values_json or '{}')
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    @api.constrains('values_json', 'res_model')
    def _check_values(self):
        for rec in self:
            Model = self.env.get(rec.res_model)
            if Model is None:
                raise ValidationError(self.env._('Model "%s" tidak ada. Periksa nama modelnya.', rec.res_model))
            try:
                data = json.loads(rec.values_json or '{}')
            except ValueError:
                raise ValidationError(self.env._('Isian preset harus berupa JSON yang valid, mis. {"priority": "1"}.'))
            if not isinstance(data, dict):
                raise ValidationError(self.env._('Isian preset harus berupa objek JSON {"field": nilai}.'))
            allowed = set(getattr(Model, '_zf_preset_fields', []) or [])
            if not allowed:
                raise ValidationError(self.env._('Model %s belum mengizinkan preset. Minta pengembang mendeklarasikan _zf_preset_fields.', rec.res_model))
            bad = [k for k in data if k not in allowed]
            if bad:
                raise ValidationError(self.env._('Field berikut tidak boleh diisi lewat preset: %(f)s. Diizinkan: %(a)s.',
                                                 f=', '.join(bad), a=', '.join(sorted(allowed))))

    # ------------------------------------------------------------------ pemakaian
    @api.model
    def resolve(self, res_model, scope=None, exclude=()):
        """Hasil preset terbaik per field: {field: hasil}. `scope` = {'partner_id': id, 'category': 'customer'}.
        Urutan: mitra → kategori → umum → pemakaian terakhir. Nilai preset dari mitra/kategori/umum berkeyakinan tinggi;
        dari "pemakaian terakhir" sedang (tebakan dari kebiasaan)."""
        scope = scope or {}
        presets = self.search([('res_model', '=', res_model), '|', ('shared', '=', True), ('user_id', '=', self.env.uid)])
        usable = presets.filtered(lambda p: (p.scope_kind == 'global') or (p.scope_kind == 'last_used') or
                                  (p.scope_kind == 'partner' and p.partner_id.id and p.partner_id.id == scope.get('partner_id')) or
                                  (p.scope_kind == 'category' and p.scope_key and p.scope_key == scope.get('category')))
        out = {}
        for preset in sorted(usable, key=lambda p: (RANK[p.scope_kind], p.sequence, p.id)):
            for key, value in preset._values().items():
                if key in exclude or key in out:
                    continue
                out[key] = hasil(value, 'rule', 'medium' if preset.scope_kind == 'last_used' else 'high',
                                 via='preset', preset=preset.display_name or preset.name)
        return out

    @api.model
    def remember(self, res_model, values, scope=None):
        """Simpan "pemakaian terakhir" milik pengguna ini (dipanggil modul setelah dokumen berhasil dibuat). Idempoten."""
        Model = self.env.get(res_model)
        allowed = set(getattr(Model, '_zf_preset_fields', []) or []) if Model is not None else set()
        data = {k: v for k, v in (values or {}).items() if k in allowed and v not in (False, None, '')}
        if not data:
            return False
        rec = self.search([('res_model', '=', res_model), ('scope_kind', '=', 'last_used'), ('user_id', '=', self.env.uid)], limit=1)
        payload = json.dumps(data, ensure_ascii=False)
        if rec:
            rec.values_json = payload
            return rec
        return self.create({'name': self.env._('Pemakaian terakhir — %s', Model._description or res_model), 'res_model': res_model,
                            'scope_kind': 'last_used', 'values_json': payload})
