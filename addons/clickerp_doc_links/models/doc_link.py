"""Nomor dokumen yang tersimpan sebagai teks menjadi tautan saat ditampilkan.

Teksnya sendiri tidak diubah. Setiap kata yang mengandung angka dicocokkan persis dengan nomor dokumen, lalu disaring dengan hak
pembacanya. Yang tidak cocok, atau tidak boleh dibuka, tetap teks biasa tanpa keterangan apa pun."""
import re

from odoo import api, models
from odoo.tools import SQL

# Dokumen yang bisa dituju, beserta kolom nomornya. Yang lebih dulu dipilih bila satu nomor dipakai dua jenis dokumen.
TARGETS = (
    ('sale.order', 'name'), ('purchase.order', 'name'), ('stock.picking', 'name'), ('mrp.production', 'name'),
    ('account.payment', 'name'), ('account.move', 'name'), ('repair.order', 'name'), ('purchase.requisition', 'name'),
    ('stock.landed.cost', 'name'), ('stock.scrap', 'name'), ('stock.picking.batch', 'name'), ('mrp.unbuild', 'name'),
    ('account.batch.payment', 'name'), ('clickerp.helpdesk.ticket', 'code'), ('pi.inquiry', 'name'), ('pi.discovery.request', 'name'),
    ('pi.supplier.quotation', 'name'), ('pi.cost.analysis', 'name'), ('pi.creative.request', 'name'), ('pi.catalog', 'name'),
    ('clickerp.eco', 'name'), ('clickerp.mps.run', 'name'), ('clickerp.quality.alert', 'name'), ('clickerp.quality.check', 'name'),
    ('clickerp.calibration.result', 'name'), ('clickerp.fund.case', 'name'), ('hcm.cash.advance', 'name'), ('hr.payslip', 'number'),
    ('clickerp.tax.withholding', 'name'),
)
# Kolom teks yang menyebut dokumen lain. Nomor milik pelanggan dan pemasok sengaja tidak ada di sini: nomornya bisa kebetulan sama.
LINKED = {
    'stock.picking': ('origin',), 'stock.move': ('origin', 'reference'), 'stock.move.line': ('origin', 'reference'), 'stock.scrap': ('origin',),
    'purchase.order': ('origin',), 'purchase.order.line': ('supply_for',), 'sale.order': ('origin',), 'mrp.production': ('origin',),
    'account.move': ('invoice_origin', 'ref'), 'account.move.line': ('ref',), 'account.payment': ('memo',), 'account.bank.statement.line': ('payment_ref',),
    'clickerp.approval.request': ('reference',), 'clickerp.supply.need': ('order_name',), 'clickerp.supply.release': ('order_name', 'purchase_name'),
    'clickerp.sale.exception': ('order_name',), 'clickerp.quotation.discount': ('order_name',), 'clickerp.quotation.version': ('order_name',),
    'clickerp.helpdesk.ticket': ('order_name',), 'clickerp.customer.unit': ('order_name', 'picking_name'), 'clickerp.calibration.result': ('order_name',),
    'hcm.commission.entry': ('invoice_ref',), 'hcm.payroll.finding': ('source',), 'pi.validity': ('source',), 'pi.landed.cost.sheet': ('source_ref',),
    'partner.merge.log.line': ('doc_name',), 'clickerp.barcode.scan.log': ('doc_name',), 'clickerp.wa.dispatch.log': ('res_name',), 'clickerp.insight.action.run': ('res_name',),
}
TOKEN = re.compile(r'[^\s,;|()\[\]{}"“”‘’]+')
EDGE = '.:!?\''
OPEN_PURCHASE = ('draft', 'sent', 'to approve')
LIMIT = 500


def tokens(text):
    """[(awal, akhir, kata)] untuk kata yang mungkin nomor dokumen."""
    out = []
    for found in TOKEN.finditer(text):
        word = found.group().strip(EDGE)
        if len(word) >= 4 and any(c.isdigit() for c in word) and not word.isdigit():
            start = found.start() + found.group().index(word)
            out.append((start, start + len(word), word))
    return out


