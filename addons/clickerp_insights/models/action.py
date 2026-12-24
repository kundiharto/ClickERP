"""Registri tindakan. Setiap tindakan diperiksa izinnya, kondisinya, dan prasyaratnya tepat sebelum dijalankan, lalu dicatat.

Tindakan sensitif tidak pernah berjalan langsung: ia menunggu gerbang persetujuan. Bila gerbangnya tidak ada, tindakannya ditolak."""
import hashlib
import json
import logging
from datetime import timedelta

from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from ..lib import registry
from ..lib.guard import is_system, system
from ..lib.registry import action

_logger = logging.getLogger(__name__)
FINAL = ('done', 'failed', 'refused', 'cancelled')


def form(record):
    return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'views': [[False, 'form']], 'target': 'current'}


def openable(result):
    """Aksi jendela dari pemanggilan langsung belum membawa daftar tampilannya."""
    if isinstance(result, dict) and result.get('type') == 'ir.actions.act_window' and not result.get('views'):
        result = {**result, 'views': [[False, mode] for mode in (result.get('view_mode') or 'form').split(',')]}
    return result


# ---------------------------------------------------------------------- penangan
class Handler:
    """`check` mengembalikan alasan tidak bisa, atau False. `run` mengembalikan {'text', 'open'}."""

    @staticmethod
    def check(env, record, values):
        return False


@action('open')
class Open(Handler):
    @staticmethod
    def run(env, record, values):
        return {'text': env._('Dokumen dibuka'), 'open': form(record), 'light': True}


@action('activity', inputs=[{'name': 'summary', 'type': 'char', 'label': 'Yang harus dilakukan', 'required': True}, {'name': 'date', 'type': 'date', 'label': 'Tenggat', 'required': True},
                            {'name': 'user_id', 'type': 'user', 'label': 'Untuk'}])
class Activity(Handler):
    @staticmethod
    def check(env, record, values):
        return False if hasattr(record, 'activity_schedule') else env._('Dokumen ini tidak mendukung aktivitas.')

    @staticmethod
    def run(env, record, values):
        user = env['res.users'].browse(values.get('user_id') or env.uid)
        record.activity_schedule('mail.mail_activity_data_todo', date_deadline=fields.Date.to_date(values['date']), summary=values['summary'], user_id=user.id)
        return {'text': env._('Aktivitas untuk %(u)s, tenggat %(d)s', u=user.name, d=format_date(env, values['date'], lang_code='id_ID', date_format='d MMM y'))}


@action('assign', inputs=[{'name': 'user_id', 'type': 'user', 'label': 'Penanggung jawab baru', 'required': True}])
class Assign(Handler):
    @staticmethod
    def field(record):
        return next((f for f in ('owner_id', 'user_id', 'assignee_id') if f in record._fields and record._fields[f].comodel_name == 'res.users' and not record._fields[f].readonly), False)

    @classmethod
    def check(cls, env, record, values):
        if not cls.field(record):
            return env._('Penanggung jawab dokumen ini tidak bisa diganti dari sini.')
        return False if record.has_access('write') else env._('Anda tidak berhak mengubah dokumen ini.')

    @classmethod
    def run(cls, env, record, values):
        user = env['res.users'].browse(values['user_id'])
        record.write({cls.field(record): user.id})
        return {'text': env._('Dialihkan ke %s', user.name)}


@action('escalate', inputs=[{'name': 'note', 'type': 'char', 'label': 'Alasan', 'required': True}])
class Escalate(Handler):
    """Minta bantuan atasan lewat aktivitas. Tidak mengubah dokumennya."""
    @staticmethod
    def check(env, record, values):
        if not hasattr(record, 'activity_schedule'):
            return env._('Dokumen ini tidak mendukung aktivitas.')
        engine = env['clickerp.insight.engine'].sudo()
        managers = engine._managers(env.user)
        if not managers:
            return env._('Atasan Anda belum diisi di data karyawan.')
        return False if any(engine._as_user(record, m).has_access('read') for m in managers) else env._('Atasan Anda tidak punya akses ke dokumen ini.')

    @staticmethod
    def run(env, record, values):
        engine = env['clickerp.insight.engine'].sudo()
        manager = next(m for m in engine._managers(env.user) if engine._as_user(record, m).has_access('read'))
        record.activity_schedule('mail.mail_activity_data_todo', date_deadline=fields.Date.today(), user_id=manager.id, summary=env._('Eskalasi dari %(u)s: %(n)s', u=env.user.name, n=values['note'])[:200])
        return {'text': env._('Diteruskan ke %s', manager.name)}


