import json

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.clickerp_pi_core.models.util import brand_key

from ..lib.calculator import D, Modifier, pct

COST = 'clickerp_pi_core.group_pi_cost'
STACKING = [('stack', 'Dijumlahkan'), ('max_wins_in_group', 'Terbesar menang di grupnya'), ('exclusive', 'Eksklusif (aturan lain diabaikan)')]
STOCK = [('ready', 'Stok siap'), ('indent', 'Harus dipesan (indent)')]
PRIORITY = [('0', 'Normal'), ('1', 'Tinggi'), ('2', 'Mendesak')]
# kunci JSON → jenis nilai yang sah
CONDITION_KEYS = {
    'min_qty': (int, float), 'max_qty': (int, float), 'min_top_days': int, 'max_top_days': int, 'stock_status': str, 'priority': str,
    'partner_ids': list, 'partner_category_ids': list, 'product_category_ids': list, 'brands': list}


class PricingRule(models.Model):
    """Penyesuaian margin dan biaya tambahan. Rumus susunannya ada di lib/calculator.py."""
    _name = 'pi.pricing.rule'
    _description = 'Aturan Penyesuaian Harga'
    _inherit = ['mail.thread']
    _order = 'sequence, id'

    name = fields.Char('Nama Aturan', required=True, tracking=True,
                       help='Terlihat oleh Penjualan pada rincian harga. Jangan menulis angka biaya atau margin di sini.')
    active = fields.Boolean(default=True, tracking=True)
    sequence = fields.Integer('Urutan', default=10, help='Bila beberapa aturan eksklusif cocok, urutan terkecil yang dipakai.')
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosong = berlaku untuk semua perusahaan.')
    currency_id = fields.Many2one('res.currency', compute='_compute_currency')
    trigger = fields.Selection([('auto', 'Otomatis bila syarat terpenuhi'), ('addon', 'Dipilih Penjualan sebagai tambahan')], 'Berlaku',
                               default='auto', required=True, tracking=True,
                               help='Tambahan (mis. kalibrasi, instalasi) muncul sebagai pilihan pada baris Inquiry.')
    rule_group = fields.Char('Grup Aturan', groups=COST, help='Mis. "volume" atau "pelanggan". Dipakai untuk memilih satu pemenang di grup yang sama.')
    stacking_mode = fields.Selection(STACKING, 'Cara Digabung', default='stack', required=True, groups=COST, tracking=True)
    delta_margin_pct = fields.Float('Perubahan Margin (poin %)', digits=(16, 4), groups=COST, tracking=True,
                                    help='Negatif = diskon, positif = premi. Mis. −3 menurunkan margin 25% menjadi 22%.')
    fixed_addon_cost = fields.Monetary('Biaya Tambahan', groups=COST, tracking=True,
                                       help='Biaya nyata yang ditambahkan ke HPP. Selalu dihitung, juga bila perubahan marginnya kalah oleh aturan lain.')
    addon_basis = fields.Selection([('unit', 'Per satuan'), ('line', 'Sekali per baris')], 'Dasar Biaya Tambahan', default='unit',
                                   required=True, groups=COST)
    date_from = fields.Date('Berlaku Mulai')
    date_to = fields.Date('Berlaku Sampai')
    conditions_json = fields.Text('Syarat (JSON)', default='{}', groups=COST, help='Diisi otomatis dari kolom syarat. Kosong = selalu cocok.')

    cond_min_qty = fields.Float('Jumlah Minimal', compute='_compute_conditions', inverse='_inverse_conditions', groups=COST)
    cond_max_qty = fields.Float('Jumlah Maksimal', compute='_compute_conditions', inverse='_inverse_conditions', groups=COST)
    cond_min_top_days = fields.Integer('Termin Minimal (hari)', compute='_compute_conditions', inverse='_inverse_conditions', groups=COST)
    cond_max_top_days = fields.Integer('Termin Maksimal (hari)', compute='_compute_conditions', inverse='_inverse_conditions', groups=COST)
    cond_stock_status = fields.Selection(STOCK, 'Ketersediaan', compute='_compute_conditions', inverse='_inverse_conditions', groups=COST)
    cond_priority = fields.Selection(PRIORITY, 'Prioritas Inquiry', compute='_compute_conditions', inverse='_inverse_conditions', groups=COST)
    cond_partner_ids = fields.Many2many('res.partner', string='Pelanggan', compute='_compute_conditions', inverse='_inverse_conditions', groups=COST)
    cond_partner_category_ids = fields.Many2many('res.partner.category', string='Label Pelanggan', compute='_compute_conditions',
                                                 inverse='_inverse_conditions', groups=COST)
    cond_product_category_ids = fields.Many2many('product.category', string='Kategori Produk', compute='_compute_conditions',
                                                 inverse='_inverse_conditions', groups=COST)
    cond_brands = fields.Char('Merek', compute='_compute_conditions', inverse='_inverse_conditions', groups=COST, help='Pisahkan dengan koma.')

    @api.depends('company_id')
    def _compute_currency(self):
        for rec in self:
            rec.currency_id = (rec.company_id or self.env.company).currency_id

    def _conditions(self):
        self.ensure_one()
        try:
            data = json.loads(self.sudo().conditions_json or '{}')
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    @api.depends('conditions_json')
    def _compute_conditions(self):
        for rec in self:
            data = rec._conditions() or {}
            for key in ('min_qty', 'max_qty', 'min_top_days', 'max_top_days'):
                rec['cond_' + key] = data.get(key) or 0
            rec.cond_stock_status = data.get('stock_status') or False
            rec.cond_priority = data.get('priority') or False
            for key, model in (('partner_ids', 'res.partner'), ('partner_category_ids', 'res.partner.category'),
                               ('product_category_ids', 'product.category')):
                rec['cond_' + key] = self.env[model].browse(data.get(key) or []).exists()
            rec.cond_brands = ', '.join(data.get('brands') or []) or False

    def _inverse_conditions(self):
        for rec in self:
            values = {
                'min_qty': rec.cond_min_qty, 'max_qty': rec.cond_max_qty, 'min_top_days': rec.cond_min_top_days,
                'max_top_days': rec.cond_max_top_days, 'stock_status': rec.cond_stock_status, 'priority': rec.cond_priority,
                'partner_ids': rec.cond_partner_ids.ids, 'partner_category_ids': rec.cond_partner_category_ids.ids,
                'product_category_ids': rec.cond_product_category_ids.ids,
                'brands': [b.strip() for b in (rec.cond_brands or '').split(',') if b.strip()]}
            rec.conditions_json = json.dumps({k: v for k, v in values.items() if v}, ensure_ascii=False)

    @api.constrains('conditions_json')
    def _check_conditions(self):
        for rec in self:
            data = rec._conditions()
            if data is None:
                raise ValidationError(self.env._('Syarat aturan "%s" bukan JSON yang sah. Isi lewat kolom syarat di atasnya.', rec.name))
            for key, value in data.items():
                if key not in CONDITION_KEYS:
                    raise ValidationError(self.env._('Syarat "%(k)s" tidak dikenal. Yang tersedia: %(a)s.', k=key, a=', '.join(CONDITION_KEYS)))
                if isinstance(value, bool) or not isinstance(value, CONDITION_KEYS[key]):
                    raise ValidationError(self.env._('Nilai syarat "%s" tidak sesuai jenisnya.', key))
                if key.endswith('_ids') and not all(isinstance(i, int) for i in value) or key == 'brands' and not all(isinstance(i, str) for i in value):
                    raise ValidationError(self.env._('Nilai syarat "%s" tidak sesuai jenisnya.', key))

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError(self.env._('"Berlaku Sampai" tidak boleh sebelum "Berlaku Mulai".'))

    @api.constrains('fixed_addon_cost', 'stacking_mode', 'rule_group')
    def _check_addon(self):
        for rec in self.sudo():
            if rec.fixed_addon_cost < 0:
                raise ValidationError(self.env._('Biaya Tambahan tidak boleh negatif. Untuk diskon, pakai Perubahan Margin.'))
            if rec.stacking_mode == 'max_wins_in_group' and not (rec.rule_group or '').strip():
                raise ValidationError(self.env._('Isi "Grup Aturan" untuk cara gabung "Terbesar menang di grupnya".'))

    def _matches(self, ctx):
        """ctx: hasil pi.pricing.service._context()."""
        self.ensure_one()
        data = self._conditions()
        if data is None:
            return False
        partner = ctx['partner'].commercial_partner_id
        categories, category = set(), ctx['product'].categ_id
        while category:
            categories.add(category.id)
            category = category.parent_id
        tests = {
            'min_qty': lambda v: ctx['qty'] >= D(v), 'max_qty': lambda v: ctx['qty'] <= D(v),
            'min_top_days': lambda v: ctx['top_days'] >= v, 'max_top_days': lambda v: ctx['top_days'] <= v,
            'stock_status': lambda v: ctx['stock_status'] == v, 'priority': lambda v: ctx['priority'] == v,
            'partner_ids': lambda v: bool({ctx['partner'].id, partner.id} & set(v)),
            'partner_category_ids': lambda v: bool(set((ctx['partner'] | partner).category_id.ids) & set(v)),
            'product_category_ids': lambda v: bool(categories & set(v)),
            'brands': lambda v: bool(ctx['product'].sudo()._pi_brand_keys() & set(map(brand_key, v)))}
        return all(tests[key](value) for key, value in data.items())

    @api.model
    def _applicable(self, ctx):
        """Aturan yang berlaku: otomatis yang syaratnya cocok, dan tambahan yang dipilih di baris."""
        today = ctx['today']
        rules = self.sudo().search([('company_id', 'in', (False, ctx['company'].id)),
                                    '|', ('date_from', '=', False), ('date_from', '<=', today),
                                    '|', ('date_to', '=', False), ('date_to', '>=', today)])
        return rules.filtered(lambda r: (r.trigger == 'auto' or r in ctx['addons']) and r._matches(ctx))

    def _to_modifiers(self, qty):
        return tuple(Modifier(
            key=r.id, name=r.name, delta=pct(r.delta_margin_pct), group=(r.rule_group or '').strip().lower(), mode=r.stacking_mode,
            sequence=r.sequence, addon=D(r.fixed_addon_cost) / qty if r.addon_basis == 'line' else D(r.fixed_addon_cost)) for r in self.sudo())
