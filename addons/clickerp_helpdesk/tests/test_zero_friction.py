from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

NO_AI = 'odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider'


@tagged('post_install', '-at_install', 'clickerp_helpdesk', 'zf1')
class TestTicketZeroFriction(TransactionCase):
    """Klasifikasi tanpa AI, tiket publik tidak ganda, gabung tiket membawa berkas/pengikut/label (ZF-028/031)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.team = cls.env['clickerp.helpdesk.team'].search([], limit=1)
        cls.partner = cls.env['res.partner'].create({'name': 'Pelapor ZF', 'email': 'lapor.zf@example.com'})
        cls.Ticket = cls.env['clickerp.helpdesk.ticket']

    def _t(self, name, **kw):
        return self.Ticket.create({'name': name, 'team_id': self.team.id, 'partner_id': self.partner.id, **kw})

    def test_classify_without_ai(self):
        ttype = self.env['clickerp.helpdesk.type'].create({'name': 'Garansi ZF'})
        t = self._t('Klaim garansi zf MENDESAK')
        with patch(NO_AI, lambda s: None):
            t.action_ai_classify()
        self.assertEqual((t.ticket_type_id, t.priority), (ttype, '3'))
        plain = self._t('Halo semua')
        with patch(NO_AI, lambda s: None):
            plain.action_ai_classify()
        self.assertEqual((plain.ticket_type_id.id, plain.priority), (False, '0'))

    def test_public_resubmit_in_a_team_without_stages(self):
        team = self.team.create({'name': 'Tim Tanpa Tahap ZF'})
        team.stage_ids = False
        args = (team, self.partner, 'lapor.zf@example.com', 'Printer rusak')
        first = self.Ticket._clickerp_public_ticket(*args, 'isi satu')
        self.assertFalse(first.stage_id)
        self.assertEqual(first, self.Ticket._clickerp_public_ticket(*args, 'isi dua'))

    def test_public_resubmit_reuses_open_ticket(self):
        args = (self.team, self.partner, 'lapor.zf@example.com', 'Printer rusak')
        first = self.Ticket._clickerp_public_ticket(*args, 'isi satu')
        again = self.Ticket._clickerp_public_ticket(self.team, self.partner, 'LAPOR.zf@example.com', ' printer RUSAK ', 'isi dua')
        self.assertEqual(first, again)
        self.assertIn('isi dua', ''.join(first.message_ids.mapped('body')))
        self.assertNotEqual(first, self.Ticket._clickerp_public_ticket(self.team, self.partner, 'lapor.zf@example.com', 'Hal lain', 'x'))
        first.action_close()
        self.assertNotEqual(first, self.Ticket._clickerp_public_ticket(*args, 'kambuh lagi'))

    def test_merge_carries_files_followers_tags(self):
        tag = self.env['clickerp.helpdesk.tag'].create({'name': 'Tag ZF'})
        a, b = self._t('A'), self._t('B', tag_ids=[(6, 0, tag.ids)])
        follower = self.env['res.partner'].create({'name': 'Pengikut ZF'})
        b.message_subscribe(follower.ids)
        att = self.env['ir.attachment'].create({'name': 'b.txt', 'res_model': b._name, 'res_id': b.id, 'raw': b'x'})
        self.env['clickerp.helpdesk.merge.wizard'].create({'ticket_ids': [(6, 0, (a | b).ids)], 'target_id': a.id}).action_merge()
        self.assertEqual(att.res_id, a.id)
        self.assertIn(follower, a.message_partner_ids)
        self.assertIn(tag, a.tag_ids)
