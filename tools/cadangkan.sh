#!/bin/sh
# Pencadangan ClickERP. Berjalan di layanan "cadangan" (docker-compose.yml) dengan image PostgreSQL yang sama dengan databasenya.
#
#   layani                       menunggu permintaan dari aplikasi (Pengaturan ▸ Pencadangan), selamanya
#   sekali                       cadangkan sekarang tanpa aplikasi
#   uji                          pulihkan cadangan terbaru ke database percobaan, cocokkan isinya, lalu hapus percobaannya
#   daftar                       cadangan yang ada
#   pilih H M B                  dari nama di masukan standar, tulis yang disimpan: H harian, M mingguan, B bulanan
#   berkas SUMBER RAK DAFTAR     salin lampiran yang belum ada di rak
#   rapikan TEMPAT H M B         hapus cadangan lama dan lampiran yang tidak dipakai cadangan mana pun
#   tersambung FOLDER            apakah tempat kedua benar-benar terpasang
#   buka SUMBER TUJUAN [NAMA]    buka salinan bersandi ke folder kosong; kunci pembukanya dari masukan standar
#
# Isi tempat cadangan: harian/<nama>.dump (database), harian/<nama>.daftar.gz (lampiran yang dipakainya), harian/<nama>.info,
# log-perubahan.jsonl (salinan Log Perubahan), dan berkas/ (semua lampiran, sekali saja: namanya adalah sidik isinya, jadi isi yang sama tidak pernah disimpan dua kali).
# Hanya berkas dengan pola nama di atas yang pernah dihapus. Cadangan buatan sendiri di folder yang sama tidak disentuh.
set -u
umask 077
export LC_ALL=C

DB=${BACKUP_DB:-clickerp}
FILES=${BACKUP_FILES:-/data/filestore/$DB}
LOG=${BACKUP_LOG:-/data/change_log/$DB/log.jsonl}
SHELF=${BACKUP_SHELF:-/cadangan}
SECOND=${BACKUP_SECOND:-}
SEAL=${BACKUP_SEAL_KEY:-}      # kunci untuk mengunci saja (age1...), boleh lebih dari satu dipisah spasi; pembukanya tidak pernah ada di server
TRIAL=${DB}_uji_pulih
NAME='^clickerp-[0-9]\{8\}-[0-9]\{4\}$'
MARK=.clickerp-cadangan
COUNTED='res_partner sale_order account_move account_move_line stock_quant ir_attachment'
TMP= OPENER=

catat() { echo "$(date '+%F %T') $*" >&2; }
bersihkan() { [ -z "$TMP" ] || rm -rf "$TMP"; [ -z "$OPENER" ] || rm -rf "$OPENER"; }
trap bersihkan EXIT
trap 'exit 1' INT TERM
sidik() { if command -v sha1sum >/dev/null; then sha1sum "$@"; else shasum "$@"; fi; }
q() { psql -X -q -At -v ON_ERROR_STOP=1 -d "$DB" "$@"; }
bebas() { df -Pk "$1" | awk 'NR == 2 { printf "%.0f", $4 * 1024 }'; }
besar() { wc -c < "$1" | tr -d ' '; }
mb() { awk -v n="$1" 'BEGIN { printf "%d MB", n / 1048576 }'; }

# ---------------------------------------------------------------- memilih yang disimpan
pilih() {
    grep "$NAME" | sort -r | awk -v H="$1" -v M="$2" -v B="$3" '
        function hari(y, m, d,   a) { a = int((14 - m) / 12); y += 4800 - a; m += 12 * a - 3
            return d + int((153 * m + 2) / 5) + 365 * y + int(y / 4) - int(y / 100) + int(y / 400) - 32045 }
        { t = substr($0, 10, 8); n = hari(substr(t, 1, 4) + 0, substr(t, 5, 2) + 0, substr(t, 7, 2) + 0); w = int(n / 7); b = substr(t, 1, 6)
          if (NR == 1) baru = n
          simpan = baru - n <= 1      # semua yang dua hari terakhir, termasuk yang dibuat sendiri sebelum pekerjaan besar
          if (!(t in h)) { h[t]; if (nh++ < H) simpan = 1 }
          if (!(w in mg)) { mg[w]; if (nm++ < M) simpan = 1 }
          if (!(b in bl)) { bl[b]; if (nb++ < B) simpan = 1 }
          if (simpan) print }'
}

