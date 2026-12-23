"""Mesin panduan pengguna.

Tiga sumber panduan (digabung oleh `clickerp.guide.service`):
1. Aturan berbasis data (`clickerp.guide.rule`): model + domain + teks; mudah ditulis modul mana pun lewat data XML.
2. Penyedia Python (`register_guide('model')`): untuk logika yang tak cukup dengan domain.
3. Metode `_clickerp_guide()` pada model itu sendiri.
Semua dievaluasi dengan hak pengguna yang sedang melihat rekaman; banner di klien membaca hasilnya.
"""
import logging
from datetime import date, datetime

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.safe_eval import safe_eval

_logger = logging.getLogger(__name__)

LEVEL_ORDER = {'warning': 0, 'action': 1, 'success': 2, 'info': 3}
MAX_GUIDES = 3
GUIDE_PROVIDERS = {}


def register_guide(model):
    """Dekorator: daftarkan fungsi `fn(record) -> list[dict]` (kunci: level, title, body, steps, buttons, fields, hints)."""
    def deco(fn):
        GUIDE_PROVIDERS.setdefault(model, []).append(fn)
        return fn
    return deco


def eval_domain(env, text):
    ctx = {'uid': env.uid, 'today': date.today(), 'now': datetime.now(), 'context_today': date.today}
    return safe_eval(text or '[]', ctx)


class GuideRule(models.Model):
    _name = 'clickerp.guide.rule'
    _description = 'Aturan Panduan Pengguna'
    _order = 'model, sequence, id'

    code = fields.Char('Kode', required=True, index=True, help='Pengenal unik, mis. sale_order_draft. Dipakai modul sebagai ID tetap.')
    model_id = fields.Many2one('ir.model', 'Model', required=True, ondelete='cascade', index=True)
    model = fields.Char(related='model_id.model', store=True, index=True)
    scope = fields.Selection([('record', 'Rekaman tertentu'), ('new', 'Rekaman baru (belum disimpan)'), ('screen', 'Layar/daftar (bantuan layar kosong)')],
                             'Cakupan', default='record', required=True,
                             help='Rekaman tertentu: tampil di form menurut kondisi (domain). Rekaman baru: tips saat mengisi form baru. '
                                  'Layar: teks bantuan saat daftar masih kosong.')
    domain = fields.Char('Kondisi (domain)', default='[]', help='Mis. [("state", "=", "draft")]. Boleh memakai uid dan today. Kosong = selalu.')
    level = fields.Selection([('action', 'Langkah Anda'), ('warning', 'Perhatian'), ('success', 'Selesai/Aman'), ('info', 'Informasi')],
                             'Jenis', default='action', required=True)
    title = fields.Char('Judul', required=True, translate=True, help='Kalimat singkat: apa yang terjadi / apa yang harus dilakukan.')
    body = fields.Text('Penjelasan', translate=True, help='Mengapa dan apa akibatnya. Boleh memakai {name} untuk nama rekaman.')
    steps = fields.Text('Langkah-langkah', translate=True, help='Satu langkah per baris. Sebut nama tombol/field persis seperti di layar.')
    highlight_buttons = fields.Char('Tombol disorot', help='Nama teknis tombol (atribut name) dipisah koma, mis. action_confirm,action_cancel.')
    highlight_fields = fields.Char('Field disorot', help='Nama field dipisah koma yang perlu diisi/diperiksa.')
    field_hints = fields.Text('Petunjuk per field', translate=True, help='Satu baris per field: nama_field|teks petunjuk.')
    ai_prompt = fields.Char('Perintah ke AI', help='Kosong = perintah standar "jelaskan langkah berikutnya".')
    group_ids = fields.Many2many('res.groups', string='Hanya untuk grup', help='Kosong = semua pengguna.')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint('unique(code)', 'Kode panduan harus unik.')

    @api.constrains('domain', 'model_id', 'highlight_fields', 'field_hints')
    def _check_valid(self):
        for rule in self:
            Model = self.env.get(rule.model)
            if Model is None:
                raise ValidationError(self.env._('Model %s tidak terpasang.', rule.model))
            try:
                domain = eval_domain(self.env, rule.domain)
            except Exception as exc:  # noqa: BLE001
                raise ValidationError(self.env._('Kondisi tidak valid pada panduan %(c)s: %(e)s', c=rule.code, e=exc))
            names = {leaf[0].split('.')[0] for leaf in domain if isinstance(leaf, (list, tuple)) and len(leaf) == 3}
            names |= {f.strip() for f in (rule.highlight_fields or '').split(',') if f.strip()}
            names |= {line.split('|')[0].strip() for line in (rule.field_hints or '').splitlines() if '|' in line}
            missing = sorted(n for n in names if n not in Model._fields)
            if missing:
                raise ValidationError(self.env._('Panduan %(c)s memakai field yang tidak ada pada %(m)s: %(f)s', c=rule.code, m=rule.model, f=', '.join(missing)))

    def _to_dict(self, record=None):
        self.ensure_one()
        name = record and record.display_name or ''       # rekaman yang belum diberi nama tetap mendapat panduan

        def fmt(text):
            return (text or '').replace('{name}', name)
        hints = {}
        for line in (self.field_hints or '').splitlines():
            if '|' in line:
                field, text = line.split('|', 1)
                hints[field.strip()] = fmt(text.strip())
        return {
            'code': self.code, 'level': self.level, 'title': fmt(self.title), 'body': fmt(self.body),
            'steps': [fmt(s.strip()) for s in (self.steps or '').splitlines() if s.strip()],
            'buttons': [b.strip() for b in (self.highlight_buttons or '').split(',') if b.strip()],
            'fields': [f.strip() for f in (self.highlight_fields or '').split(',') if f.strip()],
            'hints': hints, 'ai_prompt': self.ai_prompt or '',
        }


