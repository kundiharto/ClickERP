"""PO pelanggan dibandingkan dengan versi penawaran yang mereka pegang.

Modul ini hanya membaca penawaran. Yang ditulis ke pesanan cuma nomor PO, setelah orang memutuskan hasilnya."""
from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_smartfill.lib.tabular import TableError, read_table

from ..lib.reader import read_rows, read_text, similarity

WRITE_DENIED_MODELS.update({'clickerp.po.match', 'clickerp.po.match.line'})
STATES = [('draft', 'Sedang Diperiksa'), ('match', 'Sesuai'), ('accepted', 'Beda, Diterima'), ('revise', 'Beda, Direvisi')]
ENOUGH = 0.5       # di bawah ini barang tidak dipasangkan otomatis


class PoMatch(models.Model):
    _name = 'clickerp.po.match'
    _description = 'Pencocokan PO Pelanggan'
    _inherit = ['mail.thread']
    _order = 'id desc'
    _rec_name = 'po_number'

    order_id = fields.Many2one('sale.order', 'Penawaran', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='order_id.company_id', store=True)
    currency_id = fields.Many2one(related='version_id.currency_id')
    partner_id = fields.Many2one(related='order_id.partner_id', string='Pelanggan')
    order_state = fields.Selection(related='order_id.state', string='Status Penawaran')
    version_id = fields.Many2one('clickerp.quotation.version', 'Dibandingkan dengan', required=True, readonly=True, ondelete='cascade')
    po_number = fields.Char('Nomor PO')
    po_file = fields.Binary('Berkas PO', attachment=True)
    po_filename = fields.Char()
    po_text = fields.Text('Tempelan', help='Tempel sel dari Excel atau teks dari email.')
    po_total = fields.Monetary('Total di PO', help='Boleh sebelum atau sesudah pajak.')
    line_ids = fields.One2many('clickerp.po.match.line', 'match_id', 'Isi PO')
    difference_count = fields.Integer('Perbedaan', compute='_compute_result')
    result_html = fields.Html('Hasil', compute='_compute_result', sanitize=False)
    saved_result = fields.Html('Hasil Tersimpan', readonly=True, sanitize=False)
    reason = fields.Char('Alasan Diterima', help='Misalnya: jumlah tambahan sudah disetujui lewat telepon dengan Bagian Pembelian pelanggan.')
    state = fields.Selection(STATES, 'Status', default='draft', required=True, readonly=True)
    decided_by = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True)
    decided_on = fields.Datetime('Diputuskan Pada', readonly=True)

    # ------------------------------------------------------------------ membaca PO
    def _editable(self):
        self.ensure_one()
        self.check_access('write')
        if self.state != 'draft':
            raise UserError(self.env._('Hasil ini sudah disimpan. Untuk PO baru, klik “Cocokkan PO” lagi di penawarannya.'))

    def _read_source(self):
        if self.po_file:
            content, name = self.with_context(bin_size=False).po_file.content, (self.po_filename or '').lower()
            if name.endswith('.pdf'):
                return read_text(self.env['clickerp.smartfill.service']._pdf_text(content))
            try:
                return read_rows(read_table(content, name, values=True))
            except TableError as error:
                raise UserError(self.env._('%s PDF juga bisa dibaca bila berisi teks, bukan hasil pindai.', error)) from None
        return read_text(self.po_text)

    def action_read(self):
        """Baca berkas atau tempelan, lalu pasangkan tiap baris dengan penawaran."""
        self._editable()
        if not self.po_file and not (self.po_text or '').strip():
            raise UserError(self.env._('Lampirkan berkas PO atau tempel isinya dulu.'))
        data = self._read_source()
        if not data['lines']:
            raise UserError(self.env._('Barisnya tidak terbaca, mungkin karena hasil pindai. Tempel isinya, atau klik “Ketik Sendiri”.'))
        pairs = self._pair(data['lines'])
        self.write({'po_number': data['number'] or self.po_number, 'po_total': data['total'], 'line_ids': [Command.clear()] + [Command.create({
            'sequence': index, 'name': row['name'], 'qty': row['qty'], 'uom_text': row['uom'], 'price': row['price'], 'amount': row['amount'], 'unsure': not row['sure'],
            'quote_line_id': pairs.get(index, self.env['clickerp.quotation.version.line']).id}) for index, row in enumerate(data['lines'])]})
        return True

    def action_type(self):
        """PO hasil pindai: nama barangnya disiapkan, jumlah dan harganya diketik dari PO supaya benar-benar diperiksa."""
        self._editable()
        self.write({'line_ids': [Command.clear()] + [Command.create({
            'sequence': index, 'name': line._short_name(), 'quote_line_id': line.id, 'uom_text': line.uom_name}) for index, line in enumerate(self._quote_lines())]})
        return True

    def _quote_lines(self):
        return self.version_id.line_ids.filtered(lambda l: not l.display_type)

    def _pair(self, rows):
        """{urutan baris PO: baris penawaran}. Yang seri atau kurang mirip dibiarkan kosong untuk dipilih orang."""
        scores = []
        for index, row in enumerate(rows):
            found = [(similarity(row['name'], f"{line._short_name()} {line.name or ''}", line.product_id.sudo().default_code or ''), line) for line in self._quote_lines()]
            best = max((score for score, _line in found), default=0)   # hanya yang paling mirip; sisa kata umum tidak menjodohkan barang lain
            scores += [(score, row['price'] in line._prices(), row['qty'] == line.qty, index, line) for score, line in found if score == best >= ENOUGH]
        found, used = {}, self.env['clickerp.quotation.version.line']
        for score in sorted(scores, key=lambda s: s[:3], reverse=True):
            index, line = score[3:]
            if index in found or line in used:
                continue
            rival = [s for s in scores if s[3] == index and s[:3] == score[:3] and s[4] not in used and s[4].product_id != line.product_id]
            if rival:
                continue
            found[index], used = line, used | line
        for score in sorted(scores, key=lambda s: s[:3], reverse=True):   # PO yang memecah satu barang ke beberapa jadwal kirim
            if score[3] not in found and score[0] == 1.0:
                found[score[3]] = score[4]
        return found

    # ------------------------------------------------------------------ membandingkan
    def _differences(self):
        """[(baris PO atau None, nama, kolom, isi penawaran, isi PO)]"""
        self.ensure_one()
        money = lambda value: formatLang(self.env, value, currency_obj=self.currency_id)
        number = lambda value: f'{value:.4f}'.rstrip('0').rstrip('.')
        out, seen = [], self.env['clickerp.quotation.version.line']
        for quote in self.line_ids.quote_line_id:
            rows = self.line_ids.filtered(lambda l: l.quote_line_id == quote)
            seen |= quote
            readings = [row._in_quote_unit() for row in rows]
            for row, (_qty, _price, unit) in zip(rows, readings):
                if unit:
                    out.append((row, quote._short_name(), self.env._('Satuan'), quote.uom_name or '-', unit))
            if all(unit for _q, _p, unit in readings):
                continue
            total = sum(qty for qty, _price, _unit in readings)
            if abs(total - quote.qty) > 1e-4:
                out.append((rows[0], quote._short_name(), self.env._('Jumlah'), f'{number(quote.qty)} {quote.uom_name or ""}'.strip(), number(total)))
            for row, (_qty, price, unit) in zip(rows, readings):
                if not unit and not quote._same_price(price, row):
                    out.append((row, quote._short_name(), self.env._('Harga satuan'), money(quote._net_price()), money(price)))
        for row in self.line_ids.filtered(lambda l: not l.quote_line_id):
            out.append((row, row.name, self.env._('Barang'), self.env._('tidak ada di penawaran'), number(row.qty)))
        for quote in self._quote_lines() - seen:
            if not quote._optional():
                out.append((None, quote._short_name(), self.env._('Barang'), number(quote.qty), self.env._('tidak ada di PO')))
        version = self.version_id
        if not out and self.po_total and not any(abs(self.po_total - v) <= 1 for v in (version.amount_total, version.amount_untaxed)):
            out.append((None, self.env._('Total'), self.env._('Total'), money(version.amount_total), money(self.po_total)))   # barisnya sama, totalnya tidak
        return out

    @api.depends('line_ids.quote_line_id', 'line_ids.qty', 'line_ids.price', 'line_ids.uom_text', 'line_ids.name', 'po_total', 'version_id')
    def _compute_result(self):
        row = Markup('<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td><b>%s</b></td></tr>')
        for rec in self:
            found = rec._differences() if rec.line_ids and rec.version_id else []
            rec.difference_count = len(found)
            if not rec.line_ids:
                rec.result_html = False
            elif not found:
                rec.result_html = Markup('<div class="alert alert-success mb-0">%s</div>') % self.env._('Barang, jumlah, dan harganya sama dengan %s.', rec.version_id.display_name)
            else:
                rec.result_html = Markup('<table class="table table-sm mb-0"><thead><tr><th>%s</th><th></th><th>%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table>') % (
                    self.env._('Perbedaan'), self.env._('Penawaran'), self.env._('PO pelanggan'), Markup('').join(row % values[1:] for values in found))

    # ------------------------------------------------------------------ keputusan
    def _finish(self, state):
        self._editable()
        if not self.line_ids:
            raise UserError(self.env._('Baca isi PO dulu.'))
        if not (self.po_number or '').strip():
            raise UserError(self.env._('Isi nomor PO dulu.'))
        order, result, count = self.order_id, self.result_html, self.difference_count
        self.write({'state': state, 'saved_result': result, 'decided_by': self.env.uid, 'decided_on': fields.Datetime.now()})
        order.client_order_ref = self.po_number.strip()
        title = {'match': self.env._('PO %s sesuai dengan penawaran.', self.po_number),
                 'accepted': self.env._('PO %(n)s berbeda di %(c)s hal dan diterima. Alasan: %(r)s', n=self.po_number, c=count, r=self.reason),
                 'revise': self.env._('PO %(n)s berbeda di %(c)s hal. Penawaran direvisi.', n=self.po_number, c=count)}[state]
        files = [(self.po_filename or 'PO', self.with_context(bin_size=False).po_file.content)] if self.po_file else []
        order.message_post(body=Markup('<p>%s</p>%s') % (title, result if count else ''), subtype_xmlid='mail.mt_note', attachments=files)

    def action_match(self):
        if self.difference_count:
            raise UserError(self.env._('Masih ada perbedaan. Pilih “Buat Revisi”, atau terima dengan alasan.'))
        self._finish('match')
        return self._open_order()

    def action_accept(self):
        if self.difference_count and not (self.reason or '').strip():
            raise UserError(self.env._('Tulis alasan menerima perbedaannya di “Alasan Diterima”.'))
        self._finish('accepted' if self.difference_count else 'match')
        return self._open_order()

    def action_revise(self):
        order = self.order_id
        if order.state != 'sent':
            raise UserError(self.env._('Pesanan ini sudah dikonfirmasi, jadi penawarannya tidak bisa direvisi. Terima dengan alasan, atau minta PO baru ke pelanggan.'))
        self._finish('revise')
        order.action_quote_revise()
        return self._open_order()

    def _open_order(self):
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.order_id.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    # ------------------------------------------------------------------ penjagaan
    def write(self, vals):
        if not self.env.su and self.filtered(lambda m: m.state != 'draft'):
            raise UserError(self.env._('Hasil pencocokan yang sudah disimpan tidak dapat diubah.'))
        if 'po_file' in vals and not vals['po_file']:
            vals = {**vals, 'po_filename': False}
        return super().write(vals)


