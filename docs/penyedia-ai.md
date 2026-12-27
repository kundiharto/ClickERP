# Penyedia AI (BYOK, multi-penyedia)

ClickERP tidak terkunci ke satu penyedia. Pilih di **AI ▸ Pengaturan ▸ Penyedia AI**; seluruh fitur AI (asisten, Studio, Insight, digitalisasi faktur, spreadsheet, pemasaran, agen) memakai penyedia yang sama lewat satu lapisan.

## Penyedia bawaan
| Penyedia | Protokol | Gambar | PDF langsung | Variabel lingkungan |
|---|---|---|---|---|
| Anthropic (Claude) | Anthropic | ✔ | ✔ | `ANTHROPIC_API_KEY` |
| OpenAI (GPT) | OpenAI | ✔ | ✔ | `OPENAI_API_KEY` |
| Google Gemini | OpenAI-kompatibel | ✔ | – | `GEMINI_API_KEY` / `GOOGLE_API_KEY` |
| Mistral AI | OpenAI | ✔ | – | `MISTRAL_API_KEY` |
| Groq | OpenAI | – | – | `GROQ_API_KEY` |
| DeepSeek | OpenAI | ✔ model `deepseek-flash` | – | `DEEPSEEK_API_KEY` |
| xAI (Grok) | OpenAI | ✔ | – | `XAI_API_KEY` |
| OpenRouter (ratusan model) | OpenAI | ✔ | – | `OPENROUTER_API_KEY` |
| Together AI · Fireworks AI · Cerebras | OpenAI | – | – | `TOGETHER_API_KEY` · `FIREWORKS_API_KEY` · `CEREBRAS_API_KEY` |
| Alibaba Qwen (DashScope) · Moonshot (Kimi) | OpenAI | – | – | `DASHSCOPE_API_KEY` · `MOONSHOT_API_KEY` |
| Azure OpenAI | OpenAI (+ `api-key`, `api-version`) | ✔ | – | `AZURE_OPENAI_API_KEY` |
| Ollama · LM Studio (lokal, tanpa kunci) | OpenAI | – | – | – |
| Kompatibel OpenAI (URL kustom) | OpenAI | – | – | `CLICKERP_AI_CUSTOM_API_KEY` |

Kolom Gambar/PDF menyatakan dukungan yang **diaktifkan ClickERP** (mis. digitalisasi faktur butuh gambar/PDF); model tertentu di penyedia lain mungkin mendukungnya, tetapi belum diaktifkan di katalog.

## Cara kerja
- Format pesan internal = format Anthropic; adaptor `OpenAICompatProvider` menerjemahkan pesan, alat (tool calling), gambar/PDF, dan jawaban ke Chat Completions. Karena itu modul lain tidak berubah.
- Kunci disimpan **per penyedia** (`clickerp_ai.api_key.<kode>`); berpindah penyedia tidak menimpa kunci lain. Variabel lingkungan server diprioritaskan atas kunci tersimpan. Pengaturan lama (`clickerp_ai.api_key`/`clickerp_ai.model`) tetap terbaca untuk Anthropic.
- URL dasar dan model dapat diubah (proxy, Azure, server sendiri). Dari Docker, komputer Anda adalah `host.docker.internal` (bukan `localhost`).
- Semua tetap melewati penyamaran data pribadi, batas pemakaian per jam, dan log audit (log mencatat penyedia dan model, tanpa kunci maupun isi percakapan). Tombol **Uji Koneksi** menguji nilai yang tampil di form sebelum disimpan.

## Memeriksa perubahan lewat AI
**AI ▸ Log Audit**, saringan **Perubahan data**. Klik satu baris untuk melihat apa yang dilakukan, nilai barunya, dan tombol **Buka Dokumen**.

- Setiap orang membaca log miliknya; Administrator membaca semua log.
- Administrator tidak bisa menyetujui atau menolak usulan orang lain, dan isi percakapannya tetap pribadi.
- Rincian yang memuat data di luar hak baca Anda tidak ditampilkan. Yang disebut hanya jenis datanya dan siapa yang bisa ditanya.
- Bila pemiliknya menghapus percakapannya, rincian usulannya ikut hilang. Baris log dan hasilnya tetap ada.

## Catatan jujur
- Katalog (URL dasar dan nama model bawaan) berasal dari dokumentasi publik penyedia dan **belum diuji dengan kunci sungguhan** — hanya diuji dengan tiruan HTTP. Nama model berubah cepat; bila ada penolakan HTTP 404/400, ganti nama model di Pengaturan.
- Kemampuan pemanggilan alat bervariasi antarmodel; model kecil/lokal bisa gagal memakai alat dengan benar. Agen berantai dan Studio paling andal dengan model kelas atas.
- PDF langsung dan gambar hanya tersedia pada penyedia bertanda ✔; penyedia lain memberi pesan galat yang jelas.
