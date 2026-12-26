"""Jalur cepat Inquiry: tempel teks WhatsApp/email atau baris Excel → baris kebutuhan + data peminta.

Profil `pi.inquiry` (pelanggan: data kontak + baris) dan `pi.inquiry.lines` (internal: hanya baris). Semuanya aturan tanpa AI;
pencocokan produk tetap oleh tombol "Cocokkan Produk" (tidak diubah). Modul ini tidak menulis apa pun ke model PI selain
baris kebutuhan yang dibuat pengguna lewat tombol "Terapkan" (AI tidak punya jalur tulis ke sini — lihat ai_guard di pi_core)."""
import json
import re

from odoo import models
from odoo.exceptions import UserError

from odoo.addons.clickerp_smartfill.models import parsers
from odoo.addons.clickerp_smartfill.models.parsers import CONFIDENCES, SOURCES
from odoo.addons.clickerp_smartfill.models.service import smartfill_profile

CLOSED = ('won', 'lost', 'cancelled')
MAX_ROWS = 200


def _lines(env, text):
    """Baris kebutuhan dari teks, tanpa baris yang jelas data kontak (email/telepon/perusahaan/salam)."""
    out = []
    svc = env['clickerp.smartfill.service']
    for row in parsers.parse_request_lines(text):
        raw = row['raw']
        if parsers.EMAIL_RE.search(raw) or parsers.PHONE_RE.search(raw):
            continue
        if re.match(r'^\s*(?:dari|from|subjek|subject|kepada|to|cc|tanggal|date)\s*:', raw, re.I):
            continue
        if parsers.COMPANY_RE.match(raw.strip()) and not re.search(r'\d', raw):
            continue
        cells = {k: row[k] for k in ('name', 'qty', 'uom_text', 'target_price') if row.get(k)}
        if cells.get('uom_text'):
            uom = svc.lookup_uom(cells['uom_text']['value'])
            if uom:
                cells['uom_id'] = uom
        out.append({'raw': raw, 'cells': cells})
    return out[:MAX_ROWS]


@smartfill_profile('pi.inquiry.lines')
def _profile_lines(env, text, ctx):
    return {'fields': {}, 'rows': _lines(env, text)}


@smartfill_profile('pi.inquiry')
def _profile_inquiry(env, text, ctx):
    fields_ = parsers.parse_contact(text)
    svc = env['clickerp.smartfill.service']
    found = svc.lookup_partner(name=(fields_.get('customer_name') or {}).get('value'), email=(fields_.get('email_from') or {}).get('value'),
                               phone=(fields_.get('phone') or {}).get('value'))
    if found:
        fields_['partner_id'] = found
        if found['confidence'] != 'low':
            fields_.pop('customer_name', None)   # pelanggan sudah ada: jangan usulkan nama baru (anti-duplikat)
        elif 'customer_name' in fields_:
            fields_['customer_name']['alternative'] = 'partner_id'   # baru dugaan: pengguna memilih salah satu
    return {'fields': fields_, 'rows': _lines(env, text)}


class PiInquirySmartFill(models.Model):
    _inherit = 'pi.inquiry'

    def _smartfill_apply_pi_inquiry(self, payload):
        self.ensure_one()
        if self.state in CLOSED:
            raise UserError(self.env._('Inquiry %(n)s sudah ditutup. Klik "Buka Kembali" dulu bila ingin menambah kebutuhan.', n=self.name))
        out = self.zf_apply_results(payload.get('fields') or {}, overwrite=payload.get('overwrite') or ())
        Line = self.env['pi.inquiry.line']
        vals_list, low = [], 0
        for row in (payload.get('rows') or [])[:MAX_ROWS]:
            cells = row.get('cells') or {}
            for cell in cells.values():   # jangan percaya klien: kontrak harus dipenuhi
                if not isinstance(cell, dict) or cell.get('source') not in SOURCES or cell.get('confidence') not in CONFIDENCES:
                    raise UserError(self.env._('Data isian cepat tidak valid. Bacalah ulang teksnya lalu klik "Terapkan" lagi.'))
            name = self.env['clickerp.smartfill.service'].clean_name(str((cells.get('name') or {}).get('value') or ''))[:300]
            if not name:
                continue
            try:
                qty = float((cells.get('qty') or {}).get('value') or 1.0)
            except (TypeError, ValueError):
                qty = 1.0
            vals = {'inquiry_id': self.id, 'name': name, 'qty': qty if qty > 0 else 1.0, 'notes': row.get('raw') and str(row['raw'])[:500]}
            uom = cells.get('uom_id')
            if uom and isinstance(uom.get('value'), int) and self.env['uom.uom'].browse(uom['value']).exists():
                vals['uom_id'] = uom['value']
            price = cells.get('target_price')
            if price and isinstance(price.get('value'), (int, float)):
                vals['target_price'] = float(price['value'])
            meta = {'name': {k: cells['name'][k] for k in ('source', 'confidence')},
                    'qty': {k: cells['qty'][k] for k in ('source', 'confidence')} if cells.get('qty') else
                    {'source': 'rule', 'confidence': 'low'}}
            if 'uom_id' in vals:
                meta['uom_id'] = {k: uom[k] for k in ('source', 'confidence')}
            if any(m['confidence'] == 'low' for m in meta.values()):
                low += 1
            vals['zf_meta'] = json.dumps(meta)
            vals_list.append(vals)
        lines = Line.create(vals_list) if vals_list else Line
        self._zf_post_source(payload.get('source_text'))
        self._zf_attach_files(payload.get('attachments'))
        return {'applied': out['applied'], 'conflicts': out['conflicts'], 'created': len(lines), 'low': low}

    _smartfill_apply_pi_inquiry_lines = _smartfill_apply_pi_inquiry
