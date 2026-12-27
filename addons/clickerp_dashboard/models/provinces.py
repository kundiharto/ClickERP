"""Provinsi untuk peta dan alur barang: titik tengah, pulau, dan penyamaan nama. Nama provinsi di data bisa berbeda ejaan
("Sumatera Utara", "Sumatra Utara", "DKI Jakarta"), jadi dicocokkan lewat nama yang sudah dirapikan, bukan lewat kode."""
import re

# nama baku: (bujur, lintang, pulau)
PROVINCES = {
    'Aceh': (96.8, 4.4, 'Sumatra'), 'Sumatera Utara': (98.9, 2.4, 'Sumatra'), 'Sumatera Barat': (100.5, -.8, 'Sumatra'), 'Riau': (101.7, .5, 'Sumatra'),
    'Kepulauan Riau': (104.4, 1.0, 'Sumatra'), 'Jambi': (102.7, -1.7, 'Sumatra'), 'Sumatera Selatan': (104.1, -3.2, 'Sumatra'), 'Bangka Belitung': (106.5, -2.5, 'Sumatra'),
    'Bengkulu': (102.4, -3.7, 'Sumatra'), 'Lampung': (105.0, -4.9, 'Sumatra'),
    'Banten': (106.1, -6.4, 'Jawa'), 'Jakarta': (106.85, -6.2, 'Jawa'), 'Jawa Barat': (107.6, -6.9, 'Jawa'), 'Jawa Tengah': (110.2, -7.2, 'Jawa'),
    'Yogyakarta': (110.4, -7.9, 'Jawa'), 'Jawa Timur': (112.7, -7.6, 'Jawa'),
    'Bali': (115.1, -8.4, 'Bali dan Nusa Tenggara'), 'Nusa Tenggara Barat': (117.4, -8.7, 'Bali dan Nusa Tenggara'), 'Nusa Tenggara Timur': (121.8, -8.7, 'Bali dan Nusa Tenggara'),
    'Kalimantan Barat': (110.9, -.1, 'Kalimantan'), 'Kalimantan Tengah': (113.4, -1.6, 'Kalimantan'), 'Kalimantan Selatan': (115.4, -3.0, 'Kalimantan'),
    'Kalimantan Timur': (116.4, .5, 'Kalimantan'), 'Kalimantan Utara': (116.5, 3.1, 'Kalimantan'),
    'Sulawesi Utara': (124.5, 1.1, 'Sulawesi'), 'Gorontalo': (122.4, .7, 'Sulawesi'), 'Sulawesi Tengah': (121.0, -1.2, 'Sulawesi'), 'Sulawesi Barat': (119.3, -2.5, 'Sulawesi'),
    'Sulawesi Selatan': (120.0, -4.1, 'Sulawesi'), 'Sulawesi Tenggara': (122.2, -4.1, 'Sulawesi'),
    'Maluku Utara': (127.9, .9, 'Maluku dan Papua'), 'Maluku': (129.3, -3.2, 'Maluku dan Papua'), 'Papua Barat Daya': (131.9, -1.1, 'Maluku dan Papua'),
    'Papua Barat': (133.6, -2.0, 'Maluku dan Papua'), 'Papua Tengah': (136.2, -3.6, 'Maluku dan Papua'), 'Papua Pegunungan': (139.2, -4.2, 'Maluku dan Papua'),
    'Papua Selatan': (139.4, -7.0, 'Maluku dan Papua'), 'Papua': (140.0, -2.8, 'Maluku dan Papua'),
}
NOISE = re.compile(r'\b(provinsi|daerah|khusus|istimewa|ibukota|ibu kota|dki|di)\b|[^a-z ]')


def tidy(name):
    name = NOISE.sub(' ', (name or '').lower().replace('.', '')).replace('sumatra', 'sumatera')
    return ' '.join(name.split()).replace('kepulauan bangka', 'bangka')


BY_NAME = {tidy(name): name for name in PROVINCES}


def province_of(state):
    """Nama baku provinsi, atau None bila bukan provinsi Indonesia yang dikenal."""
    return BY_NAME.get(tidy(state.name)) if state and state.country_id.code == 'ID' else None
