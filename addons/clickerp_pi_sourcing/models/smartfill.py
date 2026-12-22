"""Zero-Friction untuk Kutipan Pemasok: Duplikat & Ubah, Terapkan Preset per pemasok, bawa syarat dari kutipan terakhir pemasok.
Tidak mengubah aturan bisnis: "Berlaku Sampai" tetap wajib saat draf (DK masa berlaku), verifikasi tetap menuntut baris, harga, produk."""
import json
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_smartfill.models.parsers import CONFIDENCES, SOURCES, hasil
from odoo.addons.clickerp_smartfill.models.service import smartfill_profile

from . import quotation_parser

MAX_ROWS = 200
TEXT_CELLS = ('description_supplier', 'supplier_sku')
NUMBER_CELLS = ('unit_price', 'min_qty', 'moq', 'lead_time_days', 'warranty_months')


@smartfill_profile('pi.quotation')
def _profile_quotation(env, text, ctx):
    today = fields.Date.context_today(env['res.users'])
    parsed = quotation_parser.parse(text, today)
    header, rows = parsed['header'], parsed['rows']
    out = {k: header[k] for k in ('supplier_reference', 'valid_until_date') if k in header}
    codes = {r['cells']['currency_code']['value'] for r in rows if 'currency_code' in r['cells']}
    if len(codes) == 1:
        currency = env['res.currency'].search([('name', '=', codes.pop())], limit=1)
        if currency:   # mata uang bawaan perusahaan boleh diganti; yang dipilih sendiri tidak
            out['currency_id'] = hasil(currency.id, 'rule', 'high', display=currency.name, replaceable=[env.company.currency_id.id])
    if 'incoterm_code' in header:
        term = env['account.incoterms'].search([('code', '=', header['incoterm_code']['value'])], limit=1)
        if term:
            out['incoterm_id'] = hasil(term.id, 'lookup', 'high', display=term.display_name)
    if 'payment_days' in header:
        term = env['account.payment.term.line'].search([('nb_days', '=', header['payment_days']['value'])], limit=1).payment_id
        if term:
            out['payment_term_id'] = hasil(term.id, 'lookup', 'medium', display=term.display_name)
    return {'fields': out, 'rows': rows[:MAX_ROWS]}


def line_keys(env, description, sku, product_id, min_qty):
    """Kunci baris untuk tempel/ekstraksi idempoten: produk, kode pemasok, atau uraian — per tingkat harga."""
    tier = round(float(min_qty or 1.0), 4)
    name = env['clickerp.smartfill.service'].clean_name(description).lower()
    return {(kind, value, tier) for kind, value in (('p', product_id), ('s', (sku or '').strip().lower()), ('d', name)) if value}


def quotation_keys(quotation):
    keys = set()
    for line in quotation.line_ids:
        keys |= line_keys(quotation.env, line.description_supplier, line.supplier_sku, line.product_tmpl_id.id, line.min_qty)
    return keys


def match_product(env, sku, description):
    Product = env['product.template']
    if sku:
        found = Product.search(['|', ('default_code', '=ilike', sku), ('pi_part_number', '=ilike', sku)], limit=2)
        if len(found) == 1:
            return found, 'high'
    if description:
        found = Product.search([('name', '=ilike', description)], limit=2)
        if len(found) == 1:
            return found, 'medium'
    return Product, None


