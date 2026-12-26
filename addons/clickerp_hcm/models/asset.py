from odoo import api, fields, models
from odoo.exceptions import UserError

CONDITIONS = [('good', 'Baik'), ('worn', 'Ada Tanda Pakai'), ('damaged', 'Rusak'), ('lost', 'Hilang'), ('unknown', 'Belum Dicatat')]


class HcmAssetHandover(models.Model):
    """Satu baris per masa pakai. Pemegang saat ini tetap di maintenance.equipment.employee_id; baris ini menyimpan bukti dan riwayatnya."""
    _name = 'hcm.asset.handover'
    _description = 'Serah Terima Aset'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_out desc, id desc'

    equipment_id = fields.Many2one('maintenance.equipment', 'Aset', required=True, index=True, ondelete='restrict')
    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, index=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', related='employee_id.company_id', store=True, index=True)
    serial_no = fields.Char(related='equipment_id.serial_no', string='Nomor Seri')
    category_id = fields.Many2one(related='equipment_id.category_id', string='Kategori', store=True)
    date_out = fields.Date('Diserahkan', required=True, default=fields.Date.context_today, tracking=True)
    condition_out = fields.Selection(CONDITIONS[:3] + CONDITIONS[4:], 'Kondisi Saat Diserahkan', default='good', required=True, tracking=True)
    note_out = fields.Char('Catatan Penyerahan')
    photo_out = fields.Binary('Bukti Penyerahan', attachment=True)
    officer_out_id = fields.Many2one('res.users', 'Petugas Penyerahan', default=lambda s: s.env.user, readonly=True)
    date_due = fields.Date('Harus Kembali', tracking=True, help='Terisi sendiri saat karyawan akan keluar.')
    date_in = fields.Date('Dikembalikan', readonly=True, copy=False, tracking=True)
    condition_in = fields.Selection(CONDITIONS, 'Kondisi Saat Kembali', copy=False, tracking=True)
    note_in = fields.Char('Catatan Pengembalian', copy=False)
    photo_in = fields.Binary('Bukti Pengembalian', attachment=True, copy=False)
    officer_in_id = fields.Many2one('res.users', 'Petugas Penerima', readonly=True, copy=False)
    state = fields.Selection([('held', 'Dipegang'), ('returned', 'Kembali'), ('lost', 'Hilang'), ('waived', 'Dilepas')], 'Status', default='held', required=True, readonly=True,
                             copy=False, tracking=True, index=True)
    waive_reason = fields.Char('Alasan Dilepas', copy=False, tracking=True)

    _one_holder = models.UniqueIndex("(equipment_id) WHERE state = 'held'", 'Aset ini masih dipegang orang lain. Catat pengembaliannya dulu.')
    _dates = models.Constraint('CHECK(date_in IS NULL OR date_in >= date_out)', 'Tanggal kembali tidak boleh sebelum tanggal diserahkan.')

    @api.depends('equipment_id', 'employee_id')
    def _compute_display_name(self):
        for handover in self:
            handover.display_name = f"{handover.equipment_id.name or ''} · {handover.employee_id.name or ''}"

    @api.model_create_multi
    def create(self, vals_list):
        """Mencatat serah terima sama dengan menetapkan pemegangnya di data aset."""
        self.flush_model(['state'])     # pengembalian yang baru dicatat harus sudah tersimpan sebelum pemegang berikutnya
        handovers = super().create(vals_list)
        for handover in handovers.filtered(lambda h: h.state == 'held' and h.equipment_id.sudo().employee_id != h.employee_id):
            handover.equipment_id.sudo().with_context(hcm_handover=True).write({'equipment_assign_to': 'employee', 'employee_id': handover.employee_id.id})
        return handovers

    def _close(self, state, vals):
        held = self.filtered(lambda h: h.state == 'held')
        if not held:
            raise UserError(self.env._('Aset ini tidak sedang dipegang.'))
        for handover in held:
            handover.sudo().write({'state': state, 'date_in': max(fields.Date.context_today(self), handover.date_out), 'officer_in_id': self.env.uid, **vals})
            handover.sudo().activity_unlink(['mail.mail_activity_data_todo'])
            if handover.equipment_id.sudo().employee_id == handover.employee_id:
                handover.equipment_id.sudo().with_context(hcm_handover=True).write({'employee_id': False})
        self.env['hcm.offboarding'].sudo().search([('employee_id', 'in', held.employee_id.ids), ('state', '=', 'scheduled')])._try_finish()
        return True

    def action_return(self):
        for handover in self:
            if handover.employee_id.sudo().user_id == self.env.user:
                raise UserError(self.env._('Pengembalian aset Anda sendiri dicatat petugas lain.'))
            condition = handover.condition_in or 'good'
            handover._close('lost' if condition == 'lost' else 'returned', {'condition_in': condition})
        return True

    def action_waive(self):
        """Melepas kewajiban: hanya Manajer SDM, dengan alasan, dan tercatat."""
        if not self.env['hcm.policy']._can('manage_policies'):
            raise UserError(self.env._('Kewajiban aset hanya bisa dilepas Manajer SDM.'))
        for handover in self:
            if handover.employee_id.sudo().user_id == self.env.user:
                raise UserError(self.env._('Kewajiban aset Anda sendiri dilepas Manajer SDM yang lain.'))
            if not (handover.waive_reason or '').strip():
                raise UserError(self.env._('Tulis dulu alasan dilepasnya %s.', handover.equipment_id.name))
            handover._close('waived', {'condition_in': handover.condition_in or 'unknown'})
            self.env['hcm.audit.log']._record('waive_asset', handover.employee_id.sudo(), handover.equipment_id.name, handover.waive_reason)
        return True

    def write(self, vals):
        if not self.env.su and vals.keys() & {'state', 'date_in', 'officer_in_id', 'officer_out_id'}:
            raise UserError(self.env._('Status serah terima diubah lewat tombolnya.'))
        if not self.env.su and vals.keys() & {'equipment_id', 'employee_id'}:
            raise UserError(self.env._('Aset dan pemegangnya tidak bisa diganti di sini. Catat pengembalian, lalu buat serah terima baru.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Riwayat serah terima tidak bisa dihapus.'))

    @api.model
    def _adopt_existing(self):
        """Aset yang sudah dipegang sebelum modul ini ada, supaya ikut terhitung saat orangnya keluar."""
        held = self.search([('state', '=', 'held')]).equipment_id
        for equipment in self.env['maintenance.equipment'].search([('employee_id', '!=', False), ('id', 'not in', held.ids)]):
            self.create({'equipment_id': equipment.id, 'employee_id': equipment.employee_id.id, 'date_out': equipment.assign_date or fields.Date.context_today(self),
                         'condition_out': 'unknown', 'note_out': self.env._('Tercatat dari data aset yang sudah ada')})


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    hcm_handover_ids = fields.One2many('hcm.asset.handover', 'equipment_id', 'Riwayat Pemegang')
    hcm_handover_id = fields.Many2one('hcm.asset.handover', compute='_compute_hcm_handover_id')

    @api.depends('hcm_handover_ids.state')
    def _compute_hcm_handover_id(self):
        for equipment in self:
            equipment.hcm_handover_id = equipment.hcm_handover_ids.filtered(lambda h: h.state == 'held')[:1]

    @api.model_create_multi
    def create(self, vals_list):
        equipments = super().create(vals_list)
        equipments._hcm_follow_holder()
        return equipments

    def write(self, vals):
        res = super().write(vals)
        if vals.keys() & {'employee_id', 'equipment_assign_to'} and not self.env.context.get('hcm_handover'):
            self._hcm_follow_holder()
        return res

    def _hcm_follow_holder(self):
        """Pemegang yang diganti langsung di data aset tetap meninggalkan riwayat."""
        Handover = self.env['hcm.asset.handover'].sudo()
        for equipment in self.sudo():
            current = Handover.search([('equipment_id', '=', equipment.id), ('state', '=', 'held')], limit=1)
            if current.employee_id == equipment.employee_id:
                continue
            if current:
                current.write({'state': 'returned', 'date_in': max(fields.Date.context_today(self), current.date_out), 'condition_in': current.condition_in or 'unknown',
                               'officer_in_id': self.env.uid, 'note_in': current.note_in or self.env._('Pemegang diganti di data aset')})
            if equipment.employee_id:
                Handover.create({'equipment_id': equipment.id, 'employee_id': equipment.employee_id.id, 'officer_out_id': self.env.uid})

    def action_hcm_handover(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Serah Terima %s', self.name), 'res_model': 'hcm.asset.handover', 'view_mode': 'list,form',
                'domain': [('equipment_id', '=', self.id)], 'context': {'default_equipment_id': self.id}}