class PoMatchLine(models.Model):
    _name = 'clickerp.po.match.line'
    _description = 'Baris PO Pelanggan'
    _order = 'sequence, id'

    match_id = fields.Many2one('clickerp.po.match', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='match_id.company_id', store=True)
    currency_id = fields.Many2one(related='match_id.currency_id')
    sequence = fields.Integer(default=1000)
    name = fields.Char('Barang di PO', required=True)
    quote_line_id = fields.Many2one('clickerp.quotation.version.line', 'Baris Penawaran', ondelete='cascade')
    qty = fields.Float('Jumlah', digits='Product Unit')
    uom_text = fields.Char('Satuan')
    price = fields.Float('Harga Satuan', digits='Product Price')
    amount = fields.Float('Jumlah Harga', digits='Product Price')
    unsure = fields.Boolean('Periksa Angkanya', readonly=True, help='Jumlah × harga tidak sama dengan jumlah harganya.')
    difference = fields.Char('Hasil', compute='_compute_difference')

    @api.depends('match_id.line_ids.quote_line_id', 'match_id.line_ids.qty', 'match_id.line_ids.price', 'match_id.line_ids.uom_text')
    def _compute_difference(self):
        for match in self.match_id:
            found = match._differences() if match.version_id else []
            for line in self.filtered(lambda l: l.match_id == match):
                line.difference = ', '.join(dict.fromkeys(f[2] for f in found if f[0] == line)) or self.env._('sama')
        for line in self.filtered(lambda l: not l.match_id):
            line.difference = False

    def _in_quote_unit(self):
        """(jumlah, harga, satuan PO yang tidak bisa dibandingkan). "2 lusin" sama dengan "24 pcs"."""
        self.ensure_one()
        quote = self.quote_line_id
        found = self.env['clickerp.smartfill.service'].with_context(active_test=False).lookup_uom(self.uom_text)   # lusin biasanya diarsipkan
        theirs = self.env['uom.uom'].browse(found['value'] if found else [])
        ours = self.env['sale.order.line'].sudo().browse(quote.source_id).exists().product_uom_id
        if not theirs or not ours or theirs == ours or (self.uom_text or '').strip().lower() == (quote.uom_name or '').strip().lower():
            return self.qty, self.price, ''
        if not theirs._has_common_reference(ours):
            return self.qty, self.price, self.uom_text
        return theirs._compute_quantity(self.qty, ours, round=False), theirs._compute_price(self.price, ours), ''

    def _check_open(self):
        if not self.env.su and self.match_id.filtered(lambda m: m.state != 'draft'):
            raise UserError(self.env._('Hasil pencocokan yang sudah disimpan tidak dapat diubah.'))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._check_open()
        return lines

    def write(self, vals):
        self._check_open()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        self._check_open()


class QuotationVersionLine(models.Model):
    _inherit = 'clickerp.quotation.version.line'

    @api.depends('product_id', 'name')
    def _compute_display_name(self):
        for line in self:
            line.display_name = line._short_name()

    def _short_name(self):
        return self.product_id.sudo().display_name or (self.name or '').strip().split('\n')[0]

    def _optional(self):
        line = self.env['sale.order.line'].sudo().browse(self.source_id).exists()
        return bool(line and line.is_optional)

    def _net_price(self):
        return self.price_unit * (1 - (self.discount or 0) / 100)

    def _prices(self):
        return {self.price_unit, self._net_price()}

    def _same_price(self, price, row=None):
        """Harga PO sama dengan harga bersih, atau harga sebelum diskon bila jumlah harganya sudah memuat diskonnya."""
        near = lambda a, b: abs(a - b) <= max(self.currency_id.rounding, 1.0 if abs(b) >= 10000 else 0.01)
        net = self._net_price()
        if near(price, net):
            return True
        return bool(row and row.amount and near(price, self.price_unit) and near(row.amount, net * row.qty))
