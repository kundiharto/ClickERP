"""Bidang Konten: konten, publikasi, dan permintaan kreatif."""
from odoo import fields, models

from odoo.addons.clickerp_pi_dossier.models.product360 import cell

from .analytics import median, pct

CONTENT = 'pi.content'
PUBLICATION = 'pi.publication'
CREATIVE = 'pi.creative.request'


class Analytics(models.AbstractModel):
    _inherit = 'pi.analytics'

    def _m_cnt_published(self, ctx):
        return self._count_pair(self.env._('Publikasi Terbit'), PUBLICATION, [], ctx, 'published_at')

    def _m_cnt_update_needed(self, ctx):
        return self._count_now(self.env._('Konten Perlu Diperbarui'), CONTENT, [('state', '=', 'update_needed')])

    def _m_cnt_review(self, ctx):
        return self._count_now(self.env._('Konten Menunggu Tinjauan'), CONTENT, [('state', '=', 'review')])

    def _m_cnt_overdue(self, ctx):
        return self._count_now(self.env._('Publikasi Lewat Rencana'), PUBLICATION,
                               [('state', '=', 'scheduled'), ('planned_date', '<', fields.Date.context_today(self))])

    def _m_cnt_days(self, ctx):
        """Hari dari konten dibuat sampai terbit pertama kali."""
        values = []
        for previous in (False, True):
            contents = self.env[PUBLICATION].search(self._between(ctx, previous, 'published_at')).content_id
            days = []
            for content in contents:
                first = min(p.published_at for p in content.publication_ids if p.published_at)
                if (ctx.prev_start if previous else ctx.start) <= first <= (ctx.start if previous else ctx.now):
                    days.append((first - content.create_date).total_seconds() / 86400.0)
            values.append(median(days))
        return {'value': values[0], 'previous': values[1]}

    def _m_cre_open(self, ctx):
        return self._count_now(self.env._('Permintaan Kreatif Berjalan'), CREATIVE, [('state', 'not in', ('approved', 'delivered', 'cancelled'))])

    def _approved_creative(self, ctx, previous=False):
        return self.env[CREATIVE].search([('state', 'in', ('approved', 'delivered'))] + self._between(ctx, previous, 'approved_at'))

    def _m_cre_on_time(self, ctx):
        rates = []
        for previous in (False, True):
            due = self._approved_creative(ctx, previous).filtered('due_date')
            rates.append(pct(len(due.filtered(lambda r: fields.Datetime.context_timestamp(self, r.approved_at).date() <= r.due_date)), len(due)))
        return {'value': rates[0], 'previous': rates[1]}

    def _m_cre_revisions(self, ctx):
        values = []
        for previous in (False, True):
            done = self._approved_creative(ctx, previous)
            values.append(sum(done.mapped('revision_count')) / len(done) if done else None)
        return {'value': values[0], 'previous': values[1]}

    # ------------------------------------------------------------------ rincian
    def _tables_content(self, ctx):
        _ = self.env._
        stale = self.env[CONTENT].search([('state', '=', 'update_needed')], order='write_date', limit=15)
        types = dict(self.env[CONTENT]._fields['type'].selection)
        labels = dict(self.env[CONTENT]._fields['state']._description_selection(self.env))
        counts = {(t, s): n for t, s, n in self.env[CONTENT]._read_group([('state', '!=', 'archived')], ['type', 'state'], ['__count'])}
        shown = ('idea', 'planned', 'drafting', 'review', 'scheduled', 'published', 'update_needed')
        return [
            self._grid(_('Konten yang perlu diperbarui'), [_('Konten'), _('Jenis'), _('Penulis'), _('Alasan')],
                        [[cell(c.title, None, CONTENT, c.id), types.get(c.type, ''), c.owner_id.name or '', c.update_reason or ''] for c in stale],
                        _('Semua konten masih sesuai dengan sumbernya.')),
            self._grid(_('Konten menurut jenis dan tahap'), [_('Jenis')] + [labels[s] for s in shown],
                        [[label] + ['%s' % counts.get((code, s), 0) for s in shown] for code, label in types.items()] if counts else [], _('Belum ada konten.'))]

    def _charts_content(self, ctx):
        return [self._monthly(self.env._('Publikasi terbit per bulan'), self.env._('Publikasi, tanggal terbit'), PUBLICATION, [], 'published_at')]

    def _rec_content(self, ctx):
        _ = self.env._
        out = []
        stale = self.env[CONTENT].search([('state', '=', 'update_needed')])
        if stale:
            out.append(self._rec('warning', _('Perbarui %s konten yang sumbernya berubah', len(stale)),
                                 _('Spesifikasi, harga, atau aset yang dikutip sudah berganti, sehingga pembaca bisa mendapat informasi lama.'),
                                 _('Pemeriksaan sumber konten'), self._open_ids(_('Konten Perlu Diperbarui'), stale)))
        if self._can_area('demand'):
            for product, count in self._requested_products(ctx)[:30]:
                if count >= self._min_requests() and product.pi_state == 'active' and not self.env[CONTENT].search_count(
                        [('product_ids', 'in', product.id), ('state', '!=', 'archived')]):
                    out.append(self._rec('info', _('Buat konten untuk %s', product.name),
                                         _('Diminta %(n)s kali dalam %(d)s hari, tetapi belum punya konten sama sekali.', n=count, d=ctx.days),
                                         _('Baris inquiry pelanggan dan daftar konten'), self._open_ids(product.name, product)))
        return out[:6]
