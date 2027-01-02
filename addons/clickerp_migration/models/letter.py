"""Templat email penawaran milik tiap sales, masuk ke Profil Sales orangnya."""
import re

from odoo import models

from odoo.addons.clickerp_quotation.models.sales_template import EMAIL_BODY, SUBJECT

from ..lib import letters
from .partner import ref

NAMED = re.compile(r'^\s*(?:sales order|quotation|penawaran)\s*:\s*(.+?)\s*$', re.I)      # “Sales Order: Dimas”
OPENING = EMAIL_BODY[:EMAIL_BODY.index('<p>Hormat kami')]


class LetterWorker(models.AbstractModel):
    _name = 'clickerp.migration.letter'
    _inherit = 'clickerp.migration.worker'
    _description = 'Migrasi Templat Email Sales'
    _title, _model, _wanted = 'Templat email tiap sales', 'mail.template', ('name', 'subject', 'body_html', 'create_uid')

    def _reasons(self):
        return {'general': self.env._('Bukan milik satu sales, atau orangnya sudah tidak aktif'), 'manual': self.env._('Susunannya perlu ditulis ulang di Profil Sales'), 'empty': self.env._('Kosong')}

    def _scope(self, source):
        return [('model', '=', 'sale.order')]

    def _owner(self, part, old):
        """Karyawan aktif yang namanya disebut di nama templatnya. Bila ada dua orang, yang membuatnya."""
        found = NAMED.match(old.get('name') or '')
        if not found:
            return self.env['res.users']
        called = found[1].lower().split()
        people = self.env['res.users'].search([('share', '=', False), ('active', '=', True), ('company_ids', 'in', part.migration_id.company_id.ids)]).filtered(lambda user: called == user.name.lower().split()[:len(called)])
        if len(people) > 1:
            people &= people.browse(self.env['clickerp.migration.item']._map(part.migration_id, 'user', [ref(old.get('create_uid'))]).values())
        return people if len(people) == 1 else people.browse()

    def _load(self, part, items):
        Profile, Template = self.env['clickerp.sales.profile'], self.env['clickerp.sales.template']
        for item in items:
            old, owner = item.payload, self._owner(part, item.payload)
            if not owner:
                item.write({'status': 'skipped', 'reason': 'general'})
                continue
            try:
                body, subject = letters.letter(old.get('body_html')), letters.plain(old.get('subject') or '') or SUBJECT
            except letters.Unknown:
                item.write({'status': 'skipped', 'reason': 'manual'})
                continue
            if not re.sub(r'<[^>]+>|&nbsp;|\s', '', body):
                item.write({'status': 'skipped', 'reason': 'empty'})
                continue
            values = {'subject': subject, 'body_html': body if letters.opens_politely(body) else OPENING + body}      # yang isinya hanya tanda tangan diberi pembuka baku
            if template := Template.browse(item.res_id).exists():
                item._settle(template, values)
                continue
            profile = Profile.search([('user_id', '=', owner.id)], limit=1) or Profile.create({'user_id': owner.id})
            item._remember(Template.create({**values, 'profile_id': profile.id, 'channel': 'email', 'name': self.env._('Penawaran')}), list(values))
