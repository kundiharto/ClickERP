"""Riwayat revisi: satu penawaran direvisi berkali-kali tanpa membuat dokumen baru.

Isi yang diterima pelanggan disimpan setiap kali penawaran menjadi Terkirim dan tidak dapat diubah lagi. Penawaran terkirim terkunci;
semua jalan kembali ke draf (tombol “Buat Revisi”, diskon yang disetujui, penawaran batal yang dibuka lagi) menaikkan nomor revisi di `write`."""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS, WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .version_diff import compare, render

# Isi yang tercetak atau disepakati. Yang lain (salesperson, tag, nomor PO pelanggan, tanggal kirim, masa berlaku) tetap bebas diubah.
LOCKED_ORDER = {'partner_id', 'partner_invoice_id', 'currency_id', 'pricelist_id', 'fiscal_position_id', 'payment_term_id', 'prepayment_percent',
                'prepayment_amount', 'note', 'document_tax_mode'}
LOCKED_LINE = {'product_id', 'product_template_id', 'product_uom_qty', 'product_uom_id', 'price_unit', 'discount', 'tax_ids', 'name', 'label', 'display_type',
               'sequence', 'quote_stock_status', 'quote_stock_manual', 'quote_stock_saved', 'quote_warranty', 'collapse_prices', 'collapse_composition', 'is_optional'}

# Mengirim dan merevisi penawaran ke pelanggan diputuskan manusia.
WRITE_DENIED_MODELS.update({'clickerp.quotation.version', 'clickerp.quotation.version.line'})
WRITE_DENIED_FIELDS.setdefault('sale.order', set()).add('quote_revision')


def _changes(record, vals, names):
    """Kolom yang nilainya benar-benar berubah; menulis ulang nilai yang sama bukan perubahan."""
    changed = []
    for name in names & set(vals):
        field, value = record._fields.get(name), vals[name]
        if field is None:
            continue
        if field.type in ('one2many', 'many2many'):
            now = set(record[name].ids)
            new = set(now)
            for command in value or []:
                kind, target = command[0], command[1] if len(command) > 1 else 0
                if kind == Command.SET:
                    new = set(command[2])
                elif kind == Command.CLEAR:
                    new = set()
                elif kind == Command.LINK:
                    new.add(target)
                elif kind in (Command.UNLINK, Command.DELETE):
                    new.discard(target)
                else:
                    new.add(object())
            same = new == now
        else:
            same = field.convert_to_cache(value, record) == field.convert_to_cache(record[name], record)
        if not same:
            changed.append(name)
    return changed


class QuotationVersion(models.Model):
    _name = 'clickerp.quotation.version'
    _description = 'Versi Penawaran'
    _order = 'order_id, revision desc'

    order_id = fields.Many2one('sale.order', 'Penawaran', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True)
    revision = fields.Integer('Revisi', readonly=True)
    order_name = fields.Char('Nomor', readonly=True)
    partner_id = fields.Many2one('res.partner', 'Pelanggan', readonly=True, ondelete='restrict')
    sent_at = fields.Datetime('Dikirim Pada', readonly=True, help='Kosong bila versi ini sudah terkirim sebelum riwayat revisi dipasang.')
    sent_by = fields.Many2one('res.users', 'Dikirim Oleh', readonly=True)
    date_order = fields.Datetime('Tanggal Penawaran', readonly=True)
    validity_date = fields.Date('Berlaku Sampai', readonly=True)
    payment_term = fields.Char('Termin', readonly=True)
    dp_percent = fields.Float('DP', readonly=True)
    note = fields.Html('Keterangan', readonly=True)
    revision_note = fields.Char('Catatan Revisi', readonly=True)
    amount_untaxed = fields.Monetary('Sebelum Pajak', readonly=True)
    amount_tax = fields.Monetary('Pajak', readonly=True)
    amount_total = fields.Monetary('Total', readonly=True)
    line_ids = fields.One2many('clickerp.quotation.version.line', 'version_id', 'Baris', readonly=True)
    is_latest = fields.Boolean('Versi Terbaru', compute='_compute_is_latest')
    change_html = fields.Html('Perubahan', compute='_compute_change_html', sanitize=False)

    _revision_unique = models.Constraint('unique(order_id, revision)', 'Versi ini sudah tersimpan.')

    @api.depends('order_name', 'revision')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.order_name} · {rec._label()}'

    def _label(self):
        self.ensure_one()
        return self.env._('Revisi %s', self.revision) if self.revision else self.env._('Versi awal')

    @api.depends('order_id.version_ids')
    def _compute_is_latest(self):
        for rec in self:
            rec.is_latest = rec == rec.order_id.sudo().version_ids.sorted('revision')[-1:]

    def _previous(self):
        self.ensure_one()
        return self.order_id.sudo().version_ids.filtered(lambda v: v.revision < self.revision).sorted('revision')[-1:]

    def _compute_change_html(self):
        for rec in self:
            before = rec._previous()
            rec.change_html = render(rec.env, before, rec) if before else False

    # ------------------------------------------------------------------ hanya sistem yang menulis
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Versi penawaran disimpan otomatis saat penawaran dikirim.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Versi yang sudah dikirim ke pelanggan tidak dapat diubah. Buat revisi baru dari penawarannya.'))

    def unlink(self):
        raise AccessError(self.env._('Riwayat versi penawaran tidak dapat dihapus.'))

    def action_compare(self):
        self.ensure_one()
        return self.env['clickerp.quotation.compare']._open(self.order_id, self._previous() or self, self if self._previous() else self.browse())

    def action_open_order(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.order_id.id, 'view_mode': 'form'}


