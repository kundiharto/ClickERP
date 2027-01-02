"""Dokumen yang menunggu seseorang tampil sendiri di Pekerjaan Saya, dan hilang begitu dokumennya diproses.

Statusnya dibaca langsung dari dokumen lewat `_work_state()` milik Kinerja Kerja, jadi tidak ada daftar kedua yang harus dirawat."""
from datetime import date, datetime, timedelta

from odoo import fields, models
from odoo.addons.clickerp_insights.lib.registry import process_of

from odoo.addons.clickerp_project.models.my_work import LIMIT

STALE_DAYS = 90     # dokumen yang tidak disentuh selama ini dianggap ditinggalkan, bukan pekerjaan hari ini
# model: (kolom penanggung jawab, syarat kasar supaya pencariannya ringan, label, langkah bila prosesnya belum terdaftar)
DOCUMENTS = {
    'pi.inquiry': ('owner_id', [('state', 'in', ('new', 'analyzing', 'matched'))], 'Inquiry', ''),
    'pi.discovery.request': ('owner_id', [('state', 'not in', ('resolved', 'cannot_fulfill', 'cancelled'))], 'Pencarian produk', ''),
    'pi.supplier.quotation': ('owner_id', [('state', '=', 'received')], 'Penawaran pemasok', 'Putuskan: terima atau tolak'),
    'sale.order': ('user_id', [('state', '=', 'draft')], 'Penawaran', ''),
    'purchase.order': ('user_id', [('state', '=', 'draft')], 'Pembelian', ''),
    'account.move': ('create_uid', [('state', '=', 'draft'), ('move_type', '!=', 'entry')], 'Faktur', 'Periksa, lalu posting'),
    'clickerp.helpdesk.ticket': ('user_id', [('closed', '=', False)], 'Tiket', 'Balas, lalu selesaikan'),
    'pi.creative.request': ('assignee_id', [('state', 'not in', ('review', 'approved', 'delivered', 'cancelled'))], 'Materi', ''),
    'pi.content': ('owner_id', [('state', 'in', ('drafting', 'update_needed'))], 'Konten', ''),
    'pi.publication': ('website_id.owner_id', [('state', '=', 'scheduled')], 'Publikasi', ''),
}

# Sedang di tangan penyetuju
HELD = (('approval_status', 'pending'), ('exception_pending', True), ('discount_pending', True))


class MyWork(models.AbstractModel):
    _inherit = 'clickerp.my.work'

    def _documents(self, taken):
        since = fields.Datetime.now() - timedelta(days=STALE_DAYS)
        out = super()._documents(taken)
        for model, (owner, domain, label, step) in DOCUMENTS.items():
            if not self.env[model].has_access('read'):
                continue
            records = self.env[model].search([(owner, '=', self.env.uid), ('write_date', '>=', since), *domain, *self._document_domain(model)], order='write_date desc, id desc', limit=LIMIT)
            records = records.filtered(lambda r: (r._name, r.id) not in taken)
            waiting, due = self._measured(records)
            for record in records:
                state = record.sudo()._work_state()     # keadaan terkini; catatan Kinerja Kerja dihitung sesudah transaksi, jadi bisa tertinggal sesaat
                if not state or state['phase'] != 'active' or state.get('owner') != self.env.uid:
                    continue
                if (record.id in waiting or any(name in record._fields and record[name] == value for name, value in HELD)) and not self._half_asked(record):
                    continue
                out.append(self._item('document', f'{model}-{record.id}', self._document_title(record), self._as_day(state.get('deadline')) or due.get(record.id),
                                      sub=self._next_step(record, step), chip='', origin=label if model != 'account.move' or record.is_sale_document(include_receipts=True) else 'Tagihan', model=model, res_id=record.id))
        return out + self._overdue_leads(taken)

    def _document_domain(self, model):
        """Syarat tambahan dari modul lain, disaring sebelum jumlahnya dibatasi."""
        return []

    def _half_asked(self, record):
        """Harga dan syarat penawaran diputuskan terpisah. Yang satu menunggu, tetapi yang lain belum diajukan atau ditolak: masih pekerjaan salesnya."""
        return record._name == 'sale.order' and (record.exception_pending or record.discount_pending) and bool(self._still_asks(record))

    def _still_asks(self, record):
        if 'approval_status' in record._fields and record.approval_status == 'pending':
            return ''
        if record.control_note and not record.exception_pending:
            return 'Klik “Ajukan Persetujuan”, atau sesuaikan syaratnya'
        return 'Klik “Ajukan Diskon”, atau naikkan harganya' if record.quote_hold_note and not record.discount_pending else ''

    def _overdue_leads(self, taken):
        """Peluang yang lewat Perkiraan Penutupan hilang dari Prakiraan. Satu baris untuk semuanya, supaya daftarnya tidak penuh."""
        Lead = self.env['crm.lead']
        if not Lead.has_access('read'):
            return []
        domain = [('user_id', '=', self.env.uid), ('type', '=', 'opportunity'), ('won_status', '=', 'pending'), ('date_deadline', '<', fields.Date.context_today(self))]
        count, oldest = Lead._read_group(domain, [], ['__count', 'date_deadline:min'])[0]
        step = 'Perbarui Perkiraan Penutupan, atau tandai kalah'
        if count == 1:
            lead = Lead.search(domain)
            return [] if ('crm.lead', lead.id) in taken else [
                self._item('document', f'crm.lead-{lead.id}', self._document_title(lead), oldest, sub=step, origin='Peluang', model='crm.lead', res_id=lead.id)]
        return [self._item('document', 'crm.lead-overdue', f'{count} peluang lewat Perkiraan Penutupan', oldest, sub=step, origin='Peluang', model='crm.lead', res_id=False, action={
            'type': 'ir.actions.act_window', 'name': 'Lewat Perkiraan Penutupan', 'res_model': 'crm.lead', 'domain': domain,
            'views': [(self.env.ref('clickerp_pi_inquiry.view_crm_lead_overdue_list').id, 'list'), (False, 'form')]})] if count else []

    def _measured(self, records):
        """Dokumen yang sedang menunggu pihak lain, dan target selesainya bila sudah diukur."""
        waiting, due = set(), {}
        if records:
            for work in self.env['clickerp.sla.instance'].sudo().search([('res_model', '=', records._name), ('res_id', 'in', records.ids), ('is_open', '=', True)]):
                if work.phase != 'active':
                    waiting.add(work.res_id)
                elif work.due_at:
                    due[work.res_id] = self._local_day(work.due_at)
        return waiting, due

    def _as_day(self, value):
        return self._local_day(value) if isinstance(value, datetime) else value if isinstance(value, date) else None

    def _document_title(self, record):
        partner = record.partner_id.sudo().commercial_partner_id.name if 'partner_id' in record._fields and record.partner_id else ''
        name = record.display_name or ''
        return f'{name} · {partner}' if partner and partner not in name else name

    def _next_step(self, record, step):
        """Kalimat yang sama dengan halaman Rekomendasi, supaya petunjuknya tidak berbeda antarlayar."""
        if 'approval_needed' in record._fields and record.approval_needed and record.approval_status in ('none', 'refused'):
            return 'Klik “Minta Persetujuan”'
        if record._name == 'sale.order' and (record.control_note or record.discount_pending):      # termin, DP, atau minimum pesanan di luar standar
            return self._still_asks(record)
        if step:
            return step
        process = process_of(record._name)
        stage = process.stages.get(record.state) if process else None
        return stage.step if stage else ''
