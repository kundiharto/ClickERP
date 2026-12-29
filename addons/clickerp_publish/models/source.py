from lxml import etree

from odoo import api, fields, models
from odoo.fields import Domain

from odoo.addons.clickerp_approvals.models.gate import button_box

from .request import CLOSED

# jalan lama untuk hal yang sama; kodenya tetap ada, tombolnya tidak ditampilkan lagi
OLD_BUTTONS = ('action_pi_new_creative_request', 'action_pi_open_creative_requests', 'action_new_creative_request', 'action_open_creative_requests')

class ServiceSource(models.AbstractModel):
    """Dokumen yang bisa menjadi asal permintaan layanan.

    Pemakaian: `_inherit = ['crm.lead', 'clickerp.service.source.mixin']`. Tombolnya disisipkan sendiri, tanpa XML.
    - `_service_products()`: produk yang dibicarakan dokumen ini.
    - `_service_context()`: title, audience, references (daftar baris), due_date, priority, need. Jangan memuat harga beli, margin, atau pemasok.
    - `_service_documents()`: berkas yang ikut dibawa.
    Semuanya dipanggil dengan hak pengguna yang meminta."""
    _name = 'clickerp.service.source.mixin'
    _description = 'Mixin Asal Permintaan Layanan'

    service_request_open = fields.Integer('Layanan Berjalan', compute='_compute_service_requests')
    service_request_total = fields.Integer('Jumlah Layanan', compute='_compute_service_requests')
    service_can_request = fields.Boolean(compute='_compute_service_can_request')

    def _service_products(self):
        return self.env['product.template']

    def _service_context(self):
        return {}

    def _service_documents(self):
        return self.env['clickerp.documents.document']

    def _service_request_vals(self):
        return {}

    def _service_request_domain(self):
        self.ensure_one()
        return [('origin_model', '=', self._name), ('origin_id', '=', self.id)]

    def _service_attachments(self):
        """Lampiran dokumen ini sebagai Dokumen, tanpa menyalin yang sudah pernah disimpan."""
        self.ensure_one()
        Doc = self.env['clickerp.documents.document']
        docs = Doc.search([('res_model', '=', self._name), ('res_id', '=', self.id)])
        names = set(docs.mapped('name'))
        files = self.env['ir.attachment'].sudo().search([('res_model', '=', self._name), ('res_id', '=', self.id)]).filtered(lambda a: a.name not in names)
        if files:
            copies = Doc.sudo().browse(Doc.sudo().save_attachment_to_documents(files.ids, self.env.ref('clickerp_pi_creative.folder_pi_creative').id))
            copies.service_source = True        # folder pustaka terbuka bagi semua karyawan, sedangkan lampiran pelanggan tidak
            docs |= copies.sudo(self.env.su)
        return docs

    def _compute_service_requests(self):
        """Hanya yang boleh dibaca pengguna ini: pemohon biasa menghitung miliknya sendiri."""
        Request = self.env['pi.creative.request']
        readable = Request.has_access('read')
        for rec in self:
            domain = Domain(rec._service_request_domain()) if rec.id and readable else None
            rec.service_request_total = Request.search_count(domain) if domain is not None else 0
            rec.service_request_open = Request.search_count(domain & Domain('state', 'not in', CLOSED)) if rec.service_request_total else 0

    @api.depends_context('uid')
    def _compute_service_can_request(self):
        for rec in self:
            rec.service_can_request = bool(rec._origin.id and self.env['clickerp.service.registry']._available(rec._origin))

    def action_request_service(self):
        self.ensure_one()
        self.check_access('read')
        wizard = self.env['clickerp.service.request']._open_for(self, self.env.context.get('service_code'))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Minta Layanan'), 'res_model': wizard._name, 'res_id': wizard.id, 'views': [(False, 'form')], 'target': 'new'}

    def action_view_service_requests(self):
        self.ensure_one()
        listing = self.env.ref('clickerp_publish.view_request_origin_list').id
        return {'type': 'ir.actions.act_window', 'name': self.env._('Layanan: %s', self.display_name), 'res_model': 'pi.creative.request', 'domain': list(self._service_request_domain()),
                'views': [(listing, 'list'), (False, 'form')], 'context': {'create': False}}

    def _service_note(self, text):
        for record in self.sudo():
            if hasattr(record, '_message_log'):
                record._message_log(body=text, author_id=self.env.user.partner_id.id)

    # ------------------------------------------------------------------ tombol formulir
    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        box = button_box(arch) if view_type == 'form' and not arch.xpath("//button[@name='action_request_service']") else None
        if box is not None:
            for button in arch.iter('button'):
                if button.get('name') in OLD_BUTTONS:
                    button.set('invisible', '1')
            box.insert(0, etree.fromstring("""
                <button name="action_request_service" type="object" class="oe_stat_button" icon="add" groups="base.group_user" invisible="not id or not service_can_request">
                    <field name="service_can_request" invisible="1"/><div class="o_stat_info"><span class="o_stat_text">Minta Layanan</span></div>
                </button>"""))
            box.append(etree.fromstring("""
                <button name="action_view_service_requests" type="object" class="oe_stat_button" icon="fact_check" groups="base.group_user" invisible="not id or not service_request_total">
                    <div class="o_field_widget o_stat_info">
                        <span class="o_stat_value"><field name="service_request_open" nolabel="1"/> / <field name="service_request_total" nolabel="1"/></span>
                        <span class="o_stat_text">Layanan berjalan</span>
                    </div>
                </button>"""))
        return arch, view
