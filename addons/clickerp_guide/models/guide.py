"""Mesin panduan pengguna.

Tiga sumber panduan (digabung oleh `clickerp.guide.service`):
1. Aturan berbasis data (`clickerp.guide.rule`): model + domain + teks; mudah ditulis modul mana pun lewat data XML.
2. Penyedia Python (`register_guide('model')`): untuk logika yang tak cukup dengan domain.
3. Metode `_clickerp_guide()` pada model itu sendiri.
Semua dievaluasi dengan hak pengguna yang sedang melihat rekaman; banner di klien membaca hasilnya.
"""
import logging
import re
from datetime import date, datetime

from lxml import etree, html as lxml_html
from markupsafe import Markup

from odoo import SUPERUSER_ID, api, fields, models, tools
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.safe_eval import safe_eval

_logger = logging.getLogger(__name__)

LEVEL_ORDER = {'warning': 0, 'action': 1, 'success': 2, 'info': 3}
MAX_GUIDES = 3
GUIDE_PROVIDERS = {}
QUOTED = re.compile(r'“([^”]+)”')
CLICK = re.compile(r'\b[Kk]lik\b')
SENTENCES = re.compile(r'(?<!\bmis\.)(?<!\bdst\.)(?<=[.!?])\s+')
# Kalimat perintah: tidak ada gunanya bagi yang tidak berhak mengerjakannya
ORDER = re.compile(r'\s*(Klik|Isi|Pilih|Tetapkan|Buka|Ketik|Cara cepat|Atur|Catat|Buat|Tambah|Tambahkan|Gunakan|Pakai|Hubungkan|Unggah|Impor|Susun|Tulis|Ingin|Siapkan|Lengkapi|Nyalakan|Centang|Sinkronkan|Minta)\b')
# Tombol yang hanya membuka dokumen cukup dengan hak baca
OPENS_ONLY = re.compile(r'(^|_)(open|view|print|preview|timeline|download)(_|$)')
OPENS_WIZARD = re.compile(r'wizard|merge|lock|generate|pay')
# Penanda hak pada dokumen, mis. can_decide: bernilai benar hanya untuk orang yang boleh menekan tombolnya
RIGHT_FLAG = re.compile(r'\b(can_\w+|is_owner|is_officer|mine|self_warning|uid)\b')
NOT_MINE = re.compile(r'\b\w+ != uid\b')


def is_order(sentence):
    return bool(CLICK.search(sentence) or ORDER.match(sentence))


