/** Hitungan letak bidang. Satuannya persen dari halaman yang terlihat: x dari tepi kiri, y dari tepi atas, sama dengan clickerp.sign.item. */

export const STEP = 0.5; // sekali tekan panah
const MIN = 1; // bidang yang lebih kecil dari ini tidak bisa dipegang lagi
/** Ukuran awal tiap jenis: [lebar, tinggi]. */
const SIZES = { signature: [25, 8], initial: [10, 6], text: [30, 4], multiline: [40, 10], checkbox: [4, 3], selection: [25, 4], date: [18, 4] };

const tidy = (value) => Math.round(value * 100) / 100;
const between = (value, low, high) => Math.min(Math.max(value, low), high);

/** Jarak piksel di layar menjadi persen halaman, berapa pun ukuran dan putaran halamannya. */
export function toPercent(pixels, total) {
    return total > 0 ? (pixels / total) * 100 : 0;
}

/** Digeser tanpa berubah ukuran, dan tidak pernah keluar dari halaman. */
export function moveBox(box, dx, dy) {
    return { ...box, x: tidy(between(box.x + dx, 0, 100 - box.w)), y: tidy(between(box.y + dy, 0, 100 - box.h)) };
}

/** Ditarik dari pojok kanan bawah; pojok kiri atasnya diam. */
export function resizeBox(box, dw, dh) {
    return { ...box, w: tidy(between(box.w + dw, MIN, 100 - box.x)), h: tidy(between(box.h + dh, MIN, 100 - box.y)) };
}

/** Bidang baru dengan titik yang diklik sebagai tengahnya. */
export function boxAt(type, x, y) {
    const [w, h] = SIZES[type] || SIZES.text;
    return moveBox({ x: x - w / 2, y: y - h / 2, w, h }, 0, 0);
}

export function sameBox(a, b) {
    return ["x", "y", "w", "h"].every((key) => a[key] === b[key]);
}

export function boxStyle(box) {
    return `left:${box.x}%;top:${box.y}%;width:${box.w}%;height:${box.h}%`;
}
