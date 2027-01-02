"""Ruang antara: satu baris per data di sistem lama, beserta nasibnya. Bagian (part) menjalankan satu jenis data dari awal sampai cocok."""
import hashlib
import json
import logging

from odoo import api, fields, models

from ..lib.source import SourceError
from .quiet import HUSHED, QUIET
from .migration import BATCH

_logger = logging.getLogger(__name__)
STATUS = [('new', 'Baru diambil'), ('ready', 'Siap dimasukkan'), ('asking', 'Menunggu jawaban'), ('loaded', 'Masuk'), ('merged', 'Digabung'), ('skipped', 'Tidak dibawa'), ('failed', 'Gagal')]
PHASES = ['fetch', 'judge', 'load', 'extra', 'done']
CHUNK = 100


def fingerprint(payload):
    return hashlib.sha1(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


class MigrationItem(models.Model):
    _name = 'clickerp.migration.item'
    _description = 'Data di Ruang Antara'
    _order = 'id'

    migration_id = fields.Many2one('clickerp.migration', required=True, ondelete='cascade')
    kind = fields.Char(required=True)
    source_id = fields.Integer(required=True)
    status = fields.Selection(STATUS, required=True, default='new')
    reason = fields.Char(help='Sebab tidak dibawa atau gagal')
    payload = fields.Json()
    print = fields.Char('Sidik isi')
    parent_ref = fields.Integer()
    group_ref = fields.Integer(help='Perusahaan utamanya di sistem lama')
    keys = fields.Json()
    written = fields.Json(help='Nilai yang pernah ditulis, untuk mengenali isian yang kemudian diubah orang')
    kept = fields.Integer('Isian yang dipertahankan karena sudah diubah orang')
    merged_ref = fields.Integer(help='Digabung ke data asal nomor ini')
    weight = fields.Json(help='Banyak pesanan, pembelian, penawaran, dan peluang perusahaannya di sistem lama')
    res_id = fields.Integer()
    pictured = fields.Boolean('Gambarnya sudah diambil')
    gone = fields.Boolean('Sudah dihapus di sistem lama')

    _source_unique = models.Constraint('unique(migration_id, kind, source_id)', 'Data ini sudah diambil.')
    _status_idx = models.Index('(migration_id, kind, status)')

    @api.model
    def _find(self, migration, kind, *domain):
        return self.search([('migration_id', '=', migration.id), ('kind', '=', kind), *domain])

    @api.model
    def _take(self, migration, kind, rows):
        """rows: [(nomor asal, isi, kolom tambahan)]. Yang isinya sama persis tidak disentuh."""
        have = {item.source_id: item for item in self._find(migration, kind, ('source_id', 'in', [row[0] for row in rows]))}
        fresh = []
        for source_id, payload, extra in rows:
            mark = fingerprint(payload)
            item = have.get(source_id)
            if not item:
                fresh.append({'migration_id': migration.id, 'kind': kind, 'source_id': source_id, 'payload': payload, 'print': mark, **extra})
            elif item.print != mark:
                item.write({'payload': payload, 'print': mark, 'status': 'new' if item.status != 'asking' else 'asking', 'pictured': False, 'gone': False, **extra})
        self.create(fresh)

    @api.model
    def _map(self, migration, kind, source_ids):
        """{nomor asal: nomor di sini} untuk yang sudah ada tujuannya. Yang digabung menunjuk ke penggantinya."""
        return {item.source_id: item.res_id for item in self._find(migration, kind, ('source_id', 'in', list({ref for ref in source_ids if ref})), ('res_id', '!=', 0))}

    def _settle(self, record, values):
        """Tulis nilai ke record, kecuali isian yang sudah diubah orang sejak terakhir ditulis."""
        self.ensure_one()
        written, changed, kept = dict(self.written or {}), {}, 0
        for name, value in values.items():
            now = self._plain(record, name)
            if name in written and written[name] != now:
                kept += 1
            elif now != value:
                changed[name] = value
        if changed:
            record.write(changed)
        self._remember(record, [name for name in values if name not in written or name in changed], kept=kept)

    def _remember(self, record, names, **extra):
        self.write({'status': 'loaded', 'reason': False, 'res_id': record.id, 'written': {**(self.written or {}), **{name: self._plain(record, name) for name in names}}, **extra})

    @staticmethod
    def _plain(record, name):
        value = record[name]
        if isinstance(value, models.BaseModel):
            return value.id or False
        return str(value) if value and record._fields[name].type in ('html', 'date', 'datetime') else value or False

    def _forget_content(self):
        """Setelah disahkan, yang tersisa hanya pasangan nomornya. Data pribadinya dihapus dari ruang antara."""
        self.write({'payload': False, 'keys': False, 'written': False})


class MigrationPart(models.Model):
    _name = 'clickerp.migration.part'
    _description = 'Bagian Migrasi'
    _order = 'sequence, id'

    migration_id = fields.Many2one('clickerp.migration', required=True, ondelete='cascade')
    kind = fields.Char(required=True)
    sequence = fields.Integer()
    phase = fields.Selection([(phase, phase) for phase in PHASES], required=True, default='fetch')
    cursor = fields.Integer()
    synced_at = fields.Char(help='Waktu ubah terakhir yang sudah diambil, menurut jam sistem lama')
    newest = fields.Char()
    total = fields.Integer('Jumlah di sistem lama')
    facts = fields.Json()

    _kind_unique = models.Constraint('unique(migration_id, kind)', 'Bagian ini sudah ada.')

    @api.model
    def _kinds(self):
        return ['partner', 'owner', 'brand', 'product', 'supplier', 'place', 'lot', 'stock', 'term', 'rate', 'lead', 'inquiry', 'sale', 'purchase', 'picking', 'invoice', 'shift', 'warranty', 'repair', 'rest', 'talk', 'letter', 'file', 'offer', 'brochure', 'paper']

    def _worker(self):
        """Pengolah jenis data ini, sebagai sistem dan tanpa suara."""
        return self.env[f'clickerp.migration.{self.kind}'].sudo().with_context(**QUIET, active_test=False, allowed_company_ids=self.migration_id.company_id.ids, lang=self.env.user.lang)

    def _advance(self, source):
        """Benar bila bagian ini selesai sejauh yang bisa; salah bila waktunya habis dan perlu dilanjutkan."""
        self.ensure_one()
        worker, item = self._worker().with_context(migration_source=source, migration_id=self.migration_id.id), self.env['clickerp.migration.item']
        while self.phase != 'done':
            if self.phase == 'fetch':
                rows = worker._pull(self, source)
                if rows:
                    item._take(self.migration_id, self.kind, worker._shape(self, rows))
                    self.cursor = max(row['id'] for row in rows)
                    self.newest = max([self.newest or '', *(row.get('write_date') or row.get('create_date') or '' for row in rows)])
                else:
                    self.write({'phase': 'judge', 'cursor': 0, 'synced_at': self.newest or self.synced_at, 'total': worker._total(self, source)})
                    worker._missing(self, source)
                done = len(rows)
            elif self.phase == 'judge':
                self.facts = {**(self.facts or {}), **worker._facts(self, source)}
                worker._judge(self)
                self.phase, done = 'load', 1
            elif self.phase == 'load':
                done = worker._load_some(self)
                if not done:
                    self.write({'phase': 'extra', 'cursor': 0})
            else:
                done = worker._extra(self, source)
                if not done:
                    self.write({'phase': 'done', 'cursor': 0})
            if not self.migration_id._breathe(done):
                return False
        return True

    def _report(self):
        """Hitungan yang harus seimbang: yang ada di sana = masuk + digabung + tidak dibawa + menunggu + gagal."""
        worker = self._worker()
        mine = [('migration_id', '=', self.migration_id.id), ('kind', '=', self.kind), ('gone', '=', False)]
        counts = {status: count for status, count in self.env['clickerp.migration.item']._read_group(mine, ['status'], ['__count'])}
        reasons = self.env['clickerp.migration.item']._read_group([*mine, ('status', 'in', ('skipped', 'failed'))], ['reason'], ['__count'])
        taken = sum(counts.values())
        waiting = counts.get('new', 0) + counts.get('ready', 0)
        return {
            'kind': self.kind, 'title': worker._title, 'phase': self.phase, 'total': self.total, 'taken': taken, 'loaded': counts.get('loaded', 0), 'merged': counts.get('merged', 0),
            'skipped': counts.get('skipped', 0), 'asking': counts.get('asking', 0), 'failed': counts.get('failed', 0), 'waiting': waiting,
            'reasons': sorted(({'label': worker._reasons()[reason], 'count': count} for reason, count in reasons if reason in worker._reasons()), key=lambda row: -row['count']),
            'gap': self.total - taken if self.phase in ('load', 'extra', 'done') else 0,
            'settled': self.phase == 'done' and not waiting and not counts.get('asking') and not counts.get('failed') and self.total == taken,
        }


class MigrationWorker(models.AbstractModel):
    """Yang harus disediakan tiap jenis data."""
    _name = 'clickerp.migration.worker'
    _description = 'Pengolah Data Migrasi'
    _title, _model, _wanted = '', '', ()
    _picture = ''       # isian gambarnya di kedua sistem
    _picture_at = ''    # tempat gambarnya tersimpan di sana, bila isiannya hanya meminjam
    _after = {}         # {kolom rujukan: jenis data yang harus masuk lebih dulu}
    _waits = False      # 'orders' bila juga menunggu pesanannya. `keys` memuat “jenis:nomor” kontak dan produk yang dirujuk; yang masih ditanyakan ditunggu

    def _reasons(self):
        return {}

    def _domain(self, part, source):
        """Dari awal bila belum pernah; sesudahnya hanya yang berubah."""
        return [('id', '>', part.cursor), *([('write_date', '>=', part.synced_at)] if part.synced_at else []), *self._scope(source)]

    def _scope(self, source):
        """Syarat yang selalu berlaku, juga untuk menghitung jumlahnya di sana."""
        return []

    def _pull(self, part, source):
        return source.rows(self._model, self._domain(part, source), ['write_date', *self._wanted], limit=BATCH, order='id')

    def _total(self, part, source):
        return source.count(self._model, self._scope(source))

    def _missing(self, part, source):
        """Yang dihapus di sistem lama sejak terakhir diambil. Yang sudah masuk dibiarkan, yang belum tidak jadi dibawa."""
        Item = self.env['clickerp.migration.item']
        items = Item._find(part.migration_id, part.kind, ('gone', '=', False))
        if len(items) <= part.total:
            return
        there = {row['id'] for row in source.rows(self._model, self._scope(source), ['write_date'])}
        lost = items.filtered(lambda item: item.source_id not in there)
        lost.gone = True
        lost.filtered(lambda item: not item.res_id).write({'status': 'skipped', 'reason': False})

    def _shape(self, part, rows):
        return [(row['id'], {name: value for name, value in row.items() if name not in ('id', 'write_date')}, {}) for row in rows]

    def _facts(self, part, source):
        return {}

    def _judge(self, part):
        self.env['clickerp.migration.item']._find(part.migration_id, part.kind, ('status', '=', 'new')).status = 'ready'

    def _load_some(self, part):
        """Masukkan sebagian; kembalikan jumlah yang diproses, 0 bila tidak ada lagi yang bisa."""
        items = self._next(part)
        if items:
            self.env.cr.cache[HUSHED] = True
            try:
                with self.env.cr.savepoint():
                    self._load(part, items)
            except SourceError:
                raise       # sambungannya yang bermasalah, bukan datanya
            except Exception:  # noqa: BLE001
                for item in items:      # satu yang rusak tidak menahan yang lain
                    self.env.invalidate_all()
                    try:
                        with self.env.cr.savepoint():
                            self._load(part, item)
                    except SourceError:
                        raise
                    except Exception as error:  # noqa: BLE001
                        _logger.warning('Migrasi: %s %s gagal masuk', item.kind, item.source_id, exc_info=True)
                        item.write({'status': 'failed', 'reason': ' '.join(str(error).split())[:200] or type(error).__name__})
            finally:
                self.env.cr.cache.pop(HUSHED, None)
        return len(items)

    def _final(self, migration, number, kind='partner'):
        """Nomor yang akhirnya dipertahankan, menelusuri penggabungan berantai."""
        seen = set()
        while number not in seen:
            seen.add(number)
            number = self.env['clickerp.migration.item'].sudo()._find(migration, kind, ('source_id', '=', number)).merged_ref or number
        return number

    def _next(self, part, limit=CHUNK):
        """Yang siap. Bila rujukannya belum masuk, misalnya masih ditanyakan, datanya menunggu."""
        self.env.flush_all()
        joins, tests = '', ''
        for index, (column, kind) in enumerate(self._after.items()):        # keduanya ditulis di kode, bukan datang dari luar
            joins += f" LEFT JOIN clickerp_migration_item r{index} ON r{index}.migration_id = i.migration_id AND r{index}.kind = '{kind}' AND r{index}.source_id = i.{column}"
            tests += f" AND (r{index}.id IS NULL OR r{index}.res_id > 0 OR r{index}.status IN ('skipped', 'failed'))"
        values = [part.migration_id.id, part.kind]
        if self._waits:
            self.env.cr.execute("SELECT array_agg(kind || ':' || source_id) FROM clickerp_migration_item WHERE migration_id = %s AND kind IN ('partner', 'product') AND COALESCE(res_id, 0) = 0 AND status IN ('asking', 'ready', 'new')", [part.migration_id.id])
            held = self.env.cr.fetchone()[0] or []
            if self._waits == 'orders':     # kiriman dan faktur menunggu pesanannya, supaya hubungannya tidak putus
                self.env.cr.execute("""SELECT array_agg(i.kind || '_line:' || (l->>'id')) FROM clickerp_migration_item i CROSS JOIN LATERAL jsonb_array_elements(i.payload->'lines') l
                                        WHERE i.migration_id = %s AND i.kind IN ('sale', 'purchase') AND COALESCE(i.res_id, 0) = 0 AND i.status IN ('ready', 'new')""", [part.migration_id.id])
                held += self.env.cr.fetchone()[0] or []
            if held:
                tests += ' AND NOT COALESCE(i.keys ?| %s, false)'
                values.append(held)
        self.env.cr.execute(f"SELECT i.id FROM clickerp_migration_item i{joins} WHERE i.migration_id = %s AND i.kind = %s AND i.status = 'ready'{tests} ORDER BY i.id LIMIT %s", [*values, limit])
        return self.env['clickerp.migration.item'].browse([row[0] for row in self.env.cr.fetchall()])

    def _load(self, part, items):
        raise NotImplementedError

    def _pictured(self, source):
        """Yang bergambar di sana; gambarnya sendiri diambil belakangan, sedikit demi sedikit."""
        return {'pictured': [row['id'] for row in source.rows(self._model, [(self._picture_at or self._picture, '!=', False)], ['write_date'])]}

    def _extra(self, part, source):
        if not self._picture:
            return 0
        Item = self.env['clickerp.migration.item']
        items = Item.search([('migration_id', '=', part.migration_id.id), ('kind', '=', part.kind), ('pictured', '=', False), ('res_id', '!=', 0), ('source_id', 'in', part.facts.get('pictured') or [])], limit=10, order='id')
        pictures = {row['id']: row[self._picture] for row in source.rows(self._model, [('id', 'in', items.mapped('source_id'))], [self._picture])} if items else {}
        for item in items:
            record = self.env[self._target or self._model].browse(item.res_id).exists()
            if record and not record[self._picture] and pictures.get(item.source_id) and self._may_picture(part, record):
                try:
                    with self.env.cr.savepoint():
                        record[self._picture] = pictures[item.source_id]
                        self.env.flush_all()
                except Exception:  # noqa: BLE001 - gambar rusak tidak menahan datanya
                    record.invalidate_recordset()
        items.pictured = True
        return len(items)

    _target = ''

    def _may_picture(self, part, record):
        return True

    def _variants(self, migration, templates):
        """{nomor produk induk: nomor varian pertamanya} di sistem lama. Pemasok dan berkas menunjuk ke induknya."""
        found = {}
        for item in self.env['clickerp.migration.item']._find(migration, 'product', ('group_ref', 'in', list(set(templates)))).sorted('source_id', reverse=True):
            found[item.group_ref] = item.source_id
        return found
