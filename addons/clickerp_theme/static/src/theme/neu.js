import { onMounted, onWillUnmount } from "@odoo/owl";

let screens = 0;

/** Pakai warna grafik dan ukuran padat selama layar ini terbuka. Dihitung, karena layar baru dipasang sebelum layar lama dilepas. */
export function useNeu() {
    onMounted(() => {
        screens++;
        document.body.classList.add("ck-neu-on");
    });
    onWillUnmount(() => {
        screens--;
        document.body.classList.toggle("ck-neu-on", screens > 0);
    });
}
