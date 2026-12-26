from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError

MANAGER = 'clickerp_wa_hub.group_wa_manager'
SALES_MANAGER = 'sales_team.group_sale_manager'
CATEGORIES = [('negotiation', 'Negosiasi'), ('transactional', 'Transaksional'), ('marketing', 'Promosi')]
INBOX_TYPES = [('sales_user', 'Nomor Sales'), ('cs_shared', 'CS Bersama'), ('finance', 'Keuangan'), ('hr', 'SDM'), ('system_erp', 'Sistem ERP')]
# Cakupan bawaan per jenis nomor: (model dokumen, jenis pesan). Admin dapat mempersempit atau memperluas.
SCOPE = {
    'sales_user': (['sale.order', 'crm.lead', 'res.partner', 'pi.inquiry'], ['negotiation', 'transactional']),
    'cs_shared': (['sale.order', 'res.partner', 'clickerp.helpdesk.ticket', 'pi.supplier.quotation'], ['negotiation', 'transactional']),
    'finance': (['account.move', 'sale.order'], ['transactional']),
    'hr': (['hr.applicant'], ['transactional', 'negotiation']),
    'system_erp': (['sale.order', 'account.move', 'generic'], ['transactional', 'marketing']),
}


class WaInbox(models.Model):
    _name = 'clickerp.wa.inbox'
    _description = 'Nomor WhatsApp'
    _inherit = ['mail.thread']
    _order = 'is_active desc, inbox_type, name'

    name = fields.Char('Nama Nomor', required=True, tracking=True)
    omni_inbox_id = fields.Char('ID di OmniCRM', required=True, copy=False, tracking=True)
    phone_e164 = fields.Char('Nomor WhatsApp', tracking=True)
    channel_type = fields.Selection([('official_api', 'WhatsApp Resmi (Cloud API)'), ('baileys', 'WhatsApp Biasa (Baileys)')], 'Jalur', required=True,
                                    default='baileys', tracking=True, help='Jalur resmi mewajibkan template setelah 24 jam sejak pesan terakhir pelanggan. '
                                    'Jalur biasa hanya untuk volume kecil.')
    inbox_type = fields.Selection(INBOX_TYPES, 'Jenis Nomor', required=True, default='cs_shared', tracking=True,
                                  help='Menentukan dokumen apa yang boleh dikirim dari nomor ini.')
    ownership_type = fields.Selection([('company_inventory', 'Inventaris Kantor'), ('personal_temp', 'Pribadi (Sementara)')], 'Kepemilikan', required=True,
                                      default='company_inventory', tracking=True, help='Nomor pribadi hanya sementara dan wajib punya rencana migrasi.')
    migration_plan = fields.Char('Rencana Migrasi', tracking=True, help='Kapan dan ke nomor kantor mana nomor pribadi ini dipindahkan.')
    owner_user_id = fields.Many2one('res.users', 'Pemegang Nomor', domain=[('share', '=', False)], tracking=True, index=True)
    binding_ids = fields.Many2many('clickerp.wa.model.binding', 'clickerp_wa_inbox_binding_rel', 'inbox_id', 'binding_id', string='Dokumen yang Boleh Dikirim')
    allow_negotiation = fields.Boolean('Negosiasi', tracking=True)
    allow_transactional = fields.Boolean('Transaksional', tracking=True)
    allow_marketing = fields.Boolean('Promosi', tracking=True)
    business_hour_from = fields.Float('Jam Mulai', default=8.0)
    business_hour_to = fields.Float('Jam Selesai', default=17.0)
    business_saturday = fields.Boolean('Sabtu Buka', default=True)
    business_sunday = fields.Boolean('Minggu Buka')
    permission_ids = fields.One2many('clickerp.wa.inbox.permission', 'inbox_id', 'Izin Pengguna')
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosongkan bila nomor dipakai semua perusahaan.')
    is_active = fields.Boolean('Aktif', tracking=True, copy=False)
    last_synced_at = fields.Datetime('Terakhir Disinkronkan', readonly=True, copy=False)

    _omni_unique = models.Constraint('unique(omni_inbox_id)', 'Nomor OmniCRM ini sudah terdaftar.')
    _hours = models.Constraint('CHECK(business_hour_from >= 0 AND business_hour_to <= 24 AND business_hour_from < business_hour_to)',
                               'Jam kerja tidak valid. Isi jam mulai yang lebih awal dari jam selesai.')

    @api.depends('name', 'phone_e164')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.name} ({rec.phone_e164})' if rec.phone_e164 else rec.name

    @api.model
    def _scope_values(self, inbox_type):
        names, kinds = SCOPE[inbox_type]
        bindings = self.env['clickerp.wa.model.binding'].sudo().search([('res_model', 'in', names)])
        return {'binding_ids': [Command.set(bindings.ids)], **{f'allow_{kind}': kind in kinds for kind, _label in CATEGORIES}}

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('binding_ids') and not any(vals.get(f'allow_{kind}') for kind, _label in CATEGORIES):
                vals.update(self._scope_values(vals.get('inbox_type') or 'cs_shared'))
        return super().create(vals_list)

    @api.onchange('inbox_type')
    def _onchange_inbox_type(self):
        if self.inbox_type:
            self.update(self._scope_values(self.inbox_type))

    def action_default_scope(self):
        for rec in self:
            rec.write(self._scope_values(rec.inbox_type))
        return True

    @api.constrains('inbox_type', 'binding_ids', 'owner_user_id', 'ownership_type', 'migration_plan', 'is_active')
    def _check_policy(self):
        for rec in self:
            if rec.inbox_type != 'hr' and any(b.is_hr for b in rec.binding_ids):
                raise ValidationError(self.env._('Dokumen SDM hanya boleh dikirim dari nomor berjenis SDM. Hapus dokumen itu dari “Dokumen yang Boleh Dikirim”.'))
            if not rec.is_active:
                continue
            if rec.inbox_type == 'sales_user' and not rec.owner_user_id:
                raise ValidationError(self.env._('Isi “Pemegang Nomor” sebelum mengaktifkan nomor Sales.'))
            if rec.ownership_type == 'personal_temp' and not (rec.migration_plan or '').strip():
                raise ValidationError(self.env._('Nomor pribadi hanya boleh dipakai sementara. Isi “Rencana Migrasi” dulu.'))

    def _covers(self, binding, category):
        self.ensure_one()
        return binding in self.binding_ids and self[f'allow_{category}']

    def _next_open(self, moment, tz):
        """Waktu kirim paling awal (UTC) menurut jam kerja nomor ini."""
        self.ensure_one()
        local = fields.Datetime.context_timestamp(self.with_context(tz=tz), moment)
        for _attempt in range(8):
            hour = local.hour + local.minute / 60
            closed = (local.weekday() == 5 and not self.business_saturday) or (local.weekday() == 6 and not self.business_sunday)
            if not closed and self.business_hour_from <= hour < self.business_hour_to:
                return moment + (local - fields.Datetime.context_timestamp(self.with_context(tz=tz), moment))
            opening = local.replace(hour=int(self.business_hour_from), minute=int(round(self.business_hour_from % 1 * 60)), second=0, microsecond=0)
            local = opening if not closed and hour < self.business_hour_from else opening + timedelta(days=1)
        return moment

    @api.model
    def _sync(self, remote):
        """Nomor baru masuk dalam keadaan nonaktif; jenis dan cakupannya diputuskan admin."""
        now, Inbox = fields.Datetime.now(), self.sudo()
        kinds = {'wa_cloud': 'official_api', 'wa_baileys': 'baileys', 'official_api': 'official_api', 'baileys': 'baileys'}
        for item in remote:
            channel = kinds.get(item.get('type') or item.get('channel_type'))
            if not channel or not item.get('id'):
                continue
            vals = {'channel_type': channel, 'last_synced_at': now}
            if item.get('phone_e164'):
                vals['phone_e164'] = item['phone_e164']
            inbox = Inbox.search([('omni_inbox_id', '=', str(item['id']))], limit=1)
            if inbox:
                if item.get('is_active') is False:
                    vals['is_active'] = False
                inbox.write(vals)
            else:
                Inbox.create({'omni_inbox_id': str(item['id']), 'name': item.get('name') or str(item['id']), **vals})


