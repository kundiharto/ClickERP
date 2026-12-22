from datetime import timedelta

from odoo import fields

from odoo.addons.clickerp_pi_content.tests.common import ContentCommon


class AnalyticsCommon(ContentCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.supplier = cls.env['res.partner'].create({'name': 'PT Pemasok Analitik', 'is_company': True})
        cls.supplier2 = cls.env['res.partner'].create({'name': 'CV Pemasok Kedua', 'is_company': True})
        p = 'clickerp_pi_core.group_pi_'
        cls.boss = cls.env['res.users'].create({'name': 'Pimpinan Analitik', 'login': 'pa_boss', 'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
                                                'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', p + 'sales', p + 'product_admin', p + 'governance_admin')])]})
        cls.department = cls.env['hr.department'].create({'name': 'Dept Analitik'})
        cls.outsider = cls.env['res.users'].create({'name': 'Luar Analitik', 'login': 'pa_out', 'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})

    def service(self, user):
        return self.env['pi.analytics'].with_user(user)

    def backdate(self, record, moment, field='create_date'):
        """Mundurkan tanggal langsung di basis data (hanya untuk tes)."""
        record.flush_recordset()
        self.env.cr.execute(f'UPDATE {record._table} SET {field} = %s WHERE id IN %s', (moment, tuple(record.ids)))
        record.invalidate_recordset()

    def ask(self, name, product=None, qty=1.0, days_ago=1, origin='customer', status=None, **vals):
        internal = {'department_id': self.department.id, 'purpose_kind': 'price_check', 'purpose_text': 'Uji', 'requester_id': self.env.uid} if origin == 'internal' else {}
        inquiry = self.env['pi.inquiry'].create({**internal, 'origin': origin, 'partner_id': self.partner.id if origin == 'customer' else False,
                                                 'line_ids': [(0, 0, {'name': name, 'product_tmpl_id': product.id if product else False, 'qty': qty, **vals})]})
        line = inquiry.line_ids
        if status:
            line.flush_recordset()
            self.env.cr.execute('UPDATE pi_inquiry_line SET match_status = %s WHERE id = %s', (status, line.id))
            line.invalidate_recordset()
        self.backdate(inquiry, self.now - timedelta(days=days_ago))
        self.backdate(line, self.now - timedelta(days=days_ago))
        return line

    def quote(self, product, price, days_ago=0, partner=None):
        today = fields.Date.context_today(self.env['res.users'])
        quotation = self.env['pi.supplier.quotation'].with_user(self.buyer).create({
            'partner_id': (partner or self.supplier).id, 'supplier_reference': f'A-{product.id}-{price}-{days_ago}',
            'valid_from_date': today, 'valid_until_date': today + timedelta(days=60), 'currency_id': self.company.currency_id.id,
            'line_ids': [(0, 0, {'product_tmpl_id': product.id, 'min_qty': 1.0, 'unit_price': price, 'lead_time_days': 7})]})
        quotation.action_verify()
        self.backdate(quotation, self.now - timedelta(days=days_ago), 'received_at')
        return quotation

    def metric(self, code, user=None, days=90):
        area = self.env['pi.metric'].search([('code', '=', code)]).area
        return next(m for m in self.service(user or self.boss).get_metrics(area, days) if m['code'] == code)