# Hanya cadangan yang lengkap. Berkas .info ditulis paling akhir.
nama_cadangan() { ls "$1/harian" 2>/dev/null | sed -n 's/\.info$//p' | grep "$NAME" | sort -r; }

# ---------------------------------------------------------------- lampiran
isi_folder() { (cd "$1" && find . -type f | sed 's|^\./||' | grep '^[0-9a-f][0-9a-f]/[0-9a-f]\{40\}$' | sort); }

# Tulis "<disalin> <rusak>". Lampiran yang isinya tidak cocok dengan namanya tidak masuk rak.
berkas() {
    from=$1 to=$2 list=$3
    [ -d "$from" ] || { catat "folder lampiran tidak ada: $from"; return 1; }
    mkdir -p "$to" || return 1
    isi_folder "$from" > "$list" || true
    isi_folder "$to" > "$list.rak" || true
    comm -23 "$list" "$list.rak" > "$list.baru"
    copied=0 damaged=0 stage="$to/.sementara"
    while read -r f; do
        cp -p "$from/$f" "$stage" 2>/dev/null || { [ -e "$from/$f" ] && { rm -f "$stage" "$list.rak" "$list.baru"; catat "gagal menyalin $f"; return 1; }; continue; }
        if [ "$(sidik "$stage" | cut -d' ' -f1)" = "${f#*/}" ]; then
            mkdir -p "$to/${f%/*}" && mv "$stage" "$to/$f" || return 1
            copied=$((copied + 1))
        else
            rm -f "$stage"; damaged=$((damaged + 1)); catat "lampiran rusak di sumbernya: $f"
        fi
    done < "$list.baru"
    rm -f "$list.rak" "$list.baru"
    echo "$copied $damaged"
}

# ---------------------------------------------------------------- merapikan
rapikan() {
    place=$1; shift
    work=$(mktemp -d) || return 1
    nama_cadangan "$place" > "$work/ada"
    [ -s "$work/ada" ] || { rm -rf "$work"; return 0; }
    pilih "$@" < "$work/ada" | sort > "$work/simpan"
    # Daftar lampiran dibaca sebelum ada yang dihapus: bila satu saja tidak terbaca, tidak ada yang tahu mana yang masih dibutuhkan.
    : > "$work/perlu"
    while read -r n; do
        gzip -dc "$place/harian/$n.daftar.gz" >> "$work/perlu" 2>/dev/null || { catat "daftar lampiran $n tidak terbaca, tidak ada yang dihapus"; rm -rf "$work"; return 1; }
    done < "$work/simpan"
    sort "$work/ada" | comm -23 - "$work/simpan" | while read -r n; do
        rm -f "$place/harian/$n.info" "$place/harian/$n.dump" "$place/harian/$n.daftar.gz"
        catat "cadangan lama dihapus: $n"
    done
    if [ -d "$place/berkas" ]; then
        isi_folder "$place/berkas" > "$work/rak" || true
        sort -u "$work/perlu" | comm -23 "$work/rak" - | while read -r f; do rm -f "$place/berkas/$f"; done
    fi
    rm -rf "$work"
}

tersambung() { [ -d "$1" ] && [ -e "$1/$MARK" ]; }

# ---------------------------------------------------------------- sandi tempat kedua
# Di tempat kedua semua nama sama dengan di tempat pertama, ditambah .age. Server hanya bisa mengunci, tidak bisa membuka.
kunci() { for k in $SEAL; do case $k in age1*) printf ' -r %s' "$k" ;; *) return 1 ;; esac; done; }
kunci_sah() { opts=$(kunci) && echo coba | age $opts > /dev/null 2>&1; }
isi_sandi() { (cd "$1" && find . -type f -name '*.age' | sed 's|^\./||; s|\.age$||' | grep '^[0-9a-f][0-9a-f]/[0-9a-f]\{40\}$' | sort); }

