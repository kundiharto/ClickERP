"""Jalur cepat: tempel teks permintaan (WA/email/catatan) → permintaan kreatif + brief. Berbasis aturan, tanpa API AI."""
from odoo import fields, models
from odoo.exceptions import UserError

from ..models.request import TYPES

CONF = [('high', 'Tinggi'), ('medium', 'Sedang'), ('low', 'Rendah — periksa')]


class PasteWizard(models.TransientModel):
    _name = 'pi.creative.paste.wizard'
    _description = 'Buat Permintaan Kreatif dari Teks Tempelan'

    text = fields.Text('Teks Permintaan', required=True, help='Tempel pesan WhatsApp/email atau catatan rapat. Sistem membaca jenis materi, tenggat, prioritas, dan produk yang disebut.')
    analyzed = fields.Boolean(readonly=True)
    title = fields.Char('Judul')
    type = fields.Selection(TYPES, 'Jenis Materi')
    priority = fields.Selection([('0', 'Normal'), ('1', 'Penting'), ('2', 'Mendesak')], 'Prioritas', default='0')
    due_date = fields.Date('Tenggat')
    product_ids = fields.Many2many('product.template', string='Produk')
    includes_price = fields.Boolean('Memuat Harga')
    key_message = fields.Text('Pesan Utama (draf)')
    finding_ids = fields.One2many('pi.creative.paste.finding', 'wizard_id', 'Hasil Pembacaan', readonly=True)
    low_count = fields.Integer('Perlu Diperiksa', compute='_compute_low')

    def _compute_low(self):
        for rec in self:
            rec.low_count = len(rec.finding_ids.filtered(lambda f: f.confidence == 'low'))

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tempel Permintaan (WA/Email)'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def action_analyze(self):
        self.ensure_one()
        parsed = self.env['pi.creative.smartfill'].parse_text(self.text)
        vals = {'analyzed': True, 'finding_ids': [(5, 0, 0)]}
        lines = []

        names = {'type': dict(TYPES), 'priority': {'0': 'Normal', '1': 'Penting', '2': 'Mendesak'}}

        def note(label, found, shown, key=None):
            text = names.get(key, {}).get(shown, shown)
            lines.append((0, 0, {'label': label, 'value': str(shown)[:200], 'shown': str(text)[:200], 'source': found['source'],
                                 'confidence': found['confidence']}))
        for name, label in (('title', 'Judul'), ('type', 'Jenis Materi'), ('priority', 'Prioritas'), ('due_date', 'Tenggat'),
                            ('includes_price', 'Memuat Harga'), ('key_message', 'Pesan Utama')):
            found = parsed.get(name)
            if found:
                vals[name] = found['value']
                note(label, found, found['value'], name)
        products = parsed.get('products', [])
        if products:
            vals['product_ids'] = [(6, 0, [p['value'] for p in products])]
            for p in products:
                note('Produk', p, self.env['product.template'].browse(p['value']).display_name)
        else:
            lines.append((0, 0, {'label': 'Produk', 'value': 'Tidak ditemukan — pilih manual', 'shown': 'Tidak ditemukan — pilih manual', 'source': 'lookup', 'confidence': 'low'}))
        vals['finding_ids'] += lines
        self.write(vals)
        return self._reopen()

    def action_create(self):
        self.ensure_one()
        if not self.title:
            raise UserError(self.env._('Isi judul permintaan (atau klik "Baca Teks" dulu).'))
        request = self.env['pi.creative.request'].create({
            'title': self.title, 'type': self.type or 'graphic', 'priority': self.priority or '0', 'due_date': self.due_date or False,
            'product_ids': [(6, 0, self.product_ids.ids)]})
        brief = request.brief_id
        vals = {}
        if self.key_message:
            vals['key_message'] = self.key_message if not brief.key_message else brief.key_message
        if self.includes_price:
            vals['includes_price'] = True
        vals['references'] = self.text
        brief.write(vals)
        # jejak: hanya temuan yang nilainya belum diubah pengguna di dialog ini
        current = {'Judul': self.title, 'Jenis Materi': self.type, 'Prioritas': self.priority, 'Tenggat': self.due_date and str(self.due_date),
                   'Pesan Utama': self.key_message}
        for line in self.finding_ids:
            shown = current.get(line.label)
            if line.label in current and str(shown or '') != line.value:
                continue    # diubah manual: tidak diklaim sebagai hasil otomatis
            brief._log_autofill(line.label, line.value, {'source': line.source, 'confidence': line.confidence})
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.creative.request', 'res_id': request.id, 'view_mode': 'form'}


class PasteFinding(models.TransientModel):
    _name = 'pi.creative.paste.finding'
    _description = 'Temuan Pembacaan Teks'

    wizard_id = fields.Many2one('pi.creative.paste.wizard', required=True, ondelete='cascade')
    label = fields.Char('Kolom')
    value = fields.Char('Nilai')
    shown = fields.Char('Nilai')
    source = fields.Selection([('rule', 'Aturan'), ('lookup', 'Data internal'), ('ai', 'AI')], 'Sumber')
    confidence = fields.Selection(CONF, 'Keyakinan')
