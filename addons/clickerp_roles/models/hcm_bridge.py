"""Penghubung SDM ke modul lain: pekerjaan yang ditinggalkan karyawan yang keluar, dan bagian tambahan di Kepegawaian Saya."""
from odoo import api, models


class HcmOffboarding(models.Model):
    _inherit = 'hcm.offboarding'

    def _impact_sources(self):
        """Yang selesai tetap atas nama lama. Hanya yang masih terbuka yang dihitung dan bisa dialihkan."""
        sources, _, user = super()._impact_sources(), self.env._, self.employee_id.sudo().user_id
        if not user:
            return sources
        mine, own = [('user_id', '=', user.id)], {'owner': 'user_id', 'kind': 'user'}
        return sources + [
            {'key': 'customer', 'label': _('Pelanggan dan kontak'), 'model': 'res.partner', 'domain': mine, 'critical': True, **own},
            {'key': 'lead', 'label': _('Prospek dan peluang terbuka'), 'model': 'crm.lead', 'domain': [*mine, ('stage_id.is_won', '=', False)], 'critical': True, **own},
            {'key': 'quotation', 'label': _('Penawaran belum dijawab'), 'model': 'sale.order', 'domain': [*mine, ('state', 'in', ['draft', 'sent'])], 'critical': True, **own},
            {'key': 'order', 'label': _('Pesanan belum dikirim atau ditagih'), 'model': 'sale.order', 'critical': True, **own,
             'domain': [*mine, ('state', '=', 'sale'), '|', ('invoice_status', '=', 'to invoice'), ('delivery_status', 'in', ['pending', 'started', 'partial'])]},
            {'key': 'invoice', 'label': _('Faktur belum lunas'), 'model': 'account.move', 'owner': 'invoice_user_id', 'kind': 'user', 'critical': True,
             'domain': [('invoice_user_id', '=', user.id), ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ['not_paid', 'partial'])]},
            {'key': 'purchase', 'label': _('Pembelian berjalan'), 'model': 'purchase.order', **own,
             'domain': [*mine, '|', ('state', 'in', ['draft', 'sent', 'to approve']), '&', ('state', '=', 'purchase'), ('receipt_status', 'in', ['pending', 'partial'])]},
            {'key': 'approval', 'label': _('Persetujuan yang menunggunya'), 'model': 'clickerp.approval.approver', 'domain': [*mine, ('status', 'in', ['new', 'pending']), ('request_id.state', '=', 'pending')], 'critical': True, **own},
            {'key': 'approval_rule', 'label': _('Penyetuju tetap di kategori persetujuan'), 'model': 'clickerp.approval.category.approver', 'domain': mine, 'critical': True, **own},
            {'key': 'ticket', 'label': _('Tiket layanan terbuka'), 'model': 'clickerp.helpdesk.ticket', 'domain': [*mine, ('closed', '=', False)], **own},
            {'key': 'project', 'label': _('Proyek yang dipimpin'), 'model': 'project.project', 'domain': mine, **own},
            {'key': 'task', 'label': _('Tugas belum selesai'), 'model': 'project.task', 'domain': [('user_ids', 'in', user.ids), ('is_closed', '=', False)], 'owner': 'user_ids', 'kind': 'user'},
            {'key': 'wa_account', 'label': _('Akun WhatsApp yang terhubung'), 'model': 'clickerp.wa.user.mapping', 'domain': mine, 'note': _('Percakapannya dialihkan di OmniCRM. Hapus hubungannya setelah itu.')},
            {'key': 'wa_chat', 'label': _('Percakapan WhatsApp terbuka'), 'model': None, 'note': _('Jumlahnya hanya ada di OmniCRM. Periksa di sana sebelum hari terakhirnya.')}]


class HcmOffboardingImpact(models.Model):
    _inherit = 'hcm.offboarding.impact'

    def _reassign(self, records, target, heir):
        old = self.offboarding_id.employee_id.sudo().user_id
        if self.key == 'task':
            records.write({'user_ids': [(3, old.id), (4, target.id)]})
            return len(records)
        if self.key == 'approval':
            nobody = self.env['clickerp.approval.delegation']
            for line in records:
                line._assign(target, nobody)
            return len(records.filtered(lambda r: r.user_id == target))
        if self.key == 'approval_rule':
            double = records.filtered(lambda r: target in r.category_id.approver_ids.user_id)
            (records - double).write({'user_id': target.id})
            count = len(records)
            double.unlink()         # penerimanya sudah menjadi penyetuju di kategori itu
            return count
        return super()._reassign(records, target, heir)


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