# off: belum diatur, absent: tidak tersambung, badkey: kuncinya salah atau hilang, mixed: masih ada salinan lama yang polos, sealed: bersandi, ok: polos
keadaan_kedua() {
    [ -n "$SECOND" ] || { echo off; return; }
    tersambung "$SECOND" || { echo absent; return; }
    if [ -z "$SEAL" ]; then
        # Pernah bersandi lalu kuncinya hilang dari pengaturan: berhenti, jangan diam-diam menyalin polos.
        if ls "$SECOND"/harian/*.age >/dev/null 2>&1; then echo badkey; else echo ok; fi
    elif ! kunci_sah; then echo badkey
    elif [ -n "$(ls "$SECOND"/harian/*.info "$SECOND"/harian/*.dump "$SECOND"/harian/*.gz "$SECOND"/log-perubahan*.jsonl 2>/dev/null)" ]; then echo mixed
    else echo sealed; fi
}

# Disandikan di tempat pertama dulu, lalu hasil salinannya dicocokkan.
sandikan() {
    age $(kunci) -o "$TMP/sandi" "$1" 2>/dev/null && cp "$TMP/sandi" "$2.sementara" && cmp -s "$TMP/sandi" "$2.sementara" && mv "$2.sementara" "$2" && return 0
    rm -f "$TMP/sandi" "$2.sementara"; return 1
}

salin_bersandi() {
    mkdir -p "$SECOND/harian" "$SECOND/berkas" || return 1
    isi_folder "$SHELF/berkas" > "$TMP/pertama"; isi_sandi "$SECOND/berkas" > "$TMP/kedua"
    comm -23 "$TMP/pertama" "$TMP/kedua" > "$TMP/kurang"
    while read -r f; do
        mkdir -p "$SECOND/berkas/${f%/*}" && sandikan "$SHELF/berkas/$f" "$SECOND/berkas/$f.age" || return 1
    done < "$TMP/kurang"
    for f in "$SHELF"/log-perubahan*.jsonl; do
        [ -f "$f" ] || continue
        case $f in */log-perubahan.lama-*) [ ! -f "$SECOND/${f##*/}.age" ] || continue ;; esac
        sandikan "$f" "$SECOND/${f##*/}.age" || return 1
    done
    for ext in dump daftar.gz info; do sandikan "$SHELF/harian/$1.$ext" "$SECOND/harian/$1.$ext.age" || return 1; done
    rm -f "$TMP/sandi"
}

# Setelah salinan barunya aman. Lampirannya dibiarkan: daftar yang bersandi tidak bisa dibaca di sini, jadi tidak diketahui mana yang masih dibutuhkan.
rapikan_kedua() {
    ext=$1; shift
    ls "$SECOND/harian" | sed -n "s/\\.info$ext\$//p" | grep "$NAME" | sort > "$TMP/ada2"
    pilih "$@" < "$TMP/ada2" | sort | comm -23 "$TMP/ada2" - | while read -r n; do
        for x in info dump daftar.gz; do rm -f "$SECOND/harian/$n.$x$ext"; done
        catat "cadangan lama di tempat kedua dihapus: $n"
    done
}

terbuka() { age -d -i "$OPENER/kunci" -o "$2" "$1" 2>/dev/null; }

