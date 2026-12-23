"""CS Ringkasan Terbatas (K13): nomor, total, sisa, jatuh tempo, dan status. Tanpa baris barang, biaya, margin, atau jalan untuk mengubah dokumen."""
from odoo import api, fields, models, tools
from odoo.exceptions import AccessError

GROUP = 'clickerp_wa_hub.group_cs_summary'
STATUS = [('quotation', 'Penawaran'), ('order', 'Pesanan'), ('unpaid', 'Belum Dibayar'), ('partial', 'Dibayar Sebagian'), ('paid', 'Lunas'),
          ('cancelled', 'Dibatalkan')]


class DocumentSummary(models.Model):
    _name = 'clickerp.document.summary'
    _description = 'Ringkasan Dokumen Pelanggan'
    _auto = False
    _order = 'date desc, id desc'

    name = fields.Char('Nomor', readonly=True)
    document_type = fields.Selection([('sale', 'Penawaran / Pesanan'), ('invoice', 'Faktur')], 'Jenis', readonly=True)
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True)
    date = fields.Date('Tanggal', readonly=True)
    amount_total = fields.Monetary('Total', readonly=True)
    amount_residual = fields.Monetary('Sisa Tagihan', readonly=True)
    date_due = fields.Date('Jatuh Tempo', readonly=True, help='Untuk penawaran, ini tanggal berlakunya.')
    document_status = fields.Selection(STATUS, 'Status', readonly=True)
    currency_id = fields.Many2one('res.currency', 'Mata Uang', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)

    _depends = {
        'sale.order': ['name', 'partner_id', 'date_order', 'amount_total', 'validity_date', 'state', 'currency_id', 'company_id'],
        'account.move': ['name', 'partner_id', 'invoice_date', 'amount_total', 'amount_residual', 'invoice_date_due', 'state', 'payment_state', 'currency_id', 'company_id',
                         'move_type'],
    }

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(f"""
            CREATE VIEW {self._table} AS
            SELECT so.id * 2 AS id, so.name, 'sale' AS document_type, so.partner_id, so.date_order::date AS date, so.amount_total, NULL::numeric AS amount_residual,
                   so.validity_date AS date_due,
                   CASE so.state WHEN 'cancel' THEN 'cancelled' WHEN 'sale' THEN 'order' ELSE 'quotation' END AS document_status, so.currency_id, so.company_id
              FROM sale_order so
             UNION ALL
            SELECT am.id * 2 + 1, am.name, 'invoice', am.partner_id, am.invoice_date, am.amount_total, am.amount_residual, am.invoice_date_due,
                   CASE WHEN am.state = 'cancel' THEN 'cancelled' WHEN am.payment_state IN ('paid', 'in_payment', 'reversed') THEN 'paid'
                        WHEN am.payment_state = 'partial' THEN 'partial' ELSE 'unpaid' END, am.currency_id, am.company_id
              FROM account_move am
             WHERE am.move_type = 'out_invoice' AND am.state IN ('posted', 'cancel')""")

    @api.model
    def summary_for(self, partner_id=None, name=None, limit=20):
        """Kontrak ringkasan untuk panel OmniCRM (Tahap 2). Selalu memakai hak pengguna yang memanggil."""
        if not self.env.user.has_group(GROUP):
            raise AccessError(self.env._('Ringkasan dokumen hanya untuk peran CS Ringkasan Terbatas.'))
        domain = [('partner_id', 'child_of', int(partner_id))] if partner_id else []
        if name:
            domain.append(('name', '=', str(name)))
        if not domain:
            return []
        rows = self.search(domain, limit=min(int(limit), 50))
        labels = dict(STATUS)
        return [{'nomor': r.name, 'jenis': r.document_type, 'total': r.amount_total, 'sisa': r.amount_residual, 'mata_uang': r.currency_id.name,
                 'jatuh_tempo': fields.Date.to_string(r.date_due) if r.date_due else None, 'status': labels[r.document_status]} for r in rows]
