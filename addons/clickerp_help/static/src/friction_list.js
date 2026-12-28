/** Menyaring, mengurutkan, dan membagi halaman daftar peluang. Tanpa impor, supaya bisa diuji sendiri. */
export const PAGE_SIZE = 25;
export const NO_FILTER = { status: "open", query: "", priority: "", module: "", effort: "", solution: "", sort: "priority" };
export const STATUS_TABS = [["open", "Belum selesai"], ["done", "Selesai"], ["all", "Semua"]];
export const EFFORTS = { S: "Kecil", M: "Sedang", L: "Besar" };
export const SORTS = { priority: "Prioritas tertinggi", saved: "Paling banyak langkah dihemat", frequency: "Paling sering dikerjakan", effort: "Ukuran terkecil", code: "Kode" };

const FINISHED = new Set(["done_simplified", "wont_fix"]);
const OFTEN = ["daily", "weekly", "monthly", "rare"];
const SIZES = Object.keys(EFFORTS);

export const isFinished = (item) => FINISHED.has(item.status);
const saved = (item) => item.current_steps_count - item.target_steps_count;
const byPriority = (a, b) => a.priority.localeCompare(b.priority) || a.id.localeCompare(b.id);
const ORDER = {
    priority: () => 0,
    saved: (a, b) => saved(b) - saved(a),
    frequency: (a, b) => OFTEN.indexOf(a.frequency) - OFTEN.indexOf(b.frequency),
    effort: (a, b) => SIZES.indexOf(a.effort) - SIZES.indexOf(b.effort),
    code: (a, b) => a.id.localeCompare(b.id),
};

/** Semua saringan selain status. Kata pencarian boleh berupa kode, judul, dampak, atau nama aplikasinya. */
function matches(item, filter, modules) {
    const text = [item.id, item.title, item.business_impact, item.module_key, modules[item.module_key]].join(" ").toLowerCase();
    return filter.query.toLowerCase().split(/\s+/).every((word) => text.includes(word))
        && (!filter.priority || item.priority === filter.priority) && (!filter.module || item.module_key === filter.module)
        && (!filter.effort || item.effort === filter.effort) && (!filter.solution || item.proposed_solution_type === filter.solution);
}

export function pickFriction(items, filter, modules = {}) {
    return items
        .filter((item) => (filter.status === "all" || isFinished(item) === (filter.status === "done")) && matches(item, filter, modules))
        .sort((a, b) => (ORDER[filter.sort] || ORDER.priority)(a, b) || byPriority(a, b));
}

/** Jumlah di tiap tombol status menurut saringan lainnya, jadi terlihat berapa isinya sebelum diklik. */
export function countByStatus(items, filter, modules = {}) {
    const found = items.filter((item) => matches(item, filter, modules));
    const done = found.filter(isFinished).length;
    return { open: found.length - done, done, all: found.length };
}

/** Halaman di luar jangkauan kembali ke halaman terakhir, misalnya setelah saringannya diganti. */
export function pageOf(items, wanted) {
    const pages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
    const page = Math.min(Math.max(1, wanted), pages);
    const start = (page - 1) * PAGE_SIZE;
    return { rows: items.slice(start, start + PAGE_SIZE), page, pages, from: items.length ? start + 1 : 0, to: Math.min(start + PAGE_SIZE, items.length), total: items.length };
}
