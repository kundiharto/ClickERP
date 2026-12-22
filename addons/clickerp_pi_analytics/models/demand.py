"""Bidang Permintaan. Permintaan pelanggan dan inisiatif internal selalu dihitung terpisah (Data §4.10)."""
from odoo import models

from odoo.addons.clickerp_pi_dossier.models.product360 import cell
from odoo.addons.clickerp_pi_inquiry.models.matching import norm

from .analytics import pct

LINE = 'pi.inquiry.line'
CUSTOMER = [('origin', '=', 'customer')]
UNMET = [('match_status', 'in', ('unmatched', 'unfulfillable'))]


class Analytics(models.AbstractModel):
    _inherit = 'pi.analytics'

    def _between(self, ctx, previous=False, field='create_date'):
        return [(field, '>=', ctx.prev_start), (field, '<', ctx.start)] if previous else [(field, '>=', ctx.start), (field, '<=', ctx.now)]

    def _rate(self, ctx, model, base, hit):
        """Persentase `hit` dari `base`, untuk periode ini dan sebelumnya."""
        Model = self.env[model]
        values = []
        for previous in (False, True):
            domain = base + self._between(ctx, previous)
            total = Model.search_count(domain)
            values.append((pct(Model.search_count(domain + hit), total), total))
        (value, total), (old, _n) = values
        return {'value': value, 'previous': old, 'note': self.env._('Dari %s data pada periode ini.', total) if total else ''}

    # ------------------------------------------------------------------ metrik
    def _m_demand_requests(self, ctx):
        return self._count_pair(self.env._('Permintaan Pelanggan'), LINE, CUSTOMER, ctx)

    def _m_demand_internal(self, ctx):
        return self._count_pair(self.env._('Inisiatif Internal'), LINE, [('origin', '=', 'internal')], ctx)

    def _m_demand_unmet(self, ctx):
        return self._count_pair(self.env._('Permintaan Tak Terpenuhi'), LINE, CUSTOMER + UNMET, ctx)

    def _m_demand_match_rate(self, ctx):
        return self._rate(ctx, LINE, CUSTOMER, [('product_tmpl_id', '!=', False)])

    def _m_demand_quoted_rate(self, ctx):
        return self._rate(ctx, 'pi.inquiry', CUSTOMER, [('line_ids.quoted', '=', True)])

    def _m_demand_win_rate(self, ctx):
        return self._rate(ctx, 'pi.inquiry', CUSTOMER + [('state', 'in', ('won', 'lost'))], [('state', '=', 'won')])

    # ------------------------------------------------------------------ rincian
    def _unmet_groups(self, ctx):
        """Permintaan pelanggan tanpa barang, digabung menurut tulisan yang dinormalkan."""
        lines = self.env[LINE].search(CUSTOMER + UNMET + self._between(ctx), order='id desc', limit=2000)
        groups, company = {}, self.env.company
        for line in lines:
            key = norm(line.product_tmpl_id.name or line.name) or line.name
            g = groups.setdefault(key, {'name': ' '.join((line.product_tmpl_id.name or line.name).split()), 'lines': self.env[LINE], 'value': 0.0})
            g['lines'] |= line
            amount = line.budget or line.target_price * line.qty
            if amount:
                g['value'] += line.currency_id._convert(amount, company.currency_id, company, line.create_date.date())
        return sorted(groups.values(), key=lambda g: (-len(g['lines']), -g['value'], g['name']))

    def _customers(self, lines):
        inquiries = lines.inquiry_id
        return len(inquiries.partner_id) + len({norm(i.customer_name) for i in inquiries if not i.partner_id and i.customer_name})

    def _requested_products(self, ctx):
        """[(produk, jumlah permintaan)] pelanggan, terbanyak dulu."""
        rows = self.env[LINE]._read_group(CUSTOMER + [('product_tmpl_id', '!=', False)] + self._between(ctx), ['product_tmpl_id'], ['__count'])
        return sorted(((p, n) for p, n in rows), key=lambda r: (-r[1], r[0].id))

    def _tables_demand(self, ctx):
        _ = self.env._
        unmet = [[g['name'], '%s' % len(g['lines']), '%s' % self._customers(g['lines']), self._amount(g['value']) if g['value'] else _('Tidak disebut'),
                  cell(_('Sudah dicari'), 'info') if g['lines'].discovery_task_id else cell(_('Belum dicari'), 'warning')]
                 for g in self._unmet_groups(ctx)[:15]]
        labels = dict(self.env['product.template']._fields['pi_eligibility_status'].selection)
        badge = {'eligible': 'success', 'conditional': 'warning', 'blocked': 'danger', 'no_offer': 'secondary'}
        asked = [[cell(p.display_name, None, 'product.template', p.id), '%s' % n,
                  cell(labels.get(p.pi_eligibility_status) or _('Belum diperiksa'), badge.get(p.pi_eligibility_status, 'secondary'))]
                 for p, n in self._requested_products(ctx)[:15]]
        levels = {'high': (_('Tinggi'), 'success'), 'medium': (_('Sedang'), 'info'), 'low': (_('Rendah'), 'warning')}
        forecast = []
        for item in self.env['pi.demand.forecast'].top(limit=10):
            nxt = item['forecast']
            text, color = levels.get(item['confidence'], (_('Data belum cukup'), 'secondary'))
            forecast.append([cell(item['name'], None, 'product.template', item['product_id']), '%s' % item['months'],
                             self._format(item['average'], 'number'), self._format(nxt[0]['value'], 'number') if nxt else '',
                             self._format(sum(f['value'] for f in nxt), 'number') if nxt else '', cell(text, color)])
        return [
            self._grid(_('Diminta pelanggan tetapi belum ada'), [_('Yang diminta'), _('Kali diminta'), _('Pelanggan'), _('Nilai disebut'), _('Pencarian')], unmet,
                        _('Tidak ada permintaan yang tak terpenuhi pada periode ini.'),
                        _('Permintaan dengan tulisan sama digabung. Nilai = anggaran, atau target harga × jumlah.')),
            self._grid(_('Produk paling banyak diminta'), [_('Produk'), _('Kali diminta'), _('Kelayakan')], asked, _('Belum ada permintaan yang cocok dengan produk.')),
            self._grid(_('Prakiraan permintaan'), [_('Produk'), _('Bulan data'), _('Rata-rata/bulan'), _('Bulan ini'), _('3 bulan'), _('Keyakinan')], forecast,
                        _('Belum ada riwayat permintaan produk.'),
                        _('Jumlah unit yang diminta pelanggan lewat inquiry, bukan penjualan. Dihitung dari tren bulan-bulan lengkap; tidak memperhitungkan promosi atau proyek khusus.'))]

    def _charts_demand(self, ctx):
        return [self._monthly(self.env._('Permintaan pelanggan per bulan'), self.env._('Baris inquiry asal pelanggan'), LINE, CUSTOMER)]

    def _rec_demand(self, ctx):
        _ = self.env._
        out, least = [], self._min_requests()
        for g in self._unmet_groups(ctx):
            if len(g['lines']) < least or g['lines'].discovery_task_id:
                continue
            out.append(self._rec('warning', _('Minta Discovery untuk "%s"', g['name']),
                                 _('Diminta %(n)s kali oleh %(c)s pelanggan dalam %(d)s hari dan belum ada yang mencarinya.',
                                   n=len(g['lines']), c=self._customers(g['lines']), d=ctx.days),
                                 _('%s baris inquiry', len(g['lines'])), self._open_ids(g['name'], g['lines'])))
        for product, count in self._requested_products(ctx):
            if count >= least and product.pi_state == 'active' and product.pi_eligibility_status in ('blocked', 'no_offer'):
                lines = self.env[LINE].search(CUSTOMER + [('product_tmpl_id', '=', product.id)] + self._between(ctx))
                out.append(self._rec('danger', _('Bereskan penawaran %s', product.name),
                                     _('Diminta %(n)s kali dalam %(d)s hari, tetapi belum boleh ditawarkan.', n=count, d=ctx.days),
                                     _('%s baris inquiry dan status kelayakan produk', count), self._open_ids(product.name, lines)))
        return out[:6]
