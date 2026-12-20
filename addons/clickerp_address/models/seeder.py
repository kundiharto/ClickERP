"""Seeder master wilayah — UPSERT idempoten dari berkas lokal (dr5hn, cahyadsn/wilayah, GeoNames)."""
import csv
import io
import json
import logging
import os
import re
import urllib.request
import zipfile

from odoo import api, models
from odoo.exceptions import UserError

from ..lib.text import normalize, pretty_id_name
from .region import SOURCE_PRIORITY

_logger = logging.getLogger(__name__)

DEFAULT_COUNTRIES = ['ID', 'SG', 'MY', 'US', 'GB', 'AU', 'JP', 'CN', 'DE', 'NL']
ONLY_CHOICES = ('dr5hn', 'kemendagri', 'geonames', 'backfill')
DOWNLOAD_URLS = {
    'dr5hn/countries.json': 'https://raw.githubusercontent.com/dr5hn/countries-states-cities-database/master/json/countries.json',
    'dr5hn/states.json': 'https://raw.githubusercontent.com/dr5hn/countries-states-cities-database/master/json/states.json',
    'dr5hn/cities.json': 'https://raw.githubusercontent.com/dr5hn/countries-states-cities-database/master/json/cities.json',
    'wilayah/wilayah.sql': 'https://raw.githubusercontent.com/cahyadsn/wilayah/master/db/wilayah.sql',
    'wilayah/wilayah_kodepos.sql': 'https://raw.githubusercontent.com/cahyadsn/wilayah_kodepos/master/db/wilayah_kodepos.sql',
}
SQL_TUPLE = re.compile(r"\(\s*'([0-9.]+)'\s*,\s*'((?:[^'\\]|\\.|'')*)'")


class _DryRun(Exception):
    pass


def _blank():
    return {'inserted': 0, 'updated': 0, 'skipped': 0, 'rejected': 0}


