def migrate(cr, version):
    """Satu transaksi kini bisa punya beberapa gerbang, dibedakan bagiannya."""
    cr.execute("ALTER TABLE clickerp_approval_gate DROP CONSTRAINT IF EXISTS clickerp_approval_gate_unique_model")
