"""Katalog / brosur tersusun: kumpulan produk yang kelayakannya diperiksa saat disusun, dengan versi penawaran tersemat bila memuat harga.
Tanggal berlaku katalog = masa berlaku terkecil dari versi tersemat (UI/UX §10)."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed, pi_timezone, utc_to_local

from .approval import MANAGER

CATALOG_STATES = [('draft', 'Draf'), ('compiled', 'Tersusun'), ('released', 'Dirilis'), ('retired', 'Dipensiunkan')]
SYSTEM_FIELDS = {'state', 'name', 'valid_until', 'released_by', 'released_at', 'retired_reason', 'spec_stale', 'compiled_at', 'line_ids', 'quick_version_id'}
CREATIVE = 'clickerp_pi_core.group_pi_creative'


class Catalog(models.Model):
    _name = 'pi.catalog'
    _description = 'Katalog / Brosur'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Nomor', readonly=True, copy=False, default='Baru', index=True)
    title = fields.Char('Judul', required=True, tracking=True, help='Mis. "Katalog Alat Ukur Aliran Udara 2027".')
    kind = fields.Selection([('brochure', 'Brosur'), ('catalog', 'Katalog'), ('price_list', 'Daftar Harga')], 'Jenis', required=True, default='brochure',
                            help='Daftar harga selalu memuat harga. Brosur dan katalog boleh tanpa harga.')
    layout = fields.Selection([('sheet', 'Lembar per Produk'), ('grid', 'Petak Berfoto'), ('list', 'Daftar')], 'Tata Letak', compute='_compute_layout', store=True, readonly=False, precompute=True,
                              help='Lembar per Produk: satu halaman untuk tiap produk. Petak Berfoto: sembilan produk per halaman. Daftar: paling ringkas. Terisi menurut jenisnya, dan boleh diganti.')
    with_prices = fields.Boolean('Memuat Harga', default=False, tracking=True,
                                 help='Bila dicentang, tiap produk harus punya versi penawaran aktif dan versinya disematkan. Katalog menjadi kedaluwarsa otomatis saat salah satu versi berakhir.')
    state = fields.Selection(CATALOG_STATES, 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True)
    request_id = fields.Many2one('pi.creative.request', 'Permintaan Kreatif', index=True, ondelete='set null')
    product_ids = fields.Many2many('product.template', 'pi_catalog_product_rel', 'catalog_id', 'product_tmpl_id', string='Produk Dipilih',
                                   help='Pilih produk, lalu klik "Susun". Sistem memeriksa kelayakan tiap produk dan mengecualikan yang diblokir atau belum siap.')
    line_ids = fields.One2many('pi.catalog.line', 'catalog_id', 'Isi Katalog', readonly=True, copy=False)
    asset_id = fields.Many2one('clickerp.documents.document', 'Berkas Katalog (Aset)', domain=[('pi_is_asset', '=', True)], ondelete='set null',
                               help='Berkas desain katalog/brosur di Pustaka Aset. Harus berstatus Disetujui sebelum katalog dirilis.')
    asset_state = fields.Selection(related='asset_id.pi_creative_state', string='Status Berkas')
    valid_until = fields.Datetime('Berlaku Sampai (UTC)', readonly=True, copy=False)
    valid_until_label = fields.Char('Berlaku Sampai', compute='_compute_valid_until_label')
    compiled_at = fields.Datetime('Disusun Pada', readonly=True, copy=False)
    included_count = fields.Integer('Produk Termuat', compute='_compute_counts')
    excluded_count = fields.Integer('Produk Dikecualikan', compute='_compute_counts')
    excluded_summary = fields.Char('Ringkasan', compute='_compute_counts')
    spec_stale = fields.Boolean('Spesifikasi Berubah', readonly=True, copy=False, index=True,
                                help='Spesifikasi salah satu produk direvisi sesudah katalog disusun. Susun ulang dan periksa isi berkas.')
    released_by = fields.Many2one('res.users', 'Dirilis Oleh', readonly=True, copy=False)
    released_at = fields.Datetime('Dirilis Pada', readonly=True, copy=False)
    retired_reason = fields.Char('Alasan Dipensiunkan', readonly=True, copy=False)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)

    quick_version_id = fields.Many2one('clickerp.documents.version', readonly=True, copy=False, ondelete='set null', index='btree_not_null',
                                       help='Berkas terakhir dari tombol Buat Brosur. Selama asetnya masih berisi berkas ini, tombolnya boleh memperbaruinya.')

    @api.depends('name', 'title')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s — %s' % (rec.name, rec.title) if rec.title else rec.name

    @api.depends('kind')
    def _compute_layout(self):
        for rec in self:
            rec.layout = {'brochure': 'sheet', 'catalog': 'grid'}.get(rec.kind, 'list')

    @api.depends('valid_until')
    def _compute_valid_until_label(self):
        for rec in self:
            if rec.valid_until:
                local = utc_to_local(rec.valid_until - timedelta(seconds=1), pi_timezone(self.env, rec.company_id))
                rec.valid_until_label = format_date(self.env, local.date(), date_format='d MMM yyyy') + ' 23:59 ' + local.tzname()
            else:
                rec.valid_until_label = False

    @api.depends('line_ids.included')
    def _compute_counts(self):
        for rec in self:
            rec.included_count = len(rec.line_ids.filtered('included'))
            excluded = rec.line_ids.filtered(lambda l: not l.included)
            rec.excluded_count = len(excluded)
            rec.excluded_summary = self.env._('%s produk dikecualikan (diblokir atau belum siap).', len(excluded)) if excluded else False

    # ------------------------------------------------------------------ CRUD
    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, SYSTEM_FIELDS)
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('pi.catalog') or 'Baru'
            if vals.get('kind') == 'price_list':
                vals['with_prices'] = True
        return super(Catalog, model).create(vals_list).with_env(self.env)

    def write(self, vals):
        if not is_internal(self.env):
            if SYSTEM_FIELDS & set(vals):
                raise AccessError(self.env._('Status dan isi katalog ditetapkan lewat tombol "Susun", "Rilis", dan "Pensiunkan".'))
            locked = self.filtered(lambda r: r.state in ('released', 'retired'))
            if locked and {'product_ids', 'with_prices', 'kind', 'asset_id'} & set(vals):
                raise UserError(self.env._('Katalog %s sudah dirilis atau dipensiunkan sehingga isinya terkunci. Buat katalog baru.', locked[0].name))
        if vals.get('kind') == 'price_list':
            vals['with_prices'] = True
        res = super().write(vals)
        if not is_internal(self.env) and {'product_ids', 'with_prices', 'kind'} & set(vals):
            for rec in self.filtered(lambda r: r.state == 'compiled'):
                internal(rec.sudo()).write({'state': 'draft'})
                rec.message_post(body=self.env._('Pilihan produk berubah; katalog kembali ke Draf dan perlu disusun ulang.'))
        return res

    def unlink(self):
        if any(r.state in ('released', 'retired') for r in self):
            raise UserError(self.env._('Katalog yang sudah dirilis tidak dapat dihapus; pensiunkan saja supaya riwayatnya tetap ada.'))
        return super().unlink()

    # ------------------------------------------------------------------ alur
    def action_compile(self):
        """Periksa kelayakan tiap produk, kecualikan yang tidak boleh, sematkan versi penawaran (bila ber-harga)."""
        self.check_access('write')
        service = self.env['pi.commercial.service']
        for rec in self:
            if rec.state not in ('draft', 'compiled'):
                raise UserError(self.env._('Katalog %s sudah dirilis atau dipensiunkan.', rec.name))
            if not rec.product_ids:
                raise UserError(self.env._('Pilih minimal satu produk pada kolom "Produk Dipilih", lalu klik "Susun".'))
            results = service.check_offer_eligibility(rec.product_ids, context='manual')
            lines = []
            for seq, product in enumerate(rec.product_ids.sudo(), start=1):
                result = results[product.id]
                reason, version = False, False
                if product.pi_blocked:
                    reason = self.env._('Diblokir: %s', product.pi_block_reason or '')
                elif product.pi_state not in ('approved', 'active'):
                    reason = self.env._('Belum disetujui (status %s).', dict(product._fields['pi_state'].selection)[product.pi_state])
                elif rec.with_prices:
                    if result['status'] in ('blocked', 'no_offer'):
                        why = next((r['message'] for r in result['reasons'] if r['severity'] == 'block'), '') or self.env._('Belum ada penawaran berlaku.')
                        reason = self.env._('Tidak layak ditawarkan: %s', why)
                    else:
                        version = self.env['pi.offer.version'].sudo().browse(result.get('offer_version_id') or 0).exists()
                        if not version or version.state != 'active':
                            reason = self.env._('Belum ada versi penawaran aktif untuk disematkan.')
                lines.append((0, 0, {'sequence': seq * 10, 'product_tmpl_id': product.id, 'included': not reason, 'exclusion_reason': reason or False,
                                     'offer_version_id': version.id if version and not reason else False,
                                     'spec_revision': product.pi_spec_revision}))
            included_versions = [l[2]['offer_version_id'] for l in lines if l[2]['offer_version_id']]
            if not any(l[2]['included'] for l in lines):
                raise UserError(self.env._('Semua produk dikecualikan, jadi katalog kosong:\n- %s',
                                           '\n- '.join('%s: %s' % (self.env['product.template'].browse(l[2]['product_tmpl_id']).display_name, l[2]['exclusion_reason'])
                                                       for l in lines)))
            until = False
            if included_versions:
                validities = self.env['pi.validity'].sudo().search([('target_model', '=', 'pi.offer.version'), ('target_id', 'in', included_versions),
                                                                    ('is_current', '=', True), ('kind', 'in', ('selling_price', 'product_offer'))])
                until = min(validities.mapped('valid_until')) if validities else False
            rec.sudo().line_ids.unlink()
            internal(rec.sudo()).write({'line_ids': lines, 'state': 'compiled', 'compiled_at': self.env.cr.now(), 'valid_until': until, 'spec_stale': False})
            rec.sudo()._resolve_impacts()
            summary = rec.excluded_summary or self.env._('Semua produk termuat.')
            rec.message_post(body=self.env._('Katalog disusun: %(i)s produk termuat. %(s)s', i=rec.included_count, s=' '.join(filter(None, [summary, rec._pdf_lost_note()]))))
        return True

    def _resolve_impacts(self):
        impacts = self.env['pi.spec.impact'].sudo().search([('res_model', '=', self._name), ('res_id', 'in', self.ids), ('state', '=', 'open')])
        impacts.action_done()

    def action_release(self):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Kreatif yang dapat merilis katalog.'))
        for rec in self:
            if rec.state != 'compiled':
                raise UserError(self.env._('Susun katalog lebih dulu ("Susun"), baru rilis.'))
            problems = rec._release_problems()
            if problems:
                raise UserError(self.env._('Katalog %(n)s belum dapat dirilis:\n- %(p)s', n=rec.name, p='\n- '.join(problems)))
            internal(rec.sudo()).write({'state': 'released', 'released_by': self.env.uid, 'released_at': self.env.cr.now()})
            self.env['pi.decision']._log('creative_approval', rec, 'released', self.env._('%s dirilis', rec.display_name),
                                         evidence={'products': rec.line_ids.filtered('included').product_tmpl_id.ids,
                                                   'offer_versions': rec.line_ids.offer_version_id.ids, 'valid_until': rec.valid_until})
            rec.message_post(body=self.env._('Katalog dirilis oleh %s.', self.env.user.name))
            self.env['clickerp.domain.event']._emit('pi.catalog.released', rec, {}, key=f'pi.catalog.released:{rec.id}')
        return True

    def _release_problems(self):
        """Cek ulang saat rilis: versi tersemat masih aktif, spesifikasi belum berubah, berkas disetujui."""
        self.ensure_one()
        out = []
        if self.spec_stale:
            out.append(self.env._('Spesifikasi produk berubah sejak disusun. Susun ulang dan periksa isi berkas.'))
        if not self.asset_id:
            out.append(self.env._('Pilih "Berkas Katalog (Aset)" hasil desain di Pustaka Aset.'))
        elif self.asset_id.pi_creative_state != 'approved':
            out.append(self.env._('Berkas "%s" belum disetujui (status: %s).', self.asset_id.name,
                                  dict(self.asset_id._fields['pi_creative_state'].selection).get(self.asset_id.pi_creative_state, '')))
        for line in self.line_ids.filtered('included'):
            if line.product_tmpl_id.sudo().pi_spec_revision > line.spec_revision:
                out.append(self.env._('Spesifikasi %s direvisi sejak disusun.', line.product_tmpl_id.display_name))
            version = line.offer_version_id.sudo()
            if self.with_prices and (not version or version.state != 'active' or version.offer_id.status not in ('active', 'expiring')):
                out.append(self.env._('Versi penawaran %s sudah tidak aktif. Susun ulang.', version.display_name if version else line.product_tmpl_id.display_name))
        return out

    def action_retire(self):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Kreatif yang dapat memensiunkan katalog.'))
        for rec in self:
            rec._retire(self.env._('Dipensiunkan manual oleh %s', self.env.user.name))
        return True

    def _retire(self, reason):
        for rec in self.sudo().filtered(lambda r: r.state in ('compiled', 'released')):
            internal(rec).write({'state': 'retired', 'retired_reason': reason})
            self.env['pi.decision']._log('asset_retired', rec, 'retired', self.env._('Katalog %s dipensiunkan', rec.name), reason=reason)
            rec.message_post(body=self.env._('Katalog dipensiunkan: %s', reason))
            self.env['clickerp.domain.event']._emit('pi.catalog.retired', rec, {'reason': reason}, key=f'pi.catalog.retired:{rec.id}')
            self.env['pi.creative.tasks'].create_for('creative.catalog.retired', rec, owner=rec.create_uid)

    def action_reopen(self):
        for rec in self:
            if rec.state != 'retired':
                raise UserError(self.env._('Hanya katalog yang dipensiunkan yang dapat dibuka kembali sebagai draf.'))
            internal(rec.sudo()).write({'state': 'draft', 'retired_reason': False, 'valid_until': False})
            rec.message_post(body=self.env._('Dibuka kembali sebagai Draf. Susun ulang agar memakai versi penawaran terbaru.'))
        return True

    def action_open_asset(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'clickerp.documents.document', 'res_id': self.asset_id.id, 'view_mode': 'form'}


class CatalogLine(models.Model):
    _name = 'pi.catalog.line'
    _description = 'Isi Katalog'
    _order = 'catalog_id, sequence, id'

    catalog_id = fields.Many2one('pi.catalog', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='catalog_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='restrict', index=True)
    included = fields.Boolean('Termuat', readonly=True)
    exclusion_reason = fields.Char('Alasan Dikecualikan', readonly=True)
    offer_version_id = fields.Many2one('pi.offer.version', 'Versi Penawaran Tersemat', readonly=True, ondelete='restrict', index=True)
    spec_revision = fields.Integer('Revisi Spesifikasi Saat Disusun', readonly=True)
    selling_price = fields.Monetary('Harga pada Versi', currency_field='currency_id', related='offer_version_id.selling_price')
    currency_id = fields.Many2one(related='offer_version_id.currency_id')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Isi katalog dibuat oleh tombol "Susun".'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Isi katalog dibuat oleh tombol "Susun".'))
        return super().write(vals)