class AddressSeeder(models.AbstractModel):
    _name = 'clickerp.address.seeder'
    _description = 'Seeder master wilayah (idempoten)'

    # ------------------------------------------------------------ pintu masuk
    @api.model
    def run(self, source_dir, countries=None, only=None, dry_run=False, download=False, batch_size=1000):
        countries = [c.strip().upper() for c in (countries or DEFAULT_COUNTRIES) if c.strip()]
        only = list(only or ONLY_CHOICES)
        bad = [o for o in only if o not in ONLY_CHOICES]
        if bad:
            raise UserError(self.env._('Nilai --only tidak dikenal: %s (pilihan: %s)', ', '.join(bad), ', '.join(ONLY_CHOICES)))
        source_dir = os.path.abspath(source_dir) if source_dir else ''
        if download:
            self._download(source_dir, countries, only)
        stats = {'dr5hn_states': _blank(), 'dr5hn_cities': _blank(), 'states': _blank(), 'cities': _blank(), 'districts': _blank(),
                 'subdistricts': _blank(), 'postal_codes': _blank(), 'backfill': _blank(), 'warnings': []}
        ctx = {'tracking_disable': True, 'mail_notrack': True, 'clickerp_addr_seed': True, 'prefetch_fields': False}
        svc = self.with_context(**ctx)
        try:
            with self.env.cr.savepoint():
                svc._run(source_dir, countries, only, int(batch_size or 1000), stats)
                if dry_run:
                    raise _DryRun()
        except _DryRun:
            self.env.invalidate_all()
            stats['dry_run'] = True
        stats['summary'] = self._summary(stats)
        return stats

    @api.model
    def _summary(self, stats):
        tot = _blank()
        for k, v in stats.items():
            if isinstance(v, dict) and 'inserted' in v:
                for kk in tot:
                    tot[kk] += v[kk]
        return tot

    def _run(self, source_dir, countries, only, batch, stats):
        if 'dr5hn' in only:
            self._seed_dr5hn(source_dir, countries, batch, stats)
        if 'kemendagri' in only and 'ID' in countries:
            self._seed_kemendagri(source_dir, batch, stats)
        if 'geonames' in only:
            self._seed_geonames(source_dir, countries, batch, stats)
        if 'backfill' in only:
            n = self.env['clickerp.partner.address']._backfill_from_partners(batch)
            stats['backfill']['inserted'] += n

    # ------------------------------------------------------------ util
    def _path(self, source_dir, *parts):
        p = os.path.join(source_dir, *parts)
        return p if os.path.isfile(p) else None

    def _download(self, source_dir, countries, only):
        if not source_dir:
            raise UserError(self.env._('--download membutuhkan --source-dir.'))
        want = {}
        for rel, url in DOWNLOAD_URLS.items():
            grp = 'dr5hn' if rel.startswith('dr5hn') else 'kemendagri'
            if grp in only:
                want[rel] = url
        if 'geonames' in only:
            for cc in countries:
                want[f'geonames/{cc}.zip'] = f'https://download.geonames.org/export/zip/{cc}.zip'
        for rel, url in want.items():
            dest = os.path.join(source_dir, rel)
            if os.path.isfile(dest):
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            _logger.info('Mengunduh %s', url)
            try:
                with urllib.request.urlopen(url, timeout=120) as r, open(dest, 'wb') as f:  # noqa: S310
                    f.write(r.read())
            except Exception as e:  # noqa: BLE001
                _logger.warning('Gagal mengunduh %s: %s', url, e)

    def _read_pairs(self, path):
        """berkas kode,nama (.csv) atau INSERT SQL cahyadsn → daftar (kode, teks)."""
        with open(path, encoding='utf-8-sig', errors='replace') as f:
            text = f.read()
        if path.endswith('.sql'):
            return [(m.group(1), m.group(2).replace("''", "'")) for m in SQL_TUPLE.finditer(text)]
        out = []
        for row in csv.reader(io.StringIO(text)):
            if len(row) >= 2 and re.fullmatch(r'[0-9.]+', row[0].strip()):
                out.append((row[0].strip(), row[1].strip()))
        return out

    @staticmethod
    def _differs(rec, field, value):
        cur = rec[field]
        if hasattr(cur, 'id'):
            cur = cur.id
        return (cur or False) != (value or False) and not (isinstance(value, float) and abs((cur or 0.0) - value) < 1e-7)

    def _upsert(self, model, rows, index, stats_bucket, update_fields, batch):
        """rows: [(key, vals)]; index: {key: record} diperbarui di tempat. Kembalikan None."""
        Model = self.env[model]
        pending = []
        seen = set()
        for key, vals in rows:
            if key in seen:
                stats_bucket['skipped'] += 1
                continue
            seen.add(key)
            rec = index.get(key)
            if rec is None:
                pending.append((key, vals))
                continue
            diff = {f: vals[f] for f in update_fields if f in vals and self._differs(rec, f, vals[f])}
            if diff:
                rec.write(diff)
                stats_bucket['updated'] += 1
            else:
                stats_bucket['skipped'] += 1
        for i in range(0, len(pending), batch):
            chunk = pending[i:i + batch]
            recs = Model.create([v for _k, v in chunk])
            for (k, _v), r in zip(chunk, recs):
                index[k] = r
            stats_bucket['inserted'] += len(chunk)
            self.env.flush_all()
            self.env.invalidate_all()
            _logger.info('%s: %d baris dimasukkan', model, stats_bucket['inserted'])

    def _index(self, model, domain, key_field='external_ref'):
        return {r[key_field]: r for r in self.env[model].search(domain) if r[key_field]}

    # ------------------------------------------------------------ dr5hn
    def _seed_dr5hn(self, source_dir, countries, batch, stats):
        pc = self._path(source_dir, 'dr5hn', 'countries.json')
        ps = self._path(source_dir, 'dr5hn', 'states.json')
        pcity = self._path(source_dir, 'dr5hn', 'cities.json')
        if not (pc and ps):
            stats['warnings'].append('dr5hn: countries.json/states.json tidak ada — dilewati')
            return
        skip_id = 'ID' in countries and (self._path(source_dir, 'wilayah', 'wilayah.csv') or self._path(source_dir, 'wilayah', 'wilayah.sql')
                                         or self.env['res.country.state'].search_count([('source', '=', 'kemendagri')], limit=1))
        Country = self.env['res.country']
        cmap = {c.code: c for c in Country.search([('code', 'in', countries)])}
        with open(pc, encoding='utf-8') as f:
            dcountries = {c['id']: c for c in json.load(f) if c.get('iso2') in countries}
        with open(ps, encoding='utf-8') as f:
            dstates = [s for s in json.load(f) if s.get('country_code') in countries]
        # negara yang tidak ada di basis data tidak dibuat (hindari menambah master negara Odoo)
        for cc in countries:
            if cc not in cmap:
                stats['warnings'].append(f'dr5hn: negara {cc} tidak ada di res.country — dilewati')
        State = self.env['res.country.state']
        existing = State.search([('country_id', 'in', [c.id for c in cmap.values()])])
        by_ref = {r.external_ref: r for r in existing if r.external_ref}
        by_code = {(r.country_id.id, (r.code or '').upper()): r for r in existing}
        state_ref_to_rec = {}
        rows_new = []
        for s in dstates:
            cc = s['country_code']
            if cc not in cmap or (cc == 'ID' and skip_id):
                stats['dr5hn_states']['skipped'] += 1
                continue
            ref = f"dr5hn:{s['id']}"
            code = (s.get('state_code') or s.get('iso2') or f"D{s['id']}").upper()
            country = cmap[cc]
            vals = {'name': s['name'], 'code': code, 'country_id': country.id, 'source': 'dr5hn', 'external_ref': ref}
            rec = by_ref.get(ref)
            if rec is None:
                adopt = by_code.get((country.id, code))
                if adopt is not None and not adopt.external_ref:
                    adopt.write({'external_ref': ref, 'source': 'dr5hn'})  # adopsi baris bawaan Odoo (nama dipertahankan)
                    stats['dr5hn_states']['updated'] += 1
                    state_ref_to_rec[ref] = adopt
                    by_ref[ref] = adopt
                    continue
                if not s.get('name'):
                    stats['dr5hn_states']['rejected'] += 1
                    continue
                rows_new.append((ref, vals))
            else:
                state_ref_to_rec[ref] = rec
                diff = {f: vals[f] for f in ('name',) if self._differs(rec, f, vals[f])}
                if diff:
                    rec.write(diff)
                    stats['dr5hn_states']['updated'] += 1
                else:
                    stats['dr5hn_states']['skipped'] += 1
        self._upsert('res.country.state', rows_new, by_ref, stats['dr5hn_states'], ('name',), batch)
        for ref, rec in by_ref.items():
            state_ref_to_rec.setdefault(ref, rec)
        if not pcity:
            stats['warnings'].append('dr5hn: cities.json tidak ada — kota dilewati')
            return
        with open(pcity, encoding='utf-8') as f:
            dcities = [c for c in json.load(f) if c.get('country_code') in countries and not (c['country_code'] == 'ID' and skip_id)]
        City = self.env['res.city']
        cindex = {r.external_ref: r for r in City.search([('source', '=', 'dr5hn')]) if r.external_ref}
        rows = []
        for c in dcities:
            country = cmap.get(c['country_code'])
            if not country or not c.get('name'):
                stats['dr5hn_cities']['rejected'] += 1
                continue
            st = state_ref_to_rec.get(f"dr5hn:{c.get('state_id')}")
            vals = {'name': c['name'], 'country_id': country.id, 'state_id': st.id if st else False, 'source': 'dr5hn',
                    'external_ref': f"dr5hn:{c['id']}", 'latitude': float(c.get('latitude') or 0), 'longitude': float(c.get('longitude') or 0)}
            rows.append((vals['external_ref'], vals))
        self._upsert('res.city', rows, cindex, stats['dr5hn_cities'], ('name', 'state_id', 'latitude', 'longitude'), batch)

    # ------------------------------------------------------------ kemendagri (ID)
    def _seed_kemendagri(self, source_dir, batch, stats):
        pw = self._path(source_dir, 'wilayah', 'wilayah.csv') or self._path(source_dir, 'wilayah', 'wilayah.sql')
        if not pw:
            stats['warnings'].append('kemendagri: wilayah.csv/.sql tidak ada — dilewati')
            return
        country = self.env['res.country'].search([('code', '=', 'ID')], limit=1)
        if not country:
            stats['warnings'].append('kemendagri: negara ID tidak ada')
            return
        pairs = self._read_pairs(pw)
        levels = {2: [], 5: [], 8: [], 13: []}
        for kode, nama in pairs:
            if len(kode) in levels and nama.strip():
                levels[len(kode)].append((kode, nama))
            else:
                stats['states']['rejected'] += 1 if len(kode) not in levels else 0
        # provinsi: pakai baris bawaan Odoo bila namanya cocok (adopsi), jika tidak buat baru
        State = self.env['res.country.state']
        existing = State.search([('country_id', '=', country.id)])
        sidx = {r.external_ref: r for r in existing if r.external_ref}
        free = {}
        for r in existing:
            if not r.external_ref:
                free.setdefault(normalize(r.name, 'ID'), r)
        rows = []
        for kode, nama in levels[2]:
            if kode not in sidx:
                cand = free.get(normalize(nama, 'ID'))
                if cand is not None:
                    cand.write({'external_ref': kode, 'source': 'kemendagri'})
                    sidx[kode] = cand
                    stats['states']['updated'] += 1
                    continue
            rows.append((kode, {'name': pretty_id_name(nama), 'code': 'K' + kode, 'country_id': country.id,
                                'source': 'kemendagri', 'external_ref': kode}))
        self._upsert('res.country.state', rows, sidx, stats['states'], ('source',), batch)
        # kota/kabupaten
        City = self.env['res.city']
        cidx = {r.external_ref: r for r in City.search([('country_id', '=', country.id), ('source', '=', 'kemendagri')]) if r.external_ref}
        rows = []
        for kode, nama in levels[5]:
            st = sidx.get(kode[:2])
            if not st:
                stats['cities']['rejected'] += 1
                continue
            rows.append((kode, {'name': pretty_id_name(nama), 'country_id': country.id, 'state_id': st.id, 'source': 'kemendagri', 'external_ref': kode}))
        self._upsert('res.city', rows, cidx, stats['cities'], ('name', 'state_id'), batch)
        # kecamatan
        D = self.env['clickerp.address.district']
        didx = {r.external_ref: r for r in D.with_context(active_test=False).search([('country_id', '=', country.id)]) if r.external_ref}
        rows = []
        for kode, nama in levels[8]:
            ct = cidx.get(kode[:5])
            if not ct:
                stats['districts']['rejected'] += 1
                continue
            rows.append((kode, {'name': pretty_id_name(nama), 'city_id': ct.id, 'source': 'kemendagri', 'external_ref': kode}))
        self._upsert('clickerp.address.district', rows, didx, stats['districts'], ('name', 'city_id'), batch)
        # kelurahan/desa
        S = self.env['clickerp.address.subdistrict']
        subidx = {r.external_ref: r for r in S.with_context(active_test=False).search([('country_id', '=', country.id)]) if r.external_ref}
        rows = []
        for kode, nama in levels[13]:
            dt = didx.get(kode[:8])
            if not dt:
                stats['subdistricts']['rejected'] += 1
                continue
            rows.append((kode, {'name': pretty_id_name(nama), 'district_id': dt.id, 'source': 'kemendagri', 'external_ref': kode}))
        self._upsert('clickerp.address.subdistrict', rows, subidx, stats['subdistricts'], ('name', 'district_id'), batch)
        # kode pos (wilayah_kodepos)
        pk = self._path(source_dir, 'wilayah', 'wilayah_kodepos.csv') or self._path(source_dir, 'wilayah', 'wilayah_kodepos.sql')
        if not pk:
            stats['warnings'].append('kemendagri: wilayah_kodepos tidak ada — kode pos ID dilewati')
            return
        regex = country.zip_regex
        prio = SOURCE_PRIORITY['kemendagri']
        rows = []
        for kode, pos in self._read_pairs(pk):
            sub = subidx.get(kode)
            pos = pos.strip()
            if not sub or not pos or (regex and not re.fullmatch(regex, pos)):
                stats['postal_codes']['rejected'] += 1
                continue
            rows.append(self._postal_vals(country, pos, sub.name, 'kemendagri', prio, sub.state_id.id, sub.city_id.id, sub.district_id.id, sub.id,
                                          sub.state_id.name, sub.city_id.name))
        self._upsert_postal(country, rows, stats['postal_codes'], batch)

    @api.model
    def _postal_vals(self, country, zip_code, place, source, priority, state_id=False, city_id=False, district_id=False,
                     subdistrict_id=False, state_name=False, city_name=False, lat=0.0, lon=0.0):
        key = self.env['clickerp.address.postal.code'].make_dedupe_key(country.code, zip_code, place)
        return key, {'zip': zip_code, 'place_name': place, 'country_id': country.id, 'state_id': state_id or False,
                     'city_id': city_id or False, 'district_id': district_id or False, 'subdistrict_id': subdistrict_id or False,
                     'state_name': state_name or False, 'city_name': city_name or False, 'latitude': lat, 'longitude': lon,
                     'source': source, 'priority': priority}

    def _upsert_postal(self, country, rows, bucket, batch):
        """Kode pos: prioritas sumber menentukan; sumber lebih rendah tidak menimpa yang lebih tinggi."""
        P = self.env['clickerp.address.postal.code']
        self.env.cr.execute('SELECT dedupe_key, id, priority FROM clickerp_address_postal_code WHERE country_id = %s', (country.id,))
        have = {k: (i, pr) for k, i, pr in self.env.cr.fetchall()}
        fields_up = ('place_name', 'state_id', 'city_id', 'district_id', 'subdistrict_id', 'state_name', 'city_name', 'latitude',
                     'longitude', 'source', 'priority')
        pending, seen = [], set()
        for key, vals in rows:
            if key in seen:
                bucket['skipped'] += 1
                continue
            seen.add(key)
            cur = have.get(key)
            if cur is None:
                pending.append(vals)
                continue
            rid, prio = cur
            if vals['priority'] < prio:
                bucket['skipped'] += 1
                continue
            rec = P.browse(rid)
            diff = {f: vals[f] for f in fields_up if self._differs(rec, f, vals[f])}
            if diff:
                rec.write(diff)
                bucket['updated'] += 1
            else:
                bucket['skipped'] += 1
        for i in range(0, len(pending), batch):
            P.create(pending[i:i + batch])
            bucket['inserted'] += len(pending[i:i + batch])
            self.env.flush_all()
            self.env.invalidate_all()

    # ------------------------------------------------------------ geonames
    def _geonames_rows(self, source_dir, cc):
        pz = self._path(source_dir, 'geonames', f'{cc}.zip')
        pt = self._path(source_dir, 'geonames', f'{cc}.txt')
        if pz:
            with zipfile.ZipFile(pz) as z:
                name = f'{cc}.txt'
                if name not in z.namelist():
                    return None
                return z.read(name).decode('utf-8', errors='replace').splitlines()
        if pt:
            with open(pt, encoding='utf-8', errors='replace') as f:
                return f.read().splitlines()
        return None

    def _seed_geonames(self, source_dir, countries, batch, stats):
        for cc in countries:
            lines = self._geonames_rows(source_dir, cc)
            if lines is None:
                stats['warnings'].append(f'geonames: {cc}.txt/.zip tidak ada — dilewati')
                continue
            country = self.env['res.country'].search([('code', '=', cc)], limit=1)
            if not country:
                stats['warnings'].append(f'geonames: negara {cc} tidak ada')
                continue
            states = self.env['res.country.state'].search([('country_id', '=', country.id)])
            by_name = {}
            by_code = {}
            for s in states:
                by_name.setdefault(s.name_norm, s)
                if s.code:
                    by_code.setdefault(s.code.upper(), s)
            cities = {}
            for c in self.env['res.city'].search([('country_id', '=', country.id)]):
                cities.setdefault(c.name_norm, c)
            regex = country.zip_regex
            prio = SOURCE_PRIORITY['geonames']
            rows = []
            for line in lines:
                p = line.split('\t')
                if len(p) < 3:
                    continue
                zip_code, place = p[1].strip(), p[2].strip()
                a1, a1code, a2 = (p[3].strip() if len(p) > 3 else ''), (p[4].strip() if len(p) > 4 else ''), (p[5].strip() if len(p) > 5 else '')
                if not zip_code or not place or (regex and not re.fullmatch(regex, zip_code)):
                    stats['postal_codes']['rejected'] += 1
                    continue
                st = by_code.get(a1code.upper()) if a1code else None
                st = st or by_name.get(normalize(a1, cc))
                ct = cities.get(normalize(a2, cc)) if a2 else None
                try:
                    lat, lon = float(p[9]), float(p[10])
                except (IndexError, ValueError):
                    lat = lon = 0.0
                rows.append(self._postal_vals(country, zip_code, place, 'geonames', prio, st.id if st else False, ct.id if ct else False,
                                              False, False, a1 or False, a2 or False, lat, lon))
            self._upsert_postal(country, rows, stats['postal_codes'], batch)
