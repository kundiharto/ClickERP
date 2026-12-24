"""Zona waktu perusahaan dan penulisan waktu untuk pembaca di luar layar (email, halaman publik, laporan).

Kolom `tz` perusahaan terisi 'UTC' bila negaranya punya lebih dari satu zona, dan jadwal kerja semua karyawan mewarisinya.
Akibatnya jam kerja 08.00 dibaca sebagai 15.00 WIB. Di sini 'UTC' pada perusahaan Indonesia (atau tanpa negara) dianggap
belum diisi. Perusahaan di WITA/WIT bisa menggantinya di formulir Perusahaan."""
from collections import Counter
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.tools.misc import format_date

DEFAULT_TZ = 'Asia/Jakarta'


class ResCompany(models.Model):
    _inherit = 'res.company'

    def _clickerp_tz_unset(self):
        self.ensure_one()
        return self.tz in (False, 'UTC') and self.country_id.code in (False, 'ID')

    @api.depends('country_id')
    def _compute_tz(self):
        super()._compute_tz()
        for company in self:
            if company._clickerp_tz_unset():
                company.tz = DEFAULT_TZ

    def _clickerp_default_tz(self):
        """Zona awal jadwal kerja baru: pilihan pengguna, lalu zona perusahaan. Dipakai juga oleh kontrak karyawan (hr.version)."""
        return self.env.context.get('tz') or self.env.user.tz or self.tz or 'UTC'

    def _clickerp_local_day(self, moment=None):
        """Tanggal menurut jam perusahaan ini (kosong: perusahaan aktif). Dipakai untuk menghitung tenggat dan umur dokumen, supaya
        hasilnya sama bagi semua pengguna dan jadwal otomatis. `fields.Date.today()` memakai UTC: masih kemarin sampai pukul 07.00 WIB.

        `moment`: datetime UTC naif; tanpa isi berarti sekarang. Tanggal tanpa jam dan nilai kosong dikembalikan apa adanya."""
        moment = fields.Datetime.now() if moment is None else moment
        if not isinstance(moment, datetime):
            return moment
        company = (self or self.env.company)[:1].sudo()
        return moment.replace(tzinfo=UTC).astimezone(ZoneInfo(company.tz or DEFAULT_TZ)).date()

    @api.model
    def _clickerp_fix_timezone(self):
        """Perbaiki perusahaan yang masih 'UTC' beserta jadwal karyawan dan sumber daya yang mewarisinya."""
        for company in self.sudo().with_context(active_test=False).search([]):
            if not company._clickerp_tz_unset():
                continue
            users = self.env['res.users'].sudo().search([('share', '=', False), ('company_id', '=', company.id)])
            zones = Counter(tz for tz in users.mapped('tz') if tz and tz != 'UTC')
            company.tz = zones.most_common(1)[0][0] if zones else DEFAULT_TZ
            self.env['resource.resource'].sudo().with_context(active_test=False).search(
                [('company_id', '=', company.id), ('tz', '=', 'UTC')]).write({'tz': company.tz})
        return True

    @api.model
    def _clickerp_period_text(self, start, stop=None, tz=None):
        """Waktu setempat untuk dibaca orang: 'Senin, 5 Maret 2035, 13.30–14.30 WIB'. `start`/`stop` UTC naif."""
        if not start:
            return ''
        zone = ZoneInfo(tz or self.env.company.tz or DEFAULT_TZ)

        def local(value):
            return value.replace(tzinfo=ZoneInfo('UTC')).astimezone(zone)

        def day(value):
            return format_date(self.env, value.date(), lang_code='id_ID', date_format='EEEE, d MMMM y')

        begin = local(start)
        text = '%s, %s' % (day(begin), begin.strftime('%H.%M'))
        if stop:
            end = local(stop)
            text += '–%s' % end.strftime('%H.%M') if end.date() == begin.date() else ' – %s, %s' % (day(end), end.strftime('%H.%M'))
        return '%s %s' % (text, begin.strftime('%Z'))


class ResourceResource(models.Model):
    _inherit = 'resource.resource'

    # Karyawan yang dibuat pengguna tanpa zona waktu (impor, integrasi) mengikuti perusahaan, bukan 'UTC'.
    tz = fields.Selection(default=lambda self: self.env.company._clickerp_default_tz())


class MailTemplate(models.Model):
    _inherit = 'mail.template'

    def _clickerp_replace_in_body(self, pattern, replacement):
        """Ganti potongan isi templat di semua bahasa; bagian lain, termasuk suntingan pengguna, tidak disentuh.
        `pattern`: regex terkompilasi."""
        for template in self.sudo():
            for code, _name in self.env['res.lang'].get_installed():
                record = template.with_context(lang=code)
                body = str(record.body_html or '')
                fixed = pattern.sub(replacement, body)
                if fixed != body:
                    record.body_html = fixed
        return True
