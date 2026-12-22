"""Tab Pemasaran di Product 360°: aset kreatif, permintaan terbuka, dan katalog. Hanya membaca; tidak menyimpan salinan."""
from odoo import models

from odoo.addons.clickerp_pi_dossier.models.product360 import cell

STATE_BADGE = {'draft': 'secondary', 'in_review': 'info', 'approved': 'success', 'rejected': 'danger', 'retired': 'warning'}
CREATIVE = 'clickerp_pi_core.group_pi_creative'


class Product360(models.AbstractModel):
    _inherit = 'pi.product.360'

    def _marketing_creative_sections(self, template):
        Doc = self.env['clickerp.documents.document']
        domain = [('pi_product_ids', 'in', template.id)]
        creative = self.env.user.has_group(CREATIVE)
        if not creative:
            domain.append(('pi_creative_state', '=', 'approved'))     # Penjualan & lainnya hanya melihat yang disetujui
        assets = Doc.search(domain, order='pi_creative_state, id desc', limit=40) if Doc.has_access('read') else Doc
        labels = dict(Doc._fields['pi_creative_state'].selection)
        rows = []
        for a in assets:
            flags = []
            if a.pi_spec_stale:
                flags.append(cell(self.env._('Spesifikasi berubah'), 'warning'))
            if a.pi_priced_label:
                flags.append(cell(self.env._('Ber-harga: %s', a.pi_priced_label), 'info'))
            rows.append([cell(a.name, None, a._name, a.id), a.pi_asset_type_id.name or '', a.pi_version_label or '',
                         cell(labels.get(a.pi_creative_state, ''), STATE_BADGE.get(a.pi_creative_state)),
                         ' · '.join(f['text'] for f in flags), a.pi_usage_rights and dict(a._fields['pi_usage_rights'].selection)[a.pi_usage_rights] or ''])
        sections = [self._tbl(
            self.env._('Aset kreatif') if creative else self.env._('Aset kreatif (yang disetujui)'),
            [self.env._('Aset'), self.env._('Jenis'), self.env._('Versi'), self.env._('Status'), self.env._('Catatan'), self.env._('Hak guna')], rows,
            self.env._('Belum ada aset kreatif untuk produk ini. Tim Kreatif dapat membuat Permintaan Kreatif dari tombol di bawah.'),
            [self._window(self.env._('Pustaka Aset Produk'), template.action_pi_open_assets()),
             self._window(self.env._('Permintaan Kreatif'), template.action_pi_open_creative_requests())])]
        Req = self.env['pi.creative.request']
        if Req.has_access('read'):
            requests = Req.search([('product_ids', 'in', template.id), ('state', 'not in', ('delivered', 'cancelled'))], limit=20)
            rlabels = dict(Req._fields['state'].selection)
            sections.append(self._tbl(
                self.env._('Permintaan kreatif yang berjalan'), [self.env._('Permintaan'), self.env._('Jenis'), self.env._('Status'), self.env._('Tenggat'), self.env._('Penghalang')],
                [[cell(r.title, None, r._name, r.id), dict(r._fields['type'].selection)[r.type], cell(rlabels[r.state], 'warning' if r.blocker else 'info'),
                  self._day(r.due_date, template), (r.blocker or '').replace('\n', ' ')] for r in requests], self.env._('Tidak ada permintaan kreatif yang sedang berjalan.')))
        Cat = self.env['pi.catalog']
        if Cat.has_access('read'):
            lines = self.env['pi.catalog.line'].search([('product_tmpl_id', '=', template.id)], limit=20)
            clabels = dict(Cat._fields['state'].selection)
            sections.append(self._tbl(
                self.env._('Katalog & brosur'), [self.env._('Katalog'), self.env._('Status'), self.env._('Termuat'), self.env._('Berlaku sampai'), self.env._('Keterangan')],
                [[cell(l.catalog_id.display_name, None, 'pi.catalog', l.catalog_id.id), cell(clabels[l.catalog_id.state], 'success' if l.catalog_id.state == 'released' else 'secondary'),
                  self.env._('Ya') if l.included else self.env._('Dikecualikan'), l.catalog_id.valid_until_label or '', l.exclusion_reason or ''] for l in lines],
                self.env._('Produk ini belum masuk katalog atau brosur mana pun.')))
        return sections + self._content_sections(template)

    def _content_sections(self, template):
        """Titik sambung: modul Konten & Kehadiran Digital (Fase 6) menampilkan konten produk di sini."""
        return [{'title': self.env._('Konten edukasi & artikel'), 'type': 'note', 'level': 'info',
                 'text': self.env._('Konten edukasi, artikel, dan jadwal publikasi tersedia setelah modul Konten & Kehadiran Digital dipasang.')}]

    def _tab_commercial(self, template):
        sections = super()._tab_commercial(template)
        impacts = self.env['pi.spec.impact'].search([('product_tmpl_id', '=', template.id), ('res_model', 'in', ('clickerp.documents.document', 'pi.catalog'))],
                                                    order='id desc', limit=20)
        sections.append(self._tbl(
            self.env._('Aset & katalog terdampak perubahan spesifikasi'), [self.env._('Dokumen'), self.env._('Revisi'), self.env._('Status'), self.env._('Keterangan')],
            [[cell(i.target_name, None, i.res_model, i.res_id), '%s' % i.revision,
              cell(dict(i._fields['state'].selection)[i.state], 'warning' if i.state == 'open' else 'success'), i.note or ''] for i in impacts],
            self.env._('Tidak ada aset atau katalog yang terdampak.')))
        return sections
