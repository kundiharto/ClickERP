import hashlib
import json
from collections import Counter

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.sql import escape_psql
from odoo.tools.misc import format_date, formatLang

from odoo.addons.clickerp_smartfill.lib.identifiers import normalize_account

from .parsers import ParseError, parse_file

OPTION_FIELDS = ('has_header', 'delimiter', 'date_format', 'decimal', 'col_date', 'col_label', 'col_partner',
                 'col_amount', 'col_debit', 'col_credit', 'col_balance', 'col_ref', 'col_account')


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    clickerp_import_id = fields.Char('ID Impor', index=True, copy=False, readonly=True,
                                     help='Sidik jari transaksi hasil impor, dipakai untuk mencegah duplikat saat file yang sama diimpor ulang.')
    clickerp_partner_confidence = fields.Selection([('high', 'Dari nomor rekening'), ('medium', 'Dari nama, perlu dicek')], 'Asal Mitra',
                                                   copy=False, readonly=True, help='Bagaimana mitra ditemukan saat impor.')


class ClickerpBankImport(models.TransientModel):
    _name = 'clickerp.bank.import'
    _description = 'Impor mutasi bank'

    journal_id = fields.Many2one('account.journal', 'Jurnal', required=True, domain="[('type', 'in', ('bank', 'cash', 'credit'))]",
                                 default=lambda self: self.env.context.get('default_journal_id') or self.env['account.journal'].search(
                                     [('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1))
    file = fields.Binary('File mutasi', required=True, attachment=False)
    filename = fields.Char('Nama file')
    file_format = fields.Selection([
        ('auto', 'Deteksi otomatis'), ('camt', 'SEPA Cash Management (CAMT.053)'), ('csv', 'Comma-separated values (CSV)'),
        ('xlsx', 'Excel (XLSX)'), ('ofx', 'Open Financial Exchange (OFX)'), ('qif', 'Quicken Interchange Format (QIF)')],
        'Format', default='auto', required=True)
    # opsi CSV/XLSX
    has_header = fields.Boolean('Baris pertama adalah judul kolom', default=True)
    delimiter = fields.Selection([(',', 'Koma (,)'), (';', 'Titik koma (;)'), ('\t', 'Tab'), ('|', 'Garis tegak (|)')], 'Pemisah',
                                 help='Kosongkan untuk deteksi otomatis.')
    date_format = fields.Selection([('%d/%m/%Y', 'DD/MM/YYYY'), ('%Y-%m-%d', 'YYYY-MM-DD'), ('%d-%m-%Y', 'DD-MM-YYYY'),
                                    ('%m/%d/%Y', 'MM/DD/YYYY'), ('%d.%m.%Y', 'DD.MM.YYYY')], 'Format tanggal',
                                   help='Kosongkan untuk deteksi otomatis (DD/MM/YYYY didahulukan).')
    decimal = fields.Selection([('.', 'Titik (1,234.56)'), (',', 'Koma (1.234,56)')], 'Pemisah desimal', help='Kosongkan untuk deteksi otomatis.')
    col_date = fields.Char('Kolom tanggal')
    col_label = fields.Char('Kolom label')
    col_partner = fields.Char('Kolom mitra')
    col_amount = fields.Char('Kolom jumlah')
    col_debit = fields.Char('Kolom debit')
    col_credit = fields.Char('Kolom kredit')
    col_balance = fields.Char('Kolom saldo')
    col_ref = fields.Char('Kolom referensi')
    col_account = fields.Char('Kolom nomor rekening')
    result = fields.Text('Hasil uji', readonly=True)

    def _opts(self):
        return {k: self[k] for k in OPTION_FIELDS}

    @api.onchange('journal_id')
    def _onchange_journal_options(self):
        """Pakai lagi pemetaan kolom dari impor terakhir jurnal ini, kecuali pengguna sudah mengisi pemetaan sendiri."""
        if any(self[k] for k in OPTION_FIELDS if k != 'has_header'):
            return
        saved = json.loads(self.journal_id.clickerp_import_options or '{}')
        for key in OPTION_FIELDS:
            if key in saved:
                self[key] = saved[key]

    def _parse(self):
        self.ensure_one()
        try:
            content = self.file.content if self.file else b''
            return parse_file(content, self.filename or (self.file.filename if self.file else ''), self.file_format, self._opts())
        except ParseError as exc:
            raise UserError(str(exc)) from exc

    def _fingerprints(self, rows):
        """Sidik jari stabil; baris identik di file yang sama dibedakan oleh urutan kemunculannya."""
        seen, out = Counter(), []
        for r in rows:
            base = '|'.join([str(self.journal_id.id), str(r['date']), f"{r['amount']:.4f}", r['payment_ref'] or '', r.get('ref') or '',
                             r.get('partner_name') or ''])
            seen[base] += 1
            out.append(hashlib.sha1(f'{base}|{seen[base]}'.encode()).hexdigest())
        return out

    def _split_duplicates(self, rows):
        fps = self._fingerprints(rows)
        existing = set(self.env['account.bank.statement.line'].search(
            [('journal_id', '=', self.journal_id.id), ('clickerp_import_id', 'in', fps)]).mapped('clickerp_import_id'))
        new = [(r, fp) for r, fp in zip(rows, fps) if fp not in existing]
        return new, len(rows) - len(new)

    def action_test(self):
        self.ensure_one()
        fmt, rows, meta = self._parse()
        new, dup = self._split_duplicates(rows)
        total = sum(r['amount'] for r in rows)
        dates = [r['date'] for r in rows]
        sample = '\n'.join(f"  {format_date(self.env, r['date'])}  {formatLang(self.env, r['amount'], digits=2):>16}  {r['payment_ref'][:50]}" for r in rows[:5])
        self.result = (f"Format terdeteksi: {fmt.upper()}\nBaris terbaca: {len(rows)} ({format_date(self.env, min(dates))} s/d {format_date(self.env, max(dates))})\n"
                       f"Baru: {len(new)} · Duplikat (akan dilewati): {dup}\nSelisih bersih: {formatLang(self.env, total, digits=2)}\n\nContoh:\n{sample}")
        return {'type': 'ir.actions.act_window', 'name': self.env._('Impor Mutasi Bank'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def _match_partner(self, row):
        """{'partner', 'confidence'}: nomor rekening = yakin; nama persis dan unik = perlu dicek; ragu = tidak ditebak."""
        Partner = self.env['res.partner']
        if row.get('account_number'):
            bank = self.env['res.partner.bank'].search([('sanitized_account_number', '=', normalize_account(row['account_number']))])
            if len(bank.partner_id) == 1:
                return {'partner': bank.partner_id, 'confidence': 'high'}
        if row.get('partner_name'):
            found = Partner.search([('name', '=ilike', escape_psql(row['partner_name'].strip()))], limit=2)
            if len(found) == 1:
                return {'partner': found, 'confidence': 'medium'}
        return {'partner': Partner, 'confidence': False}

    def action_import(self):
        self.ensure_one()
        fmt, rows, meta = self._parse()
        new, dup = self._split_duplicates(rows)
        if not new:
            raise UserError(f'Semua {len(rows)} transaksi sudah pernah diimpor (duplikat). Tidak ada yang ditambahkan.')
        new.sort(key=lambda x: x[0]['date'])
        statement = self.env['account.bank.statement'].create({
            'journal_id': self.journal_id.id, 'reference': self.filename or f'Impor {fmt.upper()}'})
        lines = self.env['account.bank.statement.line']
        for r, fp in new:
            match = self._match_partner(r)
            lines |= lines.create({
                'journal_id': self.journal_id.id, 'statement_id': statement.id, 'date': r['date'], 'payment_ref': r['payment_ref'],
                'amount': r['amount'], 'partner_id': match['partner'].id or False, 'partner_name': r.get('partner_name'),
                'clickerp_partner_confidence': match['confidence'], 'clickerp_import_id': fp})
        if fmt in ('csv', 'xlsx'):
            # sudo: pengimpor belum tentu berhak mengubah jurnal; yang ditulis hanya ingatan pemetaan kolom.
            self.journal_id.sudo().clickerp_import_options = json.dumps({k: v for k, v in self._opts().items() if v or k == 'has_header'})
        end = meta.get('balance_end')
        if end is None and new[-1][0].get('balance') is not None:
            end = new[-1][0]['balance']
        if end is not None:
            statement.balance_end_real = end
        statement.message_post(body=f'Impor {fmt.upper()}: {len(new)} transaksi ditambahkan, {dup} duplikat dilewati.') if hasattr(statement, 'message_post') else None
        return {'type': 'ir.actions.act_window', 'name': f'Hasil impor: {len(new)} transaksi', 'res_model': 'account.bank.statement.line',
                'view_mode': 'list,form', 'views': [(self.env.ref('clickerp_bank_import.view_import_result_list').id, 'list'), (False, 'form')],
                'domain': [('id', 'in', lines.ids)]}


class AccountJournal(models.Model):
    _inherit = 'account.journal'

    clickerp_import_options = fields.Text('Opsi Impor Terakhir', copy=False, readonly=True)

    def action_clickerp_import_file(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Impor file', 'res_model': 'clickerp.bank.import', 'view_mode': 'form',
                'target': 'new', 'context': {'default_journal_id': self.id}}
