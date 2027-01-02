"""Satu perpindahan dari sistem lama: sambungannya, enam langkahnya, dan pekerjaan di belakang layar."""
import logging
import os
import time

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import config

from odoo.addons.clickerp_vault.lib.cipher import Cipher, VaultError
from ..lib.source import OdooSource, SourceError
from .quiet import QUIET

_logger = logging.getLogger(__name__)
BOX = Cipher('CLICKERP_MIGRATION_KEY', 'mig:')
STEPS = [('admin', 'Administrator'), ('link', 'Sambungkan'), ('company', 'Perusahaan'), ('people', 'Pengguna'), ('basics', 'Aturan dasar'), ('data', 'Ambil data')]
STATES = [('open', 'Belum tersambung'), ('linked', 'Tersambung'), ('running', 'Mengambil data'), ('done', 'Selesai')]
BATCH, TRIES = 500, 5
SPARE = 45      # detik yang disisakan di tiap giliran. Server memulai ulang dirinya bila satu tugas melewati dua menit


def file_keys(create=False):
    """Pembuka kunci sambungan disimpan di folder data server, di luar database, supaya cadangan database saja tidak cukup membacanya."""
    path = os.path.join(config['data_dir'], 'clickerp_migration.key')
    if create and not os.path.exists(path):
        os.makedirs(config['data_dir'], exist_ok=True)
        try:
            handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(handle, 'wb') as file:
                file.write(os.urandom(32))
    try:
        with open(path, 'rb') as file:
            content = file.read()
    except OSError:
        raise VaultError('missing') from None
    if len(content) != 32:
        raise VaultError('malformed')
    return {'v1': content}


