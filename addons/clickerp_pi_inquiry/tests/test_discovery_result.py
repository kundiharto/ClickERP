from odoo.tests import tagged

from .test_inquiry import InquiryCommon


@tagged('post_install', '-at_install', 'clickerp_pi_inquiry')
class TestDiscoveryResult(InquiryCommon):
    """Begitu pencarian produk selesai, PIC tiap inquiry asal mendapat satu aktivitas."""

    def _resolve(self, lines, state='resolved', product=None, note='', key='uji'):
        event = self.env['clickerp.domain.event']._emit('pi.discovery.resolved', None, {
            'state': state, 'product_tmpl_id': product.id if product else False, 'note': note,
            'origins': [{'model': 'pi.inquiry.line', 'id': line.id} for line in lines]}, key=f'pi.discovery.resolved:{key}')
        event._process()
        return event

    def _news(self, inquiry):
        kind = self.env.ref('clickerp_pi_inquiry.activity_discovery_result')
        return inquiry.sudo().activity_ids.filtered(lambda a: a.activity_type_id == kind)

    def test_each_inquiry_owner_gets_one_activity(self):
        product = self.ready_product('Detektor Gas H2S', part='H2S-1')
        first = self.customer_inquiry([{'name': 'detektor h2s'}, {'name': 'detektor h2s cadangan'}])
        second = self.customer_inquiry([{'name': 'alat ukur h2s'}])
        event = self._resolve(first.line_ids | second.line_ids, product=product)
        for inquiry in (first, second):
            news = self._news(inquiry)
            self.assertEqual((len(news), news.user_id), (1, inquiry.owner_id))
            self.assertIn('Detektor Gas H2S', news.summary)
        event._process()
        self.assertEqual(len(self._news(first)), 1, 'diproses ulang tidak menggandakan')

    def test_unfulfillable_is_announced(self):
        inquiry = self.customer_inquiry([{'name': 'sensor langka'}])
        self._resolve(inquiry.line_ids, state='cannot_fulfill', note='Tidak diproduksi lagi')
        news = self._news(inquiry)
        self.assertEqual(len(news), 1)
        self.assertIn('sensor langka', news.summary)
        self.assertIn('Tidak diproduksi lagi', news.note)

    def test_closed_inquiry_is_left_alone(self):
        inquiry = self.customer_inquiry([{'name': 'sensor batal'}])
        inquiry.sudo()._set_state('cancelled')
        self._resolve(inquiry.line_ids, state='cannot_fulfill', note='-')
        self.assertFalse(self._news(inquiry))
