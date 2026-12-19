#!/usr/bin/env python3
"""Prepare a repo-format merge from a fresh snapshot. No network, Git, or credentials."""
import argparse
import copy
import json
import re
import tempfile
import unicodedata
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

SOURCES = {'facebook_group', 'marketplace', 'yad2', 'madlan', 'other'}
STATUS = {'irrelevant': False, 'favorite': False, 'contacted': False}
TEXT_FIELDS = ('title', 'area', 'street', 'balcony', 'furnished', 'summary')
FLAGS = ('elevator', 'parking', 'mamad', 'broker')
DATES = ('entry_date', 'posted_date', 'first_seen', 'last_seen')
FIELDS = (*TEXT_FIELDS, *FLAGS, *DATES, 'id', 'source', 'source_id', 'url', 'photo_url',
          'rooms', 'price_ils_month', 'floor', 'phone', 'status', 'duplicate_urls')
MUTABLE_NULLS = (*TEXT_FIELDS, *FLAGS, 'entry_date', 'posted_date', 'price_ils_month',
                'floor', 'phone', 'photo_url')
LOCAL = ZoneInfo('Asia/Jerusalem')


def https(value):
    if not isinstance(value, str) or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return False
    try:
        u = urlsplit(value)
        return u.scheme == 'https' and bool(u.hostname) and u.username is None and u.password is None
    except ValueError:
        return False


def normalized_phone(value):
    if not isinstance(value, str) or not re.fullmatch(r'[+0-9 ().-]+', value):
        return None
    num = re.sub(r'[ ().-]', '', value)
    if not re.fullmatch(r'\+?[0-9]{7,15}', num):
        return None
    if num.startswith('+972'):
        return '0' + num[4:]
    if num.startswith('00972'):
        return '0' + num[5:]
    return num


def normalized_street(value):
    if not isinstance(value, str) or not value.strip():
        return None
    text = unicodedata.normalize('NFKC', value).strip()
    text = re.sub(r'^רחוב\s+', '', text)
    return ' '.join(text.split()) or None


