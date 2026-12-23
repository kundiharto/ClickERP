"""Integrasi dengan modul ClickERP yang sudah ada (tanpa menduplikasi): kampanye pemasaran (marketing automation), tanda tangan (sign), dan AI."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_pi_core.models.events import on_event


# ---------------------------------------------------------------------- kampanye pemasaran
class MarketingCampaign(models.Model):
    _inherit = 'marketing.campaign'

    pi_asset_ids = fields.Many2many('clickerp.documents.document', 'pi_campaign_asset_rel', 'campaign_id', 'document_id',
                                    string='Aset Kreatif Dipakai', domain=[('pi_is_asset', '=', True)],
                                    help='Aset yang dipakai kampanye ini. Kampanye hanya boleh berjalan bila semua asetnya Disetujui, dan dihentikan otomatis bila ada aset dipensiunkan '
                                         '(mis. harga pada materi sudah berganti).')

    def _pi_asset_problems(self):
        self.ensure_one()
        out = []
        for asset in self.pi_asset_ids.sudo():
            if asset.pi_creative_state != 'approved':
                out.append(self.env._('Aset "%(a)s" berstatus %(s)s.', a=asset.name,
                                      s=dict(asset._fields['pi_creative_state'].selection)[asset.pi_creative_state]))
            elif asset.pi_spec_stale:
                out.append(self.env._('Aset "%s" ditandai spesifikasi produknya berubah; periksa dulu.', asset.name))
            else:
                stale = asset._pi_stale_versions()
                if stale:
                    out.append(self.env._('Aset "%(a)s" memuat harga versi %(v)s yang sudah tidak aktif.', a=asset.name, v=', '.join(stale.mapped('display_name'))))
        return out

    def action_start(self):
        for rec in self:
            problems = rec._pi_asset_problems() if rec.state != 'running' else []
            if problems:
                raise UserError(self.env._('Kampanye "%(c)s" belum boleh dimulai karena materinya bermasalah:\n- %(p)s', c=rec.name, p='\n- '.join(problems)))
        return super().action_start()


class CampaignEvents(models.AbstractModel):
    _name = 'pi.creative.campaign.events'
    _description = 'Penangan Peristiwa Kampanye ↔ Aset'

    @on_event('pi.asset.retired')
    def _asset_retired(self, event, payload):
        asset = self.env['clickerp.documents.document'].sudo().browse(event.res_id).exists()
        if not asset:
            return
        campaigns = self.env['marketing.campaign'].sudo().search([('pi_asset_ids', 'in', asset.id), ('state', '=', 'running')])
        for campaign in campaigns:
            campaign.action_stop()
            campaign.message_post(body=self.env._('Kampanye dihentikan otomatis: aset "%(a)s" dipensiunkan (%(r)s). Ganti dengan aset yang disetujui lalu mulai lagi.',
                                                  a=asset.name, r=payload.get('reason') or ''))
            self.env['pi.creative.tasks'].create_for('creative.campaign.stopped', campaign, owner=campaign.create_uid, key=str(asset.id))


# ---------------------------------------------------------------------- tanda tangan
class CatalogSign(models.Model):
    _name = 'pi.catalog'
    _inherit = ['pi.catalog', 'clickerp.sign.mixin']

    def _clickerp_on_signed(self, request):
        self.message_post(body=self.env._('Dokumen persetujuan katalog sudah ditandatangani semua pihak (%s).', request.display_name))


# ---------------------------------------------------------------------- AI (saran saja)
class AiBriefWizard(models.TransientModel):
    _name = 'pi.creative.ai.wizard'
    _description = 'Saran AI untuk Brief'

    brief_id = fields.Many2one('pi.creative.brief', required=True, readonly=True)
    instruction = fields.Char('Arahan (opsional)', help='Mis. "nada formal untuk kontraktor".')
    audience = fields.Text('Usulan Audiens')
    key_message = fields.Text('Usulan Pesan Utama')
    prohibitions = fields.Text('Usulan Larangan')
    apply_audience = fields.Boolean('Pakai Audiens', default=True)
    apply_key_message = fields.Boolean('Pakai Pesan Utama', default=True)
    apply_prohibitions = fields.Boolean('Pakai Larangan', default=True)
    generated = fields.Boolean(readonly=True)

    def _facts(self):
        """Hanya fakta yang aman dikirim: nama/merek/model produk, spesifikasi terverifikasi, aplikasi, jenis materi. TIDAK ada harga, biaya, margin, atau pemasok."""
        brief = self.brief_id.sudo()
        lines = []
        for p in brief.request_id.product_ids:
            specs = '; '.join('%s: %s' % (s.attribute_id.name, s.display_value) for s in p.pi_spec_ids.filtered(lambda s: s.filled and s.verified)[:8])
            apps = '; '.join(a.name for a in p.pi_application_ids[:5])
            lines.append('Produk: %s (%s %s). Spesifikasi terverifikasi: %s. Aplikasi: %s.' % (p.name, p.pi_brand or '', p.pi_model or '', specs or '-', apps or '-'))
        lines.append('Jenis materi: %s. Saluran: %s.' % (dict(brief.request_id._fields['type'].selection)[brief.request_id.type], brief.channels or '-'))
        return '\n'.join(lines)

    def action_generate(self):
        self.ensure_one()
        system = ('Anda membantu tim pemasaran menyusun brief materi produk dalam Bahasa Indonesia. Gunakan HANYA fakta yang diberikan; jangan menyebut harga, '
                  'diskon, garansi, atau klaim yang tidak ada di fakta. Jawab JSON: {"audience": "...", "key_message": "...", "prohibitions": "..."}.')
        data = self.env['clickerp.ai.service'].ask_json('pi_creative.brief', system, '%s\nArahan: %s' % (self._facts(), self.instruction or '-'))
        self.write({'audience': str(data.get('audience') or '')[:500], 'key_message': str(data.get('key_message') or '')[:500],
                    'prohibitions': str(data.get('prohibitions') or '')[:500], 'generated': True})
        return self._reopen()

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Susun Brief dengan AI'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def action_apply(self):
        """Terapkan usulan yang DIPILIH ke brief draf. Penulisan dilakukan pengguna lewat tombol ini (bukan oleh AI); dicatat sebagai sumber AI, keyakinan rendah."""
        self.ensure_one()
        brief = self.brief_id
        if brief.state != 'draft':
            raise UserError(self.env._('Brief sudah siap/terkunci. Buat revisi brief dulu.'))
        vals = {}
        for name, label in (('audience', 'Audiens'), ('key_message', 'Pesan Utama'), ('prohibitions', 'Larangan')):
            if self['apply_' + name] and self[name]:
                vals[name] = self[name]
                brief._log_autofill(label, self[name], {'source': 'ai', 'confidence': 'low'})
        if vals:
            brief.write(vals)
        return {'type': 'ir.actions.act_window_close'}


class Brief(models.Model):
    _inherit = 'pi.creative.brief'

    def action_ai_suggest(self):
        self.ensure_one()
        wiz = self.env['pi.creative.ai.wizard'].create({'brief_id': self.id})
        return wiz._reopen()
