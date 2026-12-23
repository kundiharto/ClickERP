"""Perluasan mesin AI yang ada (percakapan, usulan, log) untuk permintaan dari aplikasi luar. Tidak ada mesin kedua."""
import re
import time
from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL

from odoo.addons.clickerp_ai.models.ai_tools import RECORD_GUARDS, SECRET_RE, can_see_cost

EXPIRE_DAYS = 7
LONG_TOKEN = re.compile(r'[A-Za-z0-9_\-.]{32,}')


def _employee_contacts(env):
    return env['hr.employee'].sudo().with_context(active_test=False)._search([('work_contact_id', '!=', False)]).subselect(SQL('work_contact_id'))


def _staff_guard(env, model):
    """Lewat pintu luar kontak karyawan, jurnal gaji, dan transaksi dengan karyawan tidak pernah terlihat, termasuk oleh orang keuangan:
    jurnal gaji memuat nama dan nilainya, dan pembayaran ke karyawan sama dengan gaji bersihnya."""
    if not env.context.get('clickerp_ai_external') or 'hr.employee' not in env:
        return []
    if model == 'res.partner':
        return [('id', 'not in', _employee_contacts(env))]
    if model not in ('account.move', 'account.move.line', 'account.payment'):
        return []
    domain = ['|', ('partner_id', '=', False), ('partner_id', 'not in', _employee_contacts(env))]
    if 'hr.payslip' in env and model != 'account.payment':
        moves = env['hr.payslip'].sudo().with_context(active_test=False)._search([('move_id', '!=', False)]).subselect(SQL('move_id'))
        path = 'id' if model == 'account.move' else 'move_id'
        origin = 'reversed_entry_id' if model == 'account.move' else 'move_id.reversed_entry_id'
        domain += [(path, 'not in', moves), '|', (origin, '=', False), (origin, 'not in', moves)]
    return domain


def _cost_guard(env, model):
    """Tanpa hak modal, aplikasi luar hanya melihat dokumen penjualan: tagihan pemasok dan jurnal persediaan memuat harga beli."""
    if not env.context.get('clickerp_ai_external') or can_see_cost(env):
        return []
    sales = ('out_invoice', 'out_refund', 'out_receipt')
    return {
        'account.move': [('move_type', 'in', sales)],
        'account.move.line': [('move_id.move_type', 'in', sales), ('display_type', '!=', 'cogs')],
        'account.payment': [('payment_type', '=', 'inbound')],
    }.get(model, [])


RECORD_GUARDS.extend([_staff_guard, _cost_guard])