class GuideService(models.AbstractModel):
    _name = 'clickerp.guide.service'
    _description = 'Layanan Panduan Pengguna'

    @api.model
    def _rules(self, model, scope):
        # termasuk grup turunan dari paket peran; group_no_one hanya berlaku dalam mode debug sehingga dikecualikan
        user_groups = self.env.user.all_group_ids - self.env.ref('base.group_no_one')
        rules = self.env['clickerp.guide.rule'].sudo().search([('model', '=', model), ('scope', '=', scope)])
        return rules.filtered(lambda r: not r.group_ids or (r.group_ids & user_groups))

    @api.model
    def _finalize(self, items):
        items.sort(key=lambda g: LEVEL_ORDER.get(g.get('level'), 9))
        return items[:MAX_GUIDES]

    @api.model
    def for_record(self, model, res_id):
        """Panduan untuk satu rekaman yang tersimpan (hak baca pengguna berlaku)."""
        if model not in self.env or not res_id:
            return []
        rec = self.env[model].browse(res_id).exists()
        try:
            rec.check_access('read')
        except AccessError:
            return []
        if not rec:
            return []
        items = []
        for rule in self._rules(model, 'record'):
            try:
                if rec.filtered_domain(eval_domain(self.env, rule.domain)):
                    items.append(rule._to_dict(rec))
            except Exception:  # noqa: BLE001
                _logger.exception('Panduan %s gagal dievaluasi', rule.code)
        for fn in GUIDE_PROVIDERS.get(model, []):
            try:
                items.extend(fn(rec) or [])
            except Exception:  # noqa: BLE001
                _logger.exception('Penyedia panduan %s gagal', fn.__name__)
        if hasattr(rec, '_clickerp_guide'):
            try:
                items.extend(rec._clickerp_guide() or [])
            except Exception:  # noqa: BLE001
                _logger.exception('_clickerp_guide gagal pada %s', model)
        return self._finalize([self._normalize(i) for i in items])

    @api.model
    def _normalize(self, item):
        item.setdefault('code', item.get('title', '')[:40])
        item.setdefault('level', 'action')
        item.setdefault('body', '')
        item.setdefault('steps', [])
        item.setdefault('buttons', [])
        item.setdefault('fields', [])
        item.setdefault('hints', {})
        item.setdefault('ai_prompt', '')
        return item

    @api.model
    def for_new(self, model):
        if model not in self.env:
            return []
        return self._finalize([r._to_dict() for r in self._rules(model, 'new')])

    @api.model
    def for_screen(self, model):
        rules = self._rules(model, 'screen')
        return rules[:1]._to_dict() if rules else None

    @api.model
    def coverage(self):
        """Model yang sudah punya panduan (untuk laporan/ tes standar)."""
        return set(self.env['clickerp.guide.rule'].sudo().search([]).mapped('model')) | set(GUIDE_PROVIDERS)


