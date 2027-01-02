from markupsafe import Markup

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import is_html_empty

from ..lib.letter import LOCALE, WORDS, amount_in_words, in_english, letter_date

PICK = 'clickerp_quotation.group_pick_salesperson'
SALESMAN = 'sales_team.group_sale_salesman'


def number(value, digits=2):
    return f'{value:,.{digits}f}'


def split_lines(text):
    return [line.strip() for line in (text or '').splitlines() if line.strip()]


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    can_pick_salesperson = fields.Boolean(compute='_compute_can_pick_salesperson')

    # ------------------------------------------------------------------ siapa salesperson-nya
    @api.model
    def _salesperson_locked(self):
        """Pengguna internal tanpa hak “Pilih Salesperson”. Proses sistem dan pelanggan di portal tidak dibatasi di sini."""
        return not self.env.su and self._user_without_pick()

    @api.model
    def _user_without_pick(self):
        return self.env.uid != SUPERUSER_ID and self.env.user._is_internal() and not self.env.user.has_group(PICK)

    @api.model
    def _own_salesperson(self):
        """Diri sendiri untuk sales tanpa hak memilih, selain itu kosong. Tidak melihat `env.su`: field hasil hitung selalu dihitung sebagai sistem."""
        return self.env.user if self._user_without_pick() and self.env.user.has_group(SALESMAN) else self.env['res.users']

    @api.depends_context('uid')
    def _compute_can_pick_salesperson(self):
        self.can_pick_salesperson = self.env.su or self.env.user.has_group(PICK)

    @api.depends('partner_id')
    def _compute_user_id(self):
        own = self._own_salesperson()
        if own:
            for order in self.filtered(lambda o: not (o._origin.id and o.user_id)):
                order.user_id = own
            return None
        return super()._compute_user_id()

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        own = self._own_salesperson()
        if own and 'user_id' in values:
            values['user_id'] = own.id
        return values

    @api.model_create_multi
    def create(self, vals_list):
        if self._salesperson_locked():
            own = self._own_salesperson()
            vals_list = [{**{k: v for k, v in vals.items() if k != 'user_id'}, **({'user_id': own.id} if own else {})} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        if 'user_id' in vals and self._salesperson_locked():
            new = vals['user_id'] or False
            if any(order.user_id.id != new and (order.user_id or new != self.env.uid) for order in self):
                raise AccessError(self.env._('Anda tidak punya hak mengganti salesperson. Minta Manajer Penjualan menggantinya, '
                                             'atau minta hak “Pilih Salesperson”.'))
        return super().write(vals)

    # ------------------------------------------------------------------ keterangan bawaan
    @api.depends('partner_id')
    def _compute_note(self):
        super()._compute_note()
        for order in self.filtered(lambda o: o.state == 'draft'):
            default = self.env['clickerp.quotation.layout']._for(order.company_id or self.env.company).default_note
            if not is_html_empty(default) and (not order._origin.id or is_html_empty(order.note)):
                order.note = default

    # ------------------------------------------------------------------ isi surat
    def _letter_language(self):
        """“id” atau “en”: mengikuti pelanggannya, kecuali perusahaan menetapkan satu bahasa di Format Penawaran."""
        self.ensure_one()
        order = self.sudo()
        fixed = self.env['clickerp.quotation.layout']._for(order.company_id).language
        return fixed if fixed in WORDS else 'id' if (order.partner_id.lang or 'id_ID').startswith('id') else 'en'

    def _letter_locale(self):
        return LOCALE[self._letter_language()]

    def _quotation_data(self, proforma=False):
        """Semua yang tercetak di penawaran, sudah berupa teks siap tampil. `t` berisi labelnya dalam bahasa surat (`lang`)."""
        self.ensure_one()
        lang = self._letter_language()
        words = WORDS[lang]
        order = self.sudo().with_context(lang=LOCALE[lang])
        company = order.company_id
        layout = self.env['clickerp.quotation.layout']._for(company)
        english = lambda record, name: (lang == 'en' and record[name + '_en']) or record[name]
        quoting = order.state != 'sale'
        partner = order.partner_invoice_id or order.partner_id
        contact = order.partner_id if order.partner_id.parent_id else partner
        contact_name = contact.name if contact.parent_id and contact.type in ('contact', 'other') and not contact.is_company else ''
        city = ' '.join(filter(None, (partner.city, partner.state_id.name, partner.zip)))
        lines = order._get_order_lines_to_report()
        products = lines.filtered(lambda l: not l.display_type)
        currency = order.currency_id
        rupiah = currency.name == 'IDR'
        day = lambda value: letter_date(value, lang)
        address = split_lines(layout.footer_address) or [t for t in (
            company.street, company.street2, ' '.join(filter(None, (company.city, company.state_id.name, company.zip))), company.country_id.name) if t]
        return {
            'lang': lang, 't': words, 'title': words['proforma' if proforma else 'quote' if quoting else 'order'],
            'date_label': words['quote_date' if quoting else 'order_date'], 'number_label': words['quote_number' if quoting else 'order_number'],
            'date': day(fields.Datetime.context_timestamp(order, order.date_order).date() if order.date_order else False),
            'valid_until': day(order.validity_date) if quoting else '',
            'logo': layout.logo or company.logo, 'tagline': layout.tagline or '',
            'partner_name': partner.commercial_partner_id.name or partner.name, 'contact_name': contact_name,
            'partner_address': [t for t in (partner.street, partner.street2, city, partner.country_id.name) if t],
            'partner_phone': contact.phone or partner.phone or '',
            'sales': self.env['clickerp.sales.profile']._identity(order.user_id, company),
            'lines': lines, 'symbol': currency.symbol, 'digits': currency.decimal_places if not rupiah else 2,
            'show_discount': any(l.discount for l in products), 'show_stock': any(l.quote_stock_status for l in products),
            'show_warranty': any(l.quote_warranty for l in products),
            'words': amount_in_words(order.amount_total, lang, 'rupiah' if rupiah else (currency.full_name or currency.name).lower()),
            'note': order.note if not is_html_empty(order.note) else False,
            'payment_note': order.payment_term_id.note if not is_html_empty(order.payment_term_id.note) else False,
            'down_payment': f'{order.prepayment_percent * 100:.2f}'.rstrip('0').rstrip('.') + '%' if order.prepayment_percent > 0 else False,
            'remarks': [(english(r, 'name'), split_lines(english(r, 'text'))) for r in layout.remark_ids],
            'bank_heading': layout.bank_heading, 'bank_lines': split_lines(layout.bank_lines), 'conditions': split_lines(english(layout, 'general_conditions')),
            'footer_logo': layout.footer_logo, 'footer_name': layout.footer_name or company.name, 'footer_address': address,
            'footer_phone': layout.footer_phone or company.phone, 'footer_fax': layout.footer_fax, 'footer_email': layout.footer_email or company.email,
            'footer_website': layout.footer_website or company.website,
        }


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    quote_warranty = fields.Char('WTY', compute='_compute_quote_warranty', store=True, readonly=False, precompute=True,
                                 help='Masa garansi yang tercetak di penawaran. Terisi dari versi penawaran produk atau kolom Garansi di produk.')

    def _quote_version(self):
        self.ensure_one()
        company = self.company_id or self.order_id.company_id or self.env.company
        offer = self.env['pi.offer'].sudo().search([('product_tmpl_id', '=', self.product_id.product_tmpl_id.id), ('scope', '=', 'default'),
                                                    ('company_id', '=', company.id)], limit=1)
        return offer._effective_version(self.env.cr.now()) if offer else self.env['pi.offer.version'].sudo()

    @api.depends('product_id')
    def _compute_quote_warranty(self):
        for line in self:
            if not line.product_id or line.display_type or line.is_downpayment:
                line.quote_warranty = False
                continue
            months = line._quote_version().warranty_months or line.product_id.sudo().quote_warranty_months
            line.quote_warranty = f'{months} bln' if months else False

    def _quotation_row(self, digits, lang='id'):
        """Teks satu baris produk untuk surat penawaran."""
        self.ensure_one()
        shown = in_english if lang == 'en' else lambda text: text or ''
        order = self.order_id
        hidden = self.parent_id.collapse_prices or self.parent_id.parent_id.collapse_prices
        text = (self.label or self.name or '').strip().splitlines()
        code = self.product_id.default_code or ''
        if code and text and text[0].startswith(f'[{code}] '):
            text[0] = text[0][len(code) + 3:]
        qty = self.product_uom_qty
        return {'code': code, 'text': Markup('<br/>').join(text), 'warranty': shown(self.quote_warranty),
                'stock': shown(self.quote_stock_status).replace(', sisanya ', ',\nsisanya ').replace(', balance ', ',\nbalance '),
                'qty': f'{qty:,.2f}'.rstrip('0').rstrip('.'), 'price': '' if hidden else number(self.price_unit, digits),
                'discount': '' if hidden or not self.discount else f'{self.discount:.1f}',
                'taxes': ', '.join(t.invoice_label or t.name for t in self.with_context(lang=LOCALE[lang]).tax_ids),
                'amount': '' if hidden else number(self.price_total if order.company_price_include == 'tax_included' else self.price_subtotal, digits)}
