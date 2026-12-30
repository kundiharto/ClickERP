"""Menyambungkan Studio ke AI inti: alat baru, jenis usulan 'automation', dan petunjuk sistem.

Semua alat yang mengubah data Studio hanya mengusulkan; perubahan berjalan lewat `clickerp.ai.action` setelah pengguna menyetujui."""
from markupsafe import Markup

from odoo import fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_ai.models.ai_tools import (
    METHOD_LABELS, METHOD_WHITELIST, ToolError, _dump, _propose, register_tool)

from .automation_engine import clean_automation, describe, preview
from .customize import FIELD_TYPES, clean_custom_field, describe_custom_field
from .report_engine import clean_report, describe_report, run_report

REPORT, AUTOMATION = 'clickerp.studio.report', 'clickerp.studio.automation'
METHOD_WHITELIST.setdefault(AUTOMATION, set()).add('action_pause')
METHOD_LABELS['action_pause'] = 'Jeda otomasi'

STUDIO_PROMPT = """
Studio (laporan & otomasi):
- Laporan: coba dulu dengan preview_report, lalu usulkan penyimpanannya dengan create_report (butuh persetujuan). Setelah disetujui, laporan muncul di menu Studio ▸ Laporan.
  Definisi: {name, model, domain, groupby (maks 2, mis. "date_order:month" atau "partner_id"), measures [{field, op: sum|avg|min|max|count_distinct}],
  fields + order (untuk laporan daftar tanpa groupby), chart: "table"|"bar", sort: auto|group|value_desc|value_asc, limit}.
- Otomasi: propose_automation (selalu butuh persetujuan pengguna). Berjalan terjadwal DENGAN HAK PEMILIK. Definisi:
  {name, model, domain, schedule: 15min|hourly|daily, mode: once_per_record (disarankan)|each_run,
  actions: [{type: notify|create_activity|post_message|set_values, ...}]}. Placeholder pesan: {display_name}, {id}, atau nama kolom.
  Jelaskan efek otomasi dan sebutkan jumlah rekaman yang cocok saat ini (hasil alat). Utamakan aksi yang tidak mengubah data (notify/create_activity).
- Mengubah yang sudah ada: list_studio_items → update_report, propose_automation_update, atau pause_automation. Semuanya butuh persetujuan.
- Grafik laporan: chart "bar", "line" (tren waktu; groupby tanggal), "pie" (komposisi, maks 8 irisan), atau "table".
- Kolom kustom: propose_custom_field {model, label, type, options?} — hanya administrator, butuh persetujuan, bersifat struktural; sarankan hanya bila perlu.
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


def _reason(args):
    return f": {args['reason']}" if args.get('reason') else ''


def tool_create_report(env, args, ctx):
    _ensure_installed(env)
    clean = clean_report(env, args.get('definition'))
    sample = _fmt_table(run_report(env, clean), 8)  # dijalankan dulu: definisi yang gagal tidak menjadi usulan
    env[REPORT].check_access('create')
    msg = _propose(env, ctx, 'create', REPORT, f"Simpan laporan “{clean['name']}”" + _reason(args),
                   values={'name': clean['name'], 'definition': clean})
    return f'{msg} Pratinjau: {_dump(sample)}'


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


def _own(env, model, rec_id):
    rec = env[model].search([('id', '=', int(rec_id or 0)), ('user_id', '=', env.uid)])
    if not rec:
        raise ToolError('Item tidak ditemukan atau bukan milik Anda. Gunakan list_studio_items.')
    return rec


def tool_update_report(env, args, ctx):
    _ensure_installed(env)
    rep = _own(env, 'clickerp.studio.report', args.get('id'))
    clean = clean_report(env, args.get('definition'))
    sample = _fmt_table(run_report(env, clean), 8)
    rep.check_access('write')
    msg = _propose(env, ctx, 'write', REPORT, f"Ubah laporan “{rep.name}” (#{rep.id})" + _reason(args),
                   res_ids=rep.ids, values={'name': clean['name'], 'definition': clean})
    return f'{msg} Pratinjau: {_dump(sample)}'


def tool_pause_automation(env, args, ctx):
    _ensure_installed(env)
    auto = _own(env, 'clickerp.studio.automation', args.get('id'))
    if auto.state == 'paused':
        raise ToolError(f'Otomasi #{auto.id} ({auto.name}) sudah dijeda.')
    return _propose(env, ctx, 'method', AUTOMATION, f"Jeda otomasi “{auto.name}” (#{auto.id})" + _reason(args),
                    res_ids=auto.ids, method='action_pause')


def tool_propose_automation_update(env, args, ctx):
    _ensure_installed(env)
    auto = _own(env, 'clickerp.studio.automation', args.get('id'))
    clean = clean_automation(env, args.get('definition'))
    matches = preview(env, clean)
    summary = f"Ubah otomasi #{auto.id}. Menjadi: " + describe(clean, matches['count'])
    msg = _propose(env, ctx, 'automation_update', clean['model'], summary, values=clean, res_ids=[auto.id])
    return msg + f" Cocok saat ini: {matches['count']} rekaman."


def tool_propose_custom_field(env, args, ctx):
    _ensure_installed(env)
    clean = clean_custom_field(env, args.get('definition'))
    msg = _propose(env, ctx, 'custom_field', clean['model'], describe_custom_field(clean), values=clean)
    return msg + ' Perubahan struktur ini permanen kecuali dihapus manual oleh administrator.'


_DEF = {'type': 'object', 'description': 'Definisi deklaratif (lihat petunjuk Studio).'}
register_tool('preview_report', tool_preview_report, 'Coba definisi laporan tanpa menyimpan; mengembalikan tabel hasil.',
              {'type': 'object', 'properties': {'definition': _DEF}, 'required': ['definition']})
register_tool('create_report', tool_create_report,
              'USULKAN menyimpan laporan milik pengguna ke Studio ▸ Laporan. Belum tersimpan sebelum pengguna menyetujui.',
              {'type': 'object', 'properties': {'definition': _DEF, 'reason': {'type': 'string'}}, 'required': ['definition', 'reason']},
              proposes=True)
register_tool('list_studio_items', tool_list_studio, 'Daftar laporan dan otomasi milik pengguna.',
              {'type': 'object', 'properties': {}})
register_tool('propose_automation', tool_propose_automation,
              'USULKAN otomasi terjadwal. Tidak aktif sebelum pengguna menyetujui; berjalan dengan hak pengguna.',
              {'type': 'object', 'properties': {'definition': _DEF, 'reason': {'type': 'string'}}, 'required': ['definition', 'reason']},
              proposes=True)


class AiAction(models.Model):
    _inherit = 'clickerp.ai.action'

    kind = fields.Selection(
        selection_add=[('automation', 'Otomasi'), ('automation_update', 'Ubah otomasi'), ('custom_field', 'Kolom kustom')],
        ondelete={'automation': 'cascade', 'automation_update': 'cascade', 'custom_field': 'cascade'})

    def _execute(self):
        if self.kind == 'automation':
            auto = self.env['clickerp.studio.automation']._create_active(self.values or {})
            return f'Otomasi “{auto.name}” aktif (id {auto.id}). Kelola di Studio ▸ Otomasi.'
        if self.kind == 'automation_update':
            auto = self.env['clickerp.studio.automation'].search(
                [('id', 'in', self.res_ids or []), ('user_id', '=', self.env.uid)])
            if not auto:
                raise UserError('Otomasi tidak ditemukan atau bukan milik Anda.')
            auto._apply_update(self.values or {})
            return f'Otomasi “{auto.name}” diperbarui.'
        if self.kind == 'custom_field':
            field, placed = self.env['clickerp.studio.customizer'].add_field(self.values or {})
            return (f'Kolom “{field.field_description}” ({field.name}) ditambahkan'
                    + ('; muat ulang halaman untuk melihatnya di form.' if placed else '; model ini belum punya form untuk disisipi.'))
        result = super()._execute()
        if self.model == REPORT and self.kind in ('create', 'write'):
            return f'{result}. Buka di Studio ▸ Laporan.'
        if self.model == AUTOMATION and self.method == 'action_pause':
            names = ', '.join(self.env[AUTOMATION].browse(self.res_ids).mapped('name'))
            return f'Otomasi “{names}” dijeda. Aktifkan lagi di Studio ▸ Otomasi.'
        return result

    # ---- uraian awam di layar persetujuan
    def _studio_rows(self):
        """Baris (keterangan, nilai baru, nilai sekarang) untuk usulan laporan. None bila isinya tidak bisa diurai
        atau memuat kolom lain: uraian umum dipakai supaya tidak ada perubahan yang tersembunyi dari penyetuju."""
        values = self.values or {}
        if self.model != REPORT or self.kind not in ('create', 'write') or not set(values) <= {'name', 'definition'}:
            return None

        def rows(name, definition):
            head = [('Nama', name)] if name else []
            return head + (describe_report(self.env, clean_report(self.env, definition)) if definition is not None else [])
        try:
            new = rows(values.get('name'), values.get('definition'))
        except Exception:  # pylint: disable=broad-except  # definisi bebas dari usulan umum; layar harus tetap terbuka
            return None
        old = {}
        report = self.env[REPORT].search([('id', 'in', self.res_ids or [])])
        if self.kind == 'write' and self.state == 'pending' and len(report) == 1:
            try:
                old = dict(rows(report.name, report.definition))
            except Exception:  # pylint: disable=broad-except  # laporan lama bisa merujuk kolom yang sudah tidak ada
                old = {'Nama': report.name}
            new += [(label, '–') for label in old if values.get('definition') is not None and label not in dict(new)]
        return [(label, value, old.get(label, '–') if old else None) for label, value in new]

    def _detail_html(self):
        if self.model == AUTOMATION and self.kind == 'method' and self.method == 'action_pause':
            autos = self.env[AUTOMATION].search([('id', 'in', self.res_ids or [])])
            items = Markup('').join(Markup('<li><b>%s</b><br/>%s</li>') % (a.name, a.summary or '') for a in autos)
            return Markup('<p><b>Menjeda otomasi</b></p><ul>%s</ul><p>Otomasi berhenti berjalan sampai Anda mengaktifkannya lagi di <a href="/odoo/action-clickerp_studio.action_studio_automation">Studio ▸ Otomasi</a>. '
                          'Riwayatnya tetap tersimpan.</p>') % items
        rows = self._studio_rows()
        if rows is None:
            return super()._detail_html()
        compare = any(old is not None for _l, _v, old in rows)
        body = Markup('').join(
            Markup('<tr><td>%s</td>%s<td>%s</td></tr>') % (
                label, Markup('<td class="text-muted">%s</td>') % old if compare else '',
                Markup('<b>%s</b>') % value if compare and value != old else value)
            for label, value, old in rows)
        title = 'Membuat laporan'
        if self.kind == 'write':
            title = 'Mengubah laporan ' + ', '.join(f'“{r.name}”' for r in self.env[REPORT].search([('id', 'in', self.res_ids or [])]))
        return Markup('<p><b>%s</b> di <a href="/odoo/action-clickerp_studio.action_studio_report">Studio ▸ Laporan</a>. Laporan hanya membaca data dan hanya terlihat oleh Anda.</p>'
                      '<table class="table table-sm w-auto"><thead><tr><th>Keterangan</th>%s<th>%s</th></tr></thead><tbody>%s</tbody></table>') % (
            title, Markup('<th>Sekarang</th>') if compare else '', 'Menjadi' if compare else 'Isi', body)

    def _ui(self):
        res = super()._ui()
        rows = self._studio_rows()
        if rows is not None:
            res['detail'] = '\n'.join(f'{label}: {value}' + (f' (sekarang: {old})' if old is not None and old != value else '')
                                      for label, value, old in rows)
        return res


class AiConversation(models.Model):
    _inherit = 'clickerp.ai.conversation'

    def _system_prompt(self):
        return super()._system_prompt() + STUDIO_PROMPT


class AiLog(models.Model):
    _inherit = 'clickerp.ai.log'

    kind = fields.Selection(selection_add=[('studio_report', 'Laporan dibuat'), ('studio_change', 'Perubahan Studio'), ('automation_run', 'Otomasi berjalan')],
                            ondelete={'studio_report': 'cascade', 'studio_change': 'cascade', 'automation_run': 'cascade'})


register_tool('update_report', tool_update_report,
              'USULKAN mengganti definisi laporan milik pengguna (id dari list_studio_items). Butuh persetujuan pengguna.',
              {'type': 'object', 'properties': {'id': {'type': 'integer'}, 'definition': _DEF, 'reason': {'type': 'string'}},
               'required': ['id', 'definition', 'reason']}, proposes=True)
register_tool('pause_automation', tool_pause_automation, 'USULKAN menjeda otomasi milik pengguna. Otomasi tetap berjalan sebelum pengguna menyetujui.',
              {'type': 'object', 'properties': {'id': {'type': 'integer'}, 'reason': {'type': 'string'}}, 'required': ['id', 'reason']},
              proposes=True)
register_tool('propose_automation_update', tool_propose_automation_update,
              'USULKAN mengubah definisi otomasi yang ada. Butuh persetujuan pengguna.',
              {'type': 'object', 'properties': {'id': {'type': 'integer'}, 'definition': _DEF, 'reason': {'type': 'string'}},
               'required': ['id', 'definition', 'reason']}, proposes=True)
register_tool('propose_custom_field', tool_propose_custom_field,
              'USULKAN menambah kolom kustom pada sebuah model dan menampilkannya di form. Hanya administrator; butuh persetujuan; bersifat struktural.',
              {'type': 'object', 'properties': {'definition': {'type': 'object', 'description':
               'model, label, type (' + ', '.join(sorted(FIELD_TYPES)) + '), options (daftar teks untuk selection), place (form atau tab untuk kolom yang jarang diisi), help'},
               'reason': {'type': 'string'}}, 'required': ['definition', 'reason']}, proposes=True)
