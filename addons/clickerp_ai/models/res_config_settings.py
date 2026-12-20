from odoo import api, fields, models

from .ai_provider import (
    DEFAULT_PROVIDER, PROVIDER_SELECTION, PROVIDERS, AiProviderError, active_provider_code, build_provider, env_key,
    param_name, stored_key, stored_model)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_ai_enabled = fields.Boolean('Aktifkan AI', config_parameter='clickerp_ai.enabled', default=True)
    clickerp_ai_provider = fields.Selection(PROVIDER_SELECTION, 'Penyedia AI', default=DEFAULT_PROVIDER)
    clickerp_ai_model = fields.Char('Model', help='Kosongkan untuk memakai model bawaan penyedia (lihat keterangan di bawah).')
    clickerp_ai_api_key = fields.Char(
        'Kunci API', help='Kunci milik Anda sendiri (BYOK), disimpan per penyedia. Lebih aman: setel variabel lingkungan di server '
                          '(diprioritaskan atas kolom ini).')
    clickerp_ai_base_url = fields.Char('URL Dasar', help='Kosongkan untuk URL resmi penyedia. Isi untuk server sendiri/proxy/Azure/Ollama.')
    clickerp_ai_api_version = fields.Char('Versi API (Azure)', help='Mis. 2024-10-21. Hanya untuk Azure OpenAI.')
    clickerp_ai_hint = fields.Text('Keterangan penyedia', compute='_compute_clickerp_ai_hint')
    clickerp_ai_needs_base_url = fields.Boolean(compute='_compute_clickerp_ai_hint')
    clickerp_ai_is_azure = fields.Boolean(compute='_compute_clickerp_ai_hint')
    clickerp_ai_no_key = fields.Boolean(compute='_compute_clickerp_ai_hint')

    # ------------------------------------------------------------------ keterangan
    @api.depends('clickerp_ai_provider')
    def _compute_clickerp_ai_hint(self):
        icp = self.env['ir.config_parameter'].sudo()
        for rec in self:
            code = rec.clickerp_ai_provider or DEFAULT_PROVIDER
            spec = PROVIDERS[code]
            lines = [f'Model bawaan: {spec["model"] or "(isi sendiri)"}']
            lines.append('URL dasar bawaan: ' + (spec['base_url'] or '(isi sendiri)'))
            if spec['env']:
                lines.append('Variabel lingkungan server: ' + ', '.join(spec['env']))
            if env_key(code):
                lines.append('✔ Kunci terbaca dari variabel lingkungan server (mengalahkan kolom kunci).')
            elif stored_key(icp, code):
                lines.append('✔ Sudah ada kunci tersimpan untuk penyedia ini.')
            elif spec.get('no_key'):
                lines.append('Penyedia ini tidak memerlukan kunci.')
            else:
                lines.append('✘ Belum ada kunci untuk penyedia ini.')
            lines.append('Gambar: ' + ('didukung' if spec.get('vision') else 'tidak didukung') + ' · PDF langsung: '
                         + ('didukung' if spec.get('pdf') else 'tidak didukung'))
            if spec['protocol'] == 'openai':
                lines.append('Pemanggilan alat (tool calling) wajib didukung model; kualitas bervariasi antarmodel.')
            if code in ('ollama', 'lmstudio'):
                lines.append('Dari dalam Docker, alamat komputer Anda adalah host.docker.internal (bukan localhost).')
            rec.clickerp_ai_hint = '\n'.join(lines)
            rec.clickerp_ai_needs_base_url = bool(spec.get('needs_base_url'))
            rec.clickerp_ai_is_azure = bool(spec.get('azure'))
            rec.clickerp_ai_no_key = bool(spec.get('no_key'))

    # ------------------------------------------------------------------ muat/simpan per penyedia
    def _clickerp_ai_load(self, code):
        icp = self.env['ir.config_parameter'].sudo()
        return {
            'clickerp_ai_model': stored_model(icp, code),
            'clickerp_ai_api_key': stored_key(icp, code),
            'clickerp_ai_base_url': icp.get_str(param_name('base_url', code)),
            'clickerp_ai_api_version': icp.get_str(param_name('api_version', code)),
        }

    @api.model
    def get_values(self):
        res = super().get_values()
        code = active_provider_code(self.env['ir.config_parameter'].sudo())
        res.update(clickerp_ai_provider=code, **self._clickerp_ai_load(code))
        return res

    def set_values(self):
        super().set_values()
        icp = self.env['ir.config_parameter'].sudo()
        for rec in self:
            code = rec.clickerp_ai_provider or DEFAULT_PROVIDER
            icp.set_str('clickerp_ai.provider', code)
            for kind, value in (('model', rec.clickerp_ai_model), ('api_key', rec.clickerp_ai_api_key),
                                ('base_url', rec.clickerp_ai_base_url), ('api_version', rec.clickerp_ai_api_version)):
                icp.set_str(param_name(kind, code), (value or '').strip())
            if code == 'anthropic':   # menjaga parameter lama tetap selaras
                icp.set_str('clickerp_ai.model', (rec.clickerp_ai_model or '').strip())
                icp.set_str('clickerp_ai.api_key', (rec.clickerp_ai_api_key or '').strip())

    @api.onchange('clickerp_ai_provider')
    def _onchange_clickerp_ai_provider(self):
        for rec in self:
            for field, value in self._clickerp_ai_load(rec.clickerp_ai_provider or DEFAULT_PROVIDER).items():
                rec[field] = value

    # ------------------------------------------------------------------ uji koneksi
    def action_clickerp_ai_test(self):
        """Uji dengan nilai yang tampil di form (sebelum disimpan). Satu panggilan kecil, tercatat di log audit."""
        self.ensure_one()
        code = self.clickerp_ai_provider or DEFAULT_PROVIDER
        icp = self.env['ir.config_parameter'].sudo()
        key = env_key(code) or (self.clickerp_ai_api_key or '').strip() or stored_key(icp, code)
        try:
            provider = build_provider(code, key, (self.clickerp_ai_model or '').strip(), (self.clickerp_ai_base_url or '').strip() or None,
                                      (self.clickerp_ai_api_version or '').strip() or None)
            if provider is None:
                return self._clickerp_ai_notify(self.env._('Koneksi belum bisa diuji'), self.env._('Isi kunci API terlebih dulu.'), 'warning')
            resp = provider.complete('Balas hanya dengan kata OK.', [{'role': 'user', 'content': [{'type': 'text', 'text': 'Tes koneksi.'}]}], [], max_tokens=20)
        except AiProviderError as exc:
            self.env['clickerp.ai.service']._log('llm_error', 'ai.test_connection', {'provider': code}, str(exc))
            return self._clickerp_ai_notify(self.env._('Koneksi gagal'), str(exc), 'danger')
        self.env['clickerp.ai.service']._log('llm_call', 'ai.test_connection', {'provider': code, 'model': provider.model}, resp.get('stop_reason') or '')
        answer = ''.join(b.get('text', '') for b in resp.get('content', []) if b.get('type') == 'text').strip()[:80]
        return self._clickerp_ai_notify(self.env._('Koneksi berhasil'), self.env._('%(p)s · model %(m)s menjawab: “%(a)s”', p=PROVIDERS[code]['label'], m=provider.model, a=answer), 'success')

    def _clickerp_ai_notify(self, title, message, kind):
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': title, 'message': message, 'type': kind, 'sticky': kind == 'danger'}}
