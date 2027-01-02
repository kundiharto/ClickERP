"""Cek Harga: satu pertanyaan per produk, dijawab Pembelian, lalu semua yang bertanya dikabari.

Jawabannya langsung menjadi data produk (harga pemasok, harga jual, harga terendah, masa berlaku), jadi tidak ada salinan yang harus disamakan lagi."""
from datetime import timedelta

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import format_amount, format_date, float_round

from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.addons.clickerp_roles.models.cost_privacy import COST_OPERATIONAL

STATES = [('waiting', 'Menunggu Pembelian'), ('supplier', 'Menunggu Pemasok'), ('pricing', 'Menunggu Harga Jual'), ('done', 'Selesai'), ('refused', 'Tidak Bisa'), ('cancelled', 'Dibatalkan')]
OPEN = ('waiting', 'supplier', 'pricing')
OUTCOMES = [('same', 'Harga tetap'), ('changed', 'Harga berubah')]
REASONS = [('discontinued', 'Tidak diproduksi lagi'), ('minimum', 'Minimum pembeliannya terlalu banyak'), ('silent', 'Pemasok tidak menjawab'), ('license', 'Izin edarnya tidak ada'), ('origin', 'Tidak masuk ke Indonesia'),
           ('duplicate', 'Produk ganda'), ('other', 'Lainnya')]
BUYER = 'purchase.group_purchase_user'
PRICERS = ('sales_team.group_sale_manager', 'product.group_product_manager', 'clickerp_pi_core.group_pi_product_admin')
BUYER_FIELDS = {'vendor_id', 'buy_price', 'buy_currency_id', 'buy_until', 'buy_min_qty', 'buy_delay', 'evidence_ids', 'answer_note', 'valid_until'}
PRICER_FIELDS = {'sale_price', 'sale_floor', 'valid_until', 'answer_note'}
FREE = {'message_follower_ids', 'message_ids', 'activity_ids', 'message_main_attachment_id'}


