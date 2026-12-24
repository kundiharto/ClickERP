"""Laporan Penjualan terkunci memakai tanda tangan dan persetujuan ClickERP yang sudah ada."""
import io

from odoo import models
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes
from odoo.tools.pdf import PdfReader

ORG_GROUP = 'clickerp_sales_marketing_report.group_org'


class SalesReport(models.Model):
    _name = 'clickerp.sales.report'
    _inherit = ['clickerp.sales.report', 'clickerp.sign.mixin', 'clickerp.approval.mixin']

    def _approval_applicable(self):
        return self.status == 'open_rolling'

    def action_request_signature(self):
        """PDF resmi dijadikan dokumen tanda tangan untuk Manajer Penjualan lalu Direktur. Belum ada yang terkirim sampai penggunanya menekan Kirim."""
        self.ensure_one()
        access = self.env['clickerp.sales.report.access']
        access._check('org')
        access._check_group('export', self.env._('Anda belum punya hak mengekspor laporan. Mintalah ke admin.'))
        if not self.env.user.has_group('clickerp_sign.group_sign_user'):
            raise UserError(self.env._('Anda memerlukan hak Sign (Pengguna) untuk meminta tanda tangan.'))
        if self.status != 'closed_locked':
            raise UserError(self.env._('Kunci periodenya dulu, supaya angka yang ditandatangani tidak berubah.'))
        snapshot = self.sudo().snapshot_ids.filtered(lambda s: s.scope_type == 'org')
        report = self.env['clickerp.sales.report.builder']._from_snapshot(snapshot, cost=False)[0]
        content = self.env['clickerp.sales.report.export']._pdf(report, signing=True)
        page = len(PdfReader(io.BytesIO(content), strict=False).pages)
        manager, director = self.env.ref('clickerp_roles.sign_role_sales_manager'), self.env.ref('clickerp_roles.sign_role_director')
        org = self.env.ref(ORG_GROUP).sudo()
        policy, name = self.env['clickerp.sales.report.policy']._for(self.company_id), self.env._('Laporan Penjualan %s', self.number)
        template = self.env['clickerp.sign.template'].create({
            'name': name, 'file_name': f'{name}.pdf', 'datas': BinaryBytes(content, f'{name}.pdf'),
            # Templat Sign terbuka bagi semua pengguna Sign; yang ini memuat angka seluruh perusahaan.
            # Sign hanya mengenali grup yang diberikan langsung, jadi paket peran yang memuat hak itu ikut disebut.
            'group_ids': [(6, 0, (org | org.all_implied_by_ids).ids)],
            'item_ids': [(0, 0, {'name': role.name, 'type': 'signature', 'role_id': role.id, 'page': page, 'pos_x': x, 'pos_y': 12.9, 'width': 20.5, 'height': 4.6}) for role, x in ((manager, 18.0), (director, 61.6))]})
        wizard = self.env['clickerp.sign.send.wizard'].with_context(default_res_model=self._name, default_res_id=self.id).create({
            'template_id': template.id, 'name': name, 'signing_order': True,
            'line_ids': [(0, 0, {'role_id': role.id, 'order': order, 'partner_id': user.partner_id.id}) for order, (role, user) in enumerate(((manager, policy.manager_id), (director, policy.director_id)), 1)]})
        self.env['clickerp.sales.report.log']._note('sign', name, self.company_id)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Minta Tanda Tangan'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'target': 'new'}
