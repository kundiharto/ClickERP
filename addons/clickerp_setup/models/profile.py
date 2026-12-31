"""Profil perusahaan: satu berkas berisi pilihan sebuah perusahaan, dibandingkan dulu, lalu diterapkan per bagian dengan hak orang yang menyetujuinya."""
import hashlib
import json
import logging
from typing import NamedTuple

from psycopg2 import IntegrityError

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import file_open

from ..profile import codec
from ..profile.codec import Trouble, Waiting
from ..profile.parts import PARTS
from ..registry import SECTIONS
from .guide import READERS

_logger = logging.getLogger(__name__)
FORMAT = 1
MAX_SIZE = 8_000_000
EXAMPLE = 'clickerp_setup/profiles/contoh-distributor-alat-ukur.json'


class Plan(NamedTuple):
    """Hasil membandingkan satu bagian."""
    changes: list       # [{'id', 'kind', 'label', 'row', 'lines': {nama: {'label', 'before', 'after', 'wanted', 'shown'}}}]
    problems: list
    waits: list


class SetupProfile(models.Model):
    _name = 'clickerp.setup.profile'
    _description = 'Profil Perusahaan'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='cascade')
    name = fields.Char('Nama', required=True, readonly=True)
    note = fields.Char('Catatan', readonly=True)
    content = fields.Json('Isi', required=True, readonly=True)

    _one = models.Constraint('UNIQUE(company_id)', 'Perusahaan ini sudah punya profil.')

    # ------------------------------------------------------------------ hak
    @api.model
    def _reader(self):
        return self.env['clickerp.setup.guide']._in_groups(READERS)

    @api.model
    def _check_admin(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Berkas profil hanya dimuat dan disimpan oleh administrator.'))

    @api.model
    def _may(self, part):
        """Hak menerapkan = hak tulis atas datanya. Tidak ada jalan pintas."""
        model = self.env[part.gate or part.model]
        return not self.env.user.share and model.has_access('write') and (not part.keys or not part.create or model.has_access('create'))

    @api.model
    def _installed(self, part):
        return part.model in self.env and (not part.gate or part.gate in self.env)

    @api.model
    def _mine(self):
        return self.sudo().search([('company_id', '=', self.env.company.id)], limit=1)

    # ------------------------------------------------------------------ memuat berkas
    @api.model
    def load(self, text):
        self._check_admin()
        if not isinstance(text, str) or len(text) > MAX_SIZE:
            raise UserError(self.env._('Berkasnya terlalu besar untuk sebuah profil.'))
        try:
            content = json.loads(text)
        except ValueError as error:
            raise UserError(self.env._('Berkasnya bukan profil ClickERP, atau isinya terpotong.')) from error
        parts = self._read_content(content)
        self._mine().unlink()
        self.sudo().create({'company_id': self.env.company.id, 'name': str(content.get('nama') or 'Profil')[:120], 'note': str(content.get('catatan') or '')[:500], 'content': parts})
        return self.page()

    @api.model
    def _read_content(self, content):
        """Bentuknya diperiksa sebelum apa pun disimpan. Isinya baru dicocokkan dengan data saat dibandingkan."""
        if not isinstance(content, dict) or not isinstance(content.get('bagian'), dict):
            raise UserError(self.env._('Berkasnya bukan profil ClickERP, atau isinya terpotong.'))
        if content.get('profil_clickerp') != FORMAT:
            raise UserError(self.env._('Profil ini dibuat untuk versi ClickERP yang lain.'))
        known = {name for part in PARTS.values() if self._installed(part) for name in self.env[part.model]._fields} - {'password', 'new_password'}
        if found := list(codec.secrets(content, known)):
            raise UserError(self.env._('Profil tidak boleh memuat kata sandi atau kunci. Hapus isian ini dari berkasnya, lalu isi sendiri di halamannya: %s', ', '.join(found[:5])))
        parts = {}
        for key, value in content['bagian'].items():
            part = PARTS.get(key)
            if not part:
                raise UserError(self.env._('Bagian “%s” tidak dikenal.', key))
            if not isinstance(value, dict) or not isinstance(value.get('isi'), list if part.keys else dict):
                raise UserError(self.env._('Bagian “%(part)s” harus berisi “isi” berupa %(kind)s.', part=part.title, kind=self.env._('daftar') if part.keys else self.env._('isian')))
            parts[key] = {'asal': str(value.get('asal') or '')[:300], 'isi': value['isi']}
        return parts

    @api.model
    def remove(self):
        """Hanya membuang berkasnya. Yang sudah diterapkan tidak berubah, dan masih bisa dikembalikan."""
        self._check_admin()
        self._mine().unlink()
        return self.page()

    # ------------------------------------------------------------------ membandingkan
    @api.model
    def _wanted(self, part, content):
        """Isi satu bagian dalam bentuk rapi, atau Trouble bila tidak bisa dipakai."""
        env, company = self.env, self.env.company
        model = env[part.model].with_company(company)
        shape = codec.shape(model, (*part.keys, *part.names) if part.names or part.keys else None, part.skip)
        clean = []
        for number, row in enumerate(content if part.keys else [content], 1):
            label = f'Baris {number}' if part.keys else part.title
            if not isinstance(row, dict):
                raise Trouble(f'{label}: harus punya nama isian.')
            values = {}
            for name, value in row.items():
                if name in part.extras:
                    values[name] = part.extras[name].check(env, value)
                elif name in shape:
                    values[name] = codec.norm(env, name, shape[name], value)
                else:
                    raise Trouble(f'{label}: isian “{name}” tidak dikenal atau bukan hak Anda.')
            if part.keys and not values.get(part.keys[0]):
                raise Trouble(f'{label}: “{model._fields[part.keys[0]]._description_string(env)}” harus diisi.')
            clean.append(values)
        names = [self._key(part, row) for row in clean]
        if part.keys and len(set(names)) != len(names):
            raise Trouble(f'“{next(name for name in names if names.count(name) > 1)[0]}” tertulis dua kali.')
        return shape, clean

    @staticmethod
    def _key(part, row):
        return tuple(row.get(name) or '' for name in part.keys)

    @api.model
    def _promises(self, parts):
        """Yang akan dibuat profil ini, supaya rujukannya terbaca “menunggu”, bukan “tidak ada”."""
        promised = set()
        for key, value in parts.items():
            part = PARTS[key]
            if part.keys and part.create and isinstance(value['isi'], list):
                for row in value['isi']:
                    text = isinstance(row, dict) and row.get(codec.REF.get(part.model) if codec.REF.get(part.model) in part.keys else part.keys[0])
                    if isinstance(text, str) and text:
                        parent = row.get('parent_id') if 'parent_id' in part.keys else ''
                        promised.add((part.model, f'{parent} / {text}' if parent else text))
        return frozenset(promised)

    @api.model
    def _locate(self, part, row, promised=frozenset()):
        """Data yang dimaksud sebuah baris, termasuk yang diarsipkan. Kosong bila belum ada."""
        env, company = self.env, self.env.company
        model = env[part.model].with_company(company).with_context(active_test=False)
        domain = []
        for name in part.keys:
            field, value = model._fields[name], row.get(name) or ''
            if field.type == 'many2one' and value:
                try:
                    domain.append((name, '=', codec.find(env, company, field.comodel_name, value, field._description_string(env), promised).id))
                except Waiting:
                    return env[part.model]      # induknya belum ada, jadi yang ini juga belum
            else:
                domain.append((name, '=', value or False))
        if 'company_id' in model._fields and part.model != 'res.users':
            domain.append(('company_id', 'in', (False, company.id)))
        found = model.search(domain, order='company_id' if 'company_id' in model._fields and part.model != 'res.users' else None)
        own = found.filtered('company_id') if 'company_id' in model._fields and part.model != 'res.users' else found
        found = own or found
        if len(found) > 1 and 'active' in model._fields:
            found = found.filtered('active') or found
        if len(found) > 1:
            raise Trouble(f'Ada lebih dari satu “{row.get(part.keys[0])}” di data Anda. Rapikan dulu, lalu bandingkan lagi.')
        return found.with_context(active_test=True)

    @api.model
    def _spare(self, part, wanted, promised):
        """Data bawaan yang belum dipakai dan tidak disebut profilnya, untuk baris pertama yang belum ada."""
        spare = part.adopt(self.env, self.env.company) if part.adopt else None
        try:
            return None if not spare or any(self._locate(part, row, promised) == spare for row in wanted) else spare
        except Trouble:
            return None

    @api.model
    def _single(self, part, ensure=False):
        """Satu data milik bagian ini. Yang belum pernah dibuka dibaca dari bawaannya, tanpa membuatnya."""
        env, company = self.env, self.env.company
        model = env[part.model].with_company(company)
        if part.model == 'res.company':
            return model.browse(company.id)
        if part.save:
            return model.create({}) if ensure else model.new(model.default_get(list(model._fields)))
        domain = [('company_id', '=', company.id)] if part.company_wide else []
        record = model.search(domain, limit=1)
        values = {'company_id': company.id} if part.company_wide else {}
        if record:
            return record
        # Membuat baris bawaannya sama dengan membuka halamannya; pilihannya sendiri tetap ditulis dengan hak pengguna.
        return model.browse(model.sudo().create(values).id) if ensure else model.new(values)

    @api.model
    def _compare(self, part, content, promised=frozenset()):
        env, company = self.env, self.env.company
        changes, problems, waits = [], [], []
        try:
            shape, wanted = self._wanted(part, content)
        except Trouble as trouble:
            return Plan([], [str(trouble)], [])
        settled = self._settled(part)
        spare = self._spare(part, wanted, promised)
        own = frozenset((model, text) for model, text in promised if model == part.model) if part.keys else frozenset()
        for row in wanted:
            try:
                record = self._locate(part, row, promised) if part.keys else self._single(part)
                kind = 'write'
                if part.keys and not record:
                    if not part.create:
                        text = row[part.keys[0]]
                        raise (Waiting if (part.model, text) in promised else Trouble)(f'“{text}” belum ada.')
                    if spare:
                        record, spare = spare, None
                    else:
                        kind = 'create'
                change = self._change(part, shape, record, row, kind, settled)
                for name, line in change['lines'].items():
                    if name in part.extras:
                        for text in line['after'] if part.extras[name].refs else ():
                            codec.find(env, company, part.extras[name].refs, text, line['label'], promised)
                    else:
                        try:
                            codec.check_refs(env, company, name, shape[name], line['after'], promised)
                        except Waiting as waiting:
                            if not any(model == shape[name].comodel_name for model, _text in own):
                                waits.append(str(waiting))
                    if part.check and record and (warning := part.check(record, name, line['after'])):
                        problems.append(f"{change['label']}: {warning}")
                if change['lines'] or kind == 'create' or change['kind'] == 'wake':
                    changes.append(change)
            except Waiting as waiting:
                waits.append(str(waiting))
            except Trouble as trouble:
                problems.append(str(trouble))
        if changes and part.guard and (reason := part.guard(env, company)):
            problems.append(reason)
        return Plan(changes, problems, waits)

    @api.model
    def _change(self, part, shape, record, row, kind, settled):
        """Isian yang berbeda antara data sekarang dan profil."""
        lines = {}
        for name in [name for name in (*shape, *part.extras) if name in row]:
            value = row[name]
            if extra := part.extras.get(name):
                label, field, before = extra.label, None, extra.get(record) if record else type(value)()
                differs, shown = before != value, [', '.join(item) if isinstance(item, list) else item for item in (before, value)]
                after = value
            else:
                field = shape[name]
                label = field._description_string(self.env) or name
                before = codec.dump(record, name, field) if kind != 'create' else codec.dump(self.env[part.model].new({}), name, field) if field.type != 'one2many' else []
                after = codec.aim(field, before, value)
                differs = kind == 'create' or not codec.same(field, before, after)
                shown = ['' if kind == 'create' else codec.show(self.env, name, field, before), codec.show(self.env, name, field, after)]
            if differs and settled.get(f'{record.id}.{name}') != [value, before]:
                lines[name] = {'label': label, 'before': before, 'after': after, 'wanted': value, 'shown': [text or 'Kosong' for text in shown] if kind != 'create' else ['', shown[1] or 'Kosong']}
        asleep = kind == 'write' and part.keys and 'active' in record._fields and not record.active
        name = row.get(part.keys[0]) if part.keys else part.title
        return {'id': record.id or 0, 'kind': 'wake' if asleep else kind, 'label': name if kind == 'create' or asleep or not part.keys else record.display_name or name, 'row': row, 'lines': lines}

    @api.model
    def _settled(self, part):
        """Yang sudah diterapkan tetapi dirapikan ClickERP saat menyimpan, misalnya bentuk nomor telepon. Tidak diusulkan lagi selama nilainya tetap."""
        run = self.env['clickerp.setup.run'].sudo().search([('company_id', '=', self.env.company.id), ('part', '=', part.key), ('undone_at', '=', False)], limit=1)
        return {f"{change['id']}.{name}": [line['wanted'], line['after']] for change in run.changes or [] for name, line in change['lines'].items()}

    @staticmethod
    def _mark(plan):
        """Sidik jari usulan. Yang disetujui harus sama dengan yang diterapkan."""
        return hashlib.sha256(json.dumps([[change['id'], change['kind'], {name: [line['before'], line['after']] for name, line in change['lines'].items()}] for change in plan.changes],
                                         sort_keys=True, default=str).encode()).hexdigest()[:20]

    # ------------------------------------------------------------------ halaman
    @api.model
    def page(self):
        guide = self.env['clickerp.setup.guide']
        if not guide._visible_steps():
            raise AccessError(self.env._('Persiapan dikerjakan administrator dan manajer tiap bagian.'))
        profile, admin = self._mine(), self.env.user.has_group('base.group_system')
        runs = {run.part: run for run in self.env['clickerp.setup.run'].sudo().search([('company_id', '=', self.env.company.id), ('undone_at', '=', False)], order='id')}
        parts = self._parts(profile, runs) if profile or runs else []
        waiting = [part for part in parts if part['changes'] or part['problems'] or part['waits']]
        return {'loaded': bool(profile), 'name': profile.name or '', 'note': profile.note or '', 'admin': admin, 'parts': parts, 'different': len(waiting),
                'ready': sum(part['can_apply'] for part in parts), 'others': [part['title'] for part in waiting if not part['may']],
                'sections': {part['section']: dict(zip(('title', 'icon'), SECTIONS[part['section']], strict=True)) for part in parts}, 'mark': hashlib.sha256(''.join(part['mark'] for part in parts).encode()).hexdigest()[:20]}

    @api.model
    def _parts(self, profile, runs):
        content, everything, result = profile.content or {}, self._reader(), []
        promised = self._promises(content)
        order = list(SECTIONS)
        for part in PARTS.values():
            if part.key not in content and part.key not in runs or not self._installed(part):
                continue
            may = self._may(part)
            if not may and not everything:
                continue
            plan = self._safe_compare(part, content[part.key]['isi'], promised) if part.key in content else Plan([], [], [])
            run = runs.get(part.key)
            result.append({
                'key': part.key, 'section': part.section, 'title': part.title, 'origin': content.get(part.key, {}).get('asal', ''), 'may': may, 'problems': plan.problems, 'waits': plan.waits,
                'mark': self._mark(plan), 'can_apply': bool(may and plan.changes and not plan.problems and not plan.waits),
                'changes': [{'kind': change['kind'], 'label': change['label'], 'lines': [{'label': line['label'], 'before': line['shown'][0], 'after': line['shown'][1]} for line in change['lines'].values()]}
                            for change in plan.changes],
                'run': {'id': run.id, 'who': run.user_id.name, 'when': fields.Datetime.to_string(run.create_date), 'can_undo': may} if run else None})
        return sorted(result, key=lambda row: order.index(row['section']))

    @api.model
    def _safe_compare(self, part, content, promised):
        try:
            with self.env.cr.savepoint(flush=False):
                return self._compare(part, content, promised)
        except AccessError:
            return Plan([], [self.env._('Anda tidak berhak membaca semua data bagian ini.')], [])
        except Exception:  # noqa: BLE001
            _logger.warning('Bagian profil %s tidak bisa dibandingkan', part.key, exc_info=True)
            return Plan([], [self.env._('Bagian ini belum bisa dibandingkan. Isi langsung di halamannya.')], [])

    # ------------------------------------------------------------------ menerapkan
    @api.model
    def apply(self, key, mark):
        """Satu bagian, persis seperti yang tampil saat disetujui."""
        self = self.with_context(clickerp_setup_quiet=True)     # noqa: PLW0642
        problem = self._apply(key, mark)
        if problem:
            raise UserError(problem)
        return self.page()

    @api.model
    def apply_all(self, mark):
        """Semua bagian yang boleh, menurut urutannya. Yang gagal tidak membatalkan yang lain, dan disebut sebabnya."""
        self = self.with_context(clickerp_setup_quiet=True)     # noqa: PLW0642
        if self.page()['mark'] != mark:
            raise UserError(self.env._('Datanya berubah sejak dibandingkan. Periksa lagi usulannya, lalu terapkan.'))
        failed, done = [], 0
        for key, part in PARTS.items():
            if key not in (self._mine().content or {}) or not self._installed(part) or not self._may(part):
                continue
            problem = self._apply(key)
            if problem:
                failed.append(f'{part.title}: {problem}')
            elif problem is None:
                done += 1
        return {**self.page(), 'failed': failed, 'done': done}

    @api.model
    def _apply(self, key, mark=None):
        """'' bila tidak ada yang perlu diubah, None bila berhasil, atau kalimat sebabnya gagal."""
        part, content = PARTS.get(key), self._mine().content or {}
        if not part or key not in content or not self._installed(part):
            return self.env._('Bagian ini tidak ada di profil.')
        if not self._may(part):
            raise AccessError(self.env._('Bagian “%s” diterapkan oleh yang berhak mengubah datanya.', part.title))
        plan = self._safe_compare(part, content[key]['isi'], self._promises(content))
        if mark is not None and self._mark(plan) != mark:
            return self.env._('Datanya berubah sejak dibandingkan. Periksa lagi usulannya, lalu terapkan.')
        if plan.problems or plan.waits:
            return ' '.join([*plan.problems, *plan.waits][:3])
        if not plan.changes:
            return ''
        try:
            with self.env.cr.savepoint():
                changes = self._write_changes(part, plan)
                self.env['clickerp.setup.run'].sudo().create({'company_id': self.env.company.id, 'part': key, 'title': part.title, 'user_id': self.env.uid, 'changes': changes})
        except (UserError, ValidationError) as error:       # termasuk AccessError
            return ' '.join(str(error.args[0] if error.args else error).split())
        except Trouble as trouble:
            return str(trouble)
        except IntegrityError as error:         # syarat di database, dengan kalimat milik modelnya
            table = error.diag.table_name
            model = next((model for model in self.env.registry.values() if model._table == table and not model._abstract), None)
            return ' '.join(str(self.env[model._name if model else 'base']._sql_error_to_message(error)).split())
        except Exception:  # noqa: BLE001
            _logger.warning('Bagian profil %s gagal diterapkan', key, exc_info=True)
            return self.env._('Bagian ini ditolak karena isinya tidak cocok dengan data Anda. Tidak ada yang berubah.')
        return None

    @api.model
    def _write_changes(self, part, plan):
        env, company = self.env, self.env.company
        model = env[part.model].with_company(company).with_context(**part.context)
        records, done = [], []
        for change in plan.changes:
            if part.keys and change['kind'] == 'create':
                records.append(self._create_row(part, model, change['row'], company))
            elif part.keys:
                records.append(model.browse(change['id']))
            else:
                records.append(self._single(part, ensure=True).with_context(**part.context))
        shape = codec.shape(model, (*part.keys, *part.names) if part.names or part.keys else None, part.skip)
        for change, record in zip(plan.changes, records, strict=True):
            if change['kind'] == 'wake':
                record.active = True
            fresh = self._change(part, shape, record, change['row'], 'write', {})['lines']
            stored = {name: codec.to_write(record, name, shape[name], line['after'], company) for name, line in fresh.items() if name not in part.extras}
            if stored:
                record.write(stored)
            for name, line in fresh.items():
                if name in part.extras:
                    part.extras[name].set(record, line['after'])
            if part.save:
                getattr(record, part.save)()
            env.flush_all()
            names = set(fresh) | set(change['lines'])
            result = {}
            for name in names:
                line = fresh.get(name) or change['lines'][name]
                result[name] = {'label': line['label'], 'before': line['before'], 'wanted': line['wanted'], 'after': self._now(part, shape, record, name)}
            done.append({'id': 0 if part.save else record.id, 'kind': change['kind'], 'label': change['label'], 'lines': result})
        return done

    @api.model
    def _now(self, part, shape, record, name):
        if name in part.extras:
            return part.extras[name].get(record)
        return codec.dump(self._single(part) if part.save else record, name, shape[name])

    @api.model
    def _create_row(self, part, model, row, company):
        """Dibuat dengan yang pasti bisa diisi. Sisanya, termasuk rujukan ke baris lain di daftar yang sama, ditulis sesudahnya."""
        values = {'company_id': company.id} if 'company_id' in model._fields else {}
        if part.model == 'res.users':
            values['company_ids'] = [(6, 0, company.ids)]
        for name, value in row.items():
            field = model._fields.get(name)
            if name in part.extras or field.type == 'one2many' and name not in ('line_ids',):
                continue
            try:
                values[name] = codec.to_write(model, name, field, value, company)
            except Trouble:
                if name in part.keys:
                    raise
        return model.create(values)

    # ------------------------------------------------------------------ mengembalikan
    @api.model
    def undo(self, run_id):
        """Nilai sebelumnya ditulis lagi. Yang sudah diubah orang sesudahnya tidak ditimpa, dan yang dibuat diarsipkan, bukan dihapus."""
        self = self.with_context(clickerp_setup_quiet=True)     # noqa: PLW0642
        run = self.env['clickerp.setup.run'].sudo().search([('id', '=', run_id), ('company_id', '=', self.env.company.id), ('undone_at', '=', False)])
        part = PARTS.get(run.part)
        if not run or not part or not self._installed(part):
            raise UserError(self.env._('Penerapan ini sudah dikembalikan.'))
        if not self._may(part):
            raise AccessError(self.env._('Bagian “%s” dikembalikan oleh yang berhak mengubah datanya.', part.title))
        if run != run.search([('company_id', '=', run.company_id.id), ('part', '=', run.part), ('undone_at', '=', False)], limit=1):
            raise UserError(self.env._('Kembalikan dulu penerapan yang lebih baru untuk bagian ini.'))
        kept = []
        for change in reversed(run.changes):
            kept += self._undo_change(part, change)
        run.write({'undone_by_id': self.env.uid, 'undone_at': fields.Datetime.now()})
        return {**self.page(), 'kept': kept}

    @api.model
    def _undo_change(self, part, change):
        env, company, label = self.env, self.env.company, change['label']
        model = env[part.model].with_company(company).with_context(**part.context)
        record = self._single(part, ensure=True) if part.save else model.browse(change['id']).exists()
        if not record:
            return [f'{label}: datanya sudah tidak ada.']
        if change['kind'] == 'create':
            return self._put_away(record, label)
        shape, kept, values = codec.shape(model, tuple(change['lines']), part.skip), [], {}
        for name, line in change['lines'].items():
            if name not in part.extras and name not in shape:
                kept.append(f"{label} · {line['label']}: bukan hak Anda.")
                continue
            now = self._now(part, shape, record, name)
            if now != line['after'] if name in part.extras else not codec.same(shape[name], now, line['after']):
                kept.append(f"{label} · {line['label']}: sudah diubah sesudahnya, jadi dibiarkan.")
            elif name in part.extras:
                part.extras[name].set(record, line['before'])
            else:
                try:
                    values[name] = codec.to_write(record, name, shape[name], line['before'], company)
                except Trouble as trouble:
                    kept.append(f'{label} · {trouble}')
        if values:
            record.write(values)
        if part.save:
            getattr(record, part.save)()
        if change['kind'] == 'wake':
            kept += self._put_away(record, label)
        env.flush_all()
        return kept

    @api.model
    def _put_away(self, record, label):
        try:
            with self.env.cr.savepoint():
                if 'active' in record._fields:
                    record.active = False
                else:
                    record.unlink()
        except Exception:  # noqa: BLE001
            return [self.env._('%s: sudah dipakai, jadi dibiarkan.', label)]
        return []

    # ------------------------------------------------------------------ menyimpan dan contoh
    @api.model
    def example(self):
        self._check_admin()
        with file_open(EXAMPLE) as handle:
            return {'name': 'profil-contoh.json', 'text': handle.read()}

    @api.model
    def _distinct(self, part, records):
        """Satu per pengenal. Milik perusahaan ini didahulukan daripada yang dipakai bersama."""
        seen, kept = set(), records.browse()
        for record in records.sorted(lambda record: not record.company_id) if 'company_id' in records._fields and part.model != 'res.users' else records:
            key = tuple(record[name] for name in part.keys)
            if key not in seen:
                seen.add(key)
                kept += record
        return records & kept

    @api.model
    def export(self):
        """Pilihan yang berlaku sekarang sebagai berkas profil. Tanpa logo, tanpa rahasia, dan tanpa penggajian."""
        self._check_admin()
        env, company, parts, left = self.env, self.env.company, {}, []
        for part in PARTS.values():
            if not self._installed(part) or part.key == 'staff.managers':
                continue
            model = env[part.model].with_company(company)
            if not model.has_access('read'):
                left.append(part.title)
                continue
            shape = codec.shape(model, (*part.keys, *part.names) if part.names or part.keys else None, part.skip)
            if part.keys:
                domain = [('company_id', 'in', (False, company.id))] if 'company_id' in model._fields and part.model != 'res.users' else []
                domain += {'res.users': [('share', '=', False)], 'account.journal': [('type', '=', 'bank')], 'ir.sequence': [('code', 'in', ('sale.order', 'purchase.order'))]}.get(part.model, [])
                records = self._distinct(part, model.search(domain))
            else:
                records = self._single(part)
            rows = [{**{name: codec.dump(record, name, field) for name, field in shape.items() if field.type != 'binary'}, **{name: extra.get(record) for name, extra in part.extras.items()}} for record in records]
            if rows:
                parts[part.key] = {'asal': f'Disalin dari {company.name}', 'isi': rows if part.keys else rows[0]}
        content = {'profil_clickerp': FORMAT, 'nama': company.name, 'catatan': '', 'bagian': parts}
        return {'name': 'profil-perusahaan.json', 'text': json.dumps(content, ensure_ascii=False, indent=2), 'left': left}


class SetupRun(models.Model):
    """Satu bagian yang pernah diterapkan: siapa, kapan, dan nilai sebelumnya."""
    _name = 'clickerp.setup.run'
    _description = 'Riwayat Penerapan Profil'
    _order = 'id desc'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='cascade', index=True)
    part = fields.Char('Bagian', required=True, readonly=True)
    title = fields.Char('Judul', readonly=True)
    user_id = fields.Many2one('res.users', 'Diterapkan Oleh', required=True, readonly=True)
    changes = fields.Json('Perubahan', readonly=True)
    undone_by_id = fields.Many2one('res.users', 'Dikembalikan Oleh', readonly=True)
    undone_at = fields.Datetime('Dikembalikan Pada', readonly=True)        # kosong = masih berlaku
