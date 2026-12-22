"""Kait penegakan tahap awal (Fase 1A/1B): baris penawaran penjualan.

Mode `clickerp_pi.enforcement_mode`: observe (bawaan, hanya catat) → warn (catat + beri tahu) → enforce (tolak).
Kait berlaku untuk semua pengguna termasuk sudo; kirim/konfirmasi/snapshot/faktur/pricelist = Fase 1C."""
import json
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .util import internal, is_internal

_logger = logging.getLogger(__name__)

MODES = ('observe', 'warn', 'enforce')
RESULTS = [('eligible', 'Siap'), ('conditional', 'Bersyarat'), ('blocked', 'Diblokir'), ('no_offer', 'Belum Ada Penawaran'),
           ('error', 'Gagal Diperiksa')]


class EligibilityLog(models.Model):
    _name = 'pi.eligibility.log'
    _description = 'Log Kelayakan'
    _order = 'id desc'
    _rec_name = 'product_tmpl_id'

    product_tmpl_id = fields.Many2one('product.template', 'Produk', readonly=True, index=True, ondelete='cascade')
    offer_version_id = fields.Many2one('pi.offer.version', 'Versi Penawaran', readonly=True, ondelete='set null')
    context_label = fields.Char('Konteks', readonly=True)
    result = fields.Selection(RESULTS, 'Hasil', readonly=True)
    mode = fields.Char('Mode', readonly=True)
    would_block = fields.Boolean('Akan Diblokir', readonly=True, help='Pada mode "enforce" transaksi ini akan ditolak.')
    reason_codes = fields.Char('Kode Alasan', readonly=True)
    reasons_json = fields.Text('Rincian', readonly=True)
    price = fields.Float('Harga Dipakai', readonly=True)
    source_model = fields.Char(readonly=True, index=True)
    source_id = fields.Many2oneReference('Sumber', model_field='source_model', readonly=True)
    evaluated_at = fields.Datetime('Waktu', readonly=True)
    user_id = fields.Many2one('res.users', 'Pengguna', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Log kelayakan hanya dibuat oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Log kelayakan tidak dapat diubah.'))

    def unlink(self):
        if not is_internal(self.env):
            raise AccessError(self.env._('Log kelayakan disimpan permanen.'))
        return super().unlink()


class CommercialService(models.AbstractModel):
    _inherit = 'pi.commercial.service'

    @api.model
    def _enforcement_mode(self):
        mode = self.env['ir.config_parameter'].sudo().get_str('clickerp_pi.enforcement_mode')
        return mode if mode in MODES else 'observe'

    @api.model
    def _record_log(self, template, result, context_label, mode, source, price=None):
        codes = ','.join(r['code'] for r in result['reasons'])
        Log = self.env['pi.eligibility.log'].sudo()
        last = Log.search([('source_model', '=', source._name), ('source_id', '=', source.id)], limit=1)
        if last and (last.result, last.reason_codes or '', last.mode, last.product_tmpl_id) == (result['status'], codes, mode, template):
            return last
        return internal(Log).create({
            'product_tmpl_id': template.id, 'offer_version_id': result.get('offer_version_id'), 'context_label': context_label,
            'result': result['status'], 'mode': mode, 'would_block': result['status'] in ('blocked', 'no_offer'),
            'reason_codes': codes, 'reasons_json': json.dumps(result['reasons'], default=str), 'price': price or 0.0,
            'source_model': source._name, 'source_id': source.id, 'evaluated_at': self.env.cr.now(),
            'user_id': self.env.uid, 'company_id': self.env.company.id})


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    pi_clauses = fields.Text('Syarat Penawaran', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._pi_guard()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if {'product_id', 'product_template_id', 'price_unit', 'discount', 'product_uom_qty'} & set(vals):
            self._pi_guard()
        return res

    def _pi_context(self):
        if self.env.context.get('import_file'):
            return 'import'
        if self.env.user.share:
            return 'portal'
        return 'quotation'

    def _pi_evaluate(self, context_label):
        """Kelayakan satu baris pada harga bersihnya. Titik sambung modul harga (pengecualian yang disetujui)."""
        self.ensure_one()
        price = self.price_unit * (1 - (self.discount or 0.0) / 100)
        return self.env['pi.commercial.service'].sudo().with_company(self.company_id)._evaluate(
            self.product_id, context_label=context_label, price=price, qty=self.product_uom_qty or 1.0,
            currency=self.currency_id)[self.product_id.id]

    def _pi_guard(self):
        """Periksa setiap baris produk. Mode observe tidak pernah mengganggu transaksi."""
        Service = self.env['pi.commercial.service'].sudo()
        mode = Service._enforcement_mode()
        problems = []
        for line in self.sudo():
            if not line.product_id or line.display_type or line.is_downpayment:
                continue
            try:
                with self.env.cr.savepoint():
                    template = line.product_id.product_tmpl_id
                    price = line.price_unit * (1 - (line.discount or 0.0) / 100)
                    result = line._pi_evaluate(self._pi_context())
                    if result['status'] != 'eligible':
                        Service._record_log(template, result, self._pi_context(), mode, line, price=price)
                    if mode != 'observe':
                        clauses = '\n'.join(result['clauses']) or False
                        if line.pi_clauses != clauses:
                            super(SaleOrderLine, line).write({'pi_clauses': clauses})
                        if result['status'] != 'eligible':
                            problems.append((line, template, result))
            except Exception:
                _logger.exception('Pemeriksaan kelayakan baris penjualan %s gagal', line.id)
                if mode == 'enforce':  # gagal tertutup
                    raise UserError(self.env._('Kelayakan produk tidak dapat diperiksa sehingga baris ditolak. Hubungi Administrator.'))
        if not problems:
            return
        if mode == 'enforce':
            blocked = [(l, t, r) for l, t, r in problems if r['status'] in ('blocked', 'no_offer')]
            if blocked:
                raise UserError('\n\n'.join(self._pi_message(t, r) for _l, t, r in blocked))
        for line, template, result in problems:
            if line.order_id:
                line.order_id.message_post(body=self._pi_message(template, result), message_type='comment',
                                           subtype_xmlid='mail.mt_note')
        if self.env.user._is_internal():
            self.env.user._bus_send('simple_notification', {
                'title': self.env._('Peringatan kelayakan penawaran'), 'type': 'warning', 'sticky': True,
                'message': ' '.join(self._pi_message(t, r) for _l, t, r in problems[:3])})

    def _pi_message(self, template, result):
        details = ' '.join(f"{r['message']} ({r['code']})" for r in result['reasons'])
        verb = self.env._('tidak dapat ditawarkan') if result['status'] in ('blocked', 'no_offer') else self.env._('bersyarat')
        return self.env._('Produk %(p)s %(v)s: %(d)s Langkah: %(n)s', p=template.display_name, v=verb, d=details,
                          n=result['next_action'] or '-')
