"""Kampanye yang mengirim WhatsApp: mulai dari uji coba, diaktifkan penanggung jawabnya sendiri, dan promosi disetujui orang lain."""
import json
from collections import Counter

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_note
from odoo.addons.clickerp_wa_hub.lib.guard import internal, is_internal, sha256_hex
from odoo.addons.clickerp_wa_hub.models.inbox import MANAGER

from .activity import WA

GUARDED = {'wa_state', 'wa_approved_by_id', 'wa_approved_at', 'wa_fingerprint'}
SILENT_STEPS = {WA, 'wait', 'new_path', 'split', 'wait_condition'}   # langkah tanpa akibat di luar kampanye
FAILURE_LIMIT = 5
STOPPED = 'Kampanye dihentikan'   # sama dengan yang dicari action_start untuk melanjutkan langkah


class MarketingCampaign(models.Model):
    _inherit = 'marketing.campaign'

    wa_state = fields.Selection([('dry_run', 'Uji Coba'), ('waiting', 'Menunggu Persetujuan'), ('live', 'Kirim Sungguhan')], 'Mode WhatsApp', default='dry_run',
                                required=True, readonly=True, copy=False, tracking=True, help='Uji Coba mencatat pesan tanpa mengirimnya ke pelanggan.')
    wa_approved_by_id = fields.Many2one('res.users', 'Promosi Disetujui Oleh', readonly=True, copy=False, tracking=True)
    wa_approved_at = fields.Datetime('Disetujui Pada', readonly=True, copy=False)
    wa_fingerprint = fields.Char(readonly=True, copy=False, groups='base.group_system')
    has_whatsapp = fields.Boolean(compute='_compute_wa_flags')
    wa_has_promo = fields.Boolean(compute='_compute_wa_flags')
    wa_count = fields.Integer('WhatsApp', compute='_compute_wa_flags')
    wa_audience = fields.Integer('Perkiraan Penerima', compute='_compute_wa_audience')
    wa_notice = fields.Text('Yang Perlu Diperhatikan', compute='_compute_wa_notice')

    @api.depends('activity_ids.activity_type', 'activity_ids.wa_template_id.message_category')
    def _compute_wa_flags(self):
        rows = dict(self.env['clickerp.wa.dispatch.log'].sudo()._read_group([('marketing_campaign_id', 'in', self.ids)], ['marketing_campaign_id'], ['__count']))
        for rec in self:
            steps = rec._wa_steps()
            rec.has_whatsapp = bool(steps)
            rec.wa_has_promo = 'marketing' in steps.wa_template_id.sudo().mapped('message_category')
            rec.wa_count = rows.get(rec, 0)

    @api.depends('activity_ids.wa_template_id', 'activity_ids.wa_inbox_id', 'user_id', 'model_id', 'state', 'wa_state', 'domain', 'filter_id')
    def _compute_wa_notice(self):
        for rec in self:
            steps = rec._wa_steps()
            lines = (rec._wa_problems() if rec.wa_state != 'live' else []) + rec._wa_warnings() if steps else []
            rec.wa_notice = '\n'.join(lines) or False

    @api.depends('domain', 'filter_id', 'model_id')
    def _compute_wa_audience(self):
        for rec in self.sudo():
            rec.wa_audience = self.env[rec.model_name].sudo().search_count(rec._get_domain(), limit=10000) if rec.model_name in self.env else 0

    def _wa_steps(self):
        return self.activity_ids.filtered(lambda a: a.activity_type == WA)

    # ------------------------------------------------------------------ kunci status
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env) and any(GUARDED & set(vals) and vals.get('wa_state') != 'dry_run' for vals in vals_list):
            raise AccessError(self.env._('Mode WhatsApp hanya diubah lewat tombol di kampanye.'))
        return super().create(vals_list)

    def write(self, vals):
        if GUARDED & set(vals) and not is_internal(self.env):
            raise AccessError(self.env._('Mode WhatsApp hanya diubah lewat tombol di kampanye.'))
        changed = self.filtered(lambda c: c.wa_state != 'dry_run' and c.user_id.id != vals['user_id']) if 'user_id' in vals else self.browse()
        res = super().write(vals)
        for rec in changed:
            rec._wa_back(self.env._('Penanggung jawab berganti, jadi WhatsApp kembali ke Uji Coba. Penanggung jawab yang baru perlu mengaktifkannya sendiri.'))
        return res

    def _wa_set(self, vals):
        internal(self.sudo()).write(vals)

    # ------------------------------------------------------------------ persetujuan
    def _wa_content_hash(self):
        """Sidik isi promosi, penerima, dan pengirim. Berubah berarti perlu disetujui lagi."""
        self.ensure_one()
        rec = self.sudo()
        steps = [[a.id, t.id, t.body, t.body_formal or '', t.body_brief or '', t.smart_link_scope, t.attach_pdf_report, t.official_name or '', a.wa_inbox_id.id, a.activity_domain or '']
                 for a in rec._wa_steps().sorted('id') for t in a.wa_template_id if t.message_category == 'marketing']
        return sha256_hex(json.dumps([steps, rec.model_name, rec.filter_id.domain if rec.filter_id else rec.domain or '', rec.trigger_type, rec.user_id.id]))

    def _wa_is_approved(self):
        self.ensure_one()
        rec = self.sudo()
        return bool(rec.wa_approved_by_id and rec.wa_fingerprint == rec._wa_content_hash())

    def _wa_approvers(self):
        return self.env.ref(MANAGER).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and u.id != self.env.ref('base.user_root').id)

    def _wa_ask_again(self):
        self.ensure_one()
        if self.wa_state == 'live':
            self._wa_set({'wa_state': 'waiting', 'wa_approved_by_id': False, 'wa_approved_at': False, 'wa_fingerprint': False})
            self._wa_notify_approvers(self.env._('Isi atau penerima promosi berubah setelah disetujui, jadi perlu disetujui lagi.'))

    def _wa_notify_approvers(self, line):
        approvers = self._wa_approvers() - self.user_id
        self.sudo().message_post(body=line, partner_ids=approvers.partner_id.ids, message_type='notification', subtype_xmlid='mail.mt_note')

    # ------------------------------------------------------------------ pemeriksaan sebelum menyala
    def _wa_problems(self):
        """Yang harus dibereskan sebelum kampanye boleh mengirim sungguhan."""
        self.ensure_one()
        env, out = self.env, []
        rec, user = self.sudo(), self.sudo().user_id
        if env['clickerp.wa.config']._problems():
            out.append(env._('ClickERP belum tersambung ke OmniCRM. Minta admin server mengatur koneksinya.'))
        binding = env['clickerp.wa.model.binding'].sudo()._for_model(rec.model_name)
        if not binding:
            out.append(env._('“%s” belum terdaftar untuk WhatsApp. Tambahkan di WhatsApp ▸ Konfigurasi ▸ Mode Kirim per Dokumen.', rec.model_id.name))
        elif binding.dispatch_mode != 'auto_enabled':
            out.append(env._('Mode kirim “%s” belum “Manual + Otomatis”. Ubah di WhatsApp ▸ Konfigurasi ▸ Mode Kirim per Dokumen.', binding.name))
        if not user or not user.active:
            out.append(env._('Pilih penanggung jawab kampanye. Pesan keluar atas namanya.'))
            return out
        if not env['clickerp.wa.user.mapping']._for_user(user):
            out.append(env._('%s belum dipasangkan dengan akun OmniCRM.', user.name))
        permitted = env['clickerp.wa.inbox.permission']._current(user).filtered('can_send_bulk').inbox_id.sudo().filtered('is_active')
        for step in rec._wa_steps():
            template = step.wa_template_id
            if not template or not template.active:
                out.append(env._('Langkah “%s” belum punya template.', step.name))
                continue
            usable = permitted.filtered(lambda i, s=step, t=template: (not s.wa_inbox_id or i == s.wa_inbox_id) and i[f'allow_{t.message_category}']
                                        and (not binding or binding in i.binding_ids))
            if not usable:
                out.append(env._('Langkah “%(step)s”: %(user)s belum punya nomor dengan izin “Boleh Kirim Massal” untuk pesan ini. Atur di WhatsApp ▸ Konfigurasi ▸ Izin Nomor.',
                                 step=step.name, user=user.name))
        return list(dict.fromkeys(out))

    def _wa_warnings(self):
        self.ensure_one()
        env, out, rec = self.env, [], self.sudo()
        if env['clickerp.wa.inbox']._auto_paused():
            out.append(env._('Semua kirim otomatis sedang dihentikan.'))
        permitted = env['clickerp.wa.inbox.permission']._current(rec.user_id).filtered('can_send_bulk').inbox_id.sudo().filtered('is_active') if rec.user_id else env['clickerp.wa.inbox']
        for step in rec._wa_steps().filtered('wa_template_id'):
            promo = step.wa_template_id.message_category == 'marketing'
            inboxes = step.wa_inbox_id or permitted.filtered(f"allow_{step.wa_template_id.message_category}")
            unofficial = inboxes.filtered(lambda i: i.channel_type != 'official_api')
            if promo and unofficial:
                out.append(env._('Promosi lewat WhatsApp Biasa berisiko membuat nomor diblokir. Jumlahnya dibatasi %s per hari; untuk promosi rutin pakai WhatsApp Resmi.',
                                 min(unofficial.mapped('auto_promo_limit'))))
            limit = max(inboxes.mapped('auto_promo_limit' if promo else 'auto_daily_limit'), default=0)
            if rec.trigger_type == 'filter' and rec.state != 'running' and limit and rec.model_name in env:
                people = env[rec.model_name].sudo().search_count(rec._get_domain(), limit=10000)
                if people > limit:
                    days = -(-people // limit)
                    out.append(env._('%(people)s penerima dengan batas %(limit)s per hari selesai dalam sekitar %(days)s hari kerja.', people=people, limit=limit, days=days))
                    if step.wa_valid_days and days > step.wa_valid_days:
                        out.append(env._('Langkah “%(step)s” membatalkan pesan yang tertahan lebih dari %(days)s hari. Isi 0 di “Batal Setelah” bila semua harus terkirim.',
                                         step=step.name, days=step.wa_valid_days))
        return list(dict.fromkeys(out))

    # ------------------------------------------------------------------ tombol
    def action_wa_go_live(self):
        self.ensure_one()
        self.check_access('write')
        if not self.has_whatsapp:
            raise UserError(self.env._('Kampanye ini belum punya langkah Kirim WhatsApp.'))
        if self.env.user != self.user_id:
            raise UserError(self.env._('Hanya %s, penanggung jawab kampanye, yang dapat mengaktifkannya karena pesan keluar atas namanya.', self.user_id.name or '-'))
        if self.state == 'running':
            raise UserError(self.env._('Klik “Hentikan” dulu, lalu aktifkan kirim sungguhan.'))
        problems = self._wa_problems()
        if problems:
            raise UserError(self.env._('Belum bisa dikirim sungguhan:\n%s', '\n'.join(f'• {p}' for p in problems)))
        if self.wa_has_promo and not self._wa_is_approved():
            self._wa_set({'wa_state': 'waiting'})
            self._wa_notify_approvers(guide_note(self.env, self.env._('%s meminta persetujuan promosi WhatsApp. Baca isinya, lalu klik “Setujui Promosi”.', self.user_id.name),
                                                  'clickerp_wa_marketing.action_wa_approval', self.env._('Buka Persetujuan Promosi'), self._wa_approvers()[:1]))
        else:
            self._wa_live()
        return True

    def action_wa_approve(self):
        self.ensure_one()
        user = self.env.user
        if not user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Pengelola WhatsApp yang dapat menyetujui promosi.'))
        if self.wa_state != 'waiting':
            raise UserError(self.env._('Kampanye ini tidak sedang menunggu persetujuan.'))
        if user == self.user_id and self._wa_approvers() - user:
            raise UserError(self.env._('Promosi perlu disetujui Pengelola WhatsApp lain, bukan penanggung jawabnya sendiri.'))
        problems = self._wa_problems()
        if problems:
            raise UserError(self.env._('Belum bisa disetujui:\n%s', '\n'.join(f'• {p}' for p in problems)))
        self._wa_set({'wa_approved_by_id': user.id, 'wa_approved_at': fields.Datetime.now(), 'wa_fingerprint': self._wa_content_hash()})
        self._wa_live()
        return True

    def action_wa_dry_run(self):
        self.ensure_one()
        if not self.env.user.has_group(MANAGER):
            self.check_access('write')
        self._wa_back(self.env._('WhatsApp dikembalikan ke Uji Coba oleh %s.', self.env.user.name))
        return True

    def _wa_live(self):
        """Peserta yang selama uji coba hanya melewati langkah simulasi dihapus, supaya mereka ikut terkirim saat kampanye dimulai."""
        self.ensure_one()
        self._wa_set({'wa_state': 'live'})
        rehearsed = self.sudo().participant_ids.filtered(
            lambda p: not p.is_test and p.trace_ids.wa_log_ids and all(log.state == 'dry_run' for log in p.trace_ids.wa_log_ids)
            and not any(t.state == 'processed' and t.activity_id.activity_type not in SILENT_STEPS for t in p.trace_ids))
        if self.state != 'running' and rehearsed:
            count = len(rehearsed)
            rehearsed.unlink()
            self.sudo().message_post(body=self.env._('%s peserta uji coba dihapus supaya didaftarkan lagi saat kampanye dimulai.', count))

    def _wa_back(self, line):
        self.ensure_one()
        self._wa_set({'wa_state': 'dry_run', 'wa_approved_by_id': False, 'wa_approved_at': False, 'wa_fingerprint': False})
        self._wa_cancel_queue()
        self.sudo().message_post(body=line)

    # ------------------------------------------------------------------ henti
    def _wa_cancel_queue(self):
        logs = self.env['clickerp.wa.dispatch.log'].sudo().search([('marketing_campaign_id', 'in', self.ids), ('state', 'in', ('queued', 'needs_contact'))])
        busy = self.env['clickerp.wa.outbox.event'].sudo().search([('dispatch_id', 'in', logs.ids), ('state', '=', 'sending')]).dispatch_id
        for log in logs - busy:
            log._cancel('campaign_stopped', STOPPED)

    def action_stop(self):
        res = super().action_stop()
        self._wa_cancel_queue()
        return res

    def _wa_check_failures(self):
        """Lima kegagalan berturut-turut menghentikan kampanye: hampir selalu berarti nomor atau sambungannya bermasalah."""
        for rec in self.sudo().filtered(lambda c: c.state == 'running'):
            logs = self.env['clickerp.wa.dispatch.log'].sudo().search([('marketing_campaign_id', '=', rec.id), ('state', 'in', ('failed', 'sent', 'delivered', 'read'))],
                                                                      order='write_date desc, id desc', limit=FAILURE_LIMIT)
            if len(logs) == FAILURE_LIMIT and set(logs.mapped('state')) == {'failed'}:
                rec.action_stop()
                why = Counter(logs.mapped('error_message')).most_common(1)[0][0] or '-'
                rec.message_post(body=self.env._('Kampanye dihentikan otomatis karena %(n)s pesan WhatsApp berturut-turut gagal. Penyebab terbanyak: %(why)s', n=FAILURE_LIMIT, why=why),
                                 partner_ids=(rec.user_id | rec._wa_approvers()).partner_id.ids, message_type='notification', subtype_xmlid='mail.mt_note')

    def action_view_whatsapp(self):
        self.ensure_one()
        return self._open(self.env._('WhatsApp'), 'clickerp.wa.dispatch.log', [('marketing_campaign_id', '=', self.id)])
