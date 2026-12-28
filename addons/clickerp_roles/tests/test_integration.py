import json
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_core import AiConversation
from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider

# model yang wajib punya aturan perusahaan global (temuan audit C-02)
COMPANY_RULE_MODELS = [
    'clickerp.appointment.booking', 'clickerp.appointment.type', 'clickerp.approval.approver', 'clickerp.approval.category',
    'clickerp.budget', 'clickerp.budget.line', 'clickerp.closing', 'clickerp.documents.folder', 'clickerp.followup.line',
    'clickerp.helpdesk.sla', 'clickerp.helpdesk.team', 'clickerp.planning.template', 'clickerp.quality.alert',
    'clickerp.quality.point', 'clickerp.quality.team', 'clickerp.sign.template', 'clickerp.barcode.scan.log',
    'account.batch.payment',
]


def scripted(payload):
    text = payload if isinstance(payload, str) else '```json\n' + json.dumps(payload) + '\n```'
    return ScriptedProvider([{'content': [{'type': 'text', 'text': text}], 'stop_reason': 'end_turn'}])


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestCompanyIsolation(TransactionCase):

    def test_01_every_clickerp_model_with_company_has_company_rule(self):
        """Audit C-02: tidak boleh ada model ClickERP ber-company_id tanpa aturan perusahaan, apa pun awalan namanya."""
        Access = self.env['ir.access'].sudo()
        missing = []
        for name, model in self.env.registry.items():
            # Modul pembuatnya yang menentukan, bukan nama modelnya: `account.asset` dan `hr.payslip.line` juga milik ClickERP.
            if not (model._original_module or '').startswith('clickerp_') or model._transient or model._abstract or 'company_id' not in model._fields:
                continue
            access = Access.search([('model_id', '=', self.env['ir.model']._get_id(name))])
            if all(rule.domain == "[(0, '=', 1)]" for rule in access.filtered('group_id')):
                continue    # tabel sistem yang tidak terbaca siapa pun
            # Hanya baris tanpa grup yang membatasi; domain pada baris bergrup bisa dilonggarkan grup lain.
            if not access.filtered(lambda rule: not rule.group_id and 'r' in rule.operation and 'company_id' in (rule.domain or '')):
                missing.append(name)
        self.assertEqual(sorted(missing), [], 'model ber-company_id tanpa aturan perusahaan: %s' % sorted(missing))
        for name in COMPANY_RULE_MODELS:
            self.assertIn(name, self.env, name)

    def test_02_behavioral_isolation(self):
        company_b = self.env['res.company'].create({'name': 'Perusahaan B'})
        company_a = self.env.company
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pengguna A', 'login': 'iso_a', 'company_id': company_a.id, 'company_ids': [(6, 0, company_a.ids)],
            'group_ids': [(6, 0, [self.env.ref('clickerp_roles.role_service_manager').id, self.env.ref('clickerp_roles.role_production_manager').id])]})
        stage = self.env.ref('clickerp_helpdesk.stage_new')
        Team = self.env['clickerp.helpdesk.team']
        team_a = Team.create({'name': 'Tim A', 'company_id': company_a.id, 'stage_ids': [(6, 0, stage.ids)]})
        team_b = Team.create({'name': 'Tim B', 'company_id': company_b.id, 'stage_ids': [(6, 0, stage.ids)]})
        tpl = self.env['clickerp.planning.template']
        t_a = tpl.create({'start_time': 8, 'duration': 8, 'company_id': company_a.id})
        t_b = tpl.create({'start_time': 9, 'duration': 8, 'company_id': company_b.id})
        point = self.env['clickerp.quality.team']
        q_a = point.create({'name': 'Mutu A', 'company_id': company_a.id})
        q_b = point.create({'name': 'Mutu B', 'company_id': company_b.id})
        self.env.flush_all()
        seen = lambda model, ids: set(self.env[model].with_user(user).search([('id', 'in', ids)]).ids)
        self.assertEqual(seen('clickerp.helpdesk.team', (team_a | team_b).ids), set(team_a.ids))
        self.assertEqual(seen('clickerp.planning.template', (t_a | t_b).ids), set(t_a.ids))
        self.assertEqual(seen('clickerp.quality.team', (q_a | q_b).ids), set(q_a.ids))


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestAiAudit(TransactionCase):
    """Audit I-02: pemanggilan AI dari modul lain harus tercatat di log audit AI dan lewat layanan terpusat."""

    def _purposes(self):
        return set(self.env['clickerp.ai.log'].sudo().search([('kind', '=', 'llm_call')]).mapped('tool'))

    def test_01_documents_and_spreadsheet_calls_are_logged(self):
        inbox = self.env.ref('clickerp_documents.folder_inbox')
        doc = self.env['clickerp.documents.document'].create({'name': 'a.txt', 'folder_id': inbox.id})
        with patch.object(AiConversation, '_get_provider', return_value=scripted({'items': []})):
            inbox.action_ai_sort()
        sheet_id = self.env['clickerp.documents.document'].sheet_create('Lembar', inbox.id, 'blank')
        sheet = self.env['clickerp.documents.document'].browse(sheet_id)
        with patch.object(AiConversation, '_get_provider', return_value=scripted({'formula': '=SUM(A1:A2)', 'explanation': 'ok'})):
            sheet.sheet_ai_formula('jumlah')
        purposes = self._purposes()
        self.assertIn('documents.ai_sort', purposes)
        self.assertIn('spreadsheet.ai', purposes)
        self.assertTrue(doc)

    def test_02_marketing_call_is_logged_and_pii_redacted(self):
        campaign = self.env['marketing.campaign'].create({'name': 'Uji AI', 'model_id': self.env['ir.model']._get('res.partner').id})
        wiz = self.env['marketing.campaign.ai.wizard'].create({'campaign_id': campaign.id, 'prompt': 'kampanye untuk budi@example.com'})
        provider = scripted({'name': 'x', 'activities': []})
        with patch.object(AiConversation, '_get_provider', return_value=provider):
            try:
                wiz.action_generate()
            except Exception:
                pass  # isi rancangan tidak dipermasalahkan; yang diuji: panggilan tercatat dan data pribadi disamarkan
        self.assertIn('marketing.ai_campaign', self._purposes())
        self.assertEqual(provider.calls[0]['messages'][0]['content'][0]['text'], 'kampanye untuk [EMAIL]')

    def test_03_no_module_calls_provider_directly(self):
        """Pagar pengaman: hanya clickerp_ai (dan Studio) yang boleh memanggil `_get_provider` langsung."""
        import os
        import re
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        offenders = []
        for module in os.listdir(base):
            if module in ('clickerp_ai', 'clickerp_studio', 'clickerp_roles') or not module.startswith('clickerp_'):
                continue
            for root, _dirs, files in os.walk(os.path.join(base, module)):
                if os.sep + 'tests' in root:
                    continue
                for f in files:
                    if f.endswith('.py') and re.search(r'_get_provider\(', open(os.path.join(root, f)).read()):
                        offenders.append(os.path.join(module, f))
        self.assertEqual(offenders, [])


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestBrandedEmails(TransactionCase):
    """Audit C-04: email modul tidak ditulis di kode; memakai mail.template dengan layout bermerek."""

    TEMPLATES = ['clickerp_sign.mail_template_signer_request', 'clickerp_sign.mail_template_otp', 'clickerp_sign.mail_template_completed',
                 'clickerp_helpdesk.mail_template_rating_request', 'clickerp_appointment.mail_template_booking',
                 'clickerp_planning.mail_template_schedule']

    def test_01_templates_exist_and_are_editable(self):
        for xmlid in self.TEMPLATES:
            tpl = self.env.ref(xmlid)
            self.assertTrue(tpl.body_html and tpl.subject and tpl.model_id, xmlid)

    def test_02_rendered_mail_is_branded(self):
        team = self.env.ref('clickerp_helpdesk.team_support')
        partner = self.env['res.partner'].create({'name': 'Pelanggan Merek', 'email': 'merek@example.com'})
        ticket = self.env['clickerp.helpdesk.ticket'].create({'name': 'Uji email', 'team_id': team.id, 'partner_id': partner.id})
        ticket._send_rating_request()
        mail = self.env['mail.mail'].sudo().search([('email_to', '=', 'merek@example.com')], order='id desc', limit=1)
        self.assertIn('ClickERP', mail.body_html, mail.body_html[-1500:])
        self.assertNotIn('odoo.com', mail.body_html.lower().replace('/web/', ''))
        # penyunting dapat mengubah isi templat dan perubahan dipakai
        self.env.ref('clickerp_helpdesk.mail_template_rating_request').body_html = '<p>KUSTOM <t t-out="object.code"/></p>'
        ticket._send_rating_request()
        mail = self.env['mail.mail'].sudo().search([('email_to', '=', 'merek@example.com')], order='id desc', limit=1)
        self.assertIn('KUSTOM ' + ticket.code, mail.body_html)

    def test_03_no_hardcoded_mail_in_modules(self):
        import os
        import re
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        allowed = {'clickerp_marketing_automation'}   # isi email kupon = konten buatan pengguna kampanye
        offenders = []
        for module in os.listdir(base):
            if not module.startswith('clickerp_') or module in allowed or module == 'clickerp_roles':
                continue
            for root, _dirs, files in os.walk(os.path.join(base, module)):
                if os.sep + 'tests' in root:
                    continue
                for f in files:
                    if f.endswith('.py') and re.search(r"mail\.mail'\]\.(sudo\(\)\.)?create", open(os.path.join(root, f)).read()):
                        offenders.append(os.path.join(module, f))
        self.assertEqual(offenders, [])
