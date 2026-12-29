#!/bin/sh
# Uji tools/cadangkan.sh terhadap PostgreSQL sungguhan, di dalam satu wadah percobaan yang dibuang setelah selesai.
#   sh tools/uji_cadangan.sh
set -u
C=uji-cadangan-$$
here=$(cd "$(dirname "$0")" && pwd)
docker build -q -t clickerp-cadangan-uji -f "$here/cadangan.Dockerfile" "$here" >/dev/null || exit 1
docker run -d --rm --name $C --cpus 1 --memory 500m -e POSTGRES_HOST_AUTH_METHOD=trust -v "$here:/t:ro" clickerp-cadangan-uji >/dev/null || exit 1
trap 'docker rm -f $C >/dev/null 2>&1' EXIT
for i in $(seq 40); do docker exec $C psql -U postgres -h 127.0.0.1 -Atc 'select 1' >/dev/null 2>&1 && break; sleep 1; done
docker exec -i $C sh <<'DALAM'
export PGUSER=postgres BACKUP_FILES=/data/filestore/clickerp BACKUP_POLL=1
lulus=0 gagal=0
cek() { if eval "$2"; then lulus=$((lulus + 1)); echo "  lulus  $1"; else gagal=$((gagal + 1)); echo "  GAGAL  $1"; fi; }
sql() { psql -X -q -At -v ON_ERROR_STOP=1 -d clickerp -c "$1"; }
c() { sh /t/cadangkan.sh "$@" 2>/tmp/log; }
lampir() { n=$(printf %s "$1" | sha1sum | cut -d' ' -f1); d=$BACKUP_FILES/$(echo $n | cut -c1-2); mkdir -p $d; printf %s "$1" > $d/$n; sql "insert into ir_attachment(store_fname) values ('$(echo $n | cut -c1-2)/$n')"; }
rak() { find /cadangan/berkas -type f | wc -l | tr -d ' '; }
minta() { sql "insert into clickerp_backup_run(kind, state, keep_daily, keep_weekly, keep_monthly) values ('$1', 'requested', 7, 4, 6)"; }
tunggu() { for i in $(seq 40); do [ "$(sql "select count(*) from clickerp_backup_run where state in ('requested', 'running')")" = 0 ] && return; sleep 1; done; }
akhir() { sql "select $1 from clickerp_backup_run order by id desc limit 1"; }

createdb clickerp; mkdir -p /cadangan /kedua
sql "create table res_partner(id serial primary key, name text); insert into res_partner(name) select 'Kontak ' || g from generate_series(1, 500) g;
     create table ir_attachment(id serial primary key, store_fname text)" >/dev/null
lampir faktur; lampir bon

echo "tanpa aplikasi"
c sekali; cek "cadangan pertama berhasil" "[ $? = 0 ] && [ $(ls /cadangan/harian | wc -l) = 3 ] && [ $(rak) = 2 ]"
c uji; cek "bisa dipulihkan dan isinya sama" "[ $? = 0 ]"
cek "database percobaan dibuang" "[ -z \"$(psql -Atc "select 1 from pg_database where datname like '%uji_pulih'" postgres)\" ]"
cek "data yang dipakai tidak berubah" "[ $(sql 'select count(*) from res_partner') = 500 ]"
cek "hanya pemiliknya yang bisa membaca" "[ $(stat -c %a /cadangan/harian/*.dump) = 600 ]"

