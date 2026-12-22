"""Inquiry → Permintaan Kreatif tanpa ketik ulang. Semua nilai turunan dicatat {nilai, sumber, keyakinan} di brief."""
from odoo import fields, models
from odoo.exceptions import UserError

LOOKUP_MEDIUM = {'source': 'lookup', 'confidence': 'medium'}
LOOKUP_HIGH = {'source': 'lookup', 'confidence': 'high'}


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    creative_request_ids = fields.Many2many('pi.creative.request', 'pi_creative_request_inquiry_rel', 'inquiry_id', 'request_id',
                                            string='Permintaan Kreatif')
    creative_request_count = fields.Integer(compute='_compute_creative_count')

    def _compute_creative_count(self):
        for rec in self:
            rec.creative_request_count = len(rec.creative_request_ids)

    def action_open_creative_requests(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Permintaan Kreatif: %s', self.name), 'res_model': 'pi.creative.request',
                'view_mode': 'kanban,list,form', 'domain': [('id', 'in', self.creative_request_ids.ids)]}

    def action_new_creative_request(self):
        """Buat permintaan kreatif dari inquiry: produk terpilih, pelanggan, kebutuhan, prioritas, tenggat, dan lampiran dibawa otomatis."""
        self.ensure_one()
        self.check_access('read')
        products = self.line_ids.product_tmpl_id
        if not products:
            raise UserError(self.env._('Belum ada produk terpilih pada inquiry ini. Klik "Cocokkan Produk" atau pilih produk pada baris kebutuhan, lalu ulangi.'))
        customer = self.partner_id.name or self.customer_name or ''
        smart = self.env['pi.creative.smartfill']
        text = ' '.join(filter(None, [self.purpose_text, self.note] + self.line_ids.mapped('name')))
        guessed = smart.parse_text(text)
        vals = {'title': self.env._('Materi untuk %(i)s%(c)s', i=self.name, c=' — %s' % customer if customer else ''),
                'product_ids': [(6, 0, products.ids)], 'inquiry_ids': [(6, 0, self.ids)],
                'priority': self.priority or '0', 'due_date': self.deadline or False}
        if guessed.get('type') and guessed['type']['confidence'] == 'high':
            vals['type'] = guessed['type']['value']
        request = self.env['pi.creative.request'].create(vals)
        brief = request.brief_id
        brief_vals, notes = {}, []
        if customer:     # brief baru dibuat sistem (belum ada ketikan pengguna), jadi aman melengkapi/menggantikan turunan produk
            brief_vals['audience'] = self.env._('Pelanggan: %s', customer) + (' · %s' % brief.audience if brief.audience else '')
            notes.append(('Audiens', brief_vals['audience'], LOOKUP_MEDIUM))
        if self.purpose_text:
            brief.autofill_ids.filtered(lambda a: a.field_label == 'Pesan Utama').sudo().unlink()     # tujuan inquiry lebih spesifik dari deskripsi produk
            brief_vals['key_message'] = self.purpose_text[:300]
            notes.append(('Pesan Utama', self.purpose_text[:300], LOOKUP_MEDIUM))
        lines = []
        for line in self.line_ids:
            reqs = '; '.join('%s %s %s %s' % (r.name, dict(r._fields['operator'].selection)[r.operator], r.value, r.unit or '') for r in line.requirement_ids)
            lines.append('- %s (x%g)%s' % (line.name, line.qty, ': %s' % reqs.strip() if reqs else ''))
        if lines:
            brief_vals['references'] = self.env._('Kebutuhan dari %(i)s:\n%(l)s', i=self.name, l='\n'.join(lines))
            notes.append(('Referensi', self.env._('%s baris kebutuhan', len(lines)), LOOKUP_HIGH))
        sources = self._creative_source_documents()
        if sources:
            brief_vals['source_asset_ids'] = [(4, d.id) for d in sources]
            notes.append(('Aset Sumber', self.env._('%s lampiran inquiry', len(sources)), LOOKUP_HIGH))
        if brief_vals:
            brief.write(brief_vals)
        for label, value, info in notes:
            brief._log_autofill(label, value, info)
        self.message_post(body=self.env._('Permintaan kreatif %s dibuat dari inquiry ini.', request.name))
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.creative.request', 'res_id': request.id, 'view_mode': 'form'}

    def _creative_source_documents(self):
        """Lampiran inquiry → dokumen yang dapat dipilih sebagai aset sumber brief (tanpa unggah ulang)."""
        self.ensure_one()
        Doc = self.env['clickerp.documents.document']
        docs = Doc.search([('res_model', '=', self._name), ('res_id', '=', self.id)])
        have = set(docs.mapped('name'))
        attachments = self.env['ir.attachment'].sudo().search([('res_model', '=', self._name), ('res_id', '=', self.id)]).filtered(
            lambda a: a.name not in have)
        if attachments:
            folder = self.env.ref('clickerp_pi_creative.folder_pi_creative')
            docs |= Doc.browse(Doc.save_attachment_to_documents(attachments.ids, folder.id))
        return docs
