"""Penangan peristiwa domain Sourcing (idempoten; dijalankan outbox pi_core)."""
from odoo import models

from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import internal


class SourcingEvents(models.AbstractModel):
    _name = 'pi.sourcing.events'
    _description = 'Penangan Peristiwa Sourcing'

    @on_event('pi.validity.expired')
    def _quotation_validity_expired(self, event, payload):
        """Masa berlaku kutipan habis → status kutipan diselaraskan, harga beli Odoo tidak dipakai lagi, versi yang bergantung ditandai."""
        validity = self.env['pi.validity'].sudo().browse(event.res_id).exists()
        if not validity or validity.target_model != 'pi.supplier.quotation' or validity.kind != 'supplier_quotation':
            return
        quotation = self.env['pi.supplier.quotation'].sudo().browse(validity.target_id).exists()
        if not quotation or quotation.state in ('withdrawn', 'superseded'):
            return
        quotation._sync_state()
        versions = self.env['pi.offer.version'].sudo().search([
            ('quotation_line_id.quotation_id', '=', quotation.id), ('state', 'in', ('in_review', 'approved', 'active'))])
        for version in versions:
            self.env['pi.commercial.service'].sudo().request_revalidation(
                version, self.env._('Kutipan pemasok %s sudah berakhir.', quotation.display_name), code=f'pi.quotation:{quotation.id}', priority='1')
        versions.product_tmpl_id._pi_refresh_eligibility()

    @on_event('pi.cost.changed')
    def _cost_changed(self, event, payload):
        """Dasar biaya berubah (harga kutipan, kutipan ditarik, atau kurs bergeser): tandai analisis, minta revalidasi versi yang memakainya."""
        analysis = self.env['pi.cost.analysis'].sudo().browse(event.res_id).exists()
        if not analysis:
            return
        reason = payload.get('reason') or self.env._('Dasar biaya berubah')
        if not analysis.basis_changed:
            internal(analysis).write({'basis_changed': True})
        analysis.message_post(body=self.env._('Dasar biaya berubah: %s', reason))
        versions = self.env['pi.offer.version'].sudo().search([('cost_analysis_id', '=', analysis.id), ('state', 'in', ('in_review', 'approved', 'active', 'draft'))])
        for version in versions.filtered(lambda v: v.state != 'draft'):
            self.env['pi.commercial.service'].sudo().request_revalidation(
                version, self.env._('Dasar biaya berubah: %s', reason), code=f'pi.cost.changed:{analysis.id}', priority='1')
        for version in versions.filtered(lambda v: v.state == 'draft'):
            version.message_post(body=self.env._('Dasar biaya (%s) berubah: %s. Perbarui sebelum mengajukan.', analysis.display_name, reason))

    @on_event('pi.verification.failed')
    def _verification_failed(self, event, payload):
        verification = self.env['pi.verification'].sudo().browse(event.res_id).exists()
        if not verification:
            return
        if verification.kind == 'technical' and verification.product_tmpl_id:
            options = self.env['pi.discovery.option'].sudo().search([
                ('product_tmpl_id', '=', verification.product_tmpl_id.id), ('decision', '!=', 'rejected'),
                ('discovery_id.state', 'in', ('new', 'searching', 'candidates_found', 'verifying'))])
            for option in options:
                option.write({'decision': 'rejected', 'reject_reason': self.env._('Verifikasi teknis gagal (%s)', verification.display_name)})
                option.discovery_id.message_post(body=self.env._('Kandidat %s ditolak otomatis: verifikasi teknis gagal. Lanjutkan dengan kandidat lain.',
                                                                 option.product_tmpl_id.display_name))
        elif verification.kind == 'supplier' and verification.supplier_profile_id.state == 'under_review':
            internal(verification.supplier_profile_id.sudo()).write({'state': 'rejected'})
            verification.supplier_profile_id.message_post(body=self.env._('Verifikasi pemasok gagal; pemasok ditandai Ditolak.'))
