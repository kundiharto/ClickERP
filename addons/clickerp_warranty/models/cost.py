"""Biaya garansi: dibaca langsung dari stok, perbaikan, dan nota kredit pemasok yang sudah ada, dibandingkan dengan cadangan di Lembar Biaya.

Satu baris per klaim, ditambah satu baris per barang bergaransi yang ada di pelanggan supaya cadangannya bisa dijumlahkan di laporan yang sama.
Unit pengganti dan alat yang kembali dari servis meneruskan barang yang dulu dijual, jadi tanggalnya tetap tanggal penjualannya.
Yang tidak diketahui dibiarkan kosong, tidak pernah ditulis nol."""
from odoo import api, fields, models
from odoo.tools import SQL

from odoo.addons.clickerp_ai.models.ai_tools import register_cost_fields

COSTS = ('parts_cost', 'service_cost', 'replacement_cost', 'other_cost', 'total_cost', 'vendor_refund', 'net_cost', 'provision')
SOURCES = {'ticket': ('clickerp.helpdesk.ticket', 'ticket_id'), 'repair': ('repair.order', 'repair_id'), 'case': ('clickerp.quality.alert', 'alert_id')}
register_cost_fields('clickerp.warranty.cost', set(COSTS))
register_cost_fields('clickerp.warranty.expense', {'amount'})