echo "keadaan rusak"
N=$(c daftar); cp /cadangan/harian/$N.info /tmp/info; cp /cadangan/harian/$N.dump /tmp/dump
f=$(find /cadangan/berkas -type f | head -1); mv $f /tmp/hilang
c uji; cek "lampiran yang hilang dari cadangan ketahuan" "[ $? != 0 ] && grep -q '1 lampiran tidak ada' /tmp/log"
mv /tmp/hilang $f
printf x >> /cadangan/harian/$N.dump
c uji; cek "berkas yang berubah ketahuan" "[ $? != 0 ] && grep -q 'sudah berubah' /tmp/log"
cp /tmp/dump /cadangan/harian/$N.dump
sed -i 's/^isi=res_partner .*/isi=res_partner 900 900/' /cadangan/harian/$N.info
c uji; cek "jumlah isi yang berbeda ketahuan" "[ $? != 0 ] && grep -q 'berbeda setelah dipulihkan: res_partner' /tmp/log"
cp /tmp/info /cadangan/harian/$N.info
BACKUP_DB=tidakada c sekali; cek "database yang mati dilaporkan" "[ $? != 0 ] && grep -q 'tidak bisa dihubungi' /tmp/log"
BACKUP_FILES=/tidak/ada c sekali; cek "folder lampiran yang salah dilaporkan" "[ $? != 0 ] && grep -q 'Lampiran gagal' /tmp/log"
cek "kegagalan tidak meninggalkan cadangan setengah jadi" "[ $(c daftar | wc -l) = 1 ] && [ ! -e /cadangan/.kerja ]"

