"""Jaminan tender: siapa memegangnya, sampai kapan berlaku, dan kapan boleh ditarik. Uangnya ada di money.py."""
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain
from odoo.tools import format_date

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS

_logger = logging.getLogger(__name__)
WRITE_DENIED_MODELS.update({'clickerp.tender.bond', 'clickerp.tender.bond.extension', 'clickerp.tender.bond.type', 'clickerp.tender.bond.rule'})
STATES = [('draft', 'Disiapkan'), ('active', 'Berlaku'), ('extended', 'Diperpanjang'), ('release', 'Boleh Ditarik'), ('returned', 'Dikembalikan'), ('claimed', 'Dicairkan Pemilik Pekerjaan'), ('expired', 'Habis Masa Berlaku')]
RUNNING = ('active', 'extended')
FINANCE, MANAGER = 'account.group_account_invoice', 'sales_team.group_sale_manager'
TODO = 'clickerp_tender_bond.activity_bond'
SYSTEM = {'state', 'name', 'company_id', 'release_reason', 'release_on', 'release_skip', 'reminded_key', 'reminded_on', 'returned_on', 'money_back_on', 'booked_account_id', 'move_ids', 'extension_ids', 'deposit_closed', 'state_trail', 'turn'}
FIXED = {'amount', 'currency_id', 'date_issue', 'date_end', 'claim_until', 'form', 'deposit', 'fee', 'partner_id'}      # setelah berlaku, dibetulkan Keuangan atau manajer