# Hasilnya folder cadangan biasa di TUJUAN, siap untuk "uji" atau dipulihkan. Semua isinya dicocokkan dengan sidiknya.
buka() {
    from=${1:-} to=${2:-} name=${3:-}
    [ -d "$from/harian" ] && [ -n "$to" ] || { catat 'pakai: buka SUMBER TUJUAN [NAMA] < berkas-kunci'; return 2; }
    [ -z "$(ls -A "$to" 2>/dev/null)" ] || { catat "folder tujuan sudah berisi: $to"; return 1; }
    [ -n "$name" ] || name=$(ls "$from/harian" | sed -n 's/\.info\.age$//p' | grep "$NAME" | sort -r | head -n 1)
    [ -n "$name" ] && [ -f "$from/harian/$name.info.age" ] || { catat 'tidak ada cadangan bersandi di sana'; return 1; }
    # Di memori bila bisa, supaya kunci pembukanya tidak pernah menyentuh disk.
    if [ -w /dev/shm ]; then OPENER=$(mktemp -d /dev/shm/kunci.XXXXXX); else OPENER=$(mktemp -d); fi || return 1
    cat > "$OPENER/kunci"
    terbuka "$from/harian/$name.info.age" "$OPENER/info" || { catat 'berkas itu bukan kunci untuk cadangan ini, atau cadangannya rusak'; return 1; }
    mkdir -p "$to/harian" "$to/berkas" || return 1
    for ext in dump daftar.gz; do terbuka "$from/harian/$name.$ext.age" "$to/harian/$name.$ext" || { catat "rusak atau tidak ada: $name.$ext"; return 1; }; done
    [ "sha256=$(sha256sum "$to/harian/$name.dump" | cut -d' ' -f1)" = "$(grep '^sha256=' "$OPENER/info")" ] || { catat "rusak: isi $name.dump tidak cocok dengan sidiknya"; return 1; }
    gzip -dc "$to/harian/$name.daftar.gz" > "$OPENER/daftar" || { catat 'rusak: daftar lampiran'; return 1; }
    wrong=0
    while read -r f; do
        mkdir -p "$to/berkas/${f%/*}"
        if terbuka "$from/berkas/$f.age" "$to/berkas/$f" && [ "$(sidik "$to/berkas/$f" | cut -d' ' -f1)" = "${f#*/}" ]; then continue; fi
        rm -f "$to/berkas/$f"; wrong=$((wrong + 1)); catat "lampiran rusak atau tidak ada: $f"
    done < "$OPENER/daftar"
    [ ! -f "$from/log-perubahan.jsonl.age" ] || terbuka "$from/log-perubahan.jsonl.age" "$to/log-perubahan.jsonl" || catat 'Log Perubahan tidak terbuka'
    cp "$OPENER/info" "$to/harian/$name.info" || return 1
    [ "$wrong" -eq 0 ] || { catat "$name dibuka, tetapi $wrong lampiran rusak atau tidak ada"; return 1; }
    catat "$name dibuka ke $to, $(wc -l < "$OPENER/daftar" | tr -d ' ') lampiran"
}

# ---------------------------------------------------------------- mencadangkan
hitung() {
    for t in $COUNTED; do
        [ -n "$(psql -X -q -At -d "$1" -c "select to_regclass('public.$t')" 2>/dev/null)" ] || continue
        echo "$t $(psql -X -q -At -d "$1" -c "select count(*) from $t")" || return 1
    done
}

# Hasilnya di variabel R_*, dan sebab gagalnya di ERR.
# Log Perubahan hanya bertambah. Bila awalnya berbeda dari salinan yang lama, yang lama disimpan sebagai bukti, tidak ditimpa.
salin_log() {
    dst="$1/log-perubahan.jsonl"
    [ -f "$LOG" ] || { [ ! -f "$dst" ] || catat 'Log Perubahan tidak ada lagi di tempatnya; salinan lamanya tetap disimpan'; return 0; }
    if [ -f "$dst" ] && ! head -c "$(besar "$dst")" "$LOG" | cmp -s - "$dst"; then
        mv "$dst" "$1/log-perubahan.lama-$(date '+%Y%m%d%H%M%S').jsonl" || { catat 'Salinan lama Log Perubahan gagal diamankan, jadi tidak ditimpa'; return 0; }
        catat 'Log Perubahan berbeda dari salinan sebelumnya; salinan lamanya disimpan'
    fi
    cp "$LOG" "$dst.baru" && mv "$dst.baru" "$dst" || catat 'Log Perubahan gagal disalin'
}

