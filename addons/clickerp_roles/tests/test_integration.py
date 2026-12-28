import base64
import json
import re
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_ai.models.ai_core import AiConversation
from odoo.addons.clickerp_ai.models.ai_provider import ScriptedProvider

from .test_wave2 import make_pdf

# model yang wajib punya aturan perusahaan global (temuan audit C-02)
COMPANY_RULE_MODELS = [
    'clickerp.appointment.booking', 'clickerp.appointment.type', 'clickerp.approval.approver', 'clickerp.approval.category',
    'clickerp.budget', 'clickerp.budget.line', 'clickerp.closing', 'clickerp.documents.folder', 'clickerp.followup.line',
    'clickerp.helpdesk.sla', 'clickerp.helpdesk.team', 'clickerp.planning.template', 'clickerp.quality.alert',
    'clickerp.quality.point', 'clickerp.quality.team', 'clickerp.sign.template', 'clickerp.barcode.scan.log',
    'account.batch.payment',
]

# Induk yang bukan pemilik baris: satu pengguna atau kontak bisa dipakai banyak perusahaan, jadi tidak menentukan perusahaan barisnya.
PEOPLE_MODELS = ('res.users', 'res.partner')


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

    def test_03_lines_without_company_follow_their_parent(self):
        """Baris tanpa company_id tetap bisa dicari langsung (API, ekspor), jadi pembatasnya harus lewat perusahaan induknya."""
        rules = self.env['ir.access'].sudo().search([]).grouped(lambda rule: rule.model_id.model)
        restrictions = {name: [rule.domain or '' for rule in access if not rule.group_id and 'r' in rule.operation] for name, access in rules.items()}
        by_company = {name for name, domains in restrictions.items() if any('company_id' in domain for domain in domains)}
        missing = {}
        found = True
        while found:    # berulang, karena baris dari baris (nilai per penanda tangan) baru ketahuan setelah induknya
            found = {}
            for name, model in self.env.registry.items():
                if name in by_company or not (model._original_module or '').startswith('clickerp_') or model._transient or model._abstract or 'company_id' in model._fields:
                    continue
                if all(rule.domain == "[(0, '=', 1)]" for rule in rules.get(name, []) if rule.group_id):
                    continue    # tabel sistem yang tidak terbaca siapa pun
                parents = sorted(field.name for field in self.env[name]._fields.values()
                                 if field.type == 'many2one' and field.store and (field.required or field.ondelete == 'cascade')
                                 and field.comodel_name in by_company and field.comodel_name not in PEOPLE_MODELS)
                if parents:
                    found[name] = parents
            missing.update(found)
            by_company |= set(found)
        self.assertEqual(missing, {}, 'baris tanpa pembatas perusahaan, beserta induknya: %s' % missing)
        # Pembatas baris harus berlaku untuk semua operasi: membaca, menambah, mengubah, dan menghapus.
        partial = [rule.model_id.model for access in rules.values() for rule in access
                   if not rule.group_id and re.search(r"'\w+_id\.[\w.]*company_id'", rule.domain or '') and rule.operation != 'crud'
                   and (self.env.registry[rule.model_id.model]._original_module or '').startswith('clickerp_')]
        self.assertEqual(partial, [], 'pembatas lewat induk yang tidak mencakup semua operasi')

    def _sensitive_lines(self, company):
        """Satu baris dari tiap model paling peka, milik `company`."""
        env = self.env(context=dict(self.env.context, allowed_company_ids=company.ids))
        name = company.name
        partner = env['res.partner'].create({'name': 'Kontak %s' % name, 'email': 'kontak@example.com'})
        employee = env['hr.employee'].create({'name': 'Karyawan %s' % name, 'company_id': company.id})
        journal = env['account.journal'].create({'name': 'Penjualan %s' % name, 'code': 'ISO', 'type': 'sale', 'company_id': company.id})
        invoice = env['account.move'].create({'move_type': 'out_invoice', 'journal_id': journal.id, 'partner_id': partner.id})
        split = env['hcm.commission.split'].create({'invoice_id': invoice.id, 'line_ids': [(0, 0, {'employee_id': employee.id, 'percent': 100})]})
        skill_type = env['hr.skill.type'].create({
            'name': 'Keahlian %s' % name, 'skill_ids': [(0, 0, {'name': 'Mengelas'})], 'skill_level_ids': [(0, 0, {'name': 'Mahir', 'level_progress': 100, 'default_level': True})]})
        appraisal = env['hr.appraisal'].create({'employee_id': employee.id, 'date_close': '2031-01-31'})
        attendance = env['hcm.attendance.import'].create({'company_id': company.id, 'file': base64.b64encode(b'NIK,Waktu\nK1,2031-01-01 08:00\n').decode()})
        policy = env['hr.payroll.policy'].create({
            'name': 'Kebijakan %s' % name, 'company_id': company.id, 'date_from': '2031-01-01',
            'allowance_ids': [(0, 0, {'name': 'Uang Makan', 'amount': 25000, 'rate_ids': [(0, 0, {'employee_id': employee.id, 'amount': 40000})]})]})
        document = env['clickerp.documents.document'].create({
            'name': 'rahasia.txt', 'company_id': company.id, 'folder_id': env['clickerp.documents.folder'].create({'name': 'Map %s' % name, 'company_id': company.id}).id})
        role = env['clickerp.sign.role'].create({'name': 'Pihak %s' % name})
        request = env['clickerp.sign.request'].create({
            'name': 'Kontrak %s' % name, 'company_id': company.id,
            'template_id': env['clickerp.sign.template'].create({'name': 'Templat %s' % name, 'datas': make_pdf(), 'company_id': company.id}).id})
        approval = env['clickerp.approval.request'].create({
            'company_id': company.id, 'request_owner_id': env.user.id,
            'category_id': env['clickerp.approval.category'].create({'name': 'Jenis %s' % name, 'company_id': company.id}).id})
        company.clickerp_month_closing = True
        closing = env['clickerp.closing'].create({'company_id': company.id, 'kind': 'month', 'date_from': '2031-01-01', 'date_to': '2031-01-31'})
        campaign = env['marketing.campaign'].create({'name': 'Kampanye %s' % name, 'company_id': company.id, 'model_id': env['ir.model']._get_id('res.partner')})
        activity = env['marketing.activity'].create({'name': 'Email %s' % name, 'campaign_id': campaign.id})
        participant = env['marketing.participant'].create({'campaign_id': campaign.id, 'res_id': partner.id})
        signer = env['clickerp.sign.signer'].create({'request_id': request.id, 'role_id': role.id, 'partner_id': partner.id})
        return {
            'hcm.commission.split.line': split.line_ids,
            'hr.appraisal.skill': env['hr.appraisal.skill'].create({'appraisal_id': appraisal.id, 'skill_id': skill_type.skill_ids.id}),
            'hcm.attendance.import.line': env['hcm.attendance.import.line'].create({'import_id': attendance.id, 'employee_id': employee.id}),
            'hr.payroll.policy.allowance.rate': policy.allowance_ids.rate_ids,
            'clickerp.documents.permission': env['clickerp.documents.permission'].create([
                {'document_id': document.id, 'partner_id': partner.id}, {'folder_id': document.folder_id.id, 'partner_id': partner.id}]),
            'clickerp.documents.version': env['clickerp.documents.version'].create({'document_id': document.id}),
            'clickerp.spreadsheet.revision': env['clickerp.spreadsheet.revision'].create({'document_id': document.id, 'revision_id': 'r1', 'message': '{}'}),
            'clickerp.sign.signer': signer,
            'clickerp.sign.log': request._log('created', signer),
            'clickerp.approval.product.line': env['clickerp.approval.product.line'].create({'request_id': approval.id, 'description': 'Laptop'}),
            'clickerp.closing.check': env['clickerp.closing.check'].create({'closing_id': closing.id, 'name': 'Rekonsiliasi bank', 'state': 'ok'}),
            'marketing.activity': activity,
            'marketing.trace': env['marketing.trace'].create({'activity_id': activity.id, 'participant_id': participant.id, 'schedule_date': '2031-01-31 08:00:00'}),
        }

    def _reader(self, model_names):
        """Pengguna satu perusahaan yang memegang semua grup pembaca model ini, supaya hanya pembatas perusahaan yang bisa menahannya."""
        access = self.env['ir.access'].sudo().search([('model_id.model', 'in', list(model_names)), ('group_id', '!=', False)])
        company = self.env.company
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Pembaca', 'login': 'iso_pembaca', 'company_id': company.id, 'company_ids': [(6, 0, company.ids)], 'group_ids': [(6, 0, access.group_id.ids)]})

    def test_04_sensitive_lines_of_another_company_are_hidden(self):
        ours = self._sensitive_lines(self.env.company)
        theirs = self._sensitive_lines(self.env['res.company'].create({'name': 'Perusahaan B'}))
        user = self._reader(ours)
        self.env.flush_all()
        self.env.invalidate_all()
        for name, mine in ours.items():
            with self.subTest(model=name):
                Model = self.env[name].with_user(user)
                self.assertEqual(Model.search([('id', 'in', (mine | theirs[name]).ids)]), mine.with_user(user))
                for line_id in theirs[name].ids:
                    with self.assertRaises(AccessError):
                        Model.browse(line_id).read(['create_date'])

    def test_05_lines_of_shared_parents_stay_visible(self):
        """Induk tanpa perusahaan berarti dipakai bersama, jadi barisnya tetap terbaca."""
        folder = self.env['clickerp.documents.folder'].create({'name': 'Map Bersama', 'company_id': False})
        document = self.env['clickerp.documents.document'].create({'name': 'bersama.txt', 'folder_id': folder.id, 'company_id': False})
        campaign = self.env['marketing.campaign'].create({'name': 'Kampanye Bersama', 'company_id': False, 'model_id': self.env['ir.model']._get_id('res.partner')})
        shared = [
            self.env['clickerp.documents.version'].create({'document_id': document.id}),
            self.env['clickerp.documents.permission'].create({'document_id': document.id, 'partner_id': self.env.user.partner_id.id}),
            self.env['clickerp.spreadsheet.revision'].create({'document_id': document.id, 'revision_id': 'r1', 'message': '{}'}),
            self.env['marketing.activity'].create({'name': 'Email Bersama', 'campaign_id': campaign.id}),
        ]
        self.assertFalse(document.company_id or campaign.company_id)
        user = self._reader([line._name for line in shared])
        self.env.flush_all()
        for line in shared:
            with self.subTest(model=line._name):
                self.assertEqual(self.env[line._name].with_user(user).search([('id', '=', line.id)]), line)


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
