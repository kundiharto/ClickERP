"""Membaca satu baris kemampuan dari datasheet: 'Suhu: -20 s/d 60 °C; akurasi ±0,5 °C; resolusi 0,1'. Fungsi murni.

Baris yang tidak jelas menghasilkan None. Lebih baik dilewati daripada menebak angka teknis."""
import re

_UNSIGNED = r'\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?'
_N = rf'[-+]?\s?(?:{_UNSIGNED})'
_UNIT = r'[^\d\s±<>=+.~-][^\s;]{0,14}(?:\s[^\d\s;()]{1,8})?'
_SEP = r'(?:-|~|\.{2,3}|sampai dengan|sampai|s/d|sd|hingga|to|until)'
_RANGE = re.compile(rf'^({_N})\s*({_UNIT})?\s*{_SEP}\s*({_N})\s*({_UNIT})?$', re.I)
_MAX = re.compile(rf'^(?:maks(?:imum|imal)?|max(?:imum)?|hingga|sampai|up to|≤|<=|<)\.?\s*({_N})\s*({_UNIT})?$', re.I)
_MIN = re.compile(rf'^(?:min(?:imum|imal)?|mulai|di atas|from|≥|>=|>)\.?\s*({_N})\s*({_UNIT})?$', re.I)
_PLUS_MINUS = re.compile(rf'^(?:±|\+/-)\s*({_UNSIGNED})\s*({_UNIT})?$', re.I)
_ACCURACY = re.compile(r'^(?:akurasi|accuracy|ketelitian)\b\s*:?\s*(.*)$', re.I)
_RESOLUTION = re.compile(rf'^(?:resolusi|resolution|daya baca|readability)\b\s*:?\s*({_UNSIGNED})\s*({_UNIT})?$', re.I)
_CLASS = re.compile(r'^(?:kelas|class|accuracy class|kelas akurasi)\s*:?\s*([\w.,]{1,6})$', re.I)
_PERCENT = re.compile(rf'({_UNSIGNED})\s*%\s*(?:of\s+|dari\s+)?(f\.?s\.?|full scale|skala penuh|rdg|reading|pembacaan|m\.?v\.?)?(?=\s*(?:$|\+))', re.I)
_DIGITS = re.compile(r'\+\s*(\d{1,3})\s*(?:digits?|dgts?|counts?|lsd|d)\b', re.I)
_ABSOLUTE = re.compile(rf'^({_UNSIGNED})\s*({_UNIT})?$')
_LABEL_NOISE = re.compile(r'^(?:rentang ukur|rentang pengukuran|rentang|measuring range|measurement range|range)\s+(?:of\s+)?|\s+(?:measuring range|measurement range|range)$', re.I)


def number(text):
    """(nilai, meragukan). '1.500' bisa berarti 1500 atau 1,5; dibaca ribuan dan ditandai meragukan."""
    s = text.replace(' ', '').lstrip('+')
    sign = -1 if s.startswith('-') else 1
    s = s.lstrip('-')
    if re.fullmatch(r'0[.,]\d+', s):
        return sign * float(s.replace(',', '.')), False
    if re.fullmatch(r'\d{1,3}[.,]\d{3}', s):
        return sign * float(re.sub(r'[.,]', '', s)), True
    if len(set(re.findall(r'[.,]', s))) == 2:   # pemisah terakhir adalah desimal
        cut = max(s.rfind('.'), s.rfind(','))
        return sign * float(re.sub(r'[.,]', '', s[:cut]) + '.' + s[cut + 1:]), False
    if len(re.findall(r'[.,]', s)) > 1:
        return sign * float(re.sub(r'[.,]', '', s)), False
    return sign * float(s.replace(',', '.')), False


def _range(text):
    """{'low', 'high', 'open_low', 'open_high', 'unit', 'doubtful'} atau None."""
    match = _PLUS_MINUS.match(text)
    if match:
        value, doubtful = number(match[1])
        return {'low': -value, 'high': value, 'open_low': False, 'open_high': False, 'unit': match[2] or '', 'doubtful': doubtful}
    match = _RANGE.match(text)
    if match:
        (low, d1), (high, d2) = number(match[1]), number(match[3])
        first, unit = (match[2] or '').strip(), (match[4] or '').strip()
        if low >= high or (first and first.lower() != unit.lower()):
            return None
        return {'low': low, 'high': high, 'open_low': False, 'open_high': False, 'unit': unit, 'doubtful': d1 or d2}
    for pattern, key in ((_MAX, 'high'), (_MIN, 'low')):
        match = pattern.match(text)
        if match:
            value, doubtful = number(match[1])
            return {'low': None, 'high': None, key: value, 'open_low': key == 'high', 'open_high': key == 'low', 'unit': match[2] or '', 'doubtful': doubtful}
    return None


def _accuracy(text):
    out, body = {}, re.sub(r'±|\+/-|[()]', '', text).strip()
    percent, digits = _PERCENT.search(body), _DIGITS.search(body)
    if percent and percent[2]:
        out['accuracy_rel_pct'] = number(percent[1])[0]
        out['accuracy_rel_basis'] = 'full_scale' if percent[2].lower()[0] in 'fs' else 'reading'
    elif not percent:
        plain = _ABSOLUTE.match(_DIGITS.sub('', body).strip())
        if plain:
            out.update(accuracy_abs=number(plain[1])[0], accuracy_unit=(plain[2] or '').strip())
    if out and digits:
        out['accuracy_digits'] = int(digits[1])
    return out or {'accuracy_note': text.strip()[:120]}   # tidak terbaca pasti: simpan tulisannya saja


def parse_line(line):
    text = (line or '').replace('−', '-').replace('–', '-').replace('—', '-').replace('…', '...').strip(' \t•*·')
    left, sep, right = text.partition('\t')
    if not sep:
        left, sep, right = text.partition(':')
    if not sep or not left.strip() or not right.strip():
        return None
    out = {'label': _LABEL_NOISE.sub('', left.strip(' :')).strip(), 'accuracy_abs': None}
    for part in filter(None, (p.strip(' .') if p.strip().endswith('.') else p.strip() for p in re.split(r'[;\t]|,\s+', right))):
        accuracy, resolution, klass = _ACCURACY.match(part), _RESOLUTION.match(part), _CLASS.match(part)
        if klass:
            out['accuracy_class'] = klass[1]
        elif resolution:
            out.update(resolution=number(resolution[1])[0], resolution_unit=(resolution[2] or '').strip())
        elif accuracy and accuracy[1]:
            out.update(_accuracy(accuracy[1]))
        elif 'unit' not in out:
            found = _range(part)
            if not found:
                return None
            out.update(found, unit=found['unit'].strip())
    return out if 'unit' in out else None
