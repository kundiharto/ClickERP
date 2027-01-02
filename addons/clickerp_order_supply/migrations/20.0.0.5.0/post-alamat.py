def migrate(cr, version):
    """Alamat asal yang dulu satu teks bebas pindah ke isian alamat. Kolom lamanya dihapus sendiri sesudah ini."""
    cr.execute("""UPDATE product_supplierinfo SET origin_street = btrim(regexp_replace(origin_address, '\\s*\\n\\s*', ', ', 'g'))
                   WHERE btrim(coalesce(origin_address, '')) <> '' AND origin_street IS NULL""")
