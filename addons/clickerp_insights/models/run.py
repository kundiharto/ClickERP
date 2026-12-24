"""Gerbang dan catatan tindakan. Semua tindakan dari rekomendasi lewat `execute`, dan semua perubahan statusnya lewat `_progress`.

Tindakan sensitif tidak pernah berjalan langsung: ia menunggu gerbang persetujuan. Bila gerbangnya tidak ada, tindakannya ditolak.
Membuka layar kirim bukan keberhasilan. Statusnya baru berhasil setelah sistem yang mengirim mengabarkannya."""
import hashlib
import json
import logging
from datetime import timedelta

from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.sql_db import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from ..lib import registry
from ..lib.guard import is_system, system

_logger = logging.getLogger(__name__)
STATES = [('prepared', 'Disiapkan'), ('confirm', 'Menunggu Konfirmasi'), ('waiting', 'Menunggu Persetujuan'), ('queued', 'Antre'), ('running', 'Berjalan'), ('done', 'Berhasil'), ('failed', 'Gagal'),
          ('refused', 'Ditolak'), ('cancelled', 'Dibatalkan'), ('expired', 'Kedaluwarsa'), ('blocked', 'Tertahan')]
DRAFT = ('prepared', 'confirm')             # belum ada yang keluar; boleh dibuka lagi
BUSY = ('waiting', 'queued', 'running')     # sudah diputuskan pengguna, hasilnya belum ada
OPEN = DRAFT + BUSY
FINAL = ('done', 'failed', 'refused', 'cancelled', 'expired', 'blocked')


