"""Audit "friction budget": berapa field WAJIB yang harus diketik pengguna saat membuat draf (batas: 5).

Yang dihitung (satu field dihitung sekali):
  • `required=True` di Python, tanpa nilai bawaan (default_get kosong), bukan field turunan/hanya-baca, bukan tautan induk baris;
  • `required="1"` (konstan) pada field di form model itu, tanpa nilai bawaan.
Yang TIDAK dihitung tetapi dilaporkan: `required="<ekspresi>"` bersyarat (kemungkinan wajib pada keadaan tertentu) dan kewajiban yang
hanya ada di `@api.constrains` / kode `create` (tidak terlihat oleh alat ini — keterbatasan yang dicatat di dokumen standar).
"""
from lxml import etree

from odoo import api, models

BUDGET = 5
CONSTANT_TRUE = {'1', 'true', 'True'}
MAGIC = {'create_uid', 'create_date', 'write_uid', 'write_date', 'id', 'display_name', '__last_update'}


class SmartFillAudit(models.AbstractModel):
    _name = 'clickerp.smartfill.audit'
    _description = 'Audit Anggaran Gesekan Isian (Zero-Friction)'

    @api.model
    def model_report(self, model_name):
        """{model, label, module, required: [{name, label, via}], conditional: [{name, label, expr}], count, over_budget, is_child}"""
        Model = self.env[model_name]
        fields_ = Model._fields
        defaults = Model.default_get([n for n, f in fields_.items() if f.required])
        required, conditional, seen = [], [], set()
        parent_links = set()
        for name, f in fields_.items():
            if name in MAGIC or not f.store:
                continue
            if f.type == 'many2one' and getattr(f, 'ondelete', None) == 'cascade' and f.required:
                parent_links.add(name)
        for name, f in fields_.items():
            if name in MAGIC or name in parent_links or not f.store or f.compute and not f.inverse:
                continue
            if f.required and not f.readonly and not defaults.get(name) and name not in seen:
                required.append({'name': name, 'label': f.string, 'via': 'python'})
                seen.add(name)
        view_required, view_cond = self._view_required(Model)
        all_defaults = None
        for name in view_required:
            if name in seen or name in MAGIC or name not in fields_ or name in parent_links:
                continue
            if all_defaults is None:
                all_defaults = Model.default_get([n for n in view_required if n in fields_])
            if all_defaults.get(name):
                continue
            required.append({'name': name, 'label': fields_[name].string, 'via': 'form'})
            seen.add(name)
        declared = getattr(Model, '_zf_draft_required', None) or []
        if isinstance(declared, dict):   # beberapa jalur (mis. asal Pelanggan vs Internal): yang terberat yang dihitung
            declared = max(declared.values(), key=len, default=[])
        for name in declared:
            if name in fields_ and name not in seen:
                required.append({'name': name, 'label': fields_[name].string, 'via': 'code'})
                seen.add(name)
        for name, expr in view_cond.items():
            if name in fields_ and name not in seen:
                conditional.append({'name': name, 'label': fields_[name].string, 'expr': expr})
        return {'model': model_name, 'label': Model._description or model_name, 'module': (getattr(self.env.registry[model_name], '_original_module', '') or ''),
                'required': required, 'conditional': conditional, 'count': len(required), 'over_budget': len(required) > BUDGET,
                'is_child': bool(parent_links)}

    @api.model
    def _view_required(self, Model):
        try:
            arch = Model.get_view(view_type='form')['arch']
        except Exception:  # noqa: BLE001 — model tanpa form
            return [], {}
        const, cond = [], {}
        root = etree.fromstring(arch)
        for node in root.iter('field'):
            attr = node.get('required')
            name = node.get('name')
            if not attr or not name:
                continue
            if attr in CONSTANT_TRUE:
                const.append(name)
            elif attr not in ('0', 'false', 'False'):
                cond[name] = attr
        return const, cond

    @api.model
    def user_models(self, module_prefix='clickerp_'):
        """Model kerja pengguna di modul berawalan `module_prefix`: tersimpan, bukan wizard/abstrak, punya form."""
        out = []
        for name, M in self.env.registry.items():
            origin = getattr(M, '_original_module', '') or ''
            if not origin.startswith(module_prefix) or M._transient or M._abstract or not M._auto:
                continue
            try:
                self.env[name].get_view(view_type='form')
            except Exception:  # noqa: BLE001
                continue
            out.append(name)
        return sorted(out)

    @api.model
    def module_report(self, module_prefix='clickerp_', exclude_children=True):
        """Laporan per modul: daftar model terurut dari yang paling banyak melanggar. Untuk dokumen & tes penegak."""
        rows = []
        for name in self.user_models(module_prefix):
            rep = self.model_report(name)
            if exclude_children and rep['is_child']:
                rep['count_note'] = 'baris/anak'
            rows.append(rep)
        rows.sort(key=lambda r: (-r['count'], r['model']))
        return rows
