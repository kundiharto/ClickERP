import json

from odoo.tests import TransactionCase, new_test_user


class LogCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Log, cls.Rule = cls.env['clickerp.change.log'], cls.env['clickerp.change.rule']
        cls.Rule._suggest()
        cls.staff = new_test_user(cls.env, 'staf.log', groups='base.group_user,base.group_partner_manager', name='Staf Pencatat')
        cls.admin = new_test_user(cls.env, 'admin.log', groups='base.group_system,base.group_partner_manager', name='Admin Pencatat')

    def setUp(self):
        super().setUp()
        self.commit()
        self.last = self.Log.search([], limit=1).id or 0

    def commit(self):
        """Yang terjadi tepat sebelum transaksi disimpan."""
        self.env.flush_all()
        self.env.cr.precommit.run()

    def logs(self, model=None):
        self.commit()
        return self.Log.search([('id', '>', self.last), *([('res_model', '=', model)] if model else [])], order='id')

    def rows(self, log):
        return {row['field']: row for row in json.loads(log.details)}