cadangkan() {
    ERR= R_NAME="clickerp-$(q -c "select to_char(now() at time zone '${BACKUP_TZ:-Asia/Jakarta}', 'YYYYMMDD-HH24MI')")" || { ERR='Database tidak bisa dihubungi.'; return 1; }
    TMP="$SHELF/.kerja"; rm -rf "$TMP"; mkdir -p "$TMP" "$SHELF/harian" "$SHELF/berkas" 2>/dev/null || { ERR='Folder cadangan tidak bisa ditulisi.'; return 1; }
    size=$(q -c "select pg_database_size(current_database())"); R_FREE=$(bebas "$SHELF")
    # Hasil mampatnya jauh lebih kecil dari databasenya; separuhnya sudah memberi ruang untuk kejutan.
    need=$((size / 2 + 268435456))
    [ "$R_FREE" -gt "$need" ] || { ERR="Ruang disk tinggal $(mb "$R_FREE"), sedangkan pencadangan membutuhkan sekitar $(mb "$need")."; return 1; }
    hitung "$DB" > "$TMP/sebelum" || { ERR='Isi database tidak bisa dihitung.'; return 1; }
    pg_dump -Fc -d "$DB" -f "$TMP/db.dump" 2> "$TMP/galat" || { ERR="Database gagal dicadangkan: $(tail -n 1 "$TMP/galat" | cut -c1-200)"; return 1; }
    hitung "$DB" > "$TMP/sesudah" || { ERR='Isi database tidak bisa dihitung.'; return 1; }
    # Dibaca utuh dari awal sampai akhir, bukan hanya daftar isinya.
    pg_restore -f /dev/null "$TMP/db.dump" 2> "$TMP/galat" || { ERR='Hasil cadangan database tidak terbaca utuh.'; return 1; }
    R_TABLES=$(pg_restore -l "$TMP/db.dump" | grep -c ' TABLE DATA ')
    live=$(q -c "select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace where c.relkind = 'r' and n.nspname = 'public'")
    [ "$R_TABLES" -ge "$live" ] || { ERR="Cadangan hanya memuat $R_TABLES dari $live tabel."; return 1; }
    result=$(berkas "$FILES" "$SHELF/berkas" "$TMP/daftar") || { ERR='Lampiran gagal disalin.'; return 1; }
    R_NEW=${result% *} R_DAMAGED=${result#* } R_FILES=$(wc -l < "$TMP/daftar" | tr -d ' ')
    q -c "select distinct store_fname from ir_attachment where store_fname is not null" 2>/dev/null | sort > "$TMP/dipakai"
    R_MISSING=$(comm -23 "$TMP/dipakai" "$TMP/daftar" | wc -l | tr -d ' ')
    R_BYTES=$(besar "$TMP/db.dump")
    {
        echo "tabel=$R_TABLES"; echo "lampiran=$R_FILES"; echo "sha256=$(sha256sum "$TMP/db.dump" | cut -d' ' -f1)"
        paste -d' ' "$TMP/sebelum" "$TMP/sesudah" | awk '{ print "isi=" $1, $2, $4 }'
    } > "$TMP/info"
    gzip -c "$TMP/daftar" > "$TMP/daftar.gz" || { ERR='Daftar lampiran gagal ditulis.'; return 1; }
    mv "$TMP/db.dump" "$SHELF/harian/$R_NAME.dump" && mv "$TMP/daftar.gz" "$SHELF/harian/$R_NAME.daftar.gz" && mv "$TMP/info" "$SHELF/harian/$R_NAME.info" || { ERR='Hasil cadangan gagal disimpan.'; return 1; }
    salin_log "$SHELF"
    salin_kedua "$R_NAME" "$@"
    rapikan "$SHELF" "$@" || ERR='Cadangannya tersimpan, tetapi yang lama belum bisa dirapikan.'
    R_FREE=$(bebas "$SHELF"); rm -rf "$TMP"
    catat "selesai: $R_NAME, $(mb "$R_BYTES"), $R_TABLES tabel, $R_FILES lampiran ($R_NEW baru), tempat kedua: $R_SECOND"
}

# Tempat kedua yang bermasalah tidak membatalkan cadangan yang pertama, tetapi dilaporkan.
salin_kedua() {
    copy=$1; shift
    state=$(keadaan_kedua); R_SECOND=$state
    case $state in off|absent) return 0 ;; badkey) catat 'tempat kedua tidak disalin: kunci sandinya salah atau hilang dari .env'; return 0 ;; esac
    R_SECOND=failed
    if [ -n "$SEAL" ]; then
        salin_bersandi "$copy" || return 0
        rapikan_kedua .age "$@"
        R_SECOND=$state
        [ -z "$(find "$SECOND/berkas" -type f ! -name '*.age' | head -n 1)" ] || R_SECOND=mixed
        return 0
    fi
    mkdir -p "$SECOND/harian" || return 0
    for ext in dump daftar.gz; do cp "$SHELF/harian/$copy.$ext" "$SECOND/harian/.$copy.$ext" && mv "$SECOND/harian/.$copy.$ext" "$SECOND/harian/$copy.$ext" || return 0; done
    [ "sha256=$(sha256sum "$SECOND/harian/$copy.dump" | cut -d' ' -f1)" = "$(grep '^sha256=' "$SHELF/harian/$copy.info")" ] || return 0
    berkas "$SHELF/berkas" "$SECOND/berkas" "$TMP/kedua" > /dev/null || return 0
    [ ! -f "$SHELF/log-perubahan.jsonl" ] || salin_log "$SECOND"
    cp "$SHELF/harian/$copy.info" "$SECOND/harian/$copy.info" || return 0
    R_SECOND=ok
    rapikan_kedua '' "$@"
}

