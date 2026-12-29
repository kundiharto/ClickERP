from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'clickerp_ownership')
class TestOwnership(TransactionCase):
    """Kelompok 7: riwayat PJ dan koreksi atribusi (H1, K12)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rina = new_test_user(cls.env, 'own_rina', 'sales_team.group_sale_salesman_all_leads', name='Rina')
        cls.budi = new_test_user(cls.env, 'own_budi', 'sales_team.group_sale_salesman_all_leads', name='Budi')
        cls.maya = new_test_user(cls.env, 'own_maya', 'sales_team.group_sale_manager', name='Maya')
        cls.expo, cls.web = cls.env['utm.source'].create([{'name': 'Pameran'}, {'name': 'Situs Web'}])
        cls.lead = cls.env['crm.lead'].with_user(cls.rina).create({'name': 'Kafe Baru', 'type': 'opportunity', 'user_id': cls.rina.id, 'source_id': cls.expo.id})

    def _history(self, record, kind=None):
        return self.env['clickerp.ownership.history'].search([('res_model', '=', record._name), ('res_id', '=', record.id)] + ([('kind', '=', kind)] if kind else []))

    def _correct(self, user, record=None, **vals):
        record = record or self.lead
        return self.env['clickerp.ownership.correction'].with_user(user).create({'res_model': record._name, 'res_id': record.id, 'reason': 'Data pameran salah', **vals})

    def test_merging_keeps_everyone_who_found_it(self):
        later = self.env['crm.lead'].with_user(self.budi).create({'name': 'Kafe Baru cabang', 'type': 'opportunity', 'user_id': self.budi.id, 'probability': 90})
        self.env.cr.execute("UPDATE crm_lead SET create_date = '2026-01-05 03:00:00' WHERE id = %s", (self.lead.id,))
        self.env.cr.execute("UPDATE crm_lead SET create_date = '2026-03-05 03:00:00' WHERE id = %s", (later.id,))
        self.env.invalidate_all()
        kept = (self.lead | later).with_user(self.maya).merge_opportunity()
        self.assertEqual(kept.first_touch_user_id, self.rina, 'yang paling dulu mencatat, siapa pun yang menang saat digabung')
        merged = self._history(kept, 'merged')
        self.assertEqual(len(merged), 1)
        self.assertIn('Rina' if kept == later else 'Budi', merged.summary)
        owners = self._history(kept, 'owner').new_owner_id
        self.assertEqual(owners & (self.rina | self.budi), self.rina | self.budi, 'riwayat peluang yang kalah ikut terbawa')

    def test_first_touch_is_the_creator(self):
        self.assertEqual(self.lead.first_touch_user_id, self.rina)
        faked = self.env['crm.lead'].with_user(self.rina).create({'name': 'X', 'first_touch_user_id': self.budi.id})
        self.assertEqual(faked.first_touch_user_id, self.rina)
        self.assertEqual(self.lead.with_user(self.budi).copy().first_touch_user_id, self.budi, 'salinan dicatat atas nama penyalin')

    def test_owner_change_is_recorded(self):
        self.lead.with_user(self.rina).user_id = self.budi
        row = self._history(self.lead, 'owner')[0]
        self.assertEqual((row.previous_owner_id, row.new_owner_id, row.changed_by_user_id, row.first_touch_user_id, row.lead_source),
                         (self.rina, self.budi, self.rina, self.rina, 'Pameran'))
        self.assertEqual(row.summary, 'Rina → Budi')
        self.assertIn('Rina → Budi', str(self.lead.with_user(self.budi).ownership_timeline))
        before = len(self._history(self.lead))
        self.lead.with_user(self.rina).write({'user_id': self.budi.id, 'name': 'Kafe Lama'})
        self.assertEqual(len(self._history(self.lead)), before, 'nilai yang sama tidak dicatat ulang')

    def test_non_manager_refused(self):
        for vals in ({'first_touch_user_id': self.budi.id}, {'source_id': self.web.id}, {'source_id': False}):
            with self.assertRaises(AccessError):
                self.lead.with_user(self.rina).write(vals)
        with self.assertRaises(AccessError):
            self._correct(self.rina, new_user_id=self.budi.id)
        with self.assertRaises(AccessError):
            self.lead.with_user(self.rina)._ownership_correct({'first_touch_user_id': self.budi.id}, 'coba')
        with self.assertRaises(AccessError):
            self.lead.with_user(self.rina).with_context(ownership_correction=True).write({'first_touch_user_id': self.budi.id})

    def test_manager_needs_reason_and_history_survives(self):
        with self.assertRaises(AccessError):
            self.lead.with_user(self.maya).write({'source_id': self.web.id})
        with self.assertRaises(UserError):
            self._correct(self.maya, new_user_id=self.budi.id, reason='   ').action_confirm()
        self._correct(self.maya, new_user_id=self.budi.id).action_confirm()
        self._correct(self.maya, target='lead_source', new_source_id=self.web.id).action_confirm()
        self.assertEqual((self.lead.first_touch_user_id, self.lead.source_id), (self.budi, self.web))
        first, source = self._history(self.lead, 'first_touch'), self._history(self.lead, 'lead_source')
        self.assertEqual((first.previous_first_touch_user_id, first.first_touch_user_id, first.change_reason), (self.rina, self.budi, 'Data pameran salah'))
        self.assertEqual((source[0].previous_lead_source, source[0].lead_source, source[0].changed_by_user_id), ('Pameran', 'Situs Web', self.maya))
        self.assertEqual(source[1].lead_source, 'Pameran', 'nilai pertama tetap tercatat')

    def test_history_is_append_only(self):
        rows = self._history(self.lead)
        self.assertTrue(rows)
        for user in (self.maya, self.env.ref('base.user_root')):
            with self.assertRaises((UserError, AccessError)):
                rows.with_user(user).write({'change_reason': 'x'})
            with self.assertRaises((UserError, AccessError)):
                rows.with_user(user).unlink()
        with self.assertRaises(AccessError):
            rows.with_user(self.maya).create({'res_model': 'crm.lead', 'res_id': self.lead.id, 'kind': 'owner'})

    def test_empty_source_may_be_filled_once(self):
        lead = self.env['crm.lead'].with_user(self.rina).create({'name': 'Tanpa sumber'})
        lead.source_id = self.web
        with self.assertRaises(AccessError):
            lead.source_id = self.expo

    def test_order_and_partner(self):
        partner = self.env['res.partner'].with_user(self.maya).create({'name': 'Toko', 'user_id': self.rina.id, 'lead_source_id': self.expo.id})
        self.assertEqual(self._history(partner, 'owner').new_owner_id, self.rina)
        order = self.env['sale.order'].with_user(self.rina).create({'partner_id': partner.id, 'user_id': self.rina.id})
        order.with_user(self.maya).user_id = self.budi  # sales biasa tidak boleh mengganti salesperson (clickerp_quotation)
        self.assertEqual(self._history(order, 'owner')[0].new_owner_id, self.budi)
        with self.assertRaises(UserError):
            self._correct(self.maya, order, target='lead_source', new_source_id=self.web.id).action_confirm()

    def test_forms_still_save(self):
        with Form(self.env['crm.lead'].with_user(self.rina), 'crm.crm_lead_view_form') as form:
            form.name = 'Lewat formulir'
        with Form(form.record.with_user(self.rina), 'crm.crm_lead_view_form') as form:
            form.user_id = self.budi
        self.assertTrue(self._history(form.record, 'owner'))
