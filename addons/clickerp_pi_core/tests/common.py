from datetime import timedelta

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.tests.common import TransactionCase


class PiCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, no_reset_password=True))
        cls.company = cls.env.company
        cls.now = cls.env.cr.now()
        Users = cls.env['res.users']

        def user(login, *groups):
            return Users.create({'name': login, 'login': login, 'email': f'{login}@example.com',
                                 'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
                                 'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})
        p = 'clickerp_pi_core.group_pi_'
        cls.buyer = user('pi_buyer', p + 'purchasing')
        cls.pricer = user('pi_pricer', p + 'pricing_approver')
        cls.tech = user('pi_tech', p + 'technical')
        cls.sales = user('pi_sales', p + 'sales')
        cls.admin_product = user('pi_admin_product', p + 'product_admin')
        cls.governance = user('pi_governance', p + 'governance_admin')
        cls.partner = cls.env['res.partner'].create({'name': 'PT Pelanggan Uji'})

    def make_product(self, name='Anemometer Uji', **vals):
        return self.env['product.template'].create({
            'name': name, 'list_price': 1000.0, 'type': 'consu', 'sale_ok': True, 'pi_brand': 'Testo', 'pi_model': '425',
            'description_sale': 'Alat ukur kecepatan angin', **vals})

    def verify(self, product):
        record = self.env['pi.verification'].with_user(self.tech).create({'product_tmpl_id': product.id})
        record.action_pass()
        return record

    def make_version(self, product, price=1000.0, days=60, submit=False, approve=False, extras=True, **vals):
        offer = self.env['pi.offer'].search([('product_tmpl_id', '=', product.id)], limit=1) \
            or self.env['pi.offer'].with_user(self.buyer).create({'product_tmpl_id': product.id})
        version = self.env['pi.offer.version'].with_user(self.buyer).create({
            'offer_id': offer.id, 'selling_price': price, 'purchase_cost': price * 0.6,
            'valid_until_date': (self.now + timedelta(days=days)).date(), 'warranty_months': 12, **vals})
        if extras:
            for kind in ('supplier_quotation', 'purchase_cost', 'availability', 'lead_time'):
                self.env['pi.validity'].with_user(self.buyer).create({
                    'kind': kind, 'target_model': 'pi.offer.version', 'target_id': version.id,
                    'end_date': (self.now + timedelta(days=days)).date()})
        if submit or approve:
            version.action_submit()
        if approve:
            version.approval_request_id.with_user(self.pricer).action_approve()
        return version

    def evaluate(self, product, **kw):
        return self.env['pi.commercial.service']._evaluate(product, **kw)[product.id]

    def codes(self, result):
        return {r['code'] for r in result['reasons']}

    def shift(self, version, kind, start_days, end_days):
        """Geser masa berlaku (jalur sistem) untuk menguji batas waktu."""
        validity = version.sudo().validity_ids.filtered(lambda v: v.kind == kind and v.is_current)
        internal(validity).write({'valid_from': self.now + timedelta(days=start_days),
                                  'valid_until': self.now + timedelta(days=end_days)})
        return validity

    def set_mode(self, mode):
        self.env['ir.config_parameter'].sudo().set_str('clickerp_pi.enforcement_mode', mode)