class DocLink(models.AbstractModel):
    _name = 'clickerp.doc.link'
    _description = 'Penelusur Nomor Dokumen'

    @api.model
    def resolve(self, items):
        """[{text, model, id, field}] menjadi [{parts: [{text, model, id}], locked}]. Dipanggil layar, sekali untuk semua kolom yang tampil."""
        items = [item if isinstance(item, dict) else {} for item in items[:LIMIT]]
        records = self._readable(items)
        texts = [item.get('text') if isinstance(item.get('text'), str) else '' for item in items]
        found = self._find({word for text in texts for _a, _b, word in tokens(text)})
        out = []
        for item, text in zip(items, texts):
            record = records.get((item.get('model'), item.get('id')))
            own = (record._name, record.id) if record is not None else None
            parts, at = [], 0
            for start, end, word in tokens(text) if not self._is_outside(record, item.get('field')) else []:
                target = found.get(word)
                if target and target != own:
                    parts += [{'text': text[at:start]}] if start > at else []
                    parts.append({'text': word, 'model': target[0], 'id': target[1]})
                    at = end
            parts += [{'text': text[at:]}] if at < len(text) or not parts else []
            linked = any(part.get('id') for part in parts)
            out.append({'parts': parts, 'locked': bool(record is not None and text and self._is_locked(record, item.get('field'), linked))})
        return out

    @api.model
    def _readable(self, items):
        """{(model, id): rekaman} yang boleh dibaca dan kolomnya memang memuat nomor dokumen."""
        wanted = {}
        for item in items:
            model, id_ = item.get('model'), item.get('id')
            if model in LINKED and model in self.env and isinstance(id_, int) and item.get('field') in LINKED[model]:
                wanted.setdefault(model, set()).add(id_)
        return {(model, record.id): record for model, ids in wanted.items() for record in self._allowed(model, ids)}

    def _allowed(self, model, ids):
        records = self.env[model].browse(ids)
        return records.exists()._filtered_access('read') if records.has_access('read') else records.browse()

    @api.model
    def _find(self, words):
        """{nomor: (model, id)} yang boleh dibuka. Nomor yang dimiliki dua rekaman sejenis tidak ditebak."""
        if not words:
            return {}
        words, queries = list(words), []
        targets = [(model, name) for model, name in TARGETS if model in self.env and name in self.env[model]._fields]
        for rank, (model, name) in enumerate(targets):
            Model = self.env[model]
            Model.flush_model([name])
            queries.append(SQL('SELECT %s AS rank, id, %s AS word FROM %s WHERE %s = ANY(%s)', rank, SQL.identifier(name), SQL.identifier(Model._table), SQL.identifier(name), words))
        hits = {}
        for rank, id_, word in self.env.execute_query(SQL(' UNION ALL ').join(queries)):
            hits.setdefault(rank, {}).setdefault(word, set()).add(id_)
        out = {}
        for rank in sorted(hits):
            model = targets[rank][0]
            allowed = set(self._allowed(model, {id_ for ids in hits[rank].values() for id_ in ids}).ids)
            for word, ids in hits[rank].items():
                ids &= allowed
                if len(ids) == 1:
                    out.setdefault(word, (model, ids.pop()))
        return out

    @api.model
    def _is_outside(self, record, field):
        """Referensi pada faktur pelanggan dan tagihan pemasok adalah nomor milik mereka."""
        return record is not None and field == 'ref' and record._name in ('account.move', 'account.move.line') and record.move_type not in ('entry', 'out_refund')

    @api.model
    def _is_locked(self, record, field, linked):
        """Nomor yang ditulis sistem, atau yang dokumennya sudah jalan, tidak diketik ulang."""
        record = record.sudo()
        if field != 'origin':
            return False
        if record._name == 'stock.picking':
            return bool(record.return_id or record.backorder_id or any(
                move[name] for move in record.move_ids for name in ('sale_line_id', 'purchase_line_id', 'production_id', 'raw_material_production_id') if name in move._fields))
        if record._name == 'purchase.order':
            return record.state not in OPEN_PURCHASE
        if record._name == 'sale.order':
            return linked or record.state in ('sale', 'cancel')
        if record._name == 'mrp.production':
            return record.state != 'draft'
        return record._name == 'stock.scrap' and record.state == 'done'


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Pasang tautannya di semua formulir dan daftar, termasuk daftar di dalam formulir. Kolom yang sudah punya tampilan khusus dibiarkan."""
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type in ('form', 'list'):
            self._link_documents(arch)
        return arch, view

    def _link_documents(self, node):
        linked = LINKED.get(self._name, ())
        for child in node:
            if child.tag != 'field':
                self._link_documents(child)
                continue
            field = self._fields.get(child.get('name'))
            if field is None:
                continue
            if field.relational and len(child):
                for sub in child:
                    if sub.tag in ('form', 'list'):
                        self.env[field.comodel_name]._link_documents(sub)
            elif field.name in linked and field.type == 'char' and not child.get('widget'):
                child.set('widget', 'clickerp_doc_links')
