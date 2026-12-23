"""Templat kampanye bawaan ("Muat Templat"). Setiap templat: target, pemicu, dan pohon aktivitas."""
import re

from odoo import models

STOP = {'kirim', 'email', 'kontak', 'lalu', 'setelah', 'jika', 'hari', 'yang', 'untuk', 'kepada', 'tunggu', 'setiap', 'pada', 'buat', 'kampanye'}

TEMPLATES = {
    'welcome': {
        'name': 'Alur Sambutan', 'group': 'Pemasaran', 'model': 'res.partner', 'trigger': 'filter',
        'description': 'Menyambut kontak baru: email sambutan, jeda 3 hari, lalu email tindak lanjut hanya bagi yang membuka.',
        'activities': [
            {'key': 'a', 'type': 'send_email', 'name': 'Email Sambutan', 'subject': 'Selamat datang!',
             'body': '<p>Halo, terima kasih sudah bergabung. Kami senang Anda bersama kami.</p>'},
            {'key': 'b', 'parent': 'a', 'type': 'wait', 'name': 'Tunggu 3 hari', 'interval_number': 3, 'interval_type': 'days'},
            {'key': 'c', 'parent': 'b', 'type': 'split', 'name': 'Sudah membuka?', 'condition_mode': 'interaction', 'interaction': 'open', 'source': 'a'},
            {'key': 'd', 'parent': 'c', 'branch': 'yes', 'type': 'send_email', 'name': 'Email Tindak Lanjut', 'subject': 'Apa yang bisa kami bantu?',
             'body': '<p>Ada pertanyaan? Balas email ini dan tim kami siap membantu.</p>'},
            {'key': 'e', 'parent': 'c', 'branch': 'no', 'type': 'send_email', 'name': 'Email Pengingat', 'subject': 'Kami ingin tahu kabar Anda',
             'body': '<p>Email sambutan kami mungkin terlewat. Berikut ringkasannya.</p>'},
        ],
    },
    'double_optin': {
        'name': 'Double Opt-in', 'group': 'Pemasaran', 'model': 'mailing.contact', 'trigger': 'filter',
        'description': 'Konfirmasi langganan: email berisi tautan, tunggu klik, lalu tambahkan ke daftar "Kontak Terkonfirmasi".',
        'domain': "[('email', '!=', False), ('is_blacklisted', '=', False)]",
        'activities': [
            {'key': 'a', 'type': 'send_email', 'name': 'Konfirmasi', 'subject': 'Konfirmasi langganan Anda',
             'body': '<p>Klik tautan berikut untuk mengonfirmasi: <a href="/">Konfirmasi langganan</a></p>'},
            {'key': 'b', 'parent': 'a', 'type': 'wait_condition', 'name': 'Tunggu klik konfirmasi', 'condition_mode': 'interaction',
             'interaction': 'click', 'source': 'a', 'timeout_number': 7, 'timeout_type': 'days'},
            {'key': 'c', 'parent': 'b', 'branch': 'yes', 'type': 'update_subscription', 'name': 'Tambahkan ke Kontak Terkonfirmasi',
             'subscription_action': 'add', 'lists': ['Kontak Terkonfirmasi']},
        ],
    },
    'warm_contacts': {
        'name': 'Tandai Kontak Hangat', 'group': 'Misc', 'model': 'res.partner', 'trigger': 'filter',
        'description': 'Kirim email, lalu catat di kontak jika email dibuka.',
        'activities': [
            {'key': 'a', 'type': 'send_email', 'name': 'Email Penawaran', 'subject': 'Penawaran untuk Anda',
             'body': '<p>Kami punya penawaran menarik untuk Anda.</p>'},
            {'key': 'b', 'parent': 'a', 'type': 'wait', 'name': 'Tunggu 2 hari', 'interval_number': 2, 'interval_type': 'days'},
            {'key': 'c', 'parent': 'b', 'type': 'split', 'name': 'Membuka email?', 'condition_mode': 'interaction', 'interaction': 'open', 'source': 'a'},
            {'key': 'd', 'parent': 'c', 'branch': 'yes', 'type': 'log_note', 'name': 'Catat kontak hangat', 'note_body': 'Kontak hangat: membuka email penawaran.'},
        ],
    },
    'scheduled_call': {
        'name': 'Panggilan Terjadwal', 'group': 'CRM', 'model': 'crm.lead', 'trigger': 'filter',
        'description': 'Setelah 1 hari sejak prospek masuk, jadwalkan panggilan telepon untuk tim penjualan.',
        'activities': [
            {'key': 'a', 'type': 'wait', 'name': 'Tunggu 1 hari', 'interval_number': 1, 'interval_type': 'days'},
            {'key': 'b', 'parent': 'a', 'type': 'create_activity', 'name': 'Jadwalkan panggilan', 'activity_summary': 'Hubungi prospek',
             'activity_deadline_days': 2},
        ],
    },
    'prioritize_warm_leads': {
        'name': 'Prioritaskan Prospek Hangat', 'group': 'CRM', 'model': 'crm.lead', 'trigger': 'filter',
        'description': 'Jika prospek membuka email, naikkan prioritasnya.',
        'activities': [
            {'key': 'a', 'type': 'send_email', 'name': 'Email Perkenalan', 'subject': 'Perkenalan layanan kami',
             'body': '<p>Terima kasih atas minat Anda. Berikut informasi layanan kami.</p>'},
            {'key': 'b', 'parent': 'a', 'type': 'wait', 'name': 'Tunggu 2 hari', 'interval_number': 2, 'interval_type': 'days'},
            {'key': 'c', 'parent': 'b', 'type': 'split', 'name': 'Membuka email?', 'condition_mode': 'interaction', 'interaction': 'open', 'source': 'a'},
            {'key': 'd', 'parent': 'c', 'branch': 'yes', 'type': 'update_record', 'name': 'Naikkan prioritas', 'update_field': 'priority', 'update_value': '2'},
        ],
    },
    'birthday_discount': {
        'name': 'Diskon Ulang Tahun', 'group': 'eCommerce', 'model': 'res.partner', 'trigger': 'anniversary',
        'date_field': 'create_date',
        'description': 'Setiap tahun pada hari kontak bergabung, kirim kupon diskon.',
        'activities': [
            {'key': 'a', 'type': 'coupon', 'name': 'Kirim Kupon Ulang Tahun', 'subject': 'Hadiah untuk Anda: kode {coupon_code}',
             'body': '<p>Terima kasih sudah bersama kami. Gunakan kode <b>{coupon_code}</b> untuk diskon spesial Anda.</p>', 'program': 'Diskon Ulang Tahun'},
        ],
    },
    'purchase_followup': {
        'name': 'Tindak Lanjut Pembelian', 'group': 'eCommerce', 'model': 'res.partner', 'trigger': 'event', 'event_type': 'purchase',
        'description': 'Setelah pelanggan membeli, tunggu 3 hari lalu tanyakan kepuasan dan tawarkan bantuan.',
        'activities': [
            {'key': 'a', 'type': 'wait', 'name': 'Tunggu 3 hari', 'interval_number': 3, 'interval_type': 'days'},
            {'key': 'b', 'parent': 'a', 'type': 'send_email', 'name': 'Email Tindak Lanjut', 'subject': 'Bagaimana pembelian Anda?',
             'body': '<p>Terima kasih sudah berbelanja. Bagaimana pengalaman Anda? Balas email ini jika perlu bantuan.</p>'},
        ],
    },
    'repeat_customers': {
        'name': 'Ciptakan Pelanggan Berulang', 'group': 'eCommerce', 'model': 'res.partner', 'trigger': 'filter',
        'domain': "[('sale_order_count', '=', 1)]",
        'description': 'Pelanggan dengan satu pesanan: tunggu 30 hari, jika belum memesan lagi kirim kupon.',
        'activities': [
            {'key': 'a', 'type': 'wait', 'name': 'Tunggu 30 hari', 'interval_number': 30, 'interval_type': 'days'},
            {'key': 'b', 'parent': 'a', 'type': 'split', 'name': 'Sudah memesan lagi?', 'condition_mode': 'filter',
             'domain': "[('sale_order_count', '>', 1)]"},
            {'key': 'c', 'parent': 'b', 'branch': 'yes', 'type': 'log_note', 'name': 'Catat pelanggan setia', 'note_body': 'Sudah memesan lebih dari sekali.'},
            {'key': 'd', 'parent': 'b', 'branch': 'no', 'type': 'coupon', 'name': 'Kupon Pesanan Kedua', 'subject': 'Kami rindu Anda: kode {coupon_code}',
             'body': '<p>Pesan lagi dan hemat dengan kode <b>{coupon_code}</b>.</p>', 'program': 'Kupon Pesanan Kedua'},
        ],
    },
    'anniversary_greeting': {
        'name': 'Ucapan Hari Jadi', 'group': 'Pemasaran', 'model': 'res.partner', 'trigger': 'anniversary',
        'date_field': 'create_date', 'description': 'Setiap tahun pada hari kontak bergabung, kirim ucapan terima kasih.',
        'activities': [
            {'key': 'a', 'type': 'send_email', 'name': 'Ucapan Hari Jadi', 'subject': 'Terima kasih sudah bersama kami',
             'body': '<p>Hari ini setahun lagi Anda bersama kami. Terima kasih!</p>'},
        ],
    },
}


