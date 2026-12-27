import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { LucideIcon } from "@clickerp_theme/icons/icon";
import { isDark, setTheme } from "@clickerp_theme/theme/theme";

/** Tombol matahari/bulan di bilah atas: satu klik berganti tema. */
export class ThemeButton extends Component {
    static template = "clickerp_theme.ThemeButton";
    static components = { LucideIcon };
    dark = isDark();

    get label() {
        return this.dark ? "Ganti ke tema terang" : "Ganti ke tema gelap";
    }
    toggle() {
        setTheme(this.dark ? "light" : "dark");
    }
}

registry.category("systray").add("clickerp_theme.button", { Component: ThemeButton }, { sequence: 7 });
