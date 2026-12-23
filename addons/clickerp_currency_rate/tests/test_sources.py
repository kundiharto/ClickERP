from datetime import date
from decimal import Decimal
from unittest.mock import patch

import requests

from odoo.tests import tagged
from odoo.tests.common import BaseCase

from ..lib import sources


def bi_xml(code, rows, unit='1.00'):
    body = ''.join(
        f'<Table><nil_subkurslokal>{unit}</nil_subkurslokal><beli_subkurslokal>{buy}</beli_subkurslokal><jual_subkurslokal>{sell}</jual_subkurslokal>'
        f'<tgl_subkurslokal>{day}T00:00:00+07:00</tgl_subkurslokal><mts_subkurslokal>{code}  </mts_subkurslokal></Table>' for day, buy, sell in rows)
    return (f'<?xml version="1.0" encoding="utf-8"?><DataSet xmlns="http://tempuri.org/"><NewDataSet xmlns="">{body}</NewDataSet></DataSet>').encode()


ECB_XML = b'''<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"><Cube>
<Cube time="2035-03-02"><Cube currency="USD" rate="1.25"/><Cube currency="IDR" rate="20000"/></Cube>
<Cube time="2035-03-01"><Cube currency="USD" rate="1.25"/></Cube></Cube></gesmes:Envelope>'''


class FakeResponse:
    def __init__(self, body=b'', status=200):
        self.body, self.status_code = body, status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def iter_content(self, size):
        return iter([self.body])


@tagged('post_install', '-at_install', 'clickerp_currency_rate')
class TestSources(BaseCase):

    def test_01_bi_middle_rate_per_unit(self):
        self.assertEqual(sources.parse_bi(bi_xml('USD', [('2035-03-01', '15900.00', '16100.00')]), 'USD'), {date(2035, 3, 1): Decimal(16000)})
        self.assertEqual(sources.parse_bi(bi_xml('JPY', [('2035-03-01', '10900', '11100')], '100.00'), 'JPY'), {date(2035, 3, 1): Decimal(110)})
        self.assertEqual(sources.parse_bi(bi_xml('USD', [('2035-03-01', '1', '1')]), 'SGD'), {}, 'Baris mata uang lain diabaikan')

    def test_02_strange_answers_are_refused(self):
        for body in (b'', b'<html><body>Perawatan</body></html>', b'bukan xml', bi_xml('USD', [('2035-03-01', '0', '16000')]),
                     bi_xml('USD', [('2035-03-01', 'NaN', '16000')]), bi_xml('USD', [('2035-03-01', '', '16000')]), bi_xml('USD', [('x', '1', '1')])):
            with self.subTest(body=body[:40]), self.assertRaises(sources.SourceError):
                sources.parse_bi(body, 'USD')
        with self.assertRaises(sources.SourceError):
            sources.parse_ecb(b'<html/>')

    def test_03_cross_rates(self):
        start, end = date(2035, 3, 1), date(2035, 3, 2)
        with patch.object(sources, '_get', return_value=ECB_XML):
            rates = sources.cross_rates('ecb', 'IDR', ['USD', 'EUR', 'XXX'], start, end)
            self.assertEqual({day: 1 / value for day, value in rates['USD'].items()}, {end: Decimal(16000)}, 'Hari tanpa Rupiah dilewati')
            self.assertEqual(list(rates['EUR']), [end])
            self.assertAlmostEqual(float(1 / rates['EUR'][end]), 20000, 6)
            self.assertEqual(rates['XXX'], {})
        with patch.object(sources, '_get', side_effect=lambda url, params: bi_xml(params['mts'], [('2035-03-01', *{'USD': (16000, 16000), 'SGD': (12000, 12000)}[params['mts']])])):
            rates = sources.cross_rates('bi', 'SGD', ['USD', 'IDR'], start, end)
        self.assertAlmostEqual(float(rates['USD'][start]), 0.75)
        self.assertAlmostEqual(float(rates['IDR'][start]), 12000)

    def test_04_network_failures_have_plain_messages(self):
        cases = [({'side_effect': requests.Timeout('x')}, 'tepat waktu'), ({'side_effect': requests.ConnectionError('host rahasia')}, 'tidak bisa dihubungi'),
                 ({'return_value': FakeResponse(status=500)}, '500'), ({'return_value': FakeResponse(status=302)}, '302'),
                 ({'return_value': FakeResponse(b'x' * (sources.MAX_BYTES + 1))}, 'terlalu besar')]
        for behaviour, text in cases:
            with self.subTest(text=text), patch.object(sources.requests, 'get', **behaviour), self.assertRaisesRegex(sources.SourceError, text):
                sources._get(sources.BI_URL)
