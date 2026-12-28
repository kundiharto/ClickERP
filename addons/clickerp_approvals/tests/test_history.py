from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_approvals')
class TestRefusalAndHistory(TransactionCase):
    """Penolakan selalu beralasan, dan perubahan aturan persetujuan tercatat beserta pengubahnya."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner = new_test_user(cls.env, 'riwayat_pemohon', 'base.group_user', name='Pemohon Riwayat')
        cls.boss = new_test_user(cls.env, 'riwayat_penyetuju', 'base.group_user', name='Penyetuju Riwayat')
        cls.spare = new_test_user(cls.env, 'riwayat_kedua', 'base.group_user', name='Penyetuju Kedua')
        cls.manager = new_test_user(cls.env, 'riwayat_manajer', 'base.group_user,clickerp_approvals.group_approval_manager', name='Manajer Riwayat')
        cls.category = cls.env['clickerp.approval.category'].create({'name': 'Riwayat Uji', 'approver_ids': [(0, 0, {'user_id': cls.boss.id, 'required': True})]})
        cls.gate_model = cls.env.ref('base.model_res_partner_category')

    def sent(self):
        request = self.env['clickerp.approval.request'].with_user(self.owner).create({'name': 'Beli kursi', 'category_id': self.category.id, 'request_owner_id': self.owner.id})
        request.action_confirm()
        return request

    def window(self, request, user=None):
        action = request.with_user(user or self.boss).action_refuse()
        self.assertEqual((action['res_model'], request.state), ('clickerp.approval.refuse', 'pending'), 'belum ada yang berubah')
        return self.env[action['res_model']].with_user(user or self.boss).browse(action['res_id'])

    def logs(self, record):
        return ' '.join(str(body) for body in record.sudo().message_ids.mapped('body'))

    # ------------------------------------------------------------------ menolak
    def test_01_window_asks_for_the_reason(self):
        request = self.sent()
        wizard = self.window(request)
        with self.assertRaisesRegex(UserError, 'Pilih alasannya'):
            wizard.action_refuse()
        wizard.note = '   '
        with self.assertRaisesRegex(UserError, 'Pilih alasannya'):
            wizard.action_refuse()
        wizard.write({'choice': 'incomplete', 'note': 'Lampirkan penawaran'})
        wizard.action_refuse()
        self.assertEqual((request.state, request.refuse_reason), ('refused', 'Data atau lampiran belum lengkap. Lampirkan penawaran'))
        self.assertIn('Lampirkan penawaran', self.logs(request))
        told = request.sudo().message_ids.filtered(lambda m: 'ditolak' in (m.body or ''))
        self.assertIn(self.owner.partner_id, told.notified_partner_ids, 'pemohon diberi tahu')

    def test_02_blank_reason_never_refuses(self):
        request = self.sent()
        for reason in (None, '', '  '):
            self.assertIsInstance(request.with_user(self.boss).action_refuse(reason), dict)
            self.assertEqual(request.state, 'pending')
        two = request | self.sent()
        with self.assertRaisesRegex(UserError, 'satu per satu'):
            two.with_user(self.boss).action_refuse()
        two.with_user(self.boss).action_refuse('Tidak perlu')
        self.assertEqual(set(two.mapped('state')), {'refused'})

    def test_03_others_do_not_get_the_window(self):
        with self.assertRaisesRegex(UserError, 'bukan approver'):
            self.sent().with_user(self.owner).action_refuse()

    def test_04_reason_is_cleared_with_the_decision(self):
        request = self.sent()
        request.with_user(self.boss).action_refuse('Nanti')
        request.with_user(self.boss).action_withdraw()
        self.assertEqual((request.state, request.refuse_reason), ('pending', False))
        request.with_user(self.boss).action_refuse('Nanti saja')
        request.with_user(self.owner).action_draft()
        self.assertFalse(request.refuse_reason)

    def test_05_reason_is_system_only(self):
        with self.assertRaises(UserError):
            self.sent().with_user(self.owner).write({'refuse_reason': 'Diubah sendiri'})

    # ------------------------------------------------------------------ riwayat aturan
    def test_10_approver_list_is_logged_once_per_save(self):
        category = self.category.with_user(self.manager)
        before = len(category.message_ids)
        category.write({'approver_ids': [(0, 0, {'user_id': self.spare.id}), (1, self.category.approver_ids.id, {'required': False})]})
        self.assertEqual(len(category.message_ids), before + 1)
        message = category.message_ids[0]
        self.assertEqual(message.author_id, self.manager.partner_id)
        for text in ('Ditambah: Penyetuju Kedua', 'Penyetuju Riwayat (wajib) → Penyetuju Riwayat'):
            self.assertIn(text, message.body)
        self.assertEqual(message.sudo().notified_partner_ids, (self.boss | self.spare).partner_id)
        category.write({'approver_ids': [(2, self.category.approver_ids.filtered(lambda l: l.user_id == self.spare).id)]})
        self.assertIn('Dihapus: Penyetuju Kedua', category.message_ids[0].body)

    def test_11_lines_changed_directly_are_logged_too(self):
        line = self.env['clickerp.approval.category.approver'].with_user(self.manager).create({'category_id': self.category.id, 'user_id': self.spare.id})
        self.assertIn('Ditambah: Penyetuju Kedua', self.logs(self.category))
        line.required = True
        self.assertIn('Penyetuju Kedua → Penyetuju Kedua (wajib)', self.logs(self.category))
        line.unlink()
        self.assertIn('Dihapus: Penyetuju Kedua (wajib)', self.logs(self.category))

    def test_12_gate_changes_are_logged_on_the_category(self):
        gate = self.env['clickerp.approval.gate'].with_user(self.manager).create({
            'model_id': self.gate_model.id, 'category_id': self.category.id, 'min_amount': 5_000_000, 'amount_field': False})
        self.assertIn('dibuat', self.category.message_ids[0].body)
        gate.write({'min_amount': 10_000_000, 'active': True})
        body = self.category.message_ids[0].body
        self.assertIn(self.gate_model.name, body)
        self.assertIn('Aktif: tidak → ya', body)
        self.assertRegex(body, 'Nominal Minimum: .*→')
        self.assertEqual(self.category.message_ids[0].author_id, self.manager.partner_id)
        before = len(self.category.message_ids)
        gate.write({'min_amount': 10_000_000})
        self.assertEqual(len(self.category.message_ids), before, 'tanpa perubahan tidak dicatat')
        other = self.env['clickerp.approval.category'].create({'name': 'Pindahan'})
        gate.category_id = other
        for category in (self.category, other):
            self.assertIn('Riwayat Uji → Pindahan', category.message_ids[0].body)
        gate.unlink()
        self.assertIn('dihapus', other.message_ids[0].body)
