"""Pekerjaan yang belum selesai di sistem lama: ditanyakan ke orangnya, dan dijalankan saat migrasi disahkan."""
from datetime import timedelta

from odoo import Command, fields, models
from odoo.exceptions import UserError

from .item import CHUNK
from .quiet import QUIET
from .trade import LIVE_RATES, RECENT

CHOICES = ('done', 'cancel', 'open')
DOCS = {'sale.order': ('sale', 'product_uom_qty', 'qty_delivered', 'sales'), 'purchase.order': ('purchase', 'product_qty', 'qty_received', 'purchase')}


class RestWorker(models.AbstractModel):
    """Tidak mengambil apa pun; menilai yang sudah masuk. Dinilai ulang setiap kali data diambil."""
    _name = 'clickerp.migration.rest'
    _inherit = 'clickerp.migration.trade'
    _description = 'Pekerjaan Lama yang Belum Selesai'
    _title = 'Pekerjaan yang belum selesai'

    def _pull(self, part, source):
        return []

    def _total(self, part, source):
        return 0

    def _missing(self, part, source):
        return None

    # ------------------------------------------------------------------ menilai
    def _goods_left(self, order):
        """[(baris, jumlah)] barang yang dipesan tetapi belum terkirim atau diterima."""
        _kind, asked, moved, _area = DOCS[order._name]
        unit = 'product_uom_id' if order._name == 'sale.order' else 'uom_id'
        return [(line, line[asked] - line[moved]) for line in order.order_line if not line.display_type and line.product_id.type == 'consu' and line[unit].compare(line[asked], line[moved]) > 0]

    def _unfinished(self, migration, model):
        """Nomor dokumen lama yang masih punya sisa."""
        orders = self.env[model].search([('old_system', '=', True), ('company_id', '=', migration.company_id.id), ('state', '=', 'sale' if model == 'sale.order' else 'purchase')])
        return [order.id for order in orders if order.invoice_status == 'to invoice' or self._goods_left(order)]

    def _row(self, order):
        goods, billed = self._goods_left(order), order.invoice_status != 'to invoice'
        old = (order.date_order or fields.Datetime.now()) < fields.Datetime.now() - timedelta(days=RECENT)
        # Sudah ditagih penuh berarti barangnya sudah bergerak; yang lama sekali hampir pasti sudah selesai.
        return {'id': order.id, 'name': order.name, 'partner': order.partner_id.commercial_partner_id.name, 'date': str(order.date_order)[:10], 'total': order.amount_total, 'currency': order.currency_id.name, 'billed': billed,
                'goods': [f'{quantity:g} {line.product_id.name}' for line, quantity in goods], 'choice': 'done' if old or billed and order._name == 'purchase.order' else 'open', 'sure': old or billed and order._name == 'purchase.order'}

    def _judge(self, part):
        Question, migration = self.env['clickerp.migration.question'], part.migration_id
        users = self.env['res.users']
        for model, (kind, _asked, _moved, area) in DOCS.items():
            orders = self.env[model].browse(self._unfinished(migration, model))
            asked = Question.search([('migration_id', '=', migration.id), ('kind', '=', kind)])
            told = {row['id']: (row, question) for question in asked for row in question.rows}
            groups = {}
            for order in orders:
                row = self._row(order)
                known, question = told.get(order.id) or (None, Question)
                if known and {**known, 'choice': 0} == {**row, 'choice': 0}:       # keadaannya sama: jawabannya tetap berlaku
                    continue
                if question:
                    self._withdraw(question, order.id)
                user = order.user_id if order.user_id.active and not order.user_id.share else (migration.sales_id if area == 'sales' else migration.purchase_id)
                groups.setdefault((user, row['sure']) if row['sure'] else (user, order), []).append(row)
            for number, (_row, question) in told.items():
                if number not in orders.ids and question.exists():
                    self._withdraw(question, number)
            for (user, _what), rows in groups.items():
                for start in range(0, len(rows), CHUNK):
                    some = rows[start:start + CHUNK]
                    Question.create({'migration_id': migration.id, 'code': f"{kind}:{','.join(str(row['id']) for row in some)}", 'kind': kind, 'area': area, 'rows': some, 'same': [], 'weight': sum(1 if row['sure'] else 10 for row in some), 'user_id': (user or users.browse(self.env.uid)).id})

    def _withdraw(self, question, number):
        """Satu dokumen keluar dari pertanyaannya, karena sudah selesai di sana atau keadaannya berubah."""
        rows = [row for row in question.rows if row['id'] != number]
        if rows:
            answer = question.answer and {'choices': {key: value for key, value in question.answer['choices'].items() if int(key) != number}}
            question.write({'rows': rows, 'answer': answer, 'code': f"{question.kind}:{','.join(str(row['id']) for row in rows)}"})
        else:
            question.unlink()

    # ------------------------------------------------------------------ menjalankan jawabannya
    def _close_out(self, migration):
        """Dipanggil sekali, saat migrasi disahkan."""
        self = self.with_context(**QUIET)
        for question in self.env['clickerp.migration.question'].search([('migration_id', '=', migration.id), ('kind', 'in', [kind for kind, *_rest in DOCS.values()]), ('state', '=', 'answered')]):
            model = next(model for model, row in DOCS.items() if row[0] == question.kind)
            for number, choice in question.answer['choices'].items():
                order = self.env[model].with_company(migration.company_id).browse(int(number)).exists()
                if order:
                    getattr(self, f'_rest_{choice}')(migration, order)
        for model, (kind, *_rest) in DOCS.items():      # yang masih berlaku dan yang masih berjalan dikerjakan seperti dokumen biasa
            if model == 'sale.order':
                quotes = self.env[model].search([('old_system', '=', True), ('company_id', '=', migration.company_id.id), ('state', 'in', ('draft', 'sent')), ('validity_date', '>=', fields.Date.context_today(self))])
                quotes.old_live = True
                quotes.with_context(migration_loading=False)._old_as_sent()

    def _shut(self, order):
        """Tidak ada lagi yang ditagih."""
        if order._name == 'sale.order':
            order.invoicing_closed = True
        else:
            order.old_shut = True

    def _rest_done(self, migration, order):
        """Sisanya dicatat sudah bergerak, lewat lokasi riwayat."""
        goods = self._goods_left(order)
        if goods:
            selling, company = order._name == 'sale.order', migration.company_id
            house = order.warehouse_id if selling else order.picking_type_id.warehouse_id
            kind = house.out_type_id if selling else house.in_type_id
            history = self.env['clickerp.migration.picking']._history(company)
            there = self.env.ref('stock.stock_location_customers' if selling else 'stock.stock_location_suppliers')
            start, end, when = (history, there, order.date_order) if selling else (there, history, order.date_order)
            picking = self.env['stock.picking'].create({'name': self.env._('%s/PINDAH', order.name), 'partner_id': order.partner_id.id, 'picking_type_id': kind.id, 'location_id': start.id, 'location_dest_id': end.id, 'origin': order.name, 'company_id': company.id,
                                                        'old_system': True, 'note': self.env._('Dinyatakan sudah selesai saat pindah dari sistem lama. Tanggalnya mengikuti dokumennya.')})
            moves = self.env['stock.move'].create([{'picking_id': picking.id, 'product_id': line.product_id.id, 'product_uom_qty': quantity, 'uom_id': (line.product_uom_id if selling else line.uom_id).id, 'location_id': start.id, 'location_dest_id': end.id, 'date': when,
                                                    'state': 'done', 'picked': True, 'company_id': company.id, 'picking_type_id': kind.id, 'sale_line_id' if selling else 'purchase_line_id': line.id} for line, quantity in goods])
            self.env['stock.move.line'].create([{'move_id': move.id, 'picking_id': picking.id, 'product_id': move.product_id.id, 'uom_id': move.uom_id.id, 'quantity': move.product_uom_qty, 'picked': True, 'location_id': start.id, 'location_dest_id': end.id, 'date': when} for move in moves])
            self.env.flush_all()
            self._dated('stock_picking', [(str(when), picking.id)], 'date_done')
        if order.invoice_status == 'to invoice':
            self._shut(order)

    def _rest_cancel(self, migration, order):
        """Jumlah yang dipesan disamakan dengan yang sudah terjadi."""
        _kind, asked, moved, _area = DOCS[order._name]
        cut = self._goods_left(order)
        with self._unlocked(order):
            for line, _quantity in cut:
                line.with_context(skip_procurement=True, bypass_move_update=True)[asked] = line[moved]
        if cut:
            order.with_context(migration_loading=None).message_post(body=self.env._('Dibatalkan saat pindah dari sistem lama: %s.', ', '.join(f'{quantity:g} {line.product_id.name}' for line, quantity in cut)))
        if order.invoice_status == 'to invoice':
            self._shut(order)

    def _rest_open(self, migration, order):
        """Dilanjutkan di sini: pajaknya memakai yang sekarang, dan sisanya dibuatkan kiriman atau penerimaan."""
        selling, company = order._name == 'sale.order', migration.company_id
        order.old_live = True
        now = company.account_sale_tax_id if selling else company.account_purchase_tax_id
        with self._unlocked(order):
            for line in order.order_line:
                if line.tax_ids and all(tax.amount in LIVE_RATES for tax in line.tax_ids) and now:
                    line.tax_ids = now
        if self._goods_left(order):
            live = order.with_context({key: value for key, value in self.env.context.items() if key not in QUIET})       # mulai di sini dokumennya hidup lagi
            if selling:
                with self._unlocked(live):
                    live.order_line._action_launch_stock_rule()
            else:
                live._create_picking()

    def _unanswered(self, migration):
        return self.env['clickerp.migration.question'].search_count([('migration_id', '=', migration.id), ('state', '=', 'open')])


