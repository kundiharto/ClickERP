"""Satu kalender untuk semua tanggal materi, konten, dan website. Hanya membaca: tanggalnya diubah di dokumennya masing-masing."""
from odoo import api, fields, models
from odoo.fields import Domain
from odoo.tools import SQL

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_core.models.util import pi_timezone

WRITE_DENIED_MODELS.add('clickerp.publish.agenda')
KINDS = [('request', 'Tenggat permintaan'), ('content', 'Rencana terbit'), ('publication', 'Publikasi'), ('expiry', 'Harga berakhir')]
SOURCES = {'request': 'request_id', 'content': 'content_id', 'publication': 'publication_id', 'expiry': 'catalog_id'}
READS = {'pi.creative.request': ('title', 'due_date', 'state', 'assignee_id', 'requester_id', 'company_id'), 'pi.content': ('title', 'planned_date', 'state', 'owner_id', 'company_id'),
         'pi.publication': ('planned_date', 'state', 'content_id', 'website_id', 'company_id'), 'pi.website': ('name',),
         'pi.catalog': ('title', 'name', 'valid_until', 'state', 'with_prices', 'company_id')}


class PublishAgenda(models.Model):
    _name = 'clickerp.publish.agenda'
    _description = 'Kalender ClickPublish'
    _order = 'date, id'
    _auto = False

    name = fields.Char('Judul', readonly=True)
    kind = fields.Selection(KINDS, 'Jenis', readonly=True)
    date = fields.Date('Tanggal', readonly=True)
    done = fields.Boolean('Selesai', readonly=True)
    user_id = fields.Many2one('res.users', 'Penanggung Jawab', readonly=True)
    requester_id = fields.Many2one('res.users', 'Pemohon', readonly=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', readonly=True)
    request_id = fields.Many2one('pi.creative.request', 'Permintaan', readonly=True)
    content_id = fields.Many2one('pi.content', 'Konten', readonly=True)
    publication_id = fields.Many2one('pi.publication', 'Publikasi', readonly=True)
    catalog_id = fields.Many2one('pi.catalog', 'Katalog', readonly=True)
    state_label = fields.Char('Keadaan', compute='_compute_state_label')
    source_readable = fields.Boolean(compute='_compute_source_readable', search='_search_source_readable')

    @property
    def _table_sql(self) -> SQL:
        zones = self.env['res.company'].sudo().with_context(active_test=False).search([])
        zone = SQL(', ').join(SQL('(%s::int, %s)', company.id, str(pi_timezone(self.env, company))) for company in zones)
        return SQL("""(
            SELECT r.id * 4 AS id, 'request' AS kind, r.title AS name, r.due_date AS date, r.state = 'delivered' AS done, r.assignee_id AS user_id, r.requester_id, r.company_id,
                   r.id AS request_id, NULL::int AS content_id, NULL::int AS publication_id, NULL::int AS catalog_id
              FROM pi_creative_request r WHERE r.due_date IS NOT NULL AND r.state != 'cancelled'
             UNION ALL
            SELECT c.id * 4 + 1, 'content', c.title, c.planned_date, c.state = 'published', c.owner_id, NULL, c.company_id, NULL, c.id, NULL, NULL
              FROM pi_content c WHERE c.planned_date IS NOT NULL AND c.state NOT IN ('archived', 'unpublished')
             UNION ALL
            SELECT p.id * 4 + 2, 'publication', c.title || ' @ ' || w.name, p.planned_date, p.state != 'scheduled', c.owner_id, NULL, p.company_id, NULL, NULL, p.id, NULL
              FROM pi_publication p JOIN pi_content c ON c.id = p.content_id JOIN pi_website w ON w.id = p.website_id
             WHERE p.planned_date IS NOT NULL AND p.state != 'unpublished'
             UNION ALL
            SELECT k.id * 4 + 3, 'expiry', k.title, ((k.valid_until - interval '1 second') AT TIME ZONE 'UTC' AT TIME ZONE z.tz)::date, FALSE, k.create_uid, NULL, k.company_id, NULL, NULL, NULL, k.id
              FROM pi_catalog k JOIN (VALUES %(zone)s) z(company_id, tz) ON z.company_id = k.company_id
             WHERE k.with_prices AND k.valid_until IS NOT NULL AND k.state IN ('compiled', 'released'))
        """, zone=zone, to_flush=[self.env[model]._fields[name] for model, names in READS.items() for name in names])

    def _source(self):
        self.ensure_one()
        return self[SOURCES[self.kind]]

    # ------------------------------------------------------------------ hak baca: mengikuti dokumennya, termasuk perusahaannya
    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_source_readable(self):
        """Dengan hak pengguna sendiri, juga saat dipanggil dari aturan akses yang berjalan sebagai sistem."""
        env = self.env(su=False)
        for kind, rows in self.grouped('kind').items():
            seen = set(rows[SOURCES[kind]].with_env(env)._filtered_access('read').ids)
            for row in rows:
                row.source_readable = row._source().id in seen

    def _search_source_readable(self, operator, value):
        if operator != 'in':
            return NotImplemented
        domains = []
        for name in SOURCES.values():
            Source = self.env(su=False)[self._fields[name].comodel_name].with_context(active_test=False)
            if Source.has_access('read'):
                domains.append(Domain(name, 'in', Source._search([])))
        readable = Domain.OR(domains)
        return readable if True in value else ~readable

    # ------------------------------------------------------------------ tampilan
    @api.depends('kind')
    def _compute_state_label(self):
        for row in self:
            source = row._source().sudo()
            row.state_label = dict(source._fields['state']._description_selection(self.env)).get(source.state)

    @api.depends('name', 'done')
    def _compute_display_name(self):
        for row in self:
            row.display_name = f'✓ {row.name}' if row.done else row.name

    def action_open_source(self):
        self.ensure_one()
        source = self._source()
        source.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': source._name, 'res_id': source.id, 'views': [(False, 'form')]}
