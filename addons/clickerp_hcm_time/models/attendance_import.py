import csv
import io
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.binary import BinaryBytes

from ..lib import punches as P

SAME = timedelta(minutes=1)


def tz_of(employee):
    return ZoneInfo(employee.tz or employee.company_id.tz or 'Asia/Jakarta')


def to_utc(moment, tz):
    return moment.replace(tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)


def to_local(moment, tz):
    return moment.replace(tzinfo=timezone.utc).astimezone(tz).replace(tzinfo=None)


class HcmAttendanceImport(models.Model):
    _name = 'hcm.attendance.import'
    _description = 'Impor Mesin Absen'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char('Nama Berkas', compute='_compute_name', store=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, readonly=True)
    file = fields.Binary('Berkas CSV', required=True, attachment=True, help='Kolomnya dikenali dari judulnya: kode karyawan, lalu waktu; atau tanggal dan jam; atau tanggal, masuk, dan keluar.')
    file_name = fields.Char('Berkas')
    date_order = fields.Selection([('dmy', 'Hari/Bulan/Tahun'), ('mdy', 'Bulan/Hari/Tahun')], 'Urutan Tanggal', default='dmy', required=True, help='Dipakai bila tanggalnya ditulis dengan garis miring, misalnya 03/04/2026.')
    line_ids = fields.One2many('hcm.attendance.import.line', 'import_id', 'Hasil Pemeriksaan', readonly=True)
    state = fields.Selection([('draft', 'Diperiksa'), ('done', 'Sudah Masuk')], 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True)
    ready_count = fields.Integer('Siap Dimasukkan', compute='_compute_counts')
    duplicate_count = fields.Integer('Sudah Ada', compute='_compute_counts')
    error_count = fields.Integer('Perlu Diperbaiki', compute='_compute_counts')
    done_count = fields.Integer('Masuk ke Absensi', compute='_compute_counts')

    @api.depends('file_name', 'create_date')
    def _compute_name(self):
        for rec in self:
            rec.name = rec.file_name or self.env._('Berkas absen')

    @api.depends('line_ids.state')
    def _compute_counts(self):
        counts = {(rec.id, state): n for rec, state, n in self.env['hcm.attendance.import.line']._read_group([('import_id', 'in', self.ids)], ['import_id', 'state'], ['__count'])}
        for rec in self:
            for name, state in (('ready_count', 'ready'), ('duplicate_count', 'duplicate'), ('error_count', 'error'), ('done_count', 'done')):
                rec[name] = counts.get((rec.id, state), 0)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                vals.pop('state', None)
        records = super().create(vals_list)
        records._read_file()
        return records

    def write(self, vals):
        if not self.env.su and 'state' in vals:
            raise UserError(self.env._('Status impor diubah lewat tombolnya.'))
        if {'file', 'date_order'} & set(vals) and self.filtered(lambda r: r.state == 'done'):
            raise UserError(self.env._('Berkas ini sudah dimasukkan ke Absensi. Buat impor baru untuk berkas lain.'))
        res = super().write(vals)
        if {'file', 'date_order'} & set(vals):
            self._read_file()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_draft_only(self):
        if self.filtered(lambda r: r.state == 'done'):
            raise UserError(self.env._('Impor yang sudah masuk disimpan sebagai riwayat.'))

    # ------------------------------------------------------------------ membaca
    def _problem(self, problem):
        _ = self.env._
        return {
            'too_big': _('Berkasnya terlalu besar. Paling besar 2 MB; pecah per bulan bila perlu.'),
            'too_many': _('Barisnya terlalu banyak. Paling banyak %s baris per berkas.', P.MAX_ROWS),
            'empty': _('Berkas ini kosong atau hanya berisi judul kolom.'),
            'encoding': _('Berkas ini bukan CSV. Di program lembar kerja, simpan ulang sebagai CSV lalu unggah lagi.'),
            'columns': _('Kolomnya tidak dikenali. Perlu kolom kode karyawan (NIK, PIN, atau ID) dan waktunya (Waktu; atau Tanggal dan Jam; atau Tanggal, Masuk, dan Keluar). Yang terbaca: %s', problem.detail),
            'formula': _('Kodenya diawali tanda rumus, jadi tidak dibaca.'),
            'code': _('Kode karyawannya kosong.'),
            'date': _('Tanggal “%s” tidak terbaca.', problem.detail),
            'time': _('Jam “%s” tidak terbaca.', problem.detail) if problem.detail else _('Jamnya kosong.'),
        }[problem.code]

    def _employees(self, codes):
        """{kode: karyawan}. Dicocokkan dengan Nomor Badge, lalu Kode Karyawan. Kode yang dipakai dua orang tidak dianggap cocok."""
        Employee, found = self.env['hr.employee'].sudo().with_context(active_test=False), {}
        for name in ('hcm_code', 'barcode'):
            rows = defaultdict(Employee.browse)
            for employee in Employee.search([('company_id', '=', self.company_id.id), (name, 'in', list(codes))]):
                rows[employee[name]] |= employee
            found.update({code: people for code, people in rows.items() if len(people) == 1})
        return found

    def _read_file(self):
        """Periksa berkasnya dan susun hasilnya. Belum ada absensi yang dibuat."""
        for rec in self.filtered(lambda r: r.state == 'draft' and r.file):
            try:
                rows = P.read(bytes(rec.file), rec.date_order)
            except P.FileProblem as problem:
                raise UserError(rec._problem(problem)) from problem
            people, policy = rec._employees({code for _n, code, _m, _p in rows if code}), self.env['hcm.policy']._for(rec.company_id)
            lines, moments, first_row = [], defaultdict(list), {}
            for number, code, found, problem in rows:
                employee = people.get(code)
                if problem or not employee:
                    lines.append({'row': number, 'code': code[:64], 'state': 'error', 'message': rec._problem(problem) if problem else self.env._('Tidak ada karyawan dengan kode ini. Isi kodenya di Nomor Badge karyawan.')})
                    continue
                moments[employee] += found
                for moment in found:
                    first_row.setdefault((employee, (moment - timedelta(hours=policy.day_cutoff)).date()), (number, code))
            for employee, found in moments.items():
                lines += rec._plan(employee, P.group(found, policy.day_cutoff, policy.punch_gap), first_row, policy)
            rec.line_ids.sudo().unlink()
            self.env['hcm.attendance.import.line'].sudo().create([dict(line, import_id=rec.id) for line in sorted(lines, key=lambda l: (l['row'], l.get('date') or fields.Date.today()))])

    def _plan(self, employee, days, first_row, policy):
        """Bandingkan dengan absensi yang sudah ada, satu baris per hari kerja."""
        self.ensure_one()
        tz, now = tz_of(employee), fields.Datetime.now()
        low, high = min(days), max(days)
        edge = lambda day: to_utc(datetime.combine(day, time.min) + timedelta(hours=policy.day_cutoff), tz)
        existing = defaultdict(self.env['hr.attendance'].browse)
        for row in self.env['hr.attendance'].sudo().search([('employee_id', '=', employee.id), ('check_in', '>=', edge(low)), ('check_in', '<', edge(high + timedelta(days=1)))], order='check_in'):
            existing[(to_local(row.check_in, tz) - timedelta(hours=policy.day_cutoff)).date()] |= row
        paid = self.env['hr.payslip.policy.day'].sudo()._counted_dates(employee, low, high)
        lines = []
        for day, found in sorted(days.items()):
            number, code = first_row[employee, day]
            start, stop = to_utc(found[0], tz), to_utc(found[-1], tz) if len(found) > 1 else False
            line = {'row': number, 'code': code[:64], 'employee_id': employee.id, 'date': day, 'check_in': start, 'check_out': stop, 'state': 'ready', 'message': False}
            old = existing.get(day)
            if start > now or (stop and stop > now):
                line.update(state='error', message=self.env._('Waktunya belum terjadi. Periksa jam mesin atau urutan tanggalnya.'))
            elif old and any(abs(o.check_in - start) <= SAME and (not stop or o.check_out and abs(o.check_out - stop) <= SAME) for o in old):
                line.update(state='duplicate', message=self.env._('Sudah tercatat.'))
            elif day in paid:
                line.update(state='error', message=self.env._('Hari ini sudah masuk slip gaji. Selisihnya diurus lewat slip berikutnya.'))
            elif old and len(old) == 1 and (not old.check_out or old.hcm_single) and abs(old.check_in - start) <= SAME and stop:
                line.update(attendance_id=old.id, message=self.env._('Melengkapi absen masuk yang belum punya jam keluar.'))
            elif old:
                clock = ', '.join(f"{to_local(o.check_in, tz):%H.%M}–{to_local(o.check_out, tz):%H.%M}" if o.check_out else f'{to_local(o.check_in, tz):%H.%M}–?' for o in old)
                line.update(state='duplicate', message=self.env._('Sudah ada absensi lain hari itu (%s), jadi dibiarkan.', clock))
            elif not stop:
                line['message'] = self.env._('Hanya satu kali absen. Dimasukkan, lalu muncul di Masalah Absensi.')
            lines.append(line)
        return lines

    # ------------------------------------------------------------------ memasukkan
    def action_check(self):
        self.check_access('write')
        self._read_file()
        return True

    def action_import(self):
        """Dibaca ulang dulu, jadi berkas yang sama atau tombol yang ditekan dua kali tidak menggandakan absensi."""
        self.ensure_one()
        self.check_access('write')
        self.lock_for_update()
        if self.state == 'done':
            raise UserError(self.env._('Berkas ini sudah dimasukkan ke Absensi.'))
        self._read_file()
        Attendance = self.env['hr.attendance'].sudo().with_context(tracking_disable=True)
        ready = self.line_ids.sudo().filtered(lambda l: l.state == 'ready')
        if not ready:
            raise UserError(self.env._('Tidak ada baris baru untuk dimasukkan.'))
        for line in ready:
            vals = {'check_out': line.check_out or line.check_in, 'hcm_single': not line.check_out, 'hcm_import_id': self.id}
            try:
                with self.env.cr.savepoint():
                    if line.attendance_id:
                        line.attendance_id.with_context(tracking_disable=True).write(vals)
                    else:
                        line.attendance_id = Attendance.create(dict(vals, employee_id=line.employee_id.id, check_in=line.check_in))
                    self.env.flush_all()
            except (UserError, ValidationError) as error:
                line.write({'state': 'error', 'message': str(error)[:250], 'attendance_id': False})
                continue
            line.state = 'done'
        self.sudo().state = 'done'
        self.message_post(body=self.env._('%(done)s hari absensi masuk, %(same)s sudah ada, %(bad)s perlu diperbaiki.', done=self.done_count, same=self.duplicate_count, bad=self.error_count))
        self.env['hcm.attendance.issue'].sudo()._sync(self.company_id)
        return True

    def action_errors(self):
        """Baris yang gagal sebagai CSV, aman dibuka di program lembar kerja."""
        self.ensure_one()
        self.check_access('read')
        out = io.StringIO()
        writer = csv.writer(out, delimiter=';')
        writer.writerow([self.env._('Baris'), self.env._('Kode'), self.env._('Masalah')])
        for line in self.line_ids.filtered(lambda l: l.state == 'error'):
            writer.writerow([line.row, P.safe_cell(line.code), P.safe_cell(line.message)])
        attachment = self.env['ir.attachment'].create({'name': self.env._('Baris bermasalah %s.csv', self.id), 'raw': BinaryBytes(out.getvalue().encode('utf-8-sig')), 'mimetype': 'text/csv',
                                                       'res_model': self._name, 'res_id': self.id})
        return {'type': 'ir.actions.act_url', 'url': f'/web/content/{attachment.id}?download=true', 'target': 'self'}


class HcmAttendanceImportLine(models.Model):
    _name = 'hcm.attendance.import.line'
    _description = 'Baris Impor Absen'
    _order = 'import_id, state desc, row, id'

    import_id = fields.Many2one('hcm.attendance.import', required=True, ondelete='cascade', index=True)
    row = fields.Integer('Baris')
    code = fields.Char('Kode')
    employee_id = fields.Many2one('hr.employee', 'Karyawan')
    date = fields.Date('Hari Kerja')
    check_in = fields.Datetime('Masuk')
    check_out = fields.Datetime('Keluar')
    state = fields.Selection([('ready', 'Siap'), ('duplicate', 'Sudah Ada'), ('error', 'Perlu Diperbaiki'), ('done', 'Masuk')], 'Hasil', required=True, default='ready')
    message = fields.Char('Keterangan')
    attendance_id = fields.Many2one('hr.attendance', 'Absensi', ondelete='set null')
