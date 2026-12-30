"""Kode pelanggan berurutan di kolom Referensi bawaan kontak, jadi langsung ikut pencarian dan ekspor yang sudah ada.

Hanya kontak induk yang diberi kode; cabang dan orang-orangnya mengikuti perusahaannya. Kode yang sudah terisi tidak pernah diganti."""
import re
from collections import Counter

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.sql import escape_like_value

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

MODES = [('off', 'Diisi sendiri'), ('order', 'Saat penawaran pertamanya dibuat'), ('contact', 'Saat dicatat sebagai pelanggan')]
FIELDS = {'code_mode', 'code_prefix', 'code_digits', 'code_next'}
TAIL = re.compile(r'^(.*?)(\d+)$')
BATCH = 1000      # selesai dalam satu klik tanpa membuat halamannya menunggu terlalu lama


class SaleControl(models.Model):
    _inherit = 'clickerp.sale.control'

    code_mode = fields.Selection(MODES, 'Kode Pelanggan', required=True, default='off', tracking=True,
                                 help='“Saat dicatat sebagai pelanggan”: begitu kontaknya dibuat dari menu Pelanggan, atau paling lambat saat penawaran pertamanya.')
    code_prefix = fields.Char('Awalan', tracking=True, help='Misalnya PLG- menghasilkan PLG-00125.')
    code_digits = fields.Integer('Banyak Angka', default=5, tracking=True)
    code_next = fields.Integer('Nomor Berikutnya', compute='_compute_code_next', inverse='_inverse_code_next', help='Bertambah sendiri. Nomor yang sudah dipakai kontak lain dilewati.')
    code_sample = fields.Char('Contoh', compute='_compute_code_sample')
    code_missing = fields.Integer('Pelanggan Tanpa Kode', compute='_compute_code_missing')
    code_sequence_id = fields.Many2one('ir.sequence', readonly=True, copy=False, ondelete='set null')

    _code_digits_range = models.Constraint('CHECK(code_digits BETWEEN 1 AND 10)', 'Banyak angka kode pelanggan harus antara 1 dan 10.')

    @api.depends('code_sequence_id')
    def _compute_code_next(self):
        for rec in self:
            sequence = rec.sudo().code_sequence_id
            sequence.invalidate_recordset(['number_next_actual'])
            rec.code_next = sequence.number_next_actual or rec._code_guess()[2]

    def _inverse_code_next(self):
        for rec in self:
            if rec.code_next < 1:
                raise ValidationError(self.env._('Nomor berikutnya harus 1 atau lebih.'))
            rec._code_sequence().number_next_actual = rec.code_next

    @api.depends('code_prefix', 'code_digits', 'code_next')
    def _compute_code_sample(self):
        for rec in self:
            rec.code_sample = f'{rec.code_prefix or ""}{max(rec.code_next, 1):0{min(max(rec.code_digits, 1), 10)}d}'

    def _compute_code_missing(self):
        for rec in self:
            rec.code_missing = len(rec._code_waiting())

    @api.onchange('code_mode')
    def _onchange_code_mode(self):
        """Pola dan nomor terakhir ditebak dari kode yang sudah ada, supaya penomoran lama berlanjut."""
        if self.code_mode != 'off' and not self.code_prefix and not self.sudo().code_sequence_id:
            self.code_prefix, self.code_digits, self.code_next = self._code_guess()

    def _code_guess(self):
        """(awalan, banyak angka, nomor berikutnya) dari Referensi pelanggan yang paling umum."""
        self.ensure_one()
        partners = self.env['res.partner'].sudo().with_context(active_test=False).search([('ref', '!=', False), ('customer_rank', '>', 0), ('parent_id', '=', False), ('company_id', 'in', (False, self.company_id.id))])
        found = [match.groups() for ref in partners.mapped('ref') if (match := TAIL.match(ref.strip())) and len(match[2]) <= 9]      # nomor telepon atau NPWP bukan kode
        if not found:
            return 'PLG-', 5, 1
        prefix, digits = Counter((head, len(tail)) for head, tail in found).most_common(1)[0][0]
        return prefix, min(digits, 10), max(int(tail) for head, tail in found if (head, len(tail)) == (prefix, digits)) + 1

    def _code_sequence(self):
        self.ensure_one()
        rec = self.sudo()
        if not rec.code_sequence_id:
            rec.code_sequence_id = self.env['ir.sequence'].sudo().create({'name': f'Kode Pelanggan {rec.company_id.name}', 'company_id': rec.company_id.id, 'padding': 0,
                                                                          'number_next': rec._code_guess()[2]})
        return rec.code_sequence_id

    def write(self, vals):
        if FIELDS & set(vals) and not (self.env.su or any(rec.can_edit_standard for rec in self)):
            raise AccessError(self.env._('Kode pelanggan hanya dapat diatur oleh penyetuju yang ditunjuk atau Administrator.'))
        return super().write(vals)

    # ------------------------------------------------------------------ memberi kode
    def _code_new(self, taken=None):
        """Nomor berikutnya yang belum dipakai siapa pun. `taken`: semua kode yang ada, dibaca sekali untuk pemberian banyak sekaligus."""
        self.ensure_one()
        Partner = self.env['res.partner'].sudo().with_context(active_test=False)
        for _try in range(1000):
            code = f'{self.code_prefix or ""}{int(self._code_sequence().next_by_id()):0{self.code_digits}d}'
            if code.lower() not in taken if taken is not None else not Partner.search_count([('ref', '=ilike', escape_like_value(code))], limit=1):
                return code
        raise guide_error(self.env, self.env._('Seribu nomor berturut-turut sudah terpakai. Naikkan Nomor Berikutnya di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan.'),
                          'clickerp_sale_control.action_control_current', self.env._('Buka Kendali Penjualan'))

    def _code_assign(self, partners):
        for partner in partners.sudo().commercial_partner_id.filtered(lambda p: not (p.ref or '').strip()):
            partner.ref = self._code_new()

    def _code_waiting(self):
        """Pelanggan yang pernah dibuatkan penawaran tetapi belum punya kode."""
        self.ensure_one()
        self.env['res.partner'].flush_model(['ref', 'active', 'commercial_partner_id'])
        self.env['sale.order'].flush_model(['partner_id', 'company_id'])
        self.env.cr.execute("""SELECT p.id FROM res_partner p WHERE p.active AND COALESCE(TRIM(p.ref), '') = '' AND p.id IN (
                                      SELECT c.commercial_partner_id FROM sale_order o JOIN res_partner c ON c.id = o.partner_id WHERE o.company_id = %s) ORDER BY p.id""", [self.company_id.id])
        return self.env['res.partner'].browse([row[0] for row in self.env.cr.fetchall()])

    def action_code_missing(self):
        """Pelanggan lama diberi kode sekaligus, menurut urutan pencatatannya."""
        self.ensure_one()
        if not self.can_edit_standard:
            raise AccessError(self.env._('Kode pelanggan hanya dapat diatur oleh penyetuju yang ditunjuk atau Administrator.'))
        if self.code_mode == 'off':
            raise UserError(self.env._('Pilih dulu kapan kode pelanggan diberikan, lalu simpan.'))
        partners = self._code_waiting()
        self.env.cr.execute("SELECT LOWER(TRIM(ref)) FROM res_partner WHERE ref IS NOT NULL")
        taken = {row[0] for row in self.env.cr.fetchall()}
        for partner in internal(partners[:BATCH].sudo().with_context(tracking_disable=True)):
            partner.ref = self.sudo()._code_new(taken)
        self.sudo().message_post(body=self.env._('%s pelanggan lama diberi kode.', min(len(partners), BATCH)), author_id=self.env.user.partner_id.id)
        return True


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.constrains('ref', 'parent_id', 'active')
    def _check_customer_code(self):
        """Selama kode diberikan otomatis, dua pelanggan tidak boleh memakai kode yang sama."""
        if is_internal(self.env):       # nomornya sudah diperiksa terhadap semua kode yang ada
            return
        for partner in self.sudo().filtered(lambda p: p.ref and not p.parent_id and p.active):
            control = self.env['clickerp.sale.control']._for(partner.company_id or self.env.company)
            if not control or control.code_mode == 'off':
                continue
            twin = self.sudo().search([('ref', '=ilike', escape_like_value(partner.ref.strip())), ('id', '!=', partner.id), ('parent_id', '=', False), ('company_id', 'in', (False, (partner.company_id or self.env.company).id))], limit=1)
            if twin:
                raise ValidationError(self.env._('Kode %(code)s sudah dipakai %(name)s.', code=partner.ref, name=twin.name))

    @api.model_create_multi
    def create(self, vals_list):
        partners = super().create(vals_list)
        for company, group in partners.filtered(lambda p: not p.parent_id and p.customer_rank > 0 and not p.ref).grouped(lambda p: p.company_id or self.env.company).items():
            control = self.env['clickerp.sale.control']._for(company)
            if control.code_mode == 'contact':
                control._code_assign(group)
        return partners


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _customer_code(self):
        for company, orders in self.filtered('partner_id').grouped('company_id').items():
            control = self.env['clickerp.sale.control']._for(company)
            if control and control.code_mode != 'off':
                control._code_assign(orders.partner_id)

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders._customer_code()
        return orders

    def write(self, vals):
        result = super().write(vals)
        if vals.get('partner_id'):
            self._customer_code()
        return result
