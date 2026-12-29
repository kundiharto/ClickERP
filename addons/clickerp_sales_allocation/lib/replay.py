"""Memutar ulang prospek lama memakai antrean yang sama. Murni hitungan: tidak membaca dan tidak menulis apa pun."""
from collections import defaultdict
from heapq import heappop, heappush

from . import queue, scoring


def run(asks, others, people, active, curve, least=0.0, most=1.0, daily=0):
    """asks: [{'id', 'at', 'day', 'end', 'case', 'find', 'partner', 'actual', 'project', 'owner', 'cost', 'must', 'prefer', 'refused'}], berurutan menurut waktu.
    `case` peluangnya; `find` tanda pengenal pelanggannya; `project` dan `owner` orang yang tidak digantikan.
    others: [(mulai, selesai | None, orang, peluang, [tanda pengenal])], urusan yang bukan bagian dari `asks`.
    people: {orang: {'full': urusan saat penuh, 'performance', 'boost', 'away': [(mulai, selesai)], 'daily'}}
    active: orang yang akunnya masih aktif. Yang lain tidak bisa tetap memegang pelanggan.
    → {'rows': {orang: {...}}, 'outside': {orang di luar daftar: jumlah}, 'kept', 'split', 'nobody'}"""
    worlds = {'actual': defaultdict(int), 'proposed': defaultdict(int)}
    rows = {who: {'actual': 0, 'proposed': 0, 'load_actual': 0.0, 'load_proposed': 0.0, 'peak_actual': 0.0, 'peak_proposed': 0.0} for who in people}
    others, position, closing, serial = sorted(others, key=lambda row: row[0]), 0, [], 0
    holding, mine, credits, last, today, outside = defaultdict(list), {}, {}, {}, defaultdict(int), defaultdict(int)
    kept = split = nobody = 0

    def used(world, who):
        full = people[who]['full']
        return 100 * worlds[world][who] / full if full else 100.0

    def start(at_end, actual, proposed, tags):
        nonlocal serial
        for world, who in (('actual', actual), ('proposed', proposed)):
            if who:
                worlds[world][who] += 1
        serial += 1
        for tag in tags:
            holding[tag].append((serial, proposed))
        if at_end is not None:
            heappush(closing, (at_end, serial, actual, proposed, tags))

    def finish(until):
        while closing and closing[0][0] <= until:
            _end, number, actual, proposed, tags = heappop(closing)
            for world, who in (('actual', actual), ('proposed', proposed)):
                if who:
                    worlds[world][who] -= 1
            for tag in tags:
                holding[tag] = [row for row in holding[tag] if row[0] != number]

    def serving(tags, refused):
        rows = [row for tag in tags for row in holding.get(tag, ()) if row[1] in active and row[1] not in refused]
        return max(rows)[1] if rows else None

    for ask in asks:
        while position < len(others) and others[position][0] <= ask['at']:
            begin, end, who, case, tags = others[position]
            position += 1
            if end is None or end > ask['at']:
                start(end, who, who, [('case', case), *tags])
        finish(ask['at'])
        for who in people:
            for world in worlds:
                load = used(world, who)
                rows[who][f'load_{world}'] += load
                rows[who][f'peak_{world}'] = max(rows[who][f'peak_{world}'], load)
        case, partner, refused = ('case', ask['case']), ask['partner'], ask['refused']
        opened, tags = bool(holding.get(case)), [case, *ask['find']]
        owner = mine.get(partner, ask['owner']) if ask['owner'] else None
        keeper = ask['project'] or serving([case], refused) or (owner if owner in active and owner not in refused else None) or serving(ask['find'], refused)
        if keeper:
            kept += 1
            if not opened:        # permintaan kedua pada peluang yang sama bukan beban baru
                start(ask['end'], ask['actual'], keeper, tags)
            continue
        weights = {}
        for who, person in people.items():
            limit = person['daily'] or daily
            if ((ask['must'] is not None and who not in ask['must']) or who in refused or (limit and today[ask['day'], who] >= limit)
                    or any(begin <= ask['at'] < end for begin, end in person['away'])):
                continue
            room = scoring.on_curve(curve, used('proposed', who)) / 100
            weights[who] = person['performance'] * room * (person['boost'] if who in ask['prefer'] else 1.0)
        winner, after = queue.choose(credits, queue.shares(weights, least, most), last, ask['id'], ask['cost'])
        credits.update(after)
        split += 1
        if ask['actual'] in rows:
            rows[ask['actual']]['actual'] += 1
        else:
            outside[ask['actual']] += 1
        if winner is None:
            nobody += 1
        else:
            rows[winner]['proposed'] += 1
            today[ask['day'], winner] += 1
            last[winner] = ask['at'].isoformat()
            if partner:
                mine[partner] = winner
        if not opened:
            start(ask['end'], ask['actual'], winner, tags)
    for row in rows.values():
        for world in worlds:
            row[f'load_{world}'] = row[f'load_{world}'] / len(asks) if asks else 0.0
    return {'rows': rows, 'outside': dict(outside), 'kept': kept, 'split': split, 'nobody': nobody}
