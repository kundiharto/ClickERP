"""Setujui dengan Perubahan: penyetuju membetulkan angka atau jenisnya, lalu langsung menyetujui.

Yang diminta dibekukan saat diajukan. Selama menunggu, penyetuju boleh mengubah isian yang didaftarkan modelnya; saat disetujui, perubahannya dicatat
di `clickerp.approval.change` dan dikabarkan ke pemohon. Modelnya cukup mengisi `_adjust_terms()` beserta kait di bawahnya.

Arah perubahan: `down` lebih kecil dari yang diminta, `up` lebih besar, `other` berganti jenis atau tanggal. Bawaannya hanya `up` yang dilarang."""
from datetime import date, datetime

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_compare, format_date, format_datetime
from odoo.tools.misc import formatLang

MODES = [('no', 'Tidak'), ('down', 'Hanya mengurangi atau mengganti jenis'), ('any', 'Mengurangi, mengganti jenis, dan menambah')]
EFFECTS = [('now', 'Langsung berlaku'), ('confirm', 'Tunggu pemohon menerima')]
SYSTEM = {'adjust_asked': False, 'adjust_waiting': False, 'adjust_by_id': False, 'adjust_accepted': False}
NUMBERS = ('number', 'amount', 'hour')


def term(env, label, value, kind='choice', text=None, currency=None, unit='', private=False):
    """Satu isian yang dinilai. `kind`: number, amount, hour, date, choice. `private`: harga yang tidak ditulis di riwayat percakapan."""
    if text is None:
        if kind == 'amount':
            text = formatLang(env, value or 0.0, currency_obj=currency or env.company.currency_id)
        elif kind == 'hour':
            minutes = round((value or 0.0) * 60)
            text = f'{minutes // 60:02d}.{minutes % 60:02d}'
        elif kind == 'number':
            value = value or 0.0
            text = ' '.join(filter(None, [formatLang(env, value, digits=0 if value == int(value) else 2), unit]))
        elif isinstance(value, datetime):
            text = format_datetime(env, value, dt_format='d MMM y HH.mm')
        elif isinstance(value, date):
            text = format_date(env, value)
        else:
            text = str(value) if value else '-'
    if isinstance(value, datetime | date):
        value = value.isoformat()
    return {'label': label, 'value': value or 0.0 if kind in NUMBERS else value or False, 'kind': kind, 'text': text or '-', 'private': private}