@action('message')
class Message(Handler):
    """Siapkan draf komunikasi. Pengirimannya tetap ditekan pengguna di layar kirim, dengan aturan layar itu."""
    @staticmethod
    def options(env, record):
        """[(nama, fn(dokumen) → aksi)]. Modul lain menambahkan salurannya."""
        return env['clickerp.insight.action.run']._message_channels(record)

    @classmethod
    def check(cls, env, record, values):
        return False if cls.options(env, record) else env._('Belum ada saluran pesan untuk dokumen ini, atau Anda tidak berhak memakainya.')

    @classmethod
    def run(cls, env, record, values):
        name, compose = cls.options(env, record)[0]
        return {'text': env._('Draf %s dibuka, belum terkirim', name), 'open': openable(compose(record))}


@action('request_approval')
class RequestApproval(Handler):
    @staticmethod
    def check(env, record, values):
        if not hasattr(record, 'action_request_approval'):
            return env._('Dokumen ini tidak memakai persetujuan.')
        if not record._approval_gate():
            return env._('Gerbang persetujuan untuk dokumen ini belum diaktifkan.')
        return env._('Persetujuannya sudah berjalan.') if record._approval_state() in ('pending', 'approved') else False

    @staticmethod
    def run(env, record, values):
        return {'text': env._('Persetujuan diminta'), 'open': openable(record.action_request_approval())}


@action('workflow')
class WorkflowButton(Handler):
    """Tombol dokumen dari daftar yang diizinkan. Metode di luar daftar tidak bisa dipanggil."""
    @staticmethod
    def spec(record, values):
        return registry.WORKFLOWS.get((record._name, values.get('workflow')))

    @classmethod
    def check(cls, env, record, values):
        spec = cls.spec(record, values)
        if not spec:
            return env._('Tombol ini tidak ada dalam daftar yang diizinkan.')
        if not record.has_access('write'):
            return env._('Anda tidak berhak mengubah dokumen ini.')
        return spec.ready(record) if spec.ready else False

    @classmethod
    def run(cls, env, record, values):
        spec = cls.spec(record, values)
        result = getattr(record, spec.method)()
        return {'text': spec.label, 'open': openable(result) if isinstance(result, dict) and result.get('type') else False}


