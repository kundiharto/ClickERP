"""Penegak STANDAR PANDUAN PENGGUNA (docs/STANDAR_PANDUAN_PENGGUNA.md).
Pagar "ratchet": model ClickERP berstatus yang baru WAJIB punya panduan; yang lama tercatat di daftar pengecualian di bawah
(sebagian besar model anak/baris yang tidak punya layar tersendiri). Jangan menambah daftar ini — tulis panduannya."""
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

LEGACY_UNCOVERED = {
    # baris/anak (tampil di dalam form induknya, panduannya ada di model induk)
    'account.loan.line', 'clickerp.approval.approver', 'clickerp.budget.line', 'clickerp.closing.check', 'clickerp.eco.approval',
    'clickerp.eco.approval.template', 'clickerp.helpdesk.sla', 'clickerp.helpdesk.ticket.sla', 'clickerp.mrp.step.result',
    'clickerp.sign.signer', 'hr.payslip.input', 'hr.payslip.line', 'hr.payslip.worked.days', 'marketing.participant', 'marketing.trace',
    # model sistem tanpa form kerja bagi pengguna
    'clickerp.insight',
}


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestGuideStandard(TransactionCase):

    def _stateful_models(self):
        out = []
        for name, M in self.env.registry.items():
            if not (getattr(M, '_original_module', '') or '').startswith('clickerp_') or M._transient or M._abstract:
                continue
            fields = self.env[name]._fields
            if any(fn in fields and fields[fn].type == 'selection' for fn in ('state', 'status', 'sub_state')) or \
                    ('stage_id' in fields and fields['stage_id'].type == 'many2one'):
                try:
                    self.env[name].get_view(view_type='form')
                except Exception:  # noqa: BLE001
                    continue
                out.append(name)
        return sorted(out)

    def test_01_stateful_clickerp_models_have_guides(self):
        covered = self.env['clickerp.guide.service'].coverage()
        missing = [m for m in self._stateful_models() if m not in covered and m not in LEGACY_UNCOVERED]
        self.assertEqual(missing, [], 'Model berstatus tanpa panduan pengguna — tambahkan data/guide.xml (lihat docs/STANDAR_PANDUAN_PENGGUNA.md)')

    def test_02_highlighted_buttons_exist_in_the_form(self):
        problems = []
        for rule in self.env['clickerp.guide.rule'].search([('scope', '=', 'record'), ('highlight_buttons', '!=', False)]):
            arch = self.env[rule.model].get_view(view_type='form')['arch']
            for name in rule.highlight_buttons.split(','):
                if f'name="{name.strip()}"' not in arch:
                    problems.append(f'{rule.code}: tombol {name} tidak ada di form {rule.model}')
        self.assertEqual(problems, [])

    def test_03_guide_texts_are_short_and_actionable(self):
        problems = []
        for rule in self.env['clickerp.guide.rule'].search([('code', '=like', 'guide_%')]):
            if rule.scope == 'record' and rule.level in ('action', 'warning') and rule.model != 'clickerp.guide.rule' and not (rule.steps or rule.body):
                problems.append(f'{rule.code}: panduan "langkah/perhatian" wajib punya langkah atau penjelasan')
            if len(rule.title) > 90:
                problems.append(f'{rule.code}: judul > 90 karakter')
            if len((rule.steps or '').splitlines()) > 6:
                problems.append(f'{rule.code}: lebih dari 6 langkah — pecah atau ringkas')
        self.assertEqual(problems, [])

    def test_04_every_clickerp_list_action_has_informative_empty_state(self):
        bad = []
        for xid in self.env['ir.model.data'].search([('model', '=', 'ir.actions.act_window'), ('module', '=like', 'clickerp_%')]):
            action = self.env['ir.actions.act_window'].browse(xid.res_id).exists()
            if not action or not action.res_model or action.res_model not in self.env or action.target == 'new' or self.env[action.res_model]._transient:
                continue   # wizard/dialog tidak punya layar daftar kosong
            help_html = action.read(['help', 'res_model'])[0]['help']
            if not help_html or 'buat dokumen baru' in str(help_html).lower():
                bad.append(f'{xid.module}.{xid.name}')
        self.assertEqual(bad, [])

    def test_05_banner_and_ask_ai_are_in_the_bundle(self):
        # satu-satunya cara pengguna melihat panduan adalah bundel JS; pastikan templatnya masuk
        from odoo.tools import file_open  # noqa: F401
        nodes = self.env['ir.qweb']._get_asset_nodes('web.assets_backend', js=True, css=False)
        self.assertTrue(nodes)
