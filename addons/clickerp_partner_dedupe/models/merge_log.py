import json

from odoo import api, fields, models

# model → (field partner, label, kunci hitung)
REL_MODELS = [
    ('sale.order', 'partner_id', 'sale', 'Pesanan Penjualan'),
    ('purchase.order', 'partner_id', 'purchase', 'Pesanan Pembelian'),
    ('account.move', 'partner_id', 'invoice', 'Faktur/Jurnal'),
    ('account.payment', 'partner_id', 'payment', 'Pembayaran'),
    ('stock.picking', 'partner_id', 'picking', 'Pengiriman'),
    ('crm.lead', 'partner_id', 'lead', 'Lead/Peluang'),
    ('res.partner', 'parent_id', 'children', 'Kontak anak'),
    ('hr.employee', 'work_contact_id', 'employee', 'Karyawan'),
]
# dokumen "final" yang snapshot nama/alamatnya wajib terjaga
FINAL_DOMAINS = {
    'sale.order': [('state', 'in', ('sale', 'done'))],
    'purchase.order': [('state', 'in', ('purchase', 'done'))],
    'account.move': [('state', '=', 'posted')],
    'stock.picking': [('state', '=', 'done')],
}


class PartnerMergeLog(models.Model):
    _name = 'partner.merge.log'
    _description = 'Jejak penggabungan kontak (non-destruktif)'
    _order = 'id desc'

    name = fields.Char(compute='_compute_name')
    survivor_id = fields.Many2one('res.partner', string='Pemenang', index=True, ondelete='set null')
    # SENGAJA bukan Many2one: pemindah FK generik tidak boleh menimpa rujukan ke loser
    loser_ref = fields.Integer('ID kontak digabung', index=True)
    loser_name = fields.Char('Nama kontak digabung')
    company_id = fields.Many2one('res.company', index=True)
    user_id = fields.Many2one('res.users', string='Dilakukan oleh', default=lambda s: s.env.user)
    date = fields.Datetime(default=fields.Datetime.now)
    counts_json = fields.Text('Hitungan relasi dipindah')
    fields_json = fields.Text('Field diambil dari kontak digabung')
    loser_snapshot = fields.Text('Snapshot nama/alamat/kontak sebelum digabung')
    line_ids = fields.One2many('partner.merge.log.line', 'log_id', string='Dokumen final (snapshot)')

    @api.depends('survivor_id', 'loser_name')
    def _compute_name(self):
        for r in self:
            r.name = f'{r.loser_name or "?"} → {r.survivor_id.display_name or "?"}'

    # ------------------------------------------------------------ util hitung relasi
    @api.model
    def _relation_counts(self, partners):
        """{kunci: jumlah} untuk kumpulan partner (untuk preview merge dan penjaga hapus)."""
        out = {}
        ids = partners.ids
        if not ids:
            return out
        env = self.env
        for model, fname, key, _label in REL_MODELS:
            if model not in env or fname not in env[model]._fields:
                continue
            out[key] = env[model].sudo().with_context(active_test=False).search_count([(fname, 'in', ids)])
        out['activity'] = env['mail.activity'].sudo().search_count([('res_model', '=', 'res.partner'), ('res_id', 'in', ids)])
        out['chatter'] = env['mail.message'].sudo().search_count([('model', '=', 'res.partner'), ('res_id', 'in', ids)])
        return out

    @api.model
    def _relation_labels(self):
        labels = {key: label for _m, _f, key, label in REL_MODELS}
        labels.update({'activity': 'Aktivitas', 'chatter': 'Pesan chatter'})
        return labels

    @api.model
    def _partner_snapshot(self, partner):
        return {k: (partner[k].display_name if partner._fields[k].type == 'many2one' else partner[k])
                for k in ('name', 'is_company', 'email', 'phone', 'vat', 'street', 'street2', 'zip', 'city', 'state_id', 'country_id',
                          'website', 'function')}

    def _record_final_documents(self, loser):
        """Simpan snapshot nama+alamat loser untuk dokumen final yang akan dipindah. Baris ini tidak pernah diubah merge."""
        self.ensure_one()
        env = self.env
        lines = []
        addr = loser.contact_address_complete if 'contact_address_complete' in loser._fields else ''
        for model, domain in FINAL_DOMAINS.items():
            if model not in env:
                continue
            for rec in env[model].sudo().search([('partner_id', '=', loser.id)] + domain):
                lines.append({'log_id': self.id, 'res_model': model, 'res_id': rec.id, 'doc_name': rec.display_name,
                              'snap_partner_name': loser.display_name, 'snap_address': addr or ''})
        if lines:
            env['partner.merge.log.line'].sudo().create(lines)
        return len(lines)

    def action_open_survivor(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'res.partner', 'res_id': self.survivor_id.id, 'view_mode': 'form'}


class PartnerMergeLogLine(models.Model):
    _name = 'partner.merge.log.line'
    _description = 'Snapshot dokumen final pada penggabungan kontak'

    log_id = fields.Many2one('partner.merge.log', required=True, ondelete='cascade', index=True)
    res_model = fields.Char(required=True)
    res_id = fields.Integer(required=True)
    doc_name = fields.Char('Dokumen')
    snap_partner_name = fields.Char('Nama kontak saat itu')
    snap_address = fields.Text('Alamat saat itu')
