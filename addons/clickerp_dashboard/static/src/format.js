/** Format angka gaya Indonesia. Nilai ringkas untuk kartu, nilai penuh untuk tooltip. */
const FULL = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const ROUND = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 0 });
const SHORT = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });
const UNITS = [
    [1e12, "T"],
    [1e9, "M"],
    [1e6, "jt"],
    [1e3, "rb"],
];

function withSymbol(text, currency, negative) {
    const body = currency.position === "after" ? `${text} ${currency.symbol}` : `${currency.symbol} ${text}`;
    return negative ? `−${body}` : body;
}

export function short(value) {
    const abs = Math.abs(value);
    // pembulatan bisa naik ke satuan berikutnya (999.950 → 1 jt), jadi batasnya sedikit di bawah
    const unit = UNITS.find(([size]) => abs >= size * 0.99995);
    return unit ? `${SHORT.format(abs / unit[0])} ${unit[1]}` : SHORT.format(abs);
}

/** kind: money | int | qty */
export function compact(value, kind, currency) {
    if (kind === "money") {
        return withSymbol(short(value), currency, value < 0);
    }
    const text = Math.abs(value) >= 1e5 ? short(value) : FULL.format(Math.abs(value));
    return value < 0 ? `−${text}` : text;
}

export function full(value, kind, currency) {
    if (kind === "money") {
        return withSymbol((currency.decimals ? FULL : ROUND).format(Math.abs(value)), currency, value < 0);
    }
    return FULL.format(value);
}

export function percent(value) {
    const abs = Math.abs(value);
    return abs > 999 ? ">999%" : `${SHORT.format(abs)}%`;
}

export function initials(name) {
    const words = name.replace(/^(PT|CV|UD|PD|Toko|Yayasan)\.?\s+/i, "").split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w[0] || ""));
    return ((words[0]?.[0] || "") + (words[1]?.[0] || "")).toUpperCase() || "?";
}

/** Warna tetap per nama, supaya satu pelanggan tidak berganti warna saat peringkatnya berubah. */
export function tint(name) {
    const tints = ["violet", "blue", "mint", "coral", "amber"];
    let sum = 0;
    for (const ch of name) {
        sum = (sum * 31 + ch.codePointAt(0)) % 9973;
    }
    return tints[sum % tints.length];
}

export function reducedMotion() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}
