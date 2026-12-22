"""Bidang Komersial (Spec §15). Status dihitung dari waktu berakhir saat ini, bukan dari status yang menunggu cron."""
from datetime import timedelta

from odoo import models

from odoo.addons.clickerp_pi_dossier.models.product360 import cell

from .analytics import COST, median, pct

VALIDITY = 'pi.validity'
VERSION = 'pi.offer.version'
ACTIVE_PRODUCT = [('pi_state', '=', 'active'), ('sale_ok', '=', True)]
APPROVALS = ('clickerp_pi_core.pi_category_selling_price', 'clickerp_pi_sourcing.pi_category_cost')


class Analytics(models.AbstractModel):
    _inherit = 'pi.analytics'

    def _validity_domain(self, *kinds):
        """Masa berlaku terkini. Kutipan pemasok melekat pada dokumen kutipan (tanpa produk); salinannya pada versi penawaran
        tidak ikut supaya satu kutipan tidak terhitung dua kali."""
        product = ['&', ('kind', 'in', [k for k in kinds if k != 'supplier_quotation']), ('product_tmpl_id.pi_state', '=', 'active')]
        quotation = ['&', ('kind', '=', 'supplier_quotation'), ('target_model', '=', 'pi.supplier.quotation')]
        base = ['&', ('is_current', '=', True), ('revoked_at', '=', False)]
        return ['&', *base, *(['|', *product, *quotation] if 'supplier_quotation' in kinds else product)]

    def _m_com_price_expired(self, ctx):
        return self._count_now(self.env._('Harga Jual Kedaluwarsa'), VALIDITY, self._validity_domain('selling_price') + [('valid_until', '<=', ctx.now)])

    def _expiring(self, ctx, kind, days=30):
        return self._validity_domain(kind) + [('valid_until', '>', ctx.now), ('valid_until', '<=', ctx.now + timedelta(days=days))]

    def _m_com_price_expiring(self, ctx):
        return self._count_now(self.env._('Harga Jual Segera Berakhir'), VALIDITY, self._expiring(ctx, 'selling_price'))

    def _m_com_quote_expiring(self, ctx):
        return self._count_now(self.env._('Kutipan Mendekati Habis'), VALIDITY, self._expiring(ctx, 'supplier_quotation'))

    def _m_com_doc_expired(self, ctx):
        return self._count_now(self.env._('Dokumen Kedaluwarsa'), VALIDITY, self._validity_domain('document') + [('valid_until', '<=', ctx.now)])

    def _unchecked_note(self):
        """Kelayakan yang belum pernah diperiksa tidak boleh terbaca sebagai \"tidak ada masalah\"."""
        count = self.env['product.template'].search_count(ACTIVE_PRODUCT + [('pi_eligibility_status', '=', False)])
        return self.env._('%s produk aktif belum pernah diperiksa.', count) if count else ''

    def _m_com_blocked(self, ctx):
        return dict(note=self._unchecked_note(), **self._count_now(self.env._('Produk Diblokir'), 'product.template', ACTIVE_PRODUCT + [('pi_eligibility_status', '=', 'blocked')]))

    def _m_com_no_offer(self, ctx):
        return dict(note=self._unchecked_note(), **self._count_now(self.env._('Belum Ada Penawaran'), 'product.template', ACTIVE_PRODUCT + [('pi_eligibility_status', '=', 'no_offer')]))

    def _m_com_approval_pending(self, ctx):
        categories = [c.id for c in (self.env.ref(x, raise_if_not_found=False) for x in APPROVALS) if c]
        domain = [('category_id', 'in', categories), ('state', '=', 'pending'), ('company_id', 'in', self.env.companies.ids)]
        # hanya jumlah dan umur tertua yang dibaca dengan sudo; daftar yang dibuka tetap mengikuti hak pengguna
        Request = self.env['clickerp.approval.request'].sudo()
        count = Request.search_count(domain)
        oldest = Request.search(domain, order='create_date', limit=1)
        note = self.env._('Tertua %s hari. Daftar yang terbuka mengikuti hak akses Anda.', (ctx.now - oldest.create_date).days) if oldest else ''
        return {'value': count, 'note': note, 'action': self._open(self.env._('Persetujuan Menunggu'), 'clickerp.approval.request', domain)}

    def _m_com_violations(self, ctx):
        return self._count_pair(self.env._('Pelanggaran Kelayakan'), 'pi.eligibility.log', [('would_block', '=', True)], ctx, 'evaluated_at')

    def _m_com_spec_impact(self, ctx):
        return self._count_now(self.env._('Penawaran Terdampak'), 'pi.spec.impact', [('state', '=', 'open'), ('res_model', '=', 'sale.order')])

    def _m_com_dossier(self, ctx):
        Product = self.env['product.template']
        least = self.env['ir.config_parameter'].sudo().get_float('clickerp_pi_analytics.dossier_target', 80.0)
        total = Product.search_count(ACTIVE_PRODUCT)
        low = ACTIVE_PRODUCT + [('pi_dossier_score', '<', least)]
        return {'value': pct(total - Product.search_count(low), total), 'note': self.env._('Ambang %(m)s; %(n)s produk aktif.', m=self._format(least, 'percent'), n=total),
                'action': self._open(self.env._('Dossier di Bawah Ambang'), 'product.template', low)}

    def _priced_versions(self):
        """Versi berlaku yang sudah disetujui. Versi otomatis dari data lama menyalin harga produk apa adanya (sering masih Rp1)."""
        return self.env[VERSION].search([('state', '=', 'active'), ('approved_at', '!=', False), ('purchase_cost', '>', 0), ('selling_price', '>', 0)])

    def _unapproved_note(self):
        count = self.env[VERSION].search_count([('state', '=', 'active'), ('approved_at', '=', False)])
        return self.env._('%s versi otomatis dari data lama tidak dihitung karena harganya belum disetujui.', count) if count else ''

    def _m_com_margin(self, ctx):
        versions = self._priced_versions()
        return {'value': median(versions.mapped('margin_pct')), 'note': ' '.join(filter(None, [
            self.env._('Dari %s versi yang disetujui dan biayanya terisi.', len(versions)) if versions else '', self._unapproved_note()]))}

    def _previous_version(self, version):
        """Versi sebelumnya yang pernah disetujui pada penawaran yang sama dan biayanya terisi."""
        return self.env[VERSION].search([('offer_id', '=', version.offer_id.id), ('version_no', '<', version.version_no), ('approved_at', '!=', False),
                                         ('purchase_cost', '>', 0), ('selling_price', '>', 0)], order='version_no desc', limit=1)

    def _margin_drops(self, ctx):
        """[(versi, versi sebelumnya)] yang marginnya turun, paling dalam dulu."""
        pairs = [(v, self._previous_version(v)) for v in self._priced_versions() if v.approved_at and v.approved_at >= ctx.start]
        return sorted(((v, old) for v, old in pairs if old and v.margin_pct < old.margin_pct - 0.05), key=lambda p: p[0].margin_pct - p[1].margin_pct)

    def _m_com_margin_drop(self, ctx):
        drops = self.env[VERSION].union(*[v for v, _old in self._margin_drops(ctx)])
        return {'value': len(drops), 'action': self._open_ids(self.env._('Margin Turun'), drops)}

    # ------------------------------------------------------------------ rincian
    def _tables_commercial(self, ctx):
        _ = self.env._
        records = self.env[VALIDITY].search(self._validity_domain('selling_price', 'supplier_quotation', 'purchase_cost', 'document')
                                            + [('valid_until', '<=', ctx.now + timedelta(days=30))], order='valid_until', limit=30)
        kinds = dict(self.env[VALIDITY]._fields['kind'].selection)
        rows = []
        for r in records:
            left = (r.valid_until - ctx.now).total_seconds() / 86400.0
            about = cell(r.product_tmpl_id.display_name, None, 'product.template', r.product_tmpl_id.id) if r.product_tmpl_id else r.target_name or ''
            rows.append([about, cell(kinds.get(r.kind, r.kind), None, VALIDITY, r.id),
                         self._date(r.valid_until - timedelta(seconds=1)),
                         cell(_('Sudah berakhir'), 'danger') if left <= 0 else cell(_('%s hari lagi', int(left) + 1), 'warning' if left <= 7 else 'info')])
        tables = [self._grid(_('Berakhir atau akan berakhir dalam 30 hari'), [_('Produk atau dokumen'), _('Yang berakhir'), _('Berlaku sampai'), _('Sisa')], rows,
                              _('Tidak ada yang berakhir dalam 30 hari.'), _('Paling banyak 30 baris, yang paling mendesak di atas.'))]
        if self._has(COST):
            versions = self._priced_versions().sorted('margin_pct')[:15]
            rows = []
            for v in versions:
                old = self._previous_version(v)
                change = v.margin_pct - old.margin_pct if old else None
                rows.append([cell(v.product_tmpl_id.display_name, None, 'product.template', v.product_tmpl_id.id), cell(self._amount(v.selling_price, v.currency_id), None, VERSION, v.id),
                             cell(self._format(v.margin_pct, 'percent'), 'danger' if v.margin_pct <= 0 else None),
                             _('Versi pertama') if change is None else cell(_('%s poin', self._signed(change)), 'danger' if change < -0.05 else 'success' if change > 0.05 else 'secondary')])
            tables.append(self._grid(_('Margin paling tipis'), [_('Produk'), _('Harga jual'), _('Margin'), _('Dibanding versi sebelumnya')], rows,
                                      _('Belum ada versi berlaku yang disetujui dan biayanya terisi.'), self._unapproved_note()))
        return tables

    def _charts_commercial(self, ctx):
        _ = self.env._
        return [self._monthly(_('Pelanggaran kelayakan per bulan'), _('Log kelayakan'), 'pi.eligibility.log', [('would_block', '=', True)], 'evaluated_at'),
                self._monthly(_('Versi penawaran disetujui per bulan'), _('Versi Penawaran, tanggal disetujui'), VERSION, [('approved_at', '!=', False)], 'approved_at')]

    def _rec_commercial(self, ctx):
        _ = self.env._
        out = []
        for validity in self.env[VALIDITY].search(self._expiring(ctx, 'selling_price', 14), order='valid_until', limit=20):
            product = validity.product_tmpl_id
            lines = self.env['pi.inquiry.line'].search([('product_tmpl_id', '=', product.id), ('inquiry_id.state', 'not in', ('won', 'lost', 'cancelled'))]) \
                if self._can_area('demand') else self.env['pi.inquiry.line']
            if lines:
                out.append(self._rec('warning', _('Perbarui harga %s', product.name),
                                     _('Harga berakhir %(t)s, sedangkan %(n)s permintaan masih berjalan.', t=self._date(validity.valid_until - timedelta(seconds=1)), n=len(lines)),
                                     _('Masa berlaku harga jual dan inquiry terbuka'), self._open_ids(product.name, product)))
        if self._has(COST):
            for v, old in self._margin_drops(ctx)[:3]:
                out.append(self._rec('warning', _('Periksa margin %s', v.product_tmpl_id.name),
                                     _('Margin turun dari %(a)s menjadi %(b)s pada versi terbaru.', a=self._format(old.margin_pct, 'percent'), b=self._format(v.margin_pct, 'percent')),
                                     _('Versi Penawaran V%(a)s dan V%(b)s', a=old.version_no, b=v.version_no), self._open_ids(v.product_tmpl_id.name, v)))
        return out[:6]
