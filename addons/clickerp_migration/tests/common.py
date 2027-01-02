from contextlib import contextmanager
from unittest.mock import patch

from odoo.tests import new_test_user
from odoo.tests.common import TransactionCase

from odoo.addons.clickerp_migration.lib.source import SourceError
from odoo.addons.clickerp_migration.models.migration import Migration

OPS = {'=': lambda a, b: a == b, '!=': lambda a, b: a != b, '>': lambda a, b: a > b, '>=': lambda a, b: (a or '') >= b, 'in': lambda a, b: a in b, 'ilike': lambda a, b: b.lower() in str(a or '').lower()}


MODELS = {'partner': 'res.partner', 'user': 'res.users', 'brand': 'pi.brand', 'product': 'product.product', 'supplier': 'product.supplierinfo', 'offer': 'product.supplierinfo', 'letter': 'clickerp.sales.template', 'place': 'stock.location', 'lot': 'stock.lot', 'file': 'ir.attachment', 'term': 'account.payment.term', 'lead': 'crm.lead', 'inquiry': 'pi.inquiry', 'sale': 'sale.order', 'purchase': 'purchase.order', 'picking': 'stock.picking',
          'invoice': 'account.move', 'warranty': 'clickerp.customer.unit', 'repair': 'repair.order', 'talk': 'mail.message', 'brochure': 'clickerp.documents.document', 'paper': 'ir.attachment'}


def plain(value):
    return value[0] if isinstance(value, (list, tuple)) and len(value) == 2 and isinstance(value[1], str) else value


class FakeSource:
    """Odoo 15 tiruan di memori, dengan perintah baca yang sama."""
    url, version = 'https://lama.example.com', '15.0'

    def __init__(self, tables, fail_after=None):
        self.tables, self.fail_after, self.calls = tables, fail_after, 0

    def _tick(self):
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise SourceError('unreachable')

    def _match(self, model, domain):
        def fits(row, leaf):
            name, op, value = leaf
            return OPS[op](plain(row.get(name)) or (False if op != '>' else 0), value)

        def take(row, left):
            leaf = left.pop(0)
            if leaf in ('|', '&'):
                first, second = take(row, left), take(row, left)
                return first or second if leaf == '|' else first and second
            return fits(row, leaf)

        def matches(row):
            left, result = list(domain), True
            while left:
                result = take(row, left) and result
            return result
        return [row for row in self.tables.get(model, []) if matches(row)]

    def names(self, model):
        return {name for row in self.tables.get(model, []) for name in row}

    def rows(self, model, domain, fields, limit=None, order=None):
        self._tick()
        found = sorted(self._match(model, domain), key=lambda row: row['id'])
        return [{'id': row['id'], **{name: row.get(name, False) for name in fields if name in self.names(model)}} for row in found[:limit]]

    def count(self, model, domain=()):
        self._tick()
        return len(self._match(model, domain))

    def tally(self, model, domain, field):
        self._tick()
        counts = {}
        for row in self._match(model, domain):
            if plain(row.get(field)):
                counts[plain(row[field])] = counts.get(plain(row[field]), 0) + 1
        return counts


def partner(number, name, **kw):
    return {'id': number, 'name': name, 'is_company': True, 'type': 'contact', 'parent_id': False, 'commercial_partner_id': [number, name], 'active': True, 'write_date': '2026-01-01 00:00:00',
            'create_date': '2022-03-04 05:06:07', 'email': False, 'email2': False, 'phone': False, 'mobile': False, 'vat': False, 'comment': False, 'user_id': False, 'lang': 'id_ID', 'street': False,
            'city': False, 'country_id': False, 'state_id': False, 'customer_rank': 0, 'supplier_rank': 0, 'image_1920': False, 'create_uid': [7, 'Dimas'], 'property_purchase_currency_id': False, **kw}


PIXEL = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='


