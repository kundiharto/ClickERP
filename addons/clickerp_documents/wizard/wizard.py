import base64
import io
import re

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.pdf import PdfReader, PdfWriter


def _parse_ranges(text, total):
    """'1-2; 3; 5-' -> [[1,2],[3],[5..total]] (halaman 1-berbasis)."""
    groups = []
    for part in re.split(r'[;\n]+', text or ''):
        part = part.strip()
        if not part:
            continue
        pages = []
        for chunk in part.split(','):
            chunk = chunk.strip()
            m = re.fullmatch(r'(\d+)\s*-\s*(\d*)', chunk)
            if m:
                start, end = int(m.group(1)), int(m.group(2) or total)
                pages += list(range(start, end + 1))
            elif chunk.isdigit():
                pages.append(int(chunk))
            else:
                raise UserError(f'Rentang halaman tidak valid: "{chunk}".')
        if any(p < 1 or p > total for p in pages):
            raise UserError(f'Halaman di luar rentang (dokumen punya {total} halaman).')
        groups.append(pages)
    return groups


class PdfWizard(models.TransientModel):
    _name = 'clickerp.documents.pdf.wizard'
    _description = 'Pisah / Gabung PDF'

    mode = fields.Selection([('split', 'Pisah'), ('merge', 'Gabung')], required=True, default='split')
    document_ids = fields.Many2many('clickerp.documents.document', 'clickerp_doc_pdfwiz_rel', 'wizard_id', 'document_id', string='Dokumen')
    page_count = fields.Integer(compute='_compute_page_count')
    ranges = fields.Text('Rentang Halaman',
                         help='Pisahkan kelompok dengan titik koma, mis. "1-2; 3; 4-". Tiap kelompok menjadi satu file baru.')
    merged_name = fields.Char('Nama Hasil Gabungan', default='Gabungan.pdf')
    delete_original = fields.Boolean('Buang File Asli', default=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        ids = self.env.context.get('active_ids') or []
        if ids and self.env.context.get('active_model') == 'clickerp.documents.document':
            res['document_ids'] = [(6, 0, ids)]
            if len(ids) > 1 and 'mode' in fields_list:
                res['mode'] = 'merge'
        return res

    @api.depends('document_ids')
    def _compute_page_count(self):
        for rec in self:
            rec.page_count = 0
            if len(rec.document_ids) == 1 and rec.document_ids.datas:
                try:
                    rec.page_count = len(PdfReader(io.BytesIO(rec.document_ids.datas.content)).pages)
                except Exception:
                    rec.page_count = 0

    def _reader(self, doc):
        if not doc.datas:
            raise UserError(self.env._('"%s" tidak berisi file.', doc.name))
        try:
            return PdfReader(io.BytesIO(doc.datas.content))
        except Exception:
            raise UserError(self.env._('"%s" bukan PDF yang valid.', doc.name))

    def action_apply(self):
        self.ensure_one()
        if not self.document_ids:
            raise UserError(self.env._('Pilih dokumen terlebih dahulu.'))
        for doc in self.document_ids:
            if doc.is_locked and doc.lock_user_id != self.env.user:
                raise UserError(self.env._('Dokumen "%s" dikunci oleh %s.', doc.name, doc.lock_user_id.name))
        if self.mode == 'split':
            if len(self.document_ids) != 1:
                raise UserError(self.env._('Pisah PDF hanya untuk satu dokumen.'))
            return self._split(self.document_ids)
        return self._merge()

    def _write(self, pages):
        writer = PdfWriter()
        for page in pages:
            writer.add_page(page)
        buf = io.BytesIO()
        writer.write(buf)
        return base64.b64encode(buf.getvalue()).decode()

    def _split(self, doc):
        reader = self._reader(doc)
        total = len(reader.pages)
        groups = _parse_ranges(self.ranges, total)
        if not groups:
            raise UserError(self.env._('Isi rentang halaman, mis. "1-2; 3".'))
        base = re.sub(r'\.pdf$', '', doc.name, flags=re.I)
        created = self.env['clickerp.documents.document']
        for i, pages in enumerate(groups, 1):
            created |= doc.copy({
                'name': '%s (%d).pdf' % (base, i),
                'datas': self._write([reader.pages[p - 1] for p in pages]),
                'shortcut_target_id': False,
            })
        if self.delete_original:
            doc.action_trash()
        return self._open(created)

    def _merge(self):
        docs = self.document_ids.sorted('id')
        if len(docs) < 2:
            raise UserError(self.env._('Pilih minimal dua PDF untuk digabung.'))
        pages = []
        for doc in docs:
            pages += list(self._reader(doc).pages)
        name = self.merged_name or 'Gabungan.pdf'
        if not name.lower().endswith('.pdf'):
            name += '.pdf'
        merged = docs[0].copy({'name': name, 'datas': self._write(pages)})
        if self.delete_original:
            docs.action_trash()
        return self._open(merged)

    def _open(self, docs):
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Dokumen'),
            'res_model': 'clickerp.documents.document', 'view_mode': 'list,form',
            'domain': [('id', 'in', docs.ids)],
        }


