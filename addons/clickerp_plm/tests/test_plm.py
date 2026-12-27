from datetime import timedelta

from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install', 'clickerp_plm')
class TestPlm(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.prod = env['product.product'].create({'name': 'PLM Jadi', 'type': 'consu'})
        cls.a = env['product.product'].create({'name': 'PLM A', 'type': 'consu'})
        cls.b = env['product.product'].create({'name': 'PLM B', 'type': 'consu'})
        cls.c = env['product.product'].create({'name': 'PLM C', 'type': 'consu'})
        cls.wc = env['mrp.workcenter'].create({'name': 'PLM WC'})
        cls.bom = env['mrp.bom'].create({
            'product_tmpl_id': cls.prod.product_tmpl_id.id, 'product_qty': 1,
            'bom_line_ids': [(0, 0, {'product_id': cls.a.id, 'product_qty': 2}), (0, 0, {'product_id': cls.b.id, 'product_qty': 1})],
            'operation_ids': [(0, 0, {'name': 'Rakit', 'workcenter_id': cls.wc.id, 'time_cycle_manual': 10})],
        })
        env['clickerp.eco.stage'].search([]).approval_template_ids.user_ids = False       # penyetuju yang sudah diatur di datanya tidak ikut menentukan
        cls.eco = env['clickerp.eco'].create({'title': 'Ganti bahan', 'product_tmpl_id': cls.prod.product_tmpl_id.id, 'bom_id': cls.bom.id})

    def _to_final_stage(self, eco):
        eco.action_next_stage()
        eco.action_next_stage()
        self.assertTrue(eco.stage_id.final)

    def test_01_revision_is_inactive_copy_with_version(self):
        self.eco.action_new_revision()
        new = self.eco.new_bom_id
        self.assertFalse(new.active)
        self.assertEqual(new.version, 2)
        self.assertEqual(new.previous_bom_id, self.bom)
        self.assertEqual(len(new.bom_line_ids), 2)
        self.assertEqual(self.eco.state, 'progress')
        self.assertTrue(self.bom.eco_locked)

    def test_02_changes_diff(self):
        self.eco.action_new_revision()
        new = self.eco.new_bom_id
        new.bom_line_ids.filtered(lambda l: l.product_id == self.a).product_qty = 3
        new.bom_line_ids.filtered(lambda l: l.product_id == self.b).unlink()
        self.env['mrp.bom.line'].create({'bom_id': new.id, 'product_id': self.c.id, 'product_qty': 5})
        self.eco.action_compute_changes()
        kinds = {c.name: c.kind for c in self.eco.change_ids}
        self.assertEqual(kinds['PLM A'], 'changed')
        self.assertEqual(kinds['PLM B'], 'removed')
        self.assertEqual(kinds['PLM C'], 'added')

    def test_03_apply_requires_approval_and_swaps_bom(self):
        self.eco.action_new_revision()
        self._to_final_stage(self.eco)
        self.assertEqual(self.eco.approvals_pending, 1)
        self.assertFalse(self.eco.can_apply)
        with self.assertRaises(UserError):
            self.eco.action_apply()
        self.eco.approval_ids.action_approve()
        self.assertTrue(self.eco.can_apply)
        self.eco.action_apply()
        self.assertEqual(self.eco.state, 'done')
        self.assertFalse(self.bom.active)
        self.assertTrue(self.eco.new_bom_id.active)

    def test_04_rejection_blocks(self):
        self.eco.action_new_revision()
        self._to_final_stage(self.eco)
        self.eco.approval_ids.action_reject()
        self.assertFalse(self.eco.can_apply)

    def test_05_scheduled_effectivity(self):
        self.eco.action_new_revision()
        self._to_final_stage(self.eco)
        self.eco.approval_ids.action_approve()
        self.eco.write({'effectivity': 'date', 'effectivity_date': fields.Datetime.now() + timedelta(days=3)})
        self.eco.action_apply()
        self.assertNotEqual(self.eco.state, 'done')
        self.env['clickerp.eco']._cron_apply_scheduled()
        self.assertNotEqual(self.eco.state, 'done')
        self.eco.effectivity_date = fields.Datetime.now() - timedelta(minutes=1)
        self.env['clickerp.eco']._cron_apply_scheduled()
        self.assertEqual(self.eco.state, 'done')

    def test_06_stage_blocked_by_pending_mandatory(self):
        self.eco.action_new_revision()
        self.eco.action_next_stage()
        self.eco.action_next_stage()           # tahap Persetujuan (final)
        with self.assertRaises(UserError):
            self.eco.action_next_stage()       # sudah akhir

    def test_07_cancel_removes_unused_revision(self):
        self.eco.action_new_revision()
        new_id = self.eco.new_bom_id.id
        self.eco.action_cancel()
        self.assertEqual(self.eco.state, 'cancel')
        self.assertFalse(self.env['mrp.bom'].with_context(active_test=False).browse(new_id).exists())

    def test_08_next_stage_button_visibility(self):
        """Tombol Tahap Berikutnya tampil sampai tahap akhir; ekspresinya hanya memakai field yang ada di peramban."""
        arch = etree.fromstring(self.env['clickerp.eco'].get_view(view_type='form')['arch'])
        expr = arch.xpath("//button[@name='action_next_stage']")[0].get('invisible')
        self.assertNotIn('stage_id.', expr)
        self.assertTrue(arch.xpath("//field[@name='stage_final']"))
        hidden = lambda: safe_eval(expr, {'state': self.eco.state, 'stage_final': self.eco.stage_final})
        self.assertFalse(hidden())
        self._to_final_stage(self.eco)
        self.assertTrue(hidden())

    def test_09_supervisor_proposes_manager_revises(self):
        """Tanpa hak mengubah BoM (Supervisor Produksi): tombol revisi/terapkan tidak ditawarkan, dan server menjawab dengan kalimat jelas."""
        Users = self.env['res.users'].with_context(no_reset_password=True)
        sup, mgr = (Users.create({'name': n, 'login': n, 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref(g).id])]})
                    for n, g in (('plm_sup', 'mrp.group_mrp_user'), ('plm_mgr', 'mrp.group_mrp_manager')))
        buttons = lambda user: set(etree.fromstring(self.env['clickerp.eco'].with_user(user).get_view(view_type='form')['arch']).xpath('//header/button/@name'))
        self.assertFalse({'action_new_revision', 'action_apply'} & buttons(sup))
        self.assertIn('action_next_stage', buttons(sup))
        self.assertLessEqual({'action_new_revision', 'action_apply', 'action_next_stage'}, buttons(mgr))
        eco = self.eco.with_user(sup)
        with self.assertRaisesRegex(UserError, 'Manajer'):
            eco.action_new_revision()
        self.eco.with_user(mgr).action_new_revision()
        self.assertTrue(eco.new_bom_id)
        eco.action_new_revision()                 # revisi yang sudah ada tetap bisa dibuka

    def test_10_supervisor_cancels_eco_with_revision(self):
        """Supervisor hanya membaca BoM, tetapi boleh membatalkan ECO; revisi yang belum dipakai ikut dibersihkan, BoM lama tetap."""
        sup = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'plm_sup2', 'login': 'plm_sup2', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id, self.env.ref('mrp.group_mrp_user').id])]})
        self.eco.action_new_revision()
        revision = self.eco.new_bom_id
        self.eco.with_user(sup).action_cancel()
        self.assertEqual(self.eco.state, 'cancel')
        self.assertFalse(revision.exists())
        self.assertTrue(self.bom.exists().active)
        with self.assertRaises(AccessError):
            self.bom.with_user(sup).write({'code': 'x'})


