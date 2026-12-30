"""Biaya impor ke nilai stok, di atas biaya mendarat bawaan inti.

Pembelian mengisi biayanya, Akuntan yang membukukan. Isian awalnya perkiraan dari Analisis Biaya yang disetujui, tetapi yang dibukukan hanya
biaya yang sudah tercatat di pembukuan: setiap baris menunjuk baris tagihan atau entri jurnalnya, dan satu baris hanya bisa dibagi sekali.
Barang yang sudah keluar dihitung ulang oleh inti, sehingga bagiannya masuk ke harga pokok penjualan."""
from collections import defaultdict

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import settings_error
from odoo.addons.clickerp_pi_sourcing.models.cost import KINDS, NOT_CAPITALIZED

COST_KINDS = [kind for kind in KINDS if kind[0] not in NOT_CAPITALIZED]
PER_PRODUCT = ('duty', 'excise')   # tarifnya berbeda per barang, jadi tidak dicampur
POSTING_GROUP = 'account.group_account_user'


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    landed_cost_kind = fields.Selection(COST_KINDS, 'Jenis Biaya Impor', help='Komponen Analisis Biaya yang diisikan ke jenis biaya ini.')


class StockLandedCost(models.Model):
    _inherit = 'stock.landed.cost'

    company_active = fields.Boolean(related='company_id.landed_cost_active', string='Biaya Impor Aktif')
    split_preview = fields.Html('Pratinjau', compute='_compute_split_preview', sanitize=False)
    warning = fields.Char('Perlu Diperhatikan', compute='_compute_split_preview')
    missing_source_count = fields.Integer('Baris Tanpa Tagihan', compute='_compute_missing_source_count')
    reversal_of_id = fields.Many2one('stock.landed.cost', 'Membatalkan', readonly=True, copy=False, index='btree_not_null')
    reversed_by_id = fields.Many2one('stock.landed.cost', 'Dibatalkan Oleh', readonly=True, copy=False)

    # ------------------------------------------------------------------ hitungan
    def _get_targeted_move_ids(self):
        """Hanya barang masuk yang nilainya mengikuti harga beli. Barang berharga pokok tetap tidak berubah nilainya, jadi tidak ikut dibebani.
        Dibaca sebagai sistem: kolom order produksi di dokumen ini tertutup bagi Pembelian dan Akuntan."""
        moves = super(StockLandedCost, self.sudo())._get_targeted_move_ids()._origin.with_env(self.env)
        return moves.filtered(lambda m: m.state == 'done' and m.is_in and m.product_id.with_company(m.company_id).cost_method != 'standard')

    def _compute_field_value(self, field):
        """Hitungan order produksi dari modul manufaktur membaca kolom yang hanya terbuka bagi Manajer Gudang, sehingga formulirnya tertolak bagi yang lain."""
        return super(StockLandedCost, self.sudo() if field.name == 'mrp_productions_count' else self)._compute_field_value(field)

    @api.depends('cost_lines.source_line_id')
    def _compute_missing_source_count(self):
        for cost in self:
            cost.missing_source_count = 0 if cost.reversal_of_id else len(cost.cost_lines.filtered(lambda line: not line.source_line_id))

    @api.depends('picking_ids', 'state', 'cost_lines.product_id', 'cost_lines.price_unit', 'cost_lines.split_method', 'cost_lines.account_id', 'cost_lines.apply_on_product_ids')
    def _compute_split_preview(self):
        for cost in self:
            cost.warning = cost.split_preview = False
            lines = cost.cost_lines.filtered(lambda line: line.product_id and line.price_unit)
            if not lines or not cost.picking_ids:
                continue
            company, currency = cost.company_id, cost.company_id.currency_id
            if cost.state == 'done' or cost.reversal_of_id:
                values = [(line.cost_line_id, line.move_id, line.former_cost, line.additional_landed_cost) for line in cost.valuation_adjustment_lines]
            else:
                values = cost._preview_values(lines)
            if not values:
                cost.warning = self.env._('Tidak ada barang yang nilainya bisa ditambah. Pilih penerimaan yang sudah divalidasi.')
                continue
            money = lambda amount: formatLang(self.env, amount, currency_obj=currency)
            products, journal = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0]), defaultdict(float)
            seen = set()
            for line, move, former, extra in values:
                move = move.sudo().with_company(company)
                product, row = move.product_id, products[move.product_id]
                row[2] += extra
                if move.id not in seen:
                    seen.add(move.id)
                    row[0] += move._get_valued_qty()
                    row[1] += former
                    row[3] += max(move._get_valued_qty() - move.remaining_qty, 0.0)
                if product.valuation == 'real_time':
                    accounts = product.product_tmpl_id.get_product_accounts()
                    journal[accounts['stock_valuation']] += extra
                    journal[line.account_id or line.product_id.with_company(company)._get_product_accounts()['expense']] -= extra
            cost.split_preview = cost._render_preview(products, journal, money)
            cost.warning = cost._split_warning(lines, products)

    def _preview_values(self, lines):
        """Pembagian yang sama dengan yang nanti dibukukan, tanpa menulis apa pun."""
        self.ensure_one()
        lookup, Move = {line.id: line for line in lines}, self.env['stock.move']
        return [(lookup[vals['cost_line_id']], Move.browse(vals['move_id']), vals['former_cost'], vals['additional_landed_cost'])
                for vals in self.with_company(self.company_id).sudo().get_valuation_lines() if vals['cost_line_id'] in lookup]

    def _split_warning(self, lines, products):
        for method, field, label in (('by_weight', 'weight', 'berat'), ('by_volume', 'volume', 'volume')):
            if method in lines.mapped('split_method'):
                empty = [product.display_name for product in products if not product.sudo()[field]]
                if empty:
                    return self.env._('%(label)s belum diisi pada %(products)s, jadi barang itu tidak kebagian biaya.', label=label.capitalize(), products=', '.join(empty[:3]))
        return False

    def _render_preview(self, products, journal, money):
        cell = Markup('<td class="text-end">%s</td>')
        rows = Markup().join(
            Markup('<tr><td>%s</td>%s%s%s%s%s%s</tr>') % (
                product.display_name, cell % f'{qty:g}', cell % (f'{out:g}' if out else '–'), cell % money(former), cell % money(extra), cell % money(former + extra),
                cell % money((former + extra) / qty if qty else 0))
            for product, (qty, former, extra, out) in products.items())
        entries = Markup().join(
            Markup('<tr><td>%s</td>%s%s</tr>') % (f'{account.code} {account.name}' if account else self.env._('Akun belum diatur'),
                                                  cell % (money(amount) if amount > 0 else ''), cell % (money(-amount) if amount < 0 else ''))
            for account, amount in sorted(journal.items(), key=lambda item: -item[1]) if amount)
        out = any(row[3] for row in products.values())
        head = Markup('<table class="table table-sm"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>')
        titles = lambda *names: Markup().join(Markup('<th class="%s">%s</th>') % ('text-end' if index else '', name) for index, name in enumerate(names))
        return (Markup('<h4>%s</h4>') % self.env._('Pembagian per barang')
                + head % (titles('Barang', 'Diterima', 'Sudah keluar', 'Nilai sekarang', 'Tambahan', 'Nilai baru', 'Per unit'), rows)
                + (Markup('<p class="text-muted">%s</p>') % self.env._('Untuk barang yang sudah keluar, bagian biayanya masuk ke harga pokok penjualan lewat jurnal koreksi.') if out else '')
                + Markup('<h4>%s</h4>') % self.env._('Jurnal')
                + (head % (titles('Akun', 'Debit', 'Kredit'), entries) if entries else Markup('<p class="text-muted">%s</p>') % self.env._('Kategori barangnya memakai penilaian manual, jadi tidak ada jurnal.')))

    # ------------------------------------------------------------------ isian awal
    def _estimated_lines(self):
        """Perkiraan dari Analisis Biaya yang disetujui untuk pemasok dan barang pada penerimaan ini. PPN impor dan PPh 22 tidak ikut."""
        self.ensure_one()
        Analysis, totals = self.env['pi.cost.analysis'].sudo(), defaultdict(float)
        types = self._cost_types()
        for (product, partner), moves in self._get_targeted_move_ids().sudo().grouped(lambda m: (m.product_id, m.picking_id.partner_id.commercial_partner_id)).items():
            analysis = Analysis.search([('product_tmpl_id', '=', product.product_tmpl_id.id), ('partner_id', 'child_of', partner.id), ('state', '=', 'approved'),
                                        ('company_id', '=', self.company_id.id)], order='id desc', limit=1) if partner else Analysis
            quantity = sum(move._get_valued_qty() for move in moves)
            for component, amount in analysis._breakdown()['amounts'].items() if analysis else []:
                if not component.include_in_cost or component.kind not in types:
                    continue
                # Nominal per pengiriman tidak bergantung pada jumlah; yang lain sebanding dengan jumlah yang diterima.
                share = 1.0 if component.basis == 'fixed' else quantity / (analysis.qty or 1.0)
                totals[component.kind, product if component.kind in PER_PRODUCT else product.browse()] += amount * share
        currency = self.company_id.currency_id
        return [{'product_id': types[kind].id, 'name': types[kind].name, 'split_method': types[kind].split_method_landed_cost or 'by_current_cost_price',
                 'price_unit': currency.round(amount), 'estimate': currency.round(amount), 'apply_on_product_ids': [Command.set(product.ids)]}
                for (kind, product), amount in totals.items() if not currency.is_zero(amount)]

    def _cost_types(self):
        products = self.env['product.product'].search([('landed_cost_ok', '=', True), ('landed_cost_kind', '!=', False), ('company_id', 'in', (False, self.company_id.id))], order='id')
        return {product.landed_cost_kind: product for product in reversed(products)}

    def action_fill_estimate(self):
        for cost in self:
            if cost.state != 'draft' or cost.cost_lines:
                raise UserError(self.env._('Perkiraan hanya diisikan ke dokumen draf yang belum punya baris biaya.'))
            lines = cost._estimated_lines()
            if not lines:
                raise UserError(self.env._('Belum ada Analisis Biaya yang disetujui untuk barang dan pemasok pada penerimaan ini. Tambahkan baris biayanya sendiri.'))
            cost.cost_lines = [Command.create(vals) for vals in lines]
        return True

    # ------------------------------------------------------------------ pengaman
    def write(self, vals):
        if {'state', 'account_move_id', 'reversal_of_id', 'reversed_by_id'} & set(vals) and not self.env.su:
            raise AccessError(self.env._('Status biaya impor hanya berubah lewat tombolnya.'))
        if not self.env.su and any(cost.state == 'done' for cost in self) and {'cost_lines', 'picking_ids', 'date', 'company_id', 'valuation_adjustment_lines'} & set(vals):
            raise UserError(self.env._('Biaya impor yang sudah dibukukan tidak bisa diubah. Batalkan dulu pembagiannya.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get('state', 'draft') != 'draft' or vals.get('reversal_of_id') for vals in vals_list):
            raise AccessError(self.env._('Status biaya impor hanya berubah lewat tombolnya.'))
        return super().create(vals_list)

    def _require_posting(self):
        self.check_access('write')
        if not self.env.su and not self.env.user.has_group(POSTING_GROUP):
            raise AccessError(self.env._('Yang membukukan biaya impor adalah Akuntan. Isiannya sudah tersimpan; beri tahu Akuntan untuk memeriksanya.'))

    def _check_can_validate(self):
        super()._check_can_validate()
        for cost in self:
            if not cost.company_id.landed_cost_active:
                raise settings_error(self.env, self.env._('Biaya impor ke nilai stok belum diaktifkan untuk %s. Aktifkan di Pengaturan ▸ Inventaris setelah bagian keuangan menyetujuinya.', cost.company_id.name),
                                     'stock', button=self.env._('Buka Pengaturan'))
            if not cost.cost_lines or cost.reversal_of_id:
                if not cost.cost_lines:
                    raise UserError(self.env._('Tambahkan biayanya dulu.'))
                continue
            waiting = cost.cost_lines.filtered(lambda line: not line.source_line_id)
            if waiting:
                raise UserError(self.env._('Baris "%s" masih perkiraan. Pilih tagihan atau entri jurnalnya, atau hapus barisnya.', waiting[0].name or waiting[0].product_id.name))
            cost.cost_lines._lock_sources()

    def button_validate(self):
        self._require_posting()
        for cost in self.filtered(lambda c: c.state == 'draft' and not c.reversal_of_id):
            cost.sudo().compute_landed_cost()   # selalu dari isian terakhir, jadi sama dengan pratinjaunya
        return super(StockLandedCost, self.sudo()).button_validate()

    def button_cancel(self):
        self.check_access('write')
        return super(StockLandedCost, self.sudo()).button_cancel()

    def action_reverse(self):
        """Membatalkan yang sudah dibukukan dengan pembagian lawan yang persis sama per barang."""
        self.ensure_one()
        self._require_posting()
        if self.state != 'done' or self.reversed_by_id or self.reversal_of_id:
            raise UserError(self.env._('Hanya biaya impor yang sudah dibukukan dan belum dibatalkan yang bisa dibatalkan.'))
        source = self.sudo().with_company(self.company_id)
        reversal = source.create({'company_id': source.company_id.id, 'picking_ids': [Command.set(source.picking_ids.ids)], 'account_journal_id': source.account_journal_id.id,
                                  'reversal_of_id': source.id, 'description': self.env._('Pembatalan %s', source.name)})
        lines = {line: line.create({'cost_id': reversal.id, 'product_id': line.product_id.id, 'name': line.name, 'price_unit': -line.price_unit, 'split_method': line.split_method,
                                    'account_id': line.account_id.id, 'apply_on_product_ids': [Command.set(line.apply_on_product_ids.ids)]}) for line in source.cost_lines}
        self.env['stock.valuation.adjustment.lines'].sudo().create([{
            'cost_id': reversal.id, 'cost_line_id': lines[line.cost_line_id].id, 'move_id': line.move_id.id, 'product_id': line.product_id.id, 'quantity': line.quantity,
            'weight': line.weight, 'volume': line.volume, 'former_cost': line.move_id._get_value(), 'additional_landed_cost': -line.additional_landed_cost}
            for line in source.valuation_adjustment_lines])
        source.reversed_by_id = reversal
        reversal.button_validate()
        self.message_post(body=self.env._('Dibatalkan lewat %s. Tagihannya bisa dibagi lagi.', reversal.name))
        return True

    def unlink(self):
        if any(cost.state == 'done' for cost in self):
            raise UserError(self.env._('Biaya impor yang sudah dibukukan tidak bisa dihapus. Batalkan pembagiannya.'))
        return super().unlink()


class StockLandedCostLines(models.Model):
    _inherit = 'stock.landed.cost.lines'

    company_id = fields.Many2one(related='cost_id.company_id')
    estimate = fields.Monetary('Perkiraan', readonly=True, help='Dari Analisis Biaya yang disetujui.')
    source_line_id = fields.Many2one(
        'account.move.line', 'Tagihan / Jurnal', index='btree_not_null', ondelete='restrict', copy=False,
        domain="[('parent_state', '=', 'posted'), ('company_id', '=', company_id), ('account_id.internal_group', '=', 'expense'), "
               "('move_type', 'in', ('in_invoice', 'in_refund', 'in_receipt', 'entry')), ('balance', '!=', 0), ('landed_cost_used', '=', False)]",
        help='Baris tagihan atau entri jurnal tempat biaya ini dicatat. Jumlah dan akunnya ikut dari sana.')

    def _source_vals(self, source):
        return {'price_unit': source.balance, 'account_id': source.account_id.id}

    @api.onchange('source_line_id')
    def _onchange_source_line_id(self):
        if self.source_line_id:
            self.update(self._source_vals(self.source_line_id._origin))

    @api.onchange('product_id')
    def onchange_product_id(self):
        amount = self.price_unit
        super().onchange_product_id()
        if self.source_line_id:
            self._onchange_source_line_id()
        else:
            self.price_unit = amount

    @api.model_create_multi
    def create(self, vals_list):
        Source = self.env['account.move.line']
        vals_list = [{**vals, **(self._source_vals(Source.browse(vals['source_line_id'])) if vals.get('source_line_id') else {})} for vals in vals_list]
        self._check_not_posted(self.env['stock.landed.cost'].browse([vals['cost_id'] for vals in vals_list if vals.get('cost_id')]))
        return super().create(vals_list)

    def write(self, vals):
        self._check_not_posted(self.cost_id)
        source = vals.get('source_line_id')
        if source:
            vals = {**vals, **self._source_vals(self.env['account.move.line'].browse(source))}
        elif 'source_line_id' not in vals and {'price_unit', 'account_id'} & set(vals):
            for line in self.filtered('source_line_id'):   # jumlahnya milik tagihan, bukan ketikan
                super(StockLandedCostLines, line).write({**vals, **self._source_vals(line.source_line_id)})
            self = self.filtered(lambda line: not line.source_line_id)
        return super().write(vals)

    def unlink(self):
        self._check_not_posted(self.cost_id)
        return super().unlink()

    def _check_not_posted(self, costs):
        if not self.env.su and any(cost.state == 'done' for cost in costs):
            raise UserError(self.env._('Biaya impor yang sudah dibukukan tidak bisa diubah. Batalkan dulu pembagiannya.'))

    @api.constrains('source_line_id', 'cost_id')
    def _check_source(self):
        for line in self.filtered('source_line_id'):
            source = line.source_line_id.sudo()
            if source.parent_state != 'posted' or source.company_id != line.cost_id.company_id or source.account_id.internal_group != 'expense':
                raise ValidationError(self.env._('Pilih baris biaya dari tagihan atau entri jurnal yang sudah diposting di perusahaan yang sama.'))
            other = (source._landed_cost_lines() - line)[:1]
            if other:
                raise ValidationError(self.env._('%(bill)s sudah dibagi di %(cost)s. Satu biaya hanya bisa dibagi sekali.', bill=source.move_id.name, cost=other.cost_id.name))

    def _lock_sources(self):
        """Dua orang yang membukukan bersamaan tidak bisa memakai baris yang sama; jumlahnya diambil ulang dari pembukuan."""
        sources = self.source_line_id.sudo()
        if sources:
            self.env.cr.execute('SELECT id FROM account_move_line WHERE id IN %s FOR UPDATE', [tuple(sources.ids)])
        self._check_source()
        currency = self.cost_id.currency_id
        if any(not currency.is_zero(line.price_unit - line.source_line_id.sudo().balance) for line in self):
            raise UserError(self.env._('Jumlah tagihannya berubah. Pilih ulang tagihannya pada baris itu.'))
