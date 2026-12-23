from odoo import api, fields, models
from odoo.exceptions import ValidationError

# (kode, label, severity bawaan, terkunci, berlaku untuk jasa/langganan)
REQUIREMENTS = [
    ('R01', 'Status produk aktif', 'block', True),
    ('R02', 'Produk tidak diblokir', 'block', True),
    ('R03', 'Verifikasi teknis lulus', 'block', True),
    ('R04', 'Versi penawaran disetujui', 'block', True),
    ('R05', 'Masa berlaku harga jual', 'block', True),
    ('R06', 'Masa berlaku penawaran produk', 'block', True),
    ('R07', 'Masa berlaku kutipan pemasok', 'warn', False),
    ('R08', 'Masa berlaku biaya beli', 'warn', False),
    ('R09', 'Ketentuan garansi tersedia', 'ignore', False),
    ('R10', 'Dokumen/sertifikat wajib', 'block', False),
    ('R11', 'Ketersediaan stok terkonfirmasi', 'warn', False),
    ('R12', 'Waktu kirim / mulai layanan', 'warn', False),
    ('R13', 'Ketentuan khusus berlaku', 'block', True),
    ('R14', 'Harga tidak di bawah batas', 'block', True),
    ('R15', 'Informasi produk lengkap', 'warn', False),
]
REQUIREMENT_MAP = {code: {'label': label, 'severity': sev, 'locked': locked} for code, label, sev, locked in REQUIREMENTS}


class EligibilityPolicy(models.Model):
    _name = 'pi.eligibility.policy'
    _description = 'Kebijakan Kelayakan'
    _order = 'category_id, requirement_code'

    requirement_code = fields.Selection([(c, f'{c} — {l}') for c, l, _s, _k in REQUIREMENTS], 'Persyaratan', required=True)
    category_id = fields.Many2one('product.category', 'Kategori Produk', help='Kosong = berlaku untuk semua kategori.')
    severity = fields.Selection([('block', 'Blokir'), ('warn', 'Peringatan (Bersyarat)'), ('ignore', 'Abaikan')],
                                'Tindakan', required=True, default='warn',
                                help='Persyaratan terkunci (R01–R06, R13, R14) selalu Blokir.')
    mandatory_locked = fields.Boolean('Terkunci', compute='_compute_locked')
    required_clause = fields.Char('Klausa Wajib', help='Ditulis pada penawaran bila hasilnya Bersyarat.')
    message_template = fields.Char('Pesan Khusus')
    margin_floor_pct = fields.Float('Batas Margin Minimum %', groups='clickerp_pi_core.group_pi_cost,clickerp_pi_core.group_pi_governance_admin',
                                    help='Hanya untuk R14. 0 = belum ditetapkan (tidak diperiksa).')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)

    _unique = models.UniqueIndex('(company_id, COALESCE(category_id, 0), requirement_code) WHERE active',
                                 'Sudah ada kebijakan aktif untuk persyaratan dan kategori tersebut.')

    @api.depends('requirement_code')
    def _compute_locked(self):
        for rec in self:
            rec.mandatory_locked = bool(rec.requirement_code) and REQUIREMENT_MAP[rec.requirement_code]['locked']

    @api.constrains('requirement_code', 'severity')
    def _check_locked(self):
        for rec in self:
            if REQUIREMENT_MAP[rec.requirement_code]['locked'] and rec.severity != 'block':
                raise ValidationError(self.env._('%s adalah persyaratan terkunci dan harus tetap "Blokir".', rec.requirement_code))

    @api.depends('requirement_code', 'category_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.requirement_code} — {rec.category_id.display_name or "Semua kategori"}'

    def _log_change(self, outcome):
        for rec in self:
            self.env['pi.decision']._log('policy_change', rec, outcome,
                                         self.env._('Kebijakan %(p)s: %(o)s', p=rec.display_name, o=outcome),
                                         evidence={'severity': rec.severity, 'margin_floor_pct': rec.margin_floor_pct})

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._log_change('dibuat')
        return records

    def write(self, vals):
        res = super().write(vals)
        self._log_change('diubah')
        return res

    def unlink(self):
        self._log_change('dihapus')
        return super().unlink()

    @api.model
    def _resolve(self, category, company):
        """{kode: kebijakan} — kategori paling khusus menang atas induknya, lalu kebijakan umum perusahaan."""
        policies = self.sudo().search([('company_id', '=', company.id)])
        chain = []
        current = category
        while current:
            chain.append(current.id)
            current = current.parent_id
        out, rank = {}, {}
        for policy in policies:
            cat = policy.category_id.id
            if cat and cat not in chain:
                continue
            position = chain.index(cat) if cat else len(chain)
            code = policy.requirement_code
            if code not in rank or position < rank[code]:
                out[code], rank[code] = policy, position
        return out
