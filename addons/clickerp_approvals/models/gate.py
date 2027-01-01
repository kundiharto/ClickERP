from lxml import etree

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import guide_error

STATUS = [('none', 'Belum Diajukan'), ('pending', 'Menunggu'), ('approved', 'Disetujui'), ('refused', 'Ditolak')]


def button_box(arch):
    """Baris tombol ringkas di kepala formulir, dibuat bila belum ada. None untuk tampilan tanpa lembar isi. Dipakai mixin yang menyisipkan tombolnya sendiri."""
    sheet = next(iter(arch.xpath('/form/sheet')), None) if arch.tag == 'form' else None
    if sheet is None:
        return None
    box = next(iter(arch.xpath("/form/sheet//div[@name='button_box'][not(ancestor::field)]")), None)
    if box is None:
        box = etree.Element('div', {'class': 'oe_button_box', 'name': 'button_box'})
        sheet.insert(0, box)
    return box


class ApprovalGate(models.Model):
    _name = 'clickerp.approval.gate'
    _description = 'Gerbang Persetujuan Transaksi'
    _order = 'model_id'

    name = fields.Char(compute='_compute_name', store=True)
    model_id = fields.Many2one('ir.model', 'Transaksi', required=True, ondelete='cascade',
                               help='Transaksi yang aksi kuncinya diblokir sampai disetujui (mis. Konfirmasi Pembelian).')
    scope = fields.Selection([], 'Bagian', readonly=True, help='Terisi bila satu transaksi punya beberapa gerbang, misalnya jurnal manual dan nota kredit.')
    category_id = fields.Many2one('clickerp.approval.category', 'Kategori Persetujuan', required=True)
    min_amount = fields.Float('Nominal Minimum', help='Persetujuan wajib bila nominal rekaman ≥ nilai ini, dalam mata uang perusahaan. '
                                                     'Mata uang asing dikonversi dulu; tanpa kurs selalu wajib. 0 = selalu wajib.')
    amount_field = fields.Char('Field Nominal', default='amount_total', help='Kosongkan bila transaksi tak punya nominal.')
    active = fields.Boolean('Aktif', default=False, help='Dimatikan secara bawaan; aktifkan setelah approver kategori diisi.')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)

    _unique_scope = models.UniqueIndex("(model_id, company_id, COALESCE(scope, ''))", 'Transaksi ini sudah punya gerbang untuk perusahaan tersebut.')

    @api.depends('model_id', 'scope')
    def _compute_name(self):
        labels = dict(self._fields['scope']._description_selection(self.env))
        for rec in self:
            rec.name = labels.get(rec.scope) or rec.model_id.name or ''

    # ------------------------------------------------------------------ riwayat, dicatat di kategorinya
    def _history_fields(self):
        return ['category_id', 'min_amount', 'amount_field', 'active']

    def _history_value(self, name):
        field, value = self._fields[name], self[name]
        if field.type == 'boolean':
            return self.env._('ya') if value else self.env._('tidak')
        if name == 'min_amount':
            return formatLang(self.env, value, currency_obj=(self.company_id or self.env.company).currency_id)
        return value.display_name if field.type == 'many2one' else str(value if value or field.type in ('integer', 'float') else '-')

    def _history_snapshot(self):
        return {gate: {name: gate._history_value(name) for name in self._history_fields()} for gate in self.sudo()}

    @api.model_create_multi
    def create(self, vals_list):
        gates = super().create(vals_list)
        for gate, values in gates._history_snapshot().items():
            gate.category_id._post_history([self.env._('Gerbang “%s” dibuat', gate.name)] + [f'{gate._fields[name].string}: {value}' for name, value in values.items() if name != 'category_id'])
        return gates

    def write(self, vals):
        before = {gate: (gate.category_id, values) for gate, values in self._history_snapshot().items()}
        result = super().write(vals)
        for gate, values in self._history_snapshot().items():
            category, old = before[gate]
            changes = [f'{gate._fields[name].string}: {old[name]} → {value}' for name, value in values.items() if value != old[name]]
            if changes:
                (category | gate.category_id)._post_history([self.env._('Gerbang “%s” diubah', gate.name), *changes])
        return result

    def unlink(self):
        for gate in self.sudo():
            gate.category_id._post_history([self.env._('Gerbang “%s” dihapus', gate.name)])
        return super().unlink()

    @api.constrains('model_id', 'amount_field')
    def _check_amount_field(self):
        for rec in self:
            if rec.amount_field and rec.model_id.model in self.env and rec.amount_field not in self.env[rec.model_id.model]._fields:
                raise ValidationError(self.env._('Field nominal "%(f)s" tidak ada pada %(m)s.', f=rec.amount_field, m=rec.model_id.model))