class SupplierQuotationSmartFill(models.Model):
    _name = 'pi.supplier.quotation'
    _inherit = ['pi.supplier.quotation', 'clickerp.smartfill.mixin']

    _zf_ui_tier = {'partner_id': 'primary', 'valid_until_date': 'primary', 'supplier_reference': 'secondary', 'currency_id': 'secondary',
                   'incoterm_id': 'secondary', 'payment_term_id': 'secondary', 'valid_from_date': 'secondary', 'owner_id': 'advanced',
                   'received_at': 'advanced'}
    _zf_derived = {'valid_from_date': 'hari ini', 'received_at': 'sekarang', 'owner_id': 'pengguna saat ini', 'currency_id': 'kutipan terakhir pemasok',
                   'incoterm_id': 'kutipan terakhir pemasok', 'payment_term_id': 'kutipan terakhir pemasok'}
    _zf_preset_fields = ['currency_id', 'incoterm_id', 'payment_term_id']
    _zf_draft_required = ['partner_id', 'valid_until_date']

    def _zf_preset_scope(self):
        self.ensure_one()
        return {'partner_id': self.partner_id.id}

    @api.onchange('partner_id')
    def _onchange_partner_carry_over(self):
        """Bawa syarat dari kutipan terakhir pemasok yang sama (histori): hanya mengisi yang masih kosong, ditandai keyakinan sedang."""
        for rec in self:
            if not rec.partner_id:
                continue
            last = self.search([('partner_id', '=', rec.partner_id.id), ('company_id', '=', rec.company_id.id or self.env.company.id),
                                ('id', '!=', rec._origin.id)], order='received_at desc, id desc', limit=1)
            if not last:
                continue
            meta = rec._zf_meta() if rec._origin.id else {}
            for name in ('incoterm_id', 'payment_term_id'):
                if not rec[name] and last[name]:
                    rec[name] = last[name]
                    meta[name] = {'source': 'rule', 'confidence': 'medium'}
            if last.currency_id and rec.currency_id == self.env.company.currency_id and last.currency_id != rec.currency_id:
                rec.currency_id = last.currency_id
                meta['currency_id'] = {'source': 'rule', 'confidence': 'medium'}
            if meta:
                rec.zf_meta = json.dumps(meta)

    def action_duplicate_modify(self):
        """Duplikat & Ubah: kutipan BARU dari pemasok yang sama, baris dan syarat disalin, masa berlaku digeser ke hari ini
        (durasi sama). Bukan revisi: nomor kutipan pemasok dikosongkan dan tidak menggantikan kutipan lama."""
        self._require_purchasing()
        self.ensure_one()
        today = self.env.cr.now().date()
        span = (self.valid_until_date - self.valid_from_date) if self.valid_until_date and self.valid_from_date else timedelta(days=30)
        new = self.copy({'supplier_reference': False, 'revision_no': 1, 'received_at': self.env.cr.now(), 'state': 'received',
                         'valid_from_date': today, 'valid_until_date': today + span})
        new.with_context(zf_auto=True).zf_meta = json.dumps({
            'valid_from_date': {'source': 'rule', 'confidence': 'medium'}, 'valid_until_date': {'source': 'rule', 'confidence': 'low'}})
        new.message_post(body=self.env._('Disalin dari %s. Periksa masa berlaku dan SESUAIKAN HARGA di tiap baris sebelum verifikasi — '
                                         'harga di sini masih harga kutipan lama.', self.display_name))
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'view_mode': 'form'}

    def _smartfill_apply_pi_quotation(self, payload):
        self.ensure_one()
        if self.state != 'received':
            raise UserError(self.env._('Tempel kutipan hanya untuk kutipan berstatus Diterima. Gunakan "Buat Revisi" atau "Duplikat & Ubah".'))
        out = self.zf_apply_results(payload.get('fields') or {}, overwrite=payload.get('overwrite') or ())
        keys = quotation_keys(self)
        vals_list, low, other_currency, same = [], 0, [], []
        for row in (payload.get('rows') or [])[:MAX_ROWS]:
            cells = row.get('cells') or {}
            for cell in cells.values():   # jangan percaya klien: kontrak harus dipenuhi
                if not isinstance(cell, dict) or cell.get('source') not in SOURCES or cell.get('confidence') not in CONFIDENCES:
                    raise UserError(self.env._('Data isian cepat tidak valid. Bacalah ulang teksnya lalu klik "Terapkan" lagi.'))
            vals = {k: str(cells[k]['value'])[:200] for k in TEXT_CELLS if cells.get(k) and cells[k].get('value')}
            if 'description_supplier' not in vals and cells.get('name'):   # bentuk hasil AI cadangan
                vals['description_supplier'] = str(cells['name']['value'])[:200]
            for key in NUMBER_CELLS:
                value = (cells.get(key) or {}).get('value')
                if isinstance(value, (int, float)) and value >= 0:
                    vals[key] = int(value) if key in ('lead_time_days', 'warranty_months') else float(value)
            label = vals.get('description_supplier') or vals.get('supplier_sku')
            if not label or not vals.get('unit_price'):
                continue
            code = (cells.get('currency_code') or {}).get('value')
            if code and code != self.currency_id.name:
                other_currency.append(f'{label} ({code})')
                continue
            product, confidence = match_product(self.env, vals.get('supplier_sku'), vals.get('description_supplier'))
            own = line_keys(self.env, vals.get('description_supplier'), vals.get('supplier_sku'), product.id, vals.get('min_qty'))
            if own & keys:
                same.append(label)
                continue
            keys |= own
            meta = {k: {m: cells[k][m] for m in ('source', 'confidence')} for k in TEXT_CELLS + NUMBER_CELLS if k in vals and cells.get(k)}
            if product:
                vals['product_tmpl_id'] = product.id
                meta['product_tmpl_id'] = {'source': 'lookup', 'confidence': confidence}
            low += any(m['confidence'] == 'low' for m in meta.values())
            vals.update(quotation_id=self.id, zf_meta=json.dumps(meta),
                        ai_suggested=any(c['source'] == 'ai' for c in cells.values()))
            vals_list.append(vals)
        if other_currency and not vals_list:
            raise UserError(self.env._('Harga dalam teks memakai mata uang lain dari kutipan ini (%(c)s): %(rows)s. Ubah "Mata Uang" kutipan '
                                       '(atau centang "Timpa" di pratinjau), lalu klik "Terapkan".',
                                       c=self.currency_id.name, rows=', '.join(other_currency)))
        lines = self.env['pi.supplier.quotation.line'].create(vals_list)
        notes = []
        if other_currency:
            notes.append(self.env._('Dilewati karena mata uang berbeda: %s.', ', '.join(other_currency)))
        if same:
            notes.append(self.env._('Sudah ada di kutipan, tidak ditambahkan lagi: %s.', ', '.join(same)))
        if notes:
            self.message_post(body=' '.join(notes))
        self._zf_post_source(payload.get('source_text'))
        self._zf_attach_files(payload.get('attachments'))
        return {'applied': out['applied'], 'conflicts': out['conflicts'], 'created': len(lines), 'low': low}


class SupplierQuotationLineSmartFill(models.Model):
    _name = 'pi.supplier.quotation.line'
    _inherit = ['pi.supplier.quotation.line', 'clickerp.smartfill.mixin']

    _zf_ui_tier = {'product_tmpl_id': 'primary', 'unit_price': 'primary', 'description_supplier': 'secondary', 'supplier_sku': 'secondary',
                   'min_qty': 'secondary', 'moq': 'secondary', 'lead_time_days': 'secondary', 'warranty_months': 'secondary'}
    _zf_derived = {'product_tmpl_id': 'kode pemasok / part number pada teks tempelan'}
