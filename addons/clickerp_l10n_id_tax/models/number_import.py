"""Impor nomor resmi dari Coretax: nomor Faktur Pajak ke faktur penjualan, dan nomor bukti potong ke bukti potong yang kita terbitkan.

Berkas dibaca apa adanya; kolomnya dikenali dari judulnya atau dari pilihan terakhir pengguna. Yang dicentang sendiri hanya pasangan yang pasti:
nomor dokumennya sama, nilainya sama, dan NPWP-nya tidak bertentangan. Nomor yang sudah terisi tidak pernah ditimpa."""
import hashlib
import re
from collections import Counter, defaultdict
from datetime import datetime

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.binary import BinaryBytes

from odoo.addons.clickerp_smartfill.lib.identifiers import digits
from odoo.addons.clickerp_smartfill.lib.tabular import TableError, read_table

KINDS = [('invoice', 'Nomor Faktur Pajak'), ('withholding', 'Nomor bukti potong')]
ROLES = [('number', 'Nomor resmi'), ('reference', 'Nomor dokumen kita (referensi)'), ('npwp', 'NPWP lawan transaksi'), ('date', 'Tanggal'),
         ('dpp', 'DPP'), ('tax', 'Nilai pajak'), ('status', 'Status')]
STATES = [('ready', 'Cocok'), ('check', 'Periksa dulu'), ('missing', 'Tidak ditemukan'), ('conflict', 'Nomor berbeda'),
          ('filled', 'Sudah terisi'), ('skipped', 'Dilewati')]
KEYWORDS = {
    'invoice': {
        'number': ['nomor faktur pajak', 'no faktur pajak', 'nomor seri faktur pajak', 'nomor faktur', 'tax invoice number'],
        'reference': ['referensi', 'reference', 'nomor referensi', 'nomor invoice', 'no invoice', 'nomor dokumen'],
        'npwp': ['npwp pembeli', 'npwp lawan transaksi', 'buyer tin', 'npwp'],
        'date': ['tanggal faktur pajak', 'tanggal faktur', 'tax invoice date', 'tanggal'],
        'dpp': ['harga jual penggantian dpp', 'harga jual penggantian', 'harga jual', 'dasar pengenaan pajak', 'dpp', 'tax base'],
        'tax': ['ppn', 'jumlah ppn', 'nilai ppn', 'vat'],
        'status': ['status faktur', 'status'],
    },
    'withholding': {
        'number': ['nomor bukti potong', 'nomor pemotongan', 'nomor bukti pemotongan', 'no bukti potong'],
        'reference': ['referensi', 'reference', 'nomor referensi', 'nomor dokumen', 'nomor dokumen referensi'],
        'npwp': ['npwp penerima penghasilan', 'npwp yang dipotong', 'npwp penerima', 'npwp dipotong', 'npwp nik', 'npwp'],
        'date': ['tanggal bukti potong', 'tanggal pemotongan', 'tanggal'],
        'dpp': ['dasar pengenaan pajak', 'dpp', 'penghasilan bruto', 'jumlah penghasilan bruto'],
        'tax': ['pph', 'pajak penghasilan', 'pph dipotong', 'jumlah pph', 'pph yang dipotong'],
        'status': ['status bukti potong', 'status'],
    },
}
NOT_OURS = ('penjual', 'pemotong', 'seller', 'nilai lain', 'barang mewah')
VOID = ('batal', 'cancel', 'tolak', 'reject', 'draf', 'konsep', 'diganti', 'amended', 'invalid')


def _plain(text):
    return re.sub(r'[^a-z0-9]+', ' ', (text or '').lower()).strip()


def _key(text):
    return re.sub(r'[^A-Z0-9]', '', (text or '').upper())


def _npwp(text):
    return digits(text).lstrip('0')


def parse_amount(text, native=False):
    """Angka dari teks; None bila bukan angka. `native`: berasal dari sel angka, jadi titik selalu desimal."""
    text = re.sub(r'(?i)rp|\s', '', text or '')
    if not re.fullmatch(r'-?[\d.,]+', text):
        return None
    if native and re.fullmatch(r'-?\d+(\.\d+)?', text):
        return float(text)
    if '.' in text and ',' in text:
        decimal = max('.', ',', key=text.rfind)
        text = text.replace(',' if decimal == '.' else '.', '').replace(decimal, '.')
    else:
        mark = ',' if ',' in text else '.'
        thousands = text.count(mark) > 1 or re.search(re.escape(mark) + r'\d{3}$', text)
        text = text.replace(mark, '' if thousands else '.')
    try:
        return float(text)
    except ValueError:
        return None


