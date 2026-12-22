"""Bidang Sourcing: Discovery, kutipan, perubahan harga pemasok, kinerja pemasok. Hanya untuk yang berhak melihat biaya."""
from datetime import timedelta

from odoo import models

from odoo.addons.clickerp_pi_dossier.models.product360 import cell

from .analytics import median, pct

QUOTED = ('verified', 'valid', 'expiring', 'expired', 'superseded')
DISCOVERY = 'pi.discovery.request'
OPEN = ('new', 'searching', 'candidates_found', 'verifying')


class Analytics(models.AbstractModel):
    _inherit = 'pi.analytics'

    def _m_src_open(self, ctx):
        return self._count_now(self.env._('Discovery Berjalan'), DISCOVERY, [('state', 'in', OPEN)])

    def _m_src_overdue(self, ctx):
        return self._count_now(self.env._('Discovery Lewat Tenggat'), DISCOVERY, self.env[DISCOVERY]._overdue_domain())

    def _resolved(self, ctx, previous=False):
        return self.env[DISCOVERY].search([('state', 'in', ('resolved', 'cannot_fulfill'))] + self._between(ctx, previous, 'resolved_at'))

    def _m_src_days(self, ctx):
        values = [median([(r.resolved_at - r.create_date).total_seconds() / 86400.0 for r in self._resolved(ctx, p)]) for p in (False, True)]
        return {'value': values[0], 'previous': values[1]}

    def _m_src_success(self, ctx):
        rates = []
        for previous in (False, True):
            done = self._resolved(ctx, previous)
            rates.append(pct(len(done.filtered(lambda r: r.state == 'resolved')), len(done)))
        return {'value': rates[0], 'previous': rates[1]}

    def _m_src_quotes(self, ctx):
        return self._count_pair(self.env._('Kutipan Pemasok'), 'pi.supplier.quotation', [], ctx, 'received_at')

    def _price_changes(self, ctx, previous=False):
        """[(baris, baris sebelumnya, perubahan %)]: pemasok, produk, mata uang, dan tingkat jumlah yang sama."""
        Line = self.env['pi.supplier.quotation.line']
        base = [('product_tmpl_id', '!=', False), ('unit_price', '>', 0), ('quotation_state', 'in', QUOTED)]
        lines = Line.search(base + self._between(ctx, previous, 'quotation_id.received_at'), order='id desc', limit=1000)
        if not lines:
            return []
        history = {}
        for line in Line.search(base + [('product_tmpl_id', 'in', lines.product_tmpl_id.ids), ('partner_id', 'in', lines.partner_id.ids)]):
            history.setdefault((line.product_tmpl_id, line.partner_id, line.currency_id, line.min_qty, line.company_id), Line)
            history[(line.product_tmpl_id, line.partner_id, line.currency_id, line.min_qty, line.company_id)] |= line
        out = []
        for line in lines:
            def order(rec):
                return (rec.quotation_id.received_at, rec.id)
            same = history[(line.product_tmpl_id, line.partner_id, line.currency_id, line.min_qty, line.company_id)]
            before = same.filtered(lambda r, l=line: r.quotation_id != l.quotation_id and order(r) < order(l)).sorted(order)[-1:]
            if before:
                out.append((line, before, (line.unit_price / before.unit_price - 1.0) * 100.0))
        return out

    def _m_src_price_change(self, ctx):
        now, old = self._price_changes(ctx), self._price_changes(ctx, True)
        return {'value': median([c[2] for c in now]), 'previous': median([c[2] for c in old]),
                'note': self.env._('Dari %s perbandingan kutipan.', len(now)) if now else self.env._('Perlu dua kutipan dari pemasok yang sama untuk produk yang sama.')}

    def _m_src_price_up(self, ctx):
        now = self._price_changes(ctx)
        if not now:
            return None
        up = self.env['pi.supplier.quotation.line'].union(*[c[0] for c in now if c[2] > 0.005])
        return {'value': len(up), 'previous': len([c for c in self._price_changes(ctx, True) if c[2] > 0.005]),
                'action': self._open_ids(self.env._('Harga Pemasok Naik'), up)}

    # ------------------------------------------------------------------ rincian
    def _supplier_rows(self):
        Profile = self.env['pi.supplier.profile']
        # urut menurut banyaknya penerimaan; hanya jumlah per mitra yang dibaca dengan sudo
        counts = {p.commercial_partner_id.id: n for p, n in self.env['stock.picking'].sudo()._read_group(
            [('picking_type_code', '=', 'incoming'), ('state', '=', 'done'), ('partner_id', '!=', False),
             ('date_done', '>=', self.env.cr.now() - timedelta(days=365)), ('company_id', 'in', self.env.companies.ids)],
            ['partner_id'], ['__count'])}
        return Profile.search([]).sorted(lambda r: (-counts.get(r.partner_id.commercial_partner_id.id, 0), r.id))[:15]

    def _perf(self, profile, value):
        """Nol pada kolom mutu/harga juga berarti "belum ada pembanding"; jangan ditampilkan seolah-olah buruk."""
        if not profile.perf_receipts:
            return self.env._('Belum ada data')
        return self._format(value, 'percent') if value else self.env._('0% atau belum ada pembanding')

    def _tables_sourcing(self, ctx):
        _ = self.env._
        changes = sorted(self._price_changes(ctx), key=lambda c: -abs(c[2]))[:15]
        rows = [[cell(l.product_tmpl_id.display_name, None, 'product.template', l.product_tmpl_id.id), l.partner_id.display_name,
                 self._amount(b.unit_price, b.currency_id), cell(self._amount(l.unit_price, l.currency_id), None, 'pi.supplier.quotation', l.quotation_id.id),
                 cell(self._signed(change) + '%', 'danger' if change > 0.005 else 'success' if change < -0.005 else 'secondary')] for l, b, change in changes]
        states = dict(self.env['pi.supplier.profile']._fields['state'].selection)
        suppliers = [[cell(p.display_name, None, 'pi.supplier.profile', p.id), states.get(p.state, ''), '%s' % p.perf_receipts,
                      self._format(p.perf_otd_pct, 'percent') if p.perf_receipts else _('Belum ada data'),
                      self._perf(p, p.perf_quality_pct), self._perf(p, p.perf_price_accuracy_pct)] for p in self._supplier_rows()]
        return [
            self._grid(_('Perubahan harga pemasok'), [_('Produk'), _('Pemasok'), _('Sebelumnya'), _('Sekarang'), _('Perubahan')], rows,
                        _('Belum ada produk dengan dua kutipan dari pemasok yang sama.'),
                        _('Dibandingkan dalam mata uang kutipan, sehingga perubahan kurs tidak ikut terhitung.')),
            self._grid(_('Kinerja pemasok (12 bulan)'), [_('Pemasok'), _('Status'), _('Penerimaan'), _('Tepat waktu'), _('Lulus mutu'), _('Harga sesuai kutipan')],
                        suppliers, _('Belum ada profil pemasok.'), _('Paling banyak 15 pemasok, diurutkan menurut jumlah penerimaan. Selalu 12 bulan, tidak mengikuti pilihan periode.'))]

    def _charts_sourcing(self, ctx):
        return [self._monthly(self.env._('Kutipan pemasok diterima per bulan'), self.env._('Kutipan Pemasok, tanggal diterima'), 'pi.supplier.quotation', [], 'received_at')]

    def _rec_sourcing(self, ctx):
        _ = self.env._
        out = []
        threshold = self.env['ir.config_parameter'].sudo().get_float('clickerp_pi_analytics.price_rise_pct', 10.0)
        for line, before, change in sorted(self._price_changes(ctx), key=lambda c: -c[2]):
            product = line.product_tmpl_id
            active = self.env['pi.offer.version'].search([('product_tmpl_id', '=', product.id), ('state', '=', 'active')], limit=1)
            if change < threshold or not active or (active.approved_at and active.approved_at > line.quotation_id.received_at):
                continue
            out.append(self._rec('warning', _('Tinjau harga jual %s', product.name),
                                 _('%(s)s menaikkan harga %(c)s, sedangkan harga jual yang berlaku disetujui sebelum kenaikan itu.', s=line.partner_id.name, c=self._format(change, 'percent')),
                                 _('Kutipan %(a)s dibanding %(b)s', a=line.quotation_id.name, b=before.quotation_id.name), self._open_ids(product.name, active)))
        overdue = self.env[DISCOVERY].search(self.env[DISCOVERY]._overdue_domain(), order='due_date', limit=200)
        if overdue:
            out.append(self._rec('danger', _('Selesaikan %s Discovery yang lewat tenggat', len(overdue)),
                                 _('Yang paling lama seharusnya selesai %s.', self._date(overdue[0].due_date)), _('Permintaan Discovery'),
                                 self._open_ids(_('Discovery Lewat Tenggat'), overdue)))
        return out[:6]