class InsightAction(models.Model):
    _name = 'clickerp.insight.action'
    _description = 'Tindakan Rekomendasi'
    _order = 'sequence, id'

    name = fields.Char('Tindakan', required=True)
    code = fields.Char('Kode', required=True, readonly=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean('Diizinkan', default=True)
    description = fields.Char('Yang Terjadi')
    icon = fields.Char('Ikon', default='arrow-right')
    group_id = fields.Many2one('res.groups', 'Hanya untuk Kelompok', help='Kosong berarti semua penerima, sepanjang ia berhak atas dokumennya.')
    needs_approval = fields.Boolean('Selalu Perlu Persetujuan', help='Tombol dokumen yang sensitif selalu perlu persetujuan, walau pilihan ini mati.')

    _code = models.Constraint('unique(code)', 'Tindakan ini sudah terdaftar.')

    def write(self, vals):
        if 'code' in vals and not self.env.su:
            raise AccessError(self.env._('Kode tindakan tidak bisa diganti.'))
        return super().write(vals)

    def _sensitive(self, record, workflow):
        self.ensure_one()
        spec = registry.WORKFLOWS.get((record._name, workflow)) if self.code == 'workflow' else None
        return self.needs_approval or bool(spec and spec.sensitive)

    def _blocked(self, env, record, workflow):
        """Alasan tindakan ini tidak tersedia bagi pemilik `env`, atau False."""
        self.ensure_one()
        handler = registry.ACTIONS.get(self.code)
        if not handler or not self.active:
            return env._('Tindakan ini dimatikan administrator.')
        if self.group_id and self.group_id not in env.user.sudo().all_group_ids:
            return env._('Khusus untuk %s.', self.group_id.name)
        if not record.has_access('read'):
            return env._('Anda tidak berhak membaca dokumen ini.')
        if handler.models and record._name not in handler.models:
            return env._('Tidak tersedia untuk dokumen ini.')
        return handler.check(env, record, {'workflow': workflow}) or False


class InsightActionRun(models.Model):
    _name = 'clickerp.insight.action.run'
    _description = 'Tindakan yang Dijalankan'
    _order = 'id desc'

    name = fields.Char('Tindakan', required=True, readonly=True)
    insight_id = fields.Many2one('clickerp.insight', 'Rekomendasi', required=True, readonly=True, index=True, ondelete='cascade')
    action_id = fields.Many2one('clickerp.insight.action', 'Jenis', required=True, readonly=True, ondelete='restrict')
    workflow = fields.Char(readonly=True)
    user_id = fields.Many2one('res.users', 'Oleh', required=True, readonly=True, index=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True, index=True)
    res_model = fields.Char('Model', required=True, readonly=True)
    res_id = fields.Many2oneReference('Dokumen', model_field='res_model', required=True, readonly=True)
    res_name = fields.Char('Nama Dokumen', readonly=True)
    values = fields.Json('Isian', readonly=True)
    state = fields.Selection([('waiting', 'Menunggu Persetujuan'), ('done', 'Berhasil'), ('failed', 'Gagal'), ('refused', 'Ditolak'), ('cancelled', 'Dibatalkan')], 'Hasil', required=True, readonly=True, index=True)
    result = fields.Char('Keterangan', readonly=True)
    approved_by = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, ondelete='set null')
    requested_at = fields.Datetime('Diminta', default=fields.Datetime.now, readonly=True)
    finished_at = fields.Datetime('Selesai', readonly=True)
    idempotency_key = fields.Char('Kunci Unik', required=True, readonly=True)

    # Permintaan yang gagal atau ditolak boleh diulang; yang berhasil atau masih menunggu tidak.
    _once = models.UniqueIndex("(idempotency_key) WHERE state IN ('waiting', 'done')", 'Tindakan yang sama sudah dijalankan.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_system(self.env):
            raise AccessError(self.env._('Tindakan dijalankan dari rekomendasinya.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_system(self.env) or any(r.state in FINAL for r in self):
            raise AccessError(self.env._('Catatan tindakan tidak dapat diubah.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Catatan tindakan tidak dapat dihapus.'))

    # ------------------------------------------------------------------ saluran dan gerbang (diisi modul penghubung)
    @api.model
    def _message_channels(self, record):
        return []

    def _submit_for_approval(self):
        raise UserError(self.env._('Tindakan ini perlu persetujuan, tetapi gerbang persetujuannya belum terpasang.'))

    # ------------------------------------------------------------------ isian
    @api.model
    def _clean(self, env, handler, values, workflow):
        """Hanya isian yang dikenal, dengan tipe yang benar."""
        if not isinstance(values or {}, dict) or set(values or {}) - {i['name'] for i in handler.inputs}:
            raise UserError(env._('Isian tindakan tidak dikenal.'))
        out = {}
        for spec in handler.inputs:
            value = (values or {}).get(spec['name'])
            if value in (None, '', False):
                if spec.get('required'):
                    raise UserError(env._('Isi “%s” terlebih dahulu.', spec['label']))
                continue
            if spec['type'] == 'char':
                if not isinstance(value, str) or not value.strip():
                    raise UserError(env._('“%s” harus berupa teks.', spec['label']))
                value = value.strip()[:200]
            elif spec['type'] == 'date':
                try:
                    value = fields.Date.to_string(fields.Date.to_date(value))
                except (TypeError, ValueError) as error:
                    raise UserError(env._('“%s” harus berupa tanggal.', spec['label'])) from error
            elif spec['type'] == 'user':
                user = env['res.users'].sudo().browse(value).exists() if isinstance(value, int) and not isinstance(value, bool) else env['res.users']
                if not user or user.share or not user.active or not user.company_ids & env.user.sudo().company_ids:
                    raise UserError(env._('“%s” harus pengguna internal yang aktif.', spec['label']))
            out[spec['name']] = value
        return {**out, **({'workflow': workflow} if handler.code == 'workflow' else {})}

    # ------------------------------------------------------------------ menjalankan
    @api.model
    def execute(self, insight_id, code, values=None, key=None):
        """Jalankan satu tindakan sebagai pengguna yang menekannya. → {'ok', 'state', 'message', 'open'}

        `key` dari layar mencegah klik ganda; tanpa itu, isian yang sama pada rekomendasi yang sama dianggap permintaan yang sama."""
        _, insight = self.env._, self.env['clickerp.insight.engine']._check_row(insight_id)
        if insight.user_id != self.env.user:
            raise AccessError(_('Tindakan hanya bisa dijalankan oleh penerima rekomendasinya.'))
        act = self.env['clickerp.insight.action'].sudo().search([('code', '=', code)], limit=1)
        if not act or act not in insight.action_id | insight.alternative_ids | self._always(insight):
            raise UserError(_('Tindakan ini tidak tersedia untuk rekomendasi ini.'))
        handler = registry.ACTIONS[act.code]
        values = self._clean(self.env, handler, values, insight.workflow)
        digest = hashlib.sha256(json.dumps([insight.id, code, values, key if isinstance(key, str) else ''], sort_keys=True).encode()).hexdigest()
        done = self.sudo().search([('idempotency_key', '=', digest), ('state', 'in', ('waiting', 'done'))], limit=1)
        if done:
            return {'ok': True, 'state': done.state, 'message': done.result or done.name, 'open': False, 'repeat': True}
        record = self._target(insight)
        self._guard(insight, act, record)
        label = registry.WORKFLOWS[record._name, insight.workflow].label if code == 'workflow' else act.name
        vals = {'name': label, 'insight_id': insight.id, 'action_id': act.id, 'workflow': insight.workflow if code == 'workflow' else False, 'user_id': self.env.uid, 'company_id': insight.company_id.id,
                'res_model': insight.res_model, 'res_id': insight.res_id, 'res_name': insight.res_name, 'values': values, 'idempotency_key': digest}
        if act._sensitive(record, insight.workflow):
            run = self._create_once({**vals, 'state': 'waiting', 'result': _('Menunggu persetujuan')})
            opened = run.with_env(self.env)._submit_for_approval()
            insight._move('actioned', _('Menunggu persetujuan: %s', label))
            self.env['clickerp.insight.log']._add(insight, 'action', _('%s diajukan untuk disetujui', label), {'run': run.id})
            return {'ok': True, 'state': 'waiting', 'message': _('Diajukan. Tindakan berjalan setelah disetujui.'), 'open': opened or False}
        outcome = self._perform(handler, record, values)
        run = self._create_once({**vals, 'state': 'done' if outcome['ok'] else 'failed', 'result': outcome['text'], 'finished_at': fields.Datetime.now()})
        self._after(insight, run, outcome)
        return {'ok': outcome['ok'], 'state': run.state, 'message': outcome['text'], 'open': outcome.get('open') or False}

    @api.model
    def _always(self, insight):
        """Membuka dokumen tidak pernah perlu didaftarkan."""
        return self.env['clickerp.insight.action'].sudo().search([('code', '=', 'open')], limit=1) if insight.res_id else self.env['clickerp.insight.action']

    @api.model
    def _create_once(self, vals):
        try:
            with self.env.cr.savepoint():
                return system(self.sudo()).create(vals)
        except UniqueViolation as error:
            raise UserError(self.env._('Tindakan yang sama sedang diproses. Muat ulang rekomendasinya.')) from error

    @api.model
    def _target(self, insight):
        record = self.env[insight.res_model].browse(insight.res_id).exists() if insight.res_id and insight.res_model in self.env else None
        if not record:
            raise UserError(self.env._('Dokumennya sudah tidak ada.'))
        record.check_access('read')
        return record

    @api.model
    def _guard(self, insight, act, record):
        """Periksa ulang tepat sebelum berjalan: rekomendasi masih berlaku, kondisinya masih ada, izin dan prasyaratnya terpenuhi."""
        _ = self.env._
        if insight.active:
            self.env['clickerp.insight.engine'].sudo()._recheck(insight)
        if not insight.active and act.code != 'open':
            raise UserError(_('Kondisinya sudah berubah (%s), jadi tindakan ini tidak dijalankan.', insight.close_reason or _('selesai')))
        reason = act._blocked(self.env, record, insight.workflow)
        if reason:
            raise UserError(reason)

    @api.model
    def _perform(self, handler, record, values):
        """Jalankan dalam savepoint. Bila gagal, perubahannya batal seluruhnya tetapi kegagalannya tetap tercatat."""
        try:
            with self.env.cr.savepoint():
                outcome = handler.run(record.env, record, values)
                record.env.flush_all()
            return {'ok': True, **outcome}
        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            raise
        except (UserError, AccessError) as error:
            text = str(error)
        except Exception as error:  # pylint: disable=broad-except
            _logger.exception('Tindakan %s gagal pada %s', handler.code, record)
            text = self.env._('Terjadi galat: %s', type(error).__name__)
        self.env.invalidate_all()
        return {'ok': False, 'text': text}

    @api.model
    def _after(self, insight, run, outcome):
        Log = self.env['clickerp.insight.log']
        Log._add(insight, 'action', run.name + (f': {outcome["text"]}' if outcome['text'] != run.name else '') if outcome['ok'] else self.env._('%(a)s gagal: %(r)s', a=run.name, r=outcome['text']), {'run': run.id})
        if not outcome['ok']:
            return
        if outcome.get('light'):
            insight.filtered(lambda i: i.state == 'new')._move('seen')
        elif insight.active:
            insight._move('actioned', run.name)
            self.env['clickerp.insight.engine'].sudo()._recheck(insight)

    # ------------------------------------------------------------------ setelah diputuskan
    def _decided(self, approved, decider):
        """Dipanggil gerbang persetujuan. Dijalankan dengan hak pemohon, bukan penyetuju, dan semua syaratnya diperiksa ulang."""
        self.ensure_one()
        run, now, _ = system(self.sudo()), fields.Datetime.now(), self.env._
        if run.state != 'waiting':
            return
        insight, Log = run.insight_id, self.env['clickerp.insight.log']
        if not approved:
            run.write({'state': 'refused', 'result': _('Ditolak %s', decider.name), 'finished_at': now, 'approved_by': decider.id})
            Log._add(insight, 'action', _('%(a)s ditolak %(u)s', a=run.name, u=decider.name), {'run': run.id})
            insight.filtered('active')._move('new', _('Tindakannya ditolak'))
            return
        user = run.user_id
        env = self.env(user=user.id, su=False, context={'allowed_company_ids': user.company_ids.ids, 'lang': user.lang, 'tz': user.tz})
        me = env['clickerp.insight.action.run']
        try:
            if not user.active:
                raise UserError(_('Akun pemohonnya sudah tidak aktif.'))
            record = me._target(insight)
            me._guard(insight, run.action_id, record)
            outcome = me._perform(registry.ACTIONS[run.action_id.code], record, run.values or {})
        except (UserError, AccessError) as error:
            outcome = {'ok': False, 'text': str(error)}
        run.write({'state': 'done' if outcome['ok'] else 'failed', 'result': outcome['text'], 'finished_at': now, 'approved_by': decider.id})
        self._after(insight, run, outcome)
        if not outcome['ok']:
            insight.filtered('active')._move('new', _('Tindakan yang disetujui tidak bisa dijalankan'))

    def _cancelled(self, user):
        """Permintaan persetujuannya dibatalkan sebelum diputuskan."""
        for run in system(self.sudo()).filtered(lambda r: r.state == 'waiting'):
            run.write({'state': 'cancelled', 'result': self.env._('Dibatalkan %s', user.name), 'finished_at': fields.Datetime.now()})
            self.env['clickerp.insight.log']._add(run.insight_id, 'action', self.env._('%(a)s dibatalkan %(u)s', a=run.name, u=user.name), {'run': run.id})
            run.insight_id.filtered('active')._move('new', self.env._('Tindakannya dibatalkan'))

    @api.model
    def _default_values(self, insight, code):
        """Isian awal supaya pengguna cukup menekan satu tombol."""
        due = fields.Date.today() + timedelta(days={'now': 0, 'soon': 1, 'week': 3}.get(insight.urgency, 7))
        return {'activity': {'summary': (insight.guidance or insight.title or '')[:200], 'date': fields.Date.to_string(due), 'user_id': self.env.uid},
                'escalate': {'note': insight.title}}.get(code, {})