# ---------------------------------------------------------------- uji pemulihan
buang_percobaan() { psql -X -q -d postgres -c "drop database if exists \"$TRIAL\"" >/dev/null 2>&1; }

uji() {
    ERR= R_NAME=$(nama_cadangan "$SHELF" | head -n 1)
    [ -n "$R_NAME" ] || { ERR='Belum ada cadangan yang bisa diuji.'; return 1; }
    size=$(q -c "select pg_database_size(current_database())") || { ERR='Database tidak bisa dihubungi.'; return 1; }
    # Databasenya berada di penyimpanan yang sama dengan lampiran aplikasi.
    free=$(bebas "$FILES"); [ "$free" -gt $((size * 2)) ] || { ERR="Ruang disk server tinggal $(mb "$free"), kurang untuk database percobaan $(mb $((size * 2)))."; return 1; }
    TMP="$SHELF/.kerja"; rm -rf "$TMP"; mkdir -p "$TMP"
    dump="$SHELF/harian/$R_NAME.dump" info="$SHELF/harian/$R_NAME.info"
    [ "sha256=$(sha256sum "$dump" | cut -d' ' -f1)" = "$(grep '^sha256=' "$info")" ] || { ERR="Berkas $R_NAME sudah berubah sejak dibuat."; return 1; }
    buang_percobaan
    psql -X -q -d postgres -c "create database \"$TRIAL\" template template0" 2> "$TMP/galat" || { ERR="Database percobaan gagal dibuat: $(tail -n 1 "$TMP/galat" | cut -c1-200)"; return 1; }
    pg_restore --no-owner --exit-on-error -d "$TRIAL" "$dump" 2> "$TMP/galat" || { ERR="Cadangan gagal dipulihkan: $(tail -n 1 "$TMP/galat" | cut -c1-200)"; buang_percobaan; return 1; }
    hitung "$TRIAL" > "$TMP/pulih"
    # Isinya harus di antara hitungan sebelum dan sesudah pencadangan, karena orang bisa bekerja selama itu.
    sed -n 's/^isi=//p' "$info" > "$TMP/asal"
    wrong=$(awk 'NR == FNR { ada[$1] = $2 + 0; next } { a = $2 + 0; b = $3 + 0; if (a > b) { t = a; a = b; b = t } if (!($1 in ada) || ada[$1] < a || ada[$1] > b) print $1 }' "$TMP/pulih" "$TMP/asal")
    [ -z "$wrong" ] || { ERR="Jumlah isinya berbeda setelah dipulihkan: $(echo $wrong)."; buang_percobaan; return 1; }
    psql -X -q -At -d "$TRIAL" -c "select distinct store_fname from ir_attachment where store_fname is not null" 2>/dev/null | sort > "$TMP/dipakai"
    isi_folder "$SHELF/berkas" > "$TMP/rak"; gzip -dc "$SHELF/harian/$R_NAME.daftar.gz" | sort > "$TMP/daftar"
    # Yang memang sudah hilang di aplikasi dilaporkan saat mencadangkan. Di sini hanya yang hilang dari cadangannya.
    lost=$(comm -12 "$TMP/dipakai" "$TMP/daftar" | comm -23 - "$TMP/rak" | wc -l | tr -d ' ')
    R_TABLES=$(psql -X -q -At -d "$TRIAL" -c "select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace where c.relkind = 'r' and n.nspname = 'public'")
    R_FILES=$(wc -l < "$TMP/dipakai" | tr -d ' ')
    buang_percobaan; rm -rf "$TMP"
    [ "$lost" -eq 0 ] || { ERR="$lost lampiran tidak ada di cadangan."; return 1; }
    catat "uji pemulihan berhasil: $R_NAME, $R_TABLES tabel, $R_FILES lampiran"
}

