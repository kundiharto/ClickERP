"""Penegak STANDAR ZERO-FRICTION DATA ENTRY (docs/STANDAR_ZERO_FRICTION.md).

MODE LAPORAN untuk modul lama: pelanggaran dicetak ke log (`ZERO-FRICTION LAPORAN …`) dan TIDAK menggagalkan tes.
GAGAL-KERAS hanya untuk yang ditandai di `ZERO_FRICTION_ENFORCED_MODULES` / `ZERO_FRICTION_ENFORCED_MODELS` (modul baru atau model yang
sudah dibereskan — pagar "ratchet": tambahkan, jangan kurangi) dan untuk kebenaran penanda mixin pada SEMUA model yang memakainya.
"""
import json
import logging

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

_logger = logging.getLogger(__name__)

BUDGET = 5
TIERS = {'primary', 'secondary', 'advanced'}

# Modul baru: setiap model kerjanya wajib ≤ BUDGET field wajib saat draf. Jangan dikurangi.
ZERO_FRICTION_ENFORCED_MODULES = {'clickerp_smartfill', 'clickerp_money_control', 'clickerp_pi_pricing', 'clickerp_wa_hub', 'clickerp_ownership', 'clickerp_quotation', 'clickerp_mcp', 'clickerp_performance', 'clickerp_insights', 'clickerp_sale_control',
                                  'clickerp_pi_measure', 'clickerp_pi_capability', 'clickerp_project', 'clickerp_sales_marketing_report', 'clickerp_payroll_policy', 'clickerp_order_confirm', 'clickerp_rental',
                                  'clickerp_hcm', 'clickerp_hcm_time', 'clickerp_hcm_payroll', 'clickerp_hcm_commission', 'clickerp_hcm_growth', 'clickerp_hcm_recruit', 'clickerp_hcm_insight', 'clickerp_customer_calibration', 'clickerp_publish'}
# Model dari modul lama yang sudah patuh dan dikunci agar tidak mundur.
ZERO_FRICTION_ENFORCED_MODELS = {'pi.inquiry', 'pi.inquiry.line', 'pi.content', 'pi.website', 'pi.product.website', 'pi.publication'}


@tagged('post_install', '-at_install', 'clickerp_roles')
class TestZeroFrictionStandard(TransactionCase):

    def setUp(self):
        super().setUp()
        self.audit = self.env['clickerp.smartfill.audit']

    def test_01_report_all_clickerp_modules(self):
        """Laporan: model paling banyak melanggar per modul. Tidak pernah gagal; tujuannya terlihat di log CI."""
        rows = self.audit.module_report()
        self.assertTrue(rows)
        by_module = {}
        for r in rows:
            by_module.setdefault(r['module'], []).append(r)
        lines = []
        for module, items in sorted(by_module.items(), key=lambda kv: -max(i['count'] for i in kv[1] if not i['is_child'] or True)):
            worst = max(items, key=lambda i: i['count'])
            over = [i for i in items if i['over_budget'] and not i['is_child']]
            lines.append(f"{module}: terburuk {worst['model']}={worst['count']}; melanggar (>{BUDGET}, bukan baris): {len(over)}")
        _logger.info('ZERO-FRICTION LAPORAN (mode laporan, tidak menggagalkan tes)\n%s', '\n'.join(lines))
        _logger.info('ZF_AUDIT_JSON%s', json.dumps([{'model': r['model'], 'module': r['module'], 'count': r['count'], 'child': r['is_child'],
                                                   'req': [x['name'] for x in r['required']], 'cond': [x['name'] for x in r['conditional']]}
                                                  for r in rows]))

    def test_02_enforced_modules_and_models_stay_within_budget(self):
        violations = []
        for model in self.audit.user_models():
            rep = self.audit.model_report(model)
            if rep['is_child']:
                continue
            if (rep['module'] in ZERO_FRICTION_ENFORCED_MODULES or model in ZERO_FRICTION_ENFORCED_MODELS) and rep['count'] > BUDGET:
                violations.append(f"{model}: {rep['count']} field wajib saat draf ({', '.join(x['name'] for x in rep['required'])}) — "
                                  f"turunkan ke required_on_stage atau isi otomatis (maks {BUDGET})")
        self.assertEqual(violations, [])
        for model in ZERO_FRICTION_ENFORCED_MODELS:
            self.assertIn(model, self.env, f'{model} ada di ZERO_FRICTION_ENFORCED_MODELS tetapi modelnya tidak ada')

    def test_03_markers_are_valid_on_every_mixin_user(self):
        """Semua model yang memasang mixin: tier sah, field ada, preset hanya field nyata (hard, bukan laporan)."""
        problems = []
        mixin_cls = self.env.registry['clickerp.smartfill.mixin']
        for name, M in self.env.registry.items():
            if name == 'clickerp.smartfill.mixin' or not issubclass(M, mixin_cls):
                continue
            model = self.env[name]
            for fname, tier in (getattr(model, '_zf_ui_tier', {}) or {}).items():
                if fname not in model._fields:
                    problems.append(f'{name}: _zf_ui_tier menyebut field tak dikenal {fname}')
                if tier not in TIERS:
                    problems.append(f'{name}: tier {tier!r} untuk {fname} bukan salah satu dari {sorted(TIERS)}')
            for stage, flds in (getattr(model, '_zf_required_on_stage', {}) or {}).items():
                problems += [f'{name}: _zf_required_on_stage[{stage}] menyebut field tak dikenal {f}' for f in flds if f not in model._fields]
            problems += [f'{name}: _zf_preset_fields menyebut field tak dikenal {f}' for f in (model._zf_preset_fields or []) if f not in model._fields]
            problems += [f'{name}: _zf_derived menyebut field tak dikenal {f}' for f in (model._zf_derived or {}) if f not in model._fields]
        self.assertEqual(problems, [])

    def test_04_paste_zone_widget_targets_registered_profiles(self):
        """Setiap <widget name="clickerp_paste_zone" profile="…"> di view harus menunjuk profil yang terdaftar."""
        from odoo.addons.clickerp_smartfill.models.service import PROFILES  # noqa: PLC0415
        bad = []
        for view in self.env['ir.ui.view'].search([('arch_db', 'like', 'clickerp_paste_zone')]):
            import re  # noqa: PLC0415
            for profile in re.findall(r'clickerp_paste_zone"[^>]*?profile="([^"]+)"', view.arch_db):
                if profile not in PROFILES:
                    bad.append(f'{view.name}: profil {profile} tidak terdaftar')
        self.assertEqual(bad, [])