def without_orders(text):
    """Sisakan kalimat yang menjelaskan, buang kalimat yang menyuruh."""
    return ' '.join(s for s in SENTENCES.split(' '.join((text or '').split())) if not is_order(s))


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
    actor_group_ids = fields.Many2many('res.groups', 'clickerp_guide_rule_actor_rel', 'rule_id', 'group_id', string='Dikerjakan oleh',
                                       help='Kosong = ditentukan sendiri dari hak atas tombol dan dokumennya. '
                                            'Isi bila tombolnya tampil bagi lebih banyak orang daripada yang seharusnya mengerjakan.')
    reader_title = fields.Char('Judul bagi yang hanya melihat', translate=True,
                               help='Kosong = judul di atas, tanpa bagian perintah sesudah tanda "—".')
    reader_body = fields.Text('Penjelasan bagi yang hanya melihat', translate=True, help='Kosong = penjelasan di atas.')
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
            'personal': 'uid' in (self.domain or ''),
            'reader_title': fmt(self.reader_title), 'reader_body': fmt(self.reader_body), 'actor_group_ids': self.actor_group_ids.ids,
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

    # ------------------------------------------------------------------ hak pembaca
    @api.model
    def _sees_everything(self):
        return self.env.su or self.env.uid == SUPERUSER_ID

    @api.model
    @tools.ormcache('model', 'view_id', 'view_type', 'self.env.lang', cache='templates')
    def _elements(self, model, view_id, view_type):
        """Tombol, tab, dan isian pada tampilan, sebelum disaring menurut grup: (jenis, nama, label, kunci grup, syarat sembunyi, di dalam baris)."""
        Model = self.env[model]
        if view_id and self.env['ir.ui.view'].sudo().browse(view_id).exists().model != model:
            view_id = None
        root = etree.fromstring(Model._get_view_cache(view_id or None, view_type)['arch'])
        out = []
        for node in root.iter('button', 'page', 'field'):
            label = node.get('string') or ''
            if node.tag == 'button':
                label = label or ' '.join(' '.join(node.itertext()).split())
            key, hidden, nested, parent = None, [], False, node
            while parent is not None:
                key = key or parent.get('__groups_key__')
                nested = nested or parent is not node and parent.tag == 'field'
                if not nested and parent.get('invisible'):
                    hidden.append(parent.get('invisible'))
                parent = parent.getparent()
            out.append((node.tag, node.get('name') or '', label.strip(), key, tuple(hidden), nested))
        return tuple(out)

    @api.model
    def _hidden(self, expressions, record, assume_right=False):
        """Apakah elemen ini tersembunyi pada rekaman. `assume_right`: anggap semua penanda hak terpenuhi."""
        for expression in expressions:
            names = {n for n in re.findall(r"(?<![\w.'])[a-z_]\w*", expression) if n in record._fields}
            values = {'uid': self.env.uid, 'context': dict(self.env.context), 'id': record.id}
            if assume_right:
                expression = NOT_MINE.sub('False', expression)
            try:
                for name in names:
                    value = record[name]
                    if isinstance(value, models.BaseModel):
                        value = value.ids if record._fields[name].type in ('one2many', 'many2many') else value.id
                    values[name] = True if assume_right and RIGHT_FLAG.fullmatch(name) else value
                if safe_eval(expression, values):
                    return True
            except Exception:  # noqa: BLE001  (syarat yang tidak bisa dinilai di server dianggap tampil)
                continue
        return False

    @api.model
    def _groups_with(self, model, operation):
        return self.env['ir.access']._get_groups_with_access(model, operation)

    @api.model
    def _element_status(self, element, record, operation):
        """'yes' bisa dipakai, 'no' bukan haknya, 'later' belum tampil karena status dokumennya."""
        tag, name, _label, key, hidden, _nested = element
        if key and not self.env['res.groups']._get_group_definitions().from_key(key).matches(self.env.user._get_group_ids()):
            return 'no'
        own_right = key or any(RIGHT_FLAG.search(h) for h in hidden)
        if tag == 'button' and not own_right and not self._only_opens(name) and not self._may(record, operation):
            return 'no'
        if record and hidden and self._hidden(hidden, record):
            return 'later' if self._hidden(hidden, record, assume_right=True) else 'no'
        return 'yes'

    @api.model
    def _only_opens(self, name):
        return bool(OPENS_ONLY.search(name)) and not OPENS_WIZARD.search(name)

    @api.model
    def _may(self, record, operation):
        """Hak ubah (atau buat) pada rekaman. Model yang tidak bisa diubah siapa pun secara langsung diatur oleh tombolnya sendiri."""
        return record.has_access(operation) or not self._groups_with(record._name, operation)

    @api.model
    def _who(self, model, keys=(), group_ids=(), operation='write'):
        """Nama peran yang dapat mengerjakannya, mis. "Akuntan". Kosong bila tidak dapat dipastikan."""
        Groups = self.env['res.groups'].sudo()
        definitions = Groups._get_group_definitions()
        expressions = [definitions.from_key(key) for key in keys if key]
        direct = set(group_ids) or (set() if expressions else set(self._groups_with(model, operation).ids))

        internal = set(self.env.ref('base.group_user').sudo().all_implied_ids.ids)     # grup hanya diberikan kepada pengguna internal

        def fits(group):
            closure = internal | set(group.all_implied_ids.ids)
            return bool(direct & (closure - internal or closure)) or any(e.matches(closure) for e in expressions)

        named = Groups.search([('privilege_id', '!=', False)])
        roles = self.env.ref('clickerp_roles.privilege_roles', raise_if_not_found=False)
        admin = self.env.ref('clickerp_roles.role_admin', raise_if_not_found=False)
        mine = set(self.env.user._get_group_ids())
        candidates = Groups
        if roles:
            candidates = named.filtered(lambda g: g.privilege_id == roles and g != admin and fits(g))
        if not candidates:
            # tugas yang ditunjuk per orang, mis. "Pengelola WhatsApp". Nama umum seperti "Administrator" tidak menjelaskan apa pun.
            names = named.mapped('name')
            ours = {gid for gid, xmlid in named.get_external_id().items() if xmlid.startswith('clickerp_')}
            candidates = named.filtered(lambda g: g.id in ours and (not roles or g.privilege_id != roles) and names.count(g.name) == 1 and fits(g)) \
                or (admin if admin and fits(admin) else Groups)
        # yang paling dasar saja: Manajer sudah mencakup Staf
        candidates = candidates.filtered(lambda g: not ((g.all_implied_ids - g) & candidates))
        if not candidates or len(candidates) > 3 or mine & set(candidates.ids):
            return ''
        names = [name.removeprefix('PI — ') for name in candidates.mapped('name')]
        return (', ' if any(' atau ' in name for name in names) else self.env._(' atau ')).join(names)     # "Direktur atau Pemilik" adalah satu peran

    @api.model
    def _adapt(self, item, record, view_id=None, operation='write'):
        """Sesuaikan panduan dengan hak pembacanya: jangan menyuruh menekan tombol atau membuka tab yang tidak tampil baginya."""
        item.update(waiting='', reader=False)
        if self._sees_everything():
            return item
        elements = self._elements(record._name, view_id, 'form')
        anyone = self.env._('rekan yang berwenang')
        actors = item['actor_group_ids']
        is_actor = not actors or bool(set(actors) & set(self.env.user._get_group_ids()))

        def status(found):
            found = {self._element_status(e, record, operation) for e in found}
            if not is_actor and found:
                return 'no'
            return next((s for s in ('yes', 'no', 'later') if s in found), None)

        def who(found):
            # pelaku yang disebut aturannya lebih tepat daripada semua pemegang tombolnya
            return self._who(record._name, [] if actors else [e[3] for e in found if e[0] == 'button' or e[3]], actors, operation) or anyone

        buttons = {name: [e for e in elements if e[0] == 'button' and e[1] == name] for name in item['buttons']}
        states = {name: status(found) for name, found in buttons.items()}
        may = is_actor and self._may(record, operation)
        steps, denied = [], []
        for step in item['steps']:
            labels = QUOTED.findall(step)
            found = [e for e in elements if e[2] and e[2] in labels]
            state = status(found)
            if state == 'no':
                # tombol menentukan; label isian yang kebetulan sama tidak ikut dihitung
                pressed = [e for e in found if e[0] == 'button']
                denied += pressed or found
                steps.append((step, who(pressed or found)))
            else:
                steps.append((step, None))
        item['buttons'] = [name for name, state in states.items() if state in ('yes', 'later')]

        if item['level'] in ('info', 'success'):
            item['steps'] = [step for step, name in steps if not name]
            return item
        # tombol yang menentukan: yang disorot, atau yang disebut di langkah bila tidak ada yang disorot
        asked = [e for found in buttons.values() for e in found] or \
            [e for e in elements if e[0] == 'button' and e[2] and any(e[2] in QUOTED.findall(step) for step in item['steps'])]
        doable = [e for e in asked if status([e]) in ('yes', 'later')]
        # sekadar membuka dokumen bukan pekerjaannya, kecuali tombolnya memang diberikan kepada grup pembaca atau panduannya khusus baginya
        own = [e for e in doable if item['personal'] or e[3] or not self._only_opens(e[1])]
        can = bool(own) or (may and (bool(doable) or not asked))
        if not can:
            # tombol pertama yang ditolak adalah pekerjaan utamanya; tombol lain (mis. "Kembalikan ke Draf") bisa milik lebih banyak orang
            pressed = [e for e in asked or denied if status([e]) == 'no']
            item['waiting'] = self.env._('Dikerjakan oleh %s.', who([e for e in pressed if e[1] == pressed[0][1]]))
            item['reader'] = True
            item['title'] = item['reader_title'] or (item['title'] if item['level'] == 'warning' else item['title'].split(' — ')[0])
            item['body'] = item['reader_body'] or item['body']
            item['level'] = 'warning' if item['level'] == 'warning' else 'info'
            item['ai_prompt'] = ''
        if not can and not may:
            item.update(steps=[], buttons=[], fields=[], hints={})
        else:
            # langkah milik orang lain tetap terbaca, tetapi jelas bukan untuk pembacanya
            item['steps'] = [step if not name or ':' in step.split('“')[0] else '%s (%s).' % (step.rstrip('.'), self.env._('oleh %s', name))
                             for step, name in steps]
        return item

    @api.model
    def for_record(self, model, res_id, view_id=None):
        """Panduan untuk satu rekaman yang tersimpan (hak baca pengguna berlaku). `view_id`: formulir yang sedang dibuka."""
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
        return self._finalize([self._safe_adapt(self._normalize(i), rec, view_id) for i in items])

    @api.model
    def _safe_adapt(self, item, record, view_id=None, operation='write'):
        try:
            item = self._adapt(item, record, view_id, operation)
            # setelah disesuaikan: langkah yang bukan untuk pembacanya sudah dibuang, jadi tidak menjadi tombol
            item['links'] = [link for link in item['links'] + self.sudo(False)._path_links(*item['steps'], item['body']) if link['allowed']]
            return item
        except Exception:  # noqa: BLE001  (panduan tidak boleh mengganggu formulir)
            _logger.exception('Hak pembaca panduan %s gagal dinilai', item.get('code'))
            return {**item, 'steps': [], 'buttons': [], 'fields': [], 'hints': {}, 'waiting': '', 'reader': True, 'links': []}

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
        item.setdefault('links', [])
        for key, empty in (('reader_title', ''), ('reader_body', ''), ('actor_group_ids', []), ('personal', False)):
            item.setdefault(key, empty)
        return item

    @api.model
    def for_new(self, model, view_id=None):
        if model not in self.env or not self.env[model].has_access('create'):
            return []
        return self._finalize([self._safe_adapt(self._normalize(r._to_dict()), self.env[model], view_id, 'create') for r in self._rules(model, 'new')])

    @api.model
    def for_screen(self, model):
        rules = self._rules(model, 'screen')
        if not rules:
            return None
        item = self._normalize(rules[:1]._to_dict())
        item['waiting'] = ''
        # aksi dibaca server dengan sudo, jadi hak pengguna dinilai tanpa sudo
        return self.sudo(False)._screen_for_user(item, model)

    @api.model
    def _screen_for_user(self, item, model):
        if self._sees_everything():
            return item
        creator = self._creator(model)
        definitions, mine = self.env['res.groups']._get_group_definitions(), self.env.user._get_group_ids()
        elements = [e for view_type in ('list', 'form') for e in self._elements(model, None, view_type)]
        steps = []
        for step in item['steps']:
            keys = [e[3] for e in elements if e[2] and e[2] in QUOTED.findall(step)]
            blocked = bool(keys) and all(k and not definitions.from_key(k).matches(mine) for k in keys)
            if not blocked and (creator is None or not (QUOTED.search(step) or is_order(step))):
                steps.append(step)
        if creator is not None:
            body = item['reader_body'] or without_orders(item['body'])
            if body != item['body'] or steps != item['steps']:
                item['waiting'] = self.env._('Dikelola oleh %s.', creator)
            item['body'] = body
        item['steps'] = steps
        return item

    @api.model
    def _creator(self, model):
        """Siapa yang menambah data pada model ini. None bila pengguna sendiri boleh, atau bila tidak ada yang menambah secara langsung."""
        if self._sees_everything() or self.env[model].has_access('create') or not self._groups_with(model, 'create'):
            return None
        return self._who(model, operation='create') or self.env._('rekan yang berwenang')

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


