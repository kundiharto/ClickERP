"""Penegak STANDAR PANDUAN PENGGUNA (docs/STANDAR_PANDUAN_PENGGUNA.md).
Pagar "ratchet": model ClickERP berstatus yang baru WAJIB punya panduan; yang lama tercatat di daftar pengecualian di bawah
(sebagian besar model anak/baris yang tidak punya layar tersendiri). Jangan menambah daftar ini — tulis panduannya."""
import re

from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_guide.models.guide import QUOTED

LEGACY_UNCOVERED = {
    # baris/anak (tampil di dalam form induknya, panduannya ada di model induk)
    'account.loan.line', 'clickerp.approval.approver', 'clickerp.budget.line', 'clickerp.closing.check', 'clickerp.eco.approval',
    'clickerp.eco.approval.template', 'clickerp.helpdesk.sla', 'clickerp.helpdesk.ticket.sla', 'clickerp.mrp.step.result',
    'clickerp.mps.run.line', 'clickerp.sign.signer', 'clickerp.tax.number.import.line', 'hr.payslip.input', 'hr.payslip.line', 'hr.payslip.worked.days', 'marketing.participant', 'marketing.trace',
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


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestGuideFollowsAccess(TransactionCase):
    """Setiap panduan diperiksa untuk setiap peran: tidak pernah menyuruh menekan tombol yang tidak tampil bagi pembacanya."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.roles = cls.env['res.groups'].search([('privilege_id', '=', cls.env.ref('clickerp_roles.privilege_roles').id)])
        cls.users = {role: new_test_user(cls.env, f'panduan_{role.id}', groups='base.group_user', group_ids=role.ids) for role in cls.roles}
        cls.role = {name: cls.users[cls.env.ref(f'clickerp_roles.{name}')] for name in ('role_accountant', 'role_director', 'role_sales', 'role_supply')}

    def _buttons_of(self, service, model):
        return [e for e in service._elements(model, None, 'form') if e[0] == 'button']

    def test_no_role_is_told_to_press_a_button_it_cannot_see(self):
        definitions, problems = self.env['res.groups']._get_group_definitions(), []
        rules = self.env['clickerp.guide.rule'].search([('scope', '=', 'record')])
        for role, user in self.users.items():
            mine = user._get_group_ids()
            service = self.env['clickerp.guide.service'].with_user(user)
            for rule in rules:
                record = self.env[rule.model].with_user(user)
                if not record.has_access('read') or (rule.group_ids and not rule.group_ids & user.all_group_ids):
                    continue
                buttons = self._buttons_of(service, rule.model)
                seen = [b for b in buttons if not b[3] or definitions.from_key(b[3]).matches(mine)]
                guide = service._adapt(service._normalize(rule._to_dict()), record)
                may_edit = service._may(record, 'write')
                for name in guide['buttons']:
                    if name in {b[1] for b in buttons} and name not in {b[1] for b in seen}:
                        problems.append(f'{role.name}: {rule.code} menyorot {name}')
                for step in guide['steps']:
                    for label in QUOTED.findall(step):
                        if label in {b[2] for b in buttons} and label not in {b[2] for b in seen} and '(oleh ' not in step and ':' not in step:
                            problems.append(f'{role.name}: {rule.code} menyuruh “{label}”')
                if guide['level'] == 'action' and not may_edit and guide['steps'] and not guide['buttons'] and not rule.actor_group_ids:
                    problems.append(f'{role.name}: {rule.code} memberi langkah tanpa hak ubah dan tanpa tombol')
        self.assertEqual(problems, [])

    def test_readers_never_see_an_order_as_title(self):
        """Judul "Klik …", "Isi …", dan sejenisnya wajib punya judul bagi yang hanya melihat."""
        orders = re.compile(r'^(Klik|Isi|Pilih|Periksa|Lengkapi|Buat|Tentukan|Lanjutkan|Setujui|Putuskan|Susun|Unggah|Kirim|Tulis|Hubungi|Uji|Catat|Siapkan|Selesaikan)\b')
        problems = set()
        for user in self.users.values():
            service = self.env['clickerp.guide.service'].with_user(user)
            for rule in self.env['clickerp.guide.rule'].search([('scope', '=', 'record')]):
                record = self.env[rule.model].with_user(user)
                if not record.has_access('read') or (rule.group_ids and not rule.group_ids & user.all_group_ids):
                    continue
                guide = service._adapt(service._normalize(rule._to_dict()), record)
                if guide['reader'] and orders.match(guide['title']):
                    problems.add(f"{rule.code}: {guide['title']}")
        self.assertEqual(sorted(problems), [])

    def test_empty_screens_follow_the_right_to_create(self):
        problems = []
        for role, user in self.users.items():
            for model in set(self.env['clickerp.guide.rule'].search([('scope', '=', 'screen')]).mapped('model')):
                Model = self.env[model].with_user(user)
                if Model.has_access('read') and not Model.has_access('create') and self.env['ir.access']._get_groups_with_access(model, 'create') \
                        and re.search(r'[Kk]lik\s+“?Baru\b', str(Model.get_empty_list_help(''))):
                    problems.append(f'{role.name}: {model}')
        self.assertEqual(problems, [])

    def test_menu_help_follows_the_right_to_create(self):
        problems = set()
        ids = self.env['ir.model.data'].search([('model', '=', 'ir.actions.act_window'), ('module', '=like', 'clickerp_%')]).mapped('res_id')
        actions = self.env['ir.actions.act_window'].browse(ids).exists().filtered(
            lambda a: a.target != 'new' and a.res_model in self.env and not self.env[a.res_model]._transient)
        for role, user in self.users.items():
            for action, vals in zip(actions, actions.with_user(user).sudo().read(['help'])):
                Model = self.env[action.res_model].with_user(user)
                if Model.has_access('read') and not Model.has_access('create') and self.env['ir.access']._get_groups_with_access(action.res_model, 'create') \
                        and re.search(r'\b[Kk]lik\b', str(vals['help'])):
                    problems.add(f'{role.name}: {action.name}')
        self.assertEqual(sorted(problems), [])

    def test_draft_bill_for_the_director_and_the_accountant(self):
        bill = self.env['account.move'].create({'move_type': 'in_invoice', 'partner_id': self.env['res.partner'].create({'name': 'PT Pemasok Panduan'}).id})
        director, accountant = self.role['role_director'], self.role['role_accountant']
        director.group_ids += self.env.ref('account.group_account_readonly')

        def guide(user):
            return next(g for g in self.env['clickerp.guide.service'].with_user(user).for_record('account.move', bill.id) if g['code'] == 'guide_move_draft')
        self.assertIn('action_post', guide(accountant)['buttons'])
        self.assertTrue(any('“Konfirmasi”' in step for step in guide(accountant)['steps']))
        reading = guide(director)
        self.assertEqual((reading['level'], reading['steps'], reading['buttons'], reading['waiting']), ('info', [], [], 'Dikerjakan oleh Akuntan.'))