class ApprovalAdjust(models.AbstractModel):
    _name = 'clickerp.approval.adjust'
    _description = 'Setujui dengan Perubahan'

    _adjust_quiet = False       # modelnya sudah mengabari pemohon sendiri, jadi perubahannya cukup dicatat di riwayat

    adjust_asked = fields.Json('Isi yang Diminta', copy=False, readonly=True, groups='base.group_system')      # ikut memuat harga; dibaca lewat `_adjust_diff`
    adjust_note = fields.Char('Catatan untuk Pemohon', copy=False, help='Ikut dikirim ke pemohon bila ada yang Anda ubah. Wajib diisi bila nilainya dinaikkan.')
    adjust_waiting = fields.Boolean('Menunggu Pemohon', copy=False, readonly=True, help='Penyetuju sudah menyetujui dengan perubahan dan menunggu pemohon menerimanya.')
    adjust_accepted = fields.Boolean(copy=False, readonly=True)
    adjust_by_id = fields.Many2one('res.users', 'Diubah Oleh', copy=False, readonly=True)
    adjust_changed = fields.Boolean('Ada Perubahan', compute='_compute_adjust', help='Isinya berbeda dari yang diminta.')
    adjust_html = fields.Html('Perubahan', compute='_compute_adjust', sanitize=False)
    adjust_mine = fields.Boolean(compute='_compute_adjust_mine')   # giliran pemohon menerima perubahannya

    # ------------------------------------------------------------------ diisi modelnya
    def _adjust_terms(self):
        """{kunci: term(...)} isian yang dinilai, menurut isinya sekarang."""
        return {}

    def _adjust_depends(self):
        return []

    def _adjust_decider(self):
        """Pengguna sekarang sedang ditunggu keputusannya."""
        return False

    def _adjust_mode(self):
        return 'down'

    def _adjust_effect(self):
        return 'now'

    def _adjust_owner(self):
        """Pemohon yang dikabari."""
        return self.env['res.users']

    def _adjust_accept(self):
        """Lanjutkan persetujuannya setelah pemohon menerima. Berjalan atas nama penyetujunya."""
        return self.action_approve()

    def _adjust_request(self):
        return self.env['clickerp.approval.request']

    # ------------------------------------------------------------------ menghitung
    @api.depends(lambda self: ['adjust_asked', *self._adjust_depends()])
    def _compute_adjust(self):
        for rec in self:
            changes = rec._adjust_diff()
            rec.adjust_changed = bool(changes)
            rec.adjust_html = rec._adjust_table([change for change in changes if not change['private']]) if changes else False

    @api.depends_context('uid')
    @api.depends('adjust_waiting')
    def _compute_adjust_mine(self):
        for rec in self:
            rec.adjust_mine = rec.adjust_waiting and rec._adjust_owner() == self.env.user

    def _adjust_diff(self, old=None):
        """[{key, label, old, new, move, private}] perbedaan `old` (bawaannya yang diminta) dengan isinya sekarang."""
        self.ensure_one()
        old = self.sudo().adjust_asked if old is None else old
        if not old:
            return []
        changes, now = [], self._adjust_terms()
        for key in [*old, *(key for key in now if key not in old)]:
            before, after = old.get(key), now.get(key)
            if before and after:
                if after['kind'] in NUMBERS and before['kind'] in NUMBERS:
                    compared = float_compare(after['value'], before['value'], precision_digits=4)
                    if not compared:
                        continue
                    move = 'up' if compared > 0 else 'down'
                elif after['value'] == before['value']:
                    continue
                else:
                    move = 'other'
            else:
                move = 'down' if before else 'up'
            some = before or after
            changes.append({'key': key, 'label': some['label'], 'old': before['text'] if before else '-', 'new': after['text'] if after else before.get('gone') or self.env._('dikeluarkan'),
                            'move': move, 'private': some['private']})
        return changes

    def _adjust_table(self, changes):
        rows = Markup('').join(Markup('<tr><td>%s</td><td class="text-muted">%s</td><td><b>%s</b></td></tr>') % (c['label'], c['old'], c['new']) for c in changes)
        head = Markup('<tr><th>%s</th><th>%s</th><th>%s</th></tr>') % (self.env._('Isian'), self.env._('Diminta'), self.env._('Disetujui'))
        return Markup('<table class="table table-sm mb-0"><thead>%s</thead><tbody>%s</tbody></table>') % (head, rows) if changes else Markup('')

    # ------------------------------------------------------------------ menjaga
    @api.model
    def default_get(self, fields):
        return super().default_get([name for name in fields if name not in SYSTEM])

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get(name) for vals in vals_list for name in SYSTEM):
            raise AccessError(self.env._('Catatan yang diminta dan yang disetujui hanya diisi sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if SYSTEM.keys() & vals.keys():
                raise AccessError(self.env._('Catatan yang diminta dan yang disetujui hanya diisi sistem.'))
            if 'adjust_note' in vals and self.filtered(lambda rec: (rec.adjust_note or '') != (vals['adjust_note'] or '') and not rec._adjust_decider()):
                raise AccessError(self.env._('Catatan untuk pemohon hanya ditulis penyetuju yang sedang ditunggu.'))
        return super().write(vals)

    def _ai_write_denied(self, values):
        """Angka yang sedang diputuskan pengguna ini hanya diubah tangannya sendiri, bukan lewat usulan AI."""
        return self.env._('AI tidak mengubah angka yang sedang Anda putuskan. Ubah sendiri di layarnya, lalu setujui.') if any(rec._adjust_decider() for rec in self) else False

    def _adjust_freeze(self):
        """Bekukan isinya sebagai yang diminta. Dipanggil saat diajukan; permintaan lama dibekukan saat penyetuju pertama kali mengubahnya."""
        for rec in self:
            rec.sudo().write({'adjust_asked': rec._adjust_terms() or False, 'adjust_note': False, 'adjust_waiting': False, 'adjust_accepted': False, 'adjust_by_id': False})

    def _adjust_open(self):
        """Apakah pengguna sekarang boleh mengubah isinya sebagai penyetuju. Yang dibolehkan dibekukan dulu bila belum."""
        self.ensure_one()
        if not self._adjust_decider() or self._adjust_mode() == 'no':
            return False
        rec = self.sudo()
        if not rec.adjust_asked:
            self._adjust_freeze()
        elif rec.adjust_waiting or rec.adjust_accepted:     # diubah lagi sesudah dikirim ke pemohon: penerimaannya tidak berlaku
            self._adjust_close_activity()
            rec.write({'adjust_waiting': False, 'adjust_accepted': False})
        return True

    def _adjust_check(self, final=False):
        """Arah perubahannya sesuai pengaturan. `final`: sedang disetujui, jadi kenaikan wajib beralasan."""
        for rec in self:
            changes, mode = rec._adjust_diff(), rec._adjust_mode()
            if mode == 'free':      # jenis yang sejak dulu bebas dibetulkan penyetujunya
                continue
            raised = [change for change in changes if change['move'] == 'up']
            if changes and mode == 'no':
                raise UserError(self.env._('Di jenis persetujuan ini isinya tidak bisa diubah penyetuju. Setujui apa adanya, atau tolak dengan alasan.'))
            if raised and mode != 'any':
                raise UserError(self.env._('Yang disetujui tidak boleh lebih besar dari yang diminta: %s.', rec._adjust_text(raised)))
            if raised and final and not (rec.adjust_note or '').strip():
                raise UserError(self.env._('Nilainya dinaikkan dari yang diminta: %s. Tulis alasannya di “Catatan untuk Pemohon”.', rec._adjust_text(raised)))

    def _adjust_text(self, changes):
        """Satu baris untuk riwayat. Harga tidak disebut angkanya, karena riwayat dibaca lebih banyak orang."""
        return '; '.join(change['label'] if change['private'] else f"{change['label']} {change['old']} → {change['new']}" for change in changes)

    # ------------------------------------------------------------------ menyetujui
    def _adjust_hold(self):
        """Setujui dengan perubahan, tetapi pemohon harus menerimanya dulu. True bila persetujuannya ditunda sampai itu."""
        self.ensure_one()
        rec, owner = self.sudo(), self._adjust_owner()
        if rec.adjust_accepted or self._adjust_effect() != 'confirm' or not owner or owner == self.env.user:
            return False
        changes = self._adjust_diff()
        if not changes:
            return False
        if rec.adjust_waiting:      # sudah dikirim dan belum diubah lagi, jadi tidak dikabarkan dua kali
            return True
        rec.write({'adjust_waiting': True, 'adjust_by_id': self.env.uid})
        self._adjust_tell(self.env._('%s menyetujui dengan perubahan. Klik “Terima Perubahan” bila Anda setuju.', self.env.user.name), changes)
        if hasattr(rec, 'activity_schedule'):
            rec.activity_schedule('mail.mail_activity_data_todo', user_id=owner.id, summary=self.env._('Terima perubahan: %s', rec.display_name))
        return True

    def action_adjust_accept(self):
        """Pemohon menerima perubahannya, lalu persetujuannya dilanjutkan atas nama penyetujunya."""
        for rec in self:
            if not rec.adjust_waiting or rec._adjust_owner() != self.env.user:
                raise UserError(self.env._('Tidak ada perubahan yang menunggu Anda terima.'))
            decider = rec.sudo().adjust_by_id
            rec.sudo().write({'adjust_waiting': False, 'adjust_accepted': True})
            if hasattr(rec, 'message_post'):
                rec.sudo().message_post(body=self.env._('%s menerima perubahannya.', self.env.user.name), author_id=self.env.user.partner_id.id)
            rec._adjust_close_activity()
            rec.with_user(decider)._adjust_accept()
        return True

    def _adjust_close_activity(self):
        """Tugas menerima perubahan milik pemohon selesai."""
        if 'activity_ids' in self._fields:
            head = self.env._('Terima perubahan: %s', '')
            self.sudo().activity_ids.filtered(lambda a: (a.summary or '').startswith(head) and a.user_id in self.mapped(lambda rec: rec._adjust_owner())).unlink()

    def _adjust_done(self, actor=None):
        """Dipanggil setelah disetujui: catat perubahannya dan kabari pemohon. Mengembalikan perubahannya."""
        self.ensure_one()
        changes, actor = self._adjust_diff(), actor or self.env.user
        if not changes:
            return []
        owner, note = self._adjust_owner(), (self.adjust_note or '').strip()
        self.env['clickerp.approval.change'].sudo()._record(self, changes, actor, owner, note)
        self.sudo().write({'adjust_by_id': actor.id})
        if not self.sudo().adjust_accepted:     # yang sudah ia terima tidak dikabarkan dua kali
            self._adjust_tell(self.env._('Disetujui dengan perubahan oleh %s.', actor.name), changes, actor)
        return changes

    def _adjust_tell(self, head, changes, actor=None):
        rec, owner, actor = self.sudo(), self._adjust_owner(), actor or self.env.user
        body = Markup('<p>%s</p>%s') % (head, self._adjust_table([change for change in changes if not change['private']]))
        hidden = [change['label'] for change in changes if change['private']]
        if hidden:
            body += Markup('<p>%s</p>') % self.env._('Harganya juga disesuaikan: %s. Angkanya terbaca di dokumennya.', ', '.join(hidden))
        if (rec.adjust_note or '').strip():
            body += Markup('<p>%s</p>') % self.env._('Catatan: %s', rec.adjust_note)
        partners = (owner - actor).partner_id if not self._adjust_quiet else self.env['res.partner']
        if hasattr(rec, 'message_post'):
            rec.message_post(body=body, author_id=actor.partner_id.id, partner_ids=partners.ids, message_type='comment', subtype_xmlid='mail.mt_note')
        elif partners:
            partners.message_notify(body=body, subject=rec.display_name, author_id=actor.partner_id.id, partner_ids=partners.ids)


class ApprovalChange(models.Model):
    """Riwayat perubahan penyetuju untuk semua jenis persetujuan. Hanya ditulis sistem."""
    _name = 'clickerp.approval.change'
    _description = 'Perubahan Penyetuju'
    _order = 'id desc'
    _rec_name = 'label'

    res_model = fields.Char('Jenis Dokumen', index=True, readonly=True)
    res_id = fields.Many2oneReference('Dokumen', model_field='res_model', index=True, readonly=True)
    document = fields.Char('Nama Dokumen', readonly=True)
    kind = fields.Char('Jenis', compute='_compute_kind')
    label = fields.Char('Isian', readonly=True)
    asked = fields.Char('Diminta', readonly=True)
    approved = fields.Char('Disetujui', readonly=True)
    move = fields.Selection([('down', 'Dikurangi'), ('up', 'Dinaikkan'), ('other', 'Diganti')], 'Perubahan', readonly=True)
    private = fields.Boolean(readonly=True)
    note = fields.Char('Catatan', readonly=True)
    user_id = fields.Many2one('res.users', 'Penyetuju', readonly=True, index=True)
    owner_id = fields.Many2one('res.users', 'Pemohon', readonly=True, index=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)

    @api.depends('res_model')
    def _compute_kind(self):
        for change in self:
            change.kind = self.env['ir.model'].sudo()._get(change.res_model).name or change.res_model

    def _record(self, record, changes, actor, owner, note):
        # Dokumen aslinya yang dicatat, bukan permintaannya, supaya riwayat satu order atau kasbon terkumpul.
        source = record._linked_record() if record._name == 'clickerp.approval.request' else None
        source = record if source is None else source
        company = source.company_id if 'company_id' in source._fields else self.env.company
        return self.create([{'res_model': source._name, 'res_id': source.id, 'document': source.sudo().display_name, 'label': change['label'], 'asked': change['old'],
                             'approved': change['new'], 'move': change['move'], 'private': change['private'], 'note': note, 'user_id': actor.id, 'owner_id': owner[:1].id,
                             'company_id': (company or self.env.company).id} for change in changes])

    @api.model
    def _log(self, record, rows, actor, owner, note=''):
        """Untuk jenis yang punya kolom “Disetujui” sendiri. `rows`: [(isian, diminta, disetujui, arah)]."""
        changes = [{'label': label, 'old': asked, 'new': approved, 'move': move, 'private': False} for label, asked, approved, move in rows if asked != approved]
        return self.sudo()._record(record, changes, actor, owner, (note or '').strip()) if changes else self

    def action_open_document(self):
        self.ensure_one()
        if self.res_model not in self.env or not self.env[self.res_model].browse(self.res_id).exists():
            raise UserError(self.env._('Dokumennya sudah dihapus.'))
        return {'type': 'ir.actions.act_window', 'res_model': self.res_model, 'res_id': self.res_id, 'view_mode': 'form'}


class ApprovalItem(models.Model):
    """Isi transaksi yang boleh dibetulkan penyetuju dari permintaannya: baris order, nilai tertinggi, atau pembayaran dalam batch."""
    _name = 'clickerp.approval.item'
    _description = 'Isi yang Disetujui'
    _order = 'sequence, id'

    request_id = fields.Many2one('clickerp.approval.request', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    kind = fields.Selection([('line', 'Baris barang'), ('amount', 'Nilai'), ('pick', 'Dipilih')], required=True, default='line', readonly=True)
    name = fields.Char('Uraian', readonly=True)
    source_id = fields.Integer(readonly=True)      # rekaman asalnya, menurut jenis transaksinya
    uom_id = fields.Many2one('uom.uom', 'Satuan', readonly=True)
    currency_id = fields.Many2one('res.currency', readonly=True)
    discount = fields.Float('Diskon %', readonly=True)
    asked_qty = fields.Float('Jumlah Diminta', digits='Product Unit', readonly=True)
    ok_qty = fields.Float('Jumlah Disetujui', digits='Product Unit')
    asked_price = fields.Float('Harga Diminta', digits='Product Price', readonly=True)
    ok_price = fields.Float('Harga Disetujui', digits='Product Price')
    asked_date = fields.Date('Tanggal Diminta', readonly=True)
    ok_date = fields.Date('Tanggal Disetujui')
    asked_amount = fields.Monetary('Nilai Diminta', readonly=True)
    ok_amount = fields.Monetary('Nilai Disetujui')
    keep = fields.Boolean('Disetujui', default=True, help='Kosongkan untuk menundanya. Yang ditunda kembali menunggu, tidak dibatalkan.')
    subtotal = fields.Monetary('Subtotal Disetujui', compute='_compute_subtotal')
    hint = fields.Char('Perhatikan', readonly=True)

    DECIDER = {'line': {'ok_qty', 'ok_price', 'ok_date'}, 'amount': {'ok_amount'}, 'pick': {'keep'}}

    @api.depends('ok_qty', 'ok_price', 'discount')
    def _compute_subtotal(self):
        for item in self:
            item.subtotal = item.ok_qty * item.ok_price * (1 - item.discount / 100)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Isi yang disetujui disusun sistem dari transaksinya.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            for item in self:
                if set(vals) - self.DECIDER[item.kind]:
                    raise AccessError(self.env._('Yang diminta tidak bisa diubah. Isi kolom yang disetujui.'))
                if not item.request_id._adjust_open():
                    raise AccessError(self.env._('Yang disetujui hanya diubah penyetuju yang sedang ditunggu.'))
            if any(vals.get(name, 0) < 0 for name in ('ok_qty', 'ok_price', 'ok_amount')):
                raise UserError(self.env._('Yang disetujui tidak boleh negatif.'))
        result = super().write(vals)
        if not self.env.su:
            self.request_id._adjust_check()
        return result

    def unlink(self):
        if not self.env.su:
            raise AccessError(self.env._('Barisnya tidak dihapus. Isi jumlah yang disetujui dengan 0 untuk mengeluarkannya.'))
        return super().unlink()

    def _asked_terms(self):
        """Seperti `_terms`, menurut yang diminta."""
        self.ensure_one()
        asked = self.request_id.sudo().adjust_asked or {}
        return {key: value for key, value in asked.items() if key in (f'item{self.id}', f'item{self.id}p', f'item{self.id}d')}

    def _terms(self):
        self.ensure_one()
        _, env, key, out = self.env._, self.env, f'item{self._origin.id or self.id}', {}
        if self.kind == 'pick':
            return {key: {**term(env, self.name, True, text=formatLang(env, self.asked_amount, currency_obj=self.currency_id)), 'gone': _('ditunda')}} if self.keep else {}
        if self.kind == 'amount':
            return {key: term(env, self.name, self.ok_amount, 'amount', currency=self.currency_id)}
        dropped = bool(self.asked_qty and not self.ok_qty)     # harga dan tanggal barang yang dikeluarkan tidak perlu disebut lagi
        out[key] = term(env, self.name, self.ok_qty, 'number', text=_('dikeluarkan') if dropped else None, unit=self.uom_id.name or '')
        out[key + 'p'] = term(env, _('Harga %s', self.name), self.asked_price if dropped else self.ok_price, 'amount', currency=self.currency_id, private=True)
        if self.asked_date or self.ok_date:
            out[key + 'd'] = term(env, _('Tanggal %s', self.name), self.asked_date if dropped else self.ok_date, 'date')
        return out