class WarrantyCost(models.Model):
    _name = 'clickerp.warranty.cost'
    _description = 'Biaya Garansi'
    _auto = False
    _rec_name = 'reference'
    _order = 'date desc, id desc'

    kind = fields.Selection([('claim', 'Klaim'), ('sold', 'Barang Terjual')], 'Jenis', readonly=True)
    source = fields.Selection([('ticket', 'Tiket'), ('repair', 'Perbaikan'), ('case', 'Kasus Retur')], 'Dasar', readonly=True)
    source_id = fields.Integer(readonly=True, aggregator=False)
    reference = fields.Char('Klaim', readonly=True)
    date = fields.Date('Tanggal', readonly=True, help='Tanggal keluhannya, atau tanggal kirim untuk barang terjual.')
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True)
    product_id = fields.Many2one('product.product', 'Produk', readonly=True)
    categ_id = fields.Many2one('product.category', 'Kategori', readonly=True)
    brand = fields.Char('Merek', readonly=True)
    vendor_id = fields.Many2one('res.partner', 'Pemasok', readonly=True, help='Dari penerimaan asal barangnya. Bila tidak tercatat, pemasok utama produknya.')
    serial = fields.Char('Nomor Seri', readonly=True)
    cost_status = fields.Selection([('known', 'Lengkap'), ('partial', 'Sebagian belum diketahui'), ('unknown', 'Belum diketahui'), ('open', 'Masih dikerjakan')], 'Kelengkapan Biaya', readonly=True)
    cost_note = fields.Char('Yang Belum Diketahui', compute='_compute_cost_note')
    missing_parts = fields.Boolean(readonly=True)
    missing_service = fields.Boolean(readonly=True)
    missing_replacement = fields.Boolean(readonly=True)
    refund_waiting = fields.Boolean('Penggantian Belum Tercatat', readonly=True, help='Pemasok menyetujui klaimnya, tetapi nota kredit atau barang penggantinya belum tercatat. Hilang juga bila kasusnya dipindahkan ke tahap selesai.')

    claim_count = fields.Integer('Jumlah Klaim', readonly=True)
    unknown_count = fields.Integer('Klaim Belum Lengkap', readonly=True, help='Klaim yang biayanya belum atau baru sebagian diketahui. Totalnya bisa lebih besar daripada yang tertulis.')
    sold_qty = fields.Float('Barang Terjual', readonly=True, digits='Product Unit')
    parts_cost = fields.Monetary('Suku Cadang', readonly=True, help='Nilai persediaan saat suku cadangnya dipakai.')
    service_cost = fields.Monetary('Jasa', readonly=True, help='Jumlah jasa di order perbaikan dikali harga pokok jasanya sekarang.')
    replacement_cost = fields.Monetary('Unit Pengganti', readonly=True, help='Nilai persediaan saat unit penggantinya dikirim.')
    other_cost = fields.Monetary('Ongkos Lain', readonly=True)
    total_cost = fields.Monetary('Biaya Garansi', readonly=True)
    vendor_refund = fields.Monetary('Penggantian Pemasok', readonly=True, help='Nota kredit yang sudah diposting atau barang pengganti yang sudah diterima dari pemasok, sebanyak jumlah di kasusnya.')
    net_cost = fields.Monetary('Biaya Bersih', readonly=True)
    provision = fields.Monetary('Cadangan Garansi', readonly=True, help='Cadangan Garansi di Lembar Biaya yang berlaku saat barangnya dikirim, dikali jumlah yang terjual.')
    can_add_expense = fields.Boolean(compute='_compute_can_add_expense')
    expense_ids = fields.Many2many('clickerp.warranty.expense', string='Rincian Ongkos', compute='_compute_expense_ids')

    @property
    def _table_sql(self):
        """`key` menyatukan perbaikan, kasus, dan ongkos ke satu klaim: tiketnya, atau dokumennya sendiri bila tanpa tiket."""
        env, flush = self.env, []
        for model, names in {
                'repair.order': ('ticket_id', 'state', 'under_warranty', 'product_id', 'partner_id', 'lot_id', 'company_id', 'name'), 'stock.move': ('repair_id', 'state', 'value', 'is_out', 'quantity', 'uom_id', 'warranty_from_line_id', 'picking_id', 'repair_line_type', 'product_id'),
                'repair.service.line': ('repair_id', 'product_id', 'quantity', 'uom_id'), 'stock.picking': ('state', 'backorder_id', 'return_id'), 'clickerp.quality.alert.stage': ('done',),
                'clickerp.quality.alert': ('ticket_id', 'replacement_id', 'vendor_id', 'vendor_refund_id', 'claim_state', 'product_id', 'customer_id', 'lot_id', 'company_id', 'claim_qty', 'stage_id', 'vendor_return_id'),
                'clickerp.helpdesk.ticket': ('product_id', 'partner_id', 'serial', 'code', 'company_id'), 'clickerp.warranty.expense': ('ticket_id', 'repair_id', 'alert_id', 'amount', 'active'),
                'account.move': ('state',), 'account.move.line': ('balance', 'product_id', 'move_id', 'display_type', 'quantity', 'product_uom_id'), 'product.product': ('standard_price', 'product_tmpl_id'), 'product.template': ('pi_brand', 'categ_id', 'is_storable', 'uom_id'),
                'clickerp.customer.unit': ('partner_id', 'product_id', 'qty', 'delivered_on', 'warranty_start', 'warranty_end', 'active', 'replaces_id', 'move_line_id', 'serial', 'company_id'),
                'pi.landed.cost.sheet': ('warranty_provision', 'effective_date', 'active', 'product_tmpl_id', 'company_id'), 'product.supplierinfo': ('partner_id', 'sequence', 'product_tmpl_id', 'company_id'), 'res.partner': ('commercial_partner_id',)}.items():
            flush += [env[model]._fields[name] for name in names]
        return SQL("""(
            WITH RECURSIVE part AS (
                SELECT m.repair_id, SUM(CASE WHEN m.value <> 0 THEN ABS(m.value) WHEN NOT COALESCE(t.is_storable, FALSE) THEN m.quantity * COALESCE(u.factor, 1) / COALESCE(NULLIF(b.factor, 0), 1) * NULLIF((p.standard_price->>m.company_id::text)::numeric, 0) END) AS amount,
                       BOOL_OR(COALESCE(m.value, 0) = 0 AND (COALESCE(t.is_storable, FALSE) OR COALESCE((p.standard_price->>m.company_id::text)::numeric, 0) = 0)) AS missing
                  FROM stock_move m JOIN repair_order r ON r.id = m.repair_id AND r.under_warranty JOIN product_product p ON p.id = m.product_id JOIN product_template t ON t.id = p.product_tmpl_id
             LEFT JOIN uom_uom u ON u.id = m.uom_id LEFT JOIN uom_uom b ON b.id = t.uom_id
                 WHERE m.repair_line_type = 'add' AND m.state = 'done' AND m.quantity > 0 GROUP BY m.repair_id
            ), service AS (
                SELECT l.repair_id, SUM(l.quantity * COALESCE(u.factor, 1) / COALESCE(NULLIF(b.factor, 0), 1) * NULLIF((p.standard_price->>r.company_id::text)::numeric, 0)) AS amount,
                       BOOL_OR(COALESCE((p.standard_price->>r.company_id::text)::numeric, 0) = 0) AS missing
                  FROM repair_service_line l JOIN repair_order r ON r.id = l.repair_id AND r.under_warranty AND r.state = 'done' JOIN product_product p ON p.id = l.product_id JOIN product_template t ON t.id = p.product_tmpl_id
             LEFT JOIN uom_uom u ON u.id = l.uom_id LEFT JOIN uom_uom b ON b.id = t.uom_id
                 WHERE l.quantity > 0 GROUP BY l.repair_id
            ), repair AS (
                SELECT COALESCE(r.ticket_id * 4, r.id * 4 + 1) AS key, MIN(r.id) AS id, SUM(part.amount) AS parts, SUM(service.amount) AS services, BOOL_OR(COALESCE(part.missing, FALSE)) AS missing_parts,
                       BOOL_OR(COALESCE(service.missing, FALSE)) AS missing_service, BOOL_OR(r.state = 'done' AND part.repair_id IS NULL AND service.repair_id IS NULL) AS nothing, BOOL_OR(r.state <> 'done') AS open
                  FROM repair_order r JOIN res_company c ON c.id = r.company_id LEFT JOIN res_partner k ON k.id = r.partner_id LEFT JOIN part ON part.repair_id = r.id LEFT JOIN service ON service.repair_id = r.id
                 WHERE r.under_warranty AND r.state <> 'cancel' AND (r.ticket_id IS NOT NULL OR k.id IS NOT NULL AND k.commercial_partner_id <> c.partner_id) GROUP BY 1
            ), kase AS (
                SELECT COALESCE(a.ticket_id * 4, a.id * 4 + 2) AS key, MIN(a.id) AS id, MIN(a.vendor_id) AS vendor_id, SUM(sent.amount) AS replaced, BOOL_OR(COALESCE(sent.missing, FALSE)) AS missing, SUM(COALESCE(back.amount * back.part, 0) + COALESCE(swap.amount * swap.part, 0)) FILTER (WHERE COALESCE(back.amount, swap.amount) IS NOT NULL) AS refund,
                       BOOL_OR(COALESCE(d.state NOT IN ('done', 'cancel'), FALSE)) AS open, BOOL_OR(COALESCE(d.state <> 'cancel', FALSE)) AS has_replacement, BOOL_OR(a.claim_state = 'accepted' AND back.amount IS NULL AND swap.moves IS NULL AND NOT COALESCE(g.done, FALSE)) AS waiting
                  FROM clickerp_quality_alert a LEFT JOIN stock_picking d ON d.id = a.replacement_id LEFT JOIN clickerp_quality_alert_stage g ON g.id = a.stage_id
             LEFT JOIN LATERAL (SELECT SUM(NULLIF(ABS(m.value), 0)) AS amount, BOOL_OR(COALESCE(m.value, 0) = 0) AS missing FROM stock_move m JOIN stock_picking s ON s.id = m.picking_id
                                 WHERE (s.id = a.replacement_id OR s.backorder_id = a.replacement_id) AND m.warranty_from_line_id IS NOT NULL AND m.state = 'done' AND m.quantity > 0) sent ON a.replacement_id IS NOT NULL
             LEFT JOIN LATERAL (SELECT -SUM(l.balance) AS amount, CASE WHEN a.claim_qty > 0 AND SUM(l.quantity * COALESCE(lu.factor, 1) / COALESCE(NULLIF(b.factor, 0), 1)) > a.claim_qty THEN a.claim_qty / SUM(l.quantity * COALESCE(lu.factor, 1) / COALESCE(NULLIF(b.factor, 0), 1)) ELSE 1 END AS part
                                  FROM account_move_line l JOIN account_move v ON v.id = l.move_id JOIN product_product p ON p.id = l.product_id JOIN product_template t ON t.id = p.product_tmpl_id
                             LEFT JOIN uom_uom lu ON lu.id = l.product_uom_id LEFT JOIN uom_uom b ON b.id = t.uom_id
                                 WHERE v.id = a.vendor_refund_id AND v.state = 'posted' AND l.display_type = 'product' AND l.product_id = a.product_id) back ON a.vendor_refund_id IS NOT NULL
             LEFT JOIN LATERAL (SELECT NULLIF(SUM(ABS(m.value)), 0) AS amount, NULLIF(COUNT(*), 0) AS moves, CASE WHEN a.claim_qty > 0 AND SUM(m.quantity * COALESCE(mu.factor, 1) / COALESCE(NULLIF(b.factor, 0), 1)) > a.claim_qty
                                            THEN a.claim_qty / SUM(m.quantity * COALESCE(mu.factor, 1) / COALESCE(NULLIF(b.factor, 0), 1)) ELSE 1 END AS part
                                  FROM stock_move m JOIN stock_picking s ON s.id = m.picking_id JOIN product_product p ON p.id = m.product_id JOIN product_template t ON t.id = p.product_tmpl_id
                             LEFT JOIN uom_uom mu ON mu.id = m.uom_id LEFT JOIN uom_uom b ON b.id = t.uom_id
                                 WHERE s.return_id = a.vendor_return_id AND m.state = 'done' AND m.quantity > 0 AND m.product_id = a.product_id) swap ON a.vendor_return_id IS NOT NULL
                 WHERE a.ticket_id IS NOT NULL OR a.replacement_id IS NOT NULL GROUP BY 1
            ), expense AS (
                SELECT COALESCE(ticket_id * 4, repair_id * 4 + 1, alert_id * 4 + 2) AS key, SUM(amount) AS amount FROM clickerp_warranty_expense WHERE active GROUP BY 1
            ), keys AS (
                SELECT key FROM repair UNION SELECT key FROM kase WHERE has_replacement UNION SELECT key FROM expense
            ), claim AS (
                SELECT key, r.id AS repair_id, k.id AS alert_id, k.vendor_id, r.parts, r.services, k.replaced, e.amount AS other, k.refund, COALESCE(r.missing_parts, FALSE) AS missing_parts, COALESCE(r.missing_service, FALSE) AS missing_service,
                       COALESCE(k.missing, FALSE) AS missing_replacement, COALESCE(r.nothing, FALSE) AND e.amount IS NULL AS nothing, COALESCE(r.open, FALSE) OR COALESCE(k.open, FALSE) AS open, COALESCE(k.waiting, FALSE) AS waiting,
                       CASE WHEN COALESCE(r.parts, r.services, k.replaced, e.amount) IS NOT NULL THEN COALESCE(r.parts, 0) + COALESCE(r.services, 0) + COALESCE(k.replaced, 0) + COALESCE(e.amount, 0) END AS total
                  FROM keys LEFT JOIN repair r USING (key) LEFT JOIN kase k USING (key) LEFT JOIN expense e USING (key)
            ), chain AS (
                SELECT u.id, u.replaces_id AS up FROM clickerp_customer_unit u WHERE u.replaces_id IS NOT NULL
             UNION SELECT c.id, u.replaces_id FROM chain c JOIN clickerp_customer_unit u ON u.id = c.up WHERE u.replaces_id IS NOT NULL
            ), origin AS (
                SELECT c.id, MIN(LEAST(u.delivered_on, u.warranty_start)) AS day FROM chain c JOIN clickerp_customer_unit u ON u.id = c.up GROUP BY c.id
            ), base AS (
                SELECT c.key AS id, 'claim' AS kind, CASE c.key %% 4 WHEN 0 THEN 'ticket' WHEN 1 THEN 'repair' ELSE 'case' END AS source, c.key / 4 AS source_id, COALESCE(t.code, r.name, a.name) AS reference,
                       (COALESCE(t.create_date, r.create_date, a.create_date) AT TIME ZONE 'UTC' AT TIME ZONE %(tz)s)::date AS date, COALESCE(t.company_id, r.company_id, a.company_id) AS company_id,
                       COALESCE(tp.commercial_partner_id, rp.commercial_partner_id, a.customer_id) AS partner_id, COALESCE(t.product_id, r.product_id, a.product_id) AS product_id, c.vendor_id, COALESCE(t.serial, l.name) AS serial,
                       CASE WHEN c.open THEN 'open' WHEN c.total IS NULL THEN 'unknown' WHEN c.missing_parts OR c.missing_service OR c.missing_replacement OR c.nothing THEN 'partial' ELSE 'known' END AS cost_status,
                       c.missing_parts, c.missing_service OR c.nothing AS missing_service, c.missing_replacement, c.waiting AS refund_waiting, 1 AS claim_count, NULL::numeric AS sold_qty,
                       c.parts AS parts_cost, c.services AS service_cost, c.replaced AS replacement_cost, c.other AS other_cost, c.total AS total_cost, c.refund AS vendor_refund,
                       CASE WHEN COALESCE(c.total, c.refund) IS NOT NULL THEN COALESCE(c.total, 0) - COALESCE(c.refund, 0) END AS net_cost, NULL::numeric AS provision
                  FROM claim c LEFT JOIN clickerp_helpdesk_ticket t ON c.key %% 4 = 0 AND t.id = c.key / 4 LEFT JOIN repair_order r ON r.id = COALESCE(c.repair_id, CASE WHEN c.key %% 4 = 1 THEN c.key / 4 END)
             LEFT JOIN clickerp_quality_alert a ON a.id = COALESCE(c.alert_id, CASE WHEN c.key %% 4 = 2 THEN c.key / 4 END)
             LEFT JOIN res_partner tp ON tp.id = t.partner_id LEFT JOIN res_partner rp ON rp.id = r.partner_id LEFT JOIN stock_lot l ON l.id = COALESCE(r.lot_id, a.lot_id)
             UNION ALL
                SELECT u.id * 4 + 3, 'sold', NULL, NULL, u.order_name, LEAST(u.delivered_on, u.warranty_start, o.day), u.company_id, u.partner_id, u.product_id, NULL, u.serial, NULL, NULL, NULL, NULL, NULL, 0, u.qty, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL
                  FROM clickerp_customer_unit u LEFT JOIN origin o ON o.id = u.id
                 WHERE u.active AND u.warranty_end IS NOT NULL AND u.move_line_id IS NOT NULL
            )
            SELECT b.id, b.kind, b.source, b.source_id, b.reference, b.date, b.company_id, b.partner_id, b.product_id, t.categ_id, t.pi_brand AS brand, COALESCE(b.vendor_id, main.partner_id) AS vendor_id, b.serial, b.cost_status,
                   b.missing_parts, b.missing_service, b.missing_replacement, b.refund_waiting, b.claim_count, CASE WHEN b.cost_status IN ('unknown', 'partial') THEN 1 ELSE 0 END AS unknown_count, b.sold_qty,
                   b.parts_cost, b.service_cost, b.replacement_cost, b.other_cost, b.total_cost, b.vendor_refund, b.net_cost, b.sold_qty * sheet.amount AS provision
              FROM base b LEFT JOIN product_product p ON p.id = b.product_id LEFT JOIN product_template t ON t.id = p.product_tmpl_id
         LEFT JOIN LATERAL (SELECT k.commercial_partner_id AS partner_id FROM product_supplierinfo s JOIN res_partner k ON k.id = s.partner_id
                             WHERE s.product_tmpl_id = t.id AND (s.company_id IS NULL OR s.company_id = b.company_id) ORDER BY s.sequence, s.id LIMIT 1) main ON b.vendor_id IS NULL
         LEFT JOIN LATERAL (SELECT NULLIF(s.warranty_provision, 0) AS amount FROM pi_landed_cost_sheet s
                             WHERE s.product_tmpl_id = t.id AND s.company_id = b.company_id AND s.active AND s.effective_date <= b.date ORDER BY s.effective_date DESC, s.id DESC LIMIT 1) sheet ON b.kind = 'sold'
        )""", tz=env.company.tz or 'Asia/Jakarta', to_flush=flush)

    def _compute_cost_note(self):
        for rec in self:
            parts = [(rec.missing_parts, self.env._('nilai suku cadang')), (rec.missing_service, self.env._('biaya jasa')), (rec.missing_replacement, self.env._('nilai unit pengganti')),
                     (rec.refund_waiting, self.env._('penggantian pemasok'))]
            rec.cost_note = ', '.join(text for flag, text in parts if flag) or False

    def _source_domain(self):
        return [(SOURCES[self.source][1], '=', self.source_id)] if self.source else [('id', '=', 0)]

    def _compute_expense_ids(self):
        for rec in self:
            rec.expense_ids = self.env['clickerp.warranty.expense'].search(rec._source_domain())

    def action_open_source(self):
        self.ensure_one()
        record = self.env[SOURCES[self.source][0]].browse(self.source_id)
        record.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'views': [(False, 'form')]}

    def action_add_expense(self):
        self.ensure_one()
        return self.env['clickerp.warranty.expense']._open_new(SOURCES[self.source][1], self.source_id, self.company_id)

    @api.depends_context('uid')
    def _compute_can_add_expense(self):
        may = self.env['clickerp.warranty.expense']._may_add()
        for rec in self:
            rec.can_add_expense = may and rec.kind == 'claim'
