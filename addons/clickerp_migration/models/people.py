"""Langkah Pengguna: peran diusulkan dari pekerjaannya, bukan dari hak lamanya, lalu disahkan administrator."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error
from ..lib import rules
from .partner import ref
from .quiet import QUIET

RECENT_DAYS, WORK_DAYS = 90, 365
SKIP = {'__system__', 'public', 'portaltemplate', 'default', 'template'}


class Migration(models.Model):
    _inherit = 'clickerp.migration'

    def _roles(self):
        privilege = self.env.ref('clickerp_roles.privilege_roles', raise_if_not_found=False)
        return privilege.sudo().group_ids if privilege else self.env['res.groups'].sudo()

    def _fetch_people(self, source):
        """Semua karyawan yang pernah punya akun, beserta yang dikerjakannya setahun terakhir."""
        today = fields.Datetime.now()
        since = fields.Datetime.to_string(fields.Datetime.subtract(today, days=WORK_DAYS))
        users = [user for user in source.rows('res.users', [('share', '=', False)], ['name', 'login', 'email', 'login_date', 'active', 'partner_id', 'lang'], order='id') if (user.get('login') or '').lower() not in SKIP]
        work, leads = {}, {ref(team['user_id']) for team in source.rows('crm.team', [('user_id', '!=', False)], ['user_id'])}
        for model, person, date, domain, role, label in rules.SIGNALS:
            for user, count in source.tally(model, [(date, '>=', since), *domain], person).items():
                work.setdefault(user, []).append([role, label, count])
        admins = {user['id'] for user in source.rows('res.users', [('groups_id.full_name', 'ilike', 'Administration / Settings')], ['login'])} if 'groups_id' in source.names('res.users') else set()
        jobs = {ref(row['user_id']): row.get('job_title') or (row.get('job_id') or [0, ''])[1] for row in source.rows('hr.employee', [('user_id', '!=', False)], ['user_id', 'job_title', 'job_id'])}
        self.env['clickerp.migration.item'].sudo()._take(self, 'user', [(user['id'], {**{key: value for key, value in user.items() if key not in ('id', 'write_date')}, 'work': work.get(user['id'], []),
                                                                                      'leads': user['id'] in leads, 'job': jobs.get(user['id']) or '', 'was_admin': user['id'] in admins}, {}) for user in users])

    @api.model
    def people(self, refresh=False):
        mine = self._mine()
        mine._need('admin', 'link', 'company')
        Item = self.env['clickerp.migration.item'].sudo()
        if refresh or not Item._find(mine, 'user'):
            mine._ask(mine._fetch_people)
        roles = mine._roles()
        ids = {role.get_external_id()[role.id]: role for role in roles}
        limit = fields.Datetime.to_string(fields.Datetime.subtract(fields.Datetime.now(), days=RECENT_DAYS))
        rows, have = [], {user.login.lower(): user for user in self.env['res.users'].sudo().with_context(active_test=False).search([])}
        for item in Item._find(mine, 'user'):
            old, done = item.payload, self.env['res.users'].sudo().browse(item.res_id).exists() or have.get(item.payload['login'].lower())     # yang dibuat sebelum migrasi sudah diputuskan perannya
            counts = {}
            for role, _label, count in old['work']:
                counts[role] = counts.get(role, 0) + count
            proposed = [ids[role].id for role in rules.propose_roles(counts, old['leads'], old.get('job')) if role in ids]
            recent = bool(old.get('login_date') and old['login_date'] >= limit)
            rows.append({'id': item.source_id, 'name': old['name'], 'login': old['login'], 'last': (old.get('login_date') or '')[:10], 'recent': recent, 'work': [f'{count} {label}' for _role, label, count in sorted(old['work'], key=lambda row: -row[2])],
                         'was_admin': old['was_admin'], 'job': old.get('job') or '', 'take': done.active if done else bool(recent and old.get('active')), 'roles': (roles & done.group_ids).ids if done else proposed, 'made': bool(done)})
        rows.sort(key=lambda row: (not row['take'], not row['recent'], row['name'].lower()))
        return {'rows': rows, 'roles': [{'id': role.id, 'name': role.name, 'area': role.role_area or ''} for role in roles]}

    @api.model
    def people_confirm(self, rows):
        """rows: [{id, take, roles}]. Yang tidak diambil tetap dibuat sebagai akun terarsip, supaya namanya terbaca di riwayat."""
        mine = self._mine()
        mine._need('admin', 'link', 'company')
        Item, Users, roles = self.env['clickerp.migration.item'].sudo(), self.env['res.users'].sudo().with_context(**QUIET, active_test=False), mine._roles()
        items, choice = Item._find(mine, 'user'), {row.get('id'): row for row in rows if isinstance(row, dict)}
        if set(choice) != set(items.mapped('source_id')):
            raise UserError(self.env._('Daftar penggunanya berubah. Muat ulang halamannya.'))
        if bare := [item.payload['name'] for item in items if choice[item.source_id]['take'] and not roles.browse(choice[item.source_id]['roles']) & roles]:
            raise UserError(self.env._('Pilih peran untuk: %s.', ', '.join(bare[:5])))
        base, have = self.env.ref('base.group_user'), {user.login.lower(): user for user in Users.search([])}
        for item in items:
            row, old = choice[item.source_id], item.payload
            take, wanted = bool(row['take']), roles.browse(row['roles']) & roles if row['take'] else roles.browse()
            user = Users.browse(item.res_id).exists() or have.get(old['login'].lower())
            if not user:
                user = Users.create({'name': old['name'], 'login': old['login'], 'email': old.get('email') or (old['login'] if '@' in old['login'] else False), 'active': take, 'company_id': mine.company_id.id,
                                     'company_ids': [(6, 0, mine.company_id.ids)], 'group_ids': [(6, 0, (base | wanted).ids)], **({'lang': old['lang']} if old.get('lang') in dict(self.env['res.lang'].get_installed()) else {})})
                if not take:
                    user.partner_id.active = False
            elif user != self.env.user:      # layar memperlihatkan keadaannya sekarang, jadi yang berbeda memang sengaja diubah
                if take:
                    user.partner_id.active = True
                user.write({'active': take, 'group_ids': [(3, role.id) for role in (roles & user.group_ids) - wanted] + [(4, role.id) for role in wanted - user.group_ids]})
                if not take:
                    user.partner_id.active = False
            item.write({'status': 'loaded', 'res_id': user.id})
        mine.people_by = self.env.user
        return self.page()

    @api.model
    def people_invite(self):
        """Undangan membuat kata sandi, untuk yang aktif dan belum pernah masuk."""
        mine = self._mine()
        mine._need('people')
        if not self.env['ir.mail_server'].sudo().search_count([], limit=1):
            raise guide_error(self.env, self.env._('Server email keluarnya belum diisi, jadi undangannya tidak akan terkirim.'), 'base.action_ir_mail_server_list', self.env._('Isi Server Email'))
        ids = self.env['clickerp.migration.item'].sudo()._find(mine, 'user').mapped('res_id')
        users = self.env['res.users'].sudo().browse(ids).exists().filtered(lambda user: user.active and user.email and not user.login_date and user != self.env.user)
        if users:
            users.with_context(create_user=True).action_reset_password()
        return len(users)
