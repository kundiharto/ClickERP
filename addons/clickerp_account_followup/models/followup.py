from datetime import timedelta

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools.misc import format_date, formatLang, get_lang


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

    # ------------------------------------------------------------------ faktur jatuh tempo
    @api.model
    def _clickerp_followup_company_ids(self):
        """Tiap perusahaan menagih fakturnya sendiri. Cabang ikut induknya, kecuali cabang itu menyalakan pengingatnya sendiri."""
        company, Company = self.env.company, self.env['res.company'].sudo()
        own = Company.search([('id', 'child_of', company.id)])
        apart = own.filtered('clickerp_followup_enabled') - company
        return (own - Company.search([('id', 'child_of', apart.ids)])).ids if apart else own.ids

    @api.model
    def _clickerp_overdue_domain(self):
        return [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial')),
                ('invoice_date_due', '<', fields.Date.context_today(self)), ('company_id', 'in', self._clickerp_followup_company_ids())]

    def _clickerp_overdue_invoices(self):
        self.ensure_one()
        return self.env['account.move'].search([('commercial_partner_id', '=', self.commercial_partner_id.id), *self._clickerp_overdue_domain()], order='invoice_date_due, id')

    @api.model
    def _clickerp_overdue_partner_ids(self):
        rows = self.env['account.move']._read_group(self._clickerp_overdue_domain(), ['commercial_partner_id'], ['__count'])
        return [r[0].id for r in rows if r[0]]

    @api.depends('followup_next_action_date', 'commercial_partner_id')
    @api.depends_context('company')
    def _compute_followup_status(self):
        today = fields.Date.context_today(self)
        overdue = set(self._clickerp_overdue_partner_ids())
        for p in self:
            if p.commercial_partner_id.id not in overdue:
                p.followup_status = 'no_action_needed'
            elif not p.followup_next_action_date or p.followup_next_action_date <= today:
                p.followup_status = 'in_need_of_action'
            else:
                p.followup_status = 'with_overdue_invoices'

    def _search_followup_status(self, operator, value):
        if operator not in ('=', '!=', 'in'):
            raise UserError('Operator pencarian tidak didukung.')
        today = fields.Date.context_today(self)
        overdue = self._clickerp_overdue_partner_ids()
        vals = [value] if isinstance(value, str) or not hasattr(value, '__iter__') else list(value)   # Odoo 20 mengirim OrderedSet
        dom = []
        for v in vals:
            if v == 'no_action_needed':
                dom.append([('commercial_partner_id', 'not in', overdue)])
            elif v == 'in_need_of_action':
                dom.append([('commercial_partner_id', 'in', overdue), '|', ('followup_next_action_date', '=', False), ('followup_next_action_date', '<=', today)])
            else:
                dom.append([('commercial_partner_id', 'in', overdue), ('followup_next_action_date', '>', today)])
        res = Domain.OR([Domain(d) for d in dom]) if dom else Domain.FALSE
        return ~res if operator == '!=' else res

    def action_clickerp_overdue_invoices(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Faktur Jatuh Tempo', 'res_model': 'account.move', 'view_mode': 'list,form',
                'domain': [('id', 'in', self._clickerp_overdue_invoices().ids)]}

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
        if level.create_activity:
            user = level.activity_user_id or self.followup_responsible_id or self.env.user
            vals = {'summary': level.activity_summary or level.name, 'note': level.activity_note or '', 'user_id': user.id}
            if level.activity_type_id:
                vals['activity_type_id'] = level.activity_type_id.id
                self.activity_schedule(**vals)
            else:
                self.activity_schedule('mail.mail_activity_data_todo', **vals)
        self.message_post(body=f'Tindak lanjut tingkat “{level.name}”: {len(invoices)} faktur jatuh tempo.')

    @api.model
    def _cron_followup(self):
        for company in self.env['res.company'].search([('clickerp_followup_enabled', '=', True)]):
            # Pengguna sistem tidak punya zona waktu, padahal jadwalnya bisa jatuh dini hari saat tanggal UTC masih kemarin.
            Partner = self.with_company(company).with_context(tz=company.tz)
            Partner.search([('followup_reminder_type', '=', 'automatic'), ('followup_status', '=', 'in_need_of_action')]).clickerp_followup_process()

    def action_clickerp_followup_send(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Kirim Pengingat', 'res_model': 'clickerp.followup.send', 'view_mode': 'form', 'target': 'new',
                'context': {'default_partner_id': self.id, 'default_company_id': self.env.company.id}}


class FollowupSend(models.TransientModel):
    _name = 'clickerp.followup.send'
    _description = 'Kirim pengingat pembayaran'

    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    subject = fields.Char('Subjek', required=True)
    body = fields.Html('Pesan', required=True)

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
        return {'type': 'ir.actions.act_window_close'}
