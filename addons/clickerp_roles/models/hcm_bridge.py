"""Penghubung SDM ke modul lain: pekerjaan yang ditinggalkan karyawan yang keluar, dan bagian tambahan di Kepegawaian Saya."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.tools import format_date

# Kapan sebuah pekerjaan harus didahulukan penerimanya
URGENT = {'quotation': 'validity_date', 'invoice': 'invoice_date_due', 'lead': 'date_deadline', 'order': 'commitment_date'}
NO_DOCUMENT = {'approval', 'approval_rule', 'leave_approver', 'expense_approver', 'booking', 'confirm_handler'}      # penunjukan, bukan dokumen yang perlu dibuka


class HcmOffboarding(models.Model):
    _inherit = 'hcm.offboarding'

    def _impact_sources(self):
        """Yang selesai tetap atas nama lama. Hanya yang masih terbuka yang dihitung dan bisa dialihkan."""
        sources, user = super()._impact_sources(), self.employee_id.sudo().user_id
        return sources + self._work_sources(user) if user else sources

    @api.model
    def _work_sources(self, user):
        """Pekerjaan di modul lain yang masih atas nama akun ini."""
        _, mine, own = self.env._, [('user_id', '=', user.id)], {'owner': 'user_id', 'kind': 'user'}
        return [
            {'key': 'customer', 'label': _('Pelanggan dan kontak'), 'model': 'res.partner', 'domain': mine, 'critical': True, **own},
            {'key': 'lead', 'label': _('Prospek dan peluang terbuka'), 'model': 'crm.lead', 'domain': [*mine, ('stage_id.is_won', '=', False)], 'critical': True, **own},
            {'key': 'market_project', 'label': _('Proyek pasar yang dipegangnya'), 'model': 'clickerp.market.project', 'domain': [*mine, ('stage', 'not in', ['fulfilled', 'closed', 'cancelled'])], 'critical': True, **own},
            {'key': 'quotation', 'label': _('Penawaran belum dijawab'), 'model': 'sale.order', 'domain': [*mine, ('state', 'in', ['draft', 'sent'])], 'critical': True, **own},
            {'key': 'order', 'label': _('Pesanan belum dikirim atau ditagih'), 'model': 'sale.order', 'critical': True, **own,
             'domain': [*mine, ('state', '=', 'sale'), '|', ('invoice_status', '=', 'to invoice'), ('delivery_status', 'in', ['pending', 'started', 'partial'])]},
            {'key': 'invoice', 'label': _('Faktur belum lunas'), 'model': 'account.move', 'owner': 'invoice_user_id', 'kind': 'user', 'critical': True,
             'domain': [('invoice_user_id', '=', user.id), ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ['not_paid', 'partial'])]},
            {'key': 'subscription', 'label': _('Langganan berjalan'), 'model': 'sale.order', 'domain': [*mine, ('is_subscription', '=', True), ('sub_state', 'in', ['progress', 'paused'])], 'critical': True, **own},
            {'key': 'team', 'label': _('Tim penjualan yang dipimpin'), 'model': 'crm.team', 'domain': mine, **own},
            {'key': 'meeting', 'label': _('Pertemuan yang akan datang'), 'model': 'calendar.event', 'domain': [*mine, ('start', '>=', fields.Datetime.to_string(fields.Datetime.now()))], **own},
            {'key': 'booking', 'label': _('Jenis janji temu yang dilayaninya'), 'model': 'clickerp.appointment.type', 'domain': [('user_ids', 'in', user.ids)], 'owner': 'user_ids', 'kind': 'user'},
            {'key': 'supplier', 'label': _('Pemasok yang ditanganinya'), 'model': 'res.partner', 'domain': [('buyer_id', '=', user.id)], 'owner': 'buyer_id', 'kind': 'user'},
            {'key': 'purchase', 'label': _('Pembelian berjalan'), 'model': 'purchase.order', **own,
             'domain': [*mine, '|', ('state', 'in', ['draft', 'sent', 'to approve']), '&', ('state', '=', 'purchase'), ('receipt_status', 'in', ['pending', 'partial'])]},
            {'key': 'approval', 'label': _('Persetujuan yang menunggunya'), 'model': 'clickerp.approval.approver', 'domain': [*mine, ('status', 'in', ['new', 'pending']), ('request_id.state', '=', 'pending')], 'critical': True, **own},
            {'key': 'approval_rule', 'label': _('Penyetuju tetap di kategori persetujuan'), 'model': 'clickerp.approval.category.approver', 'domain': mine, 'critical': True, **own},
            {'key': 'confirm_handler', 'label': _('Petugas konfirmasi pesanan'), 'model': 'clickerp.sale.control', 'domain': [('confirm_handler_ids', 'in', user.ids)], 'owner': 'confirm_handler_ids', 'kind': 'user'},
            {'key': 'leave_approver', 'label': _('Karyawan yang cutinya ia setujui'), 'model': 'hr.employee', 'domain': [('leave_manager_id', '=', user.id)], 'owner': 'leave_manager_id', 'kind': 'user'},
            {'key': 'expense_approver', 'label': _('Karyawan yang pengeluarannya ia setujui'), 'model': 'hr.employee', 'domain': [('expense_manager_id', '=', user.id)], 'owner': 'expense_manager_id', 'kind': 'user'},
            {'key': 'production', 'label': _('Order produksi berjalan'), 'model': 'mrp.production', 'domain': [*mine, ('state', 'not in', ['done', 'cancel'])], **own},
            {'key': 'quality', 'label': _('Peringatan mutu terbuka'), 'model': 'clickerp.quality.alert', 'domain': [*mine, ('date_close', '=', False)], **own},
            {'key': 'eco', 'label': _('Perubahan teknik berjalan'), 'model': 'clickerp.eco', 'domain': [*mine, ('state', 'in', ['draft', 'progress'])], **own},
            {'key': 'ticket', 'label': _('Tiket layanan terbuka'), 'model': 'clickerp.helpdesk.ticket', 'domain': [*mine, ('closed', '=', False)], **own},
            {'key': 'project', 'label': _('Proyek yang dipimpin'), 'model': 'project.project', 'domain': mine, **own},
            {'key': 'task', 'label': _('Tugas belum selesai'), 'model': 'project.task', 'domain': [('user_ids', 'in', user.ids), ('is_closed', '=', False)], 'owner': 'user_ids', 'kind': 'user'},
            {'key': 'wa_account', 'label': _('Akun WhatsApp yang terhubung'), 'model': 'clickerp.wa.user.mapping', 'domain': mine, 'note': _('Percakapannya dialihkan di OmniCRM. Hapus hubungannya setelah itu.')},
            {'key': 'wa_chat', 'label': _('Percakapan WhatsApp terbuka'), 'model': None, 'note': _('Jumlahnya hanya ada di OmniCRM. Periksa di sana sebelum hari terakhirnya.')}]


class HcmOffboardingImpact(models.Model):
    _inherit = 'hcm.offboarding.impact'

    def _reassign(self, records, target, heir):
        person = self.offboarding_id.employee_id
        old, reason = person.sudo().user_id, self.env._('%s keluar kerja', person.name)
        if self.key == 'approval':      # penerima yang mengajukan sendiri atau sudah ikut memutuskan dilewati ke atasan yang keluar
            Category, note = self.env['clickerp.approval.category'], self.env._('Persetujuan %s diteruskan karena yang bersangkutan keluar kerja.', old.name)
            return sum(line._hand_over(target | Category._superiors(old, line.request_id.company_id), note) for line in records)
        if self.key == 'approval_rule':
            count = len(records)
            for line in records:
                same = line.category_id.approver_ids.filtered(lambda a: a.user_id == target)        # penerimanya sudah menjadi penyetuju di kategori itu
                if same:
                    same.required = same.required or line.required
                    line.unlink()
                else:
                    line.user_id = target
            return count
        if self.key == 'meeting':       # peserta lain tidak dikirimi undangan ulang
            for event in records.with_context(dont_notify=True, no_mail_to_attendees=True):
                event.write({'user_id': target.id, **({'partner_ids': [(3, old.partner_id.id), (4, target.partner_id.id)]} if old.partner_id in event.partner_ids else {})})
            return len(records)
        if self.key == 'customer':
            rule = self.env['clickerp.sale.control'].sudo()._protection(self.offboarding_id.company_id).leaver_customers
            held = records.filtered(lambda p: p.customer_rank > 0 and not p.parent_id)
            if rule != 'move':      # Penjualan memilih PJ tetapnya di “PJ Perlu Ditinjau”
                held.owner_interim = True
            if rule == 'wait':
                records -= held
                if not records:
                    return 0
        if self.key == 'invoice' and self.env['hcm.policy']._for(self.offboarding_id.company_id).commission_leaver_credit == 'seller':
            records._keep_seller()
        return super()._reassign(records.with_context(ownership_reason=reason), target, heir)

    def _transfer(self, final=False):
        super()._transfer(final)
        for line in self.filtered(lambda i: i.key == 'customer' and i.count):
            if self.env['clickerp.sale.control'].sudo()._protection(line.offboarding_id.company_id).leaver_customers == 'wait':
                line.sudo().write({'decision': 'keep', 'note': self.env._('%s pelanggan menunggu keputusan Penjualan di “PJ Perlu Ditinjau”.', line.count)})

    def _access_note(self, target):
        return False if self.key in NO_DOCUMENT else super()._access_note(target)

    def _highlights(self, records):
        name = URGENT.get(self.key)
        dated, today = records.filtered(name).sorted(name) if name else records.browse(), fields.Date.context_today(self)
        if self.key == 'quotation':     # yang masih berlaku lebih dulu; yang sudah lewat perlu ditawarkan ulang
            dated = dated.sorted(lambda r: r[name] < today)
        dated = dated[:3]
        return [Markup('%s (%s)') % (record._get_html_link(), format_date(self.env, record[name])) for record in dated] or super()._highlights(records)


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _insight_open_work(self):
        """{id akun: [(jenis, jumlah)]} untuk pekerjaan penting yang masih atas namanya."""
        out = {}
        for user in self.sudo():
            rows = [(s['label'], self.env[s['model']].sudo().search_count(s['domain'])) for s in self.env['hcm.offboarding']._work_sources(user) if s.get('critical')]
            out[user.id] = [(label, count) for label, count in rows if count]
        return out

    def action_insight_handover(self):
        self.ensure_one()
        return self._insight_employee().with_env(self.env).action_hcm_offboarding()

    def _insight_employee(self):
        return self.env['hr.employee'].sudo().with_context(active_test=False).search([('user_id', '=', self.id)], order='active desc, id desc', limit=1)


class HcmMySpace(models.AbstractModel):
    _inherit = 'hcm.my.space'

    @api.model
    def _section_names(self):
        return [*super()._section_names(), 'appraisal', 'help']

    def _section_appraisal(self, employee):
        _, domain = self.env._, [('employee_id', '=', employee.id)]
        rows = self.env['hr.appraisal'].search(domain, order='id desc', limit=3)
        if not rows:
            return None
        states = dict(rows._fields['state']._description_selection(self.env))
        return {'title': _('Penilaian Saya'), 'icon': 'star', 'rows': [{'name': r.display_name, 'badge': states.get(r.state, ''), 'action': self._open(_('Penilaian'), 'hr.appraisal', res_id=r.id)} for r in rows]}

    def _section_help(self, employee):
        _ = self.env._
        return {'title': _('Bantuan'), 'icon': 'help', 'note': _('Cara mengajukan cuti, lembur, dan koreksi absen ada di Pusat Panduan.'),
                'buttons': [{'label': _('Buka Pusat Panduan'), 'action': {'type': 'ir.actions.act_url', 'url': '/odoo/help', 'target': 'self'}}]}
