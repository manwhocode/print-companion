"""Publish only the public filament fields consumed by Print Companion."""
import http.client
import json
from pathlib import Path
import re
import sys
import time

PATH = '/collections/3d-printer-filament'
LIMIT = 4 * 1024 * 1024
STORES = ('eu', 'us', 'au', 'shop')


def fetch(store, page):
    conn = http.client.HTTPSConnection(store + '.snapmaker.com', timeout=20)
    try:
        conn.request('GET', PATH + (f'?page={page}' if page > 1 else ''),
                     headers={'User-Agent': 'PrintCompanion/1.0', 'Accept': 'text/html'})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f'HTTP {response.status}')
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('Oversized collection')
        return data.decode('utf8')
    finally:
        conn.close()


def snapshot(store, read=fetch):
    products = []
    seen = set()
    ids = set()
    last = page = 1
    while page <= last:
        html = read(store, page)
        marker = re.search(r'\bvar\s+meta\s*=\s*(?=\{\s*"products"\s*:)', html)
        if not marker or '</html>' not in html.lower():
            raise ValueError('Incomplete collection')
        meta = json.JSONDecoder().raw_decode(html, marker.end())[0]
        if meta['page']['pageType'] != 'collection' or not meta['products']:
            raise ValueError('Unexpected collection')
        pages = re.findall(r'href="(?:https://(?:eu|us|au|shop)\.snapmaker\.com)?'+PATH+r'\?page=(\d+)"', html)
        last = max([last, *map(int, pages)])
        if last > 8:
            raise ValueError('Too many pages')
        for item in meta['products']:
            if item.get('vendor') != 'Snapmaker' or item.get('type') != 'Materials':
                continue
            handle = item['handle']
            if handle in seen or not re.fullmatch('[a-z0-9-]{1,120}', handle):
                raise ValueError('Invalid or duplicate product')
            seen.add(handle)
            variants = []
            for v in item['variants']:
                if type(v['id']) is not int or v['id'] in ids or not v['name']:
                    raise ValueError('Invalid or duplicate variant')
                ids.add(v['id'])
                variants.append({k: v[k] for k in ('id', 'public_title', 'name')})
            products.append(dict(handle=handle, variants=variants))
        page += 1
    if len(products) < 10 or len(ids) < 50:
        raise ValueError('Incomplete store')
    return dict(schema=1, store=store, updated=int(time.time()), products=products)


def main(folder):
    failures = []
    for store in STORES:
        path = folder / (store + '.json')
        try:
            data = snapshot(store)
            raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()
            if len(raw) > 1024 * 1024:
                raise ValueError('Oversized catalog')
            if path.exists() and len(data['products']) < len(json.loads(path.read_bytes())['products']) * .75:
                raise ValueError('Unexpected catalog shrinkage')
            path.write_bytes(raw)
            print(store, len(data['products']), 'products')
        except Exception as exc:
            print(store, type(exc).__name__, str(exc)[:80])
            failures.append(store)
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main(Path(sys.argv[1])))
