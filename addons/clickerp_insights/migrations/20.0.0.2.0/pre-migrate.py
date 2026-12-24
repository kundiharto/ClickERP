"""Rekomendasi lama tetap ada dan tetap satu baris per aturan; hanya nama status dan kunci uniknya yang berubah."""


def migrate(cr, version):
    cr.execute("ALTER TABLE clickerp_insight DROP CONSTRAINT IF EXISTS clickerp_insight_user_code_unique")
    cr.execute("ALTER TABLE clickerp_insight ADD COLUMN IF NOT EXISTS dedup_key varchar, ADD COLUMN IF NOT EXISTS active boolean, ADD COLUMN IF NOT EXISTS priority varchar, ADD COLUMN IF NOT EXISTS rank integer, "
               "ADD COLUMN IF NOT EXISTS first_seen_at timestamp")
    cr.execute("""UPDATE clickerp_insight SET dedup_key = code, active = true, first_seen_at = COALESCE(first_seen_at, create_date),
                  state = CASE state WHEN 'open' THEN 'new' WHEN 'dismissed' THEN 'snoozed' ELSE state END,
                  priority = CASE severity WHEN 'critical' THEN 'high' WHEN 'warning' THEN 'normal' ELSE 'low' END,
                  rank = CASE severity WHEN 'critical' THEN 19 WHEN 'warning' THEN 29 ELSE 39 END
                  WHERE dedup_key IS NULL""")