class QuotationVersionLine(models.Model):
    _name = 'clickerp.quotation.version.line'
    _description = 'Baris Versi Penawaran'
    _order = 'version_id, sequence, id'

    version_id = fields.Many2one('clickerp.quotation.version', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='version_id.company_id', store=True)
    currency_id = fields.Many2one(related='version_id.currency_id')
    source_id = fields.Integer('Baris Asal', readonly=True, help='Mencocokkan baris yang sama di versi berikutnya.')
    sequence = fields.Integer(readonly=True)
    display_type = fields.Selection([('line_section', 'Bagian'), ('line_subsection', 'Subbagian'), ('line_note', 'Catatan')], readonly=True)
    product_id = fields.Many2one('product.product', 'Produk', readonly=True, ondelete='restrict')
    name = fields.Text('Uraian', readonly=True)
    qty = fields.Float('Jumlah', readonly=True, digits='Product Unit')
    uom_name = fields.Char('Satuan', readonly=True)
    price_unit = fields.Float('Harga Satuan', readonly=True, digits='Product Price')
    discount = fields.Float('Disc.%', readonly=True, digits='Discount')
    taxes = fields.Char('Pajak', readonly=True)
    amount = fields.Monetary('Jumlah Harga', readonly=True)
    stock_status = fields.Char('Stock Status', readonly=True)
    warranty = fields.Char('WTY', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Versi penawaran disimpan otomatis saat penawaran dikirim.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Versi yang sudah dikirim ke pelanggan tidak dapat diubah. Buat revisi baru dari penawarannya.'))

    def unlink(self):
        raise AccessError(self.env._('Riwayat versi penawaran tidak dapat dihapus.'))


class QuotationCompare(models.TransientModel):
    _name = 'clickerp.quotation.compare'
    _description = 'Bandingkan Versi Penawaran'

    order_id = fields.Many2one('sale.order', 'Penawaran', required=True, readonly=True, ondelete='cascade')
    old_id = fields.Many2one('clickerp.quotation.version', 'Versi', required=True, ondelete='cascade', domain="[('order_id', '=', order_id)]")
    new_id = fields.Many2one('clickerp.quotation.version', 'Dibandingkan dengan', ondelete='cascade', domain="[('order_id', '=', order_id)]",
                             help='Kosong berarti isi penawaran sekarang.')
    result_html = fields.Html('Perbedaan', compute='_compute_result_html', sanitize=False)

    @api.model
    def _open(self, order, old, new):
        order.check_access('read')
        wizard = self.create({'order_id': order.id, 'old_id': old.id, 'new_id': new.id})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Bandingkan Versi'), 'res_model': self._name, 'res_id': wizard.id,
                'view_mode': 'form', 'target': 'new'}

    @api.depends('old_id', 'new_id')
    def _compute_result_html(self):
        for rec in self:
            order = rec.order_id
            if not rec.old_id or (rec.old_id | rec.new_id).order_id != order:
                rec.result_html = False
                continue
            rec.result_html = render(rec.env, rec.old_id, rec.new_id or order._quote_snapshot())


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    version_ids = fields.One2many('clickerp.quotation.version', 'order_id', 'Versi Terkirim', readonly=True)
    version_count = fields.Integer('Jumlah Versi', compute='_compute_version_count', compute_sudo=True)
    quote_revising = fields.Boolean('Sedang Direvisi', compute='_compute_quote_revising', compute_sudo=True,
                                    help='Pelanggan masih memegang versi lama; versi baru belum dikirim.')
    quote_revision_note = fields.Char('Catatan Revisi', copy=False, help='Opsional: alasan revisi, untuk catatan internal di riwayat versi. Tidak tercetak di penawaran.')
    validity_date = fields.Date(tracking=True)

    @api.depends('version_ids')
    def _compute_version_count(self):
        for order in self:
            order.version_count = len(order.version_ids)

    @api.depends('state', 'quote_revision', 'version_ids')
    def _compute_quote_revising(self):
        for order in self:
            order.quote_revising = order.state == 'draft' and bool(order.quote_revision or order.version_ids)

    # ------------------------------------------------------------------ menyimpan versi
    def _quote_snapshot_values(self):
        """Isi yang diterima pelanggan. Biaya dan margin sengaja tidak ikut."""
        self.ensure_one()
        order = self.sudo()
        lines = [{
            'source_id': line._origin.id, 'sequence': index, 'display_type': line.display_type or False, 'product_id': line.product_id.id, 'name': line.name,
            'qty': line.product_uom_qty, 'uom_name': line.product_uom_id.name, 'price_unit': line.price_unit, 'discount': line.discount,
            'taxes': ', '.join(t.invoice_label or t.name for t in line.tax_ids) or False,
            'amount': line.price_total if order.company_price_include == 'tax_included' else line.price_subtotal,
            'stock_status': line.quote_stock_status, 'warranty': line.quote_warranty,
        } for index, line in enumerate(order.order_line.filtered(lambda l: not l.is_downpayment), 1)]
        return {
            'order_id': order._origin.id, 'company_id': order.company_id.id, 'currency_id': order.currency_id.id, 'revision': order.quote_revision,
            'order_name': order.name, 'partner_id': order.partner_id.id, 'date_order': order.date_order, 'validity_date': order.validity_date,
            'payment_term': order.payment_term_id.name, 'dp_percent': order.prepayment_percent, 'note': order.note,
            'revision_note': order.quote_revision_note, 'amount_untaxed': order.amount_untaxed, 'amount_tax': order.amount_tax,
            'amount_total': order.amount_total, 'line_ids': [Command.create(vals) for vals in lines]}

    def _quote_snapshot(self):
        """Isi sekarang dalam bentuk versi, tidak tersimpan, untuk dibandingkan."""
        return self.env['clickerp.quotation.version'].sudo().new(self._quote_snapshot_values())

    def _quote_sent_version(self):
        """Versi terkirim untuk nomor revisi sekarang."""
        self.ensure_one()
        return self.sudo().version_ids.filtered(lambda v: v.revision == self.quote_revision)[:1]

    def _quote_store_version(self, **extra):
        Version = internal(self.env['clickerp.quotation.version'].sudo())
        for order in self:
            if not order._quote_sent_version():
                Version.create({**order._quote_snapshot_values(), 'sent_at': fields.Datetime.now(), 'sent_by': self.env.uid, **extra})
        self.invalidate_recordset(['version_ids'])

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        self._quote_check_revision_field(vals_list)
        orders = super().create(vals_list)
        orders._quote_check_hold(states=('sent', 'sale'))
        orders.filtered(lambda o: o.state == 'sent')._quote_store_version()
        return orders

    def write(self, vals):
        self._quote_check_revision_field([vals])
        self._quote_check_lock(vals)
        state = vals.get('state')
        if state in ('sent', 'sale') and len(vals) > 1 and {*LOCKED_ORDER, 'order_line'} & set(vals):   # isinya ditulis dulu, supaya yang diperiksa dan disimpan adalah isi yang dikirim
            self.write({name: value for name, value in vals.items() if name != 'state'})
            vals = {'state': state}
        if state and state != 'draft':
            self._quote_freeze_stock()
        if state == 'sale':
            self.filtered(lambda o: o.state != 'sale')._quote_apply_lead()
        elif state == 'draft':
            self._quote_release_lead()
        reopened = self.filtered(lambda o: o.state == 'sent' or (o.state == 'cancel' and o._quote_sent_version())) if state == 'draft' else self.browse()
        sent = self.filtered(lambda o: o.state != 'sent') if state == 'sent' else self.browse()
        for order in sent:
            version = order._quote_sent_version()
            if version and compare(self.env, version, order._quote_snapshot(), dates=False):
                raise UserError(self.env._('Isi penawaran %s sudah berbeda dari yang pernah dikirim. Kembalikan ke draf dulu, lalu kirim sebagai revisi baru.', order.name))
        if reopened:
            for order in reopened:
                super(SaleOrder, order).write({**vals, **order._quote_next_revision_values()})
            if self - reopened:
                super(SaleOrder, self - reopened).write(vals)
            return True
        result = super().write(vals)
        sent._quote_store_version()
        return result

    def _quote_check_revision_field(self, vals_list):
        if any('quote_revision' in vals for vals in vals_list) and not (self.env.su or is_internal(self.env)):
            raise AccessError(self.env._('Nomor revisi diisi oleh sistem. Klik “Buat Revisi” di penawaran.'))

    def _quote_check_lock(self, vals):
        """Isi penawaran terkirim hanya berubah lewat revisi. Proses sistem (termasuk pilihan opsional pelanggan di portal) tidak dibatasi."""
        if self.env.su or not LOCKED_ORDER & set(vals):
            return
        for order in self.filtered(lambda o: o.state == 'sent'):
            if _changes(order, vals, LOCKED_ORDER):
                raise UserError(order._quote_locked_message())

    def _quote_locked_message(self):
        return self.env._('Penawaran %s sudah terkirim, jadi isinya terkunci. Klik “Buat Revisi” untuk mengubahnya; nomornya tetap sama.', self[:1].name)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_versions(self):
        for order in self:
            if order.sudo().version_ids:
                raise UserError(self.env._('Penawaran %s sudah pernah dikirim ke pelanggan, jadi riwayatnya tidak dapat dihapus. Klik “Batal” bila tidak dipakai lagi.', order.name))

    # ------------------------------------------------------------------ merevisi
    def _quote_next_revision_values(self):
        self.ensure_one()
        today = fields.Date.context_today(self)
        values = {'quote_revision': self.quote_revision + 1, 'quote_revision_note': False, 'date_order': fields.Datetime.now()}
        if self.validity_date and self.validity_date < today:
            values['validity_date'] = fields.Date.add(today, days=self.company_id.quotation_validity_days or 30)
        return values

    def action_quote_revise(self):
        """Buat Revisi: dokumen yang sama kembali menjadi draf dengan nomor revisi berikutnya."""
        for order in self:
            order.check_access('write')
            if order.state != 'sent':
                raise UserError(self.env._('Hanya penawaran terkirim yang perlu direvisi. Penawaran draf dapat langsung diubah.'))
            if order.sudo().transaction_ids.filtered(lambda t: t.state in ('pending', 'authorized', 'done')):
                raise UserError(self.env._('Pelanggan sudah membayar atau pembayarannya sedang diproses untuk versi ini. Selesaikan pembayarannya lebih dulu.'))
            order.action_draft()
            order.message_post(body=self.env._('Revisi %s mulai disusun. Pelanggan tidak dapat menyetujui versi lama sampai revisi ini dikirim.', order.quote_revision))
        return True

    def action_quote_cancel_revision(self):
        """Batalkan revisi yang belum mengubah apa pun: versi yang dipegang pelanggan berlaku lagi."""
        self.ensure_one()
        self.check_access('write')
        last = self.sudo().version_ids.sorted('revision')[-1:]
        if self.state != 'draft' or not last or last.revision >= self.quote_revision:
            raise UserError(self.env._('Tidak ada revisi yang dapat dibatalkan.'))
        if self.sudo().discount_pending:
            raise UserError(self.env._('Pengajuan diskon masih menunggu keputusan. Tarik dulu pengajuannya.'))
        # Stok yang bergerak bukan perubahan isi: Stock Status kembali seperti di versi itu, kecuali yang diketik sales.
        self = self.with_context(quote_stock_saved=True)
        self._quote_restore_stock(last)
        if compare(self.env, last, self._quote_snapshot(), dates=False):
            raise UserError(self.env._('Isi penawaran sudah berbeda dari %s. Kembalikan perubahannya lebih dulu, atau kirim sebagai revisi baru.', last._label()))
        internal(self).write({'quote_revision': last.revision, 'quote_revision_note': last.revision_note, 'validity_date': last.validity_date, 'date_order': last.date_order})
        self.write({'state': 'sent'})
        self.message_post(body=self.env._('Revisi dibatalkan. %s berlaku lagi.', last._label()))
        return True

    def action_view_versions(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_quotation.action_version'), 'domain': [('order_id', '=', self.id)]}

    def action_compare_versions(self):
        """Versi terakhir yang terkirim terhadap isi sekarang; bila tidak sedang direvisi, dua versi terakhir."""
        self.ensure_one()
        self.check_access('read')
        versions = self.version_ids.sorted('revision')
        if not versions:
            raise UserError(self.env._('Penawaran ini belum pernah dikirim, jadi belum ada versi untuk dibandingkan.'))
        if self.quote_revising or len(versions) < 2:
            return self.env['clickerp.quotation.compare']._open(self, versions[-1], versions.browse())
        return self.env['clickerp.quotation.compare']._open(self, versions[-2], versions[-1])

    # ------------------------------------------------------------------ portal: hanya versi terbaru yang terkirim
    def _has_to_be_signed(self):
        return super()._has_to_be_signed() and self.state == 'sent'

    def _has_to_be_paid(self):
        return super()._has_to_be_paid() and self.state == 'sent'

    def _can_be_edited_on_portal(self):
        return super()._can_be_edited_on_portal() and self.state == 'sent'

    def _quote_portal_blocker(self, revision=None):
        """Alasan pelanggan belum dapat menyetujui atau membayar; kosong bila boleh. `revision`: versi yang sedang ia lihat."""
        self.ensure_one()
        if self.state not in ('draft', 'sent'):
            return False
        if self.quote_revising:
            return self.env._('Penawaran ini sedang diperbarui. Tunggu versi terbarunya, atau hubungi salesperson Anda.')
        if revision is not None and revision != self.quote_revision:
            return self.env._('Penawaran ini sudah diperbarui sejak Anda membukanya. Muat ulang halaman untuk membaca versi terbaru.')
        if self.state == 'draft' and self._quote_hold_message():
            return self.env._('Penawaran ini belum siap disetujui. Hubungi salesperson Anda.')
        # Harga khusus terikat jumlahnya, termasuk saat pelanggan mengubah jumlah produk opsional sendiri.
        if self.state == 'sent' and self.order_line.filtered(lambda l: l._quote_agreed())._quote_held():
            return self.env._('Jumlah barang tidak sesuai dengan harga khusus yang diberikan. Sesuaikan jumlahnya, atau hubungi salesperson Anda.')
        return False


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _quote_locked(self):
        return self.filtered(lambda l: l.order_id.state == 'sent') if not self.env.su else self.browse()

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            orders = self.env['sale.order'].browse({vals['order_id'] for vals in vals_list if vals.get('order_id')}).filtered(lambda o: o.state == 'sent')
            # Penawaran yang dibuat langsung berstatus terkirim (impor) belum punya versi; barisnya sedang diisi.
            locked = orders.filtered(lambda o: o._quote_sent_version())
            if locked:
                raise UserError(locked._quote_locked_message())
        return super().create(vals_list)

    def write(self, vals):
        if LOCKED_LINE & set(vals):
            for line in self._quote_locked():
                if _changes(line, vals, LOCKED_LINE):
                    raise UserError(line.order_id._quote_locked_message())
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_sent(self):
        if self._quote_locked():
            raise UserError(self.order_id._quote_locked_message())


class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    quote_revision = fields.Integer('Revisi Penawaran', readonly=True, help='Versi penawaran yang dibayar pelanggan.')

    @api.model_create_multi
    def create(self, vals_list):
        transactions = super().create(vals_list)
        for tx in transactions:
            order = tx.sale_order_ids
            if len(order) == 1:   # -1: dibuat saat isinya sedang direvisi, jadi tidak mewakili versi mana pun
                tx.with_context(payment_safe_write=True).quote_revision = -1 if order.quote_revising else order.quote_revision
        return transactions

    def _check_amount_and_confirm_order(self):
        """Pembayaran untuk versi lama tidak mengonfirmasi penawaran yang isinya sudah berubah; uangnya tetap tercatat dan sales diberi tahu."""
        stale = self.browse()
        for tx in self:
            order = tx.sale_order_ids
            if len(order) == 1 and order._quote_portal_blocker(tx.quote_revision):
                stale |= tx
                order.message_post(
                    body=self.env._('Pembayaran %(tx)s diterima untuk versi lama atau yang belum lolos pemeriksaan, jadi pesanan tidak dikonfirmasi otomatis. Periksa lalu konfirmasi sendiri.', tx=tx.reference),
                    partner_ids=order.user_id.partner_id.ids, message_type='comment', subtype_xmlid='mail.mt_note')
        return super(PaymentTransaction, self - stale)._check_amount_and_confirm_order()