echo "tempat kedua"
lampir ketiga; rm /cadangan/harian/*
BACKUP_SECOND=/kedua c sekali; cek "folder tanpa tanda tidak ditulisi" "[ $? = 0 ] && grep -q 'tempat kedua: absent' /tmp/log && [ -z \"$(ls -A /kedua)\" ]"
touch /kedua/.clickerp-cadangan; rm /cadangan/harian/*
BACKUP_SECOND=/kedua c sekali; cek "folder bertanda mendapat salinan lengkap" "[ $? = 0 ] && grep -q 'tempat kedua: ok' /tmp/log && [ $(find /kedua/berkas -type f | wc -l) = 3 ]"
rm -rf /cadangan/*; cp -r /kedua/harian /kedua/berkas /cadangan/
c uji; cek "tempat kedua saja cukup untuk memulihkan" "[ $? = 0 ]"

echo "log perubahan"
export BACKUP_LOG=/data/log.jsonl; printf 'satu\ndua\n' > $BACKUP_LOG
BACKUP_SECOND=/kedua c sekali; cek "log ikut disalin ke kedua tempat" "cmp -s $BACKUP_LOG /cadangan/log-perubahan.jsonl && cmp -s $BACKUP_LOG /kedua/log-perubahan.jsonl"
printf 'tiga\n' >> $BACKUP_LOG; c sekali; cek "tambahannya menyusul tanpa salinan ganda" "cmp -s $BACKUP_LOG /cadangan/log-perubahan.jsonl && [ $(ls /cadangan | grep -c log-perubahan) = 1 ]"
printf 'satu\nDIUBAH\n' > $BACKUP_LOG; c sekali; cek "log yang diubah tidak menimpa salinan lama" "grep -q tiga /cadangan/log-perubahan.lama-*.jsonl && grep -q 'berbeda dari salinan' /tmp/log"
rm $BACKUP_LOG; c sekali; cek "log yang hilang disebut dan salinannya tetap ada" "[ $? = 0 ] && grep -q 'tidak ada lagi' /tmp/log && [ -f /cadangan/log-perubahan.jsonl ]"
rm -f /cadangan/log-perubahan* /kedua/log-perubahan*

echo "tempat kedua bersandi"
age-keygen -o /tmp/kunci 2>/dev/null; age-keygen -o /tmp/kunci2 2>/dev/null; age-keygen -o /tmp/kunci-asing 2>/dev/null
P=$(age-keygen -y /tmp/kunci) P2=$(age-keygen -y /tmp/kunci2)
kosongkan() { rm -rf /cadangan/* /kedua/* /tmp/buka; }
polos() { find /kedua -type f ! -name '*.age' ! -name .clickerp-cadangan | wc -l | tr -d ' '; }
sandi() { BACKUP_SECOND=/kedua BACKUP_SEAL_KEY="$1" c sekali; }
export BACKUP_LOG=/data/log.jsonl; printf 'satu\n' > $BACKUP_LOG
kosongkan; sandi "$P"; cek "tidak ada satu berkas pun yang polos" "[ $? = 0 ] && grep -q 'tempat kedua: sealed' /tmp/log && [ $(polos) = 0 ] && [ $(find /kedua/berkas -name '*.age' | wc -l) = 3 ] && [ -f /kedua/log-perubahan.jsonl.age ]"
cek "tempat pertama tetap bisa diuji tiap bulan" "c uji"
cek "isinya tidak terbaca tanpa kunci" "! grep -rqa -e 'Kontak 1' -e faktur -e PGDMP /kedua"
t=$(find /kedua/berkas -type f | sort | xargs stat -c '%i' | tr '\n' ' '); sleep 1; sandi "$P"
cek "lampiran lama tidak disandikan ulang" "[ \"$(find /kedua/berkas -type f | sort | xargs stat -c '%i' | tr '\n' ' ')\" = \"$t\" ]"
cek "sisa sementaranya tidak tertinggal" "[ -z \"$(find /kedua /cadangan -name '.*' -type f ! -name .clickerp-cadangan)\" ] && [ ! -e /cadangan/.kerja ]"
rm -rf /cadangan/*; c buka /kedua /tmp/buka < /tmp/kunci; cek "dibuka dengan kuncinya" "[ $? = 0 ] && [ $(find /tmp/buka/berkas -type f | wc -l) = 3 ] && cmp -s $BACKUP_LOG /tmp/buka/log-perubahan.jsonl"
BACKUP_SHELF=/tmp/buka c uji; cek "yang sudah dibuka bisa dipulihkan" "[ $? = 0 ]"
cek "kunci pembuka tidak tertinggal" "! grep -rqs AGE-SECRET-KEY /cadangan /kedua /tmp/buka /dev/shm"
rm -rf /tmp/buka; c buka /kedua /tmp/buka < /tmp/kunci-asing; cek "kunci orang lain ditolak" "[ $? != 0 ] && grep -q 'bukan kunci' /tmp/log && [ -z \"$(find /tmp/buka -type f 2>/dev/null)\" ]"
mkdir -p /tmp/buka; touch /tmp/buka/milik-orang; c buka /kedua /tmp/buka < /tmp/kunci; cek "folder yang sudah berisi tidak ditimpa" "[ $? != 0 ] && [ $(find /tmp/buka -type f | wc -l) = 1 ]"
rm -rf /tmp/buka; f=$(find /kedua/berkas -type f | head -1); cp $f /tmp/asli; printf x >> $f; c buka /kedua /tmp/buka < /tmp/kunci; cek "lampiran bersandi yang rusak ketahuan" "[ $? != 0 ] && grep -q 'rusak' /tmp/log"
cp /tmp/asli $f
kosongkan; sandi "$P $P2"; c buka /kedua /tmp/buka < /tmp/kunci2; cek "pemegang kunci kedua juga bisa membuka" "[ $? = 0 ]"

kosongkan; sandi salah; cek "kunci yang salah tulis tidak menyalin polos" "[ $? = 0 ] && grep -q 'tempat kedua: badkey' /tmp/log && [ -z \"$(ls -A /kedua | grep -v clickerp-cadangan)\" ]"
sandi "$(grep SECRET /tmp/kunci)"; cek "kunci pembuka yang keliru dipasang ditolak dan tidak ditulis di log" "grep -q 'tempat kedua: badkey' /tmp/log && ! grep -q AGE-SECRET /tmp/log"
kosongkan; sandi "$P"; n=$(find /kedua -type f | wc -l); sandi ""; cek "kunci yang hilang tidak kembali ke salinan polos" "grep -q 'tempat kedua: badkey' /tmp/log && [ $(find /kedua -type f | wc -l) = $n ]"
kosongkan; sandi ""; sandi "$P"; cek "salinan lama yang masih polos disebut dan tidak dihapus" "grep -q 'tempat kedua: mixed' /tmp/log && [ $(polos) -gt 0 ]"
kosongkan; sandi "$P"; echo lama > /kedua/harian/clickerp-20200101-0100.dump; sandi "$P"; cek "sisa polos sekecil apa pun ketahuan" "grep -q 'tempat kedua: mixed' /tmp/log"

echo "tempat kedua dirapikan"; export BACKUP_DAILY=1 BACKUP_WEEKLY=0 BACKUP_MONTHLY=0
tua() { mkdir -p /kedua/harian; for x in dump daftar.gz info; do echo tua > /kedua/harian/clickerp-20200101-0100.$x$1; done; echo milik > /kedua/harian/gaji.xlsx; }
kosongkan; tua .age; sandi "$P"; cek "cadangan bersandi yang lama dihapus" "[ $(ls /kedua/harian | grep -c 20200101) = 0 ] && [ $(ls /kedua/harian | grep -c '\.age$') = 3 ] && [ -f /kedua/harian/gaji.xlsx ]"
kosongkan; tua ""; sandi ""; cek "cadangan polos yang lama dihapus" "[ $(ls /kedua/harian | grep -c 20200101) = 0 ] && [ $(ls /kedua/harian | grep -c '^clickerp') = 3 ] && [ -f /kedua/harian/gaji.xlsx ]"
kosongkan; tua ""; sandi salah; cek "tidak ada yang dihapus bila salinan barunya gagal" "[ $(ls /kedua/harian | grep -c 20200101) = 3 ]"
kosongkan; rm $BACKUP_LOG; BACKUP_SECOND=/kedua c sekali; export BACKUP_LOG=/tidak/ada

echo "lewat aplikasi"
sql "create table clickerp_backup_policy(id int, service_seen timestamp, second_place text); insert into clickerp_backup_policy values (1);
     create table clickerp_backup_run(id serial primary key, kind text, state text, keep_daily int, keep_weekly int, keep_monthly int, started timestamp, finished timestamp, write_date timestamp, error text, name text,
       db_bytes float8, table_count int, file_count int, new_file_count int, damaged_count int, missing_count int, free_bytes float8, second_place text);
     insert into clickerp_backup_run(kind, state) values ('backup', 'running')"
rm -rf /cadangan/*; BACKUP_SECOND=/kedua sh /t/cadangkan.sh layani 2>/tmp/layani & L=$!
sleep 3
cek "pekerjaan yang terputus ditandai gagal" "[ \"$(akhir state)\" = failed ]"
cek "tanda hidup dan tempat kedua terkirim" "[ \"$(sql "select second_place, service_seen > now() at time zone 'UTC' - interval '10 seconds' from clickerp_backup_policy")\" = 'ok|t' ]"
n=$(printf hilang | sha1sum | cut -d' ' -f1); sql "insert into ir_attachment(store_fname) values ('$(echo $n | cut -c1-2)/$n')"
minta backup; tunggu
cek "permintaan dikerjakan dan hasilnya dicatat" "[ \"$(akhir "state, file_count, new_file_count, second_place, db_bytes > 0, free_bytes > 0, finished >= started, error is null")\" = 'done|3|3|ok|t|t|t|t' ]"
cek "lampiran yang sudah hilang di aplikasi dihitung" "[ $(akhir missing_count) = 1 ]"
minta restore_test; tunggu
cek "uji pemulihan lewat aplikasi" "[ \"$(akhir "state, name is not null, error is null")\" = 'done|t|t' ]"
rm -rf /cadangan/harian; minta restore_test; tunggu
cek "kegagalan membawa sebabnya" "[ \"$(akhir "state || error")\" = 'failedBelum ada cadangan yang bisa diuji.' ]"
kill $L; wait $L 2>/dev/null
echo "$lulus lulus, $gagal gagal"; [ $gagal = 0 ]
DALAM
