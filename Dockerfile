# ClickERP — image dibangun dari inti Odoo 20.0 Community yang dikunci (submodule ./odoo)
FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential libpq-dev libldap2-dev libsasl2-dev libxml2-dev libxslt1-dev \
      libjpeg-dev zlib1g-dev libfreetype6-dev libffi-dev libssl-dev \
      libcairo2-dev pkg-config \
      fonts-noto-core fonts-noto-mono xfonts-75dpi xfonts-base \
      node-less npm curl ca-certificates postgresql-client git \
    && npm install -g rtlcss \
    && rm -rf /var/lib/apt/lists/*

# Pembuat PDF untuk faktur, penawaran, dan laporan. Versi dan checksum dikunci di skripnya.
COPY tools/pasang_wkhtmltopdf.sh /tmp/pasang_wkhtmltopdf.sh
RUN sh /tmp/pasang_wkhtmltopdf.sh

COPY odoo/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && pip install --no-cache-dir psycopg2-binary || true
# phonenumbers: validasi/normalisasi telepon E.164 untuk clickerp_partner_dedupe (opsional; tanpa ini dipakai fallback ID)
RUN pip install --no-cache-dir phonenumbers
# rlPyCairo: penggambar barcode dan QR untuk reportlab 4. Tanpa ini semua cetakan berbarcode gagal, jadi diperiksa saat image dibangun.
RUN pip install --no-cache-dir rlPyCairo==0.3.0 \
    && python -c "from reportlab.graphics.barcode import createBarcodeDrawing as b; [b(k, value='UJI-1', format='png').asString('png') for k in ('Code128', 'QR')]"

COPY odoo /opt/odoo
COPY addons /mnt/clickerp-addons
COPY brand-assets/ /opt/odoo/
COPY tools/rebrand_po.py /tmp/rebrand_po.py
RUN python /tmp/rebrand_po.py /opt/odoo
COPY config/odoo.conf /etc/odoo/odoo.conf
RUN useradd -m -d /var/lib/odoo -s /bin/bash odoo \
    && mkdir -p /var/lib/odoo && chown -R odoo /var/lib/odoo /etc/odoo
USER odoo
EXPOSE 8069 8072
ENTRYPOINT ["python", "/opt/odoo/odoo-bin", "-c", "/etc/odoo/odoo.conf"]