def parse_date(text):
    text = (text or '').strip()
    for size, pattern in ((10, '%Y-%m-%d'), (10, '%d/%m/%Y'), (10, '%d-%m-%Y')):
        try:
            return datetime.strptime(text[:size], pattern).date()
        except ValueError:
            continue
    return False


class TaxConfig(models.Model):
    _inherit = 'clickerp.tax.config'

    coretax_columns = fields.Json('Kolom Berkas Coretax yang Diingat')


class NumberImport(models.Model):
    _name = 'clickerp.tax.number.import'
    _description = 'Impor Nomor dari Coretax'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char('Nama Berkas', required=True, readonly=True)
    kind = fields.Selection(KINDS, 'Yang Diimpor', required=True, readonly=True, default='invoice')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    file = fields.Binary('Berkas', attachment=True, required=True, readonly=True)
    checksum = fields.Char(readonly=True, index=True)
    state = fields.Selection([('draft', 'Diperiksa'), ('done', 'Selesai'), ('undone', 'Dibatalkan')], 'Status', default='draft', readonly=True, tracking=True)
    column_ids = fields.One2many('clickerp.tax.number.import.column', 'import_id', 'Kolom Berkas')
    line_ids = fields.One2many('clickerp.tax.number.import.line', 'import_id', 'Baris')
    missing_columns = fields.Char(compute='_compute_missing_columns')
    earlier_note = fields.Char(compute='_compute_earlier_note')
    selected_count = fields.Integer('Akan Diisi', compute='_compute_counts')
    ready_count = fields.Integer('Cocok', compute='_compute_counts')
    attention_count = fields.Integer('Perlu Dilihat', compute='_compute_counts')
    filled_count = fields.Integer('Sudah Terisi', compute='_compute_counts')
    applied_count = fields.Integer('Terisi oleh Impor Ini', compute='_compute_counts')

    @api.depends('line_ids.state', 'line_ids.selected', 'line_ids.applied')
    def _compute_counts(self):
        for rec in self:
            states = Counter(rec.line_ids.mapped('state'))
            rec.selected_count = len(rec.line_ids.filtered('selected'))
            rec.ready_count = states['ready']
            rec.attention_count = states['check'] + states['missing'] + states['conflict']
            rec.filled_count = states['filled']
            rec.applied_count = len(rec.line_ids.filtered('applied'))

    @api.depends('column_ids.role')
    def _compute_missing_columns(self):
        labels = dict(ROLES)
        for rec in self:
            roles = set(rec.column_ids.mapped('role'))
            missing = [labels[r] for r in ('number', 'reference') if r not in roles]
            if not {'dpp', 'tax'} & roles:
                missing.append(self.env._('DPP atau nilai pajak'))
            rec.missing_columns = ', '.join(missing)

    @api.depends('checksum')
    def _compute_earlier_note(self):
        for rec in self:
            earlier = self.search([('checksum', '=', rec.checksum), ('kind', '=', rec.kind), ('company_id', '=', rec.company_id.id), ('state', '=', 'done'),
                                   ('id', '!=', rec._origin.id)], limit=1) if rec.checksum else self.browse()
            rec.earlier_note = self.env._('Berkas yang sama sudah diproses %(who)s pada %(when)s. Nomor yang sudah terisi dilewati.',
                                          who=earlier.write_uid.name, when=fields.Date.to_string(earlier.write_date)) if earlier else False

    # ------------------------------------------------------------------ membaca berkas
    @api.model
    def _start(self, kind, filename, content):
        record = self.create({'name': filename or 'coretax', 'kind': kind, 'file': BinaryBytes(content, filename or 'coretax'), 'checksum': hashlib.sha256(content).hexdigest()})
        record._read_columns()
        record._read_lines()
        return record

    def _table_rows(self):
        """(indeks baris judul, semua baris). Judul = baris yang paling banyak dikenali di antara 15 baris pertama."""
        self.ensure_one()
        try:
            rows = read_table(self.with_context(bin_size=False).file.content, self.name)
        except TableError as error:
            raise UserError(str(error)) from None
        if len(rows) < 2:
            raise UserError(self.env._('Berkas ini tidak berisi baris data.'))
        head = max(range(min(len(rows), 15)), key=lambda i: (len(self._guess_roles(rows[i])), -i))
        return head, rows

    def _guess_roles(self, header):
        """{indeks kolom: peran}: pilihan terakhir pengguna lebih dulu, lalu kata kunci judulnya."""
        names = [_plain(cell) for cell in header]
        remembered = (self.env['clickerp.tax.config']._get(self.company_id).sudo().coretax_columns or {}).get(self.kind) or {}
        result = {}
        for index, name in enumerate(names):
            role = remembered.get(name)
            if role and role not in result.values():
                result[index] = role
        for role, words in KEYWORDS[self.kind].items():
            if role in result.values():
                continue
            free = [i for i, name in enumerate(names) if name and i not in result and name not in remembered and not any(word in name for word in NOT_OURS)]
            for match in (lambda name, word: name == word, lambda name, word: name.startswith(word + ' ')):
                found = next((i for word in words for i in free if match(names[i], word)), None)
                if found is not None:
                    result[found] = role
                    break
        return result

    def _read_columns(self):
        head, rows = self._table_rows()
        roles = self._guess_roles(rows[head])
        sample = rows[head + 1] if len(rows) > head + 1 else []
        self.column_ids = [Command.clear()] + [
            Command.create({'position': i, 'name': title or self.env._('Kolom %s', i + 1), 'sample': sample[i] if i < len(sample) else '', 'role': roles.get(i)})
            for i, title in enumerate(rows[head])]

    def _parsed_rows(self):
        head, rows = self._table_rows()
        native = self.name.lower().endswith('.xlsx')
        position = {c.role: c.position for c in self.column_ids if c.role}
        result = []
        for number, row in enumerate(rows[head + 1:], head + 2):
            cell = lambda role: row[position[role]] if role in position and position[role] < len(row) else ''
            result.append({'row': number, 'number': cell('number'), 'reference': cell('reference'), 'npwp': cell('npwp'), 'date': parse_date(cell('date')),
                           'dpp': parse_amount(cell('dpp'), native), 'tax': parse_amount(cell('tax'), native), 'status': cell('status')})
        return result

    # ------------------------------------------------------------------ dokumen kita
    def _documents(self):
        """Rekaman yang boleh menerima nomor, beserta nama kolom nomornya."""
        self.ensure_one()
        if self.kind == 'invoice':
            return self.env['account.move'], 'clickerp_fp_number', [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('company_id', '=', self.company_id.id)]
        return self.env['clickerp.tax.withholding'], 'coretax_number', [('state', '=', 'issued'), ('company_id', '=', self.company_id.id)]

    def _facts(self, doc):
        """Nilai pembanding sebuah dokumen: DPP, pajak, NPWP, tanggal, dan toleransi pembulatan rupiah."""
        if self.kind == 'invoice':
            values = self.env['clickerp.tax.vat.period']._line_values(doc)
            return {'dpp': values['dpp'], 'tax': values['vat'], 'npwp': doc.commercial_partner_id.clickerp_npwp, 'date': values['fp_date'],
                    'tolerance': 1 + len(doc.invoice_line_ids)}
        return {'dpp': doc.dpp, 'tax': doc.amount, 'npwp': doc.partner_npwp, 'date': doc.date, 'tolerance': 1}

    def _differences(self, row, doc):
        """(jumlah hal yang cocok, [perbedaan])"""
        facts, same, wrong = self._facts(doc), 0, []
        for key, label in (('dpp', self.env._('DPP')), ('tax', self.env._('PPN') if self.kind == 'invoice' else self.env._('PPh'))):
            if row[key] is None:
                continue
            if abs(row[key] - facts[key]) <= facts['tolerance']:
                same += 1
            else:
                wrong.append(self.env._('%(label)s di berkas %(a)s, di sini %(b)s', label=label, a=self.currency_id.format(row[key]), b=self.currency_id.format(facts[key])))
        if row['npwp'] and _npwp(row['npwp']):
            if not facts['npwp']:
                wrong.append(self.env._('NPWP belum diisi di kontaknya'))
            elif _npwp(row['npwp']) != _npwp(facts['npwp']):
                wrong.append(self.env._('NPWP berbeda'))
        return same, wrong

    def _read_lines(self):
        """Pasangkan setiap baris berkas. Tidak ada yang ditulis ke dokumen di sini."""
        self.ensure_one()
        self.line_ids.unlink()
        if self.missing_columns:
            return
        Model, field, domain = self._documents()
        docs = Model.search(domain)
        by_name, by_number, by_day = {}, {}, defaultdict(list)
        for doc in docs:
            by_name[_key(doc.name)] = doc
            if doc[field]:
                by_number[digits(doc[field])] = doc
            else:
                by_day[doc.invoice_date if self.kind == 'invoice' else doc.date].append(doc)
        rows = self._parsed_rows()
        active = [row for row in rows if not any(word in row['status'].lower() for word in VOID)]
        owners = defaultdict(set)
        for row in active:
            owners[digits(row['number'])].add(_key(row['reference']))
        lines, seen, targets = [], set(), Counter()
        for row in rows:
            number = digits(row['number'])
            line = {'import_id': self.id, 'row': row['row'], 'number': row['number'], 'reference': row['reference'], 'npwp': row['npwp'], 'date': row['date'],
                    'dpp': row['dpp'] or 0.0, 'tax': row['tax'] or 0.0, 'selected': False}
            lines.append(line)
            state, note, doc = self._match(row, number, by_name, by_number, by_day, field)
            if row not in active:
                state, note, doc = 'skipped', self.env._('Status di Coretax: %s', row['status']), None
            elif state != 'skipped' and len(owners[number]) > 1:
                state, note = 'check', self.env._('Nomor ini dipakai lebih dari satu dokumen di berkas')
            elif state != 'skipped' and number in seen:
                state, note, doc = 'skipped', self.env._('Baris berulang'), None
            seen.add(number)
            line.update(state=state, note=note, doc=doc)
            if doc and state in ('ready', 'check'):
                targets[doc.id] += 1
        for line in lines:
            doc = line.pop('doc')
            if doc and line['state'] == 'ready' and targets[doc.id] > 1:
                line.update(state='check', note=self.env._('Beberapa nomor untuk dokumen yang sama'))
            closed = doc and line['state'] == 'ready' and self._closed_target(doc, line['date'])
            if closed:
                line.update(state='check', note=self.env._('Tanggal di Coretax jatuh di %s yang sudah ditutup', closed.name))
            line['selected'] = line['state'] == 'ready'
            line['move_id' if self.kind == 'invoice' else 'withholding_id'] = doc.id if doc else False
        self.env['clickerp.tax.number.import.line'].create(lines)

    def _closed_target(self, doc, day):
        """Masa tertutup yang akan dituju faktur ini bila tanggal dari berkasnya diisikan, padahal ia belum dihitung di sana."""
        Period = self.env['clickerp.tax.vat.period']
        if self.kind != 'invoice' or not day or doc.clickerp_fp_date or self.env['clickerp.tax.vat.line']._settled(doc):
            return Period
        return Period._closed(doc.company_id)._covering(doc.company_id, day)

    def _match(self, row, number, by_name, by_number, by_day, field):
        """(status, catatan, dokumen) untuk satu baris, sebelum melihat baris lainnya."""
        if 'e+' in row['number'].lower() or not 13 <= len(number) <= 17 and self.kind == 'invoice' or not row['number'].strip():
            return 'skipped', self.env._('Nomor tidak lengkap atau rusak. Unduh ulang berkasnya, dan jangan disimpan ulang lewat Excel.'), None
        candidates = [_key(row['reference'])] + [_key(part) for part in re.split(r'[\s;,|]+', row['reference'])]
        doc = next((by_name[key] for key in candidates if key and key in by_name), None)
        owner = by_number.get(number) if number else None
        if owner:
            if doc and doc != owner:
                return 'conflict', self.env._('Nomor ini sudah dipakai %s', owner.name), doc
            return 'filled', False, owner
        if doc:
            if doc[field]:
                return 'conflict', self.env._('Di sini sudah terisi %s dan tidak ditimpa', doc[field]), doc
            same, wrong = self._differences(row, doc)
            if wrong:
                return 'check', '; '.join(wrong), doc
            return ('ready', False, doc) if same else ('check', self.env._('Nilainya tidak dapat dibandingkan'), doc)
        near = []
        if row['date'] and _npwp(row['npwp']):
            for other in by_day.get(row['date'], []):
                same, wrong = self._differences(row, other)
                if same and not wrong:
                    near.append(other)
        if len(near) == 1:
            return 'check', self.env._('Nomor dokumennya tidak ada di berkas; NPWP, tanggal, dan nilainya sama'), near[0]
        if near:
            return 'missing', self.env._('Ada %s dokumen dengan NPWP, tanggal, dan nilai yang sama. Pilih salah satu.', len(near)), None
        return 'missing', self.env._('Belum ada dokumen terbit dengan nomor ini'), None

    # ------------------------------------------------------------------ tombol
    def action_reread(self):
        """Kolomnya diganti pengguna: cocokkan ulang dan ingat pilihannya."""
        for rec in self:
            if rec.state != 'draft':
                raise UserError(self.env._('Impor ini sudah selesai. Unggah berkasnya lagi bila perlu.'))
            chosen = [c.role for c in rec.column_ids if c.role]
            if len(chosen) != len(set(chosen)):
                raise UserError(self.env._('Satu peran hanya untuk satu kolom.'))
            rec._remember_columns()
            rec._read_lines()
        return True

    def _remember_columns(self):
        conf = self.env['clickerp.tax.config']._get(self.company_id).sudo()
        conf.coretax_columns = {**(conf.coretax_columns or {}), self.kind: {_plain(c.name): c.role or '' for c in self.column_ids}}

    def action_apply(self):
        self.ensure_one()
        self.check_access('write')
        if self.state != 'draft':
            raise UserError(self.env._('Impor ini sudah selesai.'))
        lines = self.line_ids.filtered('selected')
        if not lines:
            raise UserError(self.env._('Belum ada baris yang dicentang.'))
        Model, field, domain = self._documents()
        docs = lines.mapped('move_id' if self.kind == 'invoice' else 'withholding_id')
        docs.lock_for_update()
        docs.invalidate_recordset([field])
        allowed = Model.search(domain + [('id', 'in', docs.ids)])
        used = {digits(doc[field]) for doc in Model.search(domain + [(field, '!=', False)])}
        problems, taken = [], set()
        for line in lines:
            doc, number = line._document(), digits(line.number)
            if not doc or doc not in allowed:
                problems.append(self.env._('baris %s belum punya dokumen yang sudah terbit', line.row))
            elif doc[field]:
                problems.append(self.env._('%s sudah punya nomor', doc.name))
            elif doc in taken or number in used:
                problems.append(self.env._('nomor atau dokumen pada baris %s dipakai dua kali', line.row))
            elif closed := self._closed_target(doc, line.date):
                problems.append(self.env._('tanggal pada baris %(r)s jatuh di %(p)s yang sudah ditutup', r=line.row, p=closed.name))
            taken.add(doc)
            used.add(number)
        if problems:
            raise UserError(self.env._('Belum ada yang diisi: %s. Lepaskan centangnya, lalu coba lagi.', '; '.join(problems[:5])))
        settled = self.env['clickerp.tax.vat.line']._settled(docs).move_id if self.kind == 'invoice' else docs.browse()
        for line in lines:
            doc = line._document()
            values = {field: line.number.strip()}
            # Tanggal faktur menentukan masanya, jadi hanya dilengkapi bila kosong dan masanya belum ditutup.
            if self.kind == 'invoice' and line.date and not doc.clickerp_fp_date and doc not in settled:
                values['clickerp_fp_date'] = line.date
                line.date_filled = True
            doc.write(values)
        if self.kind == 'invoice':
            docs._message_log_batch(bodies={line.move_id.id: self.env._('Nomor Faktur Pajak %(n)s diisi dari berkas Coretax “%(f)s”.', n=line.number, f=self.name) for line in lines})
            self._refresh_vat_lines(docs)
        lines.applied = True
        self._remember_columns()
        self.state = 'done'
        self.message_post(body=self.env._('%s nomor diisi.', len(lines)))
        return True

    def _refresh_vat_lines(self, moves):
        """Rekap Masa PPN yang masih draf langsung memakai nomornya; masa yang tertutup tidak disentuh."""
        for vat in self.env['clickerp.tax.vat.line'].search([('move_id', 'in', moves.ids), ('period_id.state', '=', 'draft')]):
            values = vat.period_id._line_values(vat.move_id)
            vat.write({key: values[key] for key in ('fp_number', 'fp_date', 'credit', 'issue')})

    def action_undo(self):
        """Mengosongkan lagi nomor yang diisi impor ini, selama belum diubah orang lain."""
        self.ensure_one()
        self.check_access('write')
        if self.state != 'done':
            raise UserError(self.env._('Hanya impor yang sudah selesai yang dapat dibatalkan.'))
        _model, field, _domain = self._documents()
        lines = self.line_ids.filtered(lambda l: l.applied and l._document() and digits(l._document()[field]) == digits(l.number))
        settled = self.env['clickerp.tax.vat.line']._settled(lines.move_id).move_id
        if settled:
            raise UserError(self.env._('%s sudah masuk Masa PPN yang ditutup. Buka kembali masanya lebih dulu.', ', '.join(settled[:5].mapped('name'))))
        for line in lines:
            line._document().write({field: False, **({'clickerp_fp_date': False} if line.date_filled and line.move_id.clickerp_fp_date == line.date else {})})
        if self.kind == 'invoice':
            lines.move_id._message_log_batch(bodies={m.id: self.env._('Nomor Faktur Pajak dari berkas Coretax “%s” dibatalkan.', self.name) for m in lines.move_id})
            self._refresh_vat_lines(lines.move_id)
        lines.applied = False
        self.state = 'undone'
        self.message_post(body=self.env._('%s nomor dikosongkan lagi.', len(lines)))
        return True

    def unlink(self):
        if any(rec.state == 'done' for rec in self):
            raise UserError(self.env._('Impor yang sudah mengisi nomor disimpan sebagai riwayat. Batalkan dulu bila memang salah.'))
        return super().unlink()