class TenderBond(models.Model):
    _name = 'clickerp.tender.bond'
    _description = 'Jaminan Tender'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_end, id desc'
    _check_company_auto = True

    name = fields.Char('Nomor Catatan', default='/', readonly=True, copy=False)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, index=True)
    kind_id = fields.Many2one('clickerp.tender.bond.type', 'Jenis', required=True, tracking=True, ondelete='restrict', default=lambda s: s.env['clickerp.tender.bond.type'].search([], limit=1))
    form = fields.Selection([('bank', 'Bank garansi'), ('surety', 'Surety bond atau asuransi'), ('cash', 'Uang tunai atau transfer'), ('other', 'Lainnya')], 'Bentuk', default='bank', required=True, tracking=True)
    project_id = fields.Many2one('clickerp.market.project', 'Proyek Pasar', index='btree_not_null', ondelete='restrict', check_company=True)
    lead_id = fields.Many2one('crm.lead', 'Peluang', index='btree_not_null', ondelete='restrict', check_company=True)
    order_id = fields.Many2one('sale.order', 'Pesanan', index='btree_not_null', ondelete='restrict', check_company=True)
    partner_id = fields.Many2one('res.partner', 'Pemilik Pekerjaan', compute='_compute_partner_id', store=True, readonly=False, required=True, precompute=True, tracking=True, index=True, ondelete='restrict', help='Penerima jaminannya.')
    issuer_id = fields.Many2one('res.partner', 'Penerbit', tracking=True, ondelete='restrict', help='Bank atau perusahaan asuransi yang menerbitkannya.')
    number = fields.Char('Nomor Jaminan', tracking=True, copy=False)
    currency_id = fields.Many2one('res.currency', 'Mata Uang', required=True, default=lambda s: s.env.company.currency_id)
    base_amount = fields.Monetary('Nilai Pekerjaan', compute='_compute_base_amount', compute_sudo=True, help='Dari pesanan, proyek, atau peluangnya.')
    percent = fields.Float('Persentase (%)', digits=(16, 4), compute='_compute_percent', store=True, readonly=False, precompute=True)
    amount = fields.Monetary('Nilai Jaminan', compute='_compute_amount', store=True, readonly=False, precompute=True, tracking=True, help='Terisi dari persentase dan nilai pekerjaannya. Boleh diketik.')
    date_issue = fields.Date('Tanggal Terbit', default=lambda s: s.env.company._clickerp_local_day(), tracking=True, copy=False)
    date_end = fields.Date('Berlaku Sampai', tracking=True, copy=False, index='btree_not_null')
    claim_until = fields.Date('Batas Klaim', tracking=True, copy=False, help='Pemilik pekerjaan masih bisa mencairkannya sampai tanggal ini. Kosong berarti sama dengan masa berlakunya.')
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', required=True, default=lambda s: s.env.user, tracking=True, index=True, domain="[('share', '=', False)]")
    note = fields.Text('Catatan')
    file_ids = fields.Many2many('ir.attachment', 'clickerp_tender_bond_file', string='Berkas', copy=False, help='Pindaian jaminannya.')
    state = fields.Selection(STATES, 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True)
    extension_ids = fields.One2many('clickerp.tender.bond.extension', 'bond_id', 'Riwayat Perpanjangan', readonly=True)
    release_reason = fields.Char('Boleh Ditarik Karena', readonly=True, copy=False)
    release_on = fields.Date('Boleh Ditarik Sejak', readonly=True, copy=False)
    release_skip = fields.Text(readonly=True, copy=False)       # sebab yang sudah dibantah orang, satu per baris; tidak dipakai lagi
    state_trail = fields.Char(readonly=True, copy=False)        # status yang dilewati sejak terakhir berlaku, untuk Kembalikan Status
    turn = fields.Integer(readonly=True, copy=False)
    returned_on = fields.Date('Dikembalikan Tanggal', readonly=True, copy=False)
    reminded_key = fields.Char(readonly=True, copy=False)
    reminded_on = fields.Date(readonly=True, copy=False)
    days_left = fields.Integer('Sisa (hari)', compute='_compute_days_left')
    may_edit = fields.Boolean(compute='_compute_may_edit')
    may_fix = fields.Boolean(compute='_compute_may_edit')

    _dates = models.Constraint('CHECK(date_end IS NULL OR date_issue IS NULL OR date_end >= date_issue)', 'Masa berlakunya tidak boleh berakhir sebelum tanggal terbit.')
    _claim = models.Constraint('CHECK(claim_until IS NULL OR date_end IS NULL OR claim_until >= date_end)', 'Batas klaim tidak boleh sebelum masa berlakunya habis.')
    _amounts = models.Constraint('CHECK(percent BETWEEN 0 AND 100)', 'Persentasenya antara 0 dan 100.')

    # ------------------------------------------------------------------ terisi sendiri
    @api.depends('order_id', 'lead_id', 'project_id')
    def _compute_partner_id(self):
        for bond in self:
            source = bond.sudo()
            bond.partner_id = bond.partner_id or source.order_id.partner_id.commercial_partner_id or source.project_id.end_user_id or source.lead_id.partner_id.commercial_partner_id

    @api.depends('order_id.amount_total', 'order_id.amount_untaxed', 'project_id.value_total', 'lead_id.expected_revenue', 'currency_id', 'company_id')
    def _compute_base_amount(self):
        for bond in self:
            order, company = bond.order_id, bond.company_id or self.env.company
            rule = self.env['clickerp.tender.bond.rule'].search([('company_id', '=', company.id)], limit=1)
            value, currency = (order.amount_untaxed if rule.base_tax == 'untaxed' else order.amount_total, order.currency_id) if order else (bond.project_id.value_total or bond.lead_id.expected_revenue, company.currency_id)
            bond.base_amount = currency._convert(value, bond.currency_id or company.currency_id, company, bond.date_issue or company._clickerp_local_day()) if value else 0

    @api.depends('kind_id')
    def _compute_percent(self):
        for bond in self:
            if bond.state == 'draft':
                bond.percent = bond.kind_id.percent

    @api.depends('percent', 'order_id', 'project_id', 'lead_id', 'currency_id')
    def _compute_amount(self):
        """Hanya selama disiapkan. Nilai pekerjaan yang berubah kemudian tidak mengubah jaminan yang sudah terbit."""
        for bond in self:
            if bond.state == 'draft' and bond.percent and bond.base_amount:
                bond.amount = bond.currency_id.round(bond.base_amount * bond.percent / 100)

    @api.depends('name', 'kind_id', 'partner_id')
    def _compute_display_name(self):
        for bond in self:
            bond.display_name = f'{bond.kind_id.name} · {bond.partner_id.sudo().name}' if bond.kind_id and bond.partner_id else bond.name

    @api.depends('date_end', 'state')
    def _compute_days_left(self):
        for bond in self:
            bond.days_left = (bond.date_end - bond.company_id._clickerp_local_day()).days if bond.date_end and bond.state in ('draft', *RUNNING) else 0

    @api.depends_context('uid')
    def _compute_may_edit(self):
        fixer = self._is_fixer()
        for bond in self:
            bond.may_edit = not bond._origin.id or bond._origin.has_access('write')
            bond.may_fix = bond.may_edit and fixer

    def _is_fixer(self):
        return self.env.su or self.env.user.has_group(FINANCE) or self.env.user.has_group(MANAGER)

    # ------------------------------------------------------------------ simpan
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not self.env.su:
                vals.update({**dict.fromkeys(SYSTEM - {'company_id', 'name', 'move_ids', 'extension_ids'}, False), 'name': '/', 'state': 'draft'})     # ditulis tegas, supaya isian bawaan dari layar lain tidak terpakai
                for name in ('move_ids', 'extension_ids'):
                    vals.pop(name, None)
            company = self.env['res.company'].browse(vals.get('company_id')) or self.env.company
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].sudo().with_company(company).next_by_code('clickerp.tender.bond') or '/'
        bonds = super().create(vals_list)
        bonds._own_files()
        return bonds

    def write(self, vals):
        if not self.env.su:
            if SYSTEM & set(vals):
                raise AccessError(self.env._('Status dan riwayat jaminan berubah lewat tombolnya.'))
            if FIXED & set(vals) and not self._is_fixer() and self.filtered(lambda b: b.state != 'draft'):
                raise UserError(self.env._('Jaminannya sudah berlaku. Klik “Perpanjang” untuk masa berlaku baru, atau minta Keuangan atau Manajer Penjualan membetulkan isinya.'))
        if 'date_end' in vals and not vals['date_end'] and self.filtered(lambda b: b.state != 'draft'):
            raise UserError(self.env._('Isi masa berlakunya. Jaminan yang sudah berlaku harus punya tanggal akhir, supaya bisa diingatkan.'))
        before = {bond: bond._owner() for bond in self.sudo()} if 'user_id' in vals else {}
        res = super().write(vals)
        if 'file_ids' in vals:
            self._own_files()
        for bond, old in before.items():
            bond.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref(TODO) and a.user_id == old).user_id = bond._owner()
        if 'date_end' in vals:
            self.sudo()._forget()
            super(TenderBond, self.sudo()).write({'reminded_key': False})
        return res

    def _own_files(self):
        """Berkasnya mengikuti hak jaminannya, bukan hanya milik pengunggahnya."""
        for bond in self:
            bond._own_loose(bond.sudo().file_ids)

    def _own_loose(self, files):
        """Hanya berkas yang baru diunggah orang ini sendiri. Lampiran milik dokumen lain tidak bisa diambil alih."""
        loose = files.sudo().filtered(lambda f: not f.res_id and f.create_uid == self.env.user)
        loose.write({'res_model': self._name, 'res_id': self.id})
        return loose

    @api.ondelete(at_uninstall=False)
    def _unlink_draft(self):
        if self.filtered(lambda b: b.state != 'draft' or b.sudo().move_ids.filtered(lambda m: m.state == 'posted')):
            raise UserError(self.env._('Jaminan yang sudah berlaku atau sudah dibukukan tidak dihapus.'))

    @api.constrains('state', 'date_end')
    def _check_end(self):
        if self.filtered(lambda b: b.state != 'draft' and not b.date_end):
            raise ValidationError(self.env._('Jaminan yang sudah berlaku harus punya tanggal akhir.'))

    @api.constrains('amount', 'deposit', 'fee')
    def _check_amounts(self):
        if any(min(b.amount, b.deposit, b.fee) < 0 for b in self):
            raise ValidationError(self.env._('Nilainya tidak boleh negatif.'))

    # ------------------------------------------------------------------ tombol
    def _locked(self, *states):
        self.ensure_one()
        self.check_access('write')
        self._turn()
        if self.state not in states:
            raise UserError(self.env._('Jaminan ini berstatus %s. Muat ulang halamannya.', dict(STATES)[self.state]))
        return self.sudo()

    def _turn(self):
        """Kunci saja tidak cukup: proses yang datang belakangan masih membaca keadaan lama. Barisnya ditulis, supaya proses itu diulang dengan data terbaru."""
        bond = self.sudo()
        bond.lock_for_update()
        self.env.flush_all()
        self.env.invalidate_all()
        bond.turn += 1
        self.env.flush_all()

    def _go(self, state, **vals):
        self.write({**vals, 'state': state, 'state_trail': ','.join(filter(None, [self.state_trail, self.state]))})

    def _skip(self, reason):
        return '\n'.join(dict.fromkeys(filter(None, [*(self.release_skip or '').split('\n'), reason])))

    def _ready_to_run(self):
        missing = [self._fields[name]._description_string(self.env) for name in ('amount', 'date_issue', 'date_end') if not self[name]]
        if self.form in ('bank', 'surety'):
            missing += [self._fields[name]._description_string(self.env) for name in ('issuer_id', 'number') if not self[name]]
        if missing:
            raise UserError(self.env._('Lengkapi dulu: %s.', ', '.join(missing)))

    def action_activate(self):
        bond = self._locked('draft')
        bond._ready_to_run()
        bond.state = 'active'
        bond._watch()
        return True

    def action_extend(self):
        self._locked(*RUNNING, 'expired', 'release')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Perpanjang Jaminan'), 'res_model': 'clickerp.tender.bond.extend', 'views': [(False, 'form')], 'target': 'new', 'context': {'default_bond_id': self.id}}

    def _extend(self, vals):
        """Tanggal lamanya tetap tersimpan di riwayat."""
        bond = self._locked(*RUNNING, 'expired', 'release')
        if vals['date_new'] <= bond.date_end:
            raise UserError(self.env._('Pilih tanggal sesudah %s.', format_date(self.env, bond.date_end)))
        files = self._own_loose(self.env['ir.attachment'].browse(vals.pop('files', [])).exists())
        row = self.env['clickerp.tender.bond.extension'].sudo().create({**vals, 'bond_id': bond.id, 'date_old': bond.date_end, 'number_old': bond.number, 'file_ids': [(6, 0, files.ids)]})
        bond.write({'state': 'extended', 'date_end': row.date_new, 'claim_until': row.claim_until, 'number': row.number or bond.number, 'release_skip': bond._skip(bond.release_reason), 'release_reason': False, 'release_on': False, 'state_trail': False,
                    'file_ids': [(4, f.id) for f in row.file_ids]})
        self.message_post(body=self.env._('Diperpanjang dari %(a)s sampai %(b)s.', a=format_date(self.env, row.date_old), b=format_date(self.env, row.date_new)))
        return True

    def action_release(self):
        bond = self._locked(*RUNNING, 'expired')
        bond._to_release(self.env._('Ditandai %s', self.env.user.name))
        return True

    def _to_release(self, reason):
        self.ensure_one()
        self._go('release', release_reason=reason, release_on=self.company_id._clickerp_local_day())
        self._remind_release()

    def _remind_release(self):
        reason = self.release_reason
        self._remind(f'release:{self.release_on}', self.env._('Tarik %(k)s dari %(p)s', k=self.kind_id.name, p=self.partner_id.name), self._release_note(reason))

    def _release_note(self, reason):
        text = self.env._('%s. Minta kembali jaminan aslinya, lalu klik “Sudah Dikembalikan”.', reason)
        return f'{text} {self.env._("Uang yang belum kembali: %s.", self.company_id.currency_id.format(self.held))}' if self.held else text

    def action_returned(self):
        bond = self._locked(*RUNNING, 'release', 'expired')
        bond._go('returned', returned_on=bond.company_id._clickerp_local_day())
        bond._forget()
        bond._remind_left()
        return True

    def _left(self):
        """Yang masih harus dikerjakan Keuangan setelah jaminannya selesai: (ringkasan, penjelasan), atau None."""
        _ = self.env._
        if self.held and self.state == 'claimed':
            return _('Catat kerugian jaminan di %s', self.partner_id.name), _('Jaminannya dicairkan. Siapkan jurnal kerugiannya.')
        if self.held:
            return _('Uang jaminan dari %s belum kembali', self.partner_id.name), _('Jaminannya sudah dikembalikan. Pastikan uangnya masuk, lalu siapkan jurnalnya.')
        if self.to_book and self.env['clickerp.tender.bond.rule']._for(self.company_id).sudo().journal_id:      # hanya bagi yang memang membukukannya lewat sini
            return _('Biaya jaminan untuk %s belum dibukukan', self.partner_id.name), _('Jaminannya sudah selesai. Klik “Siapkan Jurnal Setoran”.')

    def _remind_left(self, again=False):
        if left := self._left():
            self._remind(f'{"again" if again else "left"}:{self.state}:{self.company_id._clickerp_local_day()}', *left)

    def action_claimed(self):
        bond = self._locked(*RUNNING, 'release', 'expired')
        bond._go('claimed')
        bond._forget()
        bond._remind_left()
        person = bond._finance()
        self.message_post(body=self.env._('Jaminannya dicairkan pemilik pekerjaan.'), partner_ids=(bond._owner() | person).partner_id.ids)
        return True

    def action_undo(self):
        """Salah klik, atau sebabnya ternyata keliru. Sebab yang sama tidak menandainya lagi."""
        if not self._is_fixer():
            raise AccessError(self.env._('Dibatalkan oleh Manajer Penjualan atau Keuangan.'))
        bond = self._locked('release', 'returned', 'claimed')
        closing = bond._live('back', 'claim')
        if closing.filtered(lambda m: m.state == 'draft') or not bond.company_id.currency_id.is_zero(sum(closing.line_ids.filtered(lambda l: l.account_id == bond.booked_account_id).mapped('balance'))):
            raise UserError(self.env._('Jurnal pengembaliannya sudah disiapkan. Batalkan, hapus, atau balik jurnal itu dulu.'))
        trail = (bond.state_trail or '').split(',')
        before = trail.pop() or ('extended' if bond.extension_ids else 'active')
        alive = bond.date_end >= bond.company_id._clickerp_local_day()
        if before in RUNNING and not alive:
            before = 'expired'
        elif before == 'expired' and alive:
            before = 'extended' if bond.extension_ids else 'active'
        vals = {'state': before, 'state_trail': ','.join(trail) or False, 'reminded_key': False}
        if bond.state == 'release':
            vals.update(release_skip=bond._skip(bond.release_reason), release_reason=False, release_on=False)
        elif bond.state == 'returned':
            vals.update(returned_on=False, money_back_on=False, deposit_closed=0)
        bond._forget()
        bond.write(vals)
        if before == 'release':
            bond._remind_release()
        elif before == 'expired':
            bond._remind_expired()
        else:
            bond._watch()       # pengingatnya langsung mengikuti keadaannya sekarang
        self.message_post(body=self.env._('Status sebelumnya dikembalikan.'))
        return True

    # ------------------------------------------------------------------ kapan boleh ditarik
    def _release_cause(self):
        """Sebab yang terbaca dari proyek, peluang, atau pesanannya; kosong bila belum boleh."""
        self.ensure_one()
        order, lead, project, on = self.order_id, self.lead_id, self.project_id, self.kind_id.release_on
        while project.merged_into_id:
            project = project.merged_into_id
        if order.state == 'cancel':
            return self.env._('Pesanan %s batal', order.name)
        if project.stage == 'cancelled':
            return self.env._('Proyek %s batal', project.code)
        if not order and lead.won_status == 'lost':
            return self.env._('Peluangnya tidak didapat')
        if on == 'decided':
            if project.stage in ('awarded', 'execution', 'fulfilled', 'closed'):
                return self.env._('Pemenang tendernya sudah ada')
            if order.state == 'sale' or lead.won_status == 'won':
                return self.env._('Tendernya sudah diputuskan')
        if on == 'done':
            if order.state == 'sale' and order.delivery_status == 'full':
                return self.env._('Semua barang %s sudah terkirim', order.name)
            if not order and project.stage in ('fulfilled', 'closed'):
                return self.env._('Pekerjaan proyek %s sudah selesai', project.code)
        return False

    # ------------------------------------------------------------------ pengingat
    def _owner(self):
        self.ensure_one()
        user = self.user_id
        if user.active and not user.share:
            return user
        return user.sale_team_id.user_id.filtered('active') or self._first_of(MANAGER)

    def _first_of(self, group):
        """Anggota grup di perusahaan ini; administrator paling akhir."""
        return self.env.ref(group).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and self.company_id in u.company_ids).sorted(lambda u: (u.has_group('base.group_system'), u.id))[:1]

    def _finance(self):
        chosen = self.env['clickerp.tender.bond.rule']._for(self.company_id).finance_user_id
        return chosen if chosen.active else self._first_of('account.group_account_manager') or self._first_of(FINANCE)

    def _forget(self):
        self.activity_unlink([TODO])

    def _remind(self, key, summary, note=False, day=None):
        """Satu kegiatan per orang untuk tiap kejadian. Yang lama diganti, dan yang sudah ditutup orangnya tidak dibuat lagi."""
        self.ensure_one()
        if self.reminded_key == key:
            return
        self._forget()
        today = self.company_id._clickerp_local_day()
        for person in self._owner() | self._finance():
            if self.with_user(person).with_context(allowed_company_ids=self.company_id.ids).has_access('read'):
                self.activity_schedule(TODO, day or today, summary=summary, note=note, user_id=person.id)
        self.write({'reminded_key': key, 'reminded_on': today})

    def _remind_expired(self):
        self._remind(f'expired:{self.date_end}', self.env._('%(k)s untuk %(p)s sudah habis masa berlakunya', k=self.kind_id.name, p=self.partner_id.name),
                     self.env._('Masih diperlukan? Klik “Perpanjang”. Bila tidak, minta kembali jaminannya beserta uangnya.'))

    def _watch(self):
        """Yang diperiksa setiap hari untuk satu jaminan."""
        self.ensure_one()
        rule, today, _ = self.env['clickerp.tender.bond.rule']._for(self.company_id), self.company_id._clickerp_local_day(), self.env._
        cause = rule.auto_release and self.state in (*RUNNING, 'expired') and self._release_cause()
        if cause and cause not in (self.release_skip or '').split('\n'):
            self._to_release(cause)
        elif self.state in RUNNING and self.date_end < today:
            self._go('expired')
            self._remind_expired()
        elif self.state in RUNNING:
            left = (self.date_end - today).days
            step = 'last' if left <= rule.remind_last else 'first' if left <= rule.remind_first else False
            if step:
                self._remind(f'{step}:{self.date_end}', _('%(k)s untuk %(p)s berlaku sampai %(d)s', k=self.kind_id.name, p=self.partner_id.name, d=format_date(self.env, self.date_end)),
                             _('Perpanjang sebelum habis bila pekerjaannya belum selesai, atau tandai boleh ditarik.'), day=self.date_end - timedelta(days=min(left, rule.remind_last)))
        elif self.state in ('returned', 'claimed') and not self.reminded_on:
            self._remind_left()
        elif (self.state in ('release', 'expired') or self._left()) and rule.remind_again and not self.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref(TODO)) \
                and self.reminded_on and self.reminded_on + timedelta(days=rule.remind_again) <= today and today > (self.claim_until or self.date_end if self.state == 'expired' else self.reminded_on):
            if self.state in ('returned', 'claimed'):
                self._remind_left(again=True)
                return
            self._remind(f'again:{today}', _('Uang jaminan dari %s belum kembali', self.partner_id.name) if self.held else _('Jaminan dari %s belum ditarik', self.partner_id.name),
                         self._release_note(self.release_reason or dict(STATES)[self.state]))

    @api.model
    def _cron_watch(self):
        """Satu jaminan yang bermasalah tidak menahan yang lain."""
        bonds = self.sudo().search(Domain('state', 'in', (*RUNNING, 'release', 'expired')) | Domain('state', 'in', ('returned', 'claimed')) & (Domain('held', '>', 0) | Domain('to_book', '=', True)))
        for number, bond in enumerate(bonds, 1):
            try:
                with self.env.cr.savepoint():
                    bond.with_company(bond.company_id)._watch()
            except Exception:
                _logger.exception('Jaminan %s tidak bisa diperiksa', bond.id)
            if self.env.context.get('ir_cron_progress_id'):
                self.env['ir.cron']._commit_progress(1, remaining=len(bonds) - number)


class BondExtension(models.Model):
    _name = 'clickerp.tender.bond.extension'
    _description = 'Perpanjangan Jaminan'
    _order = 'id desc'

    bond_id = fields.Many2one('clickerp.tender.bond', 'Jaminan', required=True, index=True, ondelete='cascade')
    currency_id = fields.Many2one(related='bond_id.currency_id')
    date_old = fields.Date('Semula Sampai')
    date_new = fields.Date('Menjadi Sampai', required=True)
    claim_until = fields.Date('Batas Klaim')
    number_old = fields.Char('Nomor Semula')
    number = fields.Char('Nomor Baru')
    fee = fields.Monetary('Biaya Provisi')
    deposit = fields.Monetary('Tambahan Setoran')
    note = fields.Char('Catatan')
    file_ids = fields.Many2many('ir.attachment', 'clickerp_tender_bond_extension_file', string='Berkas')
