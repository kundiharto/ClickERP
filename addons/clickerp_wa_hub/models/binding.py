from odoo import Command, api, fields, models
from odoo.exceptions import ValidationError

from .inbox import CATEGORIES

GENERIC = 'generic'
MODES = [('disabled', 'Mati'), ('dry_run', 'Uji Coba (tidak dikirim)'), ('manual_only', 'Kirim Manual'), ('auto_enabled', 'Manual + Otomatis')]
# Dokumen dari modul yang mungkin tidak terpasang. Didaftarkan hanya bila modelnya ada.
CONDITIONAL = [
    ('pi.inquiry', 'Inquiry', 'owner_id', 'negotiation', ['clickerp_pi_core.group_pi_governance_admin']),
    ('hr.applicant', 'Pelamar', 'user_id', 'transactional', ['hr_recruitment.group_hr_recruitment_manager']),
    ('clickerp.helpdesk.ticket', 'Tiket Helpdesk', '', 'transactional', []),
    ('pi.supplier.quotation', 'Penawaran Pemasok (Sourcing)', 'owner_id', 'negotiation', ['clickerp_pi_core.group_pi_product_admin']),
]
# Tidak pernah bisa dikirim lewat WhatsApp: data SDM, data sistem, serta catatan internal biaya, margin, dan persetujuan.
DENIED_PREFIXES = ('hr.', 'hcm.', 'ir.', 'base.', 'mail.', 'bus.', 'discuss.', 'res.', 'resource.', 'payment.', 'sms.', 'mailing.', 'marketing.', 'rating.', 'website.',
                   'account.analytic.', 'account.loan', 'clickerp.wa.', 'clickerp.ai', 'clickerp.approval', 'clickerp.anomaly', 'clickerp.tax.', 'clickerp.payroll',
                   'clickerp.appraisal', 'clickerp.planning', 'clickerp.ownership', 'clickerp.document.summary', 'clickerp.documents.', 'clickerp.sign',
                   'pi.cost.', 'pi.price.', 'pi.pricing.', 'pi.supplier.', 'pi.verification', 'pi.decision', 'pi.discovery')
DENIED_MODULES = ('hr', 'clickerp_payroll', 'clickerp_appraisals', 'clickerp_planning')
OWNER_FIELDS = ('user_id', 'owner_id', 'invoice_user_id', 'responsible_id')


