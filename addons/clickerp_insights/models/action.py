"""Registri tindakan: apa yang bisa dilakukan dari rekomendasi, sifatnya, dan prasyaratnya. Menjalankan dan mencatatnya ada di `run.py`."""
from odoo import fields, models
from odoo.exceptions import AccessError
from odoo.tools import format_date

from ..lib import registry
from ..lib.registry import EXECUTE, NAVIGATE, PREPARE, action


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
    def fill(env, record, values):
        """Lengkapi isian yang boleh dikosongkan pengguna."""
        return values

    @staticmethod
    def check(env, record, values):
        return False


@action('open', level=NAVIGATE, automation='safe')
class Open(Handler):
    @staticmethod
    def run(env, record, values):
        return {'text': env._('Dokumen dibuka'), 'open': form(record), 'light': True}


@action('activity', inputs=[{'name': 'summary', 'type': 'char', 'label': 'Yang harus dilakukan', 'required': True}, {'name': 'date', 'type': 'date', 'label': 'Tenggat', 'required': True},
                            {'name': 'user_id', 'type': 'user', 'label': 'Untuk'}], automation='safe')
class Activity(Handler):
    @staticmethod
    def check(env, record, values):
        return False if hasattr(record, 'activity_schedule') else env._('Dokumen ini tidak mendukung aktivitas.')

    @staticmethod
    def run(env, record, values):
        user = env['res.users'].browse(values.get('user_id') or env.uid)
        record.activity_schedule('mail.mail_activity_data_todo', date_deadline=fields.Date.to_date(values['date']), summary=values['summary'], user_id=user.id)
        return {'text': env._('Aktivitas untuk %(u)s, tenggat %(d)s', u=user.name, d=format_date(env, values['date'], lang_code='id_ID', date_format='d MMM y'))}


@action('assign', inputs=[{'name': 'user_id', 'type': 'user', 'label': 'Penanggung jawab baru', 'required': True}], automation='approval')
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
        if hasattr(record, '_clickerp_assign'):     # modelnya punya aturan pergantian sendiri
            return {'text': record._clickerp_assign(user, env._('Dialihkan dari Insights'))}
        record.with_context(ownership_reason=env._('Dialihkan dari Insights')).write({cls.field(record): user.id})
        return {'text': env._('Dialihkan ke %s', user.name)}


@action('escalate', inputs=[{'name': 'note', 'type': 'char', 'label': 'Alasan', 'required': True}], automation='safe')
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
        record.activity_schedule('mail.mail_activity_data_todo', date_deadline=env.company._clickerp_local_day(), user_id=manager.id, summary=env._('Eskalasi dari %(u)s: %(n)s', u=env.user.name, n=values['note'])[:200])
        return {'text': env._('Diteruskan ke %s', manager.name)}


@action('message', inputs=[{'name': 'channel', 'type': 'choice', 'label': 'Jalur'}], level=PREPARE, version='2', confirm='screen', retry='after')
class Message(Handler):
    """Siapkan draf komunikasi. Pengirimannya ditekan pengguna di layar kirim, dengan aturan layar itu.

    Karena itu membuka draf tidak pernah dihitung berhasil. Hasilnya menyusul dari layar kirimnya."""
    @staticmethod
    def options(env, record):
        """Jalur untuk dokumen ini, urut dari yang diutamakan. Modul lain menambahkan jalurnya."""
        return env['clickerp.insight.action.run']._message_channels(record)

    @classmethod
    def pick(cls, env, record, values):
        options = cls.options(env, record)
        if values.get('channel'):
            return next((c for c in options if c.code == values['channel']), None)
        return next((c for c in options if not c.blocked), options[0] if options else None)

    @classmethod
    def fill(cls, env, record, values):
        channel = cls.pick(env, record, values)
        return {**values, 'channel': channel.code} if channel else values

    @classmethod
    def check(cls, env, record, values):
        channel = cls.pick(env, record, values)
        return channel.blocked if channel else env._('Belum ada jalur pesan untuk dokumen ini, atau Anda tidak berhak memakainya.')

    @classmethod
    def run(cls, env, record, values):
        channel = cls.pick(env, record, values)
        return {'text': env._('Draf dibuka, belum dikirim'), 'open': openable(channel.open(record))}


@action('request_approval', retry='after')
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


@action('workflow', level=EXECUTE, confirm='ask', automation='approval', retry='after')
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
        if not (spec.may(record) if spec.may else record.has_access('write')):
            return env._('Anda tidak berhak mengubah dokumen ini.')
        return spec.ready(record) if spec.ready else False

    @classmethod
    def run(cls, env, record, values):
        spec = cls.spec(record, values)
        result = getattr(record, spec.method)()
        opened = openable(result) if isinstance(result, dict) and result.get('type') else False
        if spec.makes:
            return {'text': env._('Layar “%s” dibuka, belum disimpan', spec.label), 'open': opened}
        short = spec.short(record) if spec.short else False
        if short:
            return {'ok': False, 'text': short, 'changed': True}
        made = ', '.join(link['label'] for link in (result.get('params') or {}).get('links') or [] if link.get('label')) if isinstance(result, dict) else ''
        return {'text': f'{spec.label}: {made}' if made else spec.label, 'open': opened or (form(record) if spec.opens else False)}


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

    # Sifat yang ditetapkan penangannya di kode; hanya ditampilkan.
    level = fields.Selection([(str(k), v) for k, v in registry.LEVELS], 'Tingkat', compute='_compute_nature')
    confirm = fields.Selection(registry.CONFIRMS, 'Konfirmasi', compute='_compute_nature')
    automation = fields.Selection(registry.AUTOMATION, 'Otomasi', compute='_compute_nature', help='Baru keterangan. Belum ada tindakan yang berjalan otomatis dari Insights.')
    retry = fields.Selection(registry.RETRIES, 'Diulang', compute='_compute_nature')
    module = fields.Char('Modul Pemilik', compute='_compute_nature')
    version = fields.Char('Versi', compute='_compute_nature')

    _code = models.Constraint('unique(code)', 'Tindakan ini sudah terdaftar.')

    def _compute_nature(self):
        for rec in self:
            handler = registry.ACTIONS.get(rec.code)
            rec.update({'level': str(handler.level) if handler else False, **{f: getattr(handler, f) if handler else False for f in ('confirm', 'automation', 'retry', 'module', 'version')}})

    def write(self, vals):
        if 'code' in vals and not self.env.su:
            raise AccessError(self.env._('Kode tindakan tidak bisa diganti.'))
        return super().write(vals)

    def _sensitive(self, record, workflow):
        self.ensure_one()
        spec = self._spec(record._name, workflow)
        return self.needs_approval or bool(spec and spec.sensitive)

    def _spec(self, model, workflow):
        """Tombol dokumen di balik tindakan ini, atau None."""
        return registry.WORKFLOWS.get((model, workflow)) if self.code == 'workflow' else None

    def _blocked(self, env, record, workflow, values=None):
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
        return handler.check(env, record, {**(values or {}), 'workflow': workflow}) or False
