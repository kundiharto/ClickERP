"""Pergantian PJ pelanggan: diajukan dengan alasan, diputuskan orang yang tidak berkepentingan, lalu dijalankan sekaligus."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .control import APPROVER

REASONS = [('customer', 'Permintaan pelanggan'), ('sales', 'Permintaan sales'), ('service', 'Pelanggan kurang dilayani'), ('sla', 'Respons terlambat berulang'),
           ('overload', 'PJ kelebihan beban'), ('resign', 'PJ keluar kerja'), ('reassign', 'PJ pindah tugas'), ('territory', 'Pembagian wilayah'),
           ('conflict', 'Dua sales mengaku PJ'), ('management', 'Keputusan manajemen')]
ADVICE = [('priority', 'Permintaan pelanggan, dahulukan'), ('conflict', 'Ada pengajuan lain untuk pelanggan ini'), ('protected', 'Masih terlindungi, periksa alasannya'),
          ('recommended', 'Disarankan pindah'), ('open', 'Masih ada pekerjaan berjalan')]
STATES = [('pending', 'Menunggu Keputusan'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'), ('cancelled', 'Dibatalkan')]
DECIDER = {'ok_owner_id', 'move_open', 'decision_note'}
CHATTER = {'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id'}


class CustomerTransfer(models.Model):
    _name = 'clickerp.customer.transfer'
    _description = 'Pergantian PJ Pelanggan'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'pi.sourcing.approvable']
    _order = 'id desc'

    partner_id = fields.Many2one('res.partner', 'Pelanggan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True)
    submitter_id = fields.Many2one(string='Pemohon')
    old_owner_id = fields.Many2one('res.users', 'PJ Sekarang', readonly=True, ondelete='restrict')
    new_owner_id = fields.Many2one('res.users', 'PJ yang Diusulkan', required=True, readonly=True, ondelete='restrict')
    ok_owner_id = fields.Many2one('res.users', 'PJ yang Ditetapkan', required=True, domain="[('share', '=', False)]", ondelete='restrict', tracking=True, help='Terisi usulannya. Penyetuju boleh memilih orang lain.')
    move_open = fields.Boolean('Pekerjaan Terbuka Ikut Pindah', default=True, help='Peluang, Inquiry, dan penawaran yang belum selesai ikut berganti PJ. Pesanan dan faktur tetap atas nama lama.')
    reason_code = fields.Selection(REASONS, 'Sebab', required=True, readonly=True)
    reason_note = fields.Text('Penjelasan', readonly=True)
    refuse_old = fields.Boolean('Tidak Ingin Dilayani PJ Lama', readonly=True)
    refuse_added = fields.Boolean(readonly=True)       # tandanya dipasang pengajuan ini, jadi ikut dicabut bila pengajuannya gugur
    advice = fields.Selection(ADVICE, 'Saran', readonly=True)
    evidence = fields.Text('Dasarnya', readonly=True, help='Keadaan pelanggan saat diajukan.')
    direct = fields.Boolean('Diputuskan Langsung', readonly=True, help='Penyetuju menggantinya sendiri dengan alasan, tanpa pengajuan terpisah.')
    state = fields.Selection(STATES, 'Status', default='pending', required=True, readonly=True, index=True, tracking=True)
    decision_note = fields.Text('Catatan Keputusan')
    can_decide = fields.Boolean(compute='_compute_can_decide')

    @api.depends('partner_id', 'new_owner_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.partner_id.sudo().name or "-"} → {(rec.ok_owner_id or rec.new_owner_id).sudo().name or "-"}'

    @api.depends_context('uid')
    @api.depends('state', 'approval_request_id.approver_ids.status')
    def _compute_can_decide(self):
        for rec in self:
            waiting = rec.sudo().approval_request_id.approver_ids.filtered(lambda a: a.status == 'pending').user_id
            rec.can_decide = rec.state == 'pending' and self.env.user in waiting

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Pengajuan dibuat dari tombol “Ganti PJ” di kontak pelanggan.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if set(vals) - DECIDER - CHATTER:
                raise AccessError(self.env._('Isi pengajuan tidak dapat diubah. Tarik, lalu ajukan lagi.'))
            if DECIDER & set(vals) and self.filtered(lambda r: not r.can_decide):
                raise AccessError(self.env._('Hanya penyetuju yang sedang ditunggu yang dapat mengubahnya.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Riwayat pergantian PJ tidak dapat dihapus.'))

    # ------------------------------------------------------------------ mengajukan
    @api.model
    def _start(self, partners, new_owner, reason_code, note, refuse_old=False, move_open=True):
        """Penyetuju yang tidak berkepentingan langsung menggantinya. Selain itu dibuat pengajuan per pelanggan."""
        partners, note, today = partners.commercial_partner_id, (note or '').strip(), {}
        partners.check_access('read')
        if not partners:
            raise UserError(self.env._('Pilih pelanggannya.'))
        if not note:
            raise UserError(self.env._('Tulis penjelasannya.'))
        if new_owner.share or not new_owner.active:
            raise UserError(self.env._('PJ baru harus karyawan yang akunnya aktif.'))
        self.env.cr.execute('SELECT id FROM res_partner WHERE id = ANY(%s) ORDER BY id FOR UPDATE', [partners.ids])
        same = partners.sudo().filtered(lambda p: p.user_id == new_owner)
        if same:
            raise UserError(self.env._('%(who)s sudah menjadi PJ %(what)s.', who=new_owner.name, what=same[0].name))
        free = partners.filtered(lambda p: not p._owner_needs_decision())
        waiting = self.sudo().search([('partner_id', 'in', partners.ids), ('state', '=', 'pending')])
        mine = waiting.filtered(lambda t: t.submitter_id == self.env.user)
        if mine:
            raise UserError(self.env._('Pengajuan Anda untuk %s masih menunggu keputusan.', mine[0].partner_id.name))
        judge = self.env.user.has_group(APPROVER) and new_owner != self.env.user
        made = self.browse()
        for partner in partners:
            company = partner.sudo()._owner_companies()[:1]
            old = partner.sudo().user_id
            direct = partner in free or judge and old != self.env.user
            advice, evidence = self._advise(partner, company, old, new_owner, reason_code, waiting.filtered(lambda t, p=partner: t.partner_id == p))
            transfer = internal(self.sudo()).create({
                'partner_id': partner.id, 'company_id': company.id, 'submitter_id': self.env.uid, 'old_owner_id': old.id, 'new_owner_id': new_owner.id, 'ok_owner_id': new_owner.id,
                'move_open': move_open, 'reason_code': reason_code, 'reason_note': note, 'refuse_old': refuse_old, 'refuse_added': refuse_old and bool(old) and old not in partner.sudo().owner_refused_ids, 'advice': advice, 'evidence': evidence, 'direct': direct})
            made += transfer
            if refuse_old and old:      # berlaku sejak diminta, tidak menunggu keputusan
                partner.sudo().owner_refused_ids = [(4, old.id)]
            if direct:
                transfer._run(self.env.user)
                for other in waiting.filtered(lambda t, p=partner: t.partner_id == p):
                    other.approval_request_id._supersede(self.env._('PJ-nya sudah diganti langsung oleh %s.', self.env.user.name))
                    other._on_cancelled(other.approval_request_id)
            else:
                transfer.with_env(self.env)._submit_approval()
                transfer._tell_old()
        return made.with_env(self.env)

    @api.model
    def _advise(self, partner, company, old, new, reason, waiting):
        """(saran, dasarnya). Dihitung dari catatan yang ada; penyetuju tetap memutuskan."""
        env, _ = self.env(su=True), self.env._
        day = lambda value: format_date(self.env, value, date_format='d MMM y')
        live = env['clickerp.customer.protection'].union(*(env['clickerp.customer.protection']._live_for(partner, c).get(partner.id, env['clickerp.customer.protection'])
                                                           for c in partner.sudo()._owner_companies())).sorted('date_to', reverse=True)
        mine = [('partner_id.commercial_partner_id', '=', partner.id)]
        quotes = env['sale.order'].search_count([*mine, ('company_id', '=', company.id), ('state', '=', 'sent')])
        leads = env['crm.lead'].search_count([*mine, ('won_status', '=', 'pending')])
        bill = env['account.move'].search([('commercial_partner_id', '=', partner.id), ('company_id', '=', company.id), ('move_type', '=', 'out_invoice'), ('state', '=', 'posted')], order='invoice_date desc', limit=1)
        held = lambda user: env['res.partner'].search_count([('user_id', '=', user.id), ('parent_id', '=', False), ('customer_rank', '>', 0)])
        lines = [_('Terlindungi %s.', live._text()) if live else _('Tidak sedang terlindungi.'),
                 _('Penawaran menunggu jawaban: %(q)s. Peluang terbuka: %(l)s.', q=quotes, l=leads),
                 _('Faktur terakhir: %s.', day(bill.invoice_date)) if bill else _('Belum pernah ditagih.'),
                 _('Pelanggan yang dipegang %(name)s sekarang: %(n)s.', name=new.name, n=held(new))]
        if old and not old.active:
            lines.append(_('Akun %s sudah tidak aktif.', old.name))
        if waiting:
            lines.append(_('Juga diajukan oleh %s.', ', '.join(waiting.submitter_id.mapped('name'))))
        advice = 'priority' if reason == 'customer' else 'conflict' if waiting or reason == 'conflict' else 'recommended' if not old or not old.active else \
            'protected' if live else 'open' if quotes or leads else 'recommended'
        return advice, '\n'.join(lines)

    def _tell_old(self):
        self.ensure_one()
        if self.old_owner_id.active and self.old_owner_id != self.submitter_id:
            text = self.env._('Pelanggan meminta dilayani orang lain. Jangan hubungi dulu sampai ada keputusan.') if self.refuse_old else \
                self.env._('%s mengajukan pergantian PJ pelanggan ini. Anda tetap melayaninya sampai ada keputusan.', self.submitter_id.name)
            self.sudo().message_post(body=text, partner_ids=self.old_owner_id.partner_id.ids)

    # ------------------------------------------------------------------ kait persetujuan
    def _approval_group(self):
        return APPROVER

    def _approval_category(self):
        return 'clickerp_customer_protection.category_owner'

    def _approval_pending_state(self):
        return 'pending'

    def _approval_missing_approver_message(self):
        return self.env._('Belum ada penyetuju yang tidak berkepentingan. Tunjuk orangnya di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan.')

    def _involved(self):
        return self.old_owner_id | self.new_owner_id | self.submitter_id

    def _submit_approval(self, only=None):
        able = self.env.ref(APPROVER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and self.company_id in u.company_ids) - self.sudo()._involved()
        leader = self.old_owner_id.sudo().sale_team_id.user_id
        if leader in able and self.env['clickerp.sale.control'].sudo()._protection(self.company_id).owner_by_leader:
            able = leader
        return super()._submit_approval(only=able if only is None else able & only)

    def _on_approved(self, request, actor):
        if actor in (self.old_owner_id, self.ok_owner_id):
            raise UserError(self.env._('Anda PJ lama atau calon PJ-nya, jadi keputusannya harus diambil orang lain.'))
        if self.partner_id.sudo().user_id != self.old_owner_id:
            raise UserError(self.env._('PJ pelanggan ini sudah berganti sejak diajukan. Tolak pengajuan ini, lalu ajukan lagi bila perlu.'))
        self.env['clickerp.approval.change']._log(self, [(self.env._('PJ Pelanggan'), self.new_owner_id.name, self.ok_owner_id.name, 'other')], actor, self.submitter_id, self.decision_note)
        self._run(actor, request)

    def _run(self, actor, request=None):
        """Mengganti PJ, mencatat keputusannya, dan mengabari semua pihak dalam satu transaksi."""
        self.ensure_one()
        rec, _ = internal(self.sudo()), self.env._
        if not rec.ok_owner_id.active or rec.ok_owner_id.share:
            raise UserError(_('Pilih PJ yang akunnya masih aktif.'))
        rec.write({'state': 'approved', 'approved_by': actor.id, 'approved_at': self.env.cr.now()})
        reason = '%s: %s' % (dict(REASONS)[rec.reason_code], rec.reason_note)
        rec.partner_id._set_owner(rec.ok_owner_id, reason[:250], with_open=rec.move_open)
        self.env['pi.decision']._log('customer_owner', rec, 'approved', _('PJ %(p)s: %(a)s → %(b)s', p=rec.partner_id.name, a=rec.old_owner_id.name or _('kosong'), b=rec.ok_owner_id.name),
                                     reason=rec.decision_note or reason, approval=request, user=actor,
                                     evidence={'old': rec.old_owner_id.id, 'asked': rec.new_owner_id.id, 'new': rec.ok_owner_id.id, 'reason': rec.reason_code, 'direct': rec.direct, 'state': rec.evidence})
        people = ((rec.old_owner_id | rec.ok_owner_id | rec.submitter_id) - actor).filtered('active').partner_id
        rec.message_post(body=_('%(new)s sekarang PJ %(partner)s, menggantikan %(old)s. Diputuskan %(actor)s.', new=rec.ok_owner_id.name, partner=rec.partner_id.name,
                                old=rec.old_owner_id.name or '-', actor=actor.name), partner_ids=people.ids, message_type='comment', subtype_xmlid='mail.mt_note')

    def _on_refused(self, request, actor):
        if not (self.decision_note or '').strip():
            raise UserError(self.env._('Tulis alasannya di “Catatan Keputusan”, lalu klik “Tolak”.'))
        internal(self).write({'state': 'rejected', 'approved_by': actor.id, 'approved_at': self.env.cr.now()})
        self._take_back_refusal()
        self.env['pi.decision']._log('customer_owner', self, 'rejected', self.env._('Pergantian PJ %s ditolak', self.partner_id.name), reason=self.decision_note, approval=request, user=actor)
        self.message_post(body=self.env._('Ditolak oleh %(who)s: %(why)s', who=actor.name, why=self.decision_note), partner_ids=self.submitter_id.partner_id.ids,
                          message_type='comment', subtype_xmlid='mail.mt_note')

    def _on_cancelled(self, request):
        internal(self).write({'state': 'cancelled'})
        self._take_back_refusal()

    def _take_back_refusal(self):
        for rec in self.sudo().filtered('refuse_added'):
            rec.partner_id.owner_refused_ids = [(3, rec.old_owner_id.id)]

    # ------------------------------------------------------------------ tombol
    def _decide(self, approve):
        self.ensure_one()
        self.check_access('read')
        if self.state != 'pending':
            raise UserError(self.env._('Pengajuan ini sudah diputuskan.'))
        if not self.can_decide:
            raise AccessError(self.env._('Anda bukan penyetuju yang ditunggu pada pengajuan ini.'))
        return self.approval_request_id.action_approve() if approve else self.approval_request_id.action_refuse()

    def action_approve(self):
        return self._decide(True)

    def action_reject(self):
        return self._decide(False)

    def action_cancel_request(self):
        self.ensure_one()
        if self.sudo().submitter_id != self.env.user:
            raise AccessError(self.env._('Hanya pemohon yang dapat menarik pengajuannya.'))
        self.sudo().approval_request_id.action_cancel()
