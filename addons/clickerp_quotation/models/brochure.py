"""Brosur produk ikut terkirim bersama penawaran: lampiran di email, dan satu pesan per brosur di WhatsApp."""
import mimetypes

from odoo import api, fields, models
from odoo.tools.mimetypes import guess_mimetype

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

WRITE_DENIED_MODELS.add('clickerp.wa.composer.brochure')
FORMATS = ('application/pdf', 'image/png', 'image/jpeg', 'image/webp')
MAX_BYTES = 25 * 1024 * 1024  # batas unduh media OmniCRM


class Document(models.Model):
    _inherit = 'clickerp.documents.document'

    def _quote_problem(self):
        """Alasan brosur ini tidak boleh dikirim ke pelanggan, atau ''. Hanya brosur yang disetujui dan masih berlaku yang lolos."""
        self.ensure_one()
        if self.pi_creative_state != 'approved':
            return self.env._('brosur belum disetujui')
        if self.pi_spec_stale:
            return self.env._('spesifikasi berubah, brosur perlu diperiksa')
        if self._pi_stale_versions():
            return self.env._('harga di brosur sudah tidak berlaku')
        if self.pi_usage_until and self.pi_usage_until < fields.Date.context_today(self):
            return self.env._('hak guna brosur berakhir')
        if not self.file_size:
            return self.env._('berkas brosur belum diunggah')
        if self.file_size > MAX_BYTES:
            return self.env._('brosur lebih besar dari 25 MB')
        if self._quote_mimetype() not in FORMATS:
            return self.env._('brosur bukan PDF atau gambar')
        return ''

    def _quote_mimetype(self):
        """Jenis berkas dari isinya. Kolom `mimetype` dokumen hanya menebak dari nama berkas."""
        with self.datas.open() as stream:
            return guess_mimetype(stream.read(8192))

    def _quote_file(self):
        """→ (nama berkas, isi, jenis)."""
        self.ensure_one()
        name, kind = (self.name or 'Brosur').replace('/', '-'), self._quote_mimetype()
        if mimetypes.guess_type(name)[0] != kind:
            name += mimetypes.guess_extension(kind) or ''
        return name, self.datas.content, kind


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _quotation_brochures(self):
        """→ ([(brosur, produk)], [(produk, alasan)]). Satu brosur terbaru per produk; brosur seri cukup sekali.

        Dibaca sebagai sistem karena sales belum tentu punya akses ke Pustaka Aset. Yang keluar hanya brosur yang sudah disetujui untuk pelanggan."""
        self.ensure_one()
        self.check_access('read')
        if self.state not in ('draft', 'sent'):
            return [], []
        lines = self.sudo().order_line.filtered(lambda l: l.product_id and not l.display_type and not l.is_downpayment and l.product_id.type != 'service')
        products = lines.product_id.product_tmpl_id
        assets = self.env['clickerp.documents.document'].sudo().search([
            ('pi_product_ids', 'in', products.ids), ('pi_asset_type_id.code', '=', 'brochure'), ('pi_creative_state', '!=', 'retired'),
            ('company_id', 'in', (False, self.company_id.id))]).sorted(lambda d: (d.pi_approved_at or d.create_date, d.id), reverse=True)
        chosen, missing = {}, []
        for product in products:
            mine = assets.filtered(lambda d: product in d.pi_product_ids)
            problems = {d: d._quote_problem() for d in mine}
            fit = next((d for d in mine if not problems[d]), None)
            if fit:
                chosen[fit] = chosen.get(fit, self.env['product.template'].sudo()) | product
            else:
                missing.append((product, problems[mine[0]] if mine else self.env._('belum ada brosur')))
        return list(chosen.items()), missing

    @api.model
    def _brochure_note(self, missing):
        return self.env._('Tanpa brosur: %s.', ', '.join(f'{product.name} ({why})' for product, why in missing)) if missing else False


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    brochure_note = fields.Char(compute='_compute_brochure_note', compute_sudo=False)

    @api.depends('model', 'res_ids', 'composition_mode')
    @api.depends_context('uid', 'sales_template_base')
    def _compute_brochure_note(self):
        for composer in self:
            order = composer._sales_order()
            composer.brochure_note = order._brochure_note(order._quotation_brochures()[1]) if order else False

    def _compute_attachment_ids(self):
        """Tambahkan brosur sesudah PDF penawaran. Pengguna dapat menghapusnya seperti lampiran lain."""
        super()._compute_attachment_ids()
        for composer in self:
            order = composer._sales_order()
            if not order or not composer.template_id:
                continue
            files = []
            for document, _products in order._quotation_brochures()[0]:
                name, content, kind = document._quote_file()
                files.append({'name': name, 'raw': content, 'mimetype': kind, 'res_model': 'mail.compose.message', 'res_id': 0, 'type': 'binary'})
            if files:
                composer.attachment_ids |= self.env['ir.attachment'].create(files)


class WaComposer(models.TransientModel):
    _inherit = 'clickerp.wa.composer'

    brochure_ids = fields.One2many('clickerp.wa.composer.brochure', 'composer_id', 'Brosur')
    brochure_note = fields.Char(compute='_compute_state')

    def _brochures(self):
        record = self._record()
        return record._quotation_brochures() if record._name == 'sale.order' else ([], [])

    def _autofill(self):
        super()._autofill()
        if self.env['clickerp.wa.config']._public_url():
            self.brochure_ids = [(0, 0, {'document_id': document.id, 'name': document.name, 'size': f'{max(document.file_size / 1048576, 0.1):.1f} MB'.replace('.', ','),
                                         'products': ', '.join(products.mapped('name'))}) for document, products in self._brochures()[0]]

    @api.depends('brochure_ids.selected')
    def _compute_state(self):
        super()._compute_state()

    def _analyse(self):
        state = super()._analyse()
        found, missing = self._brochures()
        notes = [self.env['sale.order']._brochure_note(missing)]
        if found and not self.env['clickerp.wa.config']._public_url():
            notes.append(self.env._('Brosur perlu alamat publik ClickERP (PUBLIC_BASE_URL).'))
        elif self.brochure_ids.filtered('selected') and state['channel_mode'] == 'official':
            notes.append(self.env._('Brosur tidak ikut terkirim: di luar 24 jam jalur resmi hanya menerima template. Kirim setelah pelanggan membalas.'))
        state['brochure_note'] = ' '.join(n for n in notes if n) or False
        return state

    def _companions(self, state):
        """Diperiksa ulang saat kirim: hanya brosur yang masih layak untuk penawaran ini."""
        items = super()._companions(state)
        if not self.env['clickerp.wa.config']._public_url():
            return items
        wanted = self.brochure_ids.filtered('selected').mapped('document_id')
        for document, products in self._brochures()[0]:
            if document.id in wanted:
                name, content, kind = document._quote_file()
                items.append({'name': name, 'content': content, 'mimetype': kind, 'body': self.env._('Brosur %s', ', '.join(products.mapped('name')))})
        return items


class WaComposerBrochure(models.TransientModel):
    _name = 'clickerp.wa.composer.brochure'
    _description = 'Brosur yang Ikut Dikirim'
    _order = 'id'

    composer_id = fields.Many2one('clickerp.wa.composer', required=True, ondelete='cascade')
    document_id = fields.Integer(readonly=True)
    selected = fields.Boolean('Kirim', default=True)
    name = fields.Char('Brosur', readonly=True)
    products = fields.Char('Produk', readonly=True)
    size = fields.Char('Ukuran', readonly=True)
