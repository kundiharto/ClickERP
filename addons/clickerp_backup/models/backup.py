"""Jadwal dan pengawasan pencadangan. Yang mengerjakannya layanan "cadangan" (tools/cadangkan.sh), lewat dua tabel di berkas ini:
ia mengambil baris `requested`, mengerjakannya, menulis hasilnya, dan memperbarui `service_seen` selama hidup."""
from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.addons.base.models.res_partner import _tz_get
from odoo.exceptions import UserError, ValidationError

SERVICE_SILENT = timedelta(minutes=15)      # layanannya memberi tanda tiap 20 detik; pencadangan sendiri bisa berjalan beberapa menit
UNANSWERED = timedelta(minutes=30)
STUCK = timedelta(hours=6)
RETRY = timedelta(hours=1)
TEST_EVERY = timedelta(days=30)
TEST_LATE = timedelta(days=60)
NIGHT_LENGTH = timedelta(hours=5)           # uji pemulihan membebani database, jadi hanya menyusul pencadangan malam
OPEN = ('requested', 'running')
PLACES = [('off', 'Belum diatur'), ('ok', 'Tersimpan, belum bersandi'), ('sealed', 'Tersimpan dan bersandi'), ('mixed', 'Salinan lama belum bersandi'),
          ('badkey', 'Kunci sandinya salah'), ('absent', 'Tidak tersambung'), ('failed', 'Gagal disalin')]


def readable(size):
    if not size:
        return '-'
    return f'{size / 1024 ** 3:.1f} GB'.replace('.', ',') if size >= 1024 ** 3 else f'{max(round(size / 1024 ** 2), 1)} MB'


