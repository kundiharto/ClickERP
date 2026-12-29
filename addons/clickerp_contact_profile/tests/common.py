from odoo.tests import TransactionCase, new_test_user


class ProfileCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'no_reset_password': True})
        cls.sales = new_test_user(cls.env, 'profil_sales', 'sales_team.group_sale_salesman', name='Sari Sales', email='sari@uji.test')
        cls.manager = new_test_user(cls.env, 'profil_manajer', 'sales_team.group_sale_manager,clickerp_partner_dedupe.group_partner_dedupe_manager', name='Mira Manajer', email='mira@uji.test')
        cls.keeper = new_test_user(cls.env, 'profil_gudang', 'stock.group_stock_user', name='Gani Gudang', email='gani@uji.test')
        cls.alpha, cls.beta, cls.gamma = cls.env['res.partner'].create([
            {'name': 'PT Alfa Karya', 'is_company': True, 'email': 'info@alfa.test'}, {'name': 'RSUD Beta Sehat', 'is_company': True, 'email': 'info@beta.test'},
            {'name': 'PT Gama Raya', 'is_company': True}])
        ref = cls.env.ref
        cls.contractor, cls.group = ref('clickerp_contact_profile.type_contractor'), ref('clickerp_contact_profile.type_group')
        cls.buyer, cls.finance, cls.receiver, cls.decision = [ref(f'clickerp_contact_profile.role_{name}') for name in ('buyer', 'finance', 'receiver', 'decision')]
        cls.Relation, cls.Side = cls.env['clickerp.partner.relation'], cls.env['clickerp.partner.relation.side']

    def label(self, kind, reverse=False):
        return self.env['clickerp.relation.label'].browse(kind.id * 2 + reverse)

    def relate(self, left, kind, right, reverse=False, user=None, **vals):
        return self.Side.with_user(user or self.env.user).create({'partner_id': left.id, 'label_id': self.label(kind, reverse).id, 'other_id': right.id, **vals})

    def person(self, name, roles, parent=None, **vals):
        return self.env['res.partner'].create({'name': name, 'parent_id': (parent or self.alpha).id, 'email': f'{name.lower()}@alfa.test', 'contact_role_ids': [(6, 0, roles.ids)], **vals})

    def merge(self, survivor, loser):
        wizard = self.env['partner.safe.merge.wizard'].with_user(self.manager).create({'partner_a_id': survivor.id, 'partner_b_id': loser.id, 'survivor_id': survivor.id, 'confirm': True})
        wizard.action_merge()
        self.env.invalidate_all()
        return wizard
