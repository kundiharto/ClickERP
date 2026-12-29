from markupsafe import Markup

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Catatan tentang pelanggan hanya untuk staf; pelanggan yang masuk ke portal tidak melihatnya
    relation_ids = fields.One2many('clickerp.partner.relation.side', 'partner_id', 'Hubungan', copy=False, groups='base.group_user')
    contact_role_ids = fields.Many2many('clickerp.contact.role', 'clickerp_partner_contact_role_rel', 'partner_id', 'role_id', 'Peran', groups='base.group_user',
                                        help='Tugas orang ini di perusahaannya. Bisa lebih dari satu, dan bisa dipakai untuk mengusulkan penerima dokumen.')
    extra_industry_ids = fields.Many2many('res.partner.industry', 'clickerp_partner_extra_industry_rel', 'partner_id', 'industry_id', 'Industri Tambahan',
                                          help='Untuk pelanggan yang bergerak di beberapa bidang. Laporan penjualan tetap memakai industri utamanya.')
    industry_all_ids = fields.Many2many('res.partner.industry', 'clickerp_partner_all_industry_rel', 'partner_id', 'industry_id', 'Semua Industri', compute='_compute_industry_all_ids', store=True,
                                        help='Industri utama beserta tambahannya. Dipakai saringan dan pengelompokan di daftar Kontak.')
    social_ids = fields.One2many('clickerp.partner.social', 'partner_id', 'Media Sosial', copy=False, groups='base.group_user')
    social_html = fields.Html('Tautan Media Sosial', compute='_compute_social_html', sanitize=False, groups='base.group_user')
    # Dibaca dari Proyek Pasar, tidak disalin; barisnya mengikuti hak pembacanya atas proyek itu
    market_party_ids = fields.One2many('clickerp.market.party', 'partner_id', 'Proyek Pasar yang Diikuti', readonly=True, groups='sales_team.group_sale_salesman')

    def _is_organisation(self):
        """Tanda perusahaan bawaan baru menyala bila NPWP-nya terisi, jadi bentuk badan usaha dan orang-orang di bawahnya ikut dilihat."""
        return bool(self.is_company or self.entity_type or not self.parent_id and self.child_ids)

    @api.depends('industry_id', 'extra_industry_ids')
    def _compute_industry_all_ids(self):
        for partner in self:
            partner.industry_all_ids = partner.industry_id | partner.extra_industry_ids

    @api.depends('social_ids.url', 'social_ids.platform')
    def _compute_social_html(self):
        labels = dict(self.env['clickerp.partner.social']._fields['platform']._description_selection(self.env))
        for partner in self:
            links = [Markup('<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>') % (row.url, labels.get(row.platform) if row.platform != 'other' else row.url.split('//')[-1].split('/')[0])
                     for row in partner.social_ids if (row.url or '').startswith(('https://', 'http://'))]
            partner.social_html = Markup(' · ').join(links) if links else False

    @api.model
    def _commercial_fields(self):
        return super()._commercial_fields() + ['extra_industry_ids']     # mengikuti industri utama: milik perusahaannya, bukan orangnya