# ---------------------------------------------------------------- bekerja untuk aplikasi
lapor() {
    q -v id="$1" -v state="$2" -v error="$ERR" -v name="${R_NAME:-}" -v bytes="${R_BYTES:-0}" -v tables="${R_TABLES:-0}" -v files="${R_FILES:-0}" -v new="${R_NEW:-0}" \
      -v damaged="${R_DAMAGED:-0}" -v missing="${R_MISSING:-0}" -v free="${R_FREE:-0}" -v second="${R_SECOND:-off}" > /dev/null <<'SQL'
update clickerp_backup_run set state = :'state', finished = now() at time zone 'UTC', write_date = now() at time zone 'UTC', error = nullif(:'error', ''), name = nullif(:'name', ''),
       db_bytes = :bytes, table_count = :tables, file_count = :files, new_file_count = :new, damaged_count = :damaged, missing_count = :missing, free_bytes = :free, second_place = :'second'
 where id = :id;
SQL
}

kerjakan() {
    R_NAME= R_BYTES=0 R_TABLES=0 R_FILES=0 R_NEW=0 R_DAMAGED=0 R_MISSING=0 R_FREE=0 R_SECOND=off ERR=
    if [ "$2" = restore_test ]; then uji; else cadangkan "$3" "$4" "$5"; fi
    code=$?
    bersihkan; TMP=
    if [ $code -eq 0 ]; then lapor "$1" done; else catat "GAGAL: $ERR"; lapor "$1" failed; fi
}

layani() {
    catat "menunggu permintaan dari aplikasi (database $DB)"
    # Pekerjaan yang terputus karena layanan ini mati tidak akan pernah selesai sendiri.
    q -c "update clickerp_backup_run set state = 'failed', finished = now() at time zone 'UTC', error = 'Layanan pencadangan berhenti di tengah jalan.' where state = 'running'" >/dev/null 2>&1
    buang_percobaan
    while :; do
        if q -c "update clickerp_backup_policy set service_seen = now() at time zone 'UTC', second_place = '$(keadaan_kedua)'" >/dev/null 2>&1; then
            job=$(q -F ' ' -c "update clickerp_backup_run set state = 'running', started = now() at time zone 'UTC'
                               where id = (select min(id) from clickerp_backup_run where state = 'requested') returning id, kind, keep_daily, keep_weekly, keep_monthly" 2>/dev/null)
            [ -z "$job" ] || kerjakan $job
        fi
        sleep "${BACKUP_POLL:-20}" & wait $!
    done
}

perintah=${1:-layani}; [ $# -eq 0 ] || shift
case $perintah in
    layani) layani ;;
    sekali) R_SECOND=off; cadangkan "${BACKUP_DAILY:-7}" "${BACKUP_WEEKLY:-4}" "${BACKUP_MONTHLY:-6}" && [ -z "$ERR" ] || { catat "GAGAL: $ERR"; exit 1; } ;;
    uji) uji || { catat "GAGAL: $ERR"; exit 1; } ;;
    daftar) nama_cadangan "$SHELF" ;;
    buka) buka "$@" || exit 1 ;;
    pilih|berkas|rapikan|tersambung) "$perintah" "$@" ;;
    *) echo "Perintah tidak dikenal: $perintah" >&2; exit 2 ;;
esac
