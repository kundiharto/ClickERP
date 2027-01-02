from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_datetime

# Objek ini hanya bisa dipegang kode Python, jadi tidak dapat dipalsukan lewat konteks RPC.
CORRECTION = object()
MANAGER = 'sales_team.group_sale_manager'


class OwnershipMixin(models.AbstractModel):
    """Mencatat perubahan PJ, pencatat pertama, dan sumber lead. Pencatat pertama dan sumber lead terkunci setelah terisi."""
    _name = 'clickerp.ownership.mixin'
    _description = 'Pencatat Riwayat PJ'
    _ownership_owner_field = 'user_id'
    _ownership_source_field = None
    _ownership_triggers = ()  # field lain yang dapat mengubah PJ lewat perhitungan otomatis

    first_touch_user_id = fields.Many2one('res.users', 'Pencatat Pertama', readonly=True, copy=False, index='btree_not_null', ondelete='set null',
                                          help='Orang yang pertama kali mencatat data ini. Terisi sendiri dan terkunci. Koreksi hanya oleh Manajer Penjualan.')
    lead_source_locked = fields.Boolean(compute='_compute_lead_source_locked')
    ownership_timeline = fields.Html('Riwayat PJ', compute='_compute_ownership_timeline', compute_sudo=True, sanitize=False)

    def _compute_lead_source_locked(self):
        for rec in self:
            rec.lead_source_locked = bool(rec._ownership_source_field and rec._origin.id and rec._origin[rec._ownership_source_field])

    def _compute_ownership_timeline(self):
        groups = {}
        for line in self.env['clickerp.ownership.history'].search([('res_model', '=', self._name), ('res_id', 'in', self._origin.ids)]):
            groups.setdefault(line.res_id, []).append(line)
        kinds = dict(self.env['clickerp.ownership.history']._fields['kind']._description_selection(self.env))
        for rec in self:
            rows = [Markup('<li class="mb-2"><b>%s</b>: %s<br/><span class="text-muted small">%s · %s%s</span></li>') % (
                kinds[line.kind], line.summary, format_datetime(self.env, line.changed_at, dt_format='d MMM yyyy HH.mm'),
                self.env._('Sistem') if line.is_system and not line.changed_by_user_id else line.changed_by_user_id.name or self.env._('Sistem'),
                (Markup(' · %s') % self.env._('Alasan: %s', line.change_reason)) if line.change_reason else '') for line in groups.get(rec._origin.id, [])]
            owner = rec[self._ownership_owner_field]
            now = Markup('<p class="mb-2">%s <b>%s</b></p>') % (self.env._('PJ sekarang:'), owner.name or self.env._('belum ada'))
            rec.ownership_timeline = now + (Markup('<ul class="list-unstyled mb-0">%s</ul>') % Markup('').join(rows) if rows else Markup('<p class="text-muted mb-0">%s</p>') % self.env._('Belum pernah berganti sejak dicatat.'))

    # ------------------------------------------------------------------ potret dan catatan
    def _ownership_snapshot(self):
        owner, source = self._ownership_owner_field, self._ownership_source_field
        return {rec.id: (rec[owner], rec.first_touch_user_id, rec[source].display_name if source and rec[source] else '') for rec in self.sudo()}

    def _ownership_note(self, before, reason=False):
        user, system = self.env.user, self.env.su
        after, rows, empty = self._ownership_snapshot(), [], self.env['res.users']
        for rec in self.sudo():
            old, new = before.get(rec.id, (empty, empty, '')), after[rec.id]
            common = {'res_model': rec._name, 'res_id': rec.id, 'res_name': rec.display_name, 'changed_by_user_id': False if user._is_superuser() else user.id, 'is_system': system,
                      'change_reason': reason, 'first_touch_user_id': new[1].id, 'lead_source': new[2], 'company_id': rec.company_id.id if 'company_id' in rec._fields else False}
            names = [u.name if isinstance(u, models.BaseModel) else u for pair in zip(old, new) for u in pair]
            for index, kind in enumerate(('owner', 'first_touch', 'lead_source')):
                if old[index] == new[index] or (rec.id not in before and kind == 'first_touch'):
                    continue
                was, now = names[index * 2] or self.env._('kosong'), names[index * 2 + 1] or self.env._('kosong')
                row = {**common, 'kind': kind, 'summary': f'{was} → {now}'}
                if kind == 'owner':
                    row.update(previous_owner_id=old[0].id, new_owner_id=new[0].id)
                elif kind == 'first_touch':
                    row['previous_first_touch_user_id'] = old[1].id
                else:
                    row['previous_lead_source'] = old[2]
                rows.append(row)
        if rows:
            self.env['clickerp.ownership.history'].sudo().create(rows)

    @api.model_create_multi
    def create(self, vals_list):
        user = self.env.user
        author = user.id if not user.share and not user._is_superuser() else False
        # Nilai kiriman pemanggil diabaikan: pencatat pertama selalu pembuat yang sebenarnya.
        vals_list = [{**vals, 'first_touch_user_id': (vals.get('first_touch_user_id') if self.env.su else False) or author} for vals in vals_list]
        records = super().create(vals_list)
        records._ownership_note({})
        return records

    def write(self, vals):
        source = self._ownership_source_field
        watched = {self._ownership_owner_field, 'first_touch_user_id', source, *self._ownership_triggers} - {None}
        if not watched & set(vals):
            return super().write(vals)
        if not self.env.su and self.env.context.get('ownership_correction') is not CORRECTION:
            if 'first_touch_user_id' in vals and any(rec.first_touch_user_id.id != (vals['first_touch_user_id'] or False) for rec in self):
                raise AccessError(self.env._('Pencatat pertama terkunci. Hanya Manajer Penjualan yang dapat mengoreksinya lewat “Koreksi Atribusi”.'))
            if source and source in vals and any(rec[source] and rec[source].id != (vals[source] or False) for rec in self):
                raise AccessError(self.env._('Sumber lead sudah tercatat dan terkunci. Hanya Manajer Penjualan yang dapat mengoreksinya lewat “Koreksi Atribusi”.'))
        before = self._ownership_snapshot()
        result = super().write(vals)
        reason = self.env.context.get('ownership_reason')
        self._ownership_note(before, reason if isinstance(reason, str) else False)
        return result

    # ------------------------------------------------------------------ koreksi
    def action_ownership_correct(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Koreksi Atribusi'), 'res_model': 'clickerp.ownership.correction', 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'context': {'default_res_model': self._name, 'default_res_id': self.id}}

    def _ownership_correct(self, vals, reason):
        self.ensure_one()
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Penjualan yang dapat mengoreksi pencatat pertama dan sumber lead.'))
        if not (reason or '').strip():
            raise UserError(self.env._('Tulis alasan koreksinya.'))
        self.with_context(ownership_correction=CORRECTION, ownership_reason=reason.strip()).write(vals)