class PriceCheck(models.Model):
    _name = 'clickerp.price.check'
    _description = 'Cek Harga'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'deadline, id'
    _rec_name = 'product_tmpl_id'

    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda self: self.env.company)
    company_currency_id = fields.Many2one(related='company_id.currency_id', string='Mata Uang Perusahaan')
    brand = fields.Char('Merek', related='product_tmpl_id.pi_brand', store=True, index=True)
    ask_ids = fields.One2many('clickerp.price.check.ask', 'check_id', 'Yang Bertanya', readonly=True)
    ask_count = fields.Integer('Penanya', compute='_compute_asks', store=True)
    asker_ids = fields.Many2many('res.users', string='Ditanyakan Oleh', compute='_compute_asks', store=True)
    ask_note = fields.Text('Catatan Penanya', compute='_compute_ask_note')
    deadline = fields.Date('Tenggat', compute='_compute_asks', store=True, index=True)
    state = fields.Selection(STATES, 'Status', default='waiting', required=True, readonly=True, index=True, tracking=True)
    outcome = fields.Selection(OUTCOMES, 'Jawaban', readonly=True)
    # pembelian
    old_price_id = fields.Many2one('product.supplierinfo', 'Harga Pemasok Terakhir', readonly=True, ondelete='set null', groups=COST_OPERATIONAL)
    old_buy_price = fields.Float('Harga Beli Lama', aggregator=None, digits='Product Price', readonly=True, groups=COST_OPERATIONAL)
    old_buy_until = fields.Date('Berlaku Sampai (Lama)', readonly=True, groups=COST_OPERATIONAL)
    vendor_id = fields.Many2one('res.partner', 'Pemasok', groups=COST_OPERATIONAL)
    buy_currency_id = fields.Many2one('res.currency', 'Mata Uang Beli', groups=COST_OPERATIONAL)
    buy_price = fields.Float('Harga Beli Baru', aggregator=None, digits='Product Price', groups=COST_OPERATIONAL, help='Diisi hanya bila harganya berubah.')
    buy_until = fields.Date('Berlaku Sampai (Pemasok)', groups=COST_OPERATIONAL, help='Masa berlaku penawaran pemasok. Kosong berarti sama dengan masa berlaku harga jualnya.')
    buy_min_qty = fields.Float('Minimum Pembelian', aggregator=None, groups=COST_OPERATIONAL)
    buy_delay = fields.Integer('Lama Kirim (hari)', aggregator=None, groups=COST_OPERATIONAL)
    evidence_ids = fields.One2many('clickerp.supplier.evidence', 'check_id', 'Bukti Penawaran', groups=COST_OPERATIONAL)
    wait_until = fields.Date('Ditunggu Sampai', readonly=True)
    # penjualan
    old_sale_price = fields.Float('Harga Jual Lama', aggregator=None, digits='Product Price', readonly=True)
    sale_price = fields.Float('Harga Jual Baru', aggregator=None, digits='Product Price')
    sale_floor = fields.Float('Harga Terendah', aggregator=None, digits='Product Price', help='Harga bersih paling rendah tanpa persetujuan. 0 berarti mengikuti harga jual.')
    valid_until = fields.Date('Berlaku Sampai', default=lambda self: self._default_until())
    # keputusan
    answer_note = fields.Text('Keterangan', help='Ikut terbaca oleh yang bertanya.')
    refuse_reason = fields.Selection(REASONS, 'Alasan', readonly=True)
    replacement_id = fields.Many2one('product.template', 'Penggantinya', readonly=True, ondelete='set null')
    answered_by = fields.Many2one('res.users', 'Dijawab Oleh', readonly=True)
    answered_at = fields.Datetime('Dijawab Pada', readonly=True)
    closed_at = fields.Datetime('Selesai Pada', readonly=True)
    answer_hours = fields.Float('Jam Sampai Dijawab', readonly=True, aggregator='avg', help='Dari pertanyaan pertama sampai Pembelian menjawab.')
    total_hours = fields.Float('Jam Sampai Selesai', readonly=True, aggregator='avg')
    can_buy = fields.Boolean(compute='_compute_rights')
    can_price = fields.Boolean(compute='_compute_rights')

    _one_open = models.UniqueIndex("(product_tmpl_id, company_id) WHERE state IN ('waiting', 'supplier', 'pricing')", 'Produk ini sudah punya cek harga yang berjalan.')
    _prices_positive = models.Constraint('CHECK(buy_price >= 0 AND sale_price >= 0 AND sale_floor >= 0)', 'Harga tidak boleh minus.')

    @api.model
    def _default_until(self):
        company = self.env.company
        return company._clickerp_local_day() + timedelta(days=self.env['clickerp.sale.control']._for(company).price_days or 90)

    @api.depends('ask_ids.user_id', 'ask_ids.deadline')
    def _compute_asks(self):
        for check in self:
            check.ask_count, check.asker_ids = len(check.ask_ids), check.ask_ids.user_id
            check.deadline = min(filter(None, check.ask_ids.mapped('deadline')), default=False)

    @api.depends('ask_ids.note')
    def _compute_ask_note(self):
        for check in self:
            check.ask_note = '\n'.join(dict.fromkeys(filter(None, check.ask_ids.mapped('note')))) or False

    @api.depends_context('uid')
    @api.depends('state')
    def _compute_rights(self):
        buyer, pricer = self._is_buyer(), self._is_pricer()
        for check in self:
            check.can_buy, check.can_price = buyer and check.state in ('waiting', 'supplier'), pricer and check.state in OPEN

    def _is_buyer(self):
        return self.env.su or self.env.user.has_group(BUYER)

    def _is_pricer(self):
        return self.env.su or any(self.env.user.has_group(group) for group in PRICERS)

    # ------------------------------------------------------------------ hanya lewat tombolnya
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Cek harga diminta lewat tombol “Cek Harga” di Inquiry, penawaran, atau produk.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and (asked := set(vals) - FREE):
            closed = self.filtered(lambda check: check.state not in OPEN)
            if closed:
                raise UserError(self.env._('Cek harga ini sudah selesai. Minta yang baru bila harganya perlu dicek lagi.'))
            allowed = (BUYER_FIELDS if self._is_buyer() else set()) | (PRICER_FIELDS if self._is_pricer() else set())
            if asked - allowed:
                raise AccessError(self.env._('Isian ini hanya untuk Pembelian atau yang menetapkan harga jual.'))
        return super().write(vals)

    def _need(self, right, states):
        self.check_access('read')
        if not right:
            raise AccessError(self.env._('Yang menjawab cek harga hanya Pembelian, dan yang menetapkan harga jual hanya Manajer Penjualan atau Admin Produk.'))
        if late := self.filtered(lambda check: check.state not in states):
            raise UserError(self.env._('%s sudah diproses orang lain. Muat ulang daftarnya.', ', '.join(late[:3].product_tmpl_id.mapped('name'))))
        self.env.cr.execute('SELECT id FROM clickerp_price_check WHERE id = ANY(%s) FOR UPDATE', [self.ids])

    # ------------------------------------------------------------------ bertanya
    @api.model
    def _ask(self, products, origin=None, company=None, note=None, deadline=None, partner=None):
        """Produk yang sudah ditanyakan orang lain digabung ke pertanyaan itu. Hasil: semua cek harga terbukanya."""
        products = products.filtered(lambda product: product.type != 'service' or product.price_valid_until or not product.sale_ok)
        if not self.env.user._is_internal() or not products.has_access('read'):
            raise AccessError(self.env._('Cek harga hanya untuk pengguna internal.'))
        company, today = company or self.env.company, (company or self.env.company)._clickerp_local_day()
        Check = internal(self.sudo().with_company(company))
        checks = Check.search([('product_tmpl_id', 'in', products.ids), ('company_id', '=', company.id), ('state', 'in', OPEN)])
        deadline = deadline or today + timedelta(days=company.price_check_days or 3)
        ref = {'res_model': origin._name, 'res_id': origin.id} if origin else {'res_model': False, 'res_id': False}
        for product in (products.sudo() - checks.product_tmpl_id):
            checks |= Check.create({'product_tmpl_id': product.id, 'company_id': company.id, **Check._starting_point(product, company)})
        for check in checks:
            mine = check.ask_ids.filtered(lambda ask: ask.user_id == self.env.user and (ask.res_model or False, ask.res_id or False) == (ref['res_model'], ref['res_id']))
            if not mine:
                check.ask_ids = [Command.create({'user_id': self.env.uid, 'note': (note or '').strip() or False, 'deadline': deadline, 'partner_id': partner.id if partner else False, **ref})]
        return self.browse(checks.ids)

    @api.model
    def _starting_point(self, product, company):
        """Harga pemasok terakhir, termasuk yang sudah lewat, dan harga jualnya sekarang."""
        last = self.env['product.supplierinfo'].search([('product_tmpl_id', '=', product.id), ('company_id', 'in', (company.id, False)), ('partner_id.active', '=', True)])
        last = last.sorted(lambda price: (price.date_end or price.date_start or price.create_date.date(), price.id))[-1:]
        return {'old_price_id': last.id, 'old_buy_price': last.price, 'old_buy_until': last.date_end, 'vendor_id': last.partner_id.id, 'buy_currency_id': (last.currency_id or company.currency_id).id,
                'buy_min_qty': last.min_qty, 'buy_delay': last.delay, 'old_sale_price': product.list_price, 'sale_price': product.list_price, 'sale_floor': product.sale_price_floor}

    def action_withdraw(self):
        """Yang bertanya menarik pertanyaannya; pertanyaan orang lain tetap berjalan."""
        mine = self.sudo().ask_ids.filtered(lambda ask: ask.user_id == self.env.user and ask.check_id.state in OPEN)
        if not mine:
            raise UserError(self.env._('Anda tidak punya pertanyaan yang masih menunggu di sini.'))
        checks = mine.check_id
        mine.unlink()
        internal(checks.filtered(lambda check: not check.ask_ids)).write({'state': 'cancelled', 'closed_at': self.env.cr.now()})
        return True

    # ------------------------------------------------------------------ menjawab
    def action_same(self):
        """Harga tetap: masa berlakunya diperpanjang. Langsung selesai, kecuali perusahaan meminta harga jualnya selalu ditinjau."""
        self._need(self._is_buyer() or self._is_pricer(), ('waiting', 'supplier'))
        self._check_dates()
        for check in self.sudo():
            if not check.old_sale_price and not check.sale_price:
                raise UserError(self.env._('%s belum punya harga jual. Isi harga belinya, lalu klik “Harga Berubah”.', check.product_tmpl_id.name))
            price = check.old_price_id
            if price and price.date_end and price.date_end < (check.buy_until or check.valid_until) and not price.pi_quotation_line_id:
                price.date_end = check.buy_until or check.valid_until
            check.evidence_ids.write({'price_id': price.id}) if price else None
            check._answered('same')
            if check.company_id.price_check_direct or self._is_pricer():
                check._apply_sale(check.sale_price or check.old_sale_price)
        return True

    def action_changed(self):
        """Harga berubah: menjadi baris harga pemasok baru; yang lama tetap sebagai riwayat. Harga jual diusulkan dengan perbandingan lama."""
        self._need(self._is_buyer(), ('waiting', 'supplier'))
        self._check_dates()
        if blank := self.sudo().filtered(lambda check: not check.buy_price or not check.vendor_id):
            raise UserError(self.env._('Isi “Harga Beli Baru” dan pemasoknya dulu: %s.', ', '.join(blank[:5].product_tmpl_id.mapped('name'))))
        for check in self.sudo():
            old, product, today = check.old_price_id, check.product_tmpl_id, check.company_id._clickerp_local_day()
            values = {'partner_id': check.vendor_id.id, 'product_tmpl_id': product.id, 'price': check.buy_price, 'currency_id': check.buy_currency_id.id or check.company_currency_id.id, 'min_qty': check.buy_min_qty,
                      'delay': check.buy_delay, 'date_start': today, 'date_end': check.buy_until or check.valid_until, 'company_id': check.company_id.id}
            if old and old.partner_id == check.vendor_id:
                if not old.pi_quotation_line_id and (not old.date_end or old.date_end >= today):
                    old.date_end = today - timedelta(days=1)
                price = old.copy({**values, 'evidence_ids': False, 'pi_quotation_line_id': False})
            else:
                price = self.env['product.supplierinfo'].sudo().create(values)
            check.evidence_ids.write({'price_id': price.id})
            if check.sale_price == check.old_sale_price:
                check.update(check._suggest(price))
            check._answered('changed')
            if self._is_pricer() and check.sale_price != check.old_sale_price:
                check._apply_sale(check.sale_price)
        return True

    def _suggest(self, price):
        """Harga jual dengan perbandingan terhadap modal yang sama seperti sebelumnya. Tetap bisa diganti."""
        self.ensure_one()
        today, old = self.company_id._clickerp_local_day(), self.old_price_id
        in_company = lambda row, amount: row.currency_id._convert(amount, self.company_currency_id, self.company_id, today, round=False)
        before, after = in_company(old, self.old_buy_price) if old else 0.0, in_company(price, price.price)
        if before <= 0 or after <= 0 or self.old_sale_price <= 0:
            return {}
        step = 1000 if self.company_currency_id.name == 'IDR' else self.company_currency_id.rounding
        ratio = after / before
        return {'sale_price': float_round(self.old_sale_price * ratio, precision_rounding=step), 'sale_floor': float_round(self.sale_floor * ratio, precision_rounding=step)}

    def action_set_price(self):
        """Harga jual ditetapkan oleh yang berwenang; produknya langsung bisa ditawarkan."""
        self._need(self._is_pricer(), ('pricing',))
        self._check_dates()
        for check in self.sudo():
            if not check.sale_price:
                raise UserError(self.env._('Isi “Harga Jual Baru” untuk %s dulu.', check.product_tmpl_id.name))
            check._apply_sale(check.sale_price)
        return True

    def _check_dates(self):
        for check in self:
            if not check.valid_until or check.valid_until < check.company_id._clickerp_local_day():
                raise UserError(self.env._('“Berlaku Sampai” untuk %s sudah lewat atau kosong.', check.product_tmpl_id.name))
            if check.sale_floor and check.sale_price and check.sale_floor > check.sale_price:
                raise UserError(self.env._('Harga Terendah %s lebih tinggi daripada harga jualnya.', check.product_tmpl_id.name))

    def _answered(self, outcome):
        now = self.env.cr.now()
        internal(self).write({'outcome': outcome, 'state': 'pricing', 'answered_by': self.env.uid, 'answered_at': now, 'answer_hours': (now - self.create_date).total_seconds() / 3600, 'wait_until': False})

    def _apply_sale(self, price):
        self.ensure_one()
        self.product_tmpl_id.with_context(price_check_apply=True).write({'list_price': price, 'sale_price_floor': self.sale_floor, 'price_valid_until': self.valid_until, 'sale_ok': True})
        internal(self).write({'sale_price': price})
        self._close('done')

    def _close(self, state):
        now = self.env.cr.now()
        for check in self:
            internal(check).write({'state': state, 'closed_at': now, 'total_hours': (now - check.create_date).total_seconds() / 3600,
                                   **({} if check.answered_at else {'answered_by': self.env.uid, 'answered_at': now, 'answer_hours': (now - check.create_date).total_seconds() / 3600})})
            check._announce()

    def _wait(self, until, note=None):
        self._need(self._is_buyer(), ('waiting', 'supplier'))
        for check in self.sudo():
            internal(check).write({'state': 'supplier', 'wait_until': until, **({'answer_note': note} if note else {})})
            check._tell(self.env._('%(p)s: menunggu pemasok sampai %(d)s.', p=check.product_tmpl_id.name, d=format_date(self.env, until)) + (f' {note}' if note else ''))

    def _refuse(self, reason, replacement, note=None):
        self._need(self._is_buyer() or self._is_pricer(), OPEN)
        for check in self.sudo():
            internal(check).write({'refuse_reason': reason, 'replacement_id': replacement.id if replacement and len(self) == 1 else False, **({'answer_note': note} if note else {})})
            check._close('refused')

    def action_wait(self):
        return self._open_window('wait')

    def action_refuse(self):
        return self._open_window('refuse')

    def _open_window(self, mode):
        wizard = self.env['clickerp.price.check.answer'].create({'mode': mode, 'check_ids': [Command.set(self.ids)]})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Menunggu Pemasok') if mode == 'wait' else self.env._('Tidak Bisa'), 'res_model': wizard._name, 'res_id': wizard.id, 'views': [(False, 'form')], 'target': 'new'}

    @api.model
    def _cron_back_to_queue(self):
        """Janji pemasok yang sudah lewat kembali ke antrean Pembelian."""
        for check in self.sudo().search([('state', '=', 'supplier'), ('wait_until', '<', fields.Date.today())]):
            internal(check).write({'state': 'waiting'})

    # ------------------------------------------------------------------ mengabari
    def _result_text(self):
        self.ensure_one()
        name = self.product_tmpl_id.name
        if self.state == 'refused':
            text = self.env._('%(p)s tidak bisa ditawarkan: %(r)s.', p=name, r=dict(REASONS)[self.refuse_reason].lower() if self.refuse_reason else '-')
            if self.replacement_id:
                text += ' ' + self.env._('Penggantinya %s.', self.replacement_id.name)
        else:
            text = self.env._('%(p)s bisa ditawarkan: %(a)s, berlaku sampai %(d)s.', p=name, a=format_amount(self.env, self.product_tmpl_id.list_price, self.product_tmpl_id.currency_id), d=format_date(self.env, self.valid_until))
        return f'{text} {self.answer_note}' if self.answer_note else text

    def _tell(self, text):
        """Satu kabar untuk tiap penanya, ditulis di dokumen asalnya supaya terbaca di tempat ia bekerja."""
        self.ensure_one()
        loose = self.env['res.users']
        for (model, number), asks in self.ask_ids.grouped(lambda ask: (ask.res_model, ask.res_id)).items():
            people = asks.user_id.filtered(lambda user: user.active and user != self.env.user)
            record = self.env[model].sudo().browse(number).exists() if model and model in self.env else None
            if record is not None and record and model != 'product.template' and hasattr(record, 'message_post'):
                record.message_post(body=text, partner_ids=people.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')
            else:
                loose |= people
        if loose:
            self.message_notify(partner_ids=loose.partner_id.ids, subject=self.env._('Cek Harga: %s', self.product_tmpl_id.name), body=Markup('<p>%s</p>') % text)

    def _announce(self):
        for check in self:
            check._update_sources()
            check._tell(check._result_text())

    def _update_sources(self):
        """Baris Inquiry dinilai ulang; harga di draf penawaran ikut berubah hanya bila belum diubah orang."""
        self.ensure_one()
        asks = self.ask_ids
        inquiries = self.env['pi.inquiry'].sudo().browse(asks.filtered(lambda ask: ask.res_model == 'pi.inquiry').mapped('res_id')).exists()
        lines = inquiries.line_ids.filtered(lambda line: line.product_tmpl_id == self.product_tmpl_id and not line.sale_line_id)
        if self.state == 'refused' and not self.replacement_id:
            lines.write({'unfulfillable_reason': self._result_text()[:200]})
        lines._classify()
        lines._pricing_autorun()
        if self.state == 'done':
            orders = self.env['sale.order'].sudo().browse(asks.filtered(lambda ask: ask.res_model == 'sale.order').mapped('res_id')).exists().filtered(lambda order: order.state == 'draft')
            for line in orders.order_line.filtered(lambda line: line.product_id.product_tmpl_id == self.product_tmpl_id):
                before = line.product_id.uom_id._compute_price(self.company_currency_id._convert(self.old_sale_price, line.currency_id, line.company_id, fields.Date.today()), line.product_uom_id)
                if line.currency_id.compare_amounts(line.price_unit, before) == 0 and not line.discount:
                    line.with_context(price_check_apply=True).price_unit = line.product_id.uom_id._compute_price(
                        self.company_currency_id._convert(self.sale_price, line.currency_id, line.company_id, fields.Date.today()), line.product_uom_id)

    def _asked_message(self):
        if not self:
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'info', 'message': self.env._('Tidak ada barang yang harganya perlu dicek.')}}
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'title': self.env._('Cek harga diminta'), 'message': self.env._('%s barang menunggu jawaban Pembelian. Anda akan diberi tahu.', len(self)), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def action_open_product(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'product.template', 'res_id': self.product_tmpl_id.id, 'views': [(False, 'form')], 'target': 'current'}


