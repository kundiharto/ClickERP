import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

/** Dua bentuk sekaligus: editor website mengambil HTML-nya, kotak isian biasa mengambil teksnya. */
export async function writePackage({ html, text }) {
    const blob = (content, type) => new Blob([content], { type });
    await browser.navigator.clipboard.write([
        new ClipboardItem({ "text/html": blob(html, "text/html"), "text/plain": blob(text, "text/plain") }),
    ]);
}

export function copyPackageAction(env, { params }) {
    const notification = useService("notification");
    const copy = async (retry = false) => {
        try {
            await writePackage(params);
        } catch {
            // Sebagian peramban hanya mengizinkan menyalin tepat saat diklik, sedangkan isinya baru datang dari server sesudahnya
            notification.add(retry ? "Peramban menolak menyalin. Buka kontennya, tab Versi, lalu salin isinya dari sana." : "Paketnya sudah siap.", {
                type: retry ? "danger" : "warning",
                sticky: true,
                buttons: retry ? [] : [{ name: "Salin Sekarang", primary: true, onClick: () => copy(true) }],
            });
            return;
        }
        notification.add(params.message, { title: "Paket terbit tersalin", type: "success", autocloseDelay: 12000 });
    };
    copy();
}

registry.category("actions").add("clickerp_copy_package", copyPackageAction);
