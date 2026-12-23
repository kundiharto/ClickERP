import ast

from odoo import api, fields, models
from odoo.exceptions import UserError

DOC = 'clickerp.documents.document'
NUMERIC = ('integer', 'float', 'monetary')


class InsertWizard(models.TransientModel):
    _name = 'clickerp.spreadsheet.insert.wizard'
    _description = 'Sisipkan Data ke Spreadsheet'

    document_id = fields.Many2one(DOC, required=True, domain=[('type', '=', 'spreadsheet')],
                                  default=lambda s: s.env.context.get('default_document_id'))
    kind = fields.Selection([('list', 'Daftar (List)'), ('pivot', 'Pivot')], 'Jenis', default='list', required=True)
    model_id = fields.Many2one('ir.model', 'Model Data', required=True, ondelete='cascade',
                               domain=[('transient', '=', False)])
    model_name = fields.Char(related='model_id.model')
    domain = fields.Char('Filter', default='[]')
    name = fields.Char('Judul')
    limit = fields.Integer('Jumlah Baris Maks', default=200)
    field_ids = fields.Many2many('ir.model.fields', 'clickerp_sheet_ins_field_rel', 'wizard_id', 'field_id',
                                 string='Kolom (Daftar)', domain="[('model_id', '=', model_id), ('store', '=', True), ('ttype', 'not in', ['binary', 'one2many', 'many2many', 'json', 'properties'])]")
    row_field_ids = fields.Many2many('ir.model.fields', 'clickerp_sheet_ins_row_rel', 'wizard_id', 'field_id',
                                     string='Baris Pivot', domain="[('model_id', '=', model_id), ('store', '=', True), ('ttype', 'in', ['many2one', 'selection', 'char', 'date', 'datetime', 'boolean'])]")
    col_field_ids = fields.Many2many('ir.model.fields', 'clickerp_sheet_ins_col_rel', 'wizard_id', 'field_id',
                                     string='Kolom Pivot', domain="[('model_id', '=', model_id), ('store', '=', True), ('ttype', 'in', ['many2one', 'selection', 'char', 'date', 'datetime', 'boolean'])]")
    measure_ids = fields.Many2many('ir.model.fields', 'clickerp_sheet_ins_mea_rel', 'wizard_id', 'field_id',
                                   string='Ukuran Pivot', domain="[('model_id', '=', model_id), ('store', '=', True), ('ttype', 'in', ['integer', 'float', 'monetary'])]")

    def _domain(self):
        try:
            value = ast.literal_eval(self.domain or '[]')
        except (ValueError, SyntaxError):
            raise UserError(self.env._('Filter bukan domain yang valid.'))
        if not isinstance(value, list):
            raise UserError(self.env._('Filter harus berupa daftar domain.'))
        return value

    def action_insert(self):
        self.ensure_one()
        doc = self.document_id
        doc._sheet_check(write=True)
        model = self.model_id.model
        if self.kind == 'list':
            doc._sheet_insert_list(model, self.field_ids.mapped('name'), self._domain(),
                                   min(max(self.limit, 1), 5000), self.name)
        else:
            doc._sheet_insert_pivot(model, self.row_field_ids.mapped('name'), self.col_field_ids.mapped('name'),
                                    self.measure_ids.mapped('name'), self._domain(), self.name)
        return doc.action_open_spreadsheet()


class NewWizard(models.TransientModel):
    _name = 'clickerp.spreadsheet.new.wizard'
    _description = 'Spreadsheet Baru'

    name = fields.Char('Nama')
    folder_id = fields.Many2one('clickerp.documents.folder', 'Folder', required=True,
                                default=lambda s: s.env.context.get('default_folder_id') or s.env.ref(
                                    'clickerp_documents.folder_inbox', raise_if_not_found=False))
    template = fields.Selection(selection='_selection_template', string='Templat', default='blank', required=True)
    description = fields.Char(compute='_compute_description')

    @api.model
    def _selection_template(self):
        return [(t['key'], t['name']) for t in self.env[DOC].sheet_templates()]

    @api.depends('template')
    def _compute_description(self):
        info = {t['key']: t['description'] for t in self.env[DOC].sheet_templates()}
        for rec in self:
            rec.description = info.get(rec.template, '')

    def action_create(self):
        self.ensure_one()
        doc_id = self.env[DOC].sheet_create(self.name, self.folder_id.id, self.template)
        return self.env[DOC].browse(doc_id).action_open_spreadsheet()


class AiWizard(models.TransientModel):
    _name = 'clickerp.spreadsheet.ai.wizard'
    _description = 'Tanya AI untuk Spreadsheet'

    document_id = fields.Many2one(DOC, required=True, default=lambda s: s.env.context.get('default_document_id'))
    mode = fields.Selection([('build', 'Buat Sheet dari Deskripsi'), ('formula', 'Tulis Rumus'), ('explain', 'Jelaskan Rumus')],
                            'Tugas', default='build', required=True)
    prompt = fields.Text('Deskripsi / Rumus', required=True)
    result = fields.Text('Hasil', readonly=True)

    def action_run(self):
        self.ensure_one()
        doc = self.document_id
        if self.mode == 'build':
            doc.sheet_ai_build(self.prompt)
            return doc.action_open_spreadsheet()
        if self.mode == 'formula':
            res = doc.sheet_ai_formula(self.prompt)
            self.result = '%s\n\n%s' % (res['formula'], res['explanation'])
        else:
            self.result = doc.sheet_ai_explain(self.prompt)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Bantuan AI Spreadsheet'), 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'target': 'new'}