class PriceCheckAsk(models.Model):
    _name = 'clickerp.price.check.ask'
    _description = 'Penanya Cek Harga'
    _order = 'id'

    check_id = fields.Many2one('clickerp.price.check', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='check_id.company_id', store=True)
    user_id = fields.Many2one('res.users', 'Penanya', required=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', 'Pelanggan', ondelete='set null')
    res_model = fields.Char()
    res_id = fields.Many2oneReference(model_field='res_model')
    source = fields.Char('Asal', compute='_compute_source')
    note = fields.Text('Catatan')
    deadline = fields.Date('Tenggat')

    @api.depends('res_model', 'res_id')
    def _compute_source(self):
        for ask in self:
            record = ask.env[ask.res_model].sudo().browse(ask.res_id).exists() if ask.res_model and ask.res_model in ask.env else None
            ask.source = record.display_name if record else ask.env._('Halaman produk')


class PriceCheckAnswer(models.TransientModel):
    _name = 'clickerp.price.check.answer'
    _description = 'Jawaban Cek Harga'

    mode = fields.Selection([('wait', 'Menunggu'), ('refuse', 'Tidak Bisa')], required=True, readonly=True)
    check_ids = fields.Many2many('clickerp.price.check', readonly=True)
    count = fields.Integer(compute='_compute_count')
    until = fields.Date('Ditunggu Sampai', default=lambda self: self.env.company._clickerp_local_day() + timedelta(days=3))
    reason = fields.Selection(REASONS, 'Alasan')
    replacement_id = fields.Many2one('product.template', 'Penggantinya')
    note = fields.Text('Keterangan')

    @api.depends('check_ids')
    def _compute_count(self):
        for wizard in self:
            wizard.count = len(wizard.check_ids)

    def action_apply(self):
        self.ensure_one()
        note = (self.note or '').strip() or None
        if self.mode == 'wait':
            if not self.until or self.until < self.env.company._clickerp_local_day():
                raise UserError(self.env._('Isi tanggal hari ini atau sesudahnya.'))
            self.check_ids._wait(self.until, note)
        else:
            if not self.reason or self.reason == 'other' and not note:
                raise UserError(self.env._('Pilih alasannya. Untuk “Lainnya”, tulis keterangannya.'))
            self.check_ids._refuse(self.reason, self.replacement_id, note)
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}


