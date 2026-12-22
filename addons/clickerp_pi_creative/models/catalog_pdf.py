"""PDF katalog/brosur otomatis dari data katalog tersusun (reportlab; tanpa wkhtmltopdf). Hanya produk yang termuat; harga hanya dari versi tersemat."""
import base64
import io
from xml.sax.saxutils import escape

from odoo import models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

CREATIVE = 'clickerp_pi_core.group_pi_creative'


class CatalogPdf(models.Model):
    _inherit = 'pi.catalog'

    def _render_pdf(self):
        """Bytes PDF. Isi mengikuti baris katalog saat disusun, bukan data produk terkini (agar sesuai dengan versi yang disematkan)."""
        self.ensure_one()
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        if self.state == 'draft' or not self.line_ids:
            raise UserError(self.env._('Susun katalog dulu ("Susun") sebelum membuat PDF.'))
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=18 * mm,
                                title=self.title, author=self.company_id.name)
        base = getSampleStyleSheet()
        h1 = ParagraphStyle('h1', parent=base['Title'], fontSize=20, leading=24, alignment=0)
        small = ParagraphStyle('small', parent=base['Normal'], fontSize=8, leading=10, textColor=colors.HexColor('#555555'))
        body = ParagraphStyle('body', parent=base['Normal'], fontSize=9, leading=11)
        name_style = ParagraphStyle('nm', parent=body, fontName='Helvetica-Bold')
        story = [Paragraph(escape(self.title), h1), Paragraph(escape(self.company_id.name or ''), small), Spacer(1, 4 * mm)]
        if self.valid_until_label:
            story.append(Paragraph(escape(self.env._('Harga dan ketentuan berlaku sampai %s.', self.valid_until_label)), body))
            story.append(Spacer(1, 3 * mm))
        head = [self.env._('Produk'), self.env._('Spesifikasi utama')]
        if self.with_prices:
            head.append(self.env._('Harga'))
        rows = [[Paragraph('<b>%s</b>' % escape(h), body) for h in head]]
        for line in self.line_ids.filtered('included').sorted('sequence'):
            prod = line.product_tmpl_id.sudo()
            ident = ' · '.join(x for x in (prod.pi_brand, prod.pi_model, prod.default_code) if x)
            specs = prod.pi_spec_ids.filtered(lambda s: s.filled and s.verified)[:8]
            spec_text = '<br/>'.join('%s: %s' % (escape(s.attribute_id.name), escape(s.display_value or '')) for s in specs) or escape(prod.description_sale or '')
            cells = [Paragraph('%s<br/><font size="8" color="#555555">%s</font>' % (escape(prod.name), escape(ident)), name_style), Paragraph(spec_text, body)]
            if self.with_prices:
                version = line.offer_version_id.sudo()
                cells.append(Paragraph('%s %s<br/><font size="7" color="#555555">V%s</font>' % (
                    escape(version.currency_id.name or ''), formatLang(self.env, version.selling_price, digits=version.currency_id.decimal_places), version.version_no), body))
            rows.append(cells)
        widths = [60 * mm, 90 * mm] + ([30 * mm] if self.with_prices else [])
        widths = [w * (180 * mm / sum(widths)) for w in widths]
        table = Table(rows, colWidths=widths, repeatRows=1)
        table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eeeeee')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                   ('LINEBELOW', (0, 0), (-1, -1), 0.25, colors.HexColor('#cccccc')), ('TOPPADDING', (0, 0), (-1, -1), 4),
                                   ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
        story.append(table)

        def footer(canvas, document):
            canvas.saveState()
            canvas.setFont('Helvetica', 7)
            canvas.setFillColor(colors.HexColor('#777777'))
            canvas.drawString(15 * mm, 10 * mm, '%s — %s' % (self.name, self.title))
            canvas.drawRightString(195 * mm, 10 * mm, 'Hal. %s' % document.page)
            canvas.restoreState()
        doc.build(story, onFirstPage=footer, onLaterPages=footer)
        return buf.getvalue()

    def action_download_pdf(self):
        self.ensure_one()
        data = self._render_pdf()
        att = self.env['ir.attachment'].create({'name': '%s.pdf' % self.name.replace('/', '-'), 'raw': data, 'mimetype': 'application/pdf',
                                                'res_model': self._name, 'res_id': self.id})
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % att.id, 'target': 'self'}

    def action_pdf_to_asset(self):
        """Simpan PDF sebagai aset kreatif (Draf, ber-harga bila katalog memuat harga) dan jadikan berkas katalog. Susun ulang lalu panggil lagi →
        versi file baru pada aset yang sama (riwayat versi dokumen)."""
        if not self.env.user.has_group(CREATIVE):
            raise UserError(self.env._('Hanya tim Kreatif yang dapat menyimpan PDF sebagai aset.'))
        for rec in self:
            data = base64.b64encode(rec._render_pdf()).decode()
            products = rec.line_ids.filtered('included').product_tmpl_id
            asset = rec.asset_id
            if asset and asset.pi_creative_state in ('in_review', 'retired'):
                raise UserError(self.env._('Berkas "%s" sedang ditinjau atau dipensiunkan. Selesaikan atau buka kembali dulu.', asset.name))
            if asset:
                asset.write({'datas': data, 'pi_product_ids': [(6, 0, products.ids)]})
            else:
                kind = self.env.ref('clickerp_pi_creative.asset_type_catalog' if rec.kind != 'brochure' else 'clickerp_pi_creative.asset_type_brochure')
                asset = self.env['clickerp.documents.document'].create({
                    'name': '%s.pdf' % rec.name.replace('/', '-'), 'folder_id': self.env.ref('clickerp_pi_creative.folder_pi_creative').id, 'datas': data,
                    'pi_asset_type_id': kind.id, 'pi_product_ids': [(6, 0, products.ids)], 'pi_request_id': rec.request_id.id or False})
                rec.write({'asset_id': asset.id})
            if rec.with_prices and asset.pi_creative_state in ('draft', 'rejected'):
                asset.write({'pi_offer_version_ids': [(6, 0, rec.line_ids.offer_version_id.ids)]})
            rec.message_post(body=self.env._('PDF dibuat otomatis dan disimpan sebagai aset "%s" (%s).', asset.name, asset.pi_version_label or ''))
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.documents.document', 'res_id': self[:1].asset_id.id, 'view_mode': 'form'}