class ApprovalMixin(models.AbstractModel):
    """Kunci aksi transaksi sampai disetujui lewat Persetujuan ClickERP.

    Pemakaian pada model: `_inherit = ['clickerp.approval.mixin']`, lalu panggil `self._approval_check()` di awal
    aksi yang harus dijaga. Aturan (aktif/nonaktif, kategori, nominal) diatur di Persetujuan ▸ Konfigurasi ▸ Gerbang.
    Isi dokumen dicatat saat diajukan. Persetujuan gugur bila totalnya naik, atau kontak, mata uang, atau barangnya berganti;
    model yang isinya bukan `partner_id` dan nominal gerbang mengisi `_approval_items()` atau `_approval_content()`.
    Hook `_clickerp_on_approval(request, state)` dipanggil saat permintaan selesai (disetujui/ditolak)."""
    _name = 'clickerp.approval.mixin'
    _description = 'Mixin Persetujuan Transaksi'

    approval_status = fields.Selection(STATUS, compute='_compute_approval_status', string='Status Persetujuan')
    approval_needed = fields.Boolean(compute='_compute_approval_status', help='Transaksi ini harus disetujui sebelum dilanjutkan.')
    approval_note = fields.Char(compute='_compute_approval_status', string='Catatan Persetujuan')

    def _approval_requests(self):
        self.ensure_one()
        return self.env['clickerp.approval.request'].sudo().search(
            [('res_model', '=', self._name), ('res_id', '=', self.id)], order='id desc')

    def _approval_state(self):
        """Status terkini tanpa cache: none/pending/approved/refused."""
        self.ensure_one()
        last = self._approval_requests()[:1]
        if not last:
            return 'none'
        state = {'approved': 'approved', 'refused': 'refused'}.get(last.state, 'pending' if last.state in ('new', 'pending') else 'none')
        # Yang sudah lewat langkahnya tetap tampil Disetujui supaya jejaknya tidak hilang; perubahannya terbaca di `approval_note`.
        return 'none' if state in ('approved', 'pending') and self._approval_applicable() and self._approval_changes() else state

    # ------------------------------------------------------------------ isi yang diajukan
    def _approval_items(self):
        """{kunci: nama} barang atau penerima. Kunci baru yang belum pernah diajukan membatalkan persetujuan."""
        return {}

    def _approval_content(self):
        """Isi yang dinilai penyetuju: total per mata uang, kontak, dan barang."""
        self.ensure_one()
        totals, company = {}, self._approval_company()
        for amount, currency in self._approval_parts(self._approval_gate()):
            key = str((currency or company.currency_id).id)
            totals[key] = totals.get(key, 0.0) + amount
        return {'totals': totals, 'partner': self.partner_id.id if 'partner_id' in self._fields else False, 'items': self._approval_items()}

    def _approval_changes(self):
        """Uraian perubahan yang menggugurkan permintaan terakhir. Nilai yang turun, barang yang dikurangi, dan catatan tidak termasuk.
        Permintaan yang dibuat sebelum isi dicatat diperlakukan apa adanya."""
        self.ensure_one()
        last = self._approval_requests()[:1]
        old = last.record_snapshot if last.state in ('new', 'pending', 'approved') else None
        return self._approval_diff(old, self.sudo()._approval_content()) if old else []

    def _approval_diff(self, old, new):
        """Uraian perubahan dari isi `old` ke `new` yang perlu dinilai lagi. `items` kosong (None) pada `old` berarti barangnya tidak dibatasi."""
        _, texts = self.env._, []
        for key, amount in new['totals'].items():
            currency, before = self.env['res.currency'].browse(int(key)), old['totals'].get(key)
            money = lambda value: formatLang(self.env, abs(value), currency_obj=currency)
            if before is None:
                if old['totals'] and amount:
                    texts.append(_('mata uang berganti menjadi %s', currency.name))
            elif currency.compare_amounts(abs(amount), abs(before)) > 0:
                texts.append(_('total naik dari %(a)s menjadi %(b)s', a=money(before), b=money(amount)))
        if new['partner'] != old['partner']:
            name = lambda partner: self.env['res.partner'].sudo().browse(partner or []).exists().display_name or '-'
            texts.append(_('kontak berganti dari %(a)s menjadi %(b)s', a=name(old['partner']), b=name(new['partner'])))
        added = [label for key, label in new['items'].items() if key not in old['items']] if old['items'] is not None else []
        if added:
            texts.append(_('isi baru: %s', ', '.join(added)))
        return texts

    @api.depends_context('uid')
    def _compute_approval_status(self):
        for rec in self:
            if not rec._approval_visible():
                rec.approval_status, rec.approval_needed, rec.approval_note = 'none', False, False
                continue
            rec.approval_status = rec._approval_state() if rec.id else 'none'
            rec.approval_needed = bool(rec.id) and rec._approval_applicable() and rec._approval_required()
            changes = rec._approval_changes() if rec.id else []
            note = changes and self.env._('Isinya berubah sejak persetujuan diminta: %s.', '; '.join(changes))
            if note and rec.approval_needed:
                note = self.env._('%s Klik “Minta Persetujuan” supaya dinilai ulang.', note)
            elif rec.approval_needed and rec.approval_status in ('none', 'refused'):
                note = rec._approval_reason()
            rec.approval_note = note or False

    def _approval_visible(self):
        """Persetujuannya menilai nominal, jadi tidak ditampilkan ke yang tidak boleh melihat nominalnya. Penjagaannya sendiri tidak memakai kolom ini."""
        name = self.sudo()._approval_gate().amount_field
        return not name or name not in self._fields or self.has_field_access(self._fields[name], 'read')

    def _approval_applicable(self):
        """Apakah langkah yang dijaga masih di depan. Diisi model pemakainya supaya tombolnya tidak tampil pada transaksi yang sudah selesai."""
        self.ensure_one()
        return True

    def action_view_approval(self):
        self.ensure_one()
        request = self._approval_requests()[:1]
        if not request:
            raise UserError(self.env._('Belum ada permintaan persetujuan untuk transaksi ini.'))
        return {'type': 'ir.actions.act_window', 'res_model': request._name, 'res_id': request.id, 'views': [[False, 'form']]}

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Status dan tombol persetujuan tampil di setiap formulir pemakai mixin, kecuali yang sudah punya tombolnya sendiri."""
        arch, view = super()._get_view(view_id, view_type, **options)
        box = button_box(arch) if view_type == 'form' and not arch.xpath("//button[@name='action_request_approval']") else None
        if box is not None:
            header = next(iter(arch.xpath('/form/header')), None)
            if header is None:
                header = etree.Element('header')
                arch.insert(0, header)
            header.insert(0, etree.fromstring("""
                <button name="action_request_approval" type="object" string="Minta Persetujuan" class="btn-primary" invisible="not approval_needed or approval_status not in ('none', 'refused')"/>"""))
            box.append(etree.fromstring("""
                <button name="action_view_approval" type="object" class="oe_stat_button" icon="check_circle" invisible="approval_status == 'none'">
                    <div class="o_field_widget o_stat_info">
                        <span class="o_stat_value"><field name="approval_status" nolabel="1"/></span>
                        <span class="o_stat_text">Persetujuan</span>
                    </div>
                </button>"""))
            box.getparent().addprevious(etree.fromstring("""
                <div class="alert alert-warning" role="alert" invisible="not approval_note"><field name="approval_note" nolabel="1"/></div>"""))
        return arch, view

    def _approval_scope(self):
        """Bagian gerbang yang menjaga dokumen ini, untuk model yang punya lebih dari satu gerbang."""
        return False

    def _approval_gate(self):
        self.ensure_one()
        company = (self.company_id if 'company_id' in self._fields else self.env.company).sudo()
        gates = self.env['clickerp.approval.gate'].sudo().search([
            ('model_id.model', '=', self._name), ('scope', '=', self._approval_scope()), ('active', '=', True), ('company_id', 'in', [*company.parent_ids.ids, False])])
        # Cabang mengikuti perusahaan induknya; yang terdekat menang
        return gates.sorted(lambda gate: len(gate.company_id.parent_ids), reverse=True)[:1]

    def _approval_date(self):
        """Tanggal kurs untuk menilai transaksi mata uang asing."""
        return fields.Date.context_today(self)

    def _approval_company(self):
        return ('company_id' in self._fields and self.company_id) or self.env.company

    def _approval_parts(self, gate):
        """Nominal yang dinilai beserta mata uangnya: [(nominal, mata uang)]. Mata uang kosong = sudah mata uang perusahaan."""
        self.ensure_one()
        field = self._fields.get(gate.amount_field) if gate.amount_field else None
        if field is None:
            return []
        currency = self[field.get_currency_field(self)] if field.type == 'monetary' else self.env['res.currency']
        return [(float(self[gate.amount_field] or 0.0), currency)]

    def _approval_amount(self, gate):
        """Nominal dalam mata uang perusahaan, supaya sebanding dengan batas gerbang."""
        company = self._approval_company()
        return abs(sum(currency._convert(amount, company.currency_id, company, self._approval_date()) if currency else amount
                       for amount, currency in self._approval_parts(gate)))

    def _approval_unrated(self, gate):
        """Ada mata uang asing yang belum punya kurs, sehingga nilainya tidak bisa dibandingkan dengan batas."""
        company = self._approval_company()
        return any(amount and currency and currency != company.currency_id
                   and not currency.sudo().rate_ids.filtered(lambda r: not r.company_id or r.company_id == company.root_id)
                   for amount, currency in self._approval_parts(gate))

    def _approval_required(self):
        self.ensure_one()
        gate = self._approval_gate()
        return bool(gate) and (self._approval_unrated(gate) or self._approval_amount(gate) >= gate.min_amount)

    def _approval_reason(self):
        """Sebab wajib yang tidak terbaca dari dokumen ini sendiri, misalnya nilainya digabung dengan dokumen lain. Tampil di dokumen dan di permintaannya."""
        return False

    def _approval_check(self):
        """Panggil di awal aksi yang dijaga; UserError bila wajib tetapi belum disetujui."""
        for rec in self:
            if not rec._approval_required():
                continue
            changes = rec._approval_changes()
            if changes or rec._approval_state() != 'approved':
                gate = rec._approval_gate()
                if changes:
                    raise UserError(self.env._('%(rec)s berubah sejak persetujuannya diminta: %(c)s. Klik “Minta Persetujuan” supaya dinilai ulang.',
                                               rec=rec.display_name, c='; '.join(changes)))
                raise UserError(' '.join(filter(None, [self.env._(
                    '%(rec)s memerlukan persetujuan "%(cat)s" sebelum dilanjutkan. Klik “Minta Persetujuan”.',
                    rec=rec.display_name, cat=gate.category_id.name), rec._approval_reason()])))

    def action_request_approval(self):
        self.ensure_one()
        gate = self._approval_gate()
        if not gate:
            raise guide_error(self.env, self.env._('Belum ada gerbang persetujuan aktif untuk transaksi ini. Aktifkan di Persetujuan ▸ Konfigurasi ▸ Gerbang Persetujuan.'),
                              'clickerp_approvals.action_gate', self.env._('Buka Gerbang Persetujuan'))
        state = self._approval_state()
        if state in ('pending', 'approved'):
            raise UserError(self.env._('Persetujuan sudah %s.', dict(STATUS)[state].lower()))
        previous, changes = self._approval_requests()[:1], self._approval_changes()
        if previous.state in ('new', 'pending'):   # isinya sudah berubah, jadi penyetuju cukup melihat yang baru
            previous._supersede()
        reason = ' '.join(filter(None, [changes and self.env._('Diajukan ulang karena %s.', '; '.join(changes)), self._approval_reason()])) or False
        request = self._approval_send(gate, self.sudo()._approval_content(), self._approval_amount(gate), reason)
        return {'type': 'ir.actions.act_window', 'res_model': request._name, 'res_id': request.id, 'view_mode': 'form'}

    def _approval_title(self):
        """Subjek yang dibaca penyetuju di daftarnya."""
        return '%s: %s' % (self.env['ir.model'].sudo()._get(self._name).name or self._description, self.display_name)

    def _approval_send(self, gate, content, amount, reason=False):
        """Buat dan kirim permintaan untuk `content`, yaitu isi yang dinilai penyetuju."""
        self.ensure_one()
        cat = gate.category_id
        vals = {'category_id': cat.id, 'name': self._approval_title(),
                'request_owner_id': self.env.uid, 'res_model': self._name, 'res_id': self.id}
        if cat.has_amount != 'no':
            vals['amount'] = amount
        if cat.has_reference != 'no':
            vals['reference'] = self.display_name
        if reason:
            vals['reason'] = reason
        vals['record_snapshot'] = content
        vals['item_ids'] = [(0, 0, item) for item in self.sudo()._approval_adjust_items(content)]
        # Tautan ke transaksi dan isinya hanya dicatat sistem; selebihnya berjalan dengan hak pengajunya.
        request = self.env['clickerp.approval.request'].sudo().create(vals).with_env(self.env)
        # lampiran transaksi ikut, supaya pemohon tidak mengunggah ulang dan penyetuju bisa membacanya
        for attachment in self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', self.id), ('res_field', '=', False)]):
            attachment.copy({'res_model': request._name, 'res_id': request.id})
        request.invalidate_recordset(['attachment_count'])
        request.action_confirm()
        self.message_post(body=self.env._('Persetujuan diminta: %s', request.name)) if hasattr(self, 'message_post') else None
        return request

    def action_request_approval_selected(self):
        """Untuk menu Tindakan di daftar: semua baris yang dipilih diajukan, dan yang dilewati disebut alasannya."""
        if len(self) <= 1:
            return self.action_request_approval()
        _ = self.env._
        sent, skipped = 0, {}
        for rec in self:
            if not rec._approval_applicable():
                reason = _('sudah selesai diproses')
            elif rec._approval_gate() and not rec._approval_required():
                reason = _('tidak memerlukan persetujuan')
            else:
                try:
                    with self.env.cr.savepoint():
                        rec.action_request_approval()
                    sent += 1
                    continue
                except UserError as exc:
                    reason = str(exc).rstrip('.')
            skipped.setdefault(reason, []).append(rec.display_name)
        notes = ['%s: %s.' % (', '.join(names), reason) for reason, names in skipped.items()]
        if not sent:
            raise UserError('\n'.join([_('Tidak ada permintaan persetujuan yang dikirim.'), *notes]))
        message = _('%s permintaan persetujuan dikirim.', sent)
        if notes:
            message = ' '.join([message, _('Dilewati:'), *notes])
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'message': message, 'type': 'warning' if notes else 'success', 'sticky': bool(notes), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    # ------------------------------------------------------------------ disetujui dengan perubahan
    def _approval_adjust_items(self, content):
        """Isi yang boleh dibetulkan penyetuju: [isian `clickerp.approval.item`]. Kosong berarti hanya Setujui atau Tolak."""
        return []

    def _approval_adjust_apply(self, request):
        """Terapkan `request.item_ids` ke transaksi ini. Dipanggil sekali, saat persetujuannya lengkap."""
        raise NotImplementedError

    def _approval_adjust_content(self, request, content):
        """Isi yang dicatat sebagai yang disetujui, bila berbeda dari isi transaksinya sekarang."""
        return content

    def _approval_adjust_amount(self, request, gate):
        return self._approval_amount(gate)

    def _clickerp_on_approval(self, request, state):
        changes = self._approval_changes() if state == 'approved' and request == self._approval_requests()[:1] else []
        if changes:
            raise UserError(self.env._('%(rec)s berubah sejak diajukan: %(c)s. Tolak permintaan ini, lalu minta diajukan ulang.',
                                       rec=self.display_name, c='; '.join(changes)))
        if hasattr(self, 'message_post'):
            label = self.env._('disetujui') if state == 'approved' else self.env._('ditolak')
            body = self.env._('Permintaan persetujuan %(n)s %(s)s.', n=request.name, s=label)
            if state != 'approved' and request.refuse_reason:
                body += ' ' + self.env._('Alasan: %s', request.refuse_reason)
            self.message_post(body=body)