class WaInboxPermission(models.Model):
    _name = 'clickerp.wa.inbox.permission'
    _description = 'Izin Nomor WhatsApp per Pengguna'
    _inherit = ['mail.thread']
    _order = 'user_id, inbox_id, id desc'

    user_id = fields.Many2one('res.users', 'Pengguna', required=True, domain=[('share', '=', False)], index=True, ondelete='cascade', tracking=True)
    inbox_id = fields.Many2one('clickerp.wa.inbox', 'Nomor', required=True, index=True, ondelete='cascade', tracking=True)
    can_view = fields.Boolean('Lihat Percakapan', default=True, tracking=True)
    can_send_manual = fields.Boolean('Kirim di OmniCRM', tracking=True)
    can_send_from_erp = fields.Boolean('Kirim dari ClickERP', default=True, tracking=True)
    can_send_bulk = fields.Boolean('Kirim Massal', tracking=True, help='Promosi massal tetap memerlukan persetujuan.')
    can_act_as_backup = fields.Boolean('Pengganti (Delegasi)', tracking=True,
                                       help='Pengguna ini menggantikan pemegang nomor: boleh mengirim dokumen milik pemegang nomor sampai tanggal berakhir.')
    is_default_for_user = fields.Boolean('Nomor Utama', tracking=True, help='Nomor yang dipilih otomatis untuk pengguna ini.')
    allowed_binding_ids = fields.Many2many('clickerp.wa.model.binding', string='Batasi Dokumen', help='Kosong berarti mengikuti cakupan nomor.')
    valid_from = fields.Datetime('Berlaku Mulai', tracking=True)
    valid_until = fields.Datetime('Berlaku Sampai', tracking=True, help='Setelah waktu ini izin mati sendiri.')
    granted_by_id = fields.Many2one('res.users', 'Diberikan Oleh', readonly=True, default=lambda s: s.env.user, copy=False)
    grant_note = fields.Char('Catatan', tracking=True)
    validity = fields.Selection([('upcoming', 'Belum Mulai'), ('current', 'Berlaku'), ('expired', 'Berakhir')], 'Masa Berlaku', compute='_compute_validity')
    inbox_type = fields.Selection(related='inbox_id.inbox_type')
    company_id = fields.Many2one(related='inbox_id.company_id', store=True)

    _dates = models.Constraint('CHECK(valid_from IS NULL OR valid_until IS NULL OR valid_from < valid_until)',
                               '“Berlaku Sampai” harus setelah “Berlaku Mulai”.')

    @api.depends('user_id', 'inbox_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.user_id.name or "?"} · {rec.inbox_id.name or "?"}'

    @api.depends('valid_from', 'valid_until')
    def _compute_validity(self):
        now = fields.Datetime.now()
        for rec in self:
            rec.validity = 'upcoming' if rec.valid_from and rec.valid_from > now else 'expired' if rec.valid_until and rec.valid_until < now else 'current'

    @api.constrains('is_default_for_user', 'user_id', 'can_act_as_backup', 'valid_until', 'inbox_id')
    def _check_rows(self):
        for rec in self:
            if rec.is_default_for_user and self.sudo().search_count([('user_id', '=', rec.user_id.id), ('is_default_for_user', '=', True), ('id', '!=', rec.id)]):
                raise ValidationError(self.env._('%s sudah punya nomor utama. Matikan “Nomor Utama” yang lama dulu.', rec.user_id.name))
            if rec.can_act_as_backup and rec.inbox_id.sudo().owner_user_id != rec.user_id and not rec.valid_until:
                raise ValidationError(self.env._('Delegasi harus punya batas waktu. Isi “Berlaku Sampai”.'))

    # Yang boleh memberi izin: Pengelola WhatsApp (semua nomor) dan Manajer Penjualan (delegasi nomor Sales, bukan untuk dirinya).
    def _check_grantor(self):
        user = self.env.user
        if self.env.su or user.has_group(MANAGER):
            return
        for rec in self:
            if not (user.has_group(SALES_MANAGER) and rec.sudo().inbox_id.inbox_type == 'sales_user' and rec.can_act_as_backup and rec.valid_until):
                raise AccessError(self.env._('Manajer Penjualan hanya dapat memberi delegasi berbatas waktu untuk nomor Sales. '
                                             'Untuk izin lain, hubungi Pengelola WhatsApp.'))
            if rec.user_id == user:
                raise AccessError(self.env._('Anda tidak dapat memberi delegasi kepada diri sendiri. Minta Pengelola WhatsApp.'))
            if rec.can_send_bulk or rec.is_default_for_user:
                raise AccessError(self.env._('Delegasi tidak boleh memuat “Kirim Massal” atau “Nomor Utama”.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals['granted_by_id'] = self.env.user.id
        records = super().create(vals_list)
        records._check_grantor()
        return records

    def write(self, vals):
        vals.pop('granted_by_id', None)
        self._check_grantor()
        res = super().write(vals)
        self._check_grantor()
        return res

    def action_revoke(self):
        """Akhiri sekarang. Barisnya tetap ada sebagai riwayat."""
        now = fields.Datetime.now()
        for rec in self:
            start = min(rec.valid_from, now - timedelta(seconds=1)) if rec.valid_from else False
            rec.write({'valid_from': start, 'valid_until': now})
        return True

    @api.model
    def _current(self, user, extra=()):
        now = fields.Datetime.now()
        return self.sudo().search([('user_id', '=', user.id), '|', ('valid_from', '=', False), ('valid_from', '<=', now),
                                   '|', ('valid_until', '=', False), ('valid_until', '>', now), ('inbox_id.is_active', '=', True), *extra])
