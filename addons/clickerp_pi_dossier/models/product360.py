"""Product 360°: layanan agregasi BACA-SAJA. Tidak menyimpan data; setiap bagian membaca dari modul pemiliknya.

Bentuk jawaban generik supaya satu komponen tampilan dapat merendernya:
  bagian  = {'title', 'type': kv|table|timeline|note|alerts, ...}
  sel     = teks, atau {'text', 'badge': success|warning|danger|info|secondary, 'open': {'model', 'id'}}
Bagian biaya/margin hanya dibangun untuk pemegang grup biaya; peran lain tidak pernah menerimanya."""
from datetime import datetime, timedelta

from odoo import api, models
from odoo.exceptions import AccessError
from odoo.tools import format_date
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_error

COST = 'clickerp_pi_core.group_pi_cost'
BASE = 'clickerp_pi_core.group_pi_user'
TABS = [('summary', 'Ringkasan'), ('technical', 'Teknis'), ('sourcing', 'Pemasok & Biaya'), ('commercial', 'Komersial'),
        ('marketing', 'Pemasaran'), ('digital', 'Digital'), ('operational', 'Operasional'), ('timeline', 'Linimasa')]
ELIGIBILITY_BADGE = {'eligible': 'success', 'conditional': 'warning', 'blocked': 'danger', 'no_offer': 'secondary'}
VALIDITY_BADGE = {'valid': 'success', 'expiring': 'warning', 'expired': 'danger', 'revoked': 'danger', 'scheduled': 'info',
                  'missing': 'secondary', 'none': 'secondary', 'renewed': 'secondary'}
VALIDITY_LABEL = {'valid': 'Berlaku', 'expiring': 'Segera berakhir', 'expired': 'Berakhir', 'revoked': 'Dicabut', 'scheduled': 'Belum mulai',
                  'missing': 'Belum dicatat', 'none': 'Tanpa masa berlaku', 'renewed': 'Digantikan'}
SEVERITY_BADGE = {'block': 'danger', 'warn': 'warning'}


def cell(text, badge=None, model=None, res_id=None):
    out = {'text': '' if text in (None, False) else str(text)}
    if badge:
        out['badge'] = badge
    if model and res_id:
        out['open'] = {'model': model, 'id': res_id}
    return out


