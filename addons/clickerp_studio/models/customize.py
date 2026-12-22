"""Kolom kustom ala Studio: menambah field manual (x_studio_*) ke sebuah model dan menampilkannya di form.
Berjalan dengan env PENGGUNA tanpa sudo: hanya yang berhak mengelola field (ir.model.fields) yang berhasil."""
import re
import unicodedata

from lxml import etree

from odoo import models
from odoo.exceptions import UserError

from odoo.addons.clickerp_ai.models.ai_tools import ToolError, _get_model

FIELD_TYPES = {
    'char': 'Teks pendek', 'text': 'Teks panjang', 'integer': 'Bilangan bulat', 'float': 'Desimal',
    'boolean': 'Ya/Tidak', 'date': 'Tanggal', 'datetime': 'Tanggal & jam', 'selection': 'Pilihan',
}
PLACES = {'form': 'formulir utama', 'tab': 'tab Kolom Tambahan'}
TAB = 'clickerp_studio_extra'
PREFIX = 'x_studio_'
NAME_RE = re.compile(r'^x_studio_[a-z0-9_]{2,40}$')
MAX_CUSTOM_PER_MODEL = 30


def slugify(label):
    text = unicodedata.normalize('NFKD', label).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')[:40]


def clean_custom_field(env, d):
    if not isinstance(d, dict):
        raise ToolError('Definisi kolom harus berupa objek.')
    if not env['ir.model.fields'].has_access('create'):
        raise ToolError('Hanya administrator yang boleh menambah kolom kustom. Anda tidak punya hak itu.')
    model = str(d.get('model') or '')
    if model.startswith('clickerp.'):
        raise ToolError('Model internal ClickERP tidak boleh dikustomisasi.')
    Model = _get_model(env, model, 'write')
    if not Model._auto:
        raise ToolError('Model ini tidak punya tabel; tidak dapat diberi kolom.')
    label = str(d.get('label') or '').strip()[:60]
    if not label:
        raise ToolError('Kolom butuh label.')
    ftype = d.get('type')
    if ftype not in FIELD_TYPES:
        raise ToolError(f'type harus salah satu dari {sorted(FIELD_TYPES)}.')
    name = d.get('name') or PREFIX + slugify(label)
    if not NAME_RE.match(name):
        raise ToolError(f"Nama teknis harus berformat {PREFIX}huruf_kecil_angka (2–40 karakter).")
    if name in Model._fields:
        raise ToolError(f"Kolom '{name}' sudah ada pada {model}.")
    options = []
    if ftype == 'selection':
        options = [str(o).strip()[:40] for o in (d.get('options') or []) if str(o).strip()]
        if not 2 <= len(options) <= 20 or len(set(options)) != len(options):
            raise ToolError('Kolom pilihan butuh 2–20 opsi yang unik (options).')
    elif d.get('options'):
        raise ToolError('options hanya untuk type selection.')
    existing = env['ir.model.fields'].search_count(
        [('model', '=', model), ('state', '=', 'manual'), ('name', '=like', PREFIX + '%')])
    if existing >= MAX_CUSTOM_PER_MODEL:
        raise ToolError(f'Batas {MAX_CUSTOM_PER_MODEL} kolom kustom per model tercapai.')
    place = d.get('place') or 'form'
    if place not in PLACES:
        raise ToolError(f'place harus salah satu dari {sorted(PLACES)}.')
    return {'model': model, 'label': label, 'type': ftype, 'name': name, 'options': options, 'place': place,
            'help': str(d.get('help') or '')[:200]}


def describe_custom_field(c):
    extra = f" dengan pilihan {', '.join(c['options'])}" if c['options'] else ''
    return f"Tambah kolom kustom “{c['label']}” ({FIELD_TYPES[c['type']]}{extra}) pada {c['model']} dan tampilkan di form"


class StudioCustomizer(models.AbstractModel):
    _name = 'clickerp.studio.customizer'
    _description = 'Kustomisasi kolom Studio'

    def add_field(self, definition):
        c = clean_custom_field(self.env, definition)  # divalidasi ulang dengan hak pengguna
        ir_model = self.env['ir.model']._get(c['model'])
        vals = {'name': c['name'], 'model_id': ir_model.id, 'field_description': c['label'],
                'ttype': c['type'], 'state': 'manual', 'help': c['help'] or False}
        if c['type'] == 'selection':
            vals['selection_ids'] = [(0, 0, {'value': slugify(o) or str(i), 'name': o, 'sequence': i})
                                     for i, o in enumerate(c['options'])]
        field = self.env['ir.model.fields'].create(vals)
        placed = self._refresh_form_view(c['model'], {c['name']} if c['place'] == 'tab' else set())
        return field, placed

    def _refresh_form_view(self, model, tabbed=()):
        """Satu view warisan per model berisi semua kolom x_studio_*; dibuat ulang tiap penambahan.
        `tabbed` = kolom baru untuk tab Kolom Tambahan; kolom lama tetap di tempatnya."""
        View = self.env['ir.ui.view']
        base = View.search([('model', '=', model), ('type', '=', 'form'), ('mode', '=', 'primary')],
                           order='priority, id', limit=1)
        if not base:
            return False
        arch = self.env[model].get_view(base.id, 'form')['arch']
        anchor = '//sheet' if '<sheet' in arch else '//form'
        names = self.env['ir.model.fields'].search(
            [('model', '=', model), ('state', '=', 'manual'), ('name', '=like', PREFIX + '%')], order='id').mapped('name')
        name = f'ClickERP Studio: kolom kustom ({model})'
        view = View.search([('name', '=', name), ('model', '=', model)], limit=1)
        tabbed = set(tabbed)
        if view:
            tabbed |= set(etree.fromstring(view.arch_base).xpath(f"//*[@name='{TAB}']//field/@name"))

        def tags(wanted):
            return ''.join(f'<field name="{n}"/>' for n in names if (n in tabbed) == wanted)
        new_arch = '<data>'
        if tags(False):
            new_arch += f'<xpath expr="{anchor}" position="inside"><group string="Kolom kustom">{tags(False)}</group></xpath>'
        if tags(True) and '<notebook' in arch:
            new_arch += f'<xpath expr="(//notebook)[1]" position="inside"><page string="Kolom Tambahan" name="{TAB}"><group>{tags(True)}</group></page></xpath>'
        elif tags(True):    # form tanpa tab: kelompok tersendiri di bawah
            new_arch += f'<xpath expr="{anchor}" position="inside"><group string="Kolom Tambahan" name="{TAB}">{tags(True)}</group></xpath>'
        new_arch += '</data>'
        if view:
            view.write({'arch_base': new_arch})
        else:
            View.create({'name': name, 'model': model, 'type': 'form', 'inherit_id': base.id,
                         'mode': 'extension', 'priority': 99, 'arch_base': new_arch})
        return True
