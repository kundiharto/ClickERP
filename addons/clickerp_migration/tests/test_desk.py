from odoo.exceptions import AccessError, RedirectWarning, UserError
from odoo.tests import new_test_user, tagged

from .common import MigrationCase, partner


@tagged('-at_install', 'post_install', 'clickerp_migration')
class TestDesk(MigrationCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tables['res.partner'] += [
            partner(21, 'Klinik Sehat, PT', email='halo@klinik.example.com', city='Cimahi'),
            partner(22, 'Budi', is_company=False, parent_id=[21, 'x'], commercial_partner_id=[21, 'x'], email='budi@klinik.example.com'),
            partner(23, 'Toko Angin', phone='0813 9999 0001'), partner(24, 'Toko Lain', phone='0813-9999-0001'),
        ]

    def started(self):
        mine = self.ready()
        self.work(mine)
        return mine

    def desk(self, user=None):
        return self.api(user, 'clickerp.migration.question')

    def test_asks_once_and_only_when_it_matters(self):
        with self.source():
            mine = self.started()
            [question] = self.desk().desk()['waiting']
            self.assertEqual([(row['id'], row['same']) for row in question['rows']], [(10, True), (21, True)], 'yang bertransaksi lebih dulu')
            self.assertEqual(question['same'], ['halo@klinik.example.com'])
            self.assertTrue(self.here(mine, 23) and self.here(mine, 24), 'tanpa transaksi masuk apa adanya')
            self.assertFalse(self.here(mine, 10) or self.here(mine, 11), 'yang ditanyakan dan kontaknya menunggu')
            row = self.report(mine)
            self.assertEqual((row['asking'], row['settled']), (4, False))

    def test_the_same_company_becomes_one(self):
        with self.source():
            mine = self.started()
            question = self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id)])
            question.with_user(self.admin).with_company(self.company).answer_same([21])
            self.work(mine)
            klinik = self.here(mine, 10)
            self.assertEqual(self.here(mine, 21), klinik)
            self.assertEqual(self.here(mine, 22).parent_id, klinik, 'kontaknya ikut pindah')
            self.assertEqual(self.report(mine)['merged'], 1)
            self.assertTrue(self.report(mine)['settled'])
            self.assertEqual(len(self.env['clickerp.ownership.history'].search([('res_model', '=', 'res.partner'), ('res_id', '=', klinik.id)])), 2, 'riwayat salesnya menyusul setelah dijawab')
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
            self.assertFalse(self.desk().desk()['waiting'], 'tidak ditanyakan lagi')

    def test_an_answered_group_is_never_asked_again_in_parts(self):
        rows = self.tables['res.partner']
        rows += [partner(27, 'Apotek Tetangga', phone='0813 7777 0009'), partner(28, 'Joko', is_company=False, parent_id=[21, 'x'], commercial_partner_id=[21, 'x'], phone='0813-7777-0009'),
                 partner(25, 'Klinik Sehat Group', email='halo@klinik.example.com'), partner(26, 'Nina', is_company=False, parent_id=[21, 'x'], commercial_partner_id=[21, 'x'], email='halo@klinik.example.com')]
        self.addCleanup(rows.__delitem__, slice(-4, None))
        orders = self.tables['sale.order']
        orders.append({**orders[0], 'id': 99, 'partner_id': [27, 'x']})
        self.addCleanup(orders.pop)
        with self.source():
            mine = self.started()
            question, other = self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id)])
            self.assertEqual(({row['id'] for row in question.rows}, {row['id'] for row in other.rows}), ({10, 21, 25}, {21, 27}))
            other.with_user(self.admin).with_company(self.company).answer_same([])
            question.with_user(self.admin).with_company(self.company).answer_same([21])
            self.work(mine)
            self.api().start(self.admin.id, self.admin.id)
            self.work(mine)
        self.assertFalse(self.desk().desk()['waiting'])
        self.assertTrue(self.report(mine)['settled'], self.report(mine))
        self.assertEqual(self.here(mine, 26).parent_id, self.here(mine, 10))

    def test_different_companies_stay_apart(self):
        with self.source():
            mine = self.started()
            self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id)]).with_user(self.admin).with_company(self.company).answer_same([])
            self.work(mine)
        self.assertNotEqual(self.here(mine, 10), self.here(mine, 21))
        self.assertTrue(self.here(mine, 21))

    def test_goes_to_whoever_served_them(self):
        row = next(row for row in self.tables['res.partner'] if row['id'] == 10)
        self.addCleanup(row.update, dict(row))
        row['user_id'] = [7, 'Dimas']
        with self.source():
            mine = self.started()
        question = self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id)])
        dimas = self.here(mine, 7, 'user')
        self.assertEqual(question.user_id, dimas)
        self.assertEqual(len(self.desk(dimas).desk()['waiting']), 1)
        self.assertEqual(self.desk(self.staff).desk()['waiting'], [])
        with self.assertRaises(AccessError):
            question.with_user(self.staff).with_company(self.company).answer_same([])
        question.with_user(dimas).with_company(self.company).pass_on(self.staff.id)
        self.assertEqual(question.user_id, self.staff)
        self.assertEqual(self.desk(self.staff).desk()['waiting'][0]['passed_by'], 'Dimas')
        self.assertIn(self.env.ref('clickerp_migration.menu_desk').id, self.env['ir.ui.menu'].with_user(dimas).with_company(self.company)._load_menus_blacklist())
        self.assertNotIn(self.env.ref('clickerp_migration.menu_desk').id, self.env['ir.ui.menu'].with_user(self.staff).with_company(self.company)._load_menus_blacklist())

    def test_an_answer_can_change_until_the_data_is_in(self):
        with self.source():
            mine = self.started()
            question = self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id)]).with_user(self.admin).with_company(self.company)
            with self.assertRaisesRegex(UserError, 'tidak dikenali'):
                question.answer_same([999])
            question.answer_same([21])
            with self.assertRaisesRegex(UserError, 'sudah dijawab'):
                question.answer_same([])
            question.reopen()
            question.answer_same([])
            self.work(mine)
            self.assertNotEqual(self.here(mine, 10), self.here(mine, 21))
            with self.assertRaisesRegex((UserError, RedirectWarning), 'sudah masuk'):
                question.reopen()

    def test_an_administrator_answers_for_someone_else(self):
        """Orangnya cuti atau belum bisa masuk: administrator membuka mejanya, dan tercatat siapa yang menjawab."""
        with self.source():
            mine = self.ready()
            self.work(mine)
            question = self.env['clickerp.migration.question'].search([('migration_id', '=', mine.id), ('state', '=', 'open')], limit=1)
            owner = question.user_id
            desk = lambda user, whose: self.env['clickerp.migration.question'].with_user(user).with_context(allowed_company_ids=self.company.ids, desk_for=whose.id)
            other = self.env['res.users'].create({'name': 'Rekan Lain', 'login': 'rekan.lain@example.com', 'company_id': self.company.id, 'company_ids': [(6, 0, self.company.ids)]})
            question.user_id = other
            page = desk(self.admin, other).desk()
            self.assertEqual(([row['id'] for row in page['waiting']], page['for']), ([question.id], {'id': other.id, 'name': 'Rekan Lain'}))
            self.assertIn((other.id, 1), [(row['id'], row['open']) for row in page['team']])
            after = desk(self.admin, other).browse(question.id).answer_same([])
            self.assertEqual((after['waiting'], after['done'], question.answered_by), ([], 1, self.admin))
            # karyawan biasa tidak bisa mengintip meja orang lain
            peek = desk(other, owner).desk()
            self.assertEqual((peek['for']['id'], peek['team']), (other.id, []))

    def test_outsiders_see_nothing(self):
        portal = new_test_user(self.env, 'pindah_portal', 'base.group_portal')
        with self.assertRaises(AccessError):
            self.env['clickerp.migration.question'].with_user(portal).desk()
