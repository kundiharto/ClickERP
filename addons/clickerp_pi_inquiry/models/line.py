from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_pi_core.models.events import on_event

from .matching import THRESHOLD

MATCH_STATUS = [('pending', 'Belum Diputuskan'), ('ready', 'Siap Ditawarkan'), ('incomplete', 'Data Belum Lengkap'),
                ('expired', 'Perlu Revalidasi'), ('unmatched', 'Belum Ada Produk'), ('unfulfillable', 'Tidak Bisa Dipenuhi')]
EXPIRY_CODES = {'R05', 'R06', 'R07', 'R13'}


class InquiryLine(models.Model):
    _name = 'pi.inquiry.line'
    _inherit = ['clickerp.smartfill.mixin']
    _description = 'Kebutuhan Produk pada Inquiry'
    _order = 'inquiry_id, sequence, id'

    _zf_ui_tier = {'name': 'primary', 'qty': 'primary', 'uom_id': 'secondary', 'target_price': 'secondary', 'budget': 'advanced', 'notes': 'advanced'}
    _zf_derived = {'uom_id': 'dibaca dari teks tempelan (lookup satuan)', 'currency_id': 'inquiry induk', 'partner_id': 'inquiry induk'}

    inquiry_id = fields.Many2one('pi.inquiry', 'Inquiry', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='inquiry_id.company_id', store=True)
    origin = fields.Selection(related='inquiry_id.origin', string='Asal', store=True)
    requester_id = fields.Many2one(related='inquiry_id.requester_id', store=True)
    partner_id = fields.Many2one(related='inquiry_id.partner_id', store=True, string='Pelanggan')
    sequence = fields.Integer(default=10)
    name = fields.Char('Diminta', required=True, help='Tulis persis seperti permintaan, mis. "Anemometer 0-60 m/s IP65".')
    product_tmpl_id = fields.Many2one('product.template', 'Produk Dipilih', index=True, ondelete='restrict', copy=False)
    qty = fields.Float('Jumlah', default=1.0, required=True)
    uom_id = fields.Many2one('uom.uom', 'Satuan')
    currency_id = fields.Many2one(related='inquiry_id.currency_id')
    target_price = fields.Monetary('Target Harga')
    budget = fields.Monetary('Anggaran')
    requirement_ids = fields.One2many('pi.inquiry.requirement', 'line_id', 'Persyaratan', copy=True)
    match_ids = fields.One2many('pi.inquiry.match', 'line_id', 'Kecocokan')
    match_status = fields.Selection(MATCH_STATUS, 'Kesiapan', default='pending', required=True, readonly=True, copy=False, index=True)
    matched_at = fields.Datetime('Terakhir Dicocokkan', readonly=True, copy=False)
    eligibility_status = fields.Selection(lambda s: s.env['product.template']._fields['pi_eligibility_status'].selection,
                                          'Kelayakan Penawaran', readonly=True, copy=False)
    eligibility_note = fields.Text('Alasan & Syarat', readonly=True, copy=False)
    next_action = fields.Char('Langkah Berikutnya', readonly=True, copy=False)
    unfulfillable_reason = fields.Char('Alasan Tidak Bisa Dipenuhi', copy=False)
    discovery_task_id = fields.Many2one('project.task', 'Tugas Discovery', readonly=True, copy=False)
    sale_line_id = fields.Many2one('sale.order.line', 'Baris Penawaran', readonly=True, copy=False, ondelete='set null')
    quoted = fields.Boolean('Sudah Ditawarkan', readonly=True, copy=False, help='Penawaran sudah terbit dan lolos kelayakan.')
    notes = fields.Text('Catatan')

    _qty_positive = models.Constraint('CHECK(qty > 0)', 'Jumlah harus lebih dari nol.')

    @api.depends('name', 'inquiry_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.inquiry_id.name or ""} · {rec.name or ""}'

    @api.constrains('product_tmpl_id')
    def _check_not_blocked(self):
        for rec in self:
            product = rec.product_tmpl_id.sudo()
            if product.pi_blocked:
                raise ValidationError(self.env._('Produk %(p)s diblokir (%(r)s) dan tidak boleh dipilih. Pilih alternatif.',
                                                 p=product.name, r=product.pi_block_reason or '-'))

    SYSTEM_FIELDS = ('match_status', 'eligibility_status', 'eligibility_note', 'next_action', 'matched_at', 'discovery_task_id',
                     'sale_line_id', 'quoted')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            vals_list = [{k: v for k, v in vals.items() if k not in self.SYSTEM_FIELDS} for vals in vals_list]
        lines = super().create(vals_list)
        lines.filtered('product_tmpl_id')._classify()
        return lines

    def write(self, vals):
        if not self.env.su and set(vals) & set(self.SYSTEM_FIELDS):
            raise UserError(self.env._('Kesiapan dan status penawaran dihitung sistem dan tidak dapat diubah langsung.'))
        res = super().write(vals)
        if {'product_tmpl_id', 'product_id', 'qty', 'unfulfillable_reason'} & set(vals):
            self._classify()
        return res

    def unlink(self):
        if self.filtered('sale_line_id'):
            raise UserError(self.env._('Baris yang sudah masuk penawaran tidak dapat dihapus.'))
        inquiries = self.inquiry_id
        res = super().unlink()
        inquiries._update_state()
        return res

    # ------------------------------------------------------------------ klasifikasi
    def _evaluate_one(self, product):
        return self.env['pi.commercial.service'].check_offer_eligibility(product, context='crm', qty=self.qty)[product.id]

    def _classify(self):
        """Kelas baris menurut pi.commercial.service. Tidak pernah membuka blokir."""
        for line in self:
            product = line.product_tmpl_id
            values = {'eligibility_status': False, 'eligibility_note': False, 'next_action': False}
            result = None
            if product:
                result = line._evaluate_one(product)
                codes = {r['code'] for r in result['reasons'] if r['severity'] == 'block'}
                state = product.pi_state
                if product.pi_blocked or state in ('discontinued', 'archived'):
                    status = 'unfulfillable'
                elif state in ('candidate', 'under_review'):
                    status = 'incomplete'
                elif result['status'] in ('eligible', 'conditional'):
                    status = 'ready'
                elif result['status'] == 'blocked' and codes & EXPIRY_CODES:
                    status = 'expired'
                else:
                    status = 'incomplete'
                note = [f"{r['message']} ({r['code']})" for r in result['reasons']]
                note += [f'Klausa wajib: {c}' for c in result['clauses']]
                values.update(eligibility_status=result['status'], eligibility_note='\n'.join(note) or False,
                              next_action=result['next_action'])
                if status == 'ready' and not line._chosen_variant():
                    status = 'pending'
                    values['next_action'] = self.env._('Pilih varian.') if product.product_variant_ids else self.env._(
                        'Produk ini belum punya varian. Tambahkan lewat penawaran biasa.')
            elif line.unfulfillable_reason:
                status = 'unfulfillable'
            elif line.match_ids.filtered(lambda m: m.score >= THRESHOLD and not m.rejected_reason):
                status = 'pending'
                values['next_action'] = self.env._('Pilih produk dari daftar kecocokan.')
            elif line.matched_at:
                status = 'unmatched'
                values['next_action'] = self.env._('Minta Discovery ke Purchasing.')
            else:
                status = 'pending'
                values['next_action'] = self.env._('Klik "Cocokkan Produk".')
            previous = line.match_status
            super(InquiryLine, line.sudo()).write(dict(values, match_status=status))
            if status == 'unmatched' and previous != 'unmatched':
                self.env['clickerp.domain.event']._emit('pi.inquiry.line.unmatched', line, {'line_id': line.id})
        self.inquiry_id._update_state()

    # ------------------------------------------------------------------ pencocokan
    def _store_matches(self, matches):
        self.ensure_one()
        Match = self.env['pi.inquiry.match'].sudo()
        existing = {m.product_tmpl_id.id: m for m in self.sudo().match_ids}
        kept = Match
        for item in matches:
            product = item['product']
            result = self._evaluate_one(product)
            values = {'score': item['score'], 'matched_by': item['matched_by'], 'reasons': '\n'.join(item['reasons']),
                      'eligibility_status': result['status']}
            match = existing.get(product.id)
            if match:
                match.write(values)
            else:
                match = Match.create(dict(values, line_id=self.id, product_tmpl_id=product.id))
            kept |= match
        return kept

    def _match(self):
        for line in self:
            matches = self.env['pi.matching.service'].find_matches(line.name, line.requirement_ids)
            kept = line._store_matches(matches)
            stale = line.sudo().match_ids.filtered(lambda m: m not in kept and m.matched_by != 'manual' and not m.chosen
                                                   and not m.rejected_reason)
            stale.unlink()
            super(InquiryLine, line.sudo()).write({'matched_at': self.env.cr.now()})
            line._classify()
        return True

    def action_match(self):
        self.check_access('write')
        return self._match()

    def action_ai_suggest(self):
        self.check_access('write')
        for line in self:
            line._store_matches(self.env['pi.matching.service'].ai_suggest(line.name))
            line._classify()
        return True

    def action_request_discovery(self):
        self.check_access('write')
        for line in self:
            if line.product_tmpl_id:
                raise UserError(self.env._('Baris ini sudah punya produk. Gunakan "Minta Revalidasi" bila datanya kedaluwarsa.'))
            if not line.matched_at:
                super(InquiryLine, line.sudo()).write({'matched_at': self.env.cr.now()})
                line._classify()
            line._create_discovery_task()
        self.inquiry_id._update_state()
        return True

    def _pi_context_lines(self):
        """Target harga, anggaran, catatan, dan kanal yang sudah dicatat — dibawa ke hilir agar tidak ditanyakan/diketik ulang."""
        self.ensure_one()
        inquiry = self.inquiry_id

        def money(value):
            return formatLang(self.env, value, currency_obj=self.currency_id)

        out = []
        if self.target_price:
            out.append(f'Target harga / unit: {money(self.target_price)}')
        budget = self.budget or inquiry.budget
        if budget:
            out.append(f'Anggaran: {money(budget)}')
        if self.notes:
            out.append(f'Catatan baris: {self.notes}')
        if inquiry.note:
            out.append(f'Catatan inquiry: {inquiry.note}')
        channel = ' · '.join(x for x in (inquiry.channel_id.name, inquiry.channel_ref) if x)
        if channel:
            out.append(f'Kanal: {channel}')
        return out

    def _pi_source_record(self):
        """Rekaman pemilik lampiran permintaan (dipakai penerima peristiwa di modul hilir)."""
        return self.inquiry_id

    def _create_discovery_task(self):
        """Tugas di proyek Discovery (idempoten per baris) dan peristiwa `pi.discovery.requested` yang diterima modul Sourcing
        (bila terpasang) untuk membuat/menggabungkan Permintaan Discovery."""
        self.ensure_one()
        line = self.sudo()
        if line.discovery_task_id and not line.discovery_task_id.is_closed:
            return line.discovery_task_id
        description = [f'Diminta: {line.name}', f'Jumlah: {line.qty} {line.uom_id.name or ""}'.rstrip()]
        description += [f'Persyaratan: {r.name} {r.operator} {r.value} {r.unit or ""}' for r in line.requirement_ids]
        description += line._pi_context_lines()
        task = self.env['project.task'].sudo().create({
            'name': self.env._('Discovery: %s', line.name), 'description': '\n'.join(description),
            'project_id': self.env.ref('clickerp_pi_inquiry.pi_project_discovery').id,
            'date_deadline': line.inquiry_id.deadline or False, 'priority': '1' if line.inquiry_id.priority != '0' else '0',
            'user_ids': [(5, 0, 0)],
            'pi_origin_model': self._name, 'pi_origin_id': line.id, 'pi_task_code': 'pi.discovery'})
        super(InquiryLine, line).write({'discovery_task_id': task.id})
        event = self.env['clickerp.domain.event']._emit(
            'pi.discovery.requested', line, {
                'name': line.name, 'summary': '\n'.join(description), 'qty': line.qty,
                'deadline': str(line.inquiry_id.deadline) if line.inquiry_id.deadline else False,
                'priority': '1' if line.inquiry_id.priority != '0' else '0',
                'origin_model': self._name, 'origin_id': line.id, 'task_id': task.id},
            key=f'pi.discovery.requested:{line.id}:{task.id}')
        event._process()
        return task

    @on_event('pi.discovery.resolved')
    def _handle_discovery_resolved(self, event, payload):
        """Purchasing menutup Discovery: baris dicocokkan ulang (produk baru) atau ditandai tidak bisa dipenuhi, lalu PIC inquiry dikabari."""
        product = self.env['product.template'].sudo().browse(payload.get('product_tmpl_id') or []).exists()
        news = {}
        for origin in payload.get('origins') or []:
            if origin.get('model') != 'pi.inquiry.line':
                continue
            line = self.sudo().browse(origin['id']).exists()
            if not line:
                continue
            state = payload.get('state')
            if state == 'resolved':
                line._match()
                note = self.env._('Discovery selesai: produk ditemukan (%s). Baris dicocokkan ulang; periksa kecocokannya.', product.display_name or '-')
            elif state == 'cannot_fulfill':
                line.write({'unfulfillable_reason': (payload.get('note') or self.env._('Purchasing tidak menemukan produk.'))[:200]})
                note = self.env._('Discovery ditutup: tidak bisa dipenuhi (%s).', payload.get('note') or '-')
            else:
                note = self.env._('Discovery dibatalkan: %s', payload.get('note') or '-')
            line.inquiry_id.message_post(body=self.env._('Baris "%(l)s": %(n)s', l=line.name, n=note))
            news.setdefault(line.inquiry_id, []).append((line, note))
        for inquiry, items in news.items():
            inquiry._announce_discovery(payload.get('state'), product, items)

    def action_request_revalidation(self):
        for line in self:
            if not line.product_tmpl_id:
                raise UserError(self.env._('Pilih produknya dulu.'))
            self.env['pi.commercial.service'].request_revalidation(
                line.product_tmpl_id, self.env._('Diminta dari %(i)s: %(n)s', i=line.inquiry_id.name, n=line.name),
                priority='1' if line.inquiry_id.priority != '0' else '0')
        self._classify()
        return True

    def action_refresh(self):
        self.check_access('write')
        self._classify()
        return True


class Requirement(models.Model):
    _name = 'pi.inquiry.requirement'
    _description = 'Persyaratan Kebutuhan'

    line_id = fields.Many2one('pi.inquiry.line', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='line_id.company_id', store=True)
    requester_id = fields.Many2one(related='line_id.requester_id', store=True)
    name = fields.Char('Parameter', required=True, help='Mis. rentang ukur, tingkat perlindungan.')
    operator = fields.Selection([('=', '='), ('>=', '≥'), ('<=', '≤'), ('contains', 'mengandung')], 'Syarat', default='=', required=True)
    value = fields.Char('Nilai', required=True)
    unit = fields.Char('Satuan')
    mandatory = fields.Boolean('Wajib', default=True)


class Match(models.Model):
    _name = 'pi.inquiry.match'
    _description = 'Kecocokan Produk'
    _order = 'line_id, score desc, id'

    line_id = fields.Many2one('pi.inquiry.line', 'Kebutuhan', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='line_id.company_id', store=True)
    requester_id = fields.Many2one(related='line_id.requester_id', store=True)
    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True)
    score = fields.Integer('Skor', help='0–100: seberapa cocok. Bukan jaminan; periksa alasannya.')
    confidence = fields.Selection([('high', 'Tinggi'), ('medium', 'Sedang'), ('low', 'Rendah')], 'Keyakinan',
                                  compute='_compute_confidence')
    matched_by = fields.Selection([('rule', 'Kecocokan pasti'), ('alias', 'Nama/merek'), ('fuzzy', 'Kemiripan teks'), ('ai', 'Usulan AI'),
                                   ('manual', 'Manual')], 'Cara Cocok', default='manual', required=True)
    reasons = fields.Text('Alasan')
    eligibility_status = fields.Selection(lambda s: s.env['product.template']._fields['pi_eligibility_status'].selection,
                                          'Kelayakan', readonly=True)
    chosen = fields.Boolean('Dipilih', readonly=True, copy=False)
    rejected_reason = fields.Char('Alasan Ditolak')

    _score_range = models.Constraint('CHECK(score >= 0 AND score <= 100)', 'Skor 0–100.')
    _unique = models.Constraint('unique(line_id, product_tmpl_id)', 'Produk ini sudah ada di daftar kecocokan.')

    @api.depends('score')
    def _compute_confidence(self):
        for rec in self:
            rec.confidence = 'high' if rec.score >= 85 else 'medium' if rec.score >= 60 else 'low'

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records.filtered(lambda m: not m.eligibility_status):
            rec.sudo().eligibility_status = rec.line_id._evaluate_one(rec.product_tmpl_id)['status']
        return records

    def action_choose(self):
        self.ensure_one()
        line = self.line_id
        line.check_access('write')
        if self.product_tmpl_id.pi_blocked:
            raise UserError(self.env._('Produk diblokir dan tidak boleh dipilih.'))
        line.sudo().match_ids.write({'chosen': False})
        self.sudo().write({'chosen': True, 'rejected_reason': False})
        line.write({'product_tmpl_id': self.product_tmpl_id.id})
        self.env['clickerp.domain.event']._emit('pi.inquiry.line.matched', line, {'product_tmpl_id': self.product_tmpl_id.id},
                                                key=f'pi.inquiry.line.matched:{line.id}:{self.product_tmpl_id.id}')
        # Jendela baris ditutup dan inquiry dimuat ulang, supaya statusnya dan tombol Penawaran Cepat langsung sesuai.
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}

    def action_reject(self):
        for rec in self:
            rec.line_id.check_access('write')
            if not rec.rejected_reason:
                raise UserError(self.env._('Isi "Alasan Ditolak" dulu, lalu klik "Tolak".'))
            rec.sudo().chosen = False
            if rec.line_id.product_tmpl_id == rec.product_tmpl_id:
                rec.line_id.product_tmpl_id = False
            rec.line_id._classify()
        return True