class SupplierEvidence(models.Model):
    _inherit = 'clickerp.supplier.evidence'

    price_id = fields.Many2one(required=False)
    check_id = fields.Many2one('clickerp.price.check', 'Cek Harga', index='btree_not_null', ondelete='cascade')

    @api.constrains('price_id', 'check_id')
    def _check_owner(self):
        if self.filtered(lambda proof: not proof.price_id and not proof.check_id):
            raise ValidationError(self.env._('Bukti harus milik satu harga pemasok atau satu cek harga.'))


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    price_check_state = fields.Selection(STATES, 'Cek Harga', compute='_compute_price_check_state')

    def _compute_price_check_state(self):
        states = {check.product_tmpl_id.id: check.state for check in self.env['clickerp.price.check'].sudo().search([('product_tmpl_id', 'in', self.ids), ('company_id', '=', self.env.company.id), ('state', 'in', OPEN)])}
        for product in self:
            product.price_check_state = states.get(product.id, False)

    def _price_check_lines(self):
        """Satu baris per barang yang harganya lewat, beserta sampai mana pertanyaannya."""
        labels, rows = dict(STATES), []
        for product in self:
            check = self.env['clickerp.price.check'].sudo().search([('product_tmpl_id', '=', product.id), ('company_id', '=', self.env.company.id), ('state', 'in', OPEN)], limit=1)
            text = labels[check.state].lower() if check else self.env._('belum ditanyakan')
            if check.state == 'supplier' and check.wait_until:
                text += ' ' + self.env._('sampai %s', format_date(self.env, check.wait_until))
            rows.append(f'{product.name}: {text}')
        return '\n'.join(rows) or False

    def action_price_check(self):
        """Dari formulir atau dari beberapa produk yang dicentang di daftar."""
        if not self:
            raise UserError(self.env._('Pilih produknya dulu.'))
        return self.env['clickerp.price.check']._ask(self)._asked_message()

    def write(self, vals):
        """Harga yang diperpanjang dari layar lain sudah menjawab pertanyaannya."""
        res = super().write(vals)
        if vals.get('price_valid_until') and not self.env.context.get('price_check_apply'):
            checks = self.env['clickerp.price.check'].sudo().search([('product_tmpl_id', 'in', self.ids), ('state', 'in', OPEN)])
            for check in checks.filtered(lambda check: check.product_tmpl_id.sale_ok and not check.product_tmpl_id.price_expired):
                product = check.product_tmpl_id
                internal(check).write({'outcome': 'same' if product.list_price == check.old_sale_price else 'changed', 'sale_price': product.list_price, 'valid_until': product.price_valid_until})
                check._close('done')
        return res


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def action_price_check(self):
        return self.product_tmpl_id.action_price_check()


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    price_check_ready = fields.Boolean(compute='_compute_price_check_ready')
    price_check_text = fields.Text(compute='_compute_price_check_ready')

    def _stale_lines(self):
        return self.line_ids.filtered(lambda line: line.product_tmpl_id and not line.sale_line_id and line.product_tmpl_id.price_expired)

    @api.depends('line_ids.product_tmpl_id', 'line_ids.match_status', 'state')
    def _compute_price_check_ready(self):
        for inquiry in self:
            stale = inquiry._stale_lines().product_tmpl_id if inquiry.state not in ('won', 'lost', 'cancelled') else self.env['product.template']
            inquiry.price_check_ready = bool(stale.filtered(lambda product: not product.price_check_state))
            inquiry.price_check_text = stale._price_check_lines()

    def action_price_check(self):
        self.ensure_one()
        self.check_access('write')
        checks = self.env['clickerp.price.check']._ask(self._stale_lines().product_tmpl_id, self, self.company_id, self.note, self.deadline, self.partner_id)
        if checks:
            self.message_post(body=self.env._('Cek harga diminta: %s.', ', '.join(checks.product_tmpl_id.mapped('name'))), subtype_xmlid='mail.mt_note')
        return checks._asked_message()


