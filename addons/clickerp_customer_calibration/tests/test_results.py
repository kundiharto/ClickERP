"""Hasil kalibrasi per nomor seri, dan sertifikat dari laboratorium luar."""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import BinaryBytes

from .common import UnitCommon


@tagged('post_install', '-at_install', 'clickerp_customer_calibration')
class TestResults(UnitCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.template = cls.env['clickerp.calibration.template'].create({'name': 'Kecepatan Angin', 'category_ids': [(6, 0, cls.root_categ.ids)], 'point_ids': [
            (0, 0, {'name': 'Kecepatan', 'unit': 'm/s', 'nominal': 5, 'tolerance': 0.5}), (0, 0, {'name': 'Kecepatan', 'unit': 'm/s', 'nominal': 10, 'tolerance': 0.5})]})
        cls.unit = cls.sold(serial='SN-1')
        cls.Result = cls.env['clickerp.calibration.result']

    def make(self, unit=None, readings=(5.1, 9.8)):
        result = self.Result.browse((unit or self.unit).with_user(self.agent).action_results()['res_id'])
        result = result.with_user(self.agent)
        result.standard_ids = self.standard
        for point, reading in zip(result.point_ids, readings):
            point.reading = reading
        return result

    def test_sheet_is_filled_from_the_unit(self):
        result = self.make()
        self.assertEqual((result.partner_id, result.product_id, result.serial, result.technician_id, result.state), (self.customer, self.device, 'SN-1', self.agent, 'draft'))
        self.assertEqual(result.point_ids.mapped('nominal'), [5, 10])
        self.assertEqual([round(p.correction, 4) for p in result.point_ids], [-0.1, 0.2], 'koreksi = standar dikurangi alat')
        self.assertEqual(result.verdict, 'pass')
        result.point_ids[0].reading = 6
        self.assertEqual(result.verdict, 'fail')
        self.assertEqual(self.unit.with_user(self.agent).action_results()['res_id'], result.id, 'draf yang sama dibuka lagi')

    def test_standard_reading_may_differ_from_the_nominal(self):
        result = self.make()
        result.point_ids[0].standard_value = 5.05
        self.assertAlmostEqual(result.point_ids[0].correction, -0.05)

    def test_submit_needs_everything(self):
        result = self.make(readings=(5.1,))
        with self.assertRaisesRegex(UserError, '10'):
            result.action_submit()
        result.point_ids[1].reading = 0          # nol yang diketik adalah hasil ukur, bukan isian kosong
        result.standard_ids = False
        with self.assertRaisesRegex(UserError, 'alat standar'):
            result.action_submit()
        result.standard_ids = self.standard
        result.serial = False
        with self.assertRaisesRegex(UserError, 'omor seri'):
            result.action_submit()
        result.serial = 'SN-1'
        result.action_submit()
        self.assertEqual(result.state, 'review')

    def test_expired_standard_is_refused(self):
        result = self.make()
        self.standard_plan.schedule_date = fields.Datetime.now() - timedelta(days=2)
        with self.assertRaisesRegex(UserError, 'Anemometer Acuan'):
            result.action_submit()
        result.date = self.today - timedelta(days=5)       # saat diukur masih berlaku
        result.action_submit()

    def test_second_person_issues_and_the_due_date_moves(self):
        result = self.make()
        result.technician_id = self.issuer
        result.action_submit()
        with self.assertRaises(AccessError):
            result.action_issue()
        with self.assertRaises(UserError):
            result.note = 'Diubah saat diperiksa'
        maker = result.with_user(self.issuer)
        with self.assertRaisesRegex(UserError, 'orang lain'):
            maker.action_issue()
        self.policy.self_issue = True
        maker.action_issue()
        self.assertEqual((result.state, result.issuer_id), ('issued', self.issuer))
        self.assertRegex(result.name, r'^KAL/\d{4}/\d+$')
        self.assertEqual((self.unit.last_calibrated, self.unit.due_date), (self.today, self.today + relativedelta(months=12)))

    def issued(self, unit=None):
        result = self.make(unit)
        result.action_submit()
        result.with_user(self.issuer).action_issue()
        return result

    def test_issued_result_is_locked_and_can_be_replaced(self):
        result = self.issued()
        for change in (lambda: result.write({'note': 'x'}), lambda: result.point_ids[0].write({'reading': 1}), lambda: result.point_ids[0].unlink(), lambda: result.unlink(),
                       lambda: result.write({'state': 'draft'}), lambda: result.write({'point_ids': [(0, 0, {'name': 'Baru'})]})):
            with self.assertRaises((UserError, AccessError)):
                change()
        fresh = self.Result.browse(result.action_replace()['res_id']).with_user(self.agent)
        self.assertEqual((fresh.state, fresh.replaces_id, fresh.point_ids.mapped('reading')), ('draft', result, result.point_ids.mapped('reading')))
        fresh.action_submit()
        self.assertEqual(result.state, 'issued', 'yang lama berlaku sampai penggantinya terbit')
        fresh.with_user(self.issuer).action_issue()
        self.assertEqual(result.state, 'replaced')

    def test_result_closes_the_order(self):
        order = self.env['sale.order'].browse(self.unit.action_quote()['res_id'])
        order.with_context(skip_duplicate_check=True).action_confirm()
        result = self.issued()
        self.assertEqual(result.order_name, order.name)
        self.assertEqual(self.unit.step, 'ok')

    def test_quantity_without_serials_gets_one_sheet_each(self):
        unit = self.sold(self.bulk, qty=3)
        results = self.Result.search(unit.with_user(self.agent).action_results()['domain'])
        self.assertEqual(len(results), 3)
        self.assertEqual(len(results.unit_id), 3)
        results[0].with_user(self.agent).serial = 'T-1'
        self.assertEqual(results[0].unit_id.serial, 'T-1', 'nomor seri cukup diketik sekali')

    def test_points_follow_the_last_result_without_template(self):
        self.template.active = False
        result = self.Result.browse(self.unit.action_results()['res_id'])
        self.assertFalse(result.point_ids)
        result.write({'standard_ids': self.standard.ids, 'point_ids': [(0, 0, {'name': 'Suhu', 'unit': '°C', 'nominal': 20, 'reading': 20.2, 'tolerance': 1})]})
        result.action_submit()
        result.with_user(self.issuer).action_issue()
        after = self.Result.browse(self.sold(serial='SN-2').action_results()['res_id'])
        self.assertEqual((after.point_ids.name, after.point_ids.nominal, after.point_ids.measured, after.standard_ids), ('Suhu', 20, False, self.standard))

    def test_before_delivery(self):
        """Hasil yang menyertai barang dibuat dari surat jalannya, lalu menempel ke alatnya setelah dikirim."""
        lot = self.stock_in(self.device, 'SN-7')
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [(0, 0, {'product_id': self.device.id, 'product_uom_qty': 1})]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        picking = order.picking_ids
        picking.action_assign()
        picking.move_ids.move_line_ids.lot_id = lot
        result = self.Result.browse(picking.action_calibration_results()['res_id'])
        self.assertEqual((result.serial, result.partner_id, result.picking_id), ('SN-7', self.customer, picking))
        self.assertEqual(picking.action_calibration_results()['res_id'], result.id)
        result.standard_ids = self.standard
        result.point_ids.write({'reading': 5})
        result.date = self.today - timedelta(days=3)
        result.action_submit()
        result.with_user(self.issuer).action_issue()
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.Unit._sync_deliveries(self.env.company)
        unit = self.Unit.search([('serial', '=', 'SN-7')])
        self.assertEqual((result.unit_id, unit.last_calibrated), (unit, result.date))

    def test_sheets_before_delivery_without_serials(self):
        self.stock_in(self.bulk, qty=2)
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'order_line': [(0, 0, {'product_id': self.bulk.id, 'product_uom_qty': 2})]})
        order.with_context(skip_duplicate_check=True).action_confirm()
        picking = order.picking_ids
        picking.action_assign()
        results = self.Result.search(picking.action_calibration_results()['domain'])
        self.assertEqual(len(results), 2)
        for result, serial in zip(results, ('B-1', 'B-2')):
            result.serial = serial
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.Unit._sync_deliveries(self.env.company)
        units = self.Unit.search([('product_id', '=', self.bulk.id)])
        self.assertEqual(sorted((u.serial, u.qty) for u in units), [('B-1', 1), ('B-2', 1)])
        self.assertEqual(results.unit_id, units)
        self.assertEqual(len(self.Result.search(picking.action_calibration_results()['domain'])), 2, 'dibuka lagi, bukan ditambah')

    def test_nobody_skips_the_steps(self):
        vals = {'partner_id': self.customer.id, 'product_id': self.device.id, 'serial': 'SN-1'}
        for extra in ({'state': 'issued'}, {'kind': 'external'}, {'issuer_id': self.agent.id}):
            with self.assertRaises(AccessError):
                self.Result.with_user(self.agent).create({**vals, **extra})
        draft = self.make()
        for extra in ({'state': 'issued'}, {'name': 'KAL/2030/0001'}, {'issuer_id': self.agent.id}):
            with self.assertRaises(AccessError):
                draft.write(extra)
        with self.assertRaises(AccessError):
            draft.with_user(self.sales).write({'note': 'x'})

    def test_certificates_for_units_without_serials(self):
        unit = self.sold(self.bulk, qty=3)
        wizard = self.env['clickerp.calibration.certificate'].with_user(self.sales).with_context(active_model='clickerp.customer.unit', active_ids=unit.ids).create({'provider': 'Lab Contoh'})
        self.assertEqual(len(wizard.line_ids), 3)
        wizard.line_ids[2].unlink()
        for line, number in zip(wizard.line_ids, ('1', '2')):
            line.write({'number': f'KAN-{number}', 'serial': f'B-{number}'})
        wizard.action_save()
        units = self.Unit.search([('product_id', '=', self.bulk.id)])
        self.assertEqual(sorted((u.serial or '', u.step) for u in units), [('', 'soon'), ('B-1', 'ok'), ('B-2', 'ok')])

    def test_outside_certificate(self):
        order = self.env['sale.order'].browse(self.unit.action_quote()['res_id'])
        order.with_context(skip_duplicate_check=True).action_confirm()
        day = self.today - timedelta(days=4)
        wizard = self.env['clickerp.calibration.certificate'].with_user(self.sales).with_context(active_model='clickerp.customer.unit', active_ids=self.unit.ids).create({'date': day, 'provider': 'Lab Contoh'})
        self.assertEqual(wizard.line_ids.unit_id, self.unit)
        with self.assertRaises(UserError):
            wizard.action_save()
        wizard.line_ids.write({'number': 'KAN-77', 'file': BinaryBytes(b'%PDF-1.4', filename='kan77.pdf'), 'file_name': 'kan77.pdf'})
        wizard.action_save()
        result = self.unit.result_ids
        self.assertEqual((result.kind, result.state, result.name, result.provider, result.order_name), ('external', 'issued', 'KAN-77', 'Lab Contoh', order.name))
        self.assertEqual((self.unit.last_calibrated, self.unit.step), (day, 'ok'))
        self.assertTrue(result.file)

    def test_print(self):
        result = self.issued()
        html = self.env['ir.actions.report']._render_qweb_html('clickerp_customer_calibration.report_result', result.ids)[0].decode()
        for text in ('Laporan Hasil Kalibrasi', result.name, 'SN-1', 'Anemometer Acuan', 'bukan sertifikat', '-0,1'):
            self.assertIn(text, html)
        self.policy.accreditation = 'LK-000-IDN'
        html = self.env['ir.actions.report']._render_qweb_html('clickerp_customer_calibration.report_result', result.ids)[0].decode()
        self.assertIn('LK-000-IDN', html)
        self.assertNotIn('bukan sertifikat', html)

    def test_review_waits_for_the_issuer(self):
        result = self.make()
        result.action_submit()

        def waiting(user):
            return [i for i in self.env['clickerp.my.work'].with_user(user).get_items()['items'] if i['model'] == self.Result._name]
        self.assertEqual([i['res_id'] for i in waiting(self.issuer)], [result.id])
        self.assertFalse(waiting(self.agent))
        checker = result.with_user(self.issuer)
        with self.assertRaises(UserError):
            checker.action_reject()
        checker.review_note = 'Titik 10 m/s diukur ulang'
        checker.action_reject()
        self.assertEqual(result.state, 'draft')
        self.assertEqual([i['res_id'] for i in waiting(self.agent)], [result.id])

    def test_report_prints_the_local_issue_date(self):
        """Terbit pukul 03.41 WIB tetap bertanggal hari itu, juga bila akun pencetaknya tidak punya zona waktu."""
        result = self.issued()
        result.sudo()._store({'issued_on': '2026-12-27 20:41:00'})
        html = self.env['ir.actions.report'].with_context(tz=False)._render_qweb_html('clickerp_customer_calibration.report_result', result.ids)[0].decode()
        self.assertIn('28/12/2026', html[html.index('Diterbitkan oleh'):])
