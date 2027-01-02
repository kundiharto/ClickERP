"""Dokumen dari sistem lama: tandanya, dan yang tidak boleh terjadi padanya. Pembukuannya tetap di sistem lama sampai saldonya dipindahkan."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_pi_core.models.util import internal

from .quiet import loading

PAID = [('paid', 'Lunas'), ('partial', 'Sebagian'), ('open', 'Belum dibayar')]


class OldDocument(models.AbstractModel):
    _name = 'clickerp.old.document'
    _description = 'Dokumen Sistem Lama'

    old_system = fields.Boolean('Dari Sistem Lama', readonly=True, copy=False, index='btree_not_null')
    old_live = fields.Boolean('Masih Dilanjutkan', readonly=True, copy=False, help='Dokumen lama yang sisanya dikerjakan di sini')

    def _old_closed(self):
        """Riwayat yang sudah selesai. Selama migrasinya berjalan, pemuatnya sendiri tetap boleh mengubah."""
        return self.browse() if loading(self.env) else self.filtered(lambda doc: doc.old_system and not doc.old_live)

    def _old_copied(self, pairs, default):
        """Pajak lama hanya untuk riwayat. Salinannya memakai pajak yang berlaku sekarang; yang dulu tanpa pajak tetap tanpa pajak."""
        for old, new in pairs:
            tax = (new.company_id or self.env.company)[default]
            if old.old_system and tax:
                new.order_line.filtered(lambda line: line.tax_ids and not any(line.tax_ids.mapped('active'))).tax_ids = tax
        return True

    def _old_refuse(self, text):
        if closed := self._old_closed():
            raise UserError(self.env._('%(d)s berasal dari sistem lama dan sudah selesai. %(t)s', d=', '.join(closed[:3].mapped('display_name')), t=text))


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'clickerp.old.document']

    def _quote_store_version(self, **extra):
        """Isi dokumennya sendiri sudah menjadi riwayat; salinan versinya tidak perlu."""
        return None if loading(self.env) else super()._quote_store_version(**extra)

    def _quote_check_hold(self, *args, **kwargs):
        return None if loading(self.env) else super()._quote_check_hold(*args, **kwargs)

    def copy(self, default=None):
        orders = super().copy(default)
        self._old_copied(zip(self, orders), 'account_sale_tax_id')
        return orders

    def _old_as_sent(self):
        """Penawaran lama yang masih berlaku sudah di tangan pelanggan: disimpan sebagai versi terkirim, jadi tidak dinilai ulang dan perubahannya lewat revisi."""
        for order in self.filtered(lambda order: order.old_live and order.state == 'sent'):
            order._quote_store_version(sent_at=order.date_order)
            for line in order.order_line.filtered('product_id'):
                internal(line).write({'quote_cleared_price': line._quote_net_price()})

    def action_unlock(self):
        self.filtered(lambda order: order.state == 'sale')._old_refuse(self.env._('Buat pesanan baru bila pelanggannya memesan lagi.'))
        return super().action_unlock()

    def action_reopen_order(self):
        self._old_refuse(self.env._('Tagihannya dicatat di sana.'))
        return super().action_reopen_order()

    def _action_cancel(self):
        self.filtered(lambda order: order.state == 'sale')._old_refuse(self.env._('Pesanannya tidak bisa dibatalkan.'))
        return super()._action_cancel()

    def unlink(self):
        self._old_refuse(self.env._('Riwayatnya tidak bisa dihapus.'))
        return super().unlink()


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    old_ref = fields.Integer('Nomor di Sistem Lama', readonly=True, copy=False, index='btree_not_null')

    def _pi_guard(self):
        """Kelayakan dinilai saat menawarkan, bukan saat riwayatnya dimuat."""
        return None if loading(self.env) else super()._pi_guard()


class PurchaseOrder(models.Model):
    _name = 'purchase.order'
    _inherit = ['purchase.order', 'clickerp.old.document']

    old_shut = fields.Boolean('Tidak Ditagih Lagi', readonly=True, copy=False)

    @api.depends('old_shut')
    def _get_invoiced(self):
        super()._get_invoiced()
        self.filtered(lambda order: order.old_shut and order.state == 'purchase').invoice_status = 'invoiced'

    def copy(self, default=None):
        orders = super().copy(default)
        self._old_copied(zip(self, orders), 'account_purchase_tax_id')
        return orders

    def button_unlock(self):
        self._old_refuse(self.env._('Buat order baru bila barangnya dibeli lagi.'))
        return super().button_unlock()

    def button_cancel(self):
        self.filtered(lambda order: order.state == 'purchase')._old_refuse(self.env._('Ordernya tidak bisa dibatalkan.'))
        return super().button_cancel()

    def unlink(self):
        self._old_refuse(self.env._('Riwayatnya tidak bisa dihapus.'))
        return super().unlink()


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    old_ref = fields.Integer('Nomor di Sistem Lama', readonly=True, copy=False, index='btree_not_null')


class StockPicking(models.Model):
    _name = 'stock.picking'
    _inherit = ['stock.picking', 'clickerp.old.document']

    def _old_home(self):
        house = self.picking_type_id.warehouse_id or self.env['stock.warehouse'].search([('company_id', '=', self.company_id.id)], limit=1)
        return house.lot_stock_id

    def _at_home(self, values):
        """Barang lama yang diretur keluar dari gudang atau masuk ke gudang, bukan lewat lokasi riwayat."""
        for name in ('location_id', 'location_dest_id'):
            if values.get(name) and self.env['stock.location'].browse(values[name]).old_system:
                values[name] = self._old_home().id
        return values

    def _prepare_return_picking_default_values(self):
        return self._at_home(super()._prepare_return_picking_default_values())

    def _prepare_return_move_default_values(self, move_id):
        return self._at_home(super()._prepare_return_move_default_values(move_id))

    def unlink(self):
        self._old_refuse(self.env._('Riwayatnya tidak bisa dihapus.'))
        return super().unlink()


class StockMove(models.Model):
    _inherit = 'stock.move'

    old_ref = fields.Integer('Nomor di Sistem Lama', readonly=True, copy=False, index='btree_not_null')


class StockLocation(models.Model):
    _inherit = 'stock.location'

    old_system = fields.Boolean('Lokasi Riwayat Sistem Lama', readonly=True, copy=False)


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    def check_quantity(self):
        """Satu alat bisa terkirim dua kali dalam riwayat bila kembalinya dulu tidak dicatat."""
        return None if loading(self.env) else super().check_quantity()


class AccountMove(models.Model):
    _inherit = 'account.move'

    old_system = fields.Boolean('Dari Sistem Lama', readonly=True, copy=False, index='btree_not_null')
    old_paid = fields.Selection(PAID, 'Pembayaran di Sistem Lama', readonly=True, copy=False)
    old_residual = fields.Monetary('Sisa di Sistem Lama', readonly=True, copy=False)

    def _old_refuse(self):
        if not loading(self.env) and (old := self.filtered('old_system')):
            raise UserError(self.env._('%s berasal dari sistem lama dan hanya untuk dilihat. Pembayaran dan koreksinya dicatat di sana sampai saldonya dipindahkan.', ', '.join(old[:3].mapped('name'))))

    @api.depends('old_system')
    def _compute_show_reset_to_draft_button(self):
        super()._compute_show_reset_to_draft_button()
        self.filtered('old_system').show_reset_to_draft_button = False

    def button_draft(self):
        self._old_refuse()
        return super().button_draft()

    def action_post(self):
        self._old_refuse()
        return super().action_post()

    def _post(self, soft=True):
        self._old_refuse()
        return super()._post(soft=soft)

    def button_cancel(self):
        self._old_refuse()
        return super().button_cancel()

    def _reverse_moves(self, default_values_list=None, cancel=False):
        self._old_refuse()
        return super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_old_system(self):
        self._old_refuse()

    def _old_title(self):
        return {'out_invoice': self.env._('Faktur'), 'out_refund': self.env._('Nota Kredit'), 'in_invoice': self.env._('Tagihan Pemasok'), 'in_refund': self.env._('Nota Kredit Pemasok')}.get(self.move_type, '')


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    old_system = fields.Boolean('Dari Sistem Lama', readonly=True, copy=False, index='btree_not_null')


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    old_system = fields.Boolean('Dari Sistem Lama', readonly=True, copy=False, index='btree_not_null')

    @api.constrains('origin', 'lead_id', 'partner_id', 'requester_id', 'department_id', 'purpose_kind', 'purpose_text')
    def _check_origin(self):
        """Inquiry lama boleh tanpa peluang: di sana hubungannya tidak wajib."""
        return super(Inquiry, self.filtered(lambda row: not row.old_system))._check_origin()

    def _ensure_lead(self, vals):
        return False if loading(self.env) else super()._ensure_lead(vals)


class InquiryLine(models.Model):
    _inherit = 'pi.inquiry.line'

    def _classify(self):
        return None if loading(self.env) else super()._classify()

    def _pricing_autorun(self):
        return None if loading(self.env) else super()._pricing_autorun()


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _document_domain(self, model):
        """Riwayat bukan pekerjaan hari ini; yang masih dilanjutkan tetap tampil."""
        fields_here = self.env[model]._fields
        running = ['|', ('old_system', '=', False), ('old_live', '=', True)] if 'old_live' in fields_here else []
        return [*super()._document_domain(model), *running]
