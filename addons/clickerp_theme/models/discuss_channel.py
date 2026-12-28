"""Siapa yang boleh membuka sebuah channel, ditanyakan saat membuatnya dan ditulis di kepalanya.

Penjaganya tetap aturan inti Odoo: channel dibatasi grup (`group_public_id`), sedangkan "hanya yang diundang" memakai jenis percakapan
"group" karena channel biasa selalu bisa dibuka semua anggota grupnya walau tidak diundang."""
from odoo import api, fields, models
from odoo.exceptions import UserError

JOIN = [('employees', 'Semua karyawan'), ('group', 'Grup tertentu'), ('invited', 'Hanya yang diundang')]


class DiscussChannel(models.Model):
    _inherit = 'discuss.channel'

    join_policy = fields.Selection(JOIN, 'Yang Bisa Membuka', compute='_compute_join_policy')
    # hanya untuk membuat channel lewat formulir: sengaja tanpa bawaan, supaya tidak ada channel yang terbuka tanpa disadari pembuatnya
    join_choice = fields.Selection(JOIN, 'Siapa yang boleh bergabung', store=False, help=(
        'Semua karyawan: siapa pun di perusahaan bisa mencari, membuka, dan membaca isinya.\n'
        'Grup tertentu: hanya orang di grup itu yang bisa membukanya.\n'
        'Hanya yang diundang: tidak terlihat orang lain; tampil di bagian percakapan grup.'))

    def _everyone_groups(self):
        """Grup yang otomatis dimiliki setiap karyawan: membatasi channel dengan grup ini sama saja membukanya untuk semua."""
        return self.env.ref('base.group_user').sudo().all_implied_ids

    @api.depends('channel_type', 'group_public_id')
    def _compute_join_policy(self):
        everyone = self._everyone_groups()
        for channel in self:
            if channel.channel_type == 'channel':
                group = channel.group_public_id.sudo()
                channel.join_policy = 'group' if group and group not in everyone else 'employees'
            else:
                channel.join_policy = 'invited' if channel.channel_type == 'group' else False

    @api.onchange('join_choice')
    def _onchange_join_choice(self):
        if self.join_choice == 'group' and self.group_public_id.sudo() <= self._everyone_groups():
            self.group_public_id = False
        elif self.join_choice == 'employees':
            self.group_public_id = self.env.ref('base.group_user')

    @api.model_create_multi
    def create(self, vals_list):
        everyone = self._everyone_groups()
        for vals in vals_list:
            policy = vals.pop('join_choice', False)
            if policy == 'employees':
                vals['group_public_id'] = self.env.ref('base.group_user').id
            elif policy == 'group' and (not vals.get('group_public_id') or vals['group_public_id'] in everyone.ids):
                raise UserError(self.env._('Pilih grup yang boleh membuka channel ini, atau pilih "Semua karyawan" bila memang untuk semua.'))
            elif policy == 'invited':
                if vals.get('is_readonly'):
                    raise UserError(self.env._('Channel yang hanya bisa ditulis admin harus dibuka untuk semua karyawan atau grup tertentu. Hapus centang itu, atau ganti siapa yang boleh bergabung.'))
                vals.update(channel_type='group', group_public_id=False, group_ids=False, discuss_category_id=False)
        return super().create(vals_list)

    @api.model
    def _create_channel(self, name, group_id, is_readonly=False):
        # bawaan inti: grup yang tidak ditemukan dianggap "tanpa batas", jadi channelnya terbuka untuk siapa pun
        if group_id and not self.env['res.groups'].search_count([('id', '=', group_id)], limit=1):
            raise UserError(self.env._('Grup yang dipilih tidak ada lagi. Channel belum dibuat; pilih grup lain.'))
        return super()._create_channel(name, group_id, is_readonly=is_readonly)

    @api.model
    def get_join_groups(self):
        """Pilihan "Grup tertentu": grup yang diikuti pengguna (administrator: semua), tanpa grup yang isinya semua karyawan."""
        user = self.env.user
        if not user._is_internal():
            return []
        # sudo: res.groups - hanya nama dan jumlah orangnya
        groups = self.env['res.groups'].sudo().search([('privilege_id', '!=', False), ('share', '=', False)]) if user._is_system() else user.sudo().all_group_ids
        groups = groups.filtered(lambda g: g.privilege_id and not g.share and g.all_users_count) - self._everyone_groups()
        return [{'id': g.id, 'name': g.full_name, 'count': g.all_users_count} for g in groups.sorted(lambda g: g.full_name.lower())]

    def _store_channel_fields(self, res):
        super()._store_channel_fields(res)
        res.attr('join_policy', predicate=lambda channel: channel.channel_type == 'channel')

    def _sync_field_names(self, res):
        super()._sync_field_names(res)
        res[None].attr('join_policy', predicate=lambda channel: channel.channel_type == 'channel')
