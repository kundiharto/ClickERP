from odoo import api, fields, models
from odoo.exceptions import UserError


class SendWizard(models.TransientModel):
    _name = 'clickerp.sign.send.wizard'
    _description = 'Minta Tanda Tangan'

    template_id = fields.Many2one('clickerp.sign.template', 'Templat')
    name = fields.Char('Nama Dokumen', required=True)
    line_ids = fields.One2many('clickerp.sign.send.wizard.line', 'wizard_id', 'Penandatangan')
    signing_order = fields.Boolean('Penandatanganan Berurutan')
    valid_until = fields.Date('Berlaku Sampai')
    reminder_days = fields.Integer('Pengingat Tiap (hari)', default=0)
    message = fields.Text('Pesan')
    cc_partner_ids = fields.Many2many('res.partner', 'clickerp_sign_wiz_cc_rel', 'wizard_id', 'partner_id', string='Tembusan (CC)')
    folder_id = fields.Many2one(
        'clickerp.documents.folder', 'Simpan Hasil di Folder',
        help='Kosong: masuk Kotak Masuk dan hanya terbaca orang yang boleh membuka data asalnya. Kontrak karyawan selalu hanya terbaca petugas SDM.')
    res_model = fields.Char()
    res_id = fields.Integer()
    res_ids = fields.Json('Dokumen Terpilih', help='Diisi bila beberapa baris dipilih dari daftar.')
    record_count = fields.Integer('Jumlah Dokumen', compute='_compute_record_count')

    subject_role_name = fields.Char(compute='_compute_subject_role_name')

    @api.depends('line_ids.role_id')
    def _compute_subject_role_name(self):
        for wizard in self:
            wizard.subject_role_name = wizard.line_ids.role_id._subject().name

    @api.depends('res_ids', 'res_id')
    def _compute_record_count(self):
        for wizard in self:
            wizard.record_count = len(wizard.res_ids or []) or 1

    @api.model
    def _open(self):
        wiz = self.create({})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Minta Tanda Tangan'), 'res_model': self._name, 'res_id': wiz.id, 'view_mode': 'form', 'target': 'new'}

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            tpl = self.env['clickerp.sign.template'].browse(vals.get('template_id') or self.env.context.get('default_template_id'))
            if tpl:
                vals.setdefault('template_id', tpl.id)
                vals.setdefault('name', tpl.name)
                if tpl.valid_days:
                    vals.setdefault('valid_until', fields.Date.add(fields.Date.context_today(self), days=tpl.valid_days))
                vals.setdefault('line_ids', [(0, 0, line) for line in self._lines_for_roles(tpl.item_ids.role_id.sorted('sequence'), {})])
            res_model, res_id = self.env.context.get('default_res_model'), self.env.context.get('default_res_id')
            if res_model in self.env and hasattr(self.env[res_model], '_clickerp_sign_folder') and (closed := self.env[res_model]._clickerp_sign_folder()):
                vals.setdefault('folder_id', closed.id)
            if res_model and res_id and res_model in self.env:
                record = self.env[res_model].browse(res_id).exists()
                partner = self.new({'res_model': res_model, 'res_id': res_id})._record_partner()
                if partner:
                    lines = [cmd[2] for cmd in vals.get('line_ids', []) if cmd[0] == 0]
                    subject = self.env['clickerp.sign.role'].browse([line['role_id'] for line in lines])._subject()
                    for line in [line for line in lines if line['role_id'] == subject.id][:1]:
                        line['partner_id'] = partner.id
                vals.setdefault('res_model', res_model)
                vals.setdefault('res_id', res_id)
                if record:
                    vals.setdefault('name', record.display_name)
            elif res_model and vals.get('res_ids'):
                vals.setdefault('res_model', res_model)
                vals['name'] = self.env._('%s dokumen', len(vals['res_ids']))
        return super().create(vals_list)

    @api.model
    def _lines_for_roles(self, roles, partner_by_role, first_partner_id=False):
        """Baris penandatangan untuk peran templat; penandatangan yang sudah dipilih dipertahankan menurut perannya. Kontak dokumennya masuk ke peran
        yang bertanda Untuk Pihak Dokumen. Tanpa tanda, ia hanya ditebak di baris pertama bila belum ada yang dipilih."""
        kept, subject = any(partner_by_role.get(r.id) for r in roles), roles._subject()
        return [{'role_id': r.id, 'order': i + 1, 'partner_id': partner_by_role.get(r.id) or (first_partner_id if r == subject and (r.is_subject or not kept) else False)}
                for i, r in enumerate(roles)]

    def _record_partner(self):
        """Kontak dokumennya. Kosong bila banyak dokumen: tiap dokumen memakai kontaknya sendiri."""
        record = self.env[self.res_model].browse(self.res_id).exists() if self.res_id and self.res_model in self.env else None
        return record._clickerp_sign_partner() if record and hasattr(record, '_clickerp_sign_partner') else self.env['res.partner']

    @api.onchange('template_id')
    def _onchange_template_id(self):
        tpl = self.template_id
        if tpl:
            self.name = self.name or tpl.name
            if tpl.valid_days:
                self.valid_until = fields.Date.add(fields.Date.context_today(self), days=tpl.valid_days)
            chosen = {l.role_id.id: l.partner_id.id for l in self.line_ids if l.partner_id}
            self.line_ids = [(5, 0, 0)] + [(0, 0, vals) for vals in self._lines_for_roles(
                tpl.item_ids.role_id.sorted('sequence'), chosen, (self._subject_line().partner_id or self._record_partner()).id)]

    def _subject_line(self):
        subject = self.line_ids.role_id._subject()
        return self.line_ids.filtered(lambda l: l.role_id == subject)[:1]

    def _make_request(self):
        self.ensure_one()
        if not self.template_id:
            raise UserError(self.env._('Pilih templat tanda tangan.'))
        if self.res_ids:
            return self._make_requests()
        if not self.line_ids or any(not l.partner_id for l in self.line_ids):
            raise UserError(self.env._('Isi kontak untuk setiap penandatangan.'))
        return self.env['clickerp.sign.request'].create(self._request_vals(self.name, self.res_id))

    def _make_requests(self):
        """Satu permintaan untuk tiap baris yang dipilih. Peran untuk pihak dokumen yang dikosongkan diisi kontak dokumennya. Bila ada yang belum lengkap, tidak satu pun dibuat."""
        first = self._subject_line()
        if not first or any(not l.partner_id for l in self.line_ids - first):
            raise UserError(self.env._('Isi kontak untuk setiap penandatangan. Hanya peran %s yang boleh kosong: isinya mengikuti kontak tiap dokumen.', self.subject_role_name or '-'))
        records = self.env[self.res_model].browse(self.res_ids).exists()
        partners = {record: first.partner_id or record._clickerp_sign_partner() for record in records}
        incomplete = [record.display_name for record, partner in partners.items() if not partner.email]
        if incomplete:
            raise UserError(self.env._('Belum ada yang dikirim. Dokumen ini belum punya kontak dengan alamat email:\n%s', '\n'.join(incomplete)))
        return self.env['clickerp.sign.request'].create([self._request_vals(record.display_name, record.id, partner) for record, partner in partners.items()])

    def _request_vals(self, name, res_id, first_partner=None):
        return {
            'name': name, 'template_id': self.template_id.id, 'signing_order': self.signing_order,
            'valid_until': self.valid_until, 'reminder_days': self.reminder_days, 'message': self.message,
            'cc_partner_ids': [(6, 0, self.cc_partner_ids.ids)], 'folder_id': self.folder_id.id,
            'res_model': self.res_model or False, 'res_id': res_id or False,
            'signer_ids': [(0, 0, {'role_id': l.role_id.id, 'partner_id': (l.partner_id or first_partner).id, 'order': l.order,
                                   'extra_auth': l.extra_auth}) for l in self.line_ids],
        }

    def _open_request(self, req):
        if len(req) > 1:
            return {'type': 'ir.actions.act_window', 'name': self.env._('Permintaan Tanda Tangan'), 'res_model': req._name, 'view_mode': 'list,form',
                    'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', req.ids)]}
        return {'type': 'ir.actions.act_window', 'res_model': req._name, 'res_id': req.id, 'view_mode': 'form'}

    def action_send(self):
        req = self._make_request()
        req.action_send()
        return self._open_request(req)

    def action_save_draft(self):
        return self._open_request(self._make_request())


