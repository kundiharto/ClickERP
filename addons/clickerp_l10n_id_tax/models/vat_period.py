import calendar
from collections import Counter
from datetime import date

from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from . import exporters

MONTHS = [(str(i), n) for i, n in enumerate(
    ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'], 1)]


class VatPeriod(models.Model):
    _name = 'clickerp.tax.vat.period'
    _description = 'Masa PPN'
    _inherit = ['mail.thread']
    _order = 'date_from desc'

    name = fields.Char('Masa PPN', compute='_compute_dates', store=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    year = fields.Integer('Tahun', required=True, default=lambda s: fields.Date.context_today(s).year)
    month = fields.Selection(MONTHS, 'Bulan', required=True, default=lambda s: str(fields.Date.context_today(s).month))
    date_from = fields.Date(compute='_compute_dates', store=True)
    date_to = fields.Date(compute='_compute_dates', store=True)
    state = fields.Selection([('draft', 'Draf'), ('closed', 'Ditutup')], 'Status', default='draft', required=True, copy=False, tracking=True)
    line_ids = fields.One2many('clickerp.tax.vat.line', 'period_id', 'Faktur Pajak', readonly=True)

    out_dpp = fields.Monetary('DPP Penyerahan', compute='_compute_totals', store=True, currency_field='currency_id')
    out_vat = fields.Monetary('PPN Keluaran', compute='_compute_totals', store=True, currency_field='currency_id')
    out_collected = fields.Monetary('PPN Dipungut Pemungut', compute='_compute_totals', store=True, currency_field='currency_id',
                                    help='PPN keluaran yang dipungut pemungut (WAPU); tidak disetor sendiri.')
    in_dpp = fields.Monetary('DPP Perolehan', compute='_compute_totals', store=True, currency_field='currency_id')
    in_vat_creditable = fields.Monetary('PPN Masukan Dapat Dikreditkan', compute='_compute_totals', store=True, currency_field='currency_id')
    in_vat_not_creditable = fields.Monetary('PPN Masukan Tidak Dapat Dikreditkan', compute='_compute_totals', store=True, currency_field='currency_id')
    carry_in = fields.Monetary('Kompensasi dari Masa Sebelumnya', readonly=True, copy=False, currency_field='currency_id')
    net = fields.Monetary('Selisih (+ kurang / − lebih bayar)', compute='_compute_totals', store=True, currency_field='currency_id')
    underpaid = fields.Monetary('PPN Kurang Bayar', compute='_compute_totals', store=True, currency_field='currency_id')
    overpaid = fields.Monetary('PPN Lebih Bayar', compute='_compute_totals', store=True, currency_field='currency_id')
    amount_total = fields.Monetary('Nilai Penutupan', compute='_compute_totals', store=True, currency_field='currency_id',
                                   help='Dipakai sebagai nominal gerbang persetujuan.')
    overpaid_action = fields.Selection([('compensate', 'Dikompensasikan ke masa berikutnya'), ('refund', 'Diminta pengembalian (restitusi)')],
                                       'Penanganan Lebih Bayar', default='compensate', required=True, tracking=True)
    issue_count = fields.Integer('Faktur Bermasalah', compute='_compute_totals', store=True)
    fp_open_count = fields.Integer('Belum Diurus di Coretax', compute='_compute_fp_open_count',
                                   help='Faktur Pajak masa ini yang fakturnya sudah ditarik, tetapi belum diganti atau dibatalkan di Coretax.')
    move_id = fields.Many2one('account.move', 'Jurnal Penutup', readonly=True, copy=False)
    closed_by = fields.Many2one('res.users', 'Ditutup oleh', readonly=True, copy=False)
    closed_date = fields.Datetime('Ditutup pada', readonly=True, copy=False)
    close_reason = fields.Char('Alasan Ditutup dengan Masalah', readonly=True, copy=False)
    due_pay = fields.Date('Batas Setor', compute='_compute_dates', store=True,
                          help='Akhir bulan berikutnya (ketentuan umum; verifikasi terhadap aturan berlaku).')
    due_report = fields.Date('Batas Lapor', compute='_compute_dates', store=True)

    _period_unique = models.Constraint('unique(company_id, year, month)', 'Masa PPN ini sudah ada untuk perusahaan tersebut.')

    @api.depends('year', 'month')
    def _compute_dates(self):
        for p in self:
            if not (p.year and p.month):
                p.name = p.date_from = p.date_to = p.due_pay = p.due_report = False
                continue
            m = int(p.month)
            p.date_from = date(p.year, m, 1)
            p.date_to = date(p.year, m, calendar.monthrange(p.year, m)[1])
            p.name = 'Masa PPN %02d/%d' % (m, p.year)
            ny, nm = (p.year + 1, 1) if m == 12 else (p.year, m + 1)
            p.due_pay = date(ny, nm, calendar.monthrange(ny, nm)[1])
            p.due_report = p.due_pay

    @api.depends('line_ids.dpp', 'line_ids.vat', 'line_ids.direction', 'line_ids.credit', 'line_ids.collected', 'line_ids.issue', 'carry_in')
    def _compute_totals(self):
        for p in self:
            out = p.line_ids.filtered(lambda l: l.direction == 'out')
            inn = p.line_ids.filtered(lambda l: l.direction == 'in')
            p.out_dpp = sum(out.mapped('dpp'))
            p.out_vat = sum(out.mapped('vat'))
            p.out_collected = sum(out.mapped('collected'))
            p.in_dpp = sum(inn.mapped('dpp'))
            p.in_vat_creditable = sum(inn.filtered(lambda l: l.credit == 'creditable').mapped('vat'))
            p.in_vat_not_creditable = sum(inn.filtered(lambda l: l.credit != 'creditable').mapped('vat'))
            p.net = p.out_vat - p.out_collected - p.in_vat_creditable - p.carry_in
            p.underpaid = max(p.net, 0.0)
            p.overpaid = max(-p.net, 0.0)
            p.amount_total = abs(p.net)
            p.issue_count = len(p.line_ids.filtered('issue'))

    @api.model
    def _closed(self, companies):
        return self.sudo().search([('company_id', 'in', companies.ids), ('state', '=', 'closed')])

    def _covering(self, company, day):
        return self.filtered(lambda p: p.company_id == company and p.date_from <= day <= p.date_to)[:1]

    def _compute_fp_open_count(self):
        Change = self.env['clickerp.tax.fp.change'].sudo()
        for p in self:
            p.fp_open_count = p.date_from and Change.search_count(p._fp_open_domain())

    def _fp_open_domain(self):
        """Faktur Pajak masa ini yang fakturnya sudah ditarik, tetapi belum diurus di Coretax. Fakturnya tidak lagi ikut terhitung di rekap."""
        self.ensure_one()
        return [('company_id', '=', self.company_id.id), ('state', '=', 'pending'),
                '|', '&', ('fp_date', '>=', self.date_from), ('fp_date', '<=', self.date_to),
                '&', ('fp_date', '=', False), '&', ('move_id.date', '>=', self.date_from), ('move_id.date', '<=', self.date_to)]

    def _issue_summary(self):
        """Jumlah faktur per jenis masalah, terbanyak dulu. Satu faktur bisa punya beberapa masalah."""
        self.ensure_one()
        kinds = Counter(kind for line in self.line_ids if line.issue for kind in line.issue.split('; '))
        if self.fp_open_count:
            kinds[self.env._('Faktur Pajak masih berlaku di Coretax, padahal fakturnya sudah ditarik')] = self.fp_open_count
        return '\n'.join(f'{count} × {kind}' for kind, count in kinds.most_common())

    # ------------------------------------------------------------------ penghitungan
    def _previous_period(self):
        self.ensure_one()
        return self.search([('company_id', '=', self.company_id.id), ('date_to', '<', self.date_from)], order='date_to desc', limit=1)

    def _carry_amount(self):
        prev = self._previous_period()
        if prev and prev.state == 'closed' and prev.overpaid_action == 'compensate':
            return prev.overpaid
        return 0.0

    def _source_moves(self):
        self.ensure_one()
        Move = self.env['account.move']
        base = [('company_id', '=', self.company_id.id), ('state', '=', 'posted'),
                ('move_type', 'in', ('out_invoice', 'out_refund', 'in_invoice', 'in_refund'))]
        in_range = ['|', '&', ('clickerp_fp_date', '>=', self.date_from), ('clickerp_fp_date', '<=', self.date_to),
                    '&', ('clickerp_fp_date', '=', False), '&', ('date', '>=', self.date_from), ('date', '<=', self.date_to)]
        return Move.search(base + in_range)._clickerp_with_ppn()

    def _line_values(self, move):
        outgoing = move.is_sale_document()
        sign = -1.0 if outgoing else 1.0
        base_lines = move.line_ids.filtered(lambda l: l.display_type == 'product' and any(t.clickerp_ppn_kind == 'ppn' for t in l.tax_ids))
        ppn_lines = move.line_ids.filtered(lambda l: l.tax_line_id.clickerp_ppn_kind == 'ppn')
        col_lines = move.line_ids.filtered(lambda l: l.tax_line_id.clickerp_ppn_kind == 'collected')
        cur = move.company_id.currency_id
        partner = move.commercial_partner_id
        issues = []
        if not move.clickerp_fp_number:
            issues.append(self.env._('Nomor Faktur Pajak kosong'))
        if not partner.clickerp_has_npwp:
            issues.append(self.env._('Lawan transaksi tanpa NPWP/NIK'))
        credit = 'creditable'
        if not outgoing and move.clickerp_credit_status == 'not_creditable':
            credit = 'not_creditable'
        elif not outgoing and not move.clickerp_fp_number:
            credit = 'not_creditable'
            issues.append(self.env._('Tanpa nomor faktur: tidak dikreditkan otomatis'))
        return {
            'period_id': self.id, 'move_id': move.id, 'direction': 'out' if outgoing else 'in', 'partner_id': partner.id,
            'fp_number': move.clickerp_fp_number or False, 'fp_date': move.clickerp_fp_date or move.invoice_date or move.date,
            'kode_transaksi': move.l10n_id_kode_transaksi if outgoing else False,
            'dpp': cur.round(sign * sum(base_lines.mapped('balance'))),
            'vat': cur.round(sign * sum(ppn_lines.mapped('balance'))),
            'collected': cur.round(sign * -sum(col_lines.mapped('balance'))) if outgoing else 0.0,
            'credit': credit, 'issue': '; '.join(issues) if issues else False,
        }

    def action_compute(self):
        for p in self:
            if p.state == 'closed':
                raise UserError(self.env._('%s sudah ditutup; buka kembali bila perlu mengubah.', p.name))
            Line = self.env['clickerp.tax.vat.line']
            moves = p._source_moves()
            settled = Line._settled(moves)
            vals = [p._line_values(m) for m in (moves - settled.move_id).sorted(lambda m: (m.date, m.id))]
            p.line_ids.unlink()
            Line.create(vals)
            if settled:
                p.message_post(body=self.env._('Dilewati karena sudah dihitung di masa yang ditutup: %s.',
                                               ', '.join(f'{l.move_id.name} ({l.period_id.name})' for l in settled)))
            p.carry_in = p._carry_amount()
            p.invalidate_recordset(['line_ids'])
            p._compute_totals()
        return True

    # ------------------------------------------------------------------ penutupan
    def _closing_move_vals(self):
        self.ensure_one()
        conf = self.env['clickerp.tax.config']._get(self.company_id)
        settled_out = self.out_vat - self.out_collected
        entries = [(conf._account('ppn_output_account_id'), settled_out), (conf._account('ppn_input_account_id'), -self.in_vat_creditable)]
        overpaid_acc = None
        if self.carry_in:
            overpaid_acc = conf._account('ppn_overpaid_account_id')
            entries.append((overpaid_acc, -self.carry_in))
        if self.underpaid:
            entries.append((conf._account('ppn_payable_account_id'), -self.underpaid))
        if self.overpaid:
            entries.append((conf._account('ppn_overpaid_account_id'), self.overpaid))
        lines = []
        for acc, amt in entries:
            if not self.currency_id.is_zero(amt):
                lines.append(Command.create({'account_id': acc.id, 'name': self.name,
                                             'debit': amt if amt > 0 else 0.0, 'credit': -amt if amt < 0 else 0.0}))
        return {'move_type': 'entry', 'journal_id': conf._journal().id, 'company_id': self.company_id.id, 'date': self.date_to,
                'ref': self.env._('Penutupan %s', self.name), 'line_ids': lines}

    def action_close(self):
        if not self.env.user.has_group('clickerp_l10n_id_tax.group_tax_manager'):
            raise UserError(self.env._('Hanya Administrator Pajak yang boleh menutup Masa PPN.'))
        for p in self:
            if p.state == 'closed':
                continue  # idempoten: tidak membuat jurnal ganda
            if hasattr(p, '_approval_check'):
                p._approval_check()
            prev = p._previous_period()
            if prev and prev.state != 'closed':
                raise UserError(self.env._('Tutup %s terlebih dahulu.', prev.name))
            p.action_compute()
            if (p.issue_count or p.fp_open_count) and not p.close_reason:
                return p._ask_close_reason()
            vals = p._closing_move_vals()
            move = self.env['account.move'].create(vals)
            if move.line_ids:
                move.action_post()
            p.write({'state': 'closed', 'move_id': move.id, 'closed_by': self.env.uid, 'closed_date': fields.Datetime.now()})
            p.message_post(body=self.env._('Masa ditutup. Kurang bayar: %(u)s, lebih bayar: %(o)s.', u=p.underpaid, o=p.overpaid))
            if p.close_reason:
                p.message_post(body=self.env._('Ditutup dengan %(n)s faktur bermasalah. Alasan: %(r)s', n=p.issue_count + p.fp_open_count, r=p.close_reason))
        return True

    def _ask_close_reason(self):
        self.ensure_one()
        wizard = self.env['clickerp.tax.vat.close'].create({'period_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Masih ada faktur bermasalah'), 'res_model': wizard._name,
                'res_id': wizard.id, 'view_mode': 'form', 'target': 'new'}

    def action_reopen(self):
        if not self.env.user.has_group('clickerp_l10n_id_tax.group_tax_manager'):
            raise UserError(self.env._('Hanya Administrator Pajak yang boleh membuka kembali Masa PPN.'))
        for p in self:
            if p.state != 'closed':
                continue
            later = self.search([('company_id', '=', p.company_id.id), ('date_from', '>', p.date_to), ('state', '=', 'closed')], limit=1)
            if later:
                raise UserError(self.env._('Buka kembali %s lebih dulu.', later.name))
            if p.move_id and p.move_id.state == 'posted':
                p.move_id.button_draft()
                p.move_id.button_cancel()
            p.write({'state': 'draft', 'closed_by': False, 'closed_date': False, 'close_reason': False})
            p.message_post(body=self.env._('Masa dibuka kembali.'))
        return True

    @api.model
    def _cron_create_current_period(self):
        """Pastikan Masa PPN bulan berjalan tersedia untuk perusahaan yang sudah punya konfigurasi pajak."""
        today = fields.Date.context_today(self)
        for conf in self.env['clickerp.tax.config'].sudo().search([]):
            exists = self.sudo().search_count([('company_id', '=', conf.company_id.id), ('year', '=', today.year), ('month', '=', str(today.month))])
            if not exists:
                self.sudo().create({'company_id': conf.company_id.id, 'year': today.year, 'month': str(today.month)})

    # ------------------------------------------------------------------ ekspor
    def _export_rows(self, direction=None):
        rows = []
        for l in self.line_ids.filtered(lambda x: not direction or x.direction == direction):
            rows.append([
                'Keluaran' if l.direction == 'out' else 'Masukan', l.fp_number or '', l.fp_date and l.fp_date.isoformat() or '',
                l.kode_transaksi or '', l.partner_id.name or '', l.partner_id.clickerp_npwp or '', (l.move_id.partner_id or l.partner_id).clickerp_nitku or '',
                l.move_id.name or '', l.dpp, l.vat, l.collected, dict(l._fields['credit'].selection).get(l.credit, '') if l.direction == 'in' else '',
                l.issue or ''])
        return rows

    EXPORT_HEADER = ['Arah', 'No. Faktur Pajak', 'Tanggal Faktur', 'Kode Transaksi', 'Lawan Transaksi', 'NPWP/NIK', 'NITKU', 'Dokumen',
                     'DPP', 'PPN', 'PPN Dipungut Pemungut', 'Kredit Pajak Masukan', 'Catatan']

    def _summary_rows(self):
        self.ensure_one()
        return [['PPN Keluaran', self.out_vat], ['PPN Dipungut Pemungut', self.out_collected], ['PPN Masukan Dapat Dikreditkan', self.in_vat_creditable],
                ['PPN Masukan Tidak Dapat Dikreditkan', self.in_vat_not_creditable], ['Kompensasi dari Masa Sebelumnya', self.carry_in],
                ['PPN Kurang Bayar', self.underpaid], ['PPN Lebih Bayar', self.overpaid]]

    def action_export_csv(self):
        self.ensure_one()
        content = exporters.to_csv(self.EXPORT_HEADER, self._export_rows())
        return exporters.attachment_action(self.env, 'rekap_ppn_%s_%02d.csv' % (self.year, int(self.month)), content, exporters.CSV_MIME)

    def action_export_xlsx(self):
        self.ensure_one()
        content = exporters.to_xlsx([
            ('Ringkasan', ['Uraian', 'Jumlah'], self._summary_rows()),
            ('Keluaran', self.EXPORT_HEADER, self._export_rows('out')),
            ('Masukan', self.EXPORT_HEADER, self._export_rows('in'))])
        return exporters.attachment_action(self.env, 'rekap_ppn_%s_%02d.xlsx' % (self.year, int(self.month)), content, exporters.XLSX_MIME)

    def action_print(self):
        return self.env.ref('clickerp_l10n_id_tax.action_report_vat_period').report_action(self)

    def unlink(self):
        if any(p.state == 'closed' for p in self):
            raise UserError(self.env._('Masa PPN yang sudah ditutup tidak boleh dihapus; buka kembali dulu.'))
        return super().unlink()


class VatLine(models.Model):
    _name = 'clickerp.tax.vat.line'
    _description = 'Baris Faktur Pajak pada Masa PPN'
    _order = 'direction, fp_date, id'

    period_id = fields.Many2one('clickerp.tax.vat.period', 'Masa PPN', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='period_id.company_id', store=True)
    currency_id = fields.Many2one(related='period_id.currency_id')
    move_id = fields.Many2one('account.move', 'Dokumen', required=True, index=True)
    direction = fields.Selection([('out', 'Keluaran'), ('in', 'Masukan')], 'Arah', required=True)
    partner_id = fields.Many2one('res.partner', 'Lawan Transaksi')
    fp_number = fields.Char('No. Seri Faktur Pajak')
    fp_date = fields.Date('Tanggal Faktur')
    kode_transaksi = fields.Char('Kode Transaksi')
    dpp = fields.Monetary('DPP', currency_field='currency_id')
    vat = fields.Monetary('PPN', currency_field='currency_id')
    collected = fields.Monetary('PPN Dipungut Pemungut', currency_field='currency_id')
    credit = fields.Selection([('creditable', 'Dapat dikreditkan'), ('not_creditable', 'Tidak dapat dikreditkan')], 'Kredit', default='creditable')
    issue = fields.Char('Catatan/Masalah')

    @api.model
    def _settled(self, moves):
        """Baris yang PPN-nya sudah diperhitungkan di masa tertutup. PPN masukan yang belum dikreditkan tidak termasuk, supaya
        Faktur Pajak yang datang terlambat tetap bisa dikreditkan."""
        return self.sudo().search([('move_id', 'in', moves.ids), ('period_id.state', '=', 'closed'),
                                   '|', ('direction', '=', 'out'), ('credit', '=', 'creditable')])