class NumberImportColumn(models.Model):
    _name = 'clickerp.tax.number.import.column'
    _description = 'Kolom Berkas Coretax'
    _order = 'position, id'

    import_id = fields.Many2one('clickerp.tax.number.import', required=True, ondelete='cascade', index=True)
    position = fields.Integer(readonly=True)
    name = fields.Char('Kolom di Berkas', readonly=True)
    sample = fields.Char('Contoh Isi', readonly=True)
    role = fields.Selection(ROLES, 'Dipakai Sebagai')


class NumberImportLine(models.Model):
    _name = 'clickerp.tax.number.import.line'
    _description = 'Baris Impor Nomor Coretax'
    _order = 'row, id'

    import_id = fields.Many2one('clickerp.tax.number.import', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='import_id.company_id')
    currency_id = fields.Many2one(related='company_id.currency_id')
    row = fields.Integer('Baris', readonly=True)
    selected = fields.Boolean('Isi')
    number = fields.Char('Nomor Resmi', readonly=True)
    reference = fields.Char('Referensi di Berkas', readonly=True)
    npwp = fields.Char('NPWP', readonly=True)
    date = fields.Date('Tanggal', readonly=True)
    dpp = fields.Monetary('DPP', readonly=True)
    tax = fields.Monetary('Pajak', readonly=True)
    move_id = fields.Many2one('account.move', 'Faktur', domain="[('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('clickerp_fp_number', '=', False), ('company_id', '=', company_id)]")
    withholding_id = fields.Many2one('clickerp.tax.withholding', 'Bukti Potong', domain="[('state', '=', 'issued'), ('coretax_number', '=', False), ('company_id', '=', company_id)]")
    state = fields.Selection(STATES, 'Hasil', readonly=True)
    note = fields.Char('Keterangan', readonly=True)
    applied = fields.Boolean('Terisi', readonly=True)
    date_filled = fields.Boolean(readonly=True)

    def _document(self):
        self.ensure_one()
        return self.move_id if self.import_id.kind == 'invoice' else self.withholding_id

    @api.onchange('move_id', 'withholding_id')
    def _onchange_document(self):
        """Dipilih sendiri oleh pengguna: ikut diisi, dan perbedaannya tetap ditulis."""
        for line in self:
            doc = line._document()
            if line.state not in ('missing', 'check', 'ready'):
                continue
            line.selected = bool(doc)
            if doc:
                row = {'dpp': line.dpp or None, 'tax': line.tax or None, 'npwp': line.npwp}
                _same, wrong = line.import_id._origin._differences(row, doc._origin)
                line.state, line.note = 'check', '; '.join([self.env._('Dipilih sendiri')] + wrong)
            else:
                line.state, line.note = 'missing', False


class NumberImportStart(models.TransientModel):
    _name = 'clickerp.tax.number.import.start'
    _description = 'Unggah Berkas Coretax'

    kind = fields.Selection(KINDS, 'Yang Diimpor', required=True, default='invoice')
    file = fields.Binary('Berkas dari Coretax', required=True, attachment=False)
    filename = fields.Char()

    def action_read(self):
        self.ensure_one()
        record = self.env['clickerp.tax.number.import']._start(self.kind, self.filename, self.file.content)
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'view_mode': 'form', 'views': [(False, 'form')]}
