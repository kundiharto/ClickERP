# Image layanan pencadangan. Versi PostgreSQL-nya harus sama dengan layanan "db" di docker-compose.yml.
FROM postgres:16-alpine
# age: penyandi salinan di tempat kedua (docs/INSTALASI.md#menyandikan-tempat-kedua).
RUN apk add --no-cache age