@tagged('post_install', '-at_install', 'clickerp_plm')
class TestEcoStageGate(TransactionCase):
    """Tahap persetujuan tidak bisa dilewati dengan cara apa pun, dan penyetujunya mendapat aktivitas."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)
        mk = lambda name, group: Users.create({'name': name, 'login': name.lower().replace(' ', '_'), 'group_ids': [(6, 0, [env.ref('base.group_user').id, env.ref(group).id])]})
        cls.sup, cls.mgr, cls.other = mk('Eco Pengusul', 'mrp.group_mrp_user'), mk('Eco Penyetuju', 'mrp.group_mrp_manager'), mk('Eco Manajer Lain', 'mrp.group_mrp_manager')
        env['clickerp.eco.stage'].search([]).approval_template_ids.unlink()
        env['clickerp.eco.stage'].search([]).write({'sequence': 900})
        Stage = env['clickerp.eco.stage']
        cls.first = Stage.create({'name': 'Usul', 'sequence': 1})
        cls.review = Stage.create({'name': 'Tinjau', 'sequence': 2})
        cls.gate = Stage.create({'name': 'Persetujuan Teknik', 'sequence': 3, 'approval_template_ids': [(0, 0, {'name': 'Teknik', 'user_ids': [(6, 0, cls.mgr.ids)]})]})
        cls.final = Stage.create({'name': 'Siap', 'sequence': 4, 'final': True})
        product = env['product.product'].create({'name': 'Produk Tahap', 'type': 'consu'})
        cls.bom = env['mrp.bom'].create({'product_tmpl_id': product.product_tmpl_id.id, 'product_qty': 1})
        cls.eco = cls._new()

    @classmethod
    def _new(cls, **vals):
        return cls.env['clickerp.eco'].with_user(cls.sup).create({'title': 'Uji tahap', 'product_tmpl_id': cls.bom.product_tmpl_id.id, 'bom_id': cls.bom.id, **vals})

    def _todo(self, eco=None):
        eco = eco or self.eco
        return eco.sudo().activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref('clickerp_plm.activity_eco_approval')).user_id

    def test_drag_cannot_skip_an_approval_stage(self):
        with self.assertRaisesRegex(UserError, 'Persetujuan Teknik'):
            self.eco.stage_id = self.final
        self.eco.stage_id = self.gate                       # tahap tanpa persetujuan boleh dilompati
        with self.assertRaisesRegex(UserError, 'tertunda'):
            self.eco.stage_id = self.final
        self.eco.approval_ids.with_user(self.mgr).action_reject()
        with self.assertRaisesRegex(UserError, 'ditolak'):
            self.eco.stage_id = self.final
        self.eco.approval_ids.with_user(self.mgr).action_approve()
        self.eco.stage_id = self.final
        self.assertEqual(self.eco.stage_id, self.final)

    def test_new_and_copied_eco_start_before_the_gate(self):
        self.assertEqual(self._new(stage_id=self.final.id).stage_id, self.gate)
        self.eco.stage_id = self.gate
        self.eco.approval_ids.with_user(self.mgr).action_approve()
        self.eco.stage_id = self.final
        self.assertEqual(self.eco.copy().stage_id, self.first)

    def test_closed_eco_does_not_move(self):
        self.eco.action_cancel()
        with self.assertRaisesRegex(UserError, 'selesai'):
            self.eco.stage_id = self.review

    def test_going_back_asks_again(self):
        self.eco.stage_id = self.gate
        self.eco.approval_ids.with_user(self.mgr).action_approve()
        self.eco.stage_id = self.first
        self.assertFalse(self.eco.approval_ids)
        self.eco.action_next_stage()                        # mundur tidak membuat ECO buntu
        self.eco.stage_id = self.gate
        self.assertEqual((self.eco.approval_ids.status, self._todo()), ('none', self.mgr))

    def test_reset_after_cancel_needs_new_approval(self):
        self.eco.stage_id = self.gate
        self.eco.approval_ids.with_user(self.mgr).action_approve()
        self.eco.stage_id = self.final
        self.eco.action_cancel()
        self.eco.action_reset()
        self.assertEqual((self.eco.state, self.eco.stage_id), ('draft', self.first))
        self.assertFalse(self.eco.approval_ids)

    def test_stages_with_same_sequence_are_not_skipped(self):
        (self.first | self.review | self.gate | self.final).sequence = 5
        self.eco.action_next_stage()
        self.assertEqual(self.eco.stage_id, self.review)
        self.eco.action_next_stage()
        self.assertEqual(self.eco.stage_id, self.gate)

    def test_decision_only_through_the_buttons(self):
        self.eco.stage_id = self.gate
        with self.assertRaises(AccessError):
            self.eco.approval_ids.with_user(self.sup).write({'status': 'approved'})
        with self.assertRaises(AccessError):
            self.eco.approval_ids.with_user(self.sup).unlink()
        with self.assertRaises(UserError):
            self.eco.approval_ids.with_user(self.other).action_approve()

    def test_approver_is_told_until_decided(self):
        self.assertFalse(self._todo())
        self.eco.stage_id = self.gate
        self.assertEqual(self._todo(), self.mgr)
        self.eco.title = 'Judul baru'
        self.assertEqual(len(self.eco.sudo().activity_ids), 1)
        self.eco.approval_ids.with_user(self.mgr).action_approve()
        self.assertFalse(self._todo())

    def test_without_named_approver_every_manager_is_told(self):
        self.gate.approval_template_ids.user_ids = False
        self.eco.stage_id = self.gate
        self.assertLessEqual(self.mgr | self.other, self._todo())
        self.assertNotIn(self.sup, self._todo())
        self.eco.approval_ids.with_user(self.other).action_approve()
        self.assertFalse(self._todo(), 'satu keputusan cukup, aktivitas yang lain ikut hilang')

    def test_cancelled_eco_leaves_no_activity(self):
        self.eco.stage_id = self.gate
        self.eco.action_cancel()
        self.assertFalse(self._todo())