class BackupPolicy(models.Model):
    _name = 'clickerp.backup.policy'
    _description = 'Pengaturan Pencadangan'

    name = fields.Char(default='Pencadangan', readonly=True)
    enabled = fields.Boolean('Cadangkan Otomatis', default=True)
    hour = fields.Float('Jam', default=1.0, help='Pilih jam saat tidak ada yang bekerja. Bila servernya mati pada jam itu, pencadangannya menyusul begitu menyala.')
    tz = fields.Selection(_tz_get, 'Zona Waktu', default='Asia/Jakarta', required=True)
    keep_daily = fields.Integer('Harian', default=7, help='Satu cadangan per hari, untuk sekian hari terakhir yang ada cadangannya. Semua cadangan dua hari terakhir selalu disimpan.')
    keep_weekly = fields.Integer('Mingguan', default=4, help='Satu cadangan per minggu.')
    keep_monthly = fields.Integer('Bulanan', default=6, help='Satu cadangan per bulan. Lampiran yang tidak dipakai cadangan mana pun ikut dihapus.')
    warn_days = fields.Integer('Ingatkan Bila Lebih dari (hari)', default=2, help='Administrator diperingatkan bila cadangan terakhir yang berhasil lebih lama dari ini.')
    test_monthly = fields.Boolean('Uji Pemulihan Tiap Bulan', default=True,
                                  help='Cadangan terbaru dipulihkan ke database percobaan, isinya dicocokkan, lalu percobaannya dibuang. Data yang dipakai tidak tersentuh.')

    # Diisi layanan
    service_seen = fields.Datetime('Layanan Terakhir Terlihat', readonly=True)
    second_place = fields.Selection(PLACES, 'Tempat Kedua', default='off', readonly=True)

    run_ids = fields.One2many('clickerp.backup.run', 'policy_id', 'Riwayat', readonly=True)
    health = fields.Selection([('ok', 'Berjalan baik'), ('warning', 'Perlu diperhatikan'), ('never', 'Belum ada cadangan'), ('late', 'Terlambat'), ('service', 'Layanan tidak berjalan'), ('off', 'Dimatikan')],
                              'Keadaan', compute='_compute_health')
    health_note = fields.Text('Penjelasan', compute='_compute_health')
    last_backup = fields.Datetime('Cadangan Terakhir', compute='_compute_health')
    last_size = fields.Char('Ukurannya', compute='_compute_health')
    last_test = fields.Datetime('Uji Pemulihan Terakhir', compute='_compute_health')
    free_space = fields.Char('Sisa Ruang Disk', compute='_compute_health')
    busy = fields.Boolean(compute='_compute_health')

    @api.constrains('hour', 'keep_daily', 'keep_weekly', 'keep_monthly', 'warn_days')
    def _check_numbers(self):
        for policy in self:
            if not 0 <= policy.hour < 24:
                raise ValidationError(self.env._('Jamnya antara 00.00 dan 23.59.'))
            if policy.keep_daily < 1 or policy.keep_weekly < 0 or policy.keep_monthly < 0:
                raise ValidationError(self.env._('Simpan sedikitnya satu cadangan harian. Mingguan dan bulanan boleh nol, tetapi tidak negatif.'))
            if policy.warn_days < 1:
                raise ValidationError(self.env._('Peringatannya paling cepat setelah satu hari.'))

    @api.model_create_multi
    def create(self, vals_list):
        if len(vals_list) > 1 or self.sudo().search_count([], limit=1):
            raise UserError(self.env._('Pengaturan pencadangan hanya satu untuk seluruh server.'))
        return super().create(vals_list)

    @api.model
    def _current(self):
        return self.sudo().search([], limit=1) or self.sudo().create({})

    # ------------------------------------------------------------------ keadaan
    def _last(self, kind, *states):
        self.ensure_one()
        return self.env['clickerp.backup.run'].sudo().search([('policy_id', '=', self.id), ('kind', '=', kind), ('state', 'in', states or ('done', 'failed'))], order='id desc', limit=1)

    def _service_alive(self):
        self.ensure_one()
        return bool(self.service_seen) and (fields.Datetime.now() - self.service_seen < SERVICE_SILENT or bool(self._last('backup', 'running') or self._last('restore_test', 'running')))

    @api.depends('enabled', 'warn_days', 'service_seen', 'second_place', 'test_monthly', 'run_ids.state', 'run_ids.finished', 'run_ids.second_place', 'run_ids.damaged_count')
    def _compute_health(self):
        now, _ = fields.Datetime.now(), self.env._
        for policy in self:
            good, latest = policy._last('backup', 'done'), policy._last('backup')
            tested, trial = policy._last('restore_test', 'done'), policy._last('restore_test')
            policy.last_backup, policy.last_size, policy.last_test = good.finished, readable(good.db_bytes), tested.finished
            policy.free_space = readable(good.free_bytes)
            policy.busy = bool(policy._last('backup', *OPEN) or policy._last('restore_test', *OPEN))
            failure = _('Percobaan terakhir gagal: %s', latest.error) if latest.state == 'failed' and latest.error else ''
            if not policy.enabled:
                policy.health, policy.health_note = 'off', _('Tidak ada cadangan baru yang dibuat selama ini dimatikan.')
            elif not policy._service_alive():
                policy.health, policy.health_note = 'service', _('Layanan pencadangan di komputer server tidak menjawab. Jalankan “docker-compose up -d cadangan” di sana.')
            elif not good:
                policy.health, policy.health_note = 'never', failure or _('Cadangan pertama dibuat pada jadwal berikutnya. Klik “Cadangkan Sekarang” bila tidak ingin menunggu.')
            elif now - good.finished > timedelta(days=policy.warn_days):
                policy.health, policy.health_note = 'late', failure or _('Cadangan terakhir yang berhasil sudah lebih dari %s hari.', policy.warn_days)
            else:
                notes = [failure] if failure else []
                if good.damaged_count:
                    notes.append(_('%s lampiran rusak di aplikasi, jadi tidak ikut dicadangkan.', good.damaged_count))
                if good.second_place in ('absent', 'failed'):
                    notes.append(_('Salinan di tempat kedua belum ada: %s.', dict(PLACES)[good.second_place].lower()))
                if good.second_place == 'badkey':
                    notes.append(_('Salinan di tempat kedua dihentikan: kunci sandinya (BACKUP_SEAL_KEY) salah atau hilang dari berkas .env server. Datanya tidak disalin tanpa sandi.'))
                elif good.second_place == 'mixed':
                    notes.append(_('Salinan baru di tempat kedua sudah bersandi, tetapi yang lama belum bersandi. Setelah salinan yang bersandi teruji, hapus yang lama di sana.'))
                if good.error:
                    notes.append(good.error)
                if trial.state == 'failed':
                    notes.append(_('Uji pemulihan terakhir gagal: %s', trial.error or ''))
                elif policy.test_monthly and tested and now - tested.finished > TEST_LATE:
                    notes.append(_('Uji pemulihan terakhir sudah lebih dari dua bulan.'))
                policy.health, policy.health_note = ('warning', '\n'.join(notes)) if notes else ('ok', _('Cadangan terakhir terbaca utuh.'))

    # ------------------------------------------------------------------ jadwal
    def _slot(self):
        """Jadwal terakhir yang sudah lewat, dalam UTC."""
        self.ensure_one()
        zone = pytz.timezone(self.tz)
        local = pytz.utc.localize(fields.Datetime.now()).astimezone(zone)
        minutes = min(round(self.hour * 60), 1439)
        slot = zone.localize(datetime.combine(local.date(), time(minutes // 60, minutes % 60)))
        if slot > local:
            slot = zone.localize(datetime.combine(local.date() - timedelta(days=1), time(minutes // 60, minutes % 60)))
        return slot.astimezone(pytz.utc).replace(tzinfo=None)

    def _request(self, kind):
        self.ensure_one()
        return self.env['clickerp.backup.run'].sudo().create({'policy_id': self.id, 'kind': kind, 'keep_daily': self.keep_daily, 'keep_weekly': self.keep_weekly, 'keep_monthly': self.keep_monthly})

    @api.model
    def _cron_backup(self):
        policy, now = self._current(), fields.Datetime.now()
        Run = self.env['clickerp.backup.run'].sudo()
        for run in Run.search([('state', 'in', OPEN)]):
            waiting = run.state == 'requested' and now - run.requested > UNANSWERED
            if waiting or run.state == 'running' and now - (run.started or run.requested) > STUCK:
                run.write({'state': 'failed', 'finished': now, 'error': self.env._('Layanan pencadangan tidak menjawab.') if waiting else self.env._('Layanan pencadangan tidak pernah menyelesaikannya.')})
        if not policy.enabled or not policy._service_alive() or Run.search_count([('state', 'in', OPEN)], limit=1):
            return
        slot, latest = policy._slot(), policy._last('backup')
        if not policy._last('backup', 'done').filtered(lambda r: r.finished >= slot):
            if not (latest.state == 'failed' and now - latest.finished < RETRY):
                policy._request('backup')
        elif policy.test_monthly and now - slot < NIGHT_LENGTH:
            trial = policy._last('restore_test')
            wait = TEST_EVERY if trial.state == 'done' else timedelta(days=1)
            if not trial or now - trial.finished > wait - timedelta(hours=12):
                policy._request('restore_test')

    # ------------------------------------------------------------------ tombol
    def _ask(self, kind):
        self.ensure_one()
        self.check_access('write')
        if not self._service_alive():
            raise UserError(self.env._('Layanan pencadangan di komputer server tidak menjawab. Jalankan “docker-compose up -d cadangan” di sana, lalu coba lagi.'))
        if self.env['clickerp.backup.run'].sudo().search_count([('state', 'in', OPEN)], limit=1):
            raise UserError(self.env._('Masih ada yang sedang dikerjakan. Muat ulang halaman ini sebentar lagi.'))
        self._request(kind)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': self.env._('Diminta. Hasilnya muncul di Riwayat dalam beberapa menit.'), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_backup_now(self):
        return self._ask('backup')

    def action_test_restore(self):
        if not self._last('backup', 'done'):
            raise UserError(self.env._('Belum ada cadangan yang bisa diuji. Klik “Cadangkan Sekarang” dulu.'))
        return self._ask('restore_test')


class BackupRun(models.Model):
    _name = 'clickerp.backup.run'
    _description = 'Riwayat Pencadangan'
    _order = 'id desc'
    _rec_name = 'name'

    policy_id = fields.Many2one('clickerp.backup.policy', required=True, ondelete='cascade', index=True)
    kind = fields.Selection([('backup', 'Pencadangan'), ('restore_test', 'Uji pemulihan')], 'Pekerjaan', required=True)
    state = fields.Selection([('requested', 'Menunggu'), ('running', 'Berjalan'), ('done', 'Berhasil'), ('failed', 'Gagal')], 'Hasil', default='requested', required=True, index=True)
    requested = fields.Datetime('Diminta', default=fields.Datetime.now, required=True)
    started = fields.Datetime('Mulai')
    finished = fields.Datetime('Selesai')
    keep_daily = fields.Integer(default=7)
    keep_weekly = fields.Integer(default=4)
    keep_monthly = fields.Integer(default=6)
    name = fields.Char('Nama Cadangan')
    error = fields.Char('Keterangan')
    db_bytes = fields.Float()
    free_bytes = fields.Float()
    table_count = fields.Integer('Tabel')
    file_count = fields.Integer('Lampiran')
    new_file_count = fields.Integer('Lampiran Baru')
    damaged_count = fields.Integer('Lampiran Rusak', help='Isinya tidak cocok lagi dengan sidiknya, jadi tidak dicadangkan.')
    missing_count = fields.Integer('Lampiran Hilang', help='Masih tercatat di aplikasi, tetapi berkasnya sudah tidak ada sebelum dicadangkan.')
    second_place = fields.Selection(PLACES, 'Tempat Kedua', default='off')
    size = fields.Char('Ukuran', compute='_compute_texts')
    minutes = fields.Char('Lamanya', compute='_compute_texts')

    @api.depends('db_bytes', 'started', 'finished')
    def _compute_texts(self):
        for run in self:
            seconds = int((run.finished - run.started).total_seconds()) if run.started and run.finished else 0
            run.size = readable(run.db_bytes)
            run.minutes = self.env._('%(m)s mnt %(s)s dtk', m=seconds // 60, s=seconds % 60) if seconds else '-'
