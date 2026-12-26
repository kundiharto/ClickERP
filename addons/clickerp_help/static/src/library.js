import { browser } from "@web/core/browser/browser";
import { user } from "@web/core/user";

export const LEVELS = {
    L1: "Rutin harian",
    L2: "Variasi",
    L3: "Kasus khusus",
    L4: "Kendali dan strategi",
};
/** Turunan dari status tutorial dan status fitur; dihitung saat indeks dibuat. */
export const AVAILABILITY = {
    ready: { label: "Siap Dibaca", tone: "mint" },
    planned: { label: "Direncanakan", tone: "blue" },
    gap_waiting_feature: { label: "Menunggu Fitur", tone: "amber" },
    deprecated: { label: "Tidak Berlaku", tone: "neutral" },
};
export const SOLUTIONS = {
    ux_smart_default: "Isian otomatis",
    guardrail_validation: "Pagar otomatis",
    rule_automation: "Aturan otomatis",
    insight_playbook_l1_l4: "Playbook Insights",
    ai_byok_assist: "AI opsional",
    new_feature: "Fitur baru",
};
export const PERMISSION_MODES = {
    always_on_default: "Selalu aktif",
    L1_deeplink: "L1: tautan ke layarnya",
    L2_one_click_confirm: "L2: satu klik dengan konfirmasi",
    L3_batch_approve: "L3: disetujui sekaligus",
    L4_auto_with_dry_run: "L4: otomatis setelah uji coba",
    ai_draft_human_confirm: "Draf AI, dikonfirmasi orang",
};
export const FRICTION_STATUS = {
    open: "Terbuka",
    planned_in_roadmap: "Masuk roadmap",
    in_progress: "Dikerjakan",
    done_simplified: "Sudah disederhanakan",
    wont_fix: "Tidak dikerjakan",
};
export const FREQUENCY = { daily: "Harian", weekly: "Mingguan", monthly: "Bulanan", rare: "Jarang" };

export class HelpError extends Error {
    constructor(status, message) {
        super(message);
        this.status = status;
    }
}

async function request(path, options) {
    let response, data;
    try {
        response = await browser.fetch(`/clickerp_help/${path}`, options);
        data = await response.json();
    } catch {
        // halaman masuk (sesi habis) bukan JSON
        throw new HelpError(0, "Panduan belum bisa dimuat. Periksa koneksi atau masuk kembali, lalu coba lagi.");
    }
    if (!response.ok) {
        throw new HelpError(response.status, data.message || "Panduan belum bisa dimuat. Coba lagi.");
    }
    return data;
}

export function get(path, params = {}) {
    const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value));
    return request(`${path}${query.size ? `?${query}` : ""}`, { method: "GET" });
}

export function post(path, params) {
    const body = new FormData();
    for (const [key, value] of Object.entries({ ...params, csrf_token: odoo.csrf_token })) {
        body.append(key, value);
    }
    return request(path, { method: "POST", body });
}

export function normalize(text) {
    return (text || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().match(/[a-z0-9]+/g) || [];
}

/** Semua kata harus ketemu, di awal kata mana pun. Hasilnya diurutkan: kecocokan pada judul dan kode lebih dulu. */
export function search(items, filters) {
    const words = normalize(filters.query);
    const scored = [];
    for (const item of items) {
        if (
            (filters.role && item.primary_role !== filters.role && !item.related_roles.includes(filters.role)) ||
            (filters.level && item.level !== filters.level) ||
            (filters.module && !item.modules.includes(filters.module)) ||
            (filters.availability && item.availability !== filters.availability)
        ) {
            continue;
        }
        const text = item.searchable_text.split(" ");
        const title = normalize(`${item.id} ${item.title}`);
        if (words.every((word) => text.some((t) => t.startsWith(word)))) {
            const score = words.filter((word) => title.some((t) => t.startsWith(word))).length;
            scored.push({ item, score });
        }
    }
    return scored.sort((a, b) => b.score - a.score).map((s) => s.item);
}

/** Kasus untuk satu layar. Haknya selalu dihitung server dari pengguna yang masuk, bukan dari argumen. */
export function getTutorialsForRoute({ route = "", actionId = 0, model = "" } = {}) {
    return get("route", { route, action_id: actionId, model });
}

export function getOnboardingChecklist(role = "") {
    return get("onboarding", { role });
}

export function formatDate(iso) {
    return new Date(iso).toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric", timeZone: user.tz || undefined });
}
