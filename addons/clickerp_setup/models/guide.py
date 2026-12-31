"""Pemandu Persiapan: menjalankan pemeriksanya dan menyusun halamannya menurut hak pembacanya."""
import logging

from odoo import api, models
from odoo.exceptions import AccessError, UserError

from ..registry import DONE, LEVELS, MISSING, OFF, REVIEW, SECTIONS, STEPS

_logger = logging.getLogger(__name__)
READERS = ('base.group_system', 'clickerp_roles.role_director')      # melihat semua bagian
SETTINGS = 'base_setup.action_general_configuration'


class SetupGuide(models.AbstractModel):
    _name = 'clickerp.setup.guide'
    _description = 'Pemandu Persiapan'

    @api.model
    def _in_groups(self, groups):
        user = self.env.user
        return any(self.env.ref(group, raise_if_not_found=False) and user.has_group(group) for group in groups)

    @api.model
    def _visible_steps(self):
        """Langkah yang modulnya terpasang dan boleh dilihat pengguna ini."""
        if self.env.user.share:
            return []
        everything = self._in_groups(READERS)
        return [step for step in STEPS.values() if all(model in self.env for model in step.needs) and (everything or self._in_groups(step.groups))]

    @api.model
    def _check(self, step, company):
        """(hasil, keterangan). Pemeriksa yang gagal tidak pernah terbaca sebagai beres."""
        env = self.env(su=True, context={'lang': self.env.lang, 'tz': self.env.context.get('tz'), 'allowed_company_ids': company.ids})
        try:
            with self.env.cr.savepoint(flush=False):
                result = step.check(env, company.with_env(env))
        except Exception:  # noqa: BLE001
            _logger.warning('Langkah persiapan %s tidak bisa diperiksa', step.key, exc_info=True)
            return 'error', self.env._('Belum bisa diperiksa. Buka halamannya untuk memastikan.')
        state, detail = result if isinstance(result, tuple) else (result, '')
        return state, detail or ''

    @api.model
    def _row(self, step, company, skipped):
        state, detail = self._check(step, company)
        if state == OFF:
            return None
        skip = skipped.get(step.key)
        if skip and state != DONE and step.level != 'must':
            state, detail = 'skipped', self.env._('%(who)s: %(why)s', who=skip.user_id.name, why=skip.reason)
        elif state == MISSING and step.level == 'must':
            state = 'blocking'
        elif state in (MISSING, REVIEW, 'error'):
            state = 'open'
        mine = self._in_groups(('base.group_system', *step.groups))
        return {'key': step.key, 'title': step.title, 'why': step.why, 'who': step.who, 'state': state, 'detail': detail, 'mine': mine, 'can_skip': mine and step.level != 'must',
                'target': self._open_target(step)}

    @api.model
    def _open_target(self, step):
        """Tujuan tombolnya, atau None bila pengguna ini tidak bisa membuka halamannya."""
        try:
            target = self.env['clickerp.guide.service'].sudo(False)._target(SETTINGS if step.setting else step.open)
        except ValueError:
            return None
        if not target['allowed']:
            return None
        if step.setting:
            return {'action': SETTINGS, 'context': {'module': step.setting[0], 'clickerp_setting': step.setting[1]}}
        if step.open == 'base.action_res_company_form':
            return {'action': {'type': 'ir.actions.act_window', 'res_model': 'res.company', 'res_id': self.env.company.id, 'views': [[False, 'form']], 'name': self.env.company.name}, 'context': {}}
        return {'action': step.open, 'context': {}}

    @api.model
    def get_page(self):
        steps, company = self._visible_steps(), self.env.company
        if not steps:
            raise AccessError(self.env._('Persiapan dikerjakan administrator dan manajer tiap bagian.'))
        skipped = {skip.key: skip for skip in self.env['clickerp.setup.skip'].sudo().search([('company_id', '=', company.id)])}
        sections = []
        for key, (title, icon) in SECTIONS.items():
            rows = [row for step in steps if step.section == key and (row := self._row(step, company, skipped))]
            if rows:
                rows.sort(key=lambda row: ('blocking', 'open', 'skipped', 'done').index(row['state']))
                sections.append({'key': key, 'title': title, 'icon': icon, 'steps': rows, **self._count(rows)})
        every = [row for section in sections for row in section['steps']]
        return {'company': company.name, 'sections': sections, **self._count(every)}

    @staticmethod
    def _count(rows):
        states = [row['state'] for row in rows]
        return {'total': len(states), 'ready': sum(state in ('done', 'skipped') for state in states), 'blocking': states.count('blocking'), 'open': states.count('open')}

    @api.model
    def _own_step(self, key):
        step = next((step for step in self._visible_steps() if step.key == key), None)
        if not step or not self._in_groups(('base.group_system', *step.groups)):
            raise AccessError(self.env._('Langkah ini dikerjakan orang lain.'))
        return step

    @api.model
    def skip(self, key, reason):
        step, reason = self._own_step(key), ' '.join((reason or '').split())
        if step.level not in LEVELS or step.level == 'must':
            raise UserError(self.env._('“%s” tidak bisa dilewati, karena pekerjaan pertama akan salah atau berhenti tanpa ini.', step.title))
        if len(reason) < 5:
            raise UserError(self.env._('Tulis alasannya, supaya orang lain tahu mengapa langkah ini dilewati.'))
        self.unskip(key)
        self.env['clickerp.setup.skip'].sudo().create({'company_id': self.env.company.id, 'key': key, 'reason': reason[:200], 'user_id': self.env.uid})
        return self.get_page()

    @api.model
    def unskip(self, key):
        self._own_step(key)
        self.env['clickerp.setup.skip'].sudo().search([('company_id', '=', self.env.company.id), ('key', '=', key)]).unlink()
        return self.get_page()


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    def _load_menus_blacklist(self):
        """Menunya hanya untuk yang punya langkah di dalamnya."""
        blocked = super()._load_menus_blacklist()
        menu = self.env.ref('clickerp_setup.menu_root', raise_if_not_found=False)
        return [*blocked, menu.id] if menu and not self.env['clickerp.setup.guide']._visible_steps() else blocked
