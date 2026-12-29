import { onMounted, onPatched, signal, useListener } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { ButtonBox } from "@web/views/form/button_box/button_box";

const GAP = 8;

/** Benar bila deretan tombolnya menyentuh penunjuk halaman di sebelah kanannya. */
export function overlaps(box) {
    const pager = box?.closest(".o_control_panel_main")?.querySelector(".o_control_panel_navigation");
    if (!pager) {
        return false;
    }
    const own = box.getBoundingClientRect();
    return [...pager.children].some((el) => {
        const next = el.getBoundingClientRect();
        return next.width && own.bottom > next.top && own.top < next.bottom && own.right + GAP > next.left && own.left < next.right;
    });
}

/** Bawaannya menghitung jumlah tombol dari lebar layar, padahal bilah samping ikut memakan tempat. Di sini tombol yang tidak muat
 *  dipindahkan ke menu "Selengkapnya" satu per satu, dan hanya bila memang tidak muat. */
patch(ButtonBox.prototype, {
    setup() {
        super.setup();
        this.fitRef = signal.ref();
        this.fitLimit = signal(null);
        const fit = () => {
            if (this.visibleButtons.length > 1 && overlaps(this.fitRef())) {
                this.fitLimit.set(this.visibleButtons.length - 1);
            }
        };
        onMounted(fit);
        onPatched(fit);
        useListener(window, "resize", () => (this.fitLimit() === null ? fit() : this.fitLimit.set(null)));
    },
    get visibleButtons() {
        const limit = this.fitLimit();
        return limit === null ? super.visibleButtons : super.visibleButtons.slice(0, limit);
    },
    get additionalButtons() {
        const limit = this.fitLimit();
        return limit === null ? super.additionalButtons : [...super.visibleButtons.slice(limit), ...super.additionalButtons];
    },
    get isFull() {
        return super.isFull || this.fitLimit() !== null;
    },
});