class SendWizardLine(models.TransientModel):
    _name = 'clickerp.sign.send.wizard.line'
    _description = 'Penandatangan (Wizard)'

    wizard_id = fields.Many2one('clickerp.sign.send.wizard', required=True, ondelete='cascade')
    role_id = fields.Many2one('clickerp.sign.role', 'Peran', required=True)
    partner_id = fields.Many2one('res.partner', 'Kontak')
    order = fields.Integer('Urutan', default=1)
    extra_auth = fields.Selection([('none', 'Tautan email saja'), ('email_code', 'Tautan + kode email')], 'Verifikasi', default='none')


class Document(models.Model):
    _inherit = 'clickerp.documents.document'

    def action_request_signature(self):
        """Dari Dokumen: PDF dijadikan templat sekali pakai dengan satu kolom tanda tangan di halaman terakhir."""
        self.ensure_one()
        if self.type != 'binary' or self.mimetype != 'application/pdf' or not self.datas:
            raise UserError(self.env._('Hanya berkas PDF yang dapat dimintakan tanda tangan.'))
        role = self.env.ref('clickerp_sign.role_party1')
        tpl = self.env['clickerp.sign.template'].create({
            'name': self.name, 'datas': self.datas, 'file_name': self.name,
            'item_ids': [(0, 0, {'name': self.env._('Tanda tangan'), 'type': 'signature', 'role_id': role.id,
                                 'page': 1, 'pos_x': 60.0, 'pos_y': 85.0, 'width': 30.0, 'height': 8.0})]})
        wiz = self.env['clickerp.sign.send.wizard'].with_context(default_template_id=tpl.id).create({'folder_id': self.folder_id.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Minta Tanda Tangan'), 'res_model': wiz._name, 'res_id': wiz.id, 'view_mode': 'form', 'target': 'new'}
