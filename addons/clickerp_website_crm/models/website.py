import re
from urllib.parse import unquote, urlsplit

from lxml import etree

from odoo import api, models

# Isian formulir kontak bawaan: id di halaman -> (nama lama, kolom peluang)
FIELDS = {
    'contact1': ('name', 'contact_name'), 'contact2': ('phone', 'phone'), 'contact3': ('email_from', 'email_from'),
    'contact4': ('company', 'partner_name'), 'contact5': ('subject', 'name'), 'contact6': ('description', 'description'),
}

PRIVATE = {'my', 'web'}   # alamat di bawahnya bisa memuat nomor dokumen atau kunci pribadi


class Website(models.Model):
    _inherit = 'website'

    @api.model
    def _contact_form_to_crm(self):
        """Mengarahkan formulir kontak bawaan ke CRM. Dijalankan setiap modul diperbarui, karena pembaruan situs mengembalikan
        halaman bawaannya. Yang diubah isi halamannya, bukan lewat tampilan turunan, supaya tetap bisa disunting di editor situs.
        Halaman yang sudah disunting orang tersimpan sebagai salinan tersendiri dan tidak disentuh."""
        view = self.env.ref('website.contactus', raise_if_not_found=False)
        if not view or view.website_id:
            return
        view = view.with_context(lang=None)
        root = etree.fromstring(view.arch_db)
        form = next(iter(root.xpath("//form[@id='contactus_form'][@data-model_name='mail.mail']")), None)
        if form is None:
            if not view.arch_updated and root.xpath("//form[@id='contactus_form'][@data-model_name='crm.lead']"):
                view.arch_updated = True
            return
        inputs = {key: next(iter(form.xpath('.//*[@id=$key]', key=key)), None) for key in FIELDS}
        if any(el is None or el.get('name') != FIELDS[key][0] for key, el in inputs.items()):
            return
        form.set('data-model_name', 'crm.lead')
        for key, el in inputs.items():
            el.set('name', FIELDS[key][1])
            box = el.xpath("ancestor::div[contains(concat(' ', @class, ' '), ' s_website_form_field ')][1]")[0]
            drop = {'s_website_form_custom'} | ({'s_website_form_model_required'} if key == 'contact3' else set())
            box.set('class', ' '.join(c for c in box.get('class').split() if c not in drop))
        for hidden in form.xpath(".//input[@name='email_to']"):
            box = hidden.xpath("ancestor::div[contains(concat(' ', @class, ' '), ' s_website_form_field ')][1]")[0]
            box.getparent().remove(box)
        # Tautan /contactus?subject=... mengisi kolom Subjek, yang kini bernama `name`.
        filled = root.xpath("//t[@t-set='contactus_form_values']")[0]
        extra = etree.Element('t', {'t-set': 'contactus_form_values',
                                    't-value': "dict(contactus_form_values, name=request.params.get('subject') or request.params.get('name', ''))"})
        extra.tail = filled.tail
        filled.addnext(extra)
        # Tanpa `arch_updated`, server dengan --dev=xml tetap menampilkan berkas aslinya.
        view.write({'arch_db': etree.tostring(root, encoding='unicode'), 'arch_updated': True})

    def _contact_form_team(self):
        """Tim penjualan untuk permintaan dari situs bila belum diatur. Tim yang punya ketua didahulukan."""
        teams = self.env['crm.team'].sudo().search([('company_id', 'in', (False, self.company_id.id))])
        return teams.sorted(lambda t: not t.user_id)[:1]

    def _contact_form_person(self, team):
        """Penanggung jawab bila belum diatur: ketua tim, lalu Manajer Penjualan. Akun Administrator dipilih paling akhir."""
        managers = self.env['res.users'].sudo().search([
            ('all_group_ids', 'in', self.env.ref('sales_team.group_sale_manager').id), ('share', '=', False),
            ('company_ids', 'in', self.company_id.id)], order='id')
        return team.sudo().user_id or managers.sorted(lambda u: u.has_group('base.group_system'))[:1]

    # ------------------------------------------------------------------ halaman yang berujung permintaan
    @api.model
    def _page_path(self, url):
        """Alamat halaman tanpa nama situs, bahasa, dan ekornya: “https://x/en/alat/?ref=1” menjadi “/alat”. Ekor alamat bisa memuat data pribadi."""
        try:
            path = urlsplit((url or '').strip()).path if url else None
        except ValueError:
            return False
        if path is None:
            return False
        parts = [part for part in re.sub(r'[\x00-\x1f\\]', '', unquote(path)).split('/') if part]
        if parts and parts[0] in self.env['res.lang']._get_active_by('url_code'):
            parts = parts[1:]
        return '/' + ('/'.join(parts[:1] if parts and parts[0] in PRIVATE else parts))[:250]

    def _sender_path(self, request):
        """Halaman pengirim formulir; kosong bila peramban tidak menyebutnya atau formulirnya dipasang di situs orang lain."""
        address = request.httprequest.headers.get('Referer') or ''
        try:
            same = urlsplit(address).netloc == request.httprequest.host
        except ValueError:
            return False
        return same and self._page_path(address)

    def _pages_sending_mail(self):
        """{alamat: nama} halaman terbit di situs ini yang formulirnya mengirim email, jadi permintaannya tidak tercatat di CRM."""
        self.ensure_one()
        site = self.sudo().with_context(website_id=self.id, lang=None)
        roots = site.env['ir.ui.view'].search([('type', '=', 'qweb'), ('arch_db', 'like', 'data-model_name="mail.mail"'), ('website_id', 'in', (False, self.id))])
        while roots.inherit_id:
            roots = roots.filtered(lambda v: not v.inherit_id) | roots.inherit_id
        # Salinan milik situs ini mengalahkan halaman bawaannya, jadi yang diperiksa halaman yang sungguh tampil.
        addresses = site.env['website.page'].search([('view_id', 'in', roots.ids)]).mapped('url')
        pages = site.env['website.page'].search([('url', 'in', addresses), *site.website_domain()])._get_most_specific_pages()
        return {self._page_path(page.url): page.name for page in pages
                if page.is_published and page.view_id.active and page.view_id._get_combined_arch().xpath("//form[@data-model_name='mail.mail']")}
