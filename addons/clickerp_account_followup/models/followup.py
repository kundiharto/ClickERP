from datetime import timedelta

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools import SQL
from odoo.tools.misc import format_date, formatLang, get_lang


READERS = 'account.group_account_invoice,account.group_account_readonly'


class FollowupLine(models.Model):
    _name = 'clickerp.followup.line'
    _description = 'Tingkat tindak lanjut faktur'
    _order = 'company_id, delay, id'

    name = fields.Char('Nama', required=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    delay = fields.Integer('Ingatkan (hari)', required=True, default=15,
                           help='Hari setelah tanggal jatuh tempo (negatif = sebelum jatuh tempo).')
    send_email = fields.Boolean('Email', default=True)
    mail_template_id = fields.Many2one('mail.template', 'Templat Email', domain="[('model', '=', 'res.partner')]",
                                       default=lambda s: s.env.ref('clickerp_account_followup.mail_template_followup', raise_if_not_found=False))
    create_activity = fields.Boolean('Jadwalkan Aktivitas')
    activity_type_id = fields.Many2one('mail.activity.type', 'Jenis Aktivitas')
    activity_user_id = fields.Many2one('res.users', 'Penanggung Jawab', help='Kosong = penanggung jawab pada pelanggan, lalu pengguna yang memproses.')
    activity_summary = fields.Char('Ringkasan', default='Tindak lanjut pembayaran')
    activity_note = fields.Text('Catatan Aktivitas')

    _delay_company_unique = models.Constraint('unique(company_id, delay)', 'Sudah ada tingkat dengan jumlah hari yang sama pada perusahaan ini.')


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_followup_enabled = fields.Boolean('Pengingat Faktur Otomatis')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_followup_enabled = fields.Boolean(related='company_id.clickerp_followup_enabled', readonly=False)

    def action_clickerp_manage_followup(self):
        return {'type': 'ir.actions.act_window', 'name': 'Kelola pengingat otomatis', 'res_model': 'clickerp.followup.line', 'view_mode': 'list,form'}


class ResPartner(models.Model):
    _inherit = 'res.partner'

    followup_reminder_type = fields.Selection([('automatic', 'Otomatis'), ('manual', 'Manual')], 'Pengingat', default='automatic', required=True)
    followup_next_action_date = fields.Date('Pengingat Berikutnya', copy=False, tracking=True, company_dependent=True)
    followup_responsible_id = fields.Many2one('res.users', 'Penanggung Jawab', copy=False)
    followup_line_id = fields.Many2one('clickerp.followup.line', 'Tingkat Saat Ini', copy=False, readonly=True, company_dependent=True)
    followup_status = fields.Selection([('in_need_of_action', 'Memerlukan Tindak Lanjut'), ('with_overdue_invoices', 'Ada Faktur Jatuh Tempo'),
                                        ('no_action_needed', 'Tidak Perlu Tindakan')], 'Status Tindak Lanjut', compute='_compute_followup_status',
                                       search='_search_followup_status')
    followup_last_date = fields.Date('Pengingat Terakhir', copy=False, readonly=True, company_dependent=True,
                                     help='Tanggal email pengingat terakhir, baik dari Kirim Pengingat maupun dari Proses Tindak Lanjut.')
    followup_days_overdue = fields.Integer('Terlambat (hari)', compute='_compute_followup_overdue', compute_sql='_compute_sql_followup_days_overdue', compute_sudo=False,
                                           aggregator=None, groups=READERS, help='Umur faktur paling lama yang boleh ditagih.')
    followup_amount_overdue = fields.Monetary('Total Terlambat', compute='_compute_followup_overdue', compute_sql='_compute_sql_followup_amount_overdue', compute_sudo=False,
                                              currency_field='followup_currency_id', groups=READERS)
    followup_currency_id = fields.Many2one('res.currency', compute='_compute_followup_overdue', compute_sudo=False, groups=READERS)

    # ------------------------------------------------------------------ faktur jatuh tempo
    @api.model
    def _clickerp_followup_company_ids(self):
        """Tiap perusahaan menagih fakturnya sendiri. Cabang ikut induknya, kecuali cabang itu menyalakan pengingatnya sendiri."""
        company, Company = self.env.company, self.env['res.company'].sudo()
        own = Company.search([('id', 'child_of', company.id)])
        apart = own.filtered('clickerp_followup_enabled') - company
        return (own - Company.search([('id', 'child_of', apart.ids)])).ids if apart else own.ids

    @api.model
    def _clickerp_overdue_domain(self, held=False):
        """Faktur yang ditagih. `held`: yang penagihannya sedang ditunda ikut disebut."""
        today = fields.Date.context_today(self)
        return [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')),
                ('invoice_date_due', '<', today), ('company_id', 'in', self._clickerp_followup_company_ids()),
                *([] if held else ['|', ('followup_hold_until', '=', False), ('followup_hold_until', '<', today)])]

    def _clickerp_overdue_invoices(self, held=False):
        self.ensure_one()
        return self.env['account.move'].search([('commercial_partner_id', '=', self.commercial_partner_id.id), *self._clickerp_overdue_domain(held)], order='invoice_date_due, id')

    @api.model
    def _clickerp_overdue_partner_ids(self):
        rows = self.env['account.move']._read_group(self._clickerp_overdue_domain(), ['commercial_partner_id'], ['__count'])
        return [r[0].id for r in rows if r[0]]

    @api.depends('commercial_partner_id.followup_next_action_date')
    @api.depends_context('company')
    def _compute_followup_status(self):
        today = fields.Date.context_today(self)
        overdue = set(self._clickerp_overdue_partner_ids())
        for p in self:
            planned = p.commercial_partner_id.followup_next_action_date      # narahubung mengikuti perusahaannya
            if p.commercial_partner_id.id not in overdue:
                p.followup_status = 'no_action_needed'
            elif not planned or planned <= today:
                p.followup_status = 'in_need_of_action'
            else:
                p.followup_status = 'with_overdue_invoices'

    @api.depends('commercial_partner_id')
    @api.depends_context('company')
    def _compute_followup_overdue(self):
        today = fields.Date.context_today(self)
        rows = self.env['account.move']._read_group([('commercial_partner_id', 'in', self.commercial_partner_id.ids), *self._clickerp_overdue_domain()],
                                                    ['commercial_partner_id'], ['invoice_date_due:min', 'amount_residual_signed:sum'])
        found = {partner.id: (oldest, amount) for partner, oldest, amount in rows}
        for p in self:
            oldest, amount = found.get(p.commercial_partner_id.id, (None, 0.0))
            p.followup_days_overdue = (today - oldest).days if oldest else 0
            p.followup_amount_overdue = amount
            p.followup_currency_id = self.env.company.currency_id

    def _followup_overdue_sql(self, table, expression):
        """Angka yang sama untuk mengurutkan daftarnya di database."""
        moves = self.env['account.move']._search(self._clickerp_overdue_domain())
        needed = [self.env['account.move']._fields[name] for name in ('invoice_date_due', 'amount_residual_signed', 'commercial_partner_id')]
        return SQL('(SELECT COALESCE(%s, 0) FROM account_move AS late WHERE late.id IN %s AND late.commercial_partner_id = %s)',
                   expression, moves.subselect(), SQL.identifier(table._alias, 'commercial_partner_id'), to_flush=needed)

    def _compute_sql_followup_days_overdue(self, table):
        return self._followup_overdue_sql(table, SQL('%s::date - MIN(late.invoice_date_due)', fields.Date.context_today(self)))

    def _compute_sql_followup_amount_overdue(self, table):
        return self._followup_overdue_sql(table, SQL('SUM(late.amount_residual_signed)'))

    def _search_followup_status(self, operator, value):
        """Penunggaknya satu baris per pelanggan: narahubungnya tidak ikut, karena yang ditagih perusahaannya."""
        if operator not in ('=', '!=', 'in', 'not in'):
            raise UserError('Operator pencarian tidak didukung.')
        today = fields.Date.context_today(self)
        overdue = self._clickerp_overdue_partner_ids()
        vals = [value] if isinstance(value, str) or not hasattr(value, '__iter__') else list(value)   # Odoo 20 mengirim OrderedSet
        if operator in ('!=', 'not in'):      # dibalik di sini, bukan dengan ~, supaya narahubung tetap tidak ikut
            vals = [code for code, _label in self._fields['followup_status'].selection if code not in vals]
        dom = []
        for v in vals:
            if v == 'no_action_needed':
                dom.append([('commercial_partner_id', 'not in', overdue)])
            elif v == 'in_need_of_action':
                dom.append([('id', 'in', overdue), '|', ('followup_next_action_date', '=', False), ('followup_next_action_date', '<=', today)])
            else:
                dom.append([('id', 'in', overdue), ('followup_next_action_date', '>', today)])
        return Domain.OR([Domain(d) for d in dom]) if dom else Domain.FALSE

    def action_clickerp_overdue_invoices(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Faktur Jatuh Tempo', 'res_model': 'account.move', 'view_mode': 'list,form',
                'domain': [('id', 'in', self._clickerp_overdue_invoices(held=True).ids)]}

    def action_clickerp_followup_run(self):
        """Proses Tindak Lanjut dari daftar. Hasilnya menyebut yang dilewati, supaya tidak dikira sudah dikirimi."""
        done = self.clickerp_followup_process()
        skipped = len(self) - done
        text = self.env._('%s pelanggan diproses.', done)
        if skipped:
            text += ' ' + self.env._('%s dilewati karena tingkatnya sudah dikirim atau belum waktunya. Untuk mengingatkannya sekarang, klik “Kirim Pengingat” di barisnya.', skipped)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': self.env._('Tindak Lanjut'), 'message': text, 'type': 'success' if done else 'warning', 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    # ------------------------------------------------------------------ tabel & proses
    def _clickerp_followup_table(self, invoices):
        """Tabel faktur untuk badan pesan. `Markup` agar tidak di-escape templat; isi dari data di-escape oleh operator %."""
        today = fields.Date.context_today(self)
        env = self.with_context(lang=get_lang(self.env, 'id_ID').code).env     # pesannya berbahasa Indonesia, jadi angkanya juga
        rows = Markup('').join(
            Markup('<tr><td style="padding:4px 8px">%s</td><td style="padding:4px 8px">%s</td>'
                   '<td style="padding:4px 8px;text-align:right">%s hari</td><td style="padding:4px 8px;text-align:right">%s</td></tr>') % (
                i.name or '', format_date(env, i.invoice_date_due, date_format='d MMMM y'), (today - i.invoice_date_due).days,
                formatLang(env, i.amount_residual, currency_obj=i.currency_id)) for i in invoices)
        total = formatLang(env, sum(invoices.mapped('amount_residual_signed')), currency_obj=(invoices.company_id[:1] or self.env.company).currency_id)
        return Markup('<table style="border-collapse:collapse;border:1px solid #ccc"><thead><tr style="background:#f1f5f9">'
                '<th style="padding:4px 8px;text-align:left">Faktur</th><th style="padding:4px 8px">Jatuh tempo</th>'
                '<th style="padding:4px 8px">Terlambat</th><th style="padding:4px 8px">Sisa tagihan</th></tr></thead>'
                '<tbody>%s</tbody><tfoot><tr><td colspan="3" style="padding:4px 8px"><b>Total</b></td>'
                '<td style="padding:4px 8px;text-align:right"><b>%s</b></td></tr></tfoot></table>') % (rows, total)

    def _clickerp_target_level(self, days):
        lines = self.env['clickerp.followup.line'].search([('company_id', '=', self.env.company.id)], order='delay')
        target = lines.filtered(lambda l: l.delay <= days)[-1:]
        nxt = lines.filtered(lambda l: l.delay > days)[:1]
        return target, nxt

    def clickerp_followup_process(self, force=False):
        """Proses pengingat. Mengembalikan jumlah pelanggan yang ditindak."""
        today = fields.Date.context_today(self)
        done = 0
        for partner in self.filtered(lambda p: p.commercial_partner_id == p):
            invoices = partner._clickerp_overdue_invoices()
            if not invoices:
                if partner._clickerp_overdue_invoices(held=True):      # semuanya sedang ditunda: tingkatnya dilanjutkan sesudah tanggalnya lewat
                    continue
                partner.write({'followup_line_id': False, 'followup_next_action_date': False})
                continue
            oldest = invoices[0].invoice_date_due
            target, nxt = partner._clickerp_target_level((today - oldest).days)
            if not target:
                partner.followup_next_action_date = oldest + timedelta(days=nxt.delay) if nxt else False
                continue
            upcoming = oldest + timedelta(days=nxt.delay) if nxt else False
            planned = partner.followup_next_action_date
            if not force and partner.followup_line_id == target and not (planned and planned <= today):
                # Tingkat ini sudah dikirim. Tanggal kosong berarti tidak ada tingkat berikutnya, bukan "kirim lagi": pelanggannya tetap
                # di daftar Memerlukan Tindak Lanjut untuk ditindak orang.
                if not planned and upcoming:
                    partner.followup_next_action_date = upcoming
                continue
            partner._clickerp_execute_level(target, invoices)
            partner.write({'followup_line_id': target.id, 'followup_next_action_date': upcoming})
            done += 1
        return done

    def _clickerp_execute_level(self, level, invoices):
        self.ensure_one()
        if level.send_email:
            if not self.email:
                self.message_post(body=f'Tindak lanjut “{level.name}”: email tidak terkirim karena pelanggan tidak punya alamat email.')
            else:
                tpl = (level.mail_template_id or self.env.ref('clickerp_account_followup.mail_template_followup')).with_context(
                    followup_table=self._clickerp_followup_table(invoices), followup_company=self.env.company.name)
                tpl.send_mail(self.id, force_send=False, email_values={'recipient_ids': [Command.link(self.id)]})
                self.followup_last_date = fields.Date.context_today(self)
        self._clickerp_level_activity(level)
        self.message_post(body=f'Tindak lanjut tingkat “{level.name}”: {len(invoices)} faktur jatuh tempo.')

    def _clickerp_level_activity(self, level):
        if level.create_activity:
            user = level.activity_user_id or self.followup_responsible_id or self.env.user
            vals = {'summary': level.activity_summary or level.name, 'note': level.activity_note or '', 'user_id': user.id}
            if level.activity_type_id:
                vals['activity_type_id'] = level.activity_type_id.id
                self.activity_schedule(**vals)
            else:
                self.activity_schedule('mail.mail_activity_data_todo', **vals)

    def _clickerp_reminded_by_hand(self):
        """Pengingat yang dikirim orang dihitung sebagai tingkatnya, supaya proses berikutnya tidak mengirim tingkat yang sama lagi."""
        self.ensure_one()
        partner, today = self.commercial_partner_id, fields.Date.context_today(self)
        partner.followup_last_date = today
        invoices = partner._clickerp_overdue_invoices()
        if not invoices:
            return
        oldest = invoices[0].invoice_date_due
        target, nxt = partner._clickerp_target_level((today - oldest).days)
        planned = partner.followup_next_action_date
        if not planned or planned <= today:       # tanggal yang masih di depan bisa berupa janji bayar, jadi dibiarkan
            partner.followup_next_action_date = oldest + timedelta(days=nxt.delay) if nxt else False
        if target and partner.followup_line_id != target:
            partner.followup_line_id = target
            partner._clickerp_level_activity(target)

    @api.model
    def _cron_followup(self):
        for company in self.env['res.company'].search([('clickerp_followup_enabled', '=', True)]):
            # Pengguna sistem tidak punya zona waktu, padahal jadwalnya bisa jatuh dini hari saat tanggal UTC masih kemarin.
            Partner = self.with_company(company).with_context(tz=company.tz)
            Partner.search([('followup_reminder_type', '=', 'automatic'), ('followup_status', '=', 'in_need_of_action')]).clickerp_followup_process()

    def action_clickerp_followup_send(self):
        self.ensure_one()
        if not self._clickerp_overdue_invoices() and self._clickerp_overdue_invoices(held=True):
            raise UserError(self.env._('Penagihan semua faktur terlambat pelanggan ini sedang ditunda. Klik “Lanjutkan Penagihan” di fakturnya bila ingin mengingatkan sekarang.'))
        return {'type': 'ir.actions.act_window', 'name': 'Kirim Pengingat', 'res_model': 'clickerp.followup.send', 'view_mode': 'form', 'target': 'new',
                'context': {'default_partner_id': self.id, 'default_company_id': self.env.company.id}}


class FollowupSend(models.TransientModel):
    _name = 'clickerp.followup.send'
    _description = 'Kirim pengingat pembayaran'

    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    subject = fields.Char('Subjek', required=True)
    body = fields.Html('Pesan', required=True)
    last_note = fields.Char(compute='_compute_last_note')

    @api.depends('partner_id', 'company_id')
    def _compute_last_note(self):
        for wizard in self:
            partner = wizard.partner_id.commercial_partner_id.with_company(wizard.company_id)
            day, level = partner.followup_last_date, partner.followup_line_id.name
            when = format_date(self.env, day, date_format='d MMMM y') if day else ''
            wizard.last_note = False if not day else self.env._('Pengingat terakhir dikirim %(day)s, tingkat “%(level)s”.', day=when, level=level) if level \
                else self.env._('Pengingat terakhir dikirim %s.', when)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        company = self.env['res.company'].browse(self.env.context.get('default_company_id')) or self.env.company
        partner = self.env['res.partner'].with_company(company).browse(res.get('partner_id') or self.env.context.get('default_partner_id'))
        if partner:
            invoices = partner._clickerp_overdue_invoices()
            tpl = self.env.ref('clickerp_account_followup.mail_template_followup').with_context(
                followup_table=partner._clickerp_followup_table(invoices), followup_company=company.name)
            res.setdefault('subject', tpl._render_field('subject', partner.ids)[partner.id])
            res.setdefault('body', tpl._render_field('body_html', partner.ids)[partner.id])
        return res

    def action_send(self):
        self.ensure_one()
        if not self.partner_id.email:
            raise UserError('Pelanggan ini tidak memiliki alamat email.')
        self.partner_id.message_post(body=self.body, subject=self.subject, partner_ids=[self.partner_id.id], message_type='comment',
                                     subtype_xmlid='mail.mt_comment')
        self.partner_id.with_company(self.company_id)._clickerp_reminded_by_hand()
        return {'type': 'ir.actions.act_window_close'}
