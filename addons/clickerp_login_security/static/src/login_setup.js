import { Component, t, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { Dialog } from "@web/core/dialog/dialog";
import { post } from "@web/core/network/http_service";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { redirect } from "@web/core/utils/urls";
import { session } from "@web/session";

const TEXTS = {
    code: {
        title: "Siapkan kode masuk Anda",
        button: "Siapkan Sekarang",
        required: "Peran Anda wajib memakai kode dari ponsel saat masuk, supaya akun Anda tetap aman walau kata sandinya diketahui orang.",
        remind: "Akun Anda tetap aman walau kata sandinya diketahui orang.",
        method: "action_totp_enable_wizard",
    },
    password: {
        title: "Ganti kata sandi Anda",
        button: "Ganti Sekarang",
        required: "Kata sandi Anda belum memenuhi aturan perusahaan, jadi perlu diganti sebelum melanjutkan.",
        remind: "Yang sekarang belum memenuhi aturan perusahaan.",
        method: "preference_change_password",
    },
};

export class LoginSetupDialog extends Component {
    static template = "clickerp_login_security.SetupDialog";
    static components = { Dialog };
    props = useProps({ close: t.function(), kind: t.string(), start: t.function() });

    get texts() {
        return TEXTS[this.props.kind];
    }
    start() {
        this.props.close({ started: true });
        this.props.start();
    }
    async logout() {
        redirect(await post("/web/session/logout", { csrf_token: odoo.csrf_token }, "url"));
    }
}

/** Sesudah masuk: yang wajib ditahan sampai selesai disiapkan, yang hanya diingatkan muncul sekali setiap kali masuk. */
export const loginSetupService = {
    dependencies: ["action", "dialog", "notification", "orm"],
    start(env, { action, dialog, notification, orm }) {
        const check = async () => handle(await orm.call("res.users", "login_setup_state", []));

        const open = async (kind) => {
            const next = await orm.call("res.users", TEXTS[kind].method, [[user.userId]]);
            await action.doAction(next, { onClose: check });
        };

        const handle = (needs) => {
            if (!needs) {
                return;
            }
            for (const kind of ["password", "code"]) {
                if (needs[kind] === "required") {
                    let started = false;
                    const start = async () => {
                        try {
                            await open(kind);
                        } catch (error) {
                            await check();
                            throw error;
                        }
                    };
                    dialog.add(
                        LoginSetupDialog,
                        { kind, start: () => ((started = true), start()) },
                        // Ditutup dengan Esc, tombol silang, atau perpindahan layar: langsung tampil lagi.
                        { onClose: () => setTimeout(() => !started && handle(needs)) }
                    );
                    return;
                }
            }
            for (const kind of ["password", "code"]) {
                const seen = `clickerp_login_${kind}_${user.userId}`;
                if (needs[kind] === "remind" && !browser.sessionStorage.getItem(seen)) {
                    browser.sessionStorage.setItem(seen, "1");
                    const close = notification.add(TEXTS[kind].remind, {
                        title: TEXTS[kind].title,
                        type: "warning",
                        sticky: true,
                        buttons: [
                            { name: TEXTS[kind].button, primary: true, onClick: () => (close(), open(kind)) },
                            { name: "Nanti", onClick: () => close() },
                        ],
                    });
                }
            }
        };

        if (session.login_setup) {
            // Layar pertama menutup semua dialog saat dimuat, jadi tunggu sampai layarnya tampil.
            let shown = false;
            const show = () => {
                if (!shown) {
                    shown = true;
                    handle(session.login_setup);
                }
            };
            env.bus.addEventListener("ACTION_MANAGER:UI-UPDATED", show, { once: true });
            env.bus.addEventListener("WEB_CLIENT_READY", () => browser.setTimeout(show, 5000), { once: true });
        }
    },
};

registry.category("services").add("clickerp_login_setup", loginSetupService);
