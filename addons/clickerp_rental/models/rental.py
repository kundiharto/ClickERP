"""Jadwal sewa satu alat, dari dipesan sampai kembali. Statusnya hanya berubah lewat tombolnya."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import html_escape

from .equipment import LIVE, day_text, rupiah

STATES = [('reserved', 'Dipesan'), ('out', 'Sedang Disewa'), ('returned', 'Sudah Kembali'), ('cancelled', 'Batal')]
LATE = [('ask', 'Menunggu Keputusan Sales'), ('billed', 'Ditagihkan'), ('waived', 'Tidak Ditagih')]
MONEY = 'sales_team.group_sale_salesman,account.group_account_readonly,account.group_account_invoice'      # gudang tidak melihat harga
KEEPER = 'stock.group_stock_user'
BACK, DECIDE, PREPARE = ('clickerp_rental.activity_back', 'clickerp_rental.activity_decide', 'clickerp_rental.activity_prepare')


class Rental(models.Model):
    _name = 'clickerp.rental'
    _description = 'Sewa Alat'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_out desc, id desc'

    name = fields.Char('Nomor', required=True, readonly=True, default='/', copy=False)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True, ondelete='restrict')
    order_line_id = fields.Many2one('sale.order.line', 'Baris Pesanan', required=True, readonly=True, index=True, ondelete='restrict')
    order_id = fields.Many2one(related='order_line_id.order_id', string='Pesanan', store=True, index=True)
    partner_id = fields.Many2one(related='order_id.partner_id', string='Penyewa', store=True)
    user_id = fields.Many2one(related='order_id.user_id', string='Sales', store=True)
    currency_id = fields.Many2one(related='order_id.currency_id')
    equipment_id = fields.Many2one('maintenance.equipment', 'Alat', required=True, readonly=True, index=True, ondelete='restrict')
    serial_no = fields.Char(related='equipment_id.serial_no', string='Nomor Seri')
    state = fields.Selection(STATES, 'Status', required=True, readonly=True, default='reserved', index=True, tracking=True)
    date_out = fields.Date('Tanggal Keluar', required=True, readonly=True, tracking=True)
    date_back = fields.Date('Tanggal Kembali', required=True, readonly=True, tracking=True)
    price = fields.Monetary('Harga Sewa', readonly=True, groups=MONEY)
    day_price = fields.Monetary('Tarif per Hari', readonly=True, groups=MONEY, help='Tarif saat dipesan. Biaya terlambat dihitung dari sini walau tarif alatnya berubah.')
    deposit = fields.Monetary('Deposit', readonly=True, groups=MONEY)

    out_day = fields.Date('Diserahkan Tanggal', readonly=True)
    out_by_id = fields.Many2one('res.users', 'Diserahkan Oleh', readonly=True)
    out_note = fields.Text('Kondisi Saat Keluar', readonly=True)
    out_photo_ids = fields.Many2many('ir.attachment', 'clickerp_rental_out_photo', string='Foto Saat Keluar', readonly=True)
    back_day = fields.Date('Kembali Tanggal', readonly=True)
    back_by_id = fields.Many2one('res.users', 'Diterima Oleh', readonly=True)
    back_note = fields.Text('Kondisi Saat Kembali', readonly=True)
    back_photo_ids = fields.Many2many('ir.attachment', 'clickerp_rental_back_photo', string='Foto Saat Kembali', readonly=True)
    damaged = fields.Boolean('Ada Kerusakan', readonly=True, tracking=True)

    overdue_days = fields.Integer('Lewat (hari)', compute='_compute_overdue_days')
    late_days = fields.Integer('Hari Tambahan', readonly=True)
    late_fee = fields.Monetary('Usulan Biaya Tambahan', readonly=True, groups=MONEY)
    late_state = fields.Selection(LATE, 'Hari Tambahan Diputuskan', readonly=True, index='btree_not_null', tracking=True)
    late_note = fields.Char('Alasan Tidak Ditagih', readonly=True)
    late_line_id = fields.Many2one('sale.order.line', 'Baris Tagihannya', readonly=True, ondelete='set null')

    _dates = models.Constraint('CHECK (date_back >= date_out)', 'Tanggal kembali tidak boleh sebelum tanggal keluar.')
    _line_once = models.UniqueIndex("(order_line_id) WHERE state IN ('reserved', 'out')", 'Baris ini sudah punya jadwal sewa.')

    @api.depends('name', 'equipment_id', 'partner_id')
    def _compute_display_name(self):
        for rental in self:
            rental.display_name = f'{rental.equipment_id.sudo().name} · {rental.partner_id.sudo().name}' if rental.equipment_id else rental.name

    @api.depends('state', 'date_back')
    def _compute_overdue_days(self):
        for rental in self:
            rental.overdue_days = max((rental.company_id._clickerp_local_day() - rental.date_back).days, 0) if rental.state == 'out' and rental.date_back else 0

    # ------------------------------------------------------------------ memesan
    @api.model
    def _reserve(self, lines):
        """Pesan alat untuk baris pesanan yang sudah dikonfirmasi. Satu bentrok membatalkan semuanya."""
        lines, Rental, created = lines.sudo().sorted(lambda l: (l.rental_equipment_id.id, l.rental_date_out)), self.sudo(), self.sudo()
        if not lines:
            return created
        lines.rental_equipment_id._rental_claim()
        for line in lines:
            tool, company, start, end = line.rental_equipment_id, line.company_id, line.rental_date_out, line.rental_date_back
            if not tool.active or not tool.rental_ok or tool.scrap_date:
                raise UserError(self.env._('%s tidak lagi disewakan. Ganti alatnya di baris sewa, lalu konfirmasi lagi.', tool.name))
            if clash := tool._rental_clash(start, end, company):
                raise UserError(self.env._('%(text)s Kosong lagi mulai %(free)s. Ubah tanggalnya lewat ikon kalender di baris sewa, atau pilih alat lain.',
                                           text=tool._rental_clash_text(clash), free=day_text(self.env, tool._rental_free(start, end, company))))
            created |= Rental.create({
                'name': self.env['ir.sequence'].sudo().with_company(company).next_by_code('clickerp.rental') or '/', 'company_id': company.id, 'order_line_id': line.id, 'equipment_id': tool.id,
                'date_out': start, 'date_back': end, 'price': line.price_subtotal, 'deposit': line.rental_deposit,
                'day_price': tool.rental_currency_id._convert(tool.rental_day_price, line.currency_id, company, start)})
        for rental in created:
            handler = self.env['clickerp.rental.rule']._for(rental.company_id).handler_id
            if handler:
                rental.activity_schedule(PREPARE, rental.date_out, summary=self.env._('Siapkan %s', rental.equipment_id.name), user_id=handler.id)
        return created

    def _lock_state(self, *states):
        self.ensure_one()
        self.sudo().lock_for_update()
        self.invalidate_recordset(['state'])
        if self.sudo().state not in states:
            raise UserError(self.env._('Sewa ini sudah berstatus %s. Muat ulang halamannya.', dict(STATES)[self.sudo().state]))
        return self.sudo()

    def _need_keeper(self):
        if not self.env.su and not self.env.user.has_group(KEEPER):
            raise AccessError(self.env._('Penyerahan dan penerimaan alat dicatat oleh Gudang.'))

    def _need_seller(self):
        """Yang memutuskan adalah orang yang boleh mengubah pesanannya."""
        self.ensure_one()
        self.order_id.check_access('write')

    # ------------------------------------------------------------------ gudang
    def _open_step(self, kind, title, **vals):
        self.ensure_one()
        wizard = self.env['clickerp.rental.step'].create({'rental_id': self.id, 'kind': kind, **vals})
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_hand_over(self):
        self._need_keeper()
        self._lock_state('reserved')
        return self._open_step('out', self.env._('Serahkan Alat'))

    def action_take_back(self):
        self._need_keeper()
        self._lock_state('out')
        return self._open_step('back', self.env._('Terima Kembali'))

    def _deposit_missing(self):
        """Peringatan bila depositnya belum tercatat masuk, atau False."""
        rental = self.sudo()
        return self.env._('Deposit sewa ini belum dicatat masuk oleh Keuangan.') if rental.deposit_state == 'waiting' else False

    def _hand_over(self, day, note, photos):
        self._need_keeper()
        rental = self._lock_state('reserved')
        missing = rental._deposit_missing()
        if missing and self.env['clickerp.rental.rule']._for(rental.company_id).deposit_hold:
            raise UserError(self.env._('%s Alat baru bisa diserahkan sesudahnya.', missing))
        tool = rental.equipment_id
        tool._rental_claim()
        start = min(rental.date_out, day)
        if clash := tool._rental_clash(start, rental.date_back, rental.company_id, but=rental):
            raise UserError(self.env._('%s Alatnya belum bisa diserahkan untuk sewa ini.', tool._rental_clash_text(clash)))
        rental.write({'state': 'out', 'date_out': start, 'out_day': day, 'out_by_id': self.env.uid, 'out_note': note, 'out_photo_ids': [(6, 0, photos.ids)]})
        photos.sudo().write({'res_model': self._name, 'res_id': rental.id})
        rental.activity_feedback([PREPARE])

    def _take_back(self, day, note, photos, damaged):
        self._need_keeper()
        rental = self._lock_state('out')
        rule = self.env['clickerp.rental.rule']._for(rental.company_id)
        late = max((day - rental.date_back).days - rule.late_grace, 0)
        fee = rental.currency_id.round(late * rental.day_price * rule.late_percent / 100)
        rental.write({'state': 'returned', 'back_day': day, 'back_by_id': self.env.uid, 'back_note': note, 'damaged': damaged, 'back_photo_ids': [(6, 0, photos.ids)],
                      'late_days': late, 'late_fee': fee, 'late_state': 'ask' if fee else False})
        photos.sudo().write({'res_model': self._name, 'res_id': rental.id})
        rental.activity_unlink([BACK])
        news = []
        if fee:
            news.append(self.env._('Terlambat %(days)s hari. Usulan biayanya %(fee)s: tagihkan, atau tulis alasan tidak menagih.', days=late, fee=rupiah(fee, rental.currency_id)))
        if damaged:
            news.append(self.env._('Ada kerusakan: %s', note))
        person = rental._seller()
        if news and person:
            rental.activity_schedule(DECIDE, rental.company_id._clickerp_local_day(), summary=self.env._('%s kembali, perlu keputusan Anda', rental.equipment_id.name),
                                     note=''.join(f'<p>{html_escape(text)}</p>' for text in news), user_id=person.id)

    # ------------------------------------------------------------------ sales
    def _seller(self):
        """Sales pemilik pesanannya; bila tidak ada atau sudah tidak aktif, penyiap alatnya."""
        self.ensure_one()
        choices = self.order_id.user_id | self.env['clickerp.rental.rule']._for(self.company_id).handler_id | self.order_id.create_uid
        return choices.filtered(lambda user: user.active and not user.share)[:1]

    def _charge(self, text, amount):
        """Baris tagihan tambahan di pesanan yang sama."""
        rental = self.sudo()
        return self.env['sale.order.line'].sudo().create({
            'order_id': rental.order_id.id, 'product_id': rental.order_line_id.product_id.id, 'name': text, 'product_uom_qty': 1, 'price_unit': amount,
            'tax_ids': [(6, 0, rental.order_line_id.tax_ids.ids)]})

    def action_bill_late(self):
        self._need_seller()
        rental = self._lock_state('returned')
        if rental.late_state != 'ask':
            raise UserError(self.env._('Hari tambahannya sudah diputuskan.'))
        text = self.env._('Tambahan %(days)s hari untuk %(tool)s, kembali %(day)s', days=rental.late_days, tool=rental.equipment_id.name, day=day_text(self.env, rental.back_day))
        rental.write({'late_state': 'billed', 'late_line_id': rental._charge(text, rental.late_fee).id})
        rental.activity_feedback([DECIDE])
        return True

    def action_waive_late(self):
        self._need_seller()
        self._lock_state('returned')
        return self._open_step('waive', self.env._('Tidak Ditagih'))

    def _waive_late(self, note):
        self._need_seller()
        rental = self._lock_state('returned')
        if rental.late_state != 'ask':
            raise UserError(self.env._('Hari tambahannya sudah diputuskan.'))
        rental.write({'late_state': 'waived', 'late_note': note})
        rental.activity_feedback([DECIDE], feedback=note)

    def action_extend(self):
        self._need_seller()
        self._lock_state(*LIVE)
        wizard = self.env['clickerp.rental.extend'].create({'rental_id': self.id, 'date_back': self.date_back})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Perpanjang Sewa'), 'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _extend(self, day, amount):
        self._need_seller()
        rental = self._lock_state(*LIVE)
        tool, before = rental.equipment_id, rental.date_back
        if day <= before:
            raise UserError(self.env._('Pilih tanggal kembali sesudah %s.', day_text(self.env, before)))
        tool._rental_claim()
        if clash := tool._rental_clash(rental.date_out, day, rental.company_id, but=rental):
            raise UserError(tool._rental_clash_text(clash))
        rental.write({'date_back': day})
        rental.order_line_id.write({'rental_date_back': day})
        if amount:
            rental._charge(self.env._('Perpanjangan %(tool)s, dari %(old)s sampai %(new)s', tool=tool.name, old=day_text(self.env, before), new=day_text(self.env, day)), amount)
        rental.activity_unlink([BACK])

    def action_cancel_rental(self):
        """Satu alat batal disewa, pesanan lainnya tetap jalan."""
        self._need_seller()
        rental = self._lock_state('reserved')
        rental._cancel()
        rental.order_line_id.write({'product_uom_qty': 0})
        return True

    def _cancel(self):
        self.write({'state': 'cancelled'})
        self.activity_unlink([BACK, PREPARE])

    # ------------------------------------------------------------------ pengingat
    @api.model
    def _cron_remind(self):
        """Sehari sebelum kembali, lalu setiap hari bila lewat. Pengingatnya satu yang diperbarui, bukan menumpuk."""
        kind = self.env.ref(BACK)
        for rental in self.sudo().search([('state', '=', 'out')]):
            today, person = rental.company_id._clickerp_local_day(), rental._seller()
            if not person or rental.date_back - timedelta(days=self.env['clickerp.rental.rule']._for(rental.company_id).remind_days) > today:
                continue
            late, open_now = (today - rental.date_back).days, rental.activity_ids.filtered(lambda a: a.activity_type_id == kind)
            summary = self.env._('%(tool)s belum kembali, lewat %(days)s hari', tool=rental.equipment_id.name, days=late) if late > 0 else self.env._('%(tool)s kembali %(day)s', tool=rental.equipment_id.name, day=day_text(self.env, rental.date_back))
            if open_now.filtered(lambda a: a.summary == summary and a.user_id == person):
                continue
            open_now.unlink()
            rental.activity_schedule(BACK, today if late > 0 else rental.date_back, summary=summary, user_id=person.id,
                                     note=self.env._('Hubungi %s, lalu pastikan tanggal kembalinya. Klik “Perpanjang” bila sewanya diteruskan.', html_escape(rental.partner_id.display_name)))