def product(number, name, **kw):
    return {'id': number, 'name': name, 'default_code': False, 'barcode': False, 'detailed_type': 'product', 'categ_id': [2, 'Saleable'], 'uom_id': [1, 'Units'], 'list_price': 1000.0, 'minimum_price': 800.0, 'standard_price': 500.0,
            'brand_id': [5, 'Kvartal'], 'description': '<p><br></p>', 'description_sale': 'Alat uji', 'description_purchase': False, 'sale_line_warn_msg': False, 'purchase_line_warn_msg': False, 'tag_ids': [9], 'moq': 1,
            'weight': 1.5, 'volume': 0.0, 'sale_delay': 30.0, 'sale_ok': False, 'purchase_ok': True, 'active': True, 'validity_date': '2026-03-31', 'tracking': 'serial', 'under_warranty': True,
            'warranty_period': 12, 'warranty_period_type': 'months', 'taxes_id': [1], 'supplier_taxes_id': [2], 'product_tmpl_id': [number + 1000, name], 'product_template_attribute_value_ids': [], 'image_1920': PIXEL if number == 100 else False, 'product_tmpl_id.image_1920': number == 100,
            'create_date': '2022-03-04 05:06:07', 'create_uid': [7, 'Dimas'], 'write_date': '2026-01-01 00:00:00', 'product_tmpl_id.write_date': '2026-01-01 00:00:00', **kw}


class MigrationCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['clickerp.migration'].search([('state', '=', 'running')]).state = 'done'       # database gladi: migrasi aslinya masih berjalan
        cls.company = cls.env['res.company'].create({'name': 'PT Tujuan Migrasi', 'country_id': cls.env.ref('base.id').id, 'currency_id': cls.env.ref('base.IDR').id})
        cls.admin = new_test_user(cls.env, 'pindah_admin', 'base.group_user,base.group_system', company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        cls.staff = new_test_user(cls.env, 'pindah_staf', 'base.group_user', company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)])
        cls.startClassPatcher(patch.object(Migration, '_factory_password', lambda self: False))
        recent, old = '2999-01-01 00:00:00', '2020-01-01 00:00:00'
        cls.tables = {
            'res.users': [
                {'id': 1, 'name': 'OdooBot', 'login': '__system__', 'share': False, 'active': False, 'partner_id': [1, 'OdooBot'], 'login_date': False, 'email': False, 'lang': 'id_ID', 'company_id': [1, 'PT Lama'], 'write_date': old},
                {'id': 7, 'name': 'Dimas', 'login': 'dimas@lama.example.com', 'share': False, 'active': True, 'partner_id': [70, 'Dimas'], 'login_date': recent, 'email': 'dimas@lama.example.com', 'lang': 'id_ID', 'company_id': [1, 'PT Lama'], 'write_date': old},
                {'id': 8, 'name': 'Sari', 'login': 'sari@lama.example.com', 'share': False, 'active': True, 'partner_id': [80, 'Sari'], 'login_date': old, 'email': 'sari@lama.example.com', 'lang': 'id_ID', 'company_id': [1, 'PT Lama'], 'write_date': old},
            ],
            'res.company': [{'id': 1, 'name': 'PT Lama Jaya', 'partner_id': [2, 'PT Lama Jaya'], 'street': 'Jl. Lama 1', 'city': 'Bandung', 'phone': '022 5550 1234', 'email': 'halo@lama.example.com', 'country_id': [100, 'Indonesia'], 'state_id': [621, 'Jawa Barat (ID)'],
                             'website': False, 'vat': False, 'zip': False, 'street2': False, 'logo': False}],
            'res.country': [{'id': 100, 'code': 'ID'}],
            'res.country.state': [{'id': 621, 'code': 'JB', 'name': 'Jawa Barat', 'country_id': [100, 'Indonesia']}],
            'crm.team': [], 'crm.lead': [],
            'sale.order': [{'id': number, 'name': f'S/{number}', 'user_id': [7, 'Dimas'], 'partner_id': [10, 'PT Klinik Sehat'], 'date_order': recent, 'state': 'sale', 'write_date': old, 'amount_total': 0.0, 'amount_tax': 0.0} for number in range(1, 15)],
            'purchase.order': [],
            'res.partner': [
                partner(1, 'OdooBot', is_company=False), partner(2, 'PT Lama Jaya'), partner(70, 'Dimas', is_company=False), partner(80, 'Sari', is_company=False),
                partner(10, 'PT Klinik Sehat', email='halo@klinik.example.com; tagihan@klinik.example.com', phone='022-5550417', mobile='0812 3456 7890', user_id=[8, 'Sari'], country_id=[100, 'Indonesia'], state_id=[621, 'Jawa Barat'], comment='<p><br></p>'),
                partner(11, 'Laras', is_company=False, parent_id=[10, 'PT Klinik Sehat'], commercial_partner_id=[10, 'PT Klinik Sehat'], email='laras@klinik.example.com'),
                partner(20, 'CV Kopi Sudut', property_purchase_currency_id=[3, 'JPY'], email='kopi@sudut.example.com', phone='0227771234'),
                partner(30, 'Rumah Dimas', is_company=False, type='private'),
            ],
            'ir.model.fields': [{'id': 55, 'model': 'res.partner', 'name': 'user_id'}],
            'mail.tracking.value': [
                {'id': 1, 'field': [55, 'Salesperson'], 'create_date': '2023-02-01 01:00:00', 'create_uid': [7, 'Dimas'], 'old_value_integer': 0, 'new_value_integer': 7, 'old_value_char': '', 'new_value_char': 'Dimas', 'mail_message_id': [900, 'x']},
                {'id': 2, 'field': [55, 'Salesperson'], 'create_date': '2024-05-06 01:00:00', 'create_uid': [8, 'Sari'], 'old_value_integer': 7, 'new_value_integer': 8, 'old_value_char': 'Dimas', 'new_value_char': 'Sari', 'mail_message_id': [901, 'y']},
                {'id': 3, 'field': [55, 'Salesperson'], 'create_date': '2024-05-07 01:00:00', 'create_uid': [8, 'Sari'], 'old_value_integer': 7, 'new_value_integer': 8, 'old_value_char': 'Dimas', 'new_value_char': 'Sari', 'mail_message_id': [902, 'z']},
            ],
            'mail.message': [{'id': 900, 'model': 'res.partner', 'res_id': 10}, {'id': 901, 'model': 'res.partner', 'res_id': 10}, {'id': 902, 'model': 'res.partner', 'res_id': 9999}],
        }

    def api(self, user=None, model='clickerp.migration'):
        return self.env[model].with_user(user or self.admin).with_company(self.company)

    @contextmanager
    def source(self, **kw):
        fake = FakeSource(self.tables, **kw)
        with patch.object(Migration, '_source', lambda this: fake), patch.object(Migration, '_try', lambda this, *args: fake):
            yield fake

    def linked(self):
        self.api().connect('https://lama.example.com', 'lama', 'dimas@lama.example.com', 'kunci-uji')
        return self.env['clickerp.migration'].search([('company_id', '=', self.company.id)])

    def with_people(self):
        mine = self.linked()
        self.api().company_apply([])
        self.api().people_confirm([{'id': row['id'], 'take': row['take'], 'roles': row['roles']} for row in self.api().people()['rows']])
        return mine

    def ready(self):
        mine = self.with_people()
        self.api().confirm_basics()
        self.api().start(self.admin.id, self.admin.id)
        return mine

    def work(self, mine):
        mine.sudo()._work()
        self.env.flush_all()

    def here(self, mine, number, kind='partner'):
        item = self.env['clickerp.migration.item']._find(mine, kind, ('source_id', '=', number))
        return self.env[MODELS[kind]].with_context(active_test=False).browse(item.res_id)

    def report(self, mine, kind='partner'):
        return next(row for row in mine.sudo()._progress() if row['kind'] == kind)
