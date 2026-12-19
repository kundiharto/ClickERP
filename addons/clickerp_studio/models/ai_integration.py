"""Menyambungkan Studio ke AI inti: alat baru, jenis usulan 'automation', dan petunjuk sistem."""
from odoo import fields, models

from odoo.addons.clickerp_ai.models.ai_tools import ToolError, _dump, _propose, register_tool

from .automation_engine import clean_automation, describe, preview
from .report_engine import clean_report, run_report

STUDIO_PROMPT = """
Studio (laporan & otomasi):
- Laporan: coba dulu dengan preview_report, lalu simpan dengan create_report agar muncul di menu Studio ▸ Laporan.
  Definisi: {name, model, domain, groupby (maks 2, mis. "date_order:month" atau "partner_id"), measures [{field, op: sum|avg|min|max|count_distinct}],
  fields + order (untuk laporan daftar tanpa groupby), chart: "table"|"bar", sort: auto|group|value_desc|value_asc, limit}.
- Otomasi: propose_automation (selalu butuh persetujuan pengguna). Berjalan terjadwal DENGAN HAK PEMILIK. Definisi:
  {name, model, domain, schedule: 15min|hourly|daily, mode: once_per_record (disarankan)|each_run,
  actions: [{type: notify|create_activity|post_message|set_values, ...}]}. Placeholder pesan: {display_name}, {id}, atau nama kolom.
  Jelaskan efek otomasi dan sebutkan jumlah rekaman yang cocok saat ini (hasil alat). Utamakan aksi yang tidak mengubah data (notify/create_activity).
"""


def _ensure_installed(env):
    if 'clickerp.studio.report' not in env:
        raise ToolError('Modul Studio belum terpasang pada database ini.')


def _fmt_table(result, limit=15):
    head = [c['label'] for c in result['columns']]
    rows = result['rows'][:limit]
    return {'kolom': head, 'baris': rows, 'total_baris': result['total_rows'], 'terpotong': result['truncated'] or len(result['rows']) > limit}


def tool_preview_report(env, args, ctx):
    _ensure_installed(env)
    clean = clean_report(env, args.get('definition'))
    return _dump(_fmt_table(run_report(env, clean)))


def tool_create_report(env, args, ctx):
    _ensure_installed(env)
    rep = env['clickerp.studio.report'].create_from_definition(args.get('definition'))
    return _dump({'pesan': f"Laporan '{rep.name}' (#{rep.id}) tersimpan. Pengguna dapat membukanya di menu Studio ▸ Laporan.",
                  'pratinjau': _fmt_table(rep.run(), 8)})


def tool_list_studio(env, args, ctx):
    _ensure_installed(env)
    return _dump({
        'laporan': [{'id': r.id, 'nama': r.name, 'model': r.model_name} for r in env['clickerp.studio.report'].search([('user_id', '=', env.uid)])],
        'otomasi': [{'id': a.id, 'nama': a.name, 'status': a.state, 'ringkasan': a.summary} for a in
                    env['clickerp.studio.automation'].search([('user_id', '=', env.uid)])],
    })


def tool_propose_automation(env, args, ctx):
    _ensure_installed(env)
    clean = clean_automation(env, args.get('definition'))
    matches = preview(env, clean)
    summary = describe(clean, matches['count'])
    msg = _propose(env, ctx, 'automation', clean['model'], summary, values=clean)
    return msg + f" Cocok saat ini: {matches['count']} rekaman, contoh: {matches['sample']}."


_DEF = {'type': 'object', 'description': 'Definisi deklaratif (lihat petunjuk Studio).'}
register_tool('preview_report', tool_preview_report, 'Coba definisi laporan tanpa menyimpan; mengembalikan tabel hasil.',
              {'type': 'object', 'properties': {'definition': _DEF}, 'required': ['definition']})
register_tool('create_report', tool_create_report,
              'Simpan laporan (hanya baca, milik pengguna) ke Studio ▸ Laporan. Langsung tersimpan karena tidak mengubah data bisnis.',
              {'type': 'object', 'properties': {'definition': _DEF}, 'required': ['definition']}, log_kind='studio_report')
register_tool('list_studio_items', tool_list_studio, 'Daftar laporan dan otomasi milik pengguna.',
              {'type': 'object', 'properties': {}})
register_tool('propose_automation', tool_propose_automation,
              'USULKAN otomasi terjadwal. Tidak aktif sebelum pengguna menyetujui; berjalan dengan hak pengguna.',
              {'type': 'object', 'properties': {'definition': _DEF, 'reason': {'type': 'string'}}, 'required': ['definition', 'reason']},
              proposes=True)


class AiAction(models.Model):
    _inherit = 'clickerp.ai.action'

    kind = fields.Selection(selection_add=[('automation', 'Otomasi')], ondelete={'automation': 'cascade'})

    def _execute(self):
        if self.kind == 'automation':
            auto = self.env['clickerp.studio.automation']._create_active(self.values or {})
            return f'Otomasi “{auto.name}” aktif (id {auto.id}). Kelola di Studio ▸ Otomasi.'
        return super()._execute()


class AiConversation(models.Model):
    _inherit = 'clickerp.ai.conversation'

    def _system_prompt(self):
        return super()._system_prompt() + STUDIO_PROMPT


class AiLog(models.Model):
    _inherit = 'clickerp.ai.log'

    kind = fields.Selection(selection_add=[('studio_report', 'Laporan dibuat'), ('automation_run', 'Otomasi berjalan')],
                            ondelete={'studio_report': 'cascade', 'automation_run': 'cascade'})