class WaModelBinding(models.Model):
    _name = 'clickerp.wa.model.binding'
    _description = 'Jenis Dokumen untuk WhatsApp'
    _inherit = ['mail.thread']
    _order = 'sequence, id'

    name = fields.Char('Nama Tampilan', required=True)
    model_id = fields.Many2one('ir.model', 'Jenis Dokumen', ondelete='cascade', copy=False, domain="[('id', 'in', selectable_model_ids)]",
                               help='Hanya dokumen yang punya kontak atau nomor telepon. Data karyawan, data sistem, biaya, dan margin tidak tersedia.')
    selectable_model_ids = fields.Many2many('ir.model', compute='_compute_selectable_model_ids')
    res_model = fields.Char('Model', required=True, readonly=True, help='“generic” menampung dokumen lain yang punya pelanggan atau nomor telepon.')
    sequence = fields.Integer(default=50)
    dispatch_mode = fields.Selection(MODES, 'Mode Kirim', required=True, default='dry_run', tracking=True,
                                     help='Uji Coba mencatat pesan tanpa menghubungi OmniCRM. Kirim Manual mengirim pesan sungguhan ke pelanggan. '
                                          'Manual + Otomatis juga mengizinkan kampanye di Otomasi Pemasaran. Pada mode lain, kampanye hanya mencatat uji coba.')
    owner_field = fields.Char('Field Penanggung Jawab', readonly=True)
    default_category = fields.Selection(CATEGORIES, 'Jenis Pesan Bawaan', required=True, default='transactional')
    free_group_ids = fields.Many2many('res.groups', string='Boleh Kirim Milik Siapa Pun',
                                      help='Grup yang tugasnya memang mencakup dokumen semua penanggung jawab. Pengguna lain perlu delegasi.')
    inbox_ids = fields.Many2many('clickerp.wa.inbox', 'clickerp_wa_inbox_binding_rel', 'binding_id', 'inbox_id', 'Nomor yang Boleh Mengirim', context={'active_test': False})
    is_hr = fields.Boolean(compute='_compute_is_hr')
    action_id = fields.Many2one('ir.actions.server', 'Menu Tindakan', readonly=True, ondelete='set null')

    _model_unique = models.Constraint('unique(res_model)', 'Jenis dokumen ini sudah terdaftar.')

    @api.depends('res_model')
    def _compute_is_hr(self):
        for rec in self:
            rec.is_hr = (rec.res_model or '').startswith('hr.')

    # ------------------------------------------------------------------ jenis dokumen yang ditambah admin
    @api.model
    def _is_denied(self, model):
        if model.startswith(DENIED_PREFIXES):
            return True
        module = self.env[model]._original_module or '' if model in self.env else ''
        return module.startswith('hr_') or module in DENIED_MODULES

    @api.model
    def _is_selectable(self, model):
        """Dokumen sungguhan (punya catatan aktivitas) yang menyimpan kontak atau nomor telepon."""
        if model not in self.env or self._is_denied(model):
            return False
        Model = self.env[model]
        if Model._abstract or Model._transient or not Model._auto or 'message_ids' not in Model._fields:
            return False
        partner = Model._fields.get('partner_id')
        return bool(partner and partner.comodel_name == 'res.partner') or any(f in Model._fields and Model._fields[f].type == 'char' for f in ('phone', 'partner_phone', 'mobile'))

    @api.depends_context('uid')
    def _compute_selectable_model_ids(self):
        taken = set(self.sudo().search([]).mapped('res_model'))
        names = [name for name in self.env.registry if name not in taken and self._is_selectable(name)]
        self.selectable_model_ids = self.env['ir.model'].sudo().search([('model', 'in', names)])

    @api.onchange('model_id')
    def _onchange_model_id(self):
        if self.model_id:
            self.name = self.model_id.sudo().name

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('model_id'):
                model = self.env['ir.model'].sudo().browse(vals['model_id'])
                if not self._is_selectable(model.model):
                    raise ValidationError(self.env._('“%s” tidak dapat dikirim lewat WhatsApp. Pilih dokumen yang punya kontak, bukan data karyawan, biaya, atau sistem.', model.name))
                owner = next((f for f in OWNER_FIELDS if f in self.env[model.model]._fields and self.env[model.model]._fields[f].comodel_name == 'res.users'), False)
                # Mode selalu mulai dari Uji Coba; menyalakan kirim sungguhan adalah langkah terpisah.
                vals.update(res_model=model.model, owner_field=owner, dispatch_mode='dry_run', name=vals.get('name') or model.name)
            elif not self.env.su:
                raise ValidationError(self.env._('Pilih “Jenis Dokumen” dulu.'))
        records = super().create(vals_list)
        records.filtered('model_id')._attach_action()
        return records

    def write(self, vals):
        if {'model_id', 'res_model', 'owner_field'} & set(vals) and not self.env.su:
            raise ValidationError(self.env._('Jenis dokumen tidak dapat diganti setelah disimpan. Matikan yang ini, lalu tambahkan yang baru.'))
        return super().write(vals)

    @api.constrains('inbox_ids', 'res_model')
    def _check_hr_inbox(self):
        for rec in self:
            if rec.is_hr and any(i.inbox_type != 'hr' for i in rec.sudo().inbox_ids):
                raise ValidationError(self.env._('Dokumen SDM hanya boleh dikirim dari nomor berjenis SDM.'))

    @api.model
    def _for_model(self, model):
        """Jenis dokumen untuk sebuah model; yang tak terdaftar memakai cadangan umum, kecuali data SDM dan data sistem."""
        binding = self.sudo().search([('res_model', '=', model)], limit=1)
        if binding or model == GENERIC or self._is_denied(model):
            return binding
        return self.sudo().search([('res_model', '=', GENERIC)], limit=1)

    @api.model
    def _seed_conditional(self):
        """Daftarkan dokumen dari modul yang terpasang, lalu pasang menu “Kirim WhatsApp” di Tindakan. Aman diulang."""
        Binding = self.sudo()
        for model, label, owner, category, groups in CONDITIONAL:
            if model in self.env and not Binding.search_count([('res_model', '=', model)]):
                refs = [self.env.ref(x, raise_if_not_found=False) for x in groups]
                Binding.create({'name': label, 'res_model': model, 'owner_field': owner or False, 'default_category': category,
                                'free_group_ids': [Command.set([g.id for g in refs if g])]})
        Binding.search([])._attach_action()
        self.env['clickerp.wa.template'].sudo()._seed_conditional()

    def _attach_action(self):
        for rec in self.sudo():
            if not rec.action_id and rec.res_model in self.env and rec.res_model not in ('sale.order', 'account.move'):
                model_id = self.env['ir.model']._get_id(rec.res_model)
                rec.action_id = self.env['ir.actions.server'].sudo().create({
                    'name': 'Kirim WhatsApp', 'model_id': model_id, 'binding_model_id': model_id, 'binding_view_types': 'form', 'state': 'code',
                    'group_ids': [Command.set(self.env.ref('base.group_user').ids)], 'code': "action = env['clickerp.wa.composer'].action_open(record._name, record.id)"})

    def action_scan_modules(self):
        self.check_access('write')
        self._seed_conditional()
        return {'type': 'ir.actions.client', 'tag': 'reload'}