class InsightActionRun(models.Model):
    _name = 'clickerp.insight.action.run'
    _description = 'Tindakan yang Dijalankan'
    _order = 'id desc'

    name = fields.Char('Tindakan', required=True, readonly=True)
    insight_id = fields.Many2one('clickerp.insight', 'Rekomendasi', required=True, readonly=True, index=True, ondelete='cascade')
    action_id = fields.Many2one('clickerp.insight.action', 'Jenis', required=True, readonly=True, ondelete='restrict')
    version = fields.Char('Versi Tindakan', readonly=True)
    level = fields.Selection([(str(k), v) for k, v in registry.LEVELS], 'Tingkat', readonly=True)
    workflow = fields.Char(readonly=True)
    channel = fields.Char('Jalur', readonly=True)
    user_id = fields.Many2one('res.users', 'Oleh', required=True, readonly=True, index=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True, index=True)
    res_model = fields.Char('Model', required=True, readonly=True)
    res_id = fields.Many2oneReference('Dokumen', model_field='res_model', required=True, readonly=True)
    res_name = fields.Char('Nama Dokumen', readonly=True)
    values = fields.Json('Isian', readonly=True)
    state = fields.Selection(STATES, 'Hasil', required=True, readonly=True, index=True)
    result = fields.Char('Keterangan', readonly=True)
    approved_by = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, ondelete='set null')
    requested_at = fields.Datetime('Diminta', default=fields.Datetime.now, readonly=True)
    checked_at = fields.Datetime('Data Diperiksa', readonly=True, help='Saat kondisi, izin, dan prasyaratnya terakhir diperiksa ulang sebelum tindakan ini berjalan.')
    finished_at = fields.Datetime('Selesai', readonly=True)
    idempotency_key = fields.Char('Kunci Unik', required=True, readonly=True)

    # Yang gagal, ditolak, atau tertahan boleh diulang; yang berhasil atau masih berjalan tidak.
    _once = models.UniqueIndex("(idempotency_key) WHERE state IN ('prepared', 'confirm', 'waiting', 'queued', 'running', 'done')", 'Tindakan yang sama sudah dijalankan.')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_system(self.env):
            raise AccessError(self.env._('Tindakan dijalankan dari rekomendasinya.'))
        return super().create(vals_list)

    def write(self, vals):
        """Catatan yang sudah selesai terkunci. Koreksinya hanya dua, keduanya kabar dari pengirimnya: yang dilaporkan berhasil ternyata gagal, dan yang gagal dikirim ulang oleh antreannya sendiri."""
        correction = (vals.get('state') in ('failed', 'queued') and set(vals) <= {'state', 'result', 'finished_at'}) and {'failed': 'done', 'queued': 'failed'}[vals['state']]
        if not is_system(self.env) or any(r.state in FINAL and r.state != correction for r in self):
            raise AccessError(self.env._('Catatan tindakan tidak dapat diubah.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Catatan tindakan tidak dapat dihapus.'))

    # ------------------------------------------------------------------ jalur pesan dan gerbang (diisi modul penghubung)
    @api.model
    def _message_channels(self, record):
        """Daftar registry.Channel untuk satu dokumen, dengan hak pengguna."""
        return []

    def _submit_for_approval(self):
        raise UserError(self.env._('Tindakan ini perlu persetujuan, tetapi gerbang persetujuannya belum terpasang.'))

    def _attach(self, opened):
        """Titipkan nomor catatan ini ke layar kirim, supaya hasil kirimnya kembali ke sini. Layar penerimanya wajib memeriksa lagi lewat `_claim`."""
        self.ensure_one()
        return {**opened, 'context': {**(opened.get('context') or {}), 'insight_run_id': self.id}} if isinstance(opened, dict) and opened.get('type') == 'ir.actions.act_window' else opened

    @api.model
    def _claim(self, run_id, model, res_id):
        """Catatan yang memang milik pengguna ini dan dokumen ini, atau kosong. Nomornya bisa datang dari layar, jadi tidak pernah dipercaya begitu saja."""
        run = self.sudo().browse(run_id).exists() if isinstance(run_id, int) and not isinstance(run_id, bool) else self.sudo().browse()
        return run if run and run.user_id == self.env.user and (run.res_model, run.res_id) == (model, res_id) else run.browse()

    def _stale(self):
        """Dipanggil layar kirim tepat sebelum mengirim. → alasan pesannya tidak boleh keluar lagi, atau False."""
        self.ensure_one()
        run, _ = self.sudo(), self.env._
        if run.state in BUSY or run.state == 'done':
            return _('Pesan untuk rekomendasi ini sudah dikirim dari layar lain.')
        if run.state in DRAFT:
            try:
                insight = run.insight_id
                self._guard(insight, run.action_id, self._target(insight), run.values)
            except (UserError, AccessError) as error:
                run._progress('blocked', str(error))
                return str(error)
            system(run).checked_at = fields.Datetime.now()
            return False
        return run.result or _('Rekomendasinya sudah ditutup.')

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
            if spec['type'] in ('char', 'choice'):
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

    # ------------------------------------------------------------------ gerbang
    @api.model
    def execute(self, insight_id, code, values=None, key=None, confirmed=False):
        """Jalankan satu tindakan sebagai pengguna yang menekannya. → {'ok', 'state', 'message', 'open', 'run'}

        `key` dari layar mencegah klik ganda; tanpa itu, isian yang sama pada rekomendasi yang sama dianggap permintaan yang sama.
        Kondisi, izin, atau prasyarat yang tidak terpenuhi dicatat sebagai Tertahan dan dikembalikan beserta alasannya. Permintaan yang tidak sah tetap berupa galat.
        `state` 'ask' berarti belum ada yang berjalan: tanyakan `message` kepada pengguna, lalu panggil lagi dengan `confirmed`."""
        _, insight = self.env._, self.env['clickerp.insight.engine']._check_row(insight_id)
        if insight.user_id != self.env.user:
            raise AccessError(_('Tindakan hanya bisa dijalankan oleh penerima rekomendasinya.'))
        act = self.env['clickerp.insight.action'].sudo().search([('code', '=', code)], limit=1)
        if not act or act not in insight.action_id | insight.alternative_ids | self._always(insight):
            raise UserError(_('Tindakan ini tidak tersedia untuk rekomendasi ini.'))
        handler = registry.ACTIONS[act.code]
        if handler.level >= registry.AUTOMATIC:
            raise UserError(_('Tindakan ini hanya untuk mesin otomasi dan tidak bisa dijalankan dari rekomendasi.'))
        values, record, reason = self._clean(self.env, handler, values, insight.workflow), None, False
        try:
            record = self._target(insight)
            values = handler.fill(self.env, record, values)
        except (UserError, AccessError) as error:
            reason = str(error)
        digest = hashlib.sha256(json.dumps([insight.id, code, values, key if isinstance(key, str) else ''], sort_keys=True).encode()).hexdigest()
        previous = self._previous(insight, act, handler, values, digest)
        if previous.state in BUSY or previous.state == 'done':
            return {'ok': True, 'state': previous.state, 'message': previous.result or previous.name, 'open': False, 'repeat': True, 'run': previous.id}
        spec, now = act._spec(insight.res_model, insight.workflow), fields.Datetime.now()
        vals = {'name': self._label(act, spec, record, values), 'insight_id': insight.id, 'action_id': act.id, 'version': spec.version if spec else handler.version,
                'level': str(registry.PREPARE if spec and (spec.opens or spec.makes) else handler.level), 'workflow': insight.workflow if code == 'workflow' else False, 'channel': values.get('channel') or False,
                'user_id': self.env.uid, 'company_id': insight.company_id.id, 'res_model': insight.res_model, 'res_id': insight.res_id, 'res_name': insight.res_name, 'values': values,
                'idempotency_key': digest, 'checked_at': now}
        if not reason:
            try:
                self._guard(insight, act, record, values)
            except (UserError, AccessError) as error:
                reason = str(error)
        if previous.state == 'done':        # pemeriksaan ulang menemukan layarnya sudah disimpan
            return {'ok': True, 'state': 'done', 'message': previous.result or previous.name, 'open': False, 'repeat': True, 'run': previous.id}
        if reason:
            return self._refuse(insight, previous, vals, reason)
        if spec and spec.makes:
            vals['values'] = {**values, 'known': self._made(spec, record).ids}
        if act._sensitive(record, insight.workflow) and not previous.approved_by:
            run = self._create_once({**vals, 'state': 'waiting', 'result': _('Menunggu persetujuan')})
            opened = run.with_env(self.env)._submit_for_approval()
            self._log(run, _('%s diajukan untuk disetujui', run.name))
            return {'ok': True, 'state': 'waiting', 'message': _('Diajukan. Tindakan berjalan setelah disetujui.'), 'open': opened or False, 'run': run.id}
        question = spec.ask(record) if spec and spec.ask else False
        if question and confirmed is not True:
            return {'ok': False, 'state': 'ask', 'message': question, 'open': False, 'run': False}
        if self._on_screen(handler, spec):
            return self._prepare(insight, handler, record, values, previous, vals)
        outcome = self._perform(handler, record, values)
        run = self._create_once({**vals, 'state': 'done' if outcome['ok'] else 'failed', 'result': outcome['text'], 'finished_at': fields.Datetime.now()})
        self._log(run)
        if outcome['ok']:
            run._settle(light=outcome.get('light'))
        elif outcome.get('changed'):
            self.env['clickerp.insight.engine'].sudo()._recheck(insight.sudo())     # tujuannya belum tercapai, tetapi datanya sudah berubah
        return {'ok': outcome['ok'], 'state': run.state, 'message': outcome['text'], 'open': outcome.get('open') or False, 'run': run.id}

    @api.model
    def _label(self, act, spec, record, values):
        if spec:
            return spec.label
        channel = next((c for c in self._message_channels(record) if c.code == values.get('channel')), None) if record and values.get('channel') else None
        return self.env._('Pesan %s', channel.name) if channel else act.name

    @api.model
    def _previous(self, insight, act, handler, values, digest):
        """Catatan yang menjawab permintaan ini tanpa mengulangnya: permintaan yang persis sama, yang sejenis dan masih berjalan, atau draf yang belum dikirim."""
        runs = self.sudo().search([('insight_id', '=', insight.id), ('action_id', '=', act.id), ('state', 'in', [*OPEN, 'done'])])
        same = runs.filtered(lambda r: r.idempotency_key == digest)
        if not same and handler.retry == 'after':
            same = runs.filtered(lambda r: r.state in OPEN and (r.channel or '') == values.get('channel', '') and (r.workflow or '') == (values.get('workflow') or ''))
        return same[:1]

    @api.model
    def _prepare(self, insight, handler, record, values, draft, vals):
        """Buka layar kirim dan catat sebagai menunggu konfirmasi. Draf yang belum dikirim dipakai lagi, bukan dibuat ganda."""
        run = draft or self._create_once({**vals, 'state': 'confirm'})
        outcome = self._perform(handler, record, values)
        if not outcome['ok']:
            run._progress('failed', outcome['text'])
            return {'ok': False, 'state': 'failed', 'message': outcome['text'], 'open': False, 'run': run.id}
        system(run).write({'checked_at': vals['checked_at'], **({} if run.state == 'prepared' else {'result': outcome['text']})})
        if not draft:
            self._log(run)
        insight.filtered(lambda i: i.state == 'new')._move('seen')
        return {'ok': True, 'state': run.state, 'message': outcome['text'], 'open': run.with_env(self.env)._attach(outcome['open']), 'run': run.id, **({'repeat': True} if draft else {})}

    @api.model
    def _refuse(self, insight, draft, vals, reason):
        """Catat alasannya. Alasan yang sama berturut-turut cukup dicatat sekali."""
        run = draft or self.sudo().search([('insight_id', '=', insight.id), ('action_id', '=', vals['action_id'])], limit=1)
        if draft:
            run._progress('blocked', reason)
        elif not (run.state == 'blocked' and run.result == reason[:500] and run.channel == vals['channel']):
            run = self._create_once({**vals, 'state': 'blocked', 'result': reason[:500], 'finished_at': fields.Datetime.now()})
            self._log(run)
        return {'ok': False, 'state': 'blocked', 'message': reason, 'open': False, 'run': run.id}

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
    def _guard(self, insight, act, record, values=None):
        """Periksa ulang tepat sebelum berjalan: rekomendasi masih berlaku, kondisinya masih ada, izin dan prasyaratnya terpenuhi."""
        _ = self.env._
        if insight.active:
            self.env['clickerp.insight.engine'].sudo()._recheck(insight)
        if not insight.active and act.code != 'open':
            raise UserError(_('Kondisinya sudah berubah (%s), jadi tindakan ini tidak dijalankan.', insight.close_reason or _('selesai')))
        reason = act._blocked(self.env, record, insight.workflow, values)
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

    # ------------------------------------------------------------------ status sesudahnya
    @api.model
    def _log(self, run, text=None):
        """Garis waktu rekomendasinya."""
        if not text:
            why = run.result if run.result and run.result != run.name else ''
            text = {'failed': self.env._('%s gagal', run.name), 'blocked': self.env._('%s tertahan', run.name)}.get(run.state, run.name) + (f': {why}' if why else '')
        self.env['clickerp.insight.log']._add(run.insight_id, 'action', text, {'run': run.id})

    def _progress(self, state, result=False, decider=None):
        """Satu-satunya jalan mengubah status sesudah catatannya dibuat. Kabar yang berulang atau terlambat tidak mengubah apa pun. → True bila berubah."""
        changed = False
        for run in system(self.sudo()):
            before = run.state
            if before in FINAL and not (before == 'done' and state == 'failed') or before == state and (run.result or '') == (result or '')[:500]:
                continue
            run.write({'state': state, 'result': (result or '')[:500] or False, **({'finished_at': fields.Datetime.now()} if state in FINAL else {}), **({'approved_by': decider.id} if decider else {})})
            self._log(run)
            changed = True
            if state == 'done':
                run._settle()
            elif state in ('failed', 'refused', 'cancelled'):
                run._reopen(before == 'done')
        return changed

    def _pull(self):
        """Baca lagi hasil dari sistem pemiliknya. Ditambah modul penghubung; tidak boleh menimbulkan galat."""
        for run in self:
            try:
                with self.env.cr.savepoint():
                    run._finish()
            except Exception:  # pylint: disable=broad-except
                _logger.warning('Hasil layar untuk tindakan Insights %s belum terbaca', run.id, exc_info=True)

    @api.model
    def _on_screen(self, handler, spec):
        """Tindakan ini hanya membuka layar; pengguna yang menyimpan di sana."""
        return handler.confirm == 'screen' or bool(spec and spec.makes)

    @api.model
    def _made(self, spec, record):
        return spec.makes(record.sudo())

    def _finish(self):
        """Layar yang dibuka dari tombol dokumen baru dihitung berhasil setelah pengguna itu sendiri menyimpan rekamannya. Buatan orang lain hanya menghilangkan kondisinya."""
        for run in self.sudo().filtered(lambda r: r.state in DRAFT and r.workflow):
            spec = registry.WORKFLOWS.get((run.res_model, run.workflow))
            record = self.env[run.res_model].sudo().browse(run.res_id).exists() if run.res_model in self.env else None
            if not spec or not spec.makes or not record:
                continue
            made = self._made(spec, record).filtered(lambda r: r.create_uid == run.user_id and r.id not in ((run.values or {}).get('known') or []))
            if made:
                run._progress('done', ', '.join(made.mapped('display_name')[:3]))

    def _restart(self):
        """Pengirimnya mencoba lagi pesan yang sama. Dipakai modul penghubung, bukan dari layar."""
        self.ensure_one()
        system(self.sudo()).write({'state': 'queued', 'result': self.env._('Dicoba lagi'), 'finished_at': False})
        self._log(self)

    def _settle(self, light=False):
        """Tindakannya benar-benar berhasil: rekomendasinya ditindaklanjuti, lalu kondisinya diperiksa ulang."""
        self.ensure_one()
        insight = self.sudo().insight_id
        if light:
            insight.filtered(lambda i: i.state == 'new')._move('seen')
        elif insight.active:
            insight._move('actioned', self.name)
            self.env['clickerp.insight.engine'].sudo()._recheck(insight)
        elif not insight.acted_at:
            insight.acted_at = fields.Datetime.now()    # kondisinya lebih dulu hilang; tetap dihitung ditindaklanjuti

    def _reopen(self, revoked):
        """Tindakannya tidak jadi: rekomendasinya perlu perhatian lagi. `revoked`: tadinya dilaporkan berhasil, jadi yang sudah selesai karenanya ikut dibuka."""
        self.ensure_one()
        insight, reason = self.sudo().insight_id, self.env._('%(a)s: %(s)s', a=self.name, s=dict(STATES)[self.state].lower())
        others = self.sudo().search_count([('insight_id', '=', insight.id), ('id', '!=', self.id), ('state', '=', 'done'), ('action_id.code', '!=', 'open')], limit=1)
        if revoked and not others:
            insight.acted_at = False
        if others and insight.state == 'actioned':
            return      # sudah ditindaklanjuti lewat tindakan lain yang berhasil
        if insight.active:
            insight._move('new', reason, snooze_until=False)
        elif revoked and insight.state == 'resolved' and not insight.search_count([('active', '=', True), ('user_id', '=', insight.user_id.id), ('dedup_key', '=', insight.dedup_key)], limit=1):
            insight._move('new', reason)
            self.env['clickerp.insight.engine'].sudo()._recheck(insight)

    # ------------------------------------------------------------------ setelah diputuskan
    def _decided(self, approved, decider):
        """Dipanggil gerbang persetujuan. Dijalankan dengan hak pemohon, bukan penyetuju, dan semua syaratnya diperiksa ulang."""
        self.ensure_one()
        run, _ = self.sudo(), self.env._
        if run.state != 'waiting':
            return
        if not approved:
            run._progress('refused', _('Ditolak %s', decider.name), decider)
            return
        user, insight, handler = run.user_id, run.insight_id, registry.ACTIONS[run.action_id.code]
        env = self.env(user=user.id, su=False, context={'allowed_company_ids': user.company_ids.ids, 'lang': user.lang, 'tz': user.tz})
        me = env['clickerp.insight.action.run']
        try:
            if not user.active:
                raise UserError(_('Akun pemohonnya sudah tidak aktif.'))
            record = me._target(insight)
            me._guard(insight, run.action_id, record, run.values)
            system(run).checked_at = fields.Datetime.now()
            if me._on_screen(handler, run.action_id._spec(run.res_model, run.workflow)):     # penyetuju tidak mengirim apa pun; pemohon melanjutkan drafnya sendiri
                run._progress('confirm', _('Disetujui %s. Lanjutkan drafnya dari rekomendasi ini', decider.name), decider)
                return
            outcome = me._perform(handler, record, run.values or {})
        except (UserError, AccessError) as error:
            outcome = {'ok': False, 'text': str(error)}
        run._progress('done' if outcome['ok'] else 'failed', outcome['text'], decider)

    def _cancelled(self, user):
        """Permintaan persetujuannya dibatalkan sebelum diputuskan."""
        self.sudo().filtered(lambda r: r.state == 'waiting')._progress('cancelled', self.env._('Dibatalkan %s', user.name))

    @api.model
    def _default_values(self, insight, code):
        """Isian awal supaya pengguna cukup menekan satu tombol."""
        due = self.env.company._clickerp_local_day() + timedelta(days={'now': 0, 'soon': 1, 'week': 3}.get(insight.urgency, 7))
        return {'activity': {'summary': (insight.guidance or insight.title or '')[:200], 'date': fields.Date.to_string(due), 'user_id': self.env.uid},
                'escalate': {'note': insight.title}}.get(code, {})
