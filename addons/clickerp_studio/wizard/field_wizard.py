"""Kolom kustom lewat formulir (administrator), tanpa AI. Validasi dan pembuatannya sama dengan jalur AI."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_ai.models.ai_tools import ToolError

from ..models.customize import FIELD_TYPES, PREFIX, clean_custom_field, slugify


class FieldWizard(models.TransientModel):
    _name = 'clickerp.studio.field.wizard'
    _inherit = ['clickerp.studio.wizard.mixin']
    _description = 'Kolom Baru'

    name = fields.Char('Nama Kolom')
    field_type = fields.Selection(list(FIELD_TYPES.items()), 'Jenis Isian', default='char', required=True)
    options = fields.Text('Pilihan', help='Satu pilihan per baris, 2 sampai 20 pilihan.')
    place = fields.Selection([('form', 'Di formulir utama'), ('tab', 'Di tab “Kolom Tambahan”')], 'Letak', default='form', required=True,
                             help='Pilih tab untuk kolom yang jarang diisi, supaya formulir utama tetap ringkas.')
    hint = fields.Char('Petunjuk', help='Muncul saat penunjuk diarahkan ke nama kolom.')
    technical_name = fields.Char('Nama Teknis', compute='_compute_technical_name')
    done_note = fields.Char(readonly=True)

    @api.model
    def _selection_model(self):
        return [(m, label) for m, label in super()._selection_model()
                if not m.startswith('clickerp.') and self.env[m]._auto and self.env[m].has_access('write')]

    @api.depends('name')
    def _compute_technical_name(self):
        for w in self:
            w.technical_name = PREFIX + slugify(w.name) if w.name else False

    def _definition(self):
        self.ensure_one()
        options = [o.strip() for o in (self.options or '').splitlines() if o.strip()] if self.field_type == 'selection' else []
        return {'model': self.model_name, 'label': self.name, 'type': self.field_type, 'options': options, 'place': self.place, 'help': self.hint}

    def action_create(self):
        self.ensure_one()
        try:
            field, placed = self.env['clickerp.studio.customizer'].add_field(self._definition())
        except ToolError as exc:
            raise UserError(str(exc)) from exc
        self.done_note = self.env._('Kolom “%s” sudah ditambahkan.', field.field_description) + ' ' + (
            self.env._('Muat ulang untuk melihatnya di formulir.') if placed else self.env._('Data ini belum punya formulir untuk menampilkannya.'))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kolom Baru'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def action_reload(self):
        return {'type': 'ir.actions.client', 'tag': 'reload'}