class Migration(models.Model):
    _name = 'clickerp.migration'
    _description = 'Migrasi dari Sistem Lama'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', required=True, ondelete='cascade', default=lambda self: self.env.company)
    state = fields.Selection(STATES, required=True, default='open')
    url = fields.Char('Alamat')
    database = fields.Char('Nama database')
    login = fields.Char('Email masuk')
    key_token = fields.Char(groups=fields.NO_ACCESS)
    version = fields.Char('Versi')
    company_by = fields.Many2one('res.users', 'Perusahaan disahkan oleh', ondelete='set null')
    people_by = fields.Many2one('res.users', 'Pengguna disahkan oleh', ondelete='set null')
    basics_by = fields.Many2one('res.users', 'Aturan dasar disahkan oleh', ondelete='set null')
    sales_id = fields.Many2one('res.users', 'Penjawab cadangan penjualan', ondelete='set null')
    purchase_id = fields.Many2one('res.users', 'Penjawab cadangan pembelian', ondelete='set null')
    part_ids = fields.One2many('clickerp.migration.part', 'migration_id')
    error = fields.Char('Kendala terakhir')
    tries = fields.Integer()

    _company_unique = models.Constraint('unique(company_id)', 'Perusahaan ini sudah punya migrasi.')

    # ------------------------------------------------------------------ hak dan pembantu
    @api.model
    def _check_admin(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Migrasi dijalankan administrator.'))

    @api.model
    def _mine(self, create=False):
        """Migrasi perusahaan ini. Kosong bila belum dimulai."""
        self._check_admin()
        found = self.sudo().search([('company_id', '=', self.env.company.id)], limit=1)
        return found or (self.sudo().create({'company_id': self.env.company.id}) if create else found)

    def _say(self, error):
        """Kalimat untuk orang. Alamat dan kuncinya tidak pernah ikut."""
        return {
            'address': self.env._('Alamatnya tidak dikenali. Tulis seperti https://erp.perusahaan.id.'),
            'insecure': self.env._('Alamat http hanya boleh untuk jaringan kantor sendiri, karena kuncinya melintas tanpa sandi. Pakai https.'),
            'unreachable': self.env._('Sistem lamanya tidak menjawab. Periksa alamatnya, atau coba lagi sebentar lagi.'),
            'login': self.env._('Nama database, email, atau kuncinya tidak cocok.'),
            'version': self.env._('Yang didukung baru Odoo 15, sedangkan alamat itu memakai versi %s.', error.detail or '?'),
            'refused': self.env._('Sistem lamanya menolak membaca: %s', error.detail or self.env._('akun itu tidak berhak')),
        }.get(error.code, self.env._('Sambungannya bermasalah.'))

    def _source(self):
        """Pembaca sistem lama. Diganti sumber tiruan di tes."""
        self.ensure_one()
        try:
            key = BOX.decrypt(self.key_token, 'key', file_keys())
        except VaultError:
            raise UserError(self.env._('Kunci sambungannya tidak bisa dibuka di server ini. Isi lagi di langkah Sambungkan.')) from None
        return OdooSource(self.url, self.database, self.login, key)

    def _ask(self, job):
        """Jalankan job(sumber); kendalanya menjadi kalimat yang bisa dibaca."""
        try:
            return job(self._source())
        except SourceError as error:
            raise UserError(self._say(error)) from None

    # ------------------------------------------------------------------ halaman
    @api.model
    def _factory_password(self):
        """Administrator yang masih memakai kata sandi bawaan."""
        self.env.cr.execute("SELECT id, login, password FROM res_users WHERE active AND login = 'admin' AND password IS NOT NULL")
        check = self.env['res.users'].sudo()._crypt_context()
        return any(check.identify(hashed) and check.verify('admin', hashed) for _id, _login, hashed in self.env.cr.fetchall())

    def _done_steps(self):
        mine = self[:1]
        return {'admin': not self._factory_password(), 'link': mine.state in ('linked', 'running', 'done'), 'company': bool(mine.company_by), 'people': bool(mine.people_by),
                'basics': bool(mine.basics_by), 'data': mine.state == 'done'}

    def _need(self, *steps):
        done = self._done_steps()
        for key, title in STEPS:
            if key in steps and not done[key]:
                raise UserError(self.env._('Selesaikan dulu langkah “%s”.', title))

    @api.model
    def page(self):
        mine = self._mine()
        done, open_step, steps = mine._done_steps(), True, []
        for key, title in STEPS:
            state = 'done' if done[key] else 'now' if open_step else 'locked'
            open_step = open_step and done[key]
            steps.append({'key': key, 'title': title, 'state': state})
        people = self.env['res.users'].sudo().search([('share', '=', False), ('company_ids', 'in', self.env.company.id)], order='name')
        return {
            'started': bool(mine), 'state': mine.state or 'open', 'company': self.env.company.name, 'steps': steps, 'url': mine.url or '', 'database': mine.database or '', 'login': mine.login or '',
            'version': mine.version or '', 'has_key': bool(mine.key_token), 'error': mine.error or '', 'busy': self._used_already() if not mine or mine.state in ('open', 'linked') else '',
            'people': [{'id': user.id, 'name': user.name} for user in people], 'sales_id': mine.sales_id.id, 'purchase_id': mine.purchase_id.id,
            'basics': mine._basics() if done['people'] else [], 'progress': mine._progress() if mine else [], 'questions': self.env['clickerp.migration.question']._board(mine) if mine else {},
        }

    @api.model
    def _used_already(self):
        """Alasan database ini tidak boleh dipakai sebagai tujuan, atau kosong."""
        for model, label in (('sale.order', self.env._('pesanan penjualan')), ('purchase.order', self.env._('order pembelian')), ('stock.picking', self.env._('kiriman')), ('account.move', self.env._('faktur atau jurnal'))):
            if model in self.env and self.env[model].sudo().with_context(active_test=False).search_count([('company_id', '=', self.env.company.id)], limit=1):
                return self.env._('Database ini sudah berisi %s. Migrasi hanya boleh ke database yang masih bersih, supaya data lama dan data yang ada tidak bercampur.', label)
        return ''

    @api.model
    def begin(self):
        """Sesudah memilih, halaman pertama administrator kembali seperti biasa."""
        self._check_admin()
        mine = self.env.ref('clickerp_migration.action_start')
        if self.env.user.action_id.id == mine.id:
            self.env.user.sudo().action_id = False
        return True

    # ------------------------------------------------------------------ langkah 2: sambungkan
    @api.model
    def connect(self, url, database, login, key):
        """Dicoba dulu. Yang gagal tidak disimpan."""
        mine = self._mine(create=True)
        mine._need('admin')
        self.begin()
        if reason := mine.state in ('open', 'linked') and self._used_already():
            raise UserError(reason)
        if mine.state == 'done':
            raise UserError(self.env._('Migrasinya sudah disahkan, jadi sambungannya tidak dibuka lagi.'))
        try:
            source = mine._try(url, database, login, key)
        except SourceError as error:
            raise UserError(mine._say(error)) from None
        moved = mine.item_count() and (mine.url, mine.database) != (source.url, database)
        if moved:
            raise UserError(self.env._('Data dari sistem lama yang lain sudah diambil. Mengganti sumbernya akan mencampur keduanya.'))
        mine.write({'url': source.url, 'database': database, 'login': login, 'version': source.version, 'key_token': BOX.encrypt(key, 'key', file_keys(create=True)),
                    'state': 'linked' if mine.state == 'open' else mine.state, 'error': False, 'tries': 0})
        if mine.state == 'running':
            mine._wake()
        return self.page()

    def _try(self, url, database, login, key):
        return OdooSource(url, database, login, key).connect()

    def item_count(self):
        return self.env['clickerp.migration.item'].sudo().search_count([('migration_id', '=', self.id)], limit=1)

    # ------------------------------------------------------------------ langkah 5: aturan dasar
    def _basics(self):
        """Pilihan yang sulit diganti setelah ada data, dibaca dari pengaturannya sendiri."""
        company = self.company_id
        rows = [{'label': self.env._('Negara dan mata uang'), 'value': f'{company.country_id.name or "-"}, {company.currency_id.name}'}]
        for name in ('cost_method', 'inventory_valuation'):
            if name in company._fields:
                field = company._fields[name]
                rows.append({'label': field.get_description(self.env, ['string'])['string'], 'value': dict(field._description_selection(self.env)).get(company[name]) or '-'})
        if 'clickerp.sale.control' in self.env and 'code_mode' in self.env['clickerp.sale.control']._fields:
            policy = self.env['clickerp.sale.control'].sudo().search([('company_id', '=', company.id)], limit=1)
            if policy:
                rows.append({'label': self.env._('Kode pelanggan'), 'value': dict(policy._fields['code_mode']._description_selection(self.env)).get(policy.code_mode) or '-'})
        return rows

    @api.model
    def confirm_basics(self):
        mine = self._mine()
        mine._need('admin', 'link', 'company', 'people')
        mine.basics_by = self.env.user
        return self.page()

    # ------------------------------------------------------------------ langkah 6: ambil data
    @api.model
    def start(self, sales_id, purchase_id):
        mine = self._mine()
        mine._need('admin', 'link', 'company', 'people', 'basics')
        if mine.state == 'done':
            raise UserError(self.env._('Migrasinya sudah disahkan.'))
        people = self.env['res.users'].sudo().browse([sales_id or 0, purchase_id or 0]).exists().filtered(lambda user: user.active and not user.share)
        if {sales_id, purchase_id} - set(people.ids):
            raise UserError(self.env._('Pilih penjawab cadangan untuk penjualan dan pembelian. Mereka menjawab pertanyaan yang orangnya sudah tidak bekerja di sini.'))
        mine.write({'sales_id': sales_id, 'purchase_id': purchase_id, 'state': 'running', 'error': False, 'tries': 0})
        mine._plan()
        mine._wake()
        return self.page()

    def _plan(self):
        """Bagian yang dikerjakan, berurutan. Menjalankan ulang mengambil yang berubah saja."""
        self.env['clickerp.migration.item'].search([('migration_id', '=', self.id), ('status', '=', 'failed')]).write({'status': 'new', 'reason': False})     # yang gagal dicoba lagi
        have = {part.kind: part for part in self.part_ids}
        for sequence, kind in enumerate(self.env['clickerp.migration.part']._kinds()):
            if kind in have:
                have[kind].write({'phase': 'fetch', 'cursor': 0, 'sequence': sequence})
            else:
                self.env['clickerp.migration.part'].create({'migration_id': self.id, 'kind': kind, 'sequence': sequence})

    def _again(self, kind):
        """Terapkan lagi semua yang sudah diambil, misalnya setelah aturannya diperbaiki. Isian yang diubah orang tetap tidak ditimpa."""
        self.env.flush_all()
        self.env.cr.execute("UPDATE clickerp_migration_item SET status = 'ready' WHERE migration_id = %s AND kind = %s AND status = 'loaded' AND written IS NOT NULL", [self.id, kind])
        self.env['clickerp.migration.item'].invalidate_model(['status'])
        self.part_ids.filtered(lambda part: part.kind == kind).write({'phase': 'load', 'cursor': 0})

    def _repair_loaded(self):
        """Yang telanjur masuk sebelum aturannya dibetulkan: nama kontak, dan posisi pajak yang salah karena negara alamat kirimnya kosong."""
        self.ensure_one()
        self._again('partner')
        orders = self.env['sale.order'].with_company(self.company_id).with_context(**QUIET).search([('old_system', '=', True), ('company_id', '=', self.company_id.id), ('fiscal_position_id', '!=', False), ('partner_shipping_id.country_id', '=', False)])
        for order in orders:
            position = self.env['account.fiscal.position'].with_company(self.company_id)._get_fiscal_position(order.partner_id, order.partner_shipping_id)
            if order.fiscal_position_id != position:
                # langsung ke kolomnya: dokumennya terkunci, dan pajak di barisnya memang tidak boleh berubah
                self.env.cr.execute('UPDATE sale_order SET fiscal_position_id = %s WHERE id = %s', [position.id or None, order.id])
        orders.invalidate_recordset(['fiscal_position_id'])
        self._plan()      # sekalian mengambil perubahan terbaru: mata uang pemasok dan nomor lanjutannya ikut terisi
        self._wake()

    def _fetch_again(self, kind):
        """Ambil ulang seluruh isi satu bagian, karena sekarang lebih banyak isiannya yang dibawa. Yang diubah orang tetap tidak ditimpa."""
        self.part_ids.filtered(lambda part: part.kind == kind).write({'synced_at': False, 'newest': False})

    def _wake(self):
        self.env.ref('clickerp_migration.cron_work').sudo()._trigger()

    @api.model
    def _cron_work(self):
        for mine in self.sudo().search([('state', '=', 'running')]):
            if self.env.context.get('cron_end_time', float('inf')) - time.monotonic() <= SPARE:      # dipanggil lagi dalam giliran yang sama
                self.env['ir.cron']._commit_progress(0, remaining=1)
                return
            mine._work()

    def _breathe(self, count=0):
        """Simpan yang sudah jadi. Benar selama masih ada waktu."""
        if not self.env.context.get('ir_cron_progress_id'):
            self.env.flush_all()
            return True
        return self.env['ir.cron']._commit_progress(count, remaining=1) > SPARE

    def _work(self):
        """Lanjut dari titik terakhir. Kendala sambungan dicoba lagi beberapa kali, lalu menunggu orang."""
        self.ensure_one()
        try:
            source = self._source()
            for part in self.part_ids.sorted('sequence'):
                if not part._advance(source):
                    return self._wake()
        except (SourceError, UserError) as error:
            message = self._say(error) if isinstance(error, SourceError) else str(error)
            self.env.invalidate_all()
            self.write({'error': message, 'tries': self.tries + 1})
            _logger.warning('Migrasi %s berhenti sementara: %s', self.id, error.code if isinstance(error, SourceError) else 'pengaturan')
            if self.tries < TRIES:
                self.env.ref('clickerp_migration.cron_work').sudo()._trigger(at=fields.Datetime.add(fields.Datetime.now(), minutes=5 * self.tries))
            return None
        self.write({'error': False, 'tries': 0})
        return None

    def _progress(self):
        return [part._report() for part in self.part_ids.sorted('sequence')]

    @api.model
    def finish(self):
        """Hari pindah: pengambilan dikunci dan kuncinya dihapus."""
        mine = self._mine()
        if mine.state != 'running':
            raise UserError(self.env._('Belum ada data yang diambil.'))
        if left := [row['title'] for row in mine._progress() if not row['settled']]:
            raise UserError(self.env._('Belum bisa disahkan. Yang belum beres: %s.', ', '.join(left)))
        mine._before_finish()
        mine.write({'state': 'done', 'key_token': False})
        self.env['clickerp.migration.item'].sudo().search([('migration_id', '=', mine.id)])._forget_content()
        return self.page()

    # ------------------------------------------------------------------ email keluar
    @api.model
    def _held_mails(self, mails):
        """Email untuk orang luar selama migrasi berjalan. Undangan dan pemberitahuan untuk karyawan tetap terkirim."""
        if not mails or not self.sudo().search_count([('state', '=', 'running')], limit=1):
            return mails.browse()
        inside = {(email or '').strip().lower() for email in self.env['res.users'].sudo().search([('share', '=', False)]).mapped('email')}

        def outside(mail):
            direct = [part.strip().lower() for part in (mail.email_to or '').replace(';', ',').split(',') if part.strip()]
            return any(all(user.share for user in partner.user_ids) for partner in mail.sudo().recipient_ids) or any(address.rsplit('<', 1)[-1].strip('> ') not in inside for address in direct)
        return mails.filtered(outside)