class MarketingTemplates(models.AbstractModel):
    _name = 'marketing.campaign.templates'
    _description = 'Templat Kampanye'

    def get_available(self):
        """Templat yang bisa dipakai: model targetnya harus terpasang."""
        types = dict(self.env['marketing.activity']._fields['activity_type'].selection)
        return {k: v for k, v in TEMPLATES.items() if v['model'] in self.env and all(n['type'] in types for n in v['activities'])}

    def side_effects(self, spec, program=None, lists=None, discount=10):
        """Catatan di luar kampanye yang akan ikut dibuat (daftar mailing, program kupon), agar terlihat sebelum diterapkan."""
        out = []
        for node in (spec or {}).get('activities', []):
            for name in (node.get('lists') or []) if not lists else []:
                if not self.env['mailing.list'].search_count([('name', '=', name)], limit=1):
                    out.append(self.env._('Daftar mailing "%s"', name))
            if node.get('program') and not program and not self.env['loyalty.program'].search_count([('name', '=', node['program'])], limit=1):
                out.append(self.env._('Program kupon "%(name)s" (diskon %(pct)g%%)', name=node['program'], pct=discount))
        return list(dict.fromkeys(out))

    def match(self, text):
        """Kunci templat yang paling cocok dengan deskripsi bebas (tanpa AI), atau None bila tidak jelas."""
        def words(value):
            return {w for w in re.findall(r'\w+', (value or '').lower()) if len(w) > 3 and w not in STOP}
        have = words(text)
        scores = {k: 2 * len(words(v['name']) & have) + len((words(v['description']) - words(v['name'])) & have) for k, v in self.get_available().items()}
        best = max(scores.values(), default=0)
        top = [k for k, v in scores.items() if v == best]
        return top[0] if best >= 2 and len(top) == 1 else None

    def apply(self, campaign, key, **choices):
        tpl = TEMPLATES[key]
        if tpl['model'] not in self.env:
            raise ValueError(tpl['model'])
        return self.apply_spec(campaign, tpl, **choices)

    def _coupon_program(self, name, discount=10):
        Program = self.env['loyalty.program']
        program = Program.search([('name', '=', name)], limit=1)
        if program:
            return program
        return Program.create({
            'name': name, 'program_type': 'coupons',
            'reward_ids': [(0, 0, {'reward_type': 'discount', 'discount': discount, 'discount_mode': 'percent', 'discount_applicability': 'order'})],
        })

    def _activity_vals(self, node):
        """Isian tambahan untuk jenis langkah milik modul lain."""
        return {}

    def apply_spec(self, campaign, tpl, program=None, lists=None, discount=10):
        """Terapkan spesifikasi (templat bawaan atau hasil AI yang sudah divalidasi) ke kampanye.
        `program`/`lists` = pilihan pengguna, dipakai sebagai ganti membuat yang baru."""
        campaign._check_replace_activities()
        made_outside = self.side_effects(tpl, program, lists, discount)
        model = self.env['ir.model']._get(tpl['model'])
        vals = {'model_id': model.id, 'trigger_type': tpl['trigger'], 'domain': tpl.get('domain', '[]')}
        if tpl.get('date_field'):
            vals['date_field_id'] = self.env['ir.model.fields']._get(tpl['model'], tpl['date_field']).id
        if tpl.get('date_offset'):
            vals['date_offset_days'] = tpl['date_offset']
        if tpl.get('event_type'):
            vals['event_type'] = tpl['event_type']
        if campaign.unique_field_id.sudo().model != tpl['model']:
            vals['unique_field_id'] = campaign._default_unique_field(tpl['model']).id
        campaign.write(vals)
        campaign.activity_ids.unlink()
        made = {}
        Act = self.env['marketing.activity']
        for seq, node in enumerate(tpl['activities'], start=1):
            a = {
                'campaign_id': campaign.id, 'name': node['name'], 'activity_type': node['type'], 'sequence': seq * 10,
                'parent_id': made[node['parent']].id if node.get('parent') else False,
                'branch': node.get('branch', 'default'),
            }
            for f in ('subject', 'interval_number', 'interval_type', 'condition_mode', 'interaction', 'timeout_number',
                      'timeout_type', 'subscription_action', 'activity_summary', 'activity_deadline_days', 'note_body',
                      'update_value', 'sms_body'):
                if f in node:
                    a[f] = node[f]
            if 'domain' in node:
                a['activity_domain'] = node['domain']
            if 'body' in node:
                a['body_html'] = node['body']
            if node.get('update_field'):
                a['update_field_id'] = self.env['ir.model.fields']._get(tpl['model'], node['update_field']).id
            if node.get('lists'):
                targets = lists or self.env['mailing.list']
                for n in node['lists'] if not lists else []:
                    targets |= targets.search([('name', '=', n)], limit=1) or targets.create({'name': n})
                a['list_ids'] = [(6, 0, targets.ids)]
            if node.get('program'):
                a['loyalty_program_id'] = (program or self._coupon_program(node['program'], discount)).id
            made[node['key']] = Act.create({**a, **self._activity_vals(node)})
        for node in tpl['activities']:
            if node.get('source'):
                made[node['key']].source_activity_id = made[node['source']]
        if made_outside:
            campaign.message_post(body=self.env._('Ikut dibuat: %s.', ', '.join(made_outside)))
        return campaign

    # ---------- validasi spesifikasi dari AI ----------
    AI_TYPES = ('send_email', 'send_sms', 'log_note', 'wait', 'new_path', 'split', 'wait_condition', 'update_subscription')
    AI_TRIGGERS = ('filter', 'manual', 'webhook', 'anniversary', 'date', 'event')
    AI_EVENTS = ('subscribe', 'cart', 'purchase')

    def validate_ai_spec(self, spec):
        """Kembalikan spesifikasi bersih atau naikkan ValueError. Hanya bidang yang dikenal yang diteruskan."""
        if not isinstance(spec, dict):
            raise ValueError('Format bukan objek JSON.')
        model = spec.get('model') or 'res.partner'
        if model not in self.env or not self.env[model]._fields.get('message_ids'):
            raise ValueError(f'Model target "{model}" tidak tersedia.')
        trigger = spec.get('trigger') or 'manual'
        if trigger not in self.AI_TRIGGERS:
            raise ValueError(f'Pemicu "{trigger}" tidak dikenal.')
        out = {'model': model, 'trigger': trigger, 'activities': [], 'name': str(spec.get('name') or '')[:80]}
        if trigger == 'event':
            if model != 'res.partner' or spec.get('event_type') not in self.AI_EVENTS:
                raise ValueError('Pemicu Peristiwa butuh target Kontak dan event_type subscribe/cart/purchase.')
            out['event_type'] = spec['event_type']
        if trigger in ('date', 'anniversary'):
            field = spec.get('date_field') or 'create_date'
            f = self.env[model]._fields.get(field)
            if not f or f.type not in ('date', 'datetime'):
                raise ValueError(f'Kolom tanggal "{field}" tidak valid.')
            out['date_field'] = field
        acts = spec.get('activities')
        if not isinstance(acts, list) or not acts or len(acts) > 20:
            raise ValueError('Aktivitas harus berupa daftar 1-20 langkah.')
        keys = set()
        for node in acts:
            key, typ = str(node.get('key') or ''), node.get('type')
            if not key or key in keys:
                raise ValueError('Setiap langkah butuh "key" unik.')
            if typ not in self.AI_TYPES:
                raise ValueError(f'Tipe aktivitas "{typ}" tidak diizinkan.')
            parent = node.get('parent')
            if parent and parent not in keys:
                raise ValueError(f'Induk "{parent}" harus didefinisikan sebelum anaknya.')
            branch = node.get('branch', 'default')
            parent_type = next((n['type'] for n in out['activities'] if n['key'] == parent), None)
            if branch not in ('default', 'yes', 'no') or (branch != 'default' and parent_type not in ('split', 'wait_condition')):
                raise ValueError('Cabang yes/no hanya di bawah split atau wait_condition.')
            clean = {'key': key, 'type': typ, 'name': str(node.get('name') or typ)[:80], 'branch': branch}
            if parent:
                clean['parent'] = parent
            if typ == 'wait':
                clean['interval_number'] = max(1, min(int(node.get('interval_number') or 1), 365))
                clean['interval_type'] = node.get('interval_type') if node.get('interval_type') in ('hours', 'days', 'weeks', 'months') else 'days'
            if typ in ('split', 'wait_condition'):
                clean['condition_mode'] = 'interaction'
                clean['interaction'] = node.get('interaction') if node.get('interaction') in ('open', 'click', 'reply', 'bounce') else 'open'
                src = node.get('source')
                if src:
                    if src not in keys:
                        raise ValueError('Sumber interaksi harus langkah email/SMS sebelumnya.')
                    clean['source'] = src
                if typ == 'wait_condition' and node.get('timeout_number'):
                    clean['timeout_number'] = max(1, min(int(node['timeout_number']), 365))
                    clean['timeout_type'] = node.get('timeout_type') if node.get('timeout_type') in ('hours', 'days', 'weeks', 'months') else 'days'
            if typ == 'send_email':
                clean['subject'] = str(node.get('subject') or clean['name'])[:200]
                clean['body'] = str(node.get('body') or '')[:5000]
            if typ == 'send_sms':
                clean['sms_body'] = str(node.get('sms_body') or '')[:480]
            if typ == 'log_note':
                clean['note_body'] = str(node.get('note_body') or '')[:1000]
            if typ == 'update_subscription':
                clean['subscription_action'] = 'remove' if node.get('subscription_action') == 'remove' else 'add'
                clean['lists'] = [str(n)[:80] for n in (node.get('lists') or [])][:5]
            keys.add(key)
            out['activities'].append(clean)
        return out