class MigrationQuestion(models.Model):
    _inherit = 'clickerp.migration.question'

    kind = fields.Selection(selection_add=[('sale', 'Pesanan'), ('purchase', 'Order pembelian')], ondelete={'sale': 'cascade', 'purchase': 'cascade'})

    def answer_rest(self, choices):
        """choices: {nomor dokumen: 'done' | 'cancel' | 'open'}. Dijalankan nanti, jadi bisa diubah sampai migrasinya disahkan."""
        question = self._mine()
        if question.kind not in ('sale', 'purchase') or not isinstance(choices, dict) or {int(key) for key in choices} != {row['id'] for row in question.rows} or set(choices.values()) - set(CHOICES):
            raise UserError(self.env._('Pilihannya tidak dikenali. Muat ulang halamannya.'))
        question.write({'answer': {'choices': {str(key): value for key, value in choices.items()}}, 'state': 'answered', 'answered_by': self.env.uid, 'answered_at': fields.Datetime.now()})
        return self.desk()

    def reopen(self):
        question = self._mine()
        if question.kind in ('sale', 'purchase'):
            question.write({'state': 'open', 'answer': False, 'answered_by': False, 'answered_at': False})
            return self.desk()
        return super().reopen()


class Migration(models.Model):
    _inherit = 'clickerp.migration'

    def _before_finish(self):
        rest = self.env['clickerp.migration.rest'].sudo().with_company(self.company_id)
        if left := rest._unanswered(self):
            raise UserError(self.env._('Belum bisa disahkan. %s pertanyaan di Meja Konfirmasi belum dijawab.', left))
        rest._close_out(self)
