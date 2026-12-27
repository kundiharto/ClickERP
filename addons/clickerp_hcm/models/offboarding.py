import json
import logging
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain

_logger = logging.getLogger(__name__)
TODO = 'mail.mail_activity_data_todo'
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
    any_moved = fields.Boolean(compute='_compute_open_impacts')
    blocker = fields.Char('Yang Menahan', compute='_compute_blocker')
    departure_id = fields.Many2one('hr.employee.departure', readonly=True, copy=False)
    user_id = fields.Many2one('res.users', 'Akun Masuk', compute='_compute_user', compute_sudo=True)
    user_active = fields.Boolean('Akun Masih Aktif', compute='_compute_user', compute_sudo=True)
    is_late = fields.Boolean('Sudah Keluar', compute='_compute_is_late', help='Datanya sudah diarsipkan sebelum pekerjaannya diserahkan.')
    state = fields.Selection([('draft', 'Disiapkan'), ('scheduled', 'Dijadwalkan'), ('done', 'Selesai'), ('cancelled', 'Dibatalkan')], 'Status', default='draft', required=True,
                             readonly=True, copy=False, tracking=True, index=True)

    _one_open = models.UniqueIndex("(employee_id) WHERE state IN ('draft', 'scheduled')", 'Karyawan ini sudah punya proses keluar yang berjalan.')
    _dates = models.Constraint('CHECK(last_day >= notice_date)', 'Hari terakhir tidak boleh sebelum tanggal pemberitahuan.')

    @api.depends('employee_id')
    def _compute_display_name(self):
        for record in self:
            record.display_name = self.env._('Keluar Kerja %s', record.employee_id.name or '')

    @api.model
    def default_get(self, fields):
        """Kontrak yang sudah diberi tanggal akhir: tanggal itulah hari terakhirnya."""
        values, end = super().default_get(fields), self.env.context.get('default_dismissal_date')
        if end:
            end = self._fields['last_day'].to_date(end)
            values.update(last_day=end, notice_date=min(end, self._fields['last_day'].context_today(self)))
        return values

    @api.depends('notice_date', 'employee_id')
    def _compute_last_day(self):
        for record in self:
            if record.notice_date and not record.last_day:
                days = self.env['hcm.policy']._for(record.employee_id.company_id).offboarding_days if record.employee_id.active or not record.employee_id else 0
                record.last_day = record.notice_date + timedelta(days=days)

    @api.depends('employee_id.active', 'state')
    def _compute_is_late(self):
        for record in self:
            record.is_late = record.state == 'draft' and bool(record.employee_id) and not record.employee_id.active

    @api.depends('employee_id')
    def _compute_successor_id(self):
        for record in self:
            record.successor_id = record.successor_id or record.employee_id.parent_id

    @api.depends('employee_id.hcm_handover_ids.state')
    def _compute_asset_ids(self):
        for record in self:
            record.asset_ids = record.employee_id.sudo().hcm_handover_ids.filtered(lambda h: h.state == 'held').ids
            record.open_assets = len(record.asset_ids)

    @api.depends('impact_ids.decision', 'impact_ids.count', 'impact_ids.moved')
    def _compute_open_impacts(self):
        for record in self:
            record.open_impacts = len(record.impact_ids.filtered(lambda i: i.decision == 'pending' and i.count))
            record.any_moved = any(record.impact_ids.mapped('moved'))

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
            sources.append({'key': 'activity', 'label': _('Kegiatan yang belum selesai'), 'model': 'mail.activity', 'domain': self._activity_domain(user), 'owner': 'user_id', 'kind': 'user'})
        return sources

    @api.model
    def _activity_domain(self, users):
        """Tugas persetujuan tidak ikut di sini: ia berpindah bersama persetujuannya."""
        return [('user_id', 'in', users.ids), ('res_model', '!=', 'clickerp.approval.request')]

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
                note = ' '.join(filter(None, [not available and self.env._('Tidak Tersedia.'), source.get('note')]))
                vals = {'label': source['label'], 'res_model': model if available else False, 'domain': json.dumps(source['domain'], default=str) if available else False,
                        'count': count, 'owner_field': source.get('owner') or False, 'owner_kind': source.get('kind') or False, 'critical': bool(source.get('critical')),
                        'status': 'available' if available else 'unavailable', 'note': note or False}
                line = known.get(source['key'])
                if line and not vals['note']:
                    del vals['note']        # keterangan dari pengalihan sebelumnya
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
            if record.is_late:
                raise UserError(self.env._('%s sudah keluar, jadi tidak ada yang perlu dijadwalkan. Klik “Alihkan dan Selesaikan”.', record.employee_id.name))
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

    def action_finish_late(self):
        """Karyawannya sudah diarsipkan: yang belum diputuskan dialihkan sekaligus, lalu prosesnya selesai."""
        self._check_hr()
        self.ensure_one()
        if not self.is_late:
            raise UserError(self.env._('%s masih bekerja. Klik “Jadwalkan Keluar”.', self.employee_id.name))
        self._hand_over_rest()
        if self.open_impacts:
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
                'type': 'warning', 'message': self.env._('%s jenis pekerjaan belum bisa dialihkan. Baca keterangannya, lalu pilih penerima lain atau klik “Biarkan”.', self.open_impacts),
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
        self.sudo().state = 'done'
        return True

    # ------------------------------------------------------------------ hari terakhir
    def _final_handover(self):
        """Tepat sebelum akunnya ditutup: yang masuk sesudah dijadwalkan ikut berpindah. Kegagalan di sini tidak menahan penutupan akun."""
        for record in self:
            if self.env['hcm.policy']._for(record.company_id).final_handover:
                record._hand_over_rest()
            else:
                record.action_scan()
            if record.open_impacts:
                record._tell_hr()

    def _hand_over_rest(self):
        """Alihkan semua yang belum diputuskan. Yang ditandai “Dibiarkan” tidak disentuh."""
        self.ensure_one()
        self.action_scan()
        user = self.employee_id.sudo().user_id
        stays = bool(user.employee_ids.filtered('active') - self.employee_id)      # masih bekerja di perusahaan lain dengan akun yang sama
        moved = []
        for line in self.impact_ids.filtered(lambda i: i.count and i.decision != 'keep' and i.owner_field and i.res_model and not (stays and i.owner_kind == 'user')):
            before = line.moved
            try:
                with self.env.cr.savepoint():
                    line._transfer(final=True)
            except Exception:  # pylint: disable=broad-except
                _logger.warning('Serah terima %s pada %s gagal', line.key, self, exc_info=True)
                line.sudo().note = self.env._('Gagal dialihkan otomatis. Klik “Alihkan” untuk mencobanya lagi.')
            if line.moved > before:
                moved.append(f'{line.label}: {line.moved - before}')
        if moved:
            self.sudo().message_post(body=Markup('%s<ul>%s</ul>') % (self.env._('Sisa pekerjaan dialihkan ke penerimanya:'), Markup('').join(Markup('<li>%s</li>') % m for m in moved)))

    def _tell_hr(self):
        self.ensure_one()
        leaver, reminder = self.employee_id.sudo().user_id, self.env['hcm.policy']._for(self.company_id).reminder_user_id
        keeper = next((u for u in (self.create_uid, reminder) if u.active and not u._is_superuser() and u != leaver), None)
        if keeper:
            self.sudo().activity_schedule(TODO, user_id=keeper.id, summary=self.env._('Pekerjaan %s belum semuanya berpindah', self.employee_id.name),
                                          note=self.env._('%s jenis pekerjaan masih atas namanya. Pilih penerimanya, lalu klik “Alihkan”.', self.open_impacts))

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
    _order = 'count desc, moved desc, status desc, critical desc, id'      # yang masih harus diurus selalu di atas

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
    moved = fields.Integer('Berpindah', default=0, readonly=True)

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

    def _heir(self, final=False):
        """Penerima baris ini, lalu penerima umumnya. Pada hari terakhir, yang sudah tidak aktif diganti atasan karyawan yang keluar."""
        self.ensure_one()
        record, by_user = self.offboarding_id, self.owner_kind != 'employee'
        chosen = self.successor_id or record.successor_id
        if final:
            above = record.employee_id._hcm_superior(with_account=by_user)
            chosen = next((e for e in (self.successor_id, record.successor_id, above)
                           if e and e.active and e != record.employee_id and (not by_user or e.sudo().user_id.active)), chosen.browse())
        return chosen

    def _transfer(self, final=False):
        """Baris yang masih bersisa tetap “Belum”, dengan sebabnya."""
        for line in self.filtered(lambda i: i.owner_field and i.res_model):
            record, _ = line.offboarding_id, self.env._
            heir = line._heir(final)
            if not heir and final:
                line.sudo().note = _('Belum ada penerima yang masih aktif.')
                continue
            if not heir or heir == record.employee_id or not heir.active:
                raise UserError(_('Pilih penerima yang masih aktif untuk “%s”.', line.label))
            user = heir.sudo().user_id
            target = heir if line.owner_kind == 'employee' else user
            if not target:
                raise UserError(_('%(name)s belum punya akun, jadi tidak bisa menerima “%(what)s”.', name=heir.name, what=line.label))
            records = self.env[line.res_model].sudo().search(line._domain())
            highlights = line._highlights(records)
            moved = line._reassign(records.with_context(mail_auto_subscribe_no_notify=True, mail_notrack=True, mail_activity_quick_update=True), target, heir)
            left = self.env[line.res_model].sudo().search_count(line._domain())
            line.sudo().write({'decision': 'pending' if left else 'done', 'moved': line.moved + moved, 'count': left,
                               'note': _('%(left)s belum bisa dialihkan ke %(name)s. Pilih penerima lain.', left=left, name=heir.name) if left else line._access_note(target)})
            if moved and user.active:
                line._tell_heir(user, moved, highlights)

    def _access_note(self, target):
        """Tetap dialihkan, karena akun yang mati lebih buruk. Yang kurang haknya disebutkan supaya bisa segera dibereskan."""
        if self.owner_kind != 'user' or self.key == 'activity' or self.env[self.res_model].with_user(target).has_access('read'):
            return False
        return self.env._('%s belum bisa membuka isinya. Minta administrator menambah perannya.', target.name)

    def _highlights(self, records):
        """Yang perlu didahulukan penerimanya, sebagai Markup. Diisi modul pemilik datanya."""
        return []

    def _tell_heir(self, user, moved, highlights):
        """Satu tugas untuk semua yang diterimanya, bukan satu pemberitahuan per dokumen."""
        name = self.offboarding_id.employee_id.name
        summary, Activity = self.env._('Serah terima dari %s', name), self.env['mail.activity'].sudo()
        item = Markup('<li>%s: %s%s</li>') % (self.label, moved, (Markup('<br/>%s ') % self.env._('Dahulukan:') + Markup(', ').join(highlights)) if highlights else '')
        found = Activity.search([('user_id', '=', user.id), ('res_model', '=', False), ('summary', '=', summary)], limit=1)
        if found:
            found.note = (found.note or Markup('')) + Markup('<ul>%s</ul>') % item
        else:
            Activity.create({'activity_type_id': self.env.ref(TODO).id, 'summary': summary, 'user_id': user.id, 'date_deadline': fields.Date.context_today(self),
                             'note': Markup('<p>%s</p><ul>%s</ul>') % (self.env._('Pekerjaan ini sekarang atas nama Anda:'), item)})

    def _reassign(self, records, target, heir):
        """Hanya pekerjaan yang masih terbuka (sesuai domain sumbernya) yang berganti penanggung jawab. Yang sudah selesai tetap atas nama lama. → jumlah yang berpindah."""
        person, field, count = self.offboarding_id.employee_id, self.owner_field, len(records)
        if field == 'parent_id' and heir in records:        # penerimanya bawahan orang yang keluar: naik ke atasannya
            heir.sudo().parent_id = person._hcm_superior()
            records -= heir
        if records._fields[field].type == 'many2many':
            records.write({field: [(3, person.sudo().user_id.id), (4, target.id)]})
        else:
            records.write({field: target.id})
        if records and hasattr(records, '_message_log_batch') and self.key != 'activity':
            body = self.env._('Dialihkan dari %(old)s ke %(new)s karena %(old)s keluar kerja.', old=person.name, new=heir.name)
            records._message_log_batch(bodies=dict.fromkeys(records.ids, body))
        return count
