"""Beranda ClickPublish: yang menunggu giliran pembacanya, dan yang perlu diperhatikan. Hanya membaca, dengan hak penggunanya."""
from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import format_date

from .request import CLOSED, PI_USER

SHOWN = 8
TURNS = ('pi.creative.request', 'pi.content', 'pi.content.version', 'pi.publication', 'pi.product.website', 'pi.catalog', 'clickerp.documents.document')


class PublishHome(models.AbstractModel):
    _name = 'clickerp.publish.home'
    _description = 'Beranda ClickPublish'

    @api.model
    def get_data(self):
        if not self.env.user._is_internal():
            raise AccessError(self.env._('Halaman ini hanya untuk karyawan.'))
        team = self.env.user.has_group(PI_USER)
        return {'team': team, 'turns': self._turns(), 'requests': self._requests(team), 'almost': self._almost() if team else None, 'problems': self._problems() if team else None}

    def _turns(self):
        """Diambil dari Pekerjaan Saya, jadi isinya tidak pernah berbeda dengan daftar itu."""
        items = self.env['clickerp.my.work'].get_items()['items']
        approvals = self.env['clickerp.approval.request'].sudo().browse([i['res_id'] for i in items if i['kind'] == 'approval'])
        about = {a.id: a.res_model for a in approvals}
        tasks = {t.id: t.pi_origin_model for t in self.env['project.task'].sudo().browse([i['id'] for i in items if i['kind'] == 'task'])}
        mine = [i for i in items if {'approval': about, 'task': tasks}.get(i['kind'], {}).get(i['res_id'], i['model']) in TURNS]
        rows = [{'key': i['key'], 'model': i['model'], 'id': i['res_id'], 'title': i['title'], 'sub': ' · '.join(filter(None, [i['origin'], i['sub']])), 'chip': i['date_label'], 'late': i['bucket'] == 'late'}
                for i in mine if i['res_id']]
        return {'rows': rows[:SHOWN], 'total': len(rows)}

    def _requests(self, team):
        Request = self.env['pi.creative.request']
        domain = [('state', 'not in', CLOSED)] + ([] if team else [('requester_id', '=', self.env.uid)])
        today = fields.Date.context_today(self)
        found = Request.search(domain, order='due_date, priority desc, id desc', limit=SHOWN)
        rows = [{'key': r.id, 'model': r._name, 'id': r.id, 'title': r.title, 'chip': format_date(self.env, r.due_date) if r.due_date else '', 'late': bool(r.due_date and r.due_date < today),
                 'sub': ' · '.join([r.name, r.progress, r.assignee_id.sudo().name or self.env._('belum ada pelaksana')])} for r in found]
        return {'rows': rows, 'total': Request.search_count(domain)}

    def _almost(self):
        Row = self.env['clickerp.product.readiness']
        base = [('company_id', 'in', self.env.companies.ids)]
        domain = [*base, ('missing_count', 'in', (1, 2)), ('lack_status', '=', False)]
        rows = [{'key': r.id, 'model': r._name, 'id': r.id, 'title': r.product_tmpl_id.display_name, 'sub': self.env._('Kurang: %s', r.missing), 'chip': '', 'late': False}
                for r in Row.search(domain, order='missing_count, id', limit=SHOWN)]
        return {'rows': rows, 'total': Row.search_count(domain), 'ready': Row.search_count([*base, ('ready', '=', True)]), 'all': Row.search_count(base)}

    def _problems(self):
        Pub, Page = self.env['pi.publication'], self.env['pi.product.website']
        labels = dict(Pub._fields['state']._description_selection(self.env))
        pubs = Pub.search([('state', 'in', ('broken', 'unpublish_requested', 'stale'))], order='id desc')
        pages = Page.search([('broken', '=', True)], order='id desc')
        barred = Page.search([('intent', '=', 'do_not_publish'), ('url', '!=', False), ('broken', '=', False)], order='id desc').filtered(lambda p: p.publication_state == 'forbidden')
        rows = [{'key': f'p{p.id}', 'model': p._name, 'id': p.id, 'title': p.display_name, 'sub': (p.block_reason or p.last_error or '').split('\n')[0], 'chip': labels[p.state], 'late': p.state == 'broken'} for p in pubs[:SHOWN]]
        rows += [{'key': f'h{p.id}', 'model': p._name, 'id': p.id, 'title': p.display_name, 'sub': p.last_error or '', 'chip': self.env._('Tautan rusak'), 'late': True} for p in pages[:SHOWN - len(rows)]]
        rows += [{'key': f'l{p.id}', 'model': p._name, 'id': p.id, 'title': p.display_name, 'sub': self.env._('Tarik halamannya, lalu kosongkan alamatnya di sini'), 'chip': self.env._('Dilarang, masih tayang'), 'late': True} for p in barred[:SHOWN - len(rows)]]
        return {'rows': rows, 'total': len(pubs) + len(pages) + len(barred)}
