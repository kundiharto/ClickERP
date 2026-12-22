from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_marketing_automation', 'zf1')
class TestEnrollDedupe(TransactionCase):
    """Satu alamat email hanya menerima kampanye sekali; efek samping templat terlihat sebelum diterapkan (ZF-037/038)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        P = cls.env['res.partner'].with_context(skip_dedupe_check=True)
        cls.a = P.create({'name': 'Sama A', 'email': 'sama.zf@contoh.id'})
        cls.b = P.create({'name': 'Sama B', 'email': '"Sama B" <SAMA.ZF@contoh.id>'})

    def _campaign(self, **kw):
        c = self.env['marketing.campaign'].create({'name': 'ZF', 'domain': repr([('id', 'in', (self.a | self.b).ids)]), **kw})
        self.env['marketing.activity'].create({'campaign_id': c.id, 'name': 'x', 'activity_type': 'log_note', 'note_body': 'x'})
        return c

    def test_same_email_enrolled_once_by_default(self):
        c = self._campaign()
        self.assertEqual(c.unique_field_id.name, 'email_normalized')
        c.action_start()
        self.assertEqual(c.total_count, 1)

    def test_dedupe_can_be_switched_off(self):
        c = self._campaign(unique_field_id=False)
        c.action_start()
        self.assertEqual(c.total_count, 2)

    def test_event_partner_lookup_is_exact_and_stable(self):
        Sub = self.env['mailing.subscription']
        self.env['res.partner'].create({'name': 'Mirip', 'email': 'samaxzf@contoh.id'})
        self.assertEqual(Sub._clickerp_event_partner('sama_zf@contoh.id'), self.env['res.partner'])
        self.assertEqual(Sub._clickerp_event_partner('Sama.ZF@contoh.id'), self.a)

    def test_template_wizard_lists_side_effects(self):
        from odoo.addons.clickerp_marketing_automation.models.templates import TEMPLATES
        avail = self.env['marketing.campaign.templates'].get_available()
        key = next(k for k in avail if any(n.get('program') or n.get('lists') for n in TEMPLATES[k]['activities']))
        w = self.env['marketing.campaign.template.wizard'].create({'campaign_id': self.env['marketing.campaign'].create({'name': 'Efek'}).id, 'template': key})
        names = [n for a in TEMPLATES[key]['activities'] for n in ([a['program']] if a.get('program') else []) + list(a.get('lists') or [])]
        self.env['loyalty.program'].search([('name', 'in', names)]).active = False
        self.env['mailing.list'].search([('name', 'in', names)]).active = False
        w.invalidate_recordset()
        self.assertTrue(all(n in w.side_effects for n in names), w.side_effects)
