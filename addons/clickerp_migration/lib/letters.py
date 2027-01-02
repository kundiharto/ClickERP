"""Mengubah templat email QWeb milik sales menjadi teks dengan variabel sederhana. Yang tidak dikenali tidak ditebak."""
import re

from lxml import etree, html

WORDS = (       # (pola ungkapan lamanya, penggantinya)
    (r'object\.partner_id\.title\b.*', ''), (r'object\.partner_id\.\w*name\b.*', '{{nama}}'), (r'object\.state in .*', 'Penawaran'), (r'doc_name\b.*', 'penawaran'), (r'object\.(?:display_)?name\b.*', '{{nomor}}'),
    (r'format_amount\(object\.amount_total.*', '{{total}}'), (r'object\.validity_date\b.*', '{{berlaku_sampai}}'), (r'(?:object|user)\.company_id\.name\b.*', '{{perusahaan}}'),
    (r'(?:object\.user_id|user)\.(?:display_)?name\b.*', '{{salesperson}}'), (r'(?:object\.user_id|user)\.email\w*\b.*', '{{email_sales}}'), (r'(?:object\.user_id|user)\.(?:phone|mobile)\b.*', '{{telepon_sales}}'))
DROPPED = re.compile(r'proforma|object\.origin|object\.client_order_ref')       # cabang yang tidak berlaku bagi penawaran biasa
GREETING = re.compile(r'\b(?:yth|dear|halo|hello|kepada|selamat (?:pagi|siang|sore|malam)|dengan hormat)\b', re.I)


class Unknown(ValueError):
    """Ada logika atau isian yang tidak punya padanan."""


def word(expression):
    expression = (expression or '').strip()
    for pattern, answer in WORDS:
        if re.fullmatch(pattern, expression, re.S):
            return answer
    raise Unknown(expression)


def plain(text):
    """Untuk judulnya: `{{ ungkapan }}` menjadi `{{variabel}}`."""
    return ' '.join(re.sub(r'\{\{\s*(.*?)\s*\}\}', lambda found: word(found[1]), text or '', flags=re.S).split())


def _replace(node, text):
    """Ganti simpul dengan teks, tanpa kehilangan teks sesudahnya."""
    parent, before, text = node.getparent(), node.getprevious(), text + (node.tail or '')
    if before is not None:
        before.tail = (before.tail or '') + text
    else:
        parent.text = (parent.text or '') + text
    parent.remove(node)


def letter(source):
    """Isi emailnya dengan variabel sederhana."""
    root = html.fragment_fromstring(source or '', create_parent='div')
    for node in list(root.iter()):
        if not isinstance(node.tag, str) or node is root or node.getparent() is None:
            continue
        rules = {name: value for name, value in node.attrib.items() if name.startswith('t-')}
        if 't-set' in rules:
            _replace(node, '')
        elif 't-if' in rules or 't-elif' in rules:
            if not DROPPED.search(rules.get('t-if') or rules.get('t-elif')):
                raise Unknown(rules.get('t-if') or rules.get('t-elif'))
            _replace(node, '')
        elif 't-out' in rules or 't-esc' in rules:
            _replace(node, word(rules.get('t-out') or rules.get('t-esc')))
        elif set(rules) - {'t-else'}:
            raise Unknown(', '.join(rules))
        elif node.tag == 't':
            node.drop_tag()
    done = (root.text or '') + ''.join(etree.tostring(child, encoding='unicode', method='html') for child in root)
    return re.sub(r'NAMA CUSTOMER', '{{nama}}', done)


def opens_politely(text):
    """Benar bila suratnya sudah punya pembuka; selain itu isinya hanya tanda tangan."""
    return '{{nama}}' in text or bool(GREETING.search(re.sub(r'<[^>]+>', ' ', text)))
