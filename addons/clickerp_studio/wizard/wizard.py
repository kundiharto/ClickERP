"""Buat laporan dan otomasi lewat formulir, tanpa AI. Validasinya sama persis dengan jalur AI."""
import ast

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_ai.models.ai_tools import ToolError, _get_model, _visible_fields

from ..models.automation_engine import clean_automation, describe, preview
from ..models.report_engine import NUMERIC, clean_report

DATES = ('date', 'datetime')
GROUPABLE = ('many2one', 'selection', 'char', 'boolean') + DATES


class StudioWizard(models.AbstractModel):
    _name = 'clickerp.studio.wizard.mixin'
    _description = 'Bagian bersama formulir Studio'

    name = fields.Char('Nama', required=True)
    model_name = fields.Selection('_selection_model', 'Data', required=True)
    domain = fields.Char('Filter', default='[]')

    @api.model
    def _selection_model(self):
        """Data yang menunya bisa dibuka pengguna ini. Daftar model teknis (ir.model) sengaja tidak dipakai: hanya admin yang boleh membacanya."""
        Menu = self.env['ir.ui.menu']
        actions = Menu.sudo().browse(Menu._visible_menu_ids()).mapped('action')
        names = {a.res_model for a in actions if a and a._name == 'ir.actions.act_window'}
        out = []
        for name in names:
            try:
                _get_model(self.env, name)
            except ToolError:
                continue
            out.append((name, self.env['ir.model'].sudo()._get(name).name or name))
        return sorted(out, key=lambda item: item[1].lower())

    def _column(self, name):
        """Keterangan kolom yang boleh dilihat pengguna, atau {}."""
        if not self.model_name or not name:
            return {}
        return _visible_fields(_get_model(self.env, self.model_name)).get(name, {})

    def _domain(self):
        try:
            value = ast.literal_eval(self.domain or '[]')
        except (ValueError, SyntaxError):
            raise UserError(self.env._('Filter belum valid. Pilih kolom dan nilainya lewat penyusun filter.')) from None
        return value if isinstance(value, list) else []

    def _clean(self, cleaner):
        try:
            return cleaner(self.env, self._definition())
        except ToolError as exc:
            raise UserError(str(exc)) from exc


class ReportWizard(models.TransientModel):
    _name = 'clickerp.studio.report.wizard'
    _inherit = ['clickerp.studio.wizard.mixin']
    _description = 'Laporan Baru'

    group_field = fields.Char('Kelompokkan per')
    group_is_date = fields.Boolean(compute='_compute_group_is_date')
    granularity = fields.Selection([('day', 'Hari'), ('week', 'Minggu'), ('month', 'Bulan'), ('quarter', 'Kuartal'), ('year', 'Tahun')], 'Per', default='month')
    measure_field = fields.Char('Yang Dihitung', help='Kolom angka. Kosongkan untuk menghitung banyaknya data.')
    operation = fields.Selection([('sum', 'Jumlah'), ('avg', 'Rata-rata'), ('min', 'Terkecil'), ('max', 'Terbesar')], 'Cara Hitung', default='sum')
    chart = fields.Selection([('table', 'Tabel saja'), ('bar', 'Batang'), ('line', 'Garis'), ('pie', 'Lingkaran')], 'Tampilan', default='bar', required=True)

    @api.depends('model_name', 'group_field')
    def _compute_group_is_date(self):
        for w in self:
            w.group_is_date = w._column(w.group_field).get('type') in DATES

    @api.onchange('model_name')
    def _onchange_model_name(self):
        self.group_field = self.measure_field = False
        self.domain = '[]'

    def _definition(self):
        self.ensure_one()
        groupby, measures = [], []
        if self.group_field:
            if self._column(self.group_field).get('type') not in GROUPABLE:
                raise UserError(self.env._('“Kelompokkan per” harus kolom biasa pada data ini: pilihan, tanggal, teks, atau kaitan ke satu data lain.'))
            groupby = [self.group_field + (':' + (self.granularity or 'month') if self.group_is_date else '')]
        if self.measure_field:
            if self._column(self.measure_field).get('type') not in NUMERIC:
                raise UserError(self.env._('“Yang Dihitung” harus kolom angka.'))
            measures = [{'field': self.measure_field, 'op': self.operation or 'sum'}]
        return {'name': self.name, 'model': self.model_name, 'domain': self._domain(), 'groupby': groupby, 'measures': measures, 'chart': self.chart}

    def action_create(self):
        self.ensure_one()
        return self.env['clickerp.studio.report'].create_from_definition(self._clean(clean_report)).action_open()


class AutomationWizard(models.TransientModel):
    _name = 'clickerp.studio.automation.wizard'
    _inherit = ['clickerp.studio.wizard.mixin']
    _description = 'Otomasi Baru'

    schedule = fields.Selection([('15min', 'Setiap 15 menit'), ('hourly', 'Setiap jam'), ('daily', 'Setiap hari')], 'Diperiksa', default='hourly', required=True)
    mode = fields.Selection([('once_per_record', 'Sekali per data'), ('each_run', 'Setiap kali masih cocok')], 'Pengulangan', default='once_per_record', required=True)
    action_type = fields.Selection([('notify', 'Kirim notifikasi'), ('create_activity', 'Buat aktivitas'), ('post_message', 'Tulis catatan')],
                                   'Lakukan', default='notify', required=True)
    to = fields.Selection([('owner', 'Saya'), ('record_user', 'Penanggung jawab data')], 'Kepada', default='owner', required=True)
    text = fields.Char('Isi', help='Tulis {display_name} untuk menyisipkan nama data, atau {nama_kolom} untuk isi kolom lain.')
    days = fields.Integer('Tenggat (hari)', default=1)
    preview = fields.Text('Yang Akan Terjadi', compute='_compute_preview')

    @api.onchange('model_name')
    def _onchange_model_name(self):
        self.domain = '[]'

    def _definition(self):
        self.ensure_one()
        action = {'type': self.action_type, 'to': self.to}
        action['summary' if self.action_type == 'create_activity' else 'message'] = self.text
        if self.action_type == 'create_activity':
            action['days'] = self.days
        return {'name': self.name, 'model': self.model_name, 'domain': self._domain(), 'schedule': self.schedule, 'mode': self.mode, 'actions': [action]}

    @api.depends('name', 'model_name', 'domain', 'schedule', 'mode', 'action_type', 'to', 'text', 'days')
    def _compute_preview(self):
        for w in self:
            w.preview = False
            if w.name and w.model_name and w.text:
                try:
                    clean = w._clean(clean_automation)
                    found = preview(self.env, clean)
                    w.preview = describe(clean, found['count']) + (' ' + self.env._('Contoh: %s.', ', '.join(found['sample'])) if found['sample'] else '')
                except UserError as exc:
                    w.preview = str(exc)

    def action_create(self):
        self.ensure_one()
        if not self.text:
            raise UserError(self.env._('Tulis isi notifikasi, aktivitas, atau catatannya.'))
        auto = self.env['clickerp.studio.automation']._create_active(self._clean(clean_automation))
        return {'type': 'ir.actions.act_window', 'res_model': auto._name, 'res_id': auto.id, 'view_mode': 'form', 'target': 'current'}
