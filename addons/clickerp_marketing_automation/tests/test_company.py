from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_marketing_automation')
class TestParticipantCompany(TransactionCase):

    def test_participant_of_another_company_is_hidden(self):
        """Nama peserta mengikuti perusahaan kampanyenya; kampanye tanpa perusahaan dipakai bersama."""
        other = self.env['res.company'].create({'name': 'Perusahaan Kampanye Lain'})
        partner = self.env['res.partner'].create({'name': 'Peserta Uji'})
        campaigns = self.env['marketing.campaign'].create([
            {'name': 'Kampanye Uji', 'model_id': self.env['ir.model']._get('res.partner').id, 'company_id': company} for company in (False, self.env.company.id, other.id)])
        shared, ours, theirs = participants = self.env['marketing.participant'].create([{'campaign_id': campaign.id, 'res_id': partner.id} for campaign in campaigns])
        user = new_test_user(self.env, 'kampanye_a', groups='base.group_user,clickerp_marketing_automation.group_marketing_automation_user')
        Participant = self.env['marketing.participant'].with_user(user)
        self.assertEqual(Participant.search([('id', 'in', participants.ids)]), shared | ours)
        with self.assertRaises(AccessError):
            Participant.browse(theirs.id).read(['name'])
