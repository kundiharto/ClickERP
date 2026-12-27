/** Gerak grafik: sekali saat kartunya pertama terlihat, lalu diam. Di komputer yang tidak kuat, hasilnya langsung ditampilkan. */
import { browser } from "@web/core/browser/browser";
import { reducedMotion } from "../format";

export const DURATION = 2000;
const SLOW = "clickerp.motion.slow";
const WARMUP = 6; // gambar pertama selalu berat karena halaman masih disusun, jadi tidak ikut dinilai
const SAMPLE = 20;
const LIMIT = 60; // milidetik per gambar; di atas ini geraknya terlihat patah-patah

const ease = (x) => 1 - Math.pow(1 - x, 3);

/** Bagian gerak dari a sampai b (0..1), melambat di ujungnya. */
export function part(p, a, b) {
    return ease(Math.min(1, Math.max(0, (p - a) / (b - a))));
}

export function canMove() {
    return !document.hidden && !reducedMotion() && (navigator.hardwareConcurrency || 8) > 2 && !browser.sessionStorage.getItem(SLOW);
}

/** Jalankan `draw(p)` dari 0 ke 1. Mengembalikan fungsi untuk menghentikannya. */
export function play(draw) {
    if (!canMove()) {
        draw(1);
        return () => {};
    }
    let frame = 0;
    let count = 0;
    let started = 0;
    let measured = 0;
    const step = (now) => {
        count++;
        started ||= now;
        if (count === WARMUP) {
            measured = now;
        }
        if (count === WARMUP + SAMPLE && (now - measured) / SAMPLE > LIMIT) {
            browser.sessionStorage.setItem(SLOW, "1"); // berlaku sampai tab ditutup
            return draw(1);
        }
        const p = Math.min(1, (now - started) / DURATION);
        draw(p);
        if (p < 1) {
            frame = browser.requestAnimationFrame(step);
        }
    };
    draw(0);
    frame = browser.requestAnimationFrame(step);
    return () => browser.cancelAnimationFrame(frame);
}