def _help_links(env, help_html):
    """Tombol bagi jalur menu yang disebut bantuan layar kosong, hanya yang boleh dibuka pembacanya."""
    from markupsafe import escape
    from odoo.tools import html2plaintext
    if '▸' not in str(help_html) and '›' not in str(help_html):
        return help_html
    links = [link for link in env['clickerp.guide.service'].sudo(False)._path_links(html2plaintext(str(help_html), include_references=False)) if link['allowed']]
    if not links:
        return help_html
    buttons = ' '.join(str(Markup('<a type="action" class="btn btn-secondary" name="%s" data-context="%s">%s</a>') % (link['xmlid'], link['context'], escape(link['label'])))
                       for link in links)
    return f'{help_html}<p>{buttons}</p>'


def _help_for_readers(help_html, waiting):
    """Bantuan yang ditulis pada aksi, bagi yang tidak berhak menambah data: tanpa kalimat perintah, dengan nama peran yang mengelolanya."""
    root = lxml_html.fragment_fromstring(str(help_html), create_parent='div')
    changed = False
    for node in root.xpath('.//p | .//li'):
        text = ' '.join(node.text_content().split())
        rest = without_orders(text)
        if rest == text:
            continue
        changed = True
        if rest:
            for child in list(node):
                node.remove(child)
            node.text = rest
        else:
            node.drop_tree()
    if not changed:
        return help_html
    etree.SubElement(root, 'p').text = waiting
    return ''.join(lxml_html.tostring(child, encoding='unicode') for child in root)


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
        body, waiting = (screen or {}).get('body'), (screen or {}).get('waiting')
        if body:
            html += f'<p>{escape(body)}</p>'
        elif not waiting:
            service = self.env['clickerp.guide.service'].sudo(False)
            creator = service._creator(self._name)
            if creator is not None:
                waiting = self.env._('Dikelola oleh %s.', creator)
            elif not service._sees_everything() and not self.sudo(False).has_access('create'):
                html += '<p>' + self.env._('Data di sini terisi sendiri.') + '</p>'
            elif not (screen or {}).get('steps'):
                html += '<p>' + self.env._('Klik <b>Baru</b> untuk menambahkan data pertama Anda.') + '</p>'
        if waiting:
            html += f'<p>{escape(waiting)}</p>'
        steps = (screen or {}).get('steps') or []
        if steps:
            html += '<ol class="text-start d-inline-block">' + ''.join(f'<li>{escape(s)}</li>' for s in steps) + '</ol>'
        return _help_links(self.env, html)


class IrActionsActWindow(models.Model):
    _inherit = 'ir.actions.act_window'

    def read(self, fields=None, load='_classic_read'):
        """Aksi milik modul ClickERP pada model inti (kontak, karyawan, dst.) juga mendapat bantuan layar kosong yang informatif."""
        res = super().read(fields, load)
        if fields and 'help' not in fields:
            return res
        todo = [v for v in res if v.get('id')]
        if not todo:
            return res
        owned = set(self.env['ir.model.data'].sudo().search([
            ('model', '=', 'ir.actions.act_window'), ('module', '=like', 'clickerp_%'), ('res_id', 'in', [v['id'] for v in todo])]).mapped('res_id'))
        for vals in todo:
            if vals['id'] in owned:
                model = self.browse(vals['id']).res_model
                if model not in self.env or self.env[model]._transient:
                    continue
                if _help_is_empty(vals.get('help')):
                    vals['help'] = self.env[model]._clickerp_empty_help_html()
                    continue
                creator = self.env['clickerp.guide.service'].sudo(False)._creator(model)
                if creator is not None:
                    vals['help'] = _help_for_readers(vals['help'], self.env._('Dikelola oleh %s.', creator))
                vals['help'] = _help_links(self.env, vals['help'])
        return res