class InquiryLine(models.Model):
    _inherit = 'pi.inquiry.line'

    def action_request_revalidation(self):
        """Produk tanpa versi penawaran komersial dicek lewat Cek Harga, yang punya jawaban; sisanya tetap lewat tugas revalidasi."""
        stale = self.filtered(lambda line: line.product_tmpl_id.price_expired)
        for inquiry, lines in stale.grouped('inquiry_id').items():
            self.env['clickerp.price.check']._ask(lines.product_tmpl_id, inquiry, inquiry.company_id, inquiry.note, inquiry.deadline, inquiry.partner_id)
        return super(InquiryLine, self - stale).action_request_revalidation() if self - stale else True


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    price_check_ready = fields.Boolean(compute='_compute_price_check')
    price_check_text = fields.Text(compute='_compute_price_check')

    def _stale_products(self):
        return self.order_line.product_id.product_tmpl_id.filtered(lambda product: product.price_expired and not product.sale_ok)

    @api.depends('order_line.product_id', 'state')
    def _compute_price_check(self):
        for order in self:
            stale = order._stale_products() if order.state == 'draft' else self.env['product.template']
            order.price_check_ready = bool(stale.filtered(lambda product: not product.price_check_state))
            order.price_check_text = stale._price_check_lines()

    def action_price_check(self):
        self.ensure_one()
        self.check_access('write')
        return self.env['clickerp.price.check']._ask(self._stale_products(), self, self.company_id, None, None, self.partner_id)._asked_message()


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _documents(self, taken):
        """Antrean bersama Pembelian dan penetap harga jual: satu baris berisi jumlahnya, bukan satu baris per barang."""
        out, Check = super()._documents(taken), self.env['clickerp.price.check']
        for right, state, title in ((self.env.user.has_group(BUYER), 'waiting', self.env._('Cek harga menunggu jawaban')), (Check._is_pricer(), 'pricing', self.env._('Cek harga menunggu harga jual'))):
            checks = Check.search([('state', '=', state)], order='deadline, id') if right else Check
            if checks:
                out.append(self._item('document', f'price-check-{state}', f'{title} ({len(checks)})', checks[:1].deadline, sub=', '.join(checks[:4].product_tmpl_id.mapped('name')) + ('…' if len(checks) > 4 else ''),
                                      origin=self.env._('Cek Harga'), model=Check._name, res_id=checks[:1].id))
        return out
