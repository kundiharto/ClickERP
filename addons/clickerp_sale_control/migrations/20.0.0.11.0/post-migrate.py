def migrate(cr, version):
    """Pengajuan lama: yang disetujui sama dengan yang diminta."""
    cr.execute("""UPDATE clickerp_sale_exception e SET ok_term_id = CASE WHEN e.after_confirm THEN e.new_term_id ELSE o.payment_term_id END,
                         ok_dp_percent = e.dp_percent, ok_amount = e.amount_total
                    FROM sale_order o WHERE o.id = e.order_id AND e.ok_amount IS NULL""")
    cr.execute("UPDATE clickerp_sale_exception_line SET ok_minimum = qty WHERE ok_minimum IS NULL")