class RequestWizard(models.TransientModel):
    _name = 'clickerp.documents.request.wizard'
    _description = 'Minta File'

    name = fields.Char('Nama Dokumen', required=True)
    request_to_id = fields.Many2one('res.users', 'Diminta Dari', required=True, domain=[('share', '=', False)])
    due_date = fields.Date('Jatuh Tempo')
    folder_id = fields.Many2one('clickerp.documents.folder', 'Folder', required=True,
                                default=lambda s: s.env.context.get('default_folder_id'))
    tag_ids = fields.Many2many('clickerp.documents.tag', 'clickerp_doc_reqwiz_tag_rel', 'wizard_id', 'tag_id', string='Label')
    message = fields.Text('Pesan')

    def action_request(self):
        self.ensure_one()
        doc = self.env['clickerp.documents.document'].create({
            'name': self.name, 'type': 'request', 'folder_id': self.folder_id.id,
            'request_to_id': self.request_to_id.id, 'due_date': self.due_date,
            'request_message': self.message, 'tag_ids': [(6, 0, self.tag_ids.ids)],
        })
        return {'type': 'ir.actions.act_window', 'res_model': doc._name, 'res_id': doc.id, 'view_mode': 'form'}


class ActionWizard(models.TransientModel):
    _name = 'clickerp.documents.action.wizard'
    _description = 'Jalankan Aksi Dokumen'

    document_ids = fields.Many2many('clickerp.documents.document', 'clickerp_doc_actwiz_rel', 'wizard_id', 'document_id')
    action_id = fields.Many2one('ir.actions.server', 'Aksi', required=True,
                                domain="[('id', 'in', available_action_ids)]")
    available_action_ids = fields.Many2many('ir.actions.server', 'clickerp_doc_actwiz_avail_rel', 'wizard_id', 'action_id', compute='_compute_available')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        ids = self.env.context.get('active_ids') or []
        if ids:
            res['document_ids'] = [(6, 0, ids)]
        return res

    @api.depends('document_ids')
    def _compute_available(self):
        for rec in self:
            actions = rec.document_ids[:1].folder_id.server_action_ids
            for doc in rec.document_ids[1:]:
                actions &= doc.folder_id.server_action_ids
            rec.available_action_ids = actions

    def action_run(self):
        self.ensure_one()
        if self.action_id not in self.available_action_ids:
            raise UserError(self.env._('Aksi tidak tersedia untuk folder dokumen terpilih.'))
        return self.action_id.with_context(
            active_model='clickerp.documents.document', active_ids=self.document_ids.ids,
            active_id=self.document_ids[:1].id).run()


class UploadWizard(models.TransientModel):
    _name = 'clickerp.documents.upload.wizard'
    _description = 'Unggah File'

    folder_id = fields.Many2one('clickerp.documents.folder', 'Folder', required=True,
                                default=lambda s: s.env.context.get('default_folder_id') or s.env.ref(
                                    'clickerp_documents.folder_inbox', raise_if_not_found=False))
    tag_ids = fields.Many2many('clickerp.documents.tag', 'clickerp_doc_upwiz_tag_rel', 'wizard_id', 'tag_id', string='Label')
    attachment_ids = fields.Many2many('ir.attachment', 'clickerp_doc_upwiz_att_rel', 'wizard_id', 'attachment_id', string='File')
    sort_by_name = fields.Boolean('Rapikan otomatis', default=True,
                                  help='Berkas yang namanya menyebut nama sebuah folder langsung disimpan di folder itu; sisanya di folder di atas.')
    duplicate_note = fields.Text(compute='_compute_duplicate_note')
    # diisi dari konteks saat dibuka dari halaman dokumen sebuah rekaman (mis. produk), supaya berkasnya tertaut ke sana
    res_model = fields.Char('Model Tertaut')
    res_id = fields.Integer('Rekaman Tertaut')

    @api.depends('attachment_ids')
    def _compute_duplicate_note(self):
        """Berkas terpilih yang isinya sama persis dengan dokumen yang boleh dilihat pengguna."""
        Doc, Att = self.env['clickerp.documents.document'], self.env['ir.attachment'].sudo()
        for w in self:
            lines = []
            for att in w.attachment_ids:
                src = att._origin.sudo()
                twins = Att.search([('res_model', '=', Doc._name), ('res_field', '=', 'datas'), ('checksum', '=', src.checksum)]) if src.checksum else Att
                docs = Doc.search([('id', 'in', twins.mapped('res_id'))], limit=3)
                if docs:
                    lines.append(self.env._('%(file)s sama persis dengan: %(docs)s', file=att.name, docs=', '.join(docs.mapped('name'))))
            w.duplicate_note = '\n'.join(lines) or False

    def _sort_by_name(self, docs):
        Folder = self.env['clickerp.documents.folder']
        candidates = Folder.search([('section', '=', 'company'), ('id', '!=', self.folder_id.id)]).filtered(
            lambda f: f.effective_internal == 'edit' or self.env.user in f.editor_ids)
        for item in Folder._rule_sort(docs, candidates)['items']:
            doc = docs.browse(item['id'])
            doc.folder_id = item['folder_id']
            doc.message_post(body=self.env._('Diurutkan dengan aturan. %s', item['reason']))

    def action_upload(self):
        self.ensure_one()
        if not self.attachment_ids:
            raise UserError(self.env._('Pilih minimal satu file.'))
        Doc = self.env['clickerp.documents.document']
        docs = Doc
        link = {'res_model': self.res_model, 'res_id': self.res_id} if self.res_model and self.res_id else {}
        for att in self.attachment_ids:
            docs |= Doc.create({
                'name': att.name, 'datas': base64.b64encode(att.raw or b'').decode(),
                'folder_id': self.folder_id.id, 'tag_ids': [(6, 0, self.tag_ids.ids)], **link,
            })
        self.attachment_ids.sudo().unlink()
        if self.sort_by_name:
            self._sort_by_name(docs)
        return {'type': 'ir.actions.act_window', 'name': self.env._('Dokumen'), 'res_model': Doc._name,
                'view_mode': 'list,form', 'domain': [('id', 'in', docs.ids)],
                'context': {'default_%s' % key: value for key, value in link.items()}}