def mask(value):
    """Samarkan nilai yang tampak seperti rahasia sebelum masuk log."""
    if isinstance(value, dict):
        return {k: '***' if isinstance(k, str) and SECRET_RE.search(k) else mask(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        if len(value) == 3 and isinstance(value[0], str) and SECRET_RE.search(value[0]):
            return [value[0], value[1], '***']
        return [mask(v) for v in value]
    return LONG_TOKEN.sub('***', value) if isinstance(value, str) else value


class AiConversation(models.Model):
    _inherit = 'clickerp.ai.conversation'

    connection_id = fields.Many2one('clickerp.mcp.connection', 'Aplikasi AI', readonly=True, index='btree_not_null', ondelete='cascade')


class AiLog(models.Model):
    _inherit = 'clickerp.ai.log'

    connection_id = fields.Many2one('clickerp.mcp.connection', 'Aplikasi AI', readonly=True, index='btree_not_null', ondelete='set null')
    ip = fields.Char('Alamat IP', readonly=True)
    duration_ms = fields.Integer('Lama (ms)', readonly=True)

    @api.model
    def _record_vals(self, conversation, kind, tool, args, result):
        info = self.env.context.get('clickerp_mcp_log')
        if not info:
            return super()._record_vals(conversation, kind, tool, args, result)
        vals = super()._record_vals(conversation, kind, tool, mask(args), result)
        vals.update(connection_id=info['connection_id'], ip=info.get('ip') or '', duration_ms=int((time.monotonic() - info['started']) * 1000))
        return vals


class AiAction(models.Model):
    _inherit = 'clickerp.ai.action'

    kind = fields.Selection(selection_add=[('quotation', 'Draf penawaran')], ondelete={'quotation': 'cascade'})
    connection_id = fields.Many2one(related='conversation_id.connection_id', string='Diusulkan oleh Aplikasi', store=True, index='btree_not_null')
    snapshot = fields.Json(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        actions = super().create(vals_list)
        for action in actions.filtered('connection_id'):
            action.snapshot = action._current_snapshot()
        return actions

    def _current_snapshot(self):
        """Waktu ubah terakhir rekaman sasaran, untuk mengetahui apakah datanya berubah sejak diusulkan."""
        self.ensure_one()
        if not self.res_ids or self.model not in self.env or self.kind not in ('write', 'method'):
            return {}
        return {str(r.id): str(r.write_date) for r in self.env[self.model].sudo().browse(self.res_ids).exists()}

    def _proposal_message(self):
        if not self.connection_id:
            return super()._proposal_message()
        return (f'Usulan #{self.id} dicatat dan MENUNGGU keputusan pengguna di ClickERP: {self._url()} . '
                'Belum terlaksana: jangan katakan sudah selesai. Berikan tautan itu kepada pengguna. Cek hasilnya nanti dengan status_usulan.')

    def _url(self):
        self.ensure_one()
        return f"{self.env['clickerp.mcp.connection']._base_url()}/odoo/action-clickerp_ai.action_ai_action/{self.id}"

    # ------------------------------------------------------------------ keputusan
    def _refusal(self):
        """Alasan usulan dari aplikasi luar tidak boleh dijalankan lagi; '' bila boleh."""
        self.ensure_one()
        if not self.connection_id:
            return ''
        if self.create_date < fields.Datetime.now() - timedelta(days=EXPIRE_DAYS):
            return f'Kedaluwarsa: usulan lebih lama dari {EXPIRE_DAYS} hari. Minta aplikasi AI mengusulkan ulang.'
        if (self.snapshot or {}) != self._current_snapshot():
            return 'Datanya sudah berubah sejak diusulkan, jadi usulan ini tidak dijalankan. Minta aplikasi AI membaca data terbaru lalu mengusulkan ulang.'
        return ''

    def action_approve(self):
        self._check_owner()
        refusal = self._refusal()
        if not refusal:
            return super().action_approve()
        self._finish('rejected', refusal)
        self.env['clickerp.ai.log']._record(self.conversation_id, 'action_rejected', self.kind, {'id': self.id}, refusal)
        return self.conversation_id.get_payload()

    @api.model
    def _expire_external(self):
        self.search([('connection_id', '!=', False), ('state', '=', 'pending'),
                     ('create_date', '<', fields.Datetime.now() - timedelta(days=EXPIRE_DAYS))])._finish('rejected', 'Kedaluwarsa: tidak diputuskan dalam 7 hari.')

    # ------------------------------------------------------------------ draf penawaran
    def _quotation_order_vals(self):
        values = self.values or {}
        return {'partner_id': values.get('partner_id'),
                'order_line': [(0, 0, {'product_id': line['product_id'], 'product_uom_qty': line['qty']}) for line in values.get('lines') or []]}

    def _detail_html(self):
        if self.kind != 'quotation':
            return super()._detail_html()
        if 'sale.order' not in self.env or not self.env['sale.order'].has_access('create'):
            return Markup('<p>Anda tidak punya izin membuat penawaran.</p>')
        values = self.values or {}
        partner = self.env['res.partner'].browse(values.get('partner_id')).exists()
        rows, total, currency = Markup(''), 0.0, None
        if self.state == 'pending':
            order = self.env['sale.order'].new(self._quotation_order_vals())
            total, currency = order.amount_total, order.currency_id
            for line in order.order_line:
                rows += Markup('<tr><td>%s</td><td class="text-end">%g</td><td class="text-end">%s</td><td class="text-end">%s</td></tr>') % (
                    line.product_id.display_name, line.product_uom_qty, currency.format(line.price_unit), currency.format(line.price_subtotal))
            head = Markup('<tr><th>Produk</th><th class="text-end">Jumlah</th><th class="text-end">Harga satuan</th><th class="text-end">Subtotal</th></tr>')
            foot = Markup('<p>Perkiraan total: <b>%s</b>. Harga dihitung ClickERP dari daftar harga, bukan oleh AI.</p>') % currency.format(total)
        else:
            for line in values.get('lines') or []:
                rows += Markup('<tr><td>%s</td><td class="text-end">%g</td></tr>') % (
                    self.env['product.product'].browse(line['product_id']).exists().display_name or '-', line['qty'])
            head, foot = Markup('<tr><th>Produk</th><th class="text-end">Jumlah</th></tr>'), Markup('')
        return Markup('<p><b>Membuat draf penawaran</b> untuk <b>%s</b>. Draf belum dikirim ke pelanggan.</p>'
                      '<table class="table table-sm w-auto"><thead>%s</thead><tbody>%s</tbody></table>%s') % (partner.display_name or '-', head, rows, foot)

    def _execute(self):
        if self.kind != 'quotation':
            return super()._execute()
        if 'sale.order' not in self.env:
            raise UserError('Aplikasi Penjualan belum terpasang.')
        order = self.env['sale.order'].create(self._quotation_order_vals())
        self.sudo().res_ids = [order.id]
        return f'Draf penawaran {order.name} dibuat. Periksa lalu kirim dari menu Penjualan.'

    def _ui(self):
        res = super()._ui()
        if self.kind == 'quotation':
            res['detail'] = ''
        return res
