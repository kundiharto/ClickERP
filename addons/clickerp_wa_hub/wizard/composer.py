import uuid

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_smartfill.lib.identifiers import normalize_phone_e164

from ..lib import text
from ..models.inbox import CATEGORIES
from ..models.template import TONES



class WaComposer(models.TransientModel):
    """Smart Composer: nomor, template, penerima, dan isi terisi sendiri; pengguna cukup memeriksa lalu mengirim.

    Semua keputusan dihitung ulang di server saat “Kirim” ditekan. Yang tampil di layar hanya penjelasannya."""
    _name = 'clickerp.wa.composer'
    _description = 'Kirim WhatsApp'

    res_model = fields.Char(required=True, readonly=True)
    res_id = fields.Integer(required=True, readonly=True)
    record_name = fields.Char('Dokumen', readonly=True)
    intent = fields.Char(readonly=True, help='Maksud pesan dari layar yang membukanya, misalnya “followup”. Hanya memengaruhi template yang disarankan.')
    request_key = fields.Char(readonly=True, default=lambda s: f'ck-{uuid.uuid4()}')
    inbox_id = fields.Many2one('clickerp.wa.inbox', 'Dari Nomor', domain="[('id', 'in', candidate_inbox_ids)]")
    candidate_inbox_ids = fields.Many2many('clickerp.wa.inbox', compute='_compute_state')
    template_id = fields.Many2one('clickerp.wa.template', 'Template', domain="[('id', 'in', candidate_template_ids)]")
    candidate_template_ids = fields.Many2many('clickerp.wa.template', compute='_compute_state')
    tone = fields.Selection(TONES, 'Gaya Bahasa', default='friendly')
    contact_name = fields.Char('Penerima', readonly=True)
    phone = fields.Char('Nomor WhatsApp Penerima')
    reach_id = fields.Many2one('partner.alias', 'Pakai Nomor Lain', domain="[('id', 'in', candidate_reach_ids)]")
    candidate_reach_ids = fields.Many2many('partner.alias', compute='_compute_candidate_reach_ids')
    body = fields.Text('Isi Pesan')
    rendered_body = fields.Text(readonly=True)
    is_edited = fields.Boolean(compute='_compute_state')
    kept_edit = fields.Boolean(readonly=True)
    include_link = fields.Boolean('Tautan Aman', help='Pelanggan membuka halaman dokumen tanpa login. Tautan berlaku 30 hari.')
    link_available = fields.Boolean(compute='_compute_state')
    include_pdf = fields.Boolean('Lampirkan PDF')
    pdf_available = fields.Boolean(compute='_compute_state')
    extras_note = fields.Char(compute='_compute_state')
    handover_active = fields.Boolean(compute='_compute_state')
    allow_during_handover = fields.Boolean('Tetap Kirim', help='Staf OmniCRM sedang menangani pelanggan ini. Nyalakan hanya bila pesan Anda tidak mengganggu.')
    message_category = fields.Selection(CATEGORIES, 'Jenis Pesan', compute='_compute_state')
    channel_mode = fields.Char(compute='_compute_state')
    is_dry_run = fields.Boolean(compute='_compute_state')
    warning = fields.Text(compute='_compute_state')
    low_confidence = fields.Text(compute='_compute_state')
    lint = fields.Text(compute='_compute_state')
    can_send = fields.Boolean(compute='_compute_state')

    # ------------------------------------------------------------------ buka
    @api.model
    def action_open(self, res_model, res_id):
        record = self.env['clickerp.wa.access']._target(res_model, res_id)
        record.check_access('read')
        wizard = self.create({'res_model': res_model, 'res_id': record.id, 'record_name': record.display_name, 'intent': str(self.env.context.get('wa_intent') or '')[:30] or False})
        wizard._autofill()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kirim WhatsApp'), 'res_model': self._name, 'res_id': wizard.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def _record(self):
        self.ensure_one()
        record = self.env['clickerp.wa.access']._target(self.res_model, self.res_id)
        record.check_access('read')
        return record

    def _data(self):
        return self.env['clickerp.wa.adapter']._read(self._record().with_context(wa_intent=self.intent or False))

    def _template_owner(self):
        """Sales yang template pribadinya boleh dipakai pengguna ini untuk dokumen ini. Bawaannya tidak ada; modul lain melengkapi."""
        return self.env['res.users']

    def _ranked(self, data, inbox=None, phone=None):
        binding = self.env['clickerp.wa.model.binding']._for_model(self.res_model)
        preference = self.env['clickerp.wa.contact.preference']._get(phone if phone is not None else data['phone'])
        return self.env['clickerp.wa.template']._rank(binding, data['facts'], inbox or None, preference, self._template_owner()) if binding else []

    def _autofill(self):
        """Pilih nomor lalu template teratas. Template yang menentukan jenis pesan, jadi nomor dipilih ulang bila jenisnya berbeda."""
        data, record, user = self._data(), self._record(), self.env.user
        access, chosen = self.env['clickerp.wa.access'], False
        ranked = self._ranked(data)
        for tpl, _score, _low in ranked:
            choice = access._resolve(user, record, tpl.message_category)
            for inbox in choice['candidates']:
                if tpl in [t for t, _s, _l in self._ranked(data, inbox)]:
                    chosen = (tpl, inbox)
                    break
            if chosen:
                break
        tpl, inbox = chosen or (ranked[0][0] if ranked else self.env['clickerp.wa.template'], self.env['clickerp.wa.inbox'])
        self._fill(data, tpl, inbox)

    def _fill(self, data, tpl, inbox):
        self.write({'template_id': tpl.id, 'inbox_id': inbox.id, 'phone': data['phone'] or data['phone_raw'], 'contact_name': data['name'],
                    'include_link': tpl.sudo().smart_link_scope == 'portal' and self._link_ready(data),
                    'include_pdf': tpl.sudo().attach_pdf_report and self._pdf_ready(data)})
        self._rerender(data)

    def _limits(self):
        """Kirim otomatis meminta izin massal. Konteks ini hanya bisa memperketat pemeriksaan, tidak melonggarkannya."""
        limits = self.env.context.get('wa_automation') or {}
        return {'bulk': True, 'approved': bool(limits.get('approved'))} if limits.get('bulk') else {}

    @api.model
    def _prepare(self, record, template, inbox=None):
        """Pesan yang sama dengan layar Kirim WhatsApp, tetapi disiapkan tanpa layar untuk satu template. Nomor dipilih sendiri bila kosong."""
        wizard = self.create({'res_model': record._name, 'res_id': record.id, 'record_name': record.display_name})
        data = wizard._data()
        if not inbox:
            preference = self.env['clickerp.wa.contact.preference']._get(data['phone'])
            choices = self.env['clickerp.wa.access']._resolve(self.env.user, wizard._record(), template.message_category, **self._limits())['candidates']
            inbox = next((i for i in choices if template._channel_mode(i, preference._window_open())), choices[:1])
        wizard._fill(data, template, inbox)
        return wizard

    def _link_ready(self, data):
        return bool(data['portal'] and self.env['clickerp.wa.config']._public_url())

    def _pdf_ready(self, data):
        return bool(data['report'] and self.env['clickerp.wa.config']._public_url()
                    and self.env['ir.actions.report'].sudo().get_pdf_engine_state('wkhtmltopdf') in ('ok', 'upgrade'))

    def _render(self, data):
        tpl = self.template_id.sudo()
        if not tpl:
            return ''
        return text.render(tpl._body_for(self.tone), data['variables'], text.pairs(tpl.optional_fallbacks), self.include_link)[0]

    def _rerender(self, data=None):
        body = self._render(data or self._data())
        self.update({'body': body, 'rendered_body': body, 'kept_edit': False})

    # ------------------------------------------------------------------ perubahan di layar
    @api.onchange('template_id', 'tone', 'include_link')
    def _onchange_content(self):
        """Teks yang sudah diubah tangan tidak pernah ditimpa. Pengguna mendapat tombol untuk memakai teks template."""
        if (self.body or '') == (self.rendered_body or ''):
            self._rerender()
        else:
            self.kept_edit = True

    @api.depends('res_model', 'res_id')
    def _compute_candidate_reach_ids(self):
        """Nomor lain milik penerima dan orang-orang di perusahaannya."""
        for rec in self:
            partner = rec._data()['partner'] if rec.res_model and rec.res_id else self.env['res.partner']
            rec.candidate_reach_ids = (partner | partner.child_ids).reach_ids.filtered(lambda a: a.kind == 'phone') if partner else False

    @api.onchange('reach_id')
    def _onchange_reach_id(self):
        if self.reach_id:
            self.phone = self.reach_id.value

    @api.onchange('inbox_id')
    def _onchange_inbox(self):
        if not self.inbox_id:
            return
        data = self._data()
        templates = [t for t, _s, _l in self._ranked(data, self.inbox_id.sudo(), normalize_phone_e164(self.phone) or '')]
        if templates and self.template_id.sudo() not in templates:
            self.template_id = templates[0]
            self._onchange_content()

    def action_use_template(self):
        self.ensure_one()
        self._rerender()
        return self._reopen()

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kirim WhatsApp'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new'}

    # ------------------------------------------------------------------ pemeriksaan
    @api.depends('inbox_id', 'template_id', 'tone', 'phone', 'body', 'rendered_body', 'include_link', 'include_pdf', 'allow_during_handover')
    def _compute_state(self):
        for rec in self:
            rec.update({k: v for k, v in rec._analyse().items() if not k.startswith('_')})

    def _analyse(self):
        env, data, record = self.env, self._data(), self._record()
        inbox, tpl, user = self.inbox_id.sudo(), self.template_id.sudo(), env.user
        access, phone = env['clickerp.wa.access'], normalize_phone_e164(self.phone) or ''
        preference = env['clickerp.wa.contact.preference']._get(phone)
        category = tpl.message_category or 'transactional'
        binding = env['clickerp.wa.model.binding']._for_model(self.res_model)
        choice = access._resolve(user, record, category, **self._limits())
        result = access._evaluate(user, record, inbox, category, **self._limits()) if inbox else choice
        ranked = self._ranked(data, inbox, phone)
        body, edited = self.body or '', (self.body or '') != (self.rendered_body or '')
        mode = tpl._channel_mode(inbox, preference._window_open()) if tpl and inbox else ''
        errors, low, warnings = list(data['blockers']), [], []

        if not result['allowed']:
            errors.append(access._explain(result['reasons']))
        if not phone:
            errors.append(env._('Nomor WhatsApp penerima kosong atau tidak valid. Contoh: 0812 3456 7890.'))
        blocked = preference._blocks_any(category, data['partner']._all_phones() if data['partner'] else [])
        if blocked == 'hard_dnc':
            errors.append(env._('Pelanggan ini tidak boleh dihubungi sama sekali. Semua pesan diblokir.'))
        elif blocked:
            errors.append(env._('Pelanggan berhenti menerima promosi. Pilih template transaksi atau negosiasi.'))
        if not tpl:
            errors.append(env._('Pilih template pesan.'))
        elif tpl.binding_id.res_model not in (binding.res_model, 'generic'):
            errors.append(env._('Template ini bukan untuk jenis dokumen ini.'))
        elif tpl.owner_user_id and tpl.owner_user_id != self._template_owner():
            errors.append(env._('Template pribadi ini milik sales lain. Pilih template lain.'))
        elif inbox and not mode:
            errors.append(env._('Template ini tidak bisa dipakai di jalur “%s” saat ini. Di luar 24 jam sejak pesan terakhir pelanggan, jalur resmi mewajibkan template resmi.',
                                inbox.name))
        if not body.strip():
            errors.append(env._('Isi pesan masih kosong.'))
        if len(body) > text.MAX_BODY:
            errors.append(env._('Isi pesan terlalu panjang (maksimal %s huruf).', text.MAX_BODY))
        leftovers = text.raw_placeholders(body)
        if leftovers:
            errors.append(env._('Isian ini belum terisi: %s. Lengkapi datanya di dokumen atau ganti teksnya.', ', '.join(dict.fromkeys(leftovers))))
        empty = [n for n in text.names(tpl.required_vars) if not data['variables'].get(n)]
        if empty and not leftovers:
            errors.append(env._('Data wajib masih kosong di dokumen: %s.', ', '.join(empty)))
        if text.LINK_TOKEN in body and not self.include_link:
            errors.append(env._('Teks memuat {{tautan}}. Nyalakan “Tautan Aman” atau hapus {{tautan}}.'))
        if self.include_link and not self._link_ready(data):
            errors.append(env._('Tautan aman belum tersedia. Matikan “Tautan Aman”.'))
        if self.include_pdf and not self._pdf_ready(data):
            errors.append(env._('PDF belum dapat dibuat di server ini. Matikan “Lampirkan PDF”.'))
        if mode == 'official':
            if edited:
                errors.append(env._('Teks template resmi tidak dapat diubah. Klik “Pakai Teks Template”.'))
            missing = [n for n in text.names(tpl.official_params) if n != text.LINK and not self._param(n, data, tpl)]
            if missing:
                errors.append(env._('Variabel template resmi kosong: %s.', ', '.join(missing)))

        if self.include_link and text.LINK_TOKEN not in body and mode != 'official':
            warnings.append(env._('Tautan aman tidak ikut terkirim karena {{tautan}} dihapus dari teks.'))
        if result['allowed'] and result['on_behalf_of']:
            warnings.append(env._('Anda mengirim atas nama %(owner)s, penanggung jawab dokumen ini. Nama Anda tetap tercatat sebagai pengirim.',
                                  owner=result['on_behalf_of'].name))
        own = inbox and (result.get('default') or inbox.owner_user_id == user)
        fallback = bool(result['allowed'] and inbox and not own and not result['backup'])
        if fallback:
            warnings.append(env._('Pesan dikirim dari nomor departemen “%s”, bukan nomor Anda.', inbox.name))
        if inbox.ownership_type == 'personal_temp':
            warnings.append(env._('“%s” masih nomor pribadi sementara.', inbox.name))
        if preference.human_handover_active:
            warnings.append(env._('Pelanggan ini sedang ditangani staf di OmniCRM. Periksa percakapannya dulu.'))
            if not self.allow_during_handover:
                errors.append(env._('Pelanggan sedang ditangani staf. Tunggu sampai selesai, atau nyalakan “Tetap Kirim”.'))

        if not data['name']:
            low.append(env._('Nama penerima tidak ada di dokumen.'))
        if phone and not phone.startswith('+628') and phone.startswith('+62'):
            low.append(env._('Nomor ini tampak seperti telepon kantor, mungkin tidak punya WhatsApp.'))
        if phone and data['phone'] and phone != data['phone']:
            low.append(env._('Nomor berbeda dari nomor di dokumen.'))
        if phone and 'phone_e164' in env['res.partner']._fields:
            twins = env['res.partner'].search_count([('phone_e164', '=', phone)], limit=6)
            if twins > 1:
                low.append(env._('Nomor ini dipakai %s kontak. Pastikan penerimanya benar.', twins))
        if tpl and any(t == tpl and doubt for t, _s, doubt in ranked):
            low.append(env._('Template dipilih tanpa data yang lengkap. Baca isinya sebelum mengirim.'))

        notes = []
        if data['portal'] and not self._link_ready(data):
            notes.append(env._('Tautan aman perlu alamat publik ClickERP (PUBLIC_BASE_URL).'))
        if data['report'] and not self._pdf_ready(data):
            notes.append(env._('PDF perlu alamat publik ClickERP dan pembuat PDF di server.'))
        return {
            'candidate_inbox_ids': choice['candidates'], 'candidate_template_ids': env['clickerp.wa.template'].browse([t.id for t, _s, _l in ranked]),
            'is_edited': edited, 'link_available': self._link_ready(data), 'pdf_available': self._pdf_ready(data), 'extras_note': ' '.join(notes) or False,
            'message_category': category, 'handover_active': preference.human_handover_active, 'channel_mode': mode, 'is_dry_run': binding.dispatch_mode == 'dry_run', 'warning': '\n'.join(warnings) or False,
            'low_confidence': '\n'.join(low) or False, 'lint': '\n'.join(errors) or False, 'can_send': not errors,
            '_result': result, '_data': data, '_phone': phone, '_fallback': fallback,
        }

    def _param(self, name, data, tpl):
        value = data['variables'].get(name) or text.pairs(tpl.optional_fallbacks).get(name) or ''
        return str(value).replace('\xa0', ' ')

    # ------------------------------------------------------------------ kirim
    def _build_pdf(self, data):
        content, _kind = self.env['ir.actions.report'].sudo()._render_qweb_pdf(data['report'], [self.res_id])
        return f"{self.record_name or 'dokumen'}.pdf".replace('/', '-'), content

    def action_send(self):
        self.ensure_one()
        state = self._analyse()
        if not state['can_send']:
            raise UserError(state['lint'])
        log = self._deliver(state)
        self._deliver_companions(state, log)
        if log.state == 'dry_run':
            message = self.env._('Uji coba dicatat di riwayat. Pesan TIDAK dikirim ke pelanggan.')
        elif log.scheduled_at:
            local = fields.Datetime.context_timestamp(self.with_context(tz=self.env.user.tz or 'Asia/Jakarta'), log.scheduled_at)
            message = self.env._('Di luar jam kerja. Pesan akan dikirim %s.', local.strftime('%d/%m/%Y %H.%M'))
        else:
            message = self.env._('Pesan masuk antrean dan segera dikirim.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'type': 'warning' if log.state == 'dry_run' else 'success', 'message': message, 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def _companions(self, state):
        """Pesan tambahan sesudah pesan utama: daftar {'name', 'body', 'content', 'mimetype'}. Bawaannya tidak ada; modul lain melengkapi."""
        return []

    def _deliver_companions(self, state, parent):
        """Tiap berkas menjadi pesan sendiri. Jalur resmi hanya menerima template, jadi pesan tambahan tidak dikirim di sana."""
        if state['channel_mode'] == 'official' or parent.parent_id:
            return
        for number, item in enumerate(self._companions(state), start=1):
            self._deliver(state, {'key': f'{self.request_key}-l{number}', 'parent': parent, 'body': item['body'], 'params': [], 'with_link': False,
                                  'pdf': (item['name'], item['content']), 'mimetype': item['mimetype'], 'edited': False, 'without_report': True})

    def _deliver(self, state, extra=None):
        """Satu-satunya jalan dari pesan siap kirim ke log dan antrean, untuk kirim manual maupun kampanye."""
        record, tpl, data = self._record(), self.template_id.sudo(), state['_data']
        official = state['channel_mode'] == 'official'
        params = [text.LINK_TOKEN if n == text.LINK else self._param(n, data, tpl) for n in text.names(tpl.official_params)] if official else []
        return self.env['clickerp.wa.dispatch.log']._dispatch({
            'key': self.request_key, 'record': record, 'inbox': self.inbox_id.sudo(), 'template': tpl, 'category': state['message_category'], 'user': self.env.user,
            'on_behalf_of': state['_result']['on_behalf_of'], 'phone': state['_phone'], 'partner': data['partner'], 'body': self.body, 'mode': state['channel_mode'],
            'params': params, 'with_link': self.include_link and (text.LINK_TOKEN in (self.body or '') or text.LINK_TOKEN in params),
            'pdf': self._build_pdf(data) if self.include_pdf and not (extra or {}).get('without_report') else None, 'edited': state['is_edited'], 'fallback_warning': state['_fallback'],
            'allow_during_handover': self.allow_during_handover, 'dry_run': state['is_dry_run'], 'company': data['company'], **(extra or {})})
