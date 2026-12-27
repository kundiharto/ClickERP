"""Status pemasok diperiksa saat order pembelian dikonfirmasi.

Pemasok Ditangguhkan atau Ditolak selalu ditahan. Pemasok yang belum disetujui atau belum punya profil mengikuti Pengaturan Sourcing:
peringatan saja (bawaan), minta izin Manajer Pembelian untuk order itu, atau ditolak."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, RedirectWarning, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .supplier import APPROVAL_STATES, SUPPLIER_APPROVER_GROUP

LEVEL_KEY = 'clickerp_pi_sourcing.unapproved_supplier_order'
LEVELS = [('warn', 'Peringatkan saja'), ('approval', 'Minta izin Manajer Pembelian'), ('block', 'Tolak')]
STOPPED = ('suspended', 'rejected')


def supplier_level(env):
    level = env['ir.config_parameter'].sudo().get_str(LEVEL_KEY)
    return level if level in dict(LEVELS) else 'warn'


class SupplierProfile(models.Model):
    _inherit = 'pi.supplier.profile'

    @api.model
    def _order_status(self, partner, company):
        """(status, profil) pemasok ini. Yang ditangguhkan atau ditolak tetap terbaca walau profilnya diarsipkan atau ordernya atas nama kontaknya."""
        profiles = self.sudo().with_context(active_test=False).search([
            ('partner_id', 'in', (partner | partner.commercial_partner_id).ids), ('company_id', '=', company.id)])
        stopped = profiles.filtered(lambda p: p.state in STOPPED)[:1]
        current = stopped or profiles.filtered('active').sorted(lambda p: p.state != 'approved')[:1]
        return current.state or 'none', current


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    supplier_status = fields.Selection([('none', 'Belum Punya Profil'), *APPROVAL_STATES], 'Status Pemasok', compute='_compute_supplier_check')
    supplier_hold = fields.Selection([('warn', 'Peringatan'), ('approval', 'Perlu Izin'), ('pending', 'Menunggu Izin'), ('block', 'Ditahan')], compute='_compute_supplier_check')
    supplier_note = fields.Char(compute='_compute_supplier_check')

    @api.depends('partner_id', 'company_id', 'state')
    def _compute_supplier_check(self):
        for order in self:
            waiting = order.partner_id and order.state in ('draft', 'sent', 'to approve')
            order.supplier_status, order.supplier_hold, order.supplier_note = order._supplier_check() if waiting else (False, False, False)

    def _supplier_check(self):
        """(status, penahan, keterangan) pemasok order ini. Penahan kosong berarti order boleh dikonfirmasi tanpa catatan."""
        self.ensure_one()
        _, name = self.env._, self.partner_id.commercial_partner_id.name or self.partner_id.display_name
        status, profile = self.env['pi.supplier.profile']._order_status(self.partner_id, self.company_id)
        if status == 'approved':
            return status, False, False
        if status in STOPPED:
            text = _('%s sedang ditangguhkan', name) if status == 'suspended' else _('%s tidak lolos verifikasi pemasok', name)
            reason = (profile.state_reason or '').strip().rstrip('.')
            return status, 'block', _('%s. Pilih pemasok lain, atau tinjau ulang pemasoknya.', f'{text}: {reason}' if reason else text)
        text = _('%s belum punya profil pemasok', name) if status == 'none' else _('%s belum disetujui sebagai pemasok', name)
        level = supplier_level(self.env)
        if level == 'block':
            return status, level, _('%s. Selesaikan persetujuan pemasoknya dulu, atau pilih pemasok lain.', text)
        if level == 'approval':
            permits = self.env['pi.supplier.exception'].sudo().search([
                ('order_id', 'in', self._origin.ids), ('partner_id', '=', self.partner_id.commercial_partner_id.id), ('state', 'in', ('pending', 'approved'))])
            if 'approved' in permits.mapped('state'):
                return status, False, False
            if permits:
                return status, 'pending', _('%s. Izin untuk order ini masih menunggu keputusan.', text)
            return status, level, _('%s. Klik “Minta Izin Pemasok”, atau selesaikan persetujuan pemasoknya dulu.', text)
        # Selama belum ada satu pun pemasok yang disetujui, perusahaan ini belum memakai persetujuan pemasok.
        used = self.env['pi.supplier.profile'].sudo().search_count([('company_id', '=', self.company_id.id), ('state', '=', 'approved')], limit=1)
        return (status, 'warn', _('%s. Periksa legalitas dan rekeningnya sebelum memesan.', text)) if used else (status, False, False)

    def _supplier_guard(self, changed=False):
        """Tahan order yang pemasoknya tidak boleh dipakai. `changed`: pemasok diganti pada order yang sudah dikonfirmasi. Mengembalikan {order: keterangan} untuk yang hanya diperingatkan."""
        warned = {}
        for order in self:
            _status, hold, note = order._supplier_check()
            if hold == 'approval' and not changed:
                raise RedirectWarning(f'{order.name}: {note}', self.env.ref('clickerp_pi_sourcing.action_pi_supplier_exception_request').id,
                                      self.env._('Minta Izin Pemasok'), {'default_order_id': order.id})
            if hold in ('approval', 'block', 'pending') and changed:
                raise UserError(self.env._('%s sudah dikonfirmasi. Batalkan ordernya dulu, lalu buat order baru untuk pemasok ini.', order.name))
            if hold in ('block', 'pending'):
                raise UserError(f'{order.name}: {note}')
            if hold:
                warned[order] = note
        return warned

    # ------------------------------------------------------------------ penjaga
    def button_confirm(self):
        warned = self.filtered(lambda order: order.state in ('draft', 'sent'))._supplier_guard()
        result = super().button_confirm()
        for order, note in warned.items():
            order.message_post(body=self.env._('Dikonfirmasi dengan peringatan pemasok: %s', note))
        return result

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        if not self.env.su:
            orders.filtered(lambda order: order.state == 'purchase')._supplier_guard()
        return orders

    def write(self, vals):
        """Status yang diisi langsung (impor, persetujuan kedua) dan pemasok yang diganti sesudah dikonfirmasi ikut diperiksa."""
        checked, changed = self.browse(), False
        if not self.env.su:
            if vals.get('state') == 'purchase':
                checked = self.filtered(lambda order: order.state != 'purchase')
            elif vals.get('partner_id'):
                checked = self.filtered(lambda order: order.state == 'purchase' and order.partner_id.id != vals['partner_id'])
                changed = True
        result = super().write(vals)
        checked._supplier_guard(changed)
        return result

    def action_open_supplier_profile(self):
        self.ensure_one()
        _status, profile = self.env['pi.supplier.profile']._order_status(self.partner_id, self.company_id)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Profil Pemasok'), 'res_model': 'pi.supplier.profile', 'res_id': profile.id,
                'views': [[False, 'form']], 'context': {'default_partner_id': self.partner_id.commercial_partner_id.id, 'default_company_id': self.company_id.id}}


class SupplierException(models.Model):
    _name = 'pi.supplier.exception'
    _description = 'Izin Pemasok untuk Satu Order'
    _inherit = ['pi.sourcing.approvable']
    _order = 'id desc'

    order_id = fields.Many2one('purchase.order', 'Order Pembelian', required=True, readonly=True, index=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', 'Pemasok', required=True, readonly=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', required=True, readonly=True)
    currency_id = fields.Many2one(related='order_id.currency_id')
    amount_total = fields.Monetary(related='order_id.amount_total', string='Nilai Order')
    supplier_status = fields.Selection([('none', 'Belum Punya Profil'), *APPROVAL_STATES], 'Status Saat Diajukan', readonly=True)
    reason = fields.Char('Alasan', required=True, readonly=True)
    state = fields.Selection([('pending', 'Menunggu Keputusan'), ('approved', 'Diizinkan'), ('refused', 'Ditolak'), ('cancelled', 'Dibatalkan')],
                             'Status', default='pending', required=True, readonly=True)

    @api.depends('order_id', 'partner_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.order_id.sudo().name} · {rec.partner_id.sudo().name}'

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Izin diajukan lewat tombol “Minta Izin Pemasok” di order pembelian.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Izin pemasok hanya berubah lewat keputusan penyetujunya.'))
        return super().write(vals)

    def _approval_group(self):
        return SUPPLIER_APPROVER_GROUP

    def _approval_category(self):
        return 'clickerp_pi_sourcing.pi_category_supplier_exception'

    def _approval_pending_state(self):
        return 'pending'

    def _approval_cancellable_states(self):
        return ('pending', 'approved')   # izin yang sudah diberikan bisa ditarik kembali

    def _approval_allow_self(self):
        return True   # manajer tanpa atasan yang berhak memutuskan sendiri, sama seperti diskon dan harga khusus

    def _on_approved(self, request, actor):
        self._decided('approved', self.env._('Izin memesan ke %(p)s diberikan oleh %(u)s. Alasan pengajuan: %(r)s', p=self.partner_id.name, u=actor.name, r=self.reason), request, actor)

    def _on_refused(self, request, actor):
        self._decided('refused', self.env._('Izin memesan ke %(p)s ditolak oleh %(u)s.', p=self.partner_id.name, u=actor.name), request, actor)

    def _on_cancelled(self, request):
        internal(self).write({'state': 'cancelled'})

    def _decided(self, state, text, request, actor):
        internal(self).write({'state': state})
        self.order_id.message_post(body=text)
        self.env['pi.decision']._log('supplier_approval', self, state, text, reason=self.reason, approval=request, user=actor)

    def action_open_order(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'purchase.order', 'res_id': self.order_id.id, 'views': [[False, 'form']]}
