from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

NAMES = {       # nama bawaan yang belum berbahasa Indonesia; yang sudah diubah orang tidak disentuh
    'Work': 'Masuk Kerja', 'Overtime hours non recoverable - 150%': 'Lembur Dibayar 150%', 'Out Of Contract': 'Di Luar Masa Kontrak', 'Generic Time Off': 'Cuti Umum', 'Compensatory Time Off': 'Cuti Pengganti',
    'Work from home': 'Bekerja dari Rumah', 'Leave without pay': 'Cuti Tanpa Gaji', 'Guaranteed monthly wage illness': 'Sakit', 'Legal leave employee': 'Cuti Tahunan', 'Public holiday': 'Hari Libur',
    'Bereavement Leave': 'Cuti Berkabung', 'Marriage Leave': 'Cuti Menikah', 'Maternity Leave': 'Cuti Melahirkan', 'Paternity Leave': 'Cuti Istri Melahirkan', 'Overtime 1': 'Lembur 1', 'Overtime 2': 'Lembur 2'}


class HrWorkEntryType(models.Model):
    _inherit = 'hr.work.entry.type'

    time_off_selectable = fields.Boolean('Muncul di Ajukan Cuti', help='Matikan untuk jenis yang hanya dipakai penggajian, misalnya lembur. Payroll dan pengajuan yang sudah ada tidak berubah.')
    hcm_selectable_chosen = fields.Boolean('Pilihan Orang', readonly=True, copy=False)      # sudah pernah diatur orang, jadi tidak lagi ditentukan sendiri

    def write(self, vals):
        if 'time_off_selectable' in vals and not self.env.su and 'hcm_selectable_chosen' not in vals:
            vals = dict(vals, hcm_selectable_chosen=True)
        return super().write(vals)

    # ------------------------------------------------------------------ yang bukan cuti tidak ditawarkan kepada karyawan
    def _hcm_hide_non_leave(self):
        """Isian awal, dipanggil sekali saat pemasangan atau pembaruan. Ukurannya sifat jenisnya: yang dihitung sebagai jam kerja bukan cuti.
        Dilewati: yang pernah diatur orang, dan yang benar-benar dipakai mengajukan setahun terakhir (misalnya bekerja dari rumah).
        Jenis yang ditambahkan sesudahnya tidak disembunyikan sendiri; ia tampil sampai Manajer SDM mematikannya."""
        rows = self.sudo().filtered(lambda t: t.count_as == 'working_time' and t.time_off_selectable and not t.hcm_selectable_chosen)
        if not rows:
            return rows
        since = fields.Date.context_today(self) - relativedelta(years=1)
        used = {kind.id for kind, in self.env['hr.leave'].sudo()._read_group([('work_entry_type_id', 'in', rows.filtered('amount_rate').ids), ('state', '=', 'validate'), ('request_date_from', '>=', since)], ['work_entry_type_id'])}
        rows = rows.filtered(lambda t: t.id not in used)
        rows.with_context(tracking_disable=True).time_off_selectable = False
        return rows

    @api.model
    def _hcm_indonesian_names(self):
        """Mengikuti `_clickerp_complete_translations`: hanya mengisi yang di bahasa Indonesia masih sama dengan Inggrisnya."""
        if 'id_ID' not in dict(self.env['res.lang'].get_installed()):
            return
        for kind in self.sudo().with_context(active_test=False, lang='en_US').search([('name', 'in', list(NAMES))]):
            source = kind.name
            if kind.with_context(lang='id_ID').name == source:
                kind.update_field_translations('name', {'en_US': source, 'id_ID': NAMES[source]})

    # ------------------------------------------------------------------ yang paling sering dipakai lebih dulu
    @api.model
    def _hcm_usage(self, employee):
        """{jenis: jumlah pengajuan setahun terakhir} di perusahaan karyawannya. Hanya jumlah, tanpa siapa."""
        since = fields.Date.context_today(self) - relativedelta(years=1)
        rows = self.env['hr.leave'].sudo()._read_group([('employee_company_id', '=', employee.sudo().company_id.id), ('state', 'in', ['confirm', 'validate1', 'validate']), ('request_date_from', '>=', since)], ['work_entry_type_id'], ['__count'])
        return {kind.id: count for kind, count in rows}

    @api.model
    def _search(self, domain, offset=0, limit=None, order=None, **kwargs):
        # Hanya saat memilih untuk seorang karyawan. Di layar pengaturan, urutannya tetap yang disusun orang.
        if order == self._order and self.env.context.get('employee_id') and 'hcm_usage' not in self.env.context:
            self = self.with_context(hcm_usage=self._hcm_usage(self.env['hr.employee'].browse(self.env.context['employee_id'])))
        return super()._search(domain, offset, limit, order, **kwargs)

    @api.model
    def _model_sorting_key(self, work_entry_type):
        key, usage = super()._model_sorting_key(work_entry_type), self.env.context.get('hcm_usage')
        return key if usage is None else (-usage.get(work_entry_type.id, 0), key, work_entry_type.id)
