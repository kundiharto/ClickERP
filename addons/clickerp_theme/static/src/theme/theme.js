import { browser } from "@web/core/browser/browser";
import { cookie } from "@web/core/browser/cookie";
import { registry } from "@web/core/registry";

/** Tema dipilih per peramban lewat cookie `color_scheme`; server memilih bundel gaya saat halaman dimuat. */
export function isDark() {
    return cookie.get("color_scheme") === "dark";
}

export function setTheme(scheme) {
    cookie.set("color_scheme", scheme === "dark" ? "dark" : "light");
    browser.location.reload();
}

function themeItem() {
    const dark = isDark();
    return {
        type: "switch",
        id: "clickerp_theme",
        description: "Tema gelap",
        isChecked: dark,
        callback: () => setTheme(dark ? "light" : "dark"),
        sequence: 45,
    };
}

registry.category("user_menuitems").add("clickerp_theme", themeItem);

/** Halaman langganan bawaan tidak berlaku di ClickERP dan selalu gagal dibuka, karena daftar database memang ditutup. */
registry.category("services").add("clickerp_user_menu", {
    start() {
        const items = registry.category("user_menuitems");
        if (items.contains("mysubscription_user_menu")) {
            items.remove("mysubscription_user_menu");
        }
    },
});
