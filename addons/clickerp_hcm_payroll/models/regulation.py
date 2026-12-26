"""Angka aturan pemerintah: dari mana asalnya, siapa yang memeriksanya, dan sejak kapan berlaku. Nilai yang berubah harus diperiksa lagi."""
import ast

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date

RATES = {'company': 'Perusahaan', 'employee': 'Karyawan', 'rate': 'Tarif'}
LIMITS = {'cap': 'Batas upah', 'max_month': 'Paling banyak sebulan', 'max_year': 'Paling banyak setahun'}


def rupiah(number):
    return 'Rp' + f'{number:,.0f}'.replace(',', '.')


def plain(number):
    return f'{number:g}'.replace('.', ',')


def readable(text):
    """Nilai parameter dalam kalimat. Bentuk yang tidak dikenal ditampilkan apa adanya, supaya tidak ada yang tersembunyi."""
    try:
        data = ast.literal_eval((text or '').strip())
    except (ValueError, SyntaxError):
        return text or ''
    number = lambda value: isinstance(value, (int, float)) and not isinstance(value, bool)
    steps = lambda rows: isinstance(rows, (list, tuple)) and rows and all(isinstance(r, (list, tuple)) and len(r) == 2 and number(r[1]) and (r[0] is None or number(r[0])) for r in rows)
    step = lambda row: f'{"di atasnya" if row[0] is None else "sampai " + rupiah(row[0])}: {plain(row[1])}%'
    if number(data):
        return plain(data)
    if steps(data):
        return '\n'.join(map(step, data))
    if isinstance(data, dict) and all(map(steps, data.values())):
        return '\n'.join(f'{key}: {len(rows)} lapis, dari {step(rows[0])} hingga {step(rows[-1])}' for key, rows in data.items())
    if isinstance(data, dict) and all(number(v) or isinstance(v, str) for v in data.values()):
        return '\n'.join(f'{RATES.get(k) or LIMITS.get(k) or k}: ' + (v if isinstance(v, str) else f'{plain(v)}%' if k in RATES else rupiah(v) if k in LIMITS or v >= 1000 else plain(v)) for k, v in data.items())
    return text


class HrRuleParameter(models.Model):
    _inherit = 'hr.rule.parameter'

    unverified_count = fields.Integer('Belum Diperiksa', compute='_compute_unverified_count')

    def _compute_unverified_count(self):
        for parameter in self:
            parameter.unverified_count = len(parameter.parameter_version_ids.filtered(lambda v: not v.is_verified))

    @api.model
    def _version_for(self, code, day):
        """Baris nilai yang dipakai pada tanggal itu, sama dengan yang dibaca mesin gaji."""
        return self.env['hr.rule.parameter.value'].sudo().search([('rule_parameter_id.code', '=', code), ('date_from', '<=', day)], order='date_from desc', limit=1)


class HrRuleParameterValue(models.Model):
    _inherit = 'hr.rule.parameter.value'

    value_text = fields.Text('Isinya', compute='_compute_value_text')
    date_to = fields.Date('Berlaku Sampai', compute='_compute_date_to')
    source_reference = fields.Char('Sumber', help='Nomor peraturan atau alamat halaman resminya, supaya orang lain bisa memeriksanya lagi.')
    version = fields.Integer('Versi', default=1, readonly=True, copy=False)
    changed_by_id = fields.Many2one('res.users', 'Diubah Oleh', readonly=True, copy=False)
    verified_by_id = fields.Many2one('res.users', 'Diperiksa Oleh', readonly=True, copy=False)
    verified_at = fields.Datetime('Diperiksa Pada', readonly=True, copy=False)
    is_verified = fields.Boolean('Sudah Diperiksa', compute='_compute_is_verified', store=True)

    @api.depends('parameter_value')
    def _compute_value_text(self):
        for value in self:
            value.value_text = readable(value.parameter_value)

    @api.depends('verified_at')
    def _compute_is_verified(self):
        for value in self:
            value.is_verified = bool(value.verified_at)

    @api.depends('date_from', 'rule_parameter_id.parameter_version_ids.date_from')
    def _compute_date_to(self):
        for value in self:
            later = value.rule_parameter_id.parameter_version_ids.filtered(lambda v: v.date_from and value.date_from and v.date_from > value.date_from)
            value.date_to = fields.Date.subtract(min(later.mapped('date_from')), days=1) if later else False

    @api.depends('rule_parameter_id', 'date_from')
    def _compute_display_name(self):
        for value in self:
            value.display_name = self.env._('%(name)s sejak %(date)s', name=value.rule_parameter_id.name or '', date=format_date(self.env, value.date_from) if value.date_from else '')

    @api.model_create_multi
    def create(self, vals_list):
        human = not self.env.su and not self.env.user._is_superuser()
        for vals in vals_list:
            if not self.env.su:
                for name in ('verified_by_id', 'verified_at', 'version', 'changed_by_id'):
                    vals.pop(name, None)
            if human:
                vals['changed_by_id'] = self.env.uid
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and {'verified_by_id', 'verified_at', 'version', 'changed_by_id'} & set(vals):
            raise UserError(self.env._('Tanda pemeriksaan hanya berubah lewat tombol “Tandai Sudah Diperiksa”.'))
        touched = self.filtered(lambda v: 'parameter_value' in vals and vals['parameter_value'] != v.parameter_value
                                or 'date_from' in vals and fields.Date.to_date(vals['date_from']) != v.date_from)
        result = super().write(vals)
        for value in touched:
            super(HrRuleParameterValue, value.sudo()).write({'version': value.version + 1, 'verified_by_id': False, 'verified_at': False,
                                                             'changed_by_id': False if self.env.user._is_superuser() else self.env.uid})
        return result

    def action_verify(self):
        """Pernyataan orang bahwa angkanya cocok dengan sumber resmi. Yang mengubah angkanya tidak bisa memeriksanya sendiri."""
        if not self.env['hcm.policy']._can('verify_rule'):
            raise UserError(self.env._('Kebijakan SDM belum memberi Anda hak memeriksa tarif.'))
        for value in self.filtered(lambda v: not v.is_verified):
            if not (value.source_reference or '').strip():
                raise UserError(self.env._('Isi dulu Sumber untuk “%s”, misalnya nomor peraturannya.', value.display_name))
            if value.changed_by_id == self.env.user:
                raise UserError(self.env._('“%s” terakhir Anda ubah sendiri. Minta orang lain memeriksanya.', value.display_name))
            super(HrRuleParameterValue, value.sudo()).write({'verified_by_id': self.env.uid, 'verified_at': fields.Datetime.now()})
            self.env['hcm.audit.log']._record('verify_rule', note=self.env._('%(rule)s, versi %(version)s, sumber: %(origin)s', rule=value.display_name, version=value.version, origin=value.source_reference))
        return True
