from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_sign', 'zf1')
class TestSendWizardKeepsSigners(TransactionCase):
    """Mengganti templat tidak menghapus penandatangan yang perannya sama (ZF-035)."""

    def test_signers_kept_by_role(self):
        Role = self.env['clickerp.sign.role']
        r1, r2, r3 = (Role.create({'name': n}) for n in ('Peran ZF1', 'Peran ZF2', 'Peran ZF3'))
        p1, p2 = (self.env['res.partner'].create({'name': n, 'email': n + '@example.com'}) for n in ('zfsatu', 'zfdua'))
        W = self.env['clickerp.sign.send.wizard']
        lines = [(0, 0, vals) for vals in W._lines_for_roles(r1 | r2, {r1.id: p1.id, r2.id: p2.id}, p1.id)]
        self.assertEqual([l[2]['partner_id'] for l in lines], [p1.id, p2.id])
        kept = W._lines_for_roles(r2 | r3, {r1.id: p1.id, r2.id: p2.id}, p1.id)
        self.assertEqual([(l['role_id'], l['partner_id']) for l in kept], [(r2.id, p2.id), (r3.id, False)])
        fresh = W._lines_for_roles(r3, {}, p1.id)
        self.assertEqual(fresh[0]['partner_id'], p1.id, 'penandatangan pertama tetap terisi bila belum ada peran yang cocok')
