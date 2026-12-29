"""Termin yang tahapnya mengikuti kejadian di pesanan, bukan tanggal faktur.

Ditulis di baris termin pembayaran yang sudah ada, jadi pilihan termin di penawaran, kontak, dan pengajuan tidak bertambah."""
from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare

EVENTS = [('order', 'Pesanan dikonfirmasi'), ('ready', 'Barang siap'), ('ship', 'Sebelum dikirim'), ('delivered', 'Setelah terkirim'), ('handover', 'Setelah berita acara')]
HANDOVER_DAYS = 30      # serah terima belum bertanggal; dihitung paling lama supaya risikonya tidak dianggap nol


class PaymentTerm(models.Model):
    _inherit = 'account.payment.term'

    is_staged = fields.Boolean('Bertahap', compute='_compute_is_staged', store=True)

    @api.depends('line_ids.stage_event')
    def _compute_is_staged(self):
        for term in self:
            term.is_staged = any(term.line_ids.mapped('stage_event'))

    @api.constrains('line_ids')
    def _check_stages(self):
        for term in self.filtered('is_staged'):
            if term.early_discount or any(line.value != 'percent' or line.delay_type != 'days_after' or line.nb_days < 0 for line in term.line_ids):
                raise ValidationError(self.env._('Termin bertahap memakai persen dan jumlah hari biasa, tanpa potongan pelunasan awal.'))
            if any(line.value_amount <= 0 for line in term.line_ids):
                raise ValidationError(self.env._('Persen tiap tahap harus di atas 0.'))

    def _stage_upfront(self):
        """Bagian (0–1) yang diminta saat pesanan dikonfirmasi."""
        self.ensure_one()
        return min(sum(line.value_amount for line in self.line_ids if line._stage() == 'order' and not line.nb_days) / 100, 1.0)

    def _stage_strict(self):
        """Ada tahap “Sebelum dikirim”: pengirimannya selalu ditahan sampai lunas."""
        self.ensure_one()
        return 'ship' in self.line_ids.mapped('stage_event')

    def _stage_plan(self, down_payment=0.0):
        """[(kejadian, bagian 0–1, hari)]. DP pesanan yang lebih besar dari terminnya memotong tahap sesudahnya secara sebanding."""
        self.ensure_one()
        own = self._stage_upfront()
        upfront = max(own, min(down_payment, 1.0))
        plan = [('order', upfront, 0)] if upfront else []
        left = 1.0 - own
        if left > 0 and float_compare(upfront, 1.0, precision_digits=4) < 0:
            for line in sorted(self.line_ids, key=lambda l: [e[0] for e in EVENTS].index(l._stage())):
                if line._stage() != 'order' or line.nb_days:
                    plan.append((line._stage(), line.value_amount / 100 / left * (1.0 - upfront), line.nb_days))
        return plan

    def _compute_terms(self, date_ref, currency, company, tax_amount, tax_amount_currency, sign, untaxed_amount, untaxed_amount_currency, cash_rounding=None):
        """Faktur yang dibuat sendiri dengan termin bertahap ditagih utuh: tahapnya ada di pesanan, bukan di fakturnya."""
        terms = super()._compute_terms(date_ref, currency, company, tax_amount, tax_amount_currency, sign, untaxed_amount, untaxed_amount_currency, cash_rounding=cash_rounding)
        if self.is_staged and len(terms['line_ids']) > 1:
            terms['line_ids'] = [{'date': max(line['date'] for line in terms['line_ids']), 'company_amount': sum(line['company_amount'] for line in terms['line_ids']),
                                  'foreign_amount': sum(line['foreign_amount'] for line in terms['line_ids'])}]
        return terms


class PaymentTermLine(models.Model):
    _inherit = 'account.payment.term.line'

    stage_event = fields.Selection(EVENTS, 'Ditagih Saat', help='Kosong: dihitung dari tanggal faktur seperti biasa. “Barang siap” ditagih begitu semua barangnya siap. '
                                                                '“Sebelum dikirim” sama, dan pengirimannya selalu ditahan sampai lunas.')

    def _stage(self):
        """Baris tanpa kejadian di dalam termin bertahap: yang tanpa hari dibayar di awal, yang berhari-hari dihitung sejak barang terkirim."""
        self.ensure_one()
        return self.stage_event or ('delivered' if self.nb_days else 'order')


class PricingService(models.AbstractModel):
    _inherit = 'pi.pricing.service'

    @api.model
    def _top_days(self, term):
        """Dibayar sebelum barang berangkat berarti tanpa hari kredit; sesudahnya paling cepat satu hari."""
        if not term.is_staged:
            return super()._top_days(term)
        days = {'delivered': 1, 'handover': HANDOVER_DAYS}
        return max((max(line.nb_days, days.get(line._stage(), 0)) if line._stage() != 'handover' else line.nb_days + HANDOVER_DAYS for line in term.line_ids), default=0)