def iso_day(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def candidate(raw, today):
    if not isinstance(raw, dict) or set(raw) - set(FIELDS):
        raise ValueError('unexpected candidate fields')
    item = {key: raw.get(key) for key in FIELDS}
    source, source_id = item['source'], item['source_id']
    if not isinstance(source, str) or source not in SOURCES or not isinstance(source_id, str) or not source_id or not re.fullmatch(r'[A-Za-z0-9_.:-]+', source_id):
        raise ValueError('invalid source identity')
    canonical_id = source + ':' + source_id
    if item['id'] is not None and item['id'] != canonical_id:
        raise ValueError('mismatched id')
    item['id'] = canonical_id
    if not https(item['url']) or (item['photo_url'] is not None and not https(item['photo_url'])):
        raise ValueError('source and photo links must be absolute HTTPS links without credentials')
    if type(item['rooms']) not in (int, float) or not 2.5 <= item['rooms'] <= 4:
        raise ValueError('rooms out of scope')
    price = item['price_ils_month']
    if price is not None and (type(price) is not int or not 0 < price <= 7000):
        raise ValueError('monthly rent out of scope')
    if item['floor'] is not None and type(item['floor']) is not int:
        raise ValueError('floor must be an integer or null')
    if any(item[k] is not None and type(item[k]) is not bool for k in FLAGS):
        raise ValueError('invalid boolean field')
    if any(item[k] is not None and not isinstance(item[k], str) for k in TEXT_FIELDS):
        raise ValueError('invalid text field')
    if not item['summary'] or '\n' in item['summary'] or '\r' in item['summary']:
        raise ValueError('a one-line fact summary is required')
    if item['phone'] is not None and normalized_phone(item['phone']) is None:
        raise ValueError('invalid public listing phone')
    if any(item[k] is not None and not iso_day(item[k]) for k in ('entry_date', 'posted_date')):
        raise ValueError('invalid date')
    # Writers cannot provide status, aliases, or first/last-seen for unsaved records.
    item.update(status=copy.deepcopy(STATUS), duplicate_urls=[], first_seen=today, last_seen=today)
    return item


def matches(existing, incoming):
    if (existing.get('source'), existing.get('source_id')) == (incoming['source'], incoming['source_id']):
        return True
    if existing.get('rooms') != incoming['rooms'] or incoming['price_ils_month'] is None or existing.get('price_ils_month') != incoming['price_ils_month']:
        return False
    phone = normalized_phone(incoming.get('phone'))
    street = normalized_street(incoming.get('street'))
    return bool((phone and phone == normalized_phone(existing.get('phone'))) or
                (street and street == normalized_street(existing.get('street'))))


def merge_database(latest, candidates, now):
    if not isinstance(latest, dict) or not isinstance(latest.get('listings'), list) or not isinstance(candidates, list):
        raise ValueError('expected a listings object and a candidate array')
    if not now.tzinfo or now.utcoffset() is None:
        raise ValueError('run timestamp must include a time zone')
    local = now.astimezone(LOCAL)
    today = local.date().isoformat()
    # Set up and validate everything before altering the output copy.
    incoming = [candidate(raw, today) for raw in candidates]
    db = copy.deepcopy(latest)
    rows = db['listings']
    if any(not isinstance(row, dict) or not isinstance(row.get('id'), str) for row in rows):
        raise ValueError('an existing record is missing its id')
    if len({row['id'] for row in rows}) != len(rows):
        raise ValueError('existing database contains repeated ids; resolve before merging')
    result = {'added': 0, 'merged': 0, 'held': [], 'by_source': {}}
    seen = set()
    for item in incoming:
        if item['id'] in seen:
            raise ValueError('candidate array contains repeated source ids')
        seen.add(item['id'])
        ids = [r for r in rows if matches(r, item)]
        counts = result['by_source'].setdefault(item['source'], {'added': 0, 'merged': 0, 'held': 0})
        if len(ids) > 1:
            result['held'].append({'incoming_id': item['id'], 'matching_ids': [r['id'] for r in ids]})
            counts['held'] += 1
            continue
        if not ids:
            rows.append(item)
            result['added'] += 1; counts['added'] += 1
            continue
        old = ids[0]
        aliases = old.setdefault('duplicate_urls', [])
        if not isinstance(aliases, list):
            raise ValueError('an existing record has invalid duplicate_urls')
        if item['url'] != old.get('url') and item['url'] not in aliases:
            aliases.append(item['url'])
        if not iso_day(old.get('last_seen')) or old['last_seen'] < today:
            old['last_seen'] = today
        for key in MUTABLE_NULLS:
            if old.get(key) is None and item[key] is not None:
                old[key] = item[key]
        result['merged'] += 1; counts['merged'] += 1
    db['updated_at'] = local.isoformat(timespec='seconds')
    result['commit_message'] = f"instinct: +{result['added']} listings {today}"
    return db, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('latest', type=Path, help='latest listings.json downloaded with its file SHA')
    parser.add_argument('candidates', type=Path, help='verified listings, as a JSON array')
    parser.add_argument('output', type=Path, help='a separate local preview path, never the input')
    parser.add_argument('--now', help='optional ISO 8601 timestamp with offset for replay/tests')
    args = parser.parse_args()
    if args.output.resolve() in (args.latest.resolve(), args.candidates.resolve()):
        parser.error('output must be separate from both inputs')
    now = datetime.fromisoformat(args.now.replace('Z', '+00:00')) if args.now else datetime.now(LOCAL)
    db, stats = merge_database(json.loads(args.latest.read_text(encoding='utf-8')),
                               json.loads(args.candidates.read_text(encoding='utf-8')), now)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=args.output.parent, delete=False) as handle:
        json.dump(db, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n'); temporary = Path(handle.name)
    temporary.replace(args.output)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
