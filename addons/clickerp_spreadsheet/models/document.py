import json
import re
import uuid

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import BinaryBytes

from odoo.addons.clickerp_ai.models.ai_core import NOT_CONFIGURED

from . import rules, templates as tpl

START_REVISION = 'START_REVISION'
WRITE_TYPES = ('REMOTE_REVISION', 'REVISION_UNDONE', 'REVISION_REDONE', 'SNAPSHOT')
POSITION_TYPES = ('CLIENT_JOINED', 'CLIENT_MOVED', 'CLIENT_LEFT')
MAX_FORMULA = 500
AI_MAX_ROWS, AI_MAX_COLS = 200, 26


class Document(models.Model):
    _name = 'clickerp.documents.document'
    _inherit = ['clickerp.documents.document', 'spreadsheet.mixin']

    type = fields.Selection(selection_add=[('spreadsheet', 'Spreadsheet')], ondelete={'spreadsheet': 'set default'})
    collab_enabled = fields.Boolean('Edit Bersama (Waktu Nyata)', tracking=True,
                                    help='Beberapa orang dapat mengedit lembar yang sama sekaligus.')
    sheet_rev = fields.Integer('Nomor Revisi Lembar', default=0, copy=False)
    sheet_token = fields.Char(copy=False, default=lambda s: uuid.uuid4().hex, groups='base.group_user')
    sheet_version_date = fields.Datetime('Versi Terakhir Disimpan', copy=False)
    revision_ids = fields.One2many('clickerp.spreadsheet.revision', 'document_id', 'Revisi')

    # ------------------------------------------------------------------ data
    def _sheet_check(self, write=False):
        self.ensure_one()
        if self.type != 'spreadsheet':
            raise UserError(self.env._('Dokumen ini bukan spreadsheet.'))
        self.check_access('read')
        if write:
            self.check_access('write')
            if not self.can_edit:
                raise AccessError(self.env._('Anda tidak punya hak edit pada spreadsheet ini.'))
            if self.lock_user_id and self.lock_user_id != self.env.user \
                    and not self.env.user.has_group('clickerp_documents.group_documents_manager'):
                raise UserError(self.env._('Spreadsheet dikunci oleh %s.', self.lock_user_id.name))

    def _sheet_data(self):
        self.ensure_one()
        raw = self.sudo().spreadsheet_binary_data
        if not raw:
            return self._empty_spreadsheet_data()
        try:
            return json.loads(raw.content)
        except ValueError:
            raise UserError(self.env._('Isi spreadsheet rusak (bukan JSON yang valid).'))

    def _sheet_write(self, data, bump=True):
        self.ensure_one()
        vals = {'spreadsheet_binary_data': BinaryBytes(json.dumps(data).encode())}
        if bump:
            vals['sheet_rev'] = self.sheet_rev + 1
        self.write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('type') == 'spreadsheet':
                if not vals.get('name'):
                    vals['name'] = self.env._('Spreadsheet Tanpa Judul')
            else:
                vals.setdefault('spreadsheet_binary_data', False)  # jangan buat file kosong untuk dokumen biasa
        return super().create(vals_list)

    @api.depends('datas', 'name', 'type', 'spreadsheet_binary_data')
    def _compute_file(self):
        super()._compute_file()
        for rec in self.filtered(lambda r: r.type == 'spreadsheet'):
            rec.file_size = rec.spreadsheet_binary_data.size if rec.spreadsheet_binary_data else 0
            rec.mimetype = 'application/json'

    # ------------------------------------------------------------------ RPC editor
    def sheet_load(self):
        """Muat spreadsheet untuk editor: data, revisi (mode bersama), dan konteks."""
        self._sheet_check()
        data = self._sheet_data()
        revisions = []
        if self.collab_enabled:
            revisions = [json.loads(r.message) for r in self.sudo().revision_ids.sorted('id')]
        return {
            'id': self.id, 'name': self.name, 'data': data, 'revisions': revisions,
            'can_edit': bool(self.can_edit and not (self.lock_user_id and self.lock_user_id != self.env.user)),
            'locked_by': self.lock_user_id.name if self.lock_user_id else False,
            'collab': self.collab_enabled, 'rev': self.sheet_rev,
            'channel': 'clickerp_sheet:%s' % self.sudo().sheet_token,
            'user_name': self.env.user.name,
            'default_currency': self.env['res.currency'].get_company_currency_for_spreadsheet(),
        }

    def sheet_save(self, data, rev):
        """Simpan mode tunggal dengan pemeriksaan bentrok (revisi harus sama dengan yang dimuat)."""
        self._sheet_check(write=True)
        if self.collab_enabled:
            raise UserError(self.env._('Spreadsheet ini memakai edit bersama; perubahan disimpan otomatis per revisi.'))
        if rev != self.sheet_rev:
            return {'conflict': True, 'rev': self.sheet_rev}
        if not isinstance(data, dict) or 'sheets' not in data:
            raise UserError(self.env._('Data spreadsheet tidak valid.'))
        self._sheet_write(data)
        self._sheet_throttled_version()
        return {'conflict': False, 'rev': self.sheet_rev}

    def sheet_rename(self, name):
        self._sheet_check(write=True)
        name = (name or '').strip()
        if not name:
            raise UserError(self.env._('Nama tidak boleh kosong.'))
        self.name = name
        return True

    def _sheet_throttled_version(self, force=False):
        self.ensure_one()
        now = fields.Datetime.now()
        if force or not self.sheet_version_date or (now - self.sheet_version_date).total_seconds() > 600:
            self._sheet_add_version()
            self.sheet_version_date = now

    def _sheet_add_version(self):
        self.env['clickerp.documents.version'].sudo().create({
            'document_id': self.id, 'name': self.name,
            'datas': BinaryBytes(self.sudo().spreadsheet_binary_data.content) if self.sudo().spreadsheet_binary_data else False,
            'user_id': self.env.uid,
        })

    def sheet_save_version(self):
        self._sheet_check(write=True)
        self._sheet_throttled_version(force=True)
        return True

    def action_restore_version(self, version_id):
        """Untuk spreadsheet, versi menyimpan JSON lembar."""
        self.ensure_one()
        if self.type != 'spreadsheet':
            return super().action_restore_version(version_id)
        self._sheet_check(write=True)
        version = self.version_ids.filtered(lambda v: v.id == version_id)
        if not version or not version.datas:
            raise UserError(self.env._('Versi tidak ditemukan.'))
        self._sheet_write(json.loads(version.datas.content))
        self._sheet_reset_collab()
        return True

    def action_open_spreadsheet(self):
        self.ensure_one()
        self._sheet_check()
        return {
            'type': 'ir.actions.client', 'tag': 'clickerp_spreadsheet_editor', 'name': self.name,
            'params': {'doc_id': self.id}, 'context': {'doc_id': self.id},
        }

    # ------------------------------------------------------------------ kolaborasi
    def _sheet_current_revision_id(self):
        self.ensure_one()
        last = self.sudo().revision_ids.sorted('id')[-1:]
        if last:
            return last.revision_id
        return self._sheet_data().get('revisionId') or START_REVISION

    def _sheet_broadcast(self, message):
        self.ensure_one()
        self.env['bus.bus'].sudo()._sendone(
            'clickerp_sheet:%s' % self.sudo().sheet_token, 'clickerp_spreadsheet', {'doc_id': self.id, 'message': message})

    def sheet_message(self, message):
        """Terima pesan kolaborasi dari klien. Mengembalikan True bila diterima."""
        self._sheet_check(write=message.get('type') in WRITE_TYPES)
        if not self.collab_enabled:
            raise UserError(self.env._('Edit bersama tidak aktif pada spreadsheet ini.'))
        mtype = message.get('type')
        if mtype in POSITION_TYPES:
            self._sheet_broadcast(message)
            return True
        if mtype not in WRITE_TYPES:
            raise UserError(self.env._('Jenis pesan tidak dikenal: %s', mtype))
        if message.get('serverRevisionId') != self._sheet_current_revision_id():
            return False
        if mtype == 'SNAPSHOT':
            data = dict(message.get('data') or {})
            data['revisionId'] = message['nextRevisionId']
            self._sheet_write(data)
            self.sudo().revision_ids.unlink()
            self._sheet_broadcast({
                'type': 'SNAPSHOT_CREATED', 'serverRevisionId': message['serverRevisionId'],
                'nextRevisionId': message['nextRevisionId'], 'version': message.get('version')})
            return True
        self.env['clickerp.spreadsheet.revision'].sudo().create({
            'document_id': self.id, 'revision_id': message['nextRevisionId'], 'message': json.dumps(message)})
        self._sheet_broadcast(message)
        return True

    def _sheet_reset_collab(self):
        """Setelah data diubah dari server (sisip data, pulihkan versi): mulai riwayat revisi baru."""
        for rec in self:
            if rec.collab_enabled:
                data = rec._sheet_data()
                data['revisionId'] = uuid.uuid4().hex
                rec._sheet_write(data, bump=False)
                rec.sudo().revision_ids.unlink()
                rec._sheet_broadcast({'type': 'SNAPSHOT_CREATED', 'serverRevisionId': START_REVISION,
                                      'nextRevisionId': data['revisionId']})

    def action_toggle_collab(self):
        for rec in self:
            rec._sheet_check(write=True)
            rec.collab_enabled = not rec.collab_enabled
            data = rec._sheet_data()
            data['revisionId'] = uuid.uuid4().hex if rec.collab_enabled else START_REVISION
            rec._sheet_write(data)
            rec.sudo().revision_ids.unlink()
        return True

    # ------------------------------------------------------------------ penyisipan data (B)
    def _sheet_field_defs(self, model, field_names):
        if model not in self.env:
            raise UserError(self.env._('Model "%s" tidak ditemukan.', model))
        Model = self.env[model]
        Model.check_access('read')
        fields_info = []
        for name in field_names:
            field = Model._fields.get(name.split(':')[0])
            if not field or not field.store and not field.related:
                raise UserError(self.env._('Field "%(f)s" tidak ada atau tidak tersimpan pada %(m)s.', f=name, m=model))
            if field.type in ('binary', 'json', 'properties', 'many2many', 'one2many'):
                raise UserError(self.env._('Field "%s" bertipe %s dan tidak dapat dimasukkan.', name, field.type))
            fields_info.append(field)
        return fields_info

    def _sheet_next_id(self, data, key):
        nxt = int(data.get(key) or 1)
        data[key] = nxt + 1
        return str(nxt)

    def _sheet_insert_list(self, model, field_names, domain=None, limit=200, name=None, sheet_name=None, data=None):
        """Tambah definisi list Odoo + sheet berisi =ODOO.LIST. Mengembalikan (data, list_id)."""
        self.ensure_one()
        standalone = data is None
        data = self._sheet_data() if standalone else data
        defs = self._sheet_field_defs(model, field_names)
        if not defs:
            raise UserError(self.env._('Pilih minimal satu kolom.'))
        domain = domain or []
        self.env[model].search_count(domain, limit=1)  # validasi domain
        list_id = self._sheet_next_id(data, 'listNextId')
        label = name or self.env[model]._description or model
        data.setdefault('lists', {})[list_id] = {
            'model': model, 'domain': domain, 'context': {}, 'orderBy': [], 'id': list_id, 'name': label,
            'columns': [{'name': f.name, 'string': f.string} for f in defs], 'fieldMatching': {},
            'limit': limit,
        }
        sheet, styles = tpl.new_sheet(sheet_name or label, [['=ODOO.LIST("%s",%d)' % (list_id, max(1, int(limit)))]])
        tpl.append_sheet(data, sheet, styles)
        if standalone:
            self._sheet_write(data)
            self._sheet_reset_collab()
        return data, list_id

    def _sheet_insert_pivot(self, model, rows=None, cols=None, measures=None, domain=None, name=None,
                            sheet_name=None, data=None):
        self.ensure_one()
        standalone = data is None
        data = self._sheet_data() if standalone else data
        rows, cols, measures = rows or [], cols or [], measures or []
        self._sheet_field_defs(model, [f.split(':')[0] for f in rows + cols + [m for m in measures if m != '__count']])
        Model = self.env[model]
        domain = domain or []
        Model.search_count(domain, limit=1)

        def dim(spec):
            fname, _sep, gran = spec.partition(':')
            item = {'fieldName': fname}
            if Model._fields[fname].type in ('date', 'datetime'):
                item['granularity'] = gran or 'month'
            return item

        measure_defs = [{'id': m, 'fieldName': m} for m in (measures or ['__count'])]
        pivot_id = self._sheet_next_id(data, 'pivotNextId')
        label = name or '%s (Pivot)' % (Model._description or model)
        data.setdefault('pivots', {})[pivot_id] = {
            'type': 'ODOO', 'model': model, 'domain': domain, 'context': {}, 'id': pivot_id,
            'name': label, 'formulaId': pivot_id, 'fieldMatching': {},
            'rows': [dim(r) for r in rows], 'columns': [dim(c) for c in cols], 'measures': measure_defs,
        }
        sheet, styles = tpl.new_sheet(sheet_name or label, [['=PIVOT("%s")' % pivot_id]])
        tpl.append_sheet(data, sheet, styles)
        if standalone:
            self._sheet_write(data)
            self._sheet_reset_collab()
        return data, pivot_id

    # ------------------------------------------------------------------ templat (C)
    @api.model
    def sheet_templates(self):
        """Templat yang tersedia (model yang dibutuhkan harus terpasang)."""
        return [{'key': key, 'name': name, 'description': desc}
                for key, (name, desc, needs, _m) in tpl.TEMPLATES.items()
                if all(m in self.env and self.env[m].has_access('read') for m in needs)]

    def _tpl_blank(self, data):
        return data

    def _tpl_rab(self, data):
        rows = [
            ['RENCANA ANGGARAN BIAYA'], [],
            ['No', 'Uraian Pekerjaan', 'Volume', 'Satuan', 'Harga Satuan', 'Jumlah'],
        ]
        for i in range(1, 11):
            r = len(rows) + 1
            rows.append([i, None, None, None, None, '=IF(C%d="","",C%d*E%d)' % (r, r, r)])
        last = len(rows)
        rows += [
            [None, 'Subtotal', None, None, None, '=SUM(F4:F%d)' % last],
            [None, 'PPN 11%', None, None, None, '=F%d*0.11' % (last + 1)],
            [None, 'TOTAL', None, None, None, '=F%d+F%d' % (last + 1, last + 2)],
        ]
        sheet, styles = tpl.new_sheet('RAB', rows, widths=[40, 280, 80, 80, 130, 140],
                                      header_rows=(2,), title_rows=(0,), total_rows=(last + 2,))
        tpl.append_sheet(data, sheet, styles)
        data['sheets'] = [s for s in data['sheets'] if s.get('cells')]
        return data

    def _tpl_budget(self, data):
        rows = [['ANGGARAN VS REALISASI'], [], ['Pos', 'Anggaran', 'Realisasi', 'Selisih', 'Serapan']]
        for i in range(10):
            r = len(rows) + 1
            rows.append([None, None, None, '=IF(B%d="","",B%d-C%d)' % (r, r, r), '=IF(B%d="","",IF(B%d=0,0,C%d/B%d))' % (r, r, r, r)])
        last = len(rows)
        rows.append(['TOTAL', '=SUM(B4:B%d)' % last, '=SUM(C4:C%d)' % last, '=B%d-C%d' % (last + 1, last + 1),
                     '=IF(B%d=0,0,C%d/B%d)' % (last + 1, last + 1, last + 1)])
        sheet, styles = tpl.new_sheet('Anggaran', rows, widths=[240, 140, 140, 140, 100],
                                      header_rows=(2,), title_rows=(0,), total_rows=(last,))
        tpl.append_sheet(data, sheet, styles)
        data['sheets'] = [s for s in data['sheets'] if s.get('cells')]
        return data

    def _tpl_sales_by_customer(self, data):
        self._sheet_insert_pivot('sale.order', rows=['partner_id'], measures=['amount_total'],
                                 domain=[('state', 'in', ['sale', 'done'])], name='Penjualan per Pelanggan',
                                 sheet_name='Penjualan', data=data)
        return self._drop_empty_default(data)

    def _tpl_open_invoices(self, data):
        self._sheet_insert_list('account.move',
                                ['name', 'partner_id', 'invoice_date', 'invoice_date_due', 'amount_total', 'amount_residual'],
                                domain=[('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
                                        ('payment_state', 'in', ['not_paid', 'partial'])],
                                limit=500, name='Faktur Belum Lunas', sheet_name='Faktur', data=data)
        return self._drop_empty_default(data)

    def _tpl_purchase_by_vendor(self, data):
        self._sheet_insert_pivot('purchase.order', rows=['partner_id'], measures=['amount_total'],
                                 domain=[('state', 'in', ['purchase', 'done'])], name='Pembelian per Pemasok',
                                 sheet_name='Pembelian', data=data)
        return self._drop_empty_default(data)

    def _tpl_stock_by_product(self, data):
        self._sheet_insert_pivot('stock.quant', rows=['product_id'], measures=['quantity'],
                                 domain=[('location_id.usage', '=', 'internal')], name='Stok per Produk',
                                 sheet_name='Stok', data=data)
        return self._drop_empty_default(data)

    def _tpl_employees_by_department(self, data):
        self._sheet_insert_pivot('hr.employee', rows=['department_id'], measures=['__count'],
                                 name='Karyawan per Departemen', sheet_name='Karyawan', data=data)
        return self._drop_empty_default(data)

    @staticmethod
    def _drop_empty_default(data):
        sheets = data.get('sheets', [])
        if len(sheets) > 1:
            data['sheets'] = [s for s in sheets if s.get('cells')] or sheets[-1:]
        return data

    @api.model
    def sheet_create(self, name=None, folder_id=None, template='blank'):
        """Buat spreadsheet baru (kosong atau dari templat). Mengembalikan id dokumen."""
        if template not in tpl.TEMPLATES:
            raise UserError(self.env._('Templat tidak dikenal: %s', template))
        label, _desc, needs, method = tpl.TEMPLATES[template]
        if not all(m in self.env for m in needs):
            raise UserError(self.env._('Templat "%s" membutuhkan aplikasi yang belum terpasang.', label))
        folder = folder_id or self.env.context.get('default_folder_id') or self.env.ref('clickerp_documents.folder_inbox').id
        doc = self.create({'name': name or (label if template != 'blank' else self.env._('Spreadsheet Tanpa Judul')),
                           'type': 'spreadsheet', 'folder_id': folder})
        data = getattr(doc, method)(doc._empty_spreadsheet_data())
        if data.get('sheets') and not any(s.get('cells') for s in data['sheets']) and len(data['sheets']) > 1:
            data['sheets'] = data['sheets'][:1]
        doc._sheet_write(data)
        doc._sheet_add_version()
        return doc.id

    # ------------------------------------------------------------------ AI (D)
    def _sheet_ai_ask(self, system, user_text):
        return self.env['clickerp.ai.service'].ask_text('spreadsheet.ai', system, user_text, max_tokens=4000)

    @staticmethod
    def _sheet_ai_json(text):
        match = re.search(r'\{.*\}', text, re.S)
        if not match:
            raise UserError('AI tidak mengembalikan JSON yang bisa dibaca.')
        try:
            return json.loads(match.group(0))
        except ValueError:
            raise UserError('Jawaban AI bukan JSON yang valid.')

    def _sheet_validate_grid(self, rows):
        if not isinstance(rows, list) or not rows:
            raise UserError(self.env._('AI tidak memberi isi lembar.'))
        if len(rows) > AI_MAX_ROWS:
            raise UserError(self.env._('Lembar dari AI terlalu besar (maks %s baris).', AI_MAX_ROWS))
        clean = []
        for row in rows:
            if not isinstance(row, list) or len(row) > AI_MAX_COLS:
                raise UserError(self.env._('Baris dari AI tidak valid (maks %s kolom).', AI_MAX_COLS))
            out = []
            for cell in row:
                if cell is None:
                    out.append(None)
                elif isinstance(cell, bool) or not isinstance(cell, (str, int, float)):
                    raise UserError(self.env._('Isi sel dari AI harus teks atau angka.'))
                else:
                    text = str(cell)
                    if text.startswith('=') and len(text) > MAX_FORMULA:
                        raise UserError(self.env._('Rumus dari AI terlalu panjang.'))
                    out.append(text)
            clean.append(out)
        return clean

    def sheet_ai_build(self, prompt):
        """Tambahkan sheet baru dari deskripsi (AI). Isi divalidasi sebelum ditulis."""
        self._sheet_check(write=True)
        system = (
            'Anda membantu menyusun lembar kerja spreadsheet berbahasa Indonesia. Jawab HANYA JSON: '
            '{"title": "nama sheet", "rows": [["sel A1","sel B1"],["..."]], "header_rows": [0], "widths": [200,100], '
            '"blocks": [{"type":"list","model":"sale.order","fields":["name"],"domain":[],"limit":100,"title":"..."},'
            '{"type":"pivot","model":"sale.order","rows":["partner_id"],"cols":[],"measures":["amount_total"],"domain":[],"title":"..."}]}. '
            'Sel berisi teks, angka, atau rumus yang diawali "=" (fungsi spreadsheet standar, bahasa Inggris, pemisah koma). '
            '"blocks" opsional untuk menarik data ClickERP; hanya pakai model dan field yang umum. Maksimal 200 baris dan 26 kolom.')
        try:
            answer = self._sheet_ai_ask(system, prompt)
        except UserError as exc:
            if exc.args[0] != NOT_CONFIGURED:
                raise
            return self._sheet_build_by_rule(prompt)
        spec = self._sheet_ai_json(answer)
        data = self._sheet_data()
        title = str(spec.get('title') or self.env._('Lembar AI'))[:60]
        if spec.get('rows'):
            rows = self._sheet_validate_grid(spec['rows'])
            header = [i for i in spec.get('header_rows', []) if isinstance(i, int) and 0 <= i < len(rows)]
            widths = [w for w in spec.get('widths', []) if isinstance(w, (int, float))][:AI_MAX_COLS]
            sheet, styles = tpl.new_sheet(title, rows, widths=[int(min(max(w, 40), 600)) for w in widths],
                                          header_rows=header)
            tpl.append_sheet(data, sheet, styles)
        for block in (spec.get('blocks') or [])[:3]:
            if not isinstance(block, dict):
                continue
            try:
                if block.get('type') == 'list':
                    self._sheet_insert_list(block['model'], list(block.get('fields') or []), block.get('domain') or [],
                                            min(int(block.get('limit') or 100), 1000), block.get('title'), data=data)
                elif block.get('type') == 'pivot':
                    self._sheet_insert_pivot(block['model'], list(block.get('rows') or []), list(block.get('cols') or []),
                                             list(block.get('measures') or []), block.get('domain') or [],
                                             block.get('title'), data=data)
            except (KeyError, ValueError, TypeError) as exc:
                raise UserError(self.env._('Blok data dari AI tidak valid: %s', exc))
        if not spec.get('rows') and not spec.get('blocks'):
            raise UserError(self.env._('AI tidak memberi isi lembar.'))
        if len(data.get('sheets', [])) > 1:
            data['sheets'] = [s for s in data['sheets'] if s.get('cells')] or data['sheets']
        self._sheet_write(data)
        self._sheet_reset_collab()
        self.message_post(body=self.env._('Sheet dibuat oleh AI dari permintaan: %s', prompt[:300]))
        return True

    def _sheet_build_by_rule(self, prompt):
        """Tanpa kunci AI: tambahkan templat bawaan yang paling cocok dengan deskripsi."""
        options = {t['key']: (t['name'], t['description']) for t in self.sheet_templates() if t['key'] != 'blank'}
        key = rules.best_match(prompt, options)
        if not key:
            raise UserError(self.env._('AI belum aktif dan tidak ada templat yang jelas cocok. Sebutkan salah satu: %s.',
                                       ', '.join(name for name, _desc in options.values())))
        data = getattr(self, tpl.TEMPLATES[key][3])(self._sheet_data())
        self._sheet_write(data)
        self._sheet_reset_collab()
        self.message_post(body=self.env._('Tanpa AI: templat "%s" ditambahkan.', options[key][0]))
        return True

    def sheet_ai_formula(self, prompt, context=''):
        """Tulis rumus dari deskripsi; mengembalikan teks rumus (tidak menulis ke lembar)."""
        self._sheet_check()
        system = ('Anda ahli rumus spreadsheet. Jawab HANYA JSON: {"formula": "=...", "explanation": "penjelasan singkat bahasa Indonesia"}. '
                  'Gunakan fungsi standar (bahasa Inggris, pemisah koma).')
        try:
            answer = self._sheet_ai_ask(system, '%s\nKonteks: %s' % (prompt, context))
        except UserError as exc:
            found = rules.formula(prompt) if exc.args[0] == NOT_CONFIGURED else None
            if not found:
                raise
            return found
        spec = self._sheet_ai_json(answer)
        formula = str(spec.get('formula') or '')
        if not formula.startswith('=') or len(formula) > MAX_FORMULA:
            raise UserError(self.env._('AI tidak memberi rumus yang valid.'))
        return {'formula': formula, 'explanation': str(spec.get('explanation') or '')[:1000]}

    def sheet_ai_explain(self, formula):
        self._sheet_check()
        system = 'Jelaskan rumus spreadsheet berikut secara singkat dalam bahasa Indonesia, langkah demi langkah. Jawab teks biasa.'
        try:
            return self._sheet_ai_ask(system, str(formula)[:MAX_FORMULA])[:3000]
        except UserError as exc:
            found = rules.explain(str(formula)) if exc.args[0] == NOT_CONFIGURED else None
            if not found:
                raise
            return found
