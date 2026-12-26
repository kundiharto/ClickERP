import json
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain

STEPS = [('impact', 'Dampak'), ('handover', 'Serah Terima'), ('clearance', 'Aset dan Akses'), ('review', 'Tinjau dan Jadwalkan')]


class HcmOffboarding(models.Model):
    _name = 'hcm.offboarding'
    _description = 'Keluar Kerja'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'last_day desc, id desc'

    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='restrict', tracking=True)
    company_id = fields.Many2one('res.company', related='employee_id.company_id', store=True, index=True)
    reason_id = fields.Many2one('hr.departure.reason', 'Alasan Keluar', required=True, default=lambda s: s.env.ref('hr.departure_resigned', raise_if_not_found=False), tracking=True)
    notice_date = fields.Date('Tanggal Pemberitahuan', required=True, default=fields.Date.context_today, tracking=True)
    last_day = fields.Date('Hari Terakhir', compute='_compute_last_day', store=True, readonly=False, required=True, precompute=True, tracking=True)
    note = fields.Text('Catatan')
    successor_id = fields.Many2one('hr.employee', 'Penerima Serah Terima', compute='_compute_successor_id', store=True, readonly=False, precompute=True, tracking=True,
                                   help='Dipakai untuk semua pekerjaan yang belum punya penerima sendiri.')
    step = fields.Selection(STEPS, 'Langkah', default='impact', required=True)
    impact_ids = fields.One2many('hcm.offboarding.impact', 'offboarding_id', 'Pekerjaan yang Ditinggalkan')
    scanned = fields.Datetime('Terakhir Dipindai', readonly=True, copy=False)
    asset_ids = fields.Many2many('hcm.asset.handover', compute='_compute_asset_ids', string='Aset yang Dipegang')
    open_assets = fields.Integer('Aset Belum Kembali', compute='_compute_asset_ids')
    open_impacts = fields.Integer('Belum Diputuskan', compute='_compute_open_impacts')
    blocker = fields.Char('Yang Menahan', compute='_compute_blocker')
    departure_id = fields.Many2one('hr.employee.departure', readonly=True, copy=False)
    user_id = fields.Many2one('res.users', 'Akun Masuk', compute='_compute_user', compute_sudo=True)
    user_active = fields.Boolean('Akun Masih Aktif', compute='_compute_user', compute_sudo=True)
    state = fields.Selection([('draft', 'Disiapkan'), ('scheduled', 'Dijadwalkan'), ('done', 'Selesai'), ('cancelled', 'Dibatalkan')], 'Status', default='draft', required=True,
                             readonly=True, copy=False, tracking=True, index=True)

    _one_open = models.UniqueIndex("(employee_id) WHERE state IN ('draft', 'scheduled')", 'Karyawan ini sudah punya proses keluar yang berjalan.')
    _dates = models.Constraint('CHECK(last_day >= notice_date)', 'Hari terakhir tidak boleh sebelum tanggal pemberitahuan.')

    @api.depends('employee_id')
    def _compute_display_name(self):
        for record in self:
            record.display_name = self.env._('Keluar Kerja %s', record.employee_id.name or '')

    @api.depends('notice_date', 'employee_id')
    def _compute_last_day(self):
        for record in self:
            if record.notice_date and not record.last_day:
                record.last_day = record.notice_date + timedelta(days=self.env['hcm.policy']._for(record.employee_id.company_id).offboarding_days)

    @api.depends('employee_id')
    def _compute_successor_id(self):
        for record in self:
            record.successor_id = record.successor_id or record.employee_id.parent_id

    @api.depends('employee_id.hcm_handover_ids.state')
    def _compute_asset_ids(self):
        for record in self:
            record.asset_ids = record.employee_id.sudo().hcm_handover_ids.filtered(lambda h: h.state == 'held').ids
            record.open_assets = len(record.asset_ids)

    @api.depends('impact_ids.decision', 'impact_ids.count')
    def _compute_open_impacts(self):
        for record in self:
            record.open_impacts = len(record.impact_ids.filtered(lambda i: i.decision == 'pending' and i.count))

    @api.depends('employee_id.user_id.active')
    def _compute_user(self):
        for record in self:
            record.user_id = record.employee_id.with_context(active_test=False).user_id
            record.user_active = record.user_id.active

    @api.depends('state', 'open_assets', 'open_impacts', 'successor_id', 'employee_id')
    def _compute_blocker(self):
        for record in self:
            policy, notes = self.env['hcm.policy']._for(record.company_id), []
            if record.state == 'draft' and record.open_impacts and policy.impact_rule == 'block':
                notes.append(self.env._('%s pekerjaan belum diputuskan', record.open_impacts))
            if record.state in ('draft', 'scheduled') and record.open_assets and policy.asset_rule == 'block':
                notes.append(self.env._('%s aset belum dikembalikan', record.open_assets))
            record.blocker = '; '.join(notes) or False

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.successor_id == self.employee_id:
            self.successor_id = self.employee_id.parent_id

    # ------------------------------------------------------------------ pemindai dampak
    def _impact_sources(self):
        """Sumber dampak. Modul lain menambah barisnya sendiri lewat super().

        key, label, model, domain; owner = field pemilik yang dipindahkan, kind = 'user' atau 'employee' menurut isi field itu.
        Model yang tidak terpasang ditulis model=None: tampil sebagai "tidak tersedia", bukan nol.
        """
        self.ensure_one()
        person, user, _ = self.employee_id, self.employee_id.sudo().user_id, self.env._
        sources = [
            {'key': 'subordinate', 'label': _('Bawahan langsung'), 'model': 'hr.employee', 'domain': [('parent_id', '=', person.id)], 'owner': 'parent_id', 'kind': 'employee'},
            {'key': 'department', 'label': _('Departemen yang dipimpin'), 'model': 'hr.department', 'domain': [('manager_id', '=', person.id)], 'owner': 'manager_id', 'kind': 'employee'}]
        if user:
            sources.append({'key': 'activity', 'label': _('Kegiatan yang belum selesai'), 'model': 'mail.activity', 'domain': [('user_id', '=', user.id)], 'owner': 'user_id', 'kind': 'user'})
        return sources

    def action_scan(self):
        """Boleh diulang. Keputusan dan penerima yang sudah dipilih tidak hilang."""
        for record in self:
            known = {i.key: i for i in record.impact_ids}
            seen = set()
            for source in record._impact_sources():
                seen.add(source['key'])
                model = source.get('model')
                available = bool(model) and model in self.env
                count = self.env[model].sudo().search_count(source['domain']) if available else 0
                vals = {'label': source['label'], 'res_model': model if available else False, 'domain': json.dumps(source['domain'], default=str) if available else False,
                        'count': count, 'owner_field': source.get('owner') or False, 'owner_kind': source.get('kind') or False, 'critical': bool(source.get('critical')),
                        'status': 'available' if available else 'unavailable', 'note': source.get('note') or False}
                line = known.get(source['key'])
                if line:
                    if count and line.decision == 'done':
                        vals['decision'] = 'pending'
                    line.sudo().write(vals)
                else:
                    self.env['hcm.offboarding.impact'].sudo().create({'offboarding_id': record.id, 'key': source['key'], **vals})
            record.impact_ids.filtered(lambda i: i.key not in seen).sudo().unlink()
            record.sudo().scanned = fields.Datetime.now()
        return True

    # ------------------------------------------------------------------ langkah
    def _check_hr(self):
        if not self.env['hcm.policy']._can('manage_core_hr'):
            raise UserError(self.env._('Proses keluar kerja diurus bagian SDM.'))
        for record in self:
            if record.employee_id.sudo().user_id == self.env.user and not self.env.user._is_superuser():
                raise UserError(self.env._('Proses keluar Anda sendiri diurus rekan SDM yang lain.'))

    def action_next(self):
        self.ensure_one()
        keys = [k for k, _l in STEPS]
        if self.step == 'impact' and not self.scanned:
            self.action_scan()
        self.step = keys[min(len(keys) - 1, keys.index(self.step) + 1)]
        return True

    def action_previous(self):
        self.ensure_one()
        keys = [k for k, _l in STEPS]
        self.step = keys[max(0, keys.index(self.step) - 1)]
        return True

    def action_transfer_all(self):
        self._check_hr()
        for record in self:
            record.impact_ids.filtered(lambda i: i.decision == 'pending' and i.count and i.owner_field)._transfer()
        return True

    def action_schedule(self):
        """Menjadwalkan keluar. Akses berakhir pada harinya walau aset belum kembali; yang tertahan hanya penyelesaiannya."""
        self._check_hr()
        for record in self.filtered(lambda r: r.state == 'draft'):
            record.action_scan()
            if record.open_impacts and self.env['hcm.policy']._for(record.company_id).impact_rule == 'block':
                raise UserError(self.env._('Putuskan dulu %s pekerjaan yang ditinggalkan: alihkan, atau tandai dibiarkan.', record.open_impacts))
            departure = self.env['hr.employee.departure'].create({
                'employee_id': record.employee_id.id, 'departure_reason_id': record.reason_id.id, 'dismissal_date': record.notice_date, 'departure_date': record.last_day,
                'departure_description': record.note or False})
            record.sudo().write({'state': 'scheduled', 'departure_id': departure.id, 'step': 'review'})
            record.employee_id.sudo().hcm_handover_ids.filtered(lambda h: h.state == 'held').date_due = record.last_day
            if departure.action_date and departure.action_date <= fields.Date.context_today(self):
                departure.sudo().action_register()
        return True

    def action_cancel(self):
        self._check_hr()
        for record in self.filtered(lambda r: r.state in ('draft', 'scheduled')):
            if record.departure_id.apply_date:
                raise UserError(self.env._('%s sudah keluar. Aktifkan kembali dari data karyawannya bila memang bekerja lagi.', record.employee_id.name))
            if record.departure_id:
                record.employee_id.action_cancel_departure()
            record.employee_id.sudo().hcm_handover_ids.filtered(lambda h: h.state == 'held').date_due = False
            record.sudo().state = 'cancelled'
        return True

    def _try_finish(self):
        for record in self.filtered(lambda r: r.state == 'scheduled'):
            if record.employee_id.with_context(active_test=False).active or (record.open_assets and self.env['hcm.policy']._for(record.company_id).asset_rule == 'block'):
                continue
            record.sudo().state = 'done'
            record.sudo().message_post(body=self.env._('Proses keluar selesai. Semua transaksi, catatan, dan riwayat persetujuannya tetap tersimpan atas nama %s.', record.employee_id.name))

    @api.model
    def _cron_finish(self):
        self.sudo().search([('state', '=', 'scheduled')])._try_finish()

    def write(self, vals):
        if not self.env.su and vals.keys() & {'state', 'departure_id'}:
            raise UserError(self.env._('Status keluar kerja diubah lewat tombolnya.'))
        if not self.env.su and self.filtered(lambda r: r.state != 'draft') and vals.keys() & {'employee_id', 'last_day', 'notice_date', 'reason_id'}:
            raise UserError(self.env._('Jadwalnya sudah dibuat. Batalkan dulu bila tanggal atau alasannya perlu diubah.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        if self.filtered(lambda r: r.state not in ('draft', 'cancelled')):
            raise UserError(self.env._('Proses keluar yang sudah dijadwalkan disimpan sebagai riwayat.'))


class HcmOffboardingImpact(models.Model):
    _name = 'hcm.offboarding.impact'
    _description = 'Pekerjaan yang Ditinggalkan'
    _order = 'critical desc, count desc, id'

    offboarding_id = fields.Many2one('hcm.offboarding', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='offboarding_id.company_id', store=True)
    key = fields.Char(required=True)
    label = fields.Char('Pekerjaan', readonly=True)
    count = fields.Integer('Jumlah', readonly=True)
    critical = fields.Boolean('Penting', readonly=True)
    note = fields.Char('Keterangan', readonly=True)
    res_model = fields.Char(readonly=True)
    domain = fields.Char(readonly=True)
    owner_field = fields.Char(readonly=True)
    owner_kind = fields.Selection([('user', 'Pengguna'), ('employee', 'Karyawan')], readonly=True)
    status = fields.Selection([('available', 'Tersedia'), ('unavailable', 'Tidak Tersedia')], 'Data', default='available', readonly=True)
    successor_id = fields.Many2one('hr.employee', 'Dialihkan ke', help='Kosong berarti mengikuti penerima di atas.')
    decision = fields.Selection([('pending', 'Belum'), ('done', 'Dialihkan'), ('keep', 'Dibiarkan')], 'Keputusan', default='pending', required=True, readonly=True)
    moved = fields.Integer('Sudah Dialihkan', readonly=True)

    _key_unique = models.Constraint('unique(offboarding_id, key)', 'Sumber ini sudah ada.')

    def _domain(self):
        return Domain(json.loads(self.domain)) if self.domain else Domain.FALSE

    def action_open(self):
        self.ensure_one()
        if not self.res_model:
            raise UserError(self.env._('Datanya tidak tersedia di ClickERP ini.'))
        if not self.env[self.res_model].has_access('read'):
            raise UserError(self.env._('Isinya milik bagian lain, jadi hanya jumlahnya yang tampil. Anda tetap bisa mengalihkannya.'))
        return {'type': 'ir.actions.act_window', 'name': self.label, 'res_model': self.res_model, 'view_mode': 'list,form', 'domain': list(self._domain())}

    def action_transfer(self):
        self.offboarding_id._check_hr()
        self._transfer()
        return True

    def action_keep(self):
        self.offboarding_id._check_hr()
        self.sudo().write({'decision': 'keep'})
        return True

    def _transfer(self):
        for line in self.filtered(lambda i: i.owner_field and i.res_model):
            record = line.offboarding_id
            heir = line.successor_id or record.successor_id
            if not heir or heir == record.employee_id or not heir.active:
                raise UserError(self.env._('Pilih penerima yang masih aktif untuk “%s”.', line.label))
            target = heir if line.owner_kind == 'employee' else heir.sudo().user_id
            if not target:
                raise UserError(self.env._('%(name)s belum punya akun, jadi tidak bisa menerima “%(what)s”.', name=heir.name, what=line.label))
            records = self.env[line.res_model].sudo().search(line._domain())
            moved = line._reassign(records, target, heir)
            line.sudo().write({'decision': 'done', 'moved': line.moved + moved, 'count': self.env[line.res_model].sudo().search_count(line._domain())})

    def _reassign(self, records, target, heir):
        """Hanya pekerjaan yang masih terbuka (sesuai domain sumbernya) yang berganti penanggung jawab. Yang sudah selesai tetap atas nama lama."""
        person = self.offboarding_id.employee_id
        if self.owner_field == 'parent_id':
            records = records.filtered(lambda r: r != heir)
        records.write({self.owner_field: target.id})
        if hasattr(records, 'message_post') and self.key != 'activity':
            for record in records:
                record.message_post(body=self.env._('Dialihkan dari %(old)s ke %(new)s karena %(old)s keluar kerja.', old=person.name, new=heir.name))
        return len(records)
