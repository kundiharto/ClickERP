"""Segel berantai. Setiap beberapa menit catatan baru dikunci sekaligus: sidik isinya digabung dengan sidik segel sebelumnya, lalu disalin ke berkas
di luar database. Pemilik database tetap bisa mematikan pemicunya dan menulis ulang semuanya, tetapi berkas salinannya tidak akan cocok lagi."""
import hashlib
import json
import logging
import os
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_datetime
from odoo.tools import config

from .log import CORE, WRITER

_logger = logging.getLogger(__name__)
BATCH = 5000
LATE = timedelta(hours=1)
LOCK = 7261542013       # satu penyegel pada satu waktu


class ChangeSeal(models.Model):
    _name = 'clickerp.change.seal'
    _description = 'Segel Log Perubahan'
    _order = 'id desc'
    _log_access = False

    date = fields.Datetime('Waktu', required=True, readonly=True)
    count = fields.Integer('Jumlah Catatan', readonly=True)
    previous_hash = fields.Char('Sidik Sebelumnya', readonly=True)
    hash = fields.Char('Sidik', required=True, readonly=True)

    @api.depends('date')
    def _compute_display_name(self):
        for seal in self:
            seal.display_name = self.env._('Nomor %(n)s, %(date)s', n=seal.id, date=format_datetime(self.env, seal.date))

    def init(self):
        self.env.cr.execute("""
            CREATE OR REPLACE FUNCTION clickerp_change_seal_guard() RETURNS trigger AS $$
            BEGIN RAISE EXCEPTION 'Segel log hanya bertambah' USING ERRCODE = 'check_violation'; END $$ LANGUAGE plpgsql;
            DROP TRIGGER IF EXISTS clickerp_change_seal_append_only ON clickerp_change_seal;
            CREATE TRIGGER clickerp_change_seal_append_only BEFORE UPDATE OR DELETE ON clickerp_change_seal FOR EACH ROW EXECUTE FUNCTION clickerp_change_seal_guard();
            DROP TRIGGER IF EXISTS clickerp_change_seal_no_truncate ON clickerp_change_seal;
            CREATE TRIGGER clickerp_change_seal_no_truncate BEFORE TRUNCATE ON clickerp_change_seal FOR EACH STATEMENT EXECUTE FUNCTION clickerp_change_seal_guard()""")

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('change_log_writer') is not WRITER:
            raise AccessError(self.env._('Segel hanya dibuat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise UserError(self.env._('Segel tidak dapat diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Segel tidak dapat dihapus.'))

    # ------------------------------------------------------------------ menyegel
    @api.model
    def _line(self, row):
        return json.dumps({'id': row['id'], **{name: fields.Datetime.to_string(row[name]) if name == 'date' else row[name] for name in CORE}}, sort_keys=True, ensure_ascii=False)

    @api.model
    def _rows(self, where, params, limit=None):
        self.env['clickerp.change.log'].flush_model()
        self.env.cr.execute(f"SELECT id, {', '.join(CORE)} FROM clickerp_change_log WHERE {where} ORDER BY id" + (f' LIMIT {int(limit)}' if limit else ''), params)
        return self.env.cr.dictfetchall()

    @api.model
    def _seal(self):
        """Segel satu kelompok; False bila tidak ada yang baru."""
        self.env.cr.execute('SELECT pg_try_advisory_xact_lock(%s)', [LOCK])
        if not self.env.cr.fetchone()[0]:
            return False
        rows = self._rows('seal_id IS NULL', [], BATCH)
        if not rows:
            return False
        lines, last = [self._line(row) for row in rows], self.sudo().search([], limit=1)
        previous = last.hash or ''
        seal = self.sudo().with_context(change_log_writer=WRITER).create({'date': fields.Datetime.now(), 'count': len(rows), 'previous_hash': previous, 'hash': hashlib.sha256('\n'.join([previous, *lines]).encode()).hexdigest()})
        self.env.cr.execute('UPDATE clickerp_change_log SET seal_id = %s WHERE id = ANY(%s)', [seal.id, [row['id'] for row in rows]])
        self.env['clickerp.change.log'].invalidate_model(['seal_id'])
        return seal

    @api.model
    def _file(self):
        return os.path.join(config['data_dir'], 'change_log', self.env.cr.dbname, 'log.jsonl')

    @api.model
    def _read_file(self):
        """→ ({segel: sidik}, uraian kerusakan). Segel yang sama dengan sidik berbeda berarti salah satunya ditulis belakangan."""
        found = {}
        try:
            with open(self._file(), encoding='utf-8') as handle:
                for number, line in enumerate(handle, 1):
                    try:
                        row = json.loads(line)
                    except ValueError:
                        return found, self.env._('Salinan di luar database rusak di baris %s.', number)
                    if 'seal' in row:
                        if found.setdefault(row['seal'], row['hash']) != row['hash']:
                            return found, self.env._('Salinan di luar database memuat segel %s dua kali dengan isi berbeda.', row['seal'])
        except FileNotFoundError:
            return found, self.env._('Salinan di luar database belum ada atau sudah dihapus.')
        except OSError as error:
            return found, self.env._('Salinan di luar database tidak bisa dibaca: %s', error.strerror)
        return found, ''

    @api.model
    def _sync_file(self):
        """Tambahkan segel yang belum ada di berkas, termasuk yang dulu gagal ditulis. Yang sudah ada tidak pernah ditimpa."""
        copied, problem = self._read_file()
        path = self._file()
        if problem and os.path.exists(path):
            return      # biarkan sebagai bukti; pemeriksaannya yang memberi tahu
        for seal in self.sudo().search([('id', 'not in', list(copied))], order='id'):
            lines = [self._line(row) for row in self._rows('seal_id = %s', [seal.id])]
            try:
                os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
                with open(path, 'a', encoding='utf-8') as handle:
                    handle.write('\n'.join([*lines, json.dumps({'seal': seal.id, 'hash': seal.hash})]) + '\n')
                    handle.flush()
                    os.fsync(handle.fileno())
                os.chmod(path, 0o600)
            except OSError:
                _logger.exception('Salinan log perubahan gagal ditulis; dicoba lagi pada putaran berikutnya')
                return

    @api.model
    def _cron_seal(self):
        while self._seal():
            self.env['ir.cron']._commit_progress(1)
        self._sync_file()

    # ------------------------------------------------------------------ memeriksa
    @api.model
    def _verify(self):
        """Uraian kerusakan pertama, atau '' bila semuanya utuh."""
        copied, problem = self._read_file()
        previous = ''
        self.env.cr.execute('SELECT id, date, count, previous_hash, hash FROM clickerp_change_seal ORDER BY id')
        seals = self.env.cr.fetchall()
        for seal, _date, count, before, digest in seals:
            rows = self._rows('seal_id = %s', [seal])
            if len(rows) != count:
                return self.env._('Segel %(n)s seharusnya berisi %(a)s catatan, yang tersisa %(b)s.', n=seal, a=count, b=len(rows))
            if before != previous or digest != hashlib.sha256('\n'.join([previous, *map(self._line, rows)]).encode()).hexdigest():
                return self.env._('Isi catatan di segel %s berubah.', seal)
            if seal in copied and copied[seal] != digest:
                return self.env._('Segel %s tidak sama dengan salinannya di luar database.', seal)
            previous = digest
        old = [seal for seal, date, *_rest in seals if date < fields.Datetime.now() - LATE]
        if not old and not copied:
            return ''
        if problem:
            return problem
        if missing := [seal for seal in old if seal not in copied]:
            return self.env._('Segel %s belum punya salinan di luar database.', missing[0])
        if copied and max(copied) > max((row[0] for row in seals), default=0):
            return self.env._('Salinan di luar database lebih baru: memuat segel %s yang tidak ada di sini. Bila database ini baru dipulihkan dari cadangan, administrator memilih “Mulai Salinan Baru” di menu Tindakan. '
                              'Bila tidak, ada catatan yang dihapus.', max(copied))
        return ''

    @api.model
    def action_restart_copy(self):
        """Langkah resmi setelah memulihkan cadangan: salinan lama disimpan, yang baru dimulai dari isi database, dan kejadiannya dicatat."""
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Hanya administrator yang bisa memulai salinan baru.'))
        path, note = self._file(), ''
        if os.path.exists(path):
            note = f'log.disimpan-{fields.Datetime.now():%Y%m%d%H%M%S}.jsonl'
            os.replace(path, os.path.join(os.path.dirname(path), note))
        self.env['clickerp.change.log']._record('restart', self._name, [{'document': self.env._('Salinan Log Perubahan'), 'summary': self.env._('Salinan di luar database dimulai lagi dari isi database ini. Yang lama disimpan sebagai %s', note or '-')}])
        self.sudo()._sync_file()
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': self.env._('Salinan baru dimulai. Yang lama tetap disimpan.'), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    @api.model
    def action_verify(self):
        if not self.env.user.has_group('clickerp_change_log.group_change_reader'):
            raise AccessError(self.env._('Pemeriksaan ini untuk pembaca Log Perubahan.'))
        problem = self.sudo()._verify()
        waiting = self.env['clickerp.change.log'].sudo().search_count([('seal_id', '=', False)])
        good = self.env._('Semua catatan utuh.') + (' ' + self.env._('%s catatan terbaru disegel beberapa menit lagi.', waiting) if waiting else '')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'danger' if problem else 'success', 'sticky': bool(problem), 'title': self.env._('Keutuhan Log'), 'message': problem or good}}

    @api.model
    def _cron_verify(self):
        problem = self._verify()
        if problem:      # penyegel bisa bekerja bersamaan, jadi diperiksa sekali lagi dengan pandangan baru
            with self.env.registry.cursor() as cr:
                problem = self.with_env(self.env(cr=cr))._verify()
        if problem:
            readers = self.env.ref('clickerp_change_log.group_change_reader').sudo().all_user_ids.filtered(lambda user: user.active and not user.share)
            self.env['mail.thread'].message_notify(partner_ids=readers.partner_id.ids, subject=self.env._('Log Perubahan tidak utuh'), body=problem)
