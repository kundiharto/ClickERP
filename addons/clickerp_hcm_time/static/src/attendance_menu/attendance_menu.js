import { ActivityMenu } from "@hr_attendance/components/attendance_menu/attendance_menu";
import { useBus } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";

/** Tombol absen di Kepegawaian Saya memakai panel ini, jadi lokasi, foto, dan aturan perusahaannya tidak ditulis dua kali. */
patch(ActivityMenu.prototype, {
    setup() {
        super.setup();
        useBus(this.env.bus, "HCM:PUNCH", ({ detail }) => this.punchFromCard(detail.checkedIn));
    },

    async punchFromCard(expected) {
        await this.searchReadEmployee();
        if (this.state.checkedIn !== expected) {
            // Sudah absen dari kios atau perangkat lain sejak kartunya dibuka: menekan lagi justru membalik keadaannya.
            this.notification.add(this.state.checkedIn ? "Anda sudah tercatat masuk." : "Anda sudah tercatat keluar.", { type: "info" });
            this.env.bus.trigger("HCM:RELOAD");
            return;
        }
        if (this.showVideoStream) {
            this.dropdown.open(); // perusahaan meminta foto: kameranya ada di panel
            return;
        }
        await this.signInOut();
    },

    async checking() {
        try {
            return await super.checking(...arguments);
        } finally {
            this.env.bus.trigger("HCM:RELOAD");
        }
    },
});