class Product360(models.AbstractModel):
    _name = 'pi.product.360'
    _description = 'Product 360° (layanan agregasi baca-saja)'

    # ------------------------------------------------------------------ pintu masuk
    def _template(self, template_id):
        if not (self.env.user.has_group(BASE) or self.env.su):
            raise guide_error(self.env, self.env._('Product 360° untuk pengguna Product Intelligence. Perannya diatur di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.'),
                              'base.action_res_users', self.env._('Buka Pengguna & Peran'), kind=AccessError)
        template = self.env['product.template'].browse(int(template_id)).exists()
        if not template:
            raise AccessError(self.env._('Produk tidak ditemukan atau sudah dihapus.'))
        template.check_access('read')
        return template

    def _visible_tabs(self):
        has_cost = self.env.user.has_group(COST)
        return [{'id': tab, 'label': self.env._(label)} for tab, label in TABS if tab != 'sourcing' or has_cost]

    @api.model
    def get_header(self, template_id):
        template = self._template(template_id)
        now = self.env.cr.now()
        result = self.env['pi.commercial.service'].check_offer_eligibility(template, context='manual')[template.id]
        dossier = self.env['pi.dossier.service'].compute(template)[template.id]
        status_label = dict(template._fields['pi_eligibility_status'].selection)
        until = result.get('customer_quotation_max_valid_until')
        return {
            'id': template.id, 'name': template.name, 'code': template.default_code or '', 'brand': template.pi_brand or '',
            'model': template.pi_model or '', 'part_number': template.pi_part_number or '',
            'category': template.categ_id.display_name or '', 'manufacturer': template.pi_manufacturer_id.name or '',
            'owner': template.pi_owner_id.name or '',
            'state': template.pi_state, 'state_label': dict(template._fields['pi_state'].selection)[template.pi_state],
            'eligibility': result['status'], 'eligibility_label': status_label.get(result['status'], ''),
            'eligibility_badge': ELIGIBILITY_BADGE.get(result['status'], 'secondary'),
            'eligible_until': self._local(until, template) if until else '',
            'score': dossier['score'], 'score_display': self._number(dossier['score']), 'spec_revision': template.pi_spec_revision, 'blocked': template.pi_blocked,
            'block_reason': template.pi_block_reason or '', 'tabs': self._visible_tabs(),
            'suggestions': self._suggestions(template, result, dossier, now),
            'actions': self._actions(template),
        }

    @api.model
    def get_tab(self, template_id, tab):
        template = self._template(template_id)
        if tab == 'sourcing' and not self.env.user.has_group(COST):
            raise AccessError(self.env._('Bagian Pemasok & Biaya memuat harga beli dan hanya untuk peran yang berhak melihatnya.'))
        builder = getattr(self, '_tab_%s' % tab, None)
        if tab not in dict(TABS) or not builder:
            raise AccessError(self.env._('Tab tidak dikenal.'))
        return {'tab': tab, 'sections': builder(template)}

    # ------------------------------------------------------------------ pembantu
    def _local(self, value, template):
        from odoo.addons.clickerp_pi_core.models.util import pi_timezone, utc_to_local
        local = utc_to_local(value - timedelta(seconds=1), pi_timezone(self.env, template.company_id or self.env.company))
        return '%s 23:59 %s' % (format_date(self.env, local.date()), local.tzname())

    def _day(self, value, template=None):
        """Tanggal menurut format bahasa pengguna; datetime UTC diubah ke tanggal lokal dulu."""
        if not value:
            return ''
        if isinstance(value, datetime):
            from odoo.addons.clickerp_pi_core.models.util import pi_timezone, utc_to_local
            value = utc_to_local(value, pi_timezone(self.env, template and template.company_id or self.env.company)).date()
        return format_date(self.env, value)

    def _number(self, value):
        """Angka menurut format bahasa pengguna, tanpa nol di belakang koma yang tidak perlu (maksimal 3 desimal)."""
        digits = next(d for d in range(4) if d == 3 or round(value, d) == round(value, 3))
        return formatLang(self.env, value, digits=digits)

    def _price(self, value, currency):
        """Memakai kode mata uang, bukan simbol: "$" bisa berarti USD atau SGD."""
        return '%s %s' % (formatLang(self.env, value, digits=currency.decimal_places), currency.name)

    def _actions(self, template):
        out = [{'label': self.env._('Buka Produk'), 'action': {'type': 'ir.actions.act_window', 'res_model': 'product.template',
                                                              'res_id': template.id, 'view_mode': 'form', 'views': [(False, 'form')]}}]
        return out

    def _suggestions(self, template, result, dossier, now):
        out = []
        for reason in result['reasons'][:3]:
            out.append({'level': 'warning' if reason['severity'] == 'warn' else 'danger',
                        'text': '%s — %s' % (reason['message'], reason.get('next_action') or '')})
        for part in dossier['causes'][:3]:
            out.append({'level': 'info', 'text': '%s: %s' % (part['label'], '; '.join(part['missing']))})
        impacts = self.env['pi.spec.impact'].search_count([('product_tmpl_id', '=', template.id), ('state', '=', 'open'), ('res_model', '=', 'sale.order')])
        if impacts:
            out.append({'level': 'warning', 'text': self.env._('Spesifikasi berubah: %s penawaran terbuka perlu diperiksa (tab Komersial).', impacts)})
        return out

    def _kv(self, title, rows):
        return {'title': title, 'type': 'kv', 'rows': [{'label': l, 'value': v if isinstance(v, dict) else cell(v)} for l, v in rows if v not in (None, False, '')]}

    def _tbl(self, title, columns, rows, empty, actions=None):
        return {'title': title, 'type': 'table', 'columns': columns, 'rows': rows, 'empty': empty, 'actions': actions or []}

    def _empty(self, text, hint, model):
        """Teks tabel kosong; petunjuk mengisinya hanya bagi yang berhak menambah datanya."""
        return '%s %s' % (text, hint) if self.env[model].has_access('create') else text

    def _window(self, label, action):
        return {'label': label, 'action': action}

    # ------------------------------------------------------------------ tab: Ringkasan
    def _tab_summary(self, template):
        now = self.env.cr.now()
        dossier = self.env['pi.dossier.service'].compute(template)[template.id]
        result = self.env['pi.commercial.service'].check_offer_eligibility(template, context='manual')[template.id]
        sections = [self._kv(self.env._('Identitas'), [
            (self.env._('Kode / SKU'), template.default_code), (self.env._('Merek'), template.pi_brand),
            (self.env._('Model'), template.pi_model), (self.env._('Nomor part'), template.pi_part_number),
            (self.env._('Produsen'), template.pi_manufacturer_id.name), (self.env._('Kategori'), template.categ_id.display_name),
            (self.env._('Penanggung jawab'), template.pi_owner_id.name), (self.env._('Revisi spesifikasi'), template.pi_spec_revision)])]
        reasons = [[cell(r['code'], SEVERITY_BADGE.get(r['severity'])), r['message'], r.get('next_action') or ''] for r in result['reasons']]
        sections.append(self._tbl(self.env._('Kelayakan penawaran: alasan'), [self.env._('Kode'), self.env._('Alasan'), self.env._('Langkah')], reasons,
                                    self.env._('Tidak ada hambatan: semua persyaratan terpenuhi.')))
        rows = [[p['label'], self._number(p['weight']), self._number(p['earned']), '; '.join(p['missing']) or cell('Lengkap', 'success')] for p in dossier['parts']]
        sections.append(self._tbl(self.env._('Kelengkapan dossier: %s dari 100', self._number(dossier['score'])),
                                    [self.env._('Bagian'), self.env._('Bobot'), self.env._('Nilai'), self.env._('Yang kurang')], rows, ''))
        return sections

    # ------------------------------------------------------------------ tab: Teknis
    def _tab_technical(self, template):
        now = self.env.cr.now()
        sections = []
        specs = template.pi_spec_ids.sorted(lambda s: (s.group or '', s.sequence, s.id))
        groups = dict(self.env['pi.spec.attribute']._fields['group'].selection)
        rows = [[s.attribute_id.name, cell(s.display_value, None, 'pi.product.spec', s.id), s.accuracy or '', s.resolution or '', s.operating_condition or '',
                 dict(s._fields['source'].selection).get(s.source, ''), cell(self.env._('Terverifikasi'), 'success') if s.verified else cell(self.env._('Belum'), 'secondary'),
                 groups.get(s.group, '')] for s in specs]
        core = self.env['pi.spec.attribute']._applicable(template).filtered('required') - specs.filtered('filled').attribute_id
        if core:
            rows += [[cell(a.name), cell(self.env._('Belum diisi'), 'danger'), '', '', '', '', cell(self.env._('Inti'), 'warning'), groups.get(a.group, '')] for a in core]
        sections.append(self._tbl(self.env._('Spesifikasi'), [self.env._('Atribut'), self.env._('Nilai'), self.env._('Akurasi'), self.env._('Resolusi'),
                                                                  self.env._('Kondisi operasi'), self.env._('Sumber'), self.env._('Verifikasi'), self.env._('Kelompok')],
                                    rows, self._empty(self.env._('Belum ada spesifikasi.'), self.env._('Klik "Kelola Spesifikasi" untuk menambah.'), 'pi.product.spec'),
                                    [self._window(self.env._('Kelola Spesifikasi'), template.action_pi_open_specs())]))
        relations = []
        labels = dict(self.env['pi.product.relation']._fields['type'].selection)
        inverse = {'accessory': self.env._('Aksesori dari'), 'spare_part': self.env._('Suku cadang dari'), 'consumable': self.env._('Konsumabel dari')}
        for rel in template.pi_relation_ids:
            relations.append([labels[rel.type], cell(rel.to_tmpl_id.name, None, 'product.template', rel.to_tmpl_id.id), rel.notes or ''])
        for rel in template.pi_inverse_relation_ids:
            relations.append([inverse.get(rel.type, labels[rel.type]), cell(rel.from_tmpl_id.name, None, 'product.template', rel.from_tmpl_id.id), rel.notes or ''])
        sections.append(self._tbl(self.env._('Relasi produk'), [self.env._('Jenis'), self.env._('Produk'), self.env._('Catatan')], relations,
                                    self.env._('Belum ada relasi aksesori/suku cadang/alternatif.'),
                                    [self._window(self.env._('Kelola Relasi'), template.action_pi_open_relations())]))
        doc_rows, missing = self.env['pi.dossier.service'].document_rows(template, now)
        rows = [[r['type'].name or self.env._('(tanpa jenis)'), cell(r['document'].name, None, 'clickerp.documents.document', r['document'].id),
                 cell(self.env._(VALIDITY_LABEL[r['status']]), VALIDITY_BADGE[r['status']]), self._local(r['valid_until'], template) if r['valid_until'] else ''] for r in doc_rows]
        rows += [[t.name, cell(self.env._('Belum ada'), 'danger'), cell(self.env._('Wajib'), 'danger'), ''] for t in missing]
        sections.append(self._tbl(self.env._('Dokumen produk'), [self.env._('Jenis'), self.env._('Dokumen'), self.env._('Masa berlaku'), self.env._('Sampai')], rows,
                                    self._empty(self.env._('Belum ada dokumen produk.'), self.env._('Unggah datasheet/sertifikat lewat tombol "Kelola Dokumen".'), 'clickerp.documents.document'),
                                    [self._window(self.env._('Kelola Dokumen'), template.action_pi_open_documents())]))
        verification = self.env['pi.verification'].search([('product_tmpl_id', '=', template.id), ('kind', '=', 'technical')], order='id desc', limit=1)
        if verification:
            sections.append(self._kv(self.env._('Verifikasi teknis terakhir'), [
                (self.env._('Hasil'), cell(dict(verification._fields['result'].selection)[verification.result],
                                           {'passed': 'success', 'passed_with_conditions': 'warning', 'failed': 'danger'}.get(verification.result, 'secondary'),
                                           'pi.verification', verification.id)),
                (self.env._('Oleh'), verification.verifier_id.name)]))
        return sections

    # ------------------------------------------------------------------ tab: Pemasok & Biaya (hanya grup biaya)
    def _tab_sourcing(self, template):
        sections = []
        Line = self.env.get('pi.supplier.quotation.line')
        if Line is None or not Line.has_access('read'):
            sections.append({'title': self.env._('Kutipan pemasok'), 'type': 'note', 'level': 'info',
                             'text': self.env._('Modul Sourcing belum dipasang atau Anda tidak berhak membaca kutipan pemasok.')})
        else:
            lines = Line.search([('product_tmpl_id', '=', template.id)], order='id desc', limit=30)
            rows = [[cell(l.quotation_id.partner_id.display_name), cell(l.quotation_id.display_name, None, 'pi.supplier.quotation', l.quotation_id.id),
                     self._number(l.min_qty), self._price(l.unit_price, l.quotation_id.currency_id),
                     cell(dict(l.quotation_id._fields['state'].selection).get(l.quotation_id.state, ''),
                          {'valid': 'success', 'verified': 'success', 'expiring': 'warning', 'expired': 'danger'}.get(l.quotation_id.state, 'secondary')),
                     self._local(l.quotation_id.valid_until, template) if l.quotation_id.valid_until else ''] for l in lines]
            sections.append(self._tbl(self.env._('Kutipan pemasok'), [self.env._('Pemasok'), self.env._('Kutipan'), self.env._('Jml min'), self.env._('Harga'),
                                                                        self.env._('Status'), self.env._('Berlaku sampai')], rows,
                                        self._empty(self.env._('Belum ada kutipan pemasok untuk produk ini.'), self.env._('Catat di Produk Intelijen ▸ Sourcing ▸ Kutipan Pemasok.'), 'pi.supplier.quotation')))
        infos = self.env['product.supplierinfo'].sudo().search([('product_tmpl_id', '=', template.id)], limit=30)
        rows = [[cell(i.partner_id.display_name), self._number(i.min_qty), self._price(i.price, i.currency_id), self._day(i.date_start), self._day(i.date_end)] for i in infos]
        sections.append(self._tbl(self.env._('Harga beli tercatat'),
                                    [self.env._('Pemasok'), self.env._('Jml min'), self.env._('Harga'), self.env._('Mulai'), self.env._('Akhir')], rows,
                                    self.env._('Belum ada harga beli tercatat.')))
        return sections

    # ------------------------------------------------------------------ tab: Komersial
    def _tab_commercial(self, template):
        now = self.env.cr.now()
        has_cost = self.env.user.has_group(COST)
        sections = []
        versions = self.env['pi.offer.version'].search([('product_tmpl_id', '=', template.id)], order='id desc', limit=15)
        state_labels = dict(self.env['pi.offer.version']._fields['state'].selection)
        columns = [self.env._('Versi'), self.env._('Status'), self.env._('Harga jual'), self.env._('Garansi (bln)'), self.env._('Waktu kirim (hr)'), self.env._('Berlaku sampai')]
        if has_cost:
            columns.append(self.env._('Margin %'))
        rows = []
        for v in versions:
            row = [cell(v.display_name, None, 'pi.offer.version', v.id), cell(state_labels.get(v.state, v.state), {'active': 'success', 'approved': 'info', 'in_review': 'warning'}.get(v.state, 'secondary')),
                   self._price(v.selling_price, v.currency_id), self._number(v.warranty_months), self._number(v.lead_time_days), self._day(v.valid_until_date)]
            if has_cost:
                row.append(formatLang(self.env, v.margin_pct, digits=1))
            rows.append(row)
        sections.append(self._tbl(self.env._('Versi penawaran'), columns, rows, self.env._('Belum ada versi penawaran. Buat di Produk Intelijen ▸ Komersial ▸ Penawaran Komersial.'),
                                    [self._window(self.env._('Buka Penawaran'), template.action_pi_open_offers())]))
        service = self.env['pi.commercial.service']
        validity = service.validate_commercial_validity(template, at=now)
        records = self.env['pi.validity'].sudo().browse([v['validity_id'] for v in validity if v['validity_id']])
        by_id = {r.id: r for r in records}
        items = []
        lo = now - timedelta(days=30)
        hi = now + timedelta(days=120)
        for r in records:
            lo, hi = min(lo, r.valid_from), max(hi, min(r.valid_until, now + timedelta(days=400)))
        span = max((hi - lo).total_seconds(), 1.0)

        def pct(moment):
            return max(0.0, min(100.0, (moment - lo).total_seconds() / span * 100.0))
        for v in validity:
            rec = by_id.get(v['validity_id'])
            if rec:
                start, end = pct(rec.valid_from), pct(min(rec.valid_until, hi))
                items.append({'label': v['label'], 'status': v['status'], 'badge': VALIDITY_BADGE.get(v['status'], 'secondary'),
                              'status_label': self.env._(VALIDITY_LABEL.get(v['status'], v['status'])), 'left': round(start, 2),
                              'width': round(max(end - start, 1.0), 2), 'text': self._local(rec.valid_until, template)})
            else:
                items.append({'label': v['label'], 'status': 'missing', 'badge': 'secondary', 'status_label': self.env._('Belum dicatat'),
                              'left': 0, 'width': 0, 'text': ''})
        sections.append({'title': self.env._('Linimasa masa berlaku (8 jenis)'), 'type': 'timeline', 'items': items, 'today': round(pct(now), 2),
                         'from': self._day(lo, template), 'to': self._day(hi, template)})
        impacts = self.env['pi.spec.impact'].search([('product_tmpl_id', '=', template.id), ('res_model', '=', 'sale.order')], order='id desc', limit=20)
        sections.append(self._tbl(self.env._('Penawaran pelanggan terdampak perubahan spesifikasi'),
                                    [self.env._('Dokumen'), self.env._('Revisi'), self.env._('Status'), self.env._('Keterangan')],
                                    [[cell(i.target_name, None, i.res_model, i.res_id), '%s' % i.revision,
                                      cell(dict(i._fields['state'].selection)[i.state], 'warning' if i.state == 'open' else 'success'), i.note or ''] for i in impacts],
                                    self.env._('Tidak ada penawaran terbuka yang terdampak.')))
        return sections

    # ------------------------------------------------------------------ tab: Pemasaran / Digital
    def _tab_marketing(self, template):
        apps = template.pi_application_ids
        faqs = template.pi_faq_ids
        sections = [
            self._tbl(self.env._('Aplikasi & kasus penggunaan'), [self.env._('Kasus'), self.env._('Industri'), self.env._('Penjelasan')],
                        [[cell(a.name, None, 'pi.product.application', a.id), a.industry or '', a.description or ''] for a in apps],
                        self.env._('Belum ada aplikasi. Tambahkan supaya tim penjualan dan konten punya bahan.'),
                        [self._window(self.env._('Kelola Aplikasi'), template.action_pi_open_applications())]),
            self._tbl(self.env._('FAQ'), [self.env._('Pertanyaan'), self.env._('Jawaban'), self.env._('Ditinjau')],
                        [[cell(f.question, None, 'pi.product.faq', f.id), f.answer, cell(self.env._('Ya'), 'success') if f.reviewed else cell(self.env._('Belum'), 'warning')] for f in faqs],
                        self.env._('Belum ada FAQ.'), [self._window(self.env._('Kelola FAQ'), template.action_pi_open_faqs())])]
        return sections + self._marketing_creative_sections(template)

    def _marketing_creative_sections(self, template):
        """Titik sambung: modul Studio Kreatif (Fase 5) mengganti bagian ini dengan aset, permintaan, dan katalog."""
        return [{'title': self.env._('Aset kreatif & konten'), 'type': 'note', 'level': 'info',
                 'text': self.env._('Gambar, brosur, video, dan konten edukasi muncul di sini setelah modul Studio Kreatif dan Konten dibangun (Fase 5–6). Belum tersedia.')}]

    def _tab_digital(self, template):
        return [{'title': self.env._('Kehadiran digital'), 'type': 'note', 'level': 'info',
                 'text': self.env._('Daftar website, URL terbit, status tautan, dan SEO tersedia setelah modul Konten & Kehadiran Digital dibangun (Fase 6). Belum tersedia; tidak ada data yang dikarang.')}]

    # ------------------------------------------------------------------ tab: Operasional
    def _tab_operational(self, template):
        sections = []
        Line = self.env.get('pi.inquiry.line')
        if Line is not None and Line.has_access('read'):
            lines = Line.search([('product_tmpl_id', '=', template.id)], order='id desc', limit=20)
            sections.append(self._tbl(self.env._('Inquiry terkait'), [self.env._('Inquiry'), self.env._('Kebutuhan'), self.env._('Kesiapan')],
                                        [[cell(l.inquiry_id.name, None, 'pi.inquiry', l.inquiry_id.id), l.name or '', dict(l._fields['match_status'].selection).get(l.match_status, '')] for l in lines],
                                        self.env._('Belum ada inquiry yang memilih produk ini.')))
        else:
            sections.append({'title': self.env._('Inquiry terkait'), 'type': 'note', 'level': 'info',
                             'text': self.env._('Modul Inquiry belum dipasang atau Anda tidak berhak membacanya.')})
        SaleLine = self.env['sale.order.line']
        if SaleLine.has_access('read'):
            lines = SaleLine.search([('product_id.product_tmpl_id', '=', template.id)], order='id desc', limit=20)
            sections.append(self._tbl(self.env._('Penawaran & pesanan penjualan'), [self.env._('Dokumen'), self.env._('Pelanggan'), self.env._('Tanggal'), self.env._('Status'), self.env._('Jumlah'), self.env._('Harga')],
                                        [[cell(l.order_id.name, None, 'sale.order', l.order_id.id), l.order_id.partner_id.commercial_partner_id.name or '', format_date(self.env, l.order_id.date_order), dict(l.order_id._fields['state'].selection).get(l.order_id.state, ''),
                                          self._number(l.product_uom_qty), self._price(l.price_unit, l.currency_id)] for l in lines], self.env._('Belum dipakai di penawaran/pesanan.')))
        tasks = self.env['project.task'].search([('pi_origin_model', '=', 'product.template'), ('pi_origin_id', '=', template.id)], order='id desc', limit=10) \
            if self.env['project.task'].has_access('read') else self.env['project.task']
        sections.append(self._tbl(self.env._('Tugas lintas departemen'), [self.env._('Tugas'), self.env._('Penanggung jawab')],
                                    [[cell(t.name, None, 'project.task', t.id), ', '.join(t.user_ids.mapped('name'))] for t in tasks], self.env._('Tidak ada tugas terbuka.')))
        return sections

    # ------------------------------------------------------------------ tab: Linimasa
    def _tab_timeline(self, template):
        events = []
        decisions = self.env['pi.decision'].search(['|', '&', ('subject_model', '=', 'product.template'), ('subject_id', '=', template.id),
                                                    '&', ('subject_model', '=', 'pi.offer.version'),
                                                    ('subject_id', 'in', self.env['pi.offer.version'].search([('product_tmpl_id', '=', template.id)]).ids)],
                                                   order='id desc', limit=60)
        for d in decisions:
            events.append((d.decided_at, self.env._('Keputusan'), d.summary, d.decided_by.name or ''))
        messages = self.env['mail.message'].sudo().search([('model', '=', 'product.template'), ('res_id', '=', template.id), ('message_type', 'in', ('comment', 'notification', 'tracking'))],
                                                          order='id desc', limit=40)
        import re
        for m in messages:
            text = re.sub(r'<[^>]+>', ' ', m.body or '').strip()
            if text:        # perubahan isian kini tertulis di badan pesannya
                events.append((m.date, self.env._('Catatan'), text[:200], m.author_id.name or ''))
        domain_events = self.env['clickerp.domain.event'].sudo().search([('res_model', '=', 'product.template'), ('res_id', '=', template.id)], order='id desc', limit=30)
        for e in domain_events:
            events.append((e.occurred_at, self.env._('Peristiwa'), e.code, ''))
        events.sort(key=lambda x: x[0] or self.env.cr.now(), reverse=True)
        rows = [[self._fmt_dt(when, template), kind, text, who] for when, kind, text, who in events[:100]]
        return [self._tbl(self.env._('Peristiwa & keputusan (terbaru di atas)'), [self.env._('Waktu'), self.env._('Jenis'), self.env._('Keterangan'), self.env._('Oleh')],
                            rows, self.env._('Belum ada riwayat.'))]

    def _fmt_dt(self, value, template):
        if not value:
            return ''
        from odoo.addons.clickerp_pi_core.models.util import pi_timezone, utc_to_local
        local = utc_to_local(value, pi_timezone(self.env, template.company_id or self.env.company))
        return '%s %s' % (format_date(self.env, local.date()), local.strftime('%H:%M'))