def _help_is_empty(help_html):
    """Kosong, atau hanya teks bawaan Odoo yang tidak memberi petunjuk apa pun. Teks bawaan dikenali dalam bahasa Indonesia
    maupun Inggris, karena database baru belum tentu memuat terjemahan Indonesia."""
    if not help_html:
        return True
    from odoo.tools import html2plaintext
    return html2plaintext(str(help_html)).strip().lower() in ('buat dokumen baru', 'create a new document', 'create new document')


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def _clickerp_owned_model(self):
        """Model buatan modul ClickERP (bukan model inti Odoo)."""
        return (getattr(self.env.registry[self._name], '_original_module', '') or '').startswith('clickerp_')

    @api.model
    def get_empty_list_help(self, help_message):
        """Bantuan layar kosong yang informatif: teks panduan layar (bila ada), atau teks umum untuk model ClickERP.
        Teks khusus yang ditulis pada aksi tidak pernah ditimpa."""
        res = super().get_empty_list_help(help_message)
        if not _help_is_empty(res) or self._transient or self._abstract:
            return res
        if not self.env['clickerp.guide.service'].for_screen(self._name) and not self._clickerp_owned_model():
            return res
        return self._clickerp_empty_help_html()

    @api.model
    def _clickerp_empty_help_html(self):
        from markupsafe import escape
        screen = self.env['clickerp.guide.service'].for_screen(self._name)
        title = (screen or {}).get('title') or self.env._('Belum ada data di sini')
        html = f'<p class="o_view_nocontent_smiling_face">{escape(title)}</p>'
        body = (screen or {}).get('body')
        html += f'<p>{escape(body)}</p>' if body else '<p>' + self.env._('Klik <b>Baru</b> untuk menambahkan data pertama Anda.') + '</p>'
        steps = (screen or {}).get('steps') or []
        if steps:
            html += '<ol class="text-start d-inline-block">' + ''.join(f'<li>{escape(s)}</li>' for s in steps) + '</ol>'
        return html


class IrActionsActWindow(models.Model):
    _inherit = 'ir.actions.act_window'

    def read(self, fields=None, load='_classic_read'):
        """Aksi milik modul ClickERP pada model inti (kontak, karyawan, dst.) juga mendapat bantuan layar kosong yang informatif."""
        res = super().read(fields, load)
        if fields and 'help' not in fields:
            return res
        todo = [v for v in res if _help_is_empty(v.get('help')) and v.get('id')]
        if not todo:
            return res
        owned = set(self.env['ir.model.data'].sudo().search([
            ('model', '=', 'ir.actions.act_window'), ('module', '=like', 'clickerp_%'), ('res_id', 'in', [v['id'] for v in todo])]).mapped('res_id'))
        for vals in todo:
            if vals['id'] in owned:
                model = self.browse(vals['id']).res_model
                if model in self.env and not self.env[model]._transient:
                    vals['help'] = self.env[model]._clickerp_empty_help_html()
        return res
