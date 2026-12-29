"""Dokumen bisnis yang bisa menjadi asal permintaan layanan. Tombol, pemeriksaan, dan hitungannya berasal dari `clickerp.service.source.mixin` (clickerp_publish); Produk disambungkan di sana.

Yang ditulis di sini hanya apa yang dibawa. Harga, anggaran, target harga, modal, dan pemasok sengaja tidak ikut."""
from odoo import models

from odoo.addons.clickerp_change_log.models.rule import DEFAULTS
from odoo.addons.clickerp_insights.lib.registry import PROCESSES

MIXIN = 'clickerp.service.source.mixin'

DEFAULTS += [('clickerp.publish.service', 'enabled user_id days group_ids', '', False, True), ('clickerp.publish.readiness.rule', 'categ_id need_photo need_spec need_description need_datasheet', '', True, True)]

# Permintaan konten dan halaman website mengikuti hasilnya, jadi boleh melewati tahap yang tidak dimilikinya.
FOLLOWING = {'brief_ready': ('review', 'approved', 'delivered'), 'in_production': ('approved', 'delivered'), 'review': ('delivered',), 'approved': ('in_production', 'review')}
for name, extra in FOLLOWING.items():
    PROCESSES['creative'].stages[name].next += extra


class PiInquiry(models.Model):
    _name = 'pi.inquiry'
    _inherit = ['pi.inquiry', MIXIN]

    def _service_products(self):
        return self.line_ids.product_tmpl_id

    def _service_context(self):
        customer = self.partner_id.name or self.customer_name
        operators, lines = dict(self.env['pi.inquiry.requirement']._fields['operator']._description_selection(self.env)), []
        for line in self.line_ids:
            terms = '; '.join(' '.join(filter(None, [r.name, operators[r.operator], r.value, r.unit])) for r in line.requirement_ids)
            lines.append('- %s (x%g)%s' % (line.name, line.qty, f': {terms}' if terms else ''))
        return {'title': f'{self.name} · {customer}' if customer else self.name, 'audience': self.env._('Pelanggan: %s', customer) if customer else '', 'need': self.purpose_text,
                'references': [self.env._('Kebutuhan dari %s:', self.name), *lines] if lines else [], 'priority': self.priority, 'due_date': self.deadline}

    def _service_documents(self):
        return self._service_attachments()

    def _service_request_vals(self):
        """Relasi milik jembatan lama tetap terisi selama jembatannya masih dipakai."""
        return {'inquiry_ids': [(6, 0, self.ids)]} if 'inquiry_ids' in self.env['pi.creative.request']._fields else {}


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', MIXIN]

    def _service_products(self):
        return self.pi_inquiry_ids._filtered_access('read').line_ids.product_tmpl_id

    def _service_context(self):
        customer = self.partner_id.name or self.partner_name or self.contact_name
        return {'title': self.name, 'audience': self.env._('Pelanggan: %s', customer) if customer else ''}


class MarketProject(models.Model):
    _name = 'clickerp.market.project'
    _inherit = ['clickerp.market.project', MIXIN]

    def _service_products(self):
        return self.inquiry_ids._filtered_access('read').line_ids.product_tmpl_id

    def _service_context(self):
        """Yang dibawa tidak melebihi yang boleh dilihat sales lain: nomornya saja, namanya, atau seluruh isinya."""
        seen = self.env['clickerp.market.rule'].sudo().search([('company_id', '=', self.company_id.id)], limit=1).visibility or 'name'
        user = self.end_user_id.name or self.end_user_name
        return {'title': self.code if seen == 'closed' else f'{self.code} · {self.name}', 'audience': self.env._('Pengguna akhir: %s', user) if seen == 'open' and user else '',
                'references': [self.env._('Kebutuhan proyek: %s', self.need)] if seen == 'open' and self.need else []}


class CreativeRequest(models.Model):
    _inherit = 'pi.creative.request'

    def _work_state(self):
        """Begitu kontennya ditulis dan bertuan, yang diukur dan tampil di Pekerjaan Saya adalah kontennya. Tidak dihitung dua kali."""
        state = super()._work_state()
        if state and self.result_kind == 'content' and state['phase'] in ('active', 'approval') and self.state not in ('new', 'brief_ready') and self.sudo().content_ids.owner_id:
            state['phase'] = 'handoff'
        return state


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _next_step(self, record, step):
        if record._name == 'pi.creative.request' and record.result_kind != 'asset':
            return 'Buka kontennya, lalu mulai menulis' if record.result_kind == 'content' else 'Tayangkan halamannya, lalu catat alamatnya'
        return super()._next_step(record, step)
