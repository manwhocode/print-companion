"""Public Snapmaker storefronts, with a separate offline cache per store."""
import http.client
import json
import re
import threading
import time

from pc_json import atomic

PATH = '/collections/3d-printer-filament'
DESTINATIONS = {'CA': 'Canada', 'GB': 'United Kingdom', 'JP': 'Japan',
                'NCI': 'Norway / Switzerland / Iceland', 'GLOBAL': 'Other Regions'}
STORES = {'EU': 'eu', 'US': 'us', 'AU': 'au', **dict.fromkeys(DESTINATIONS, 'shop')}
SINGLE_COLORS = {'pva-filament-500g': 'Natural', 'wood-pla-filament-750g': 'Natural Wood',
                 'breakaway-support-for-pla-500g': 'Natural', 'white-breakaway-pla-filament': 'Natural',
                 'glow-in-the-dark-green-pla-filament-1kg': 'Green', 'black-nylon-filament-1kg': 'Black',
                 'black-high-flow-tpu95-filament-1-kg': 'Black'}
BUNDLES = {'pla-full-spectrum-filament-bundle-4kg', 'pla-full-spectrum-filament-bundle-white-edition-4kg',
           'snapspeed-pla-cmyk-lithophane-filament-bundle-4kg'}
MAX_PAGE = 4 * 1024 * 1024
MAX_PAGES = 8
HEX = re.compile(r'\s*\(\s*#?([a-f0-9]{6})(?:\s*\+\s*#?([a-f0-9]{6}))?\s*\)$', re.I)
MATERIAL = re.compile(r'(?:^|-)(pla|petg|abs|asa|tpu|pva|nylon|pa|pc|peba)(?:-|$)')


class StoreUnavailable(Exception):
    def __init__(self, retry=''):
        self.delay = max(60, int(retry)) if re.fullmatch('[0-9]{1,9}', retry or '') else 60


def fetch(store, page):
    if store not in STORES.values():
        raise ValueError('Unknown store')
    connection = http.client.HTTPSConnection(store+'.snapmaker.com', timeout=10)
    try:
        connection.request('GET', PATH + ('?page=%d' % page if page > 1 else ''),
                           headers={'User-Agent': 'PrintCompanion/1.0', 'Accept': 'text/html'})
        response = connection.getresponse()
        if response.status == 429 or 500 <= response.status < 600:
            raise StoreUnavailable(response.getheader('Retry-After'))
        if response.status != 200 or response.getheader('Content-Encoding', 'identity') != 'identity':
            raise ValueError('Store unavailable')
        data = response.read(MAX_PAGE + 1)
        if len(data) > MAX_PAGE:
            raise ValueError('Collection too large')
        return data.decode('utf-8')
    except (OSError, http.client.HTTPException) as exc:
        raise StoreUnavailable() from exc
    finally:
        connection.close()


def parse_page(html):
    # Shopify emits JSON alongside the collection. Never execute page scripts.
    mark = re.search(r'\bvar\s+meta\s*=\s*(?=\{\s*"products"\s*:)', html)
    if not mark or '</html>' not in html.lower():
        raise ValueError('Incomplete collection')
    meta = json.JSONDecoder().raw_decode(html, mark.end())[0]
    if meta['page']['pageType'] != 'collection' or not meta['products']:
        raise ValueError('Unexpected page')
    pages = [int(n) for n in re.findall(r'href="(?:https://(?:eu|us|au|shop)\.snapmaker\.com)?'+PATH+r'\?page=(\d+)"', html)]
    return meta['products'], max(pages or [1])


def variant(product, item, store):
    handle = product['handle']
    if not re.fullmatch('[a-z0-9-]{1,120}', handle):
        raise ValueError('Invalid handle')
    match = MATERIAL.search(handle.replace('tpu95-', 'tpu-'))
    if (product['vendor'] != 'Snapmaker' or product.get('type') != 'Materials'
            or not match or ('bundle' in handle and handle not in BUNDLES)
            or ('filament' not in handle and handle not in SINGLE_COLORS)):
        return None
    material = match[1].upper()
    if material == 'NYLON':
        material = 'PA'
    ident = str(item['id'])
    label = (item['public_title'] or '').strip()
    name = item['name']
    if name.endswith(' - ' + label):
        name = name[:-(len(label)+3)]
    destination = None
    if store == 'shop':
        # Shopify encodes the destination as a second option, sometimes containing slashes.
        for region, suffix in DESTINATIONS.items():
            if label == suffix or label.endswith(' / ' + suffix):
                destination = region
                label = '' if label == suffix else label[:-(len(suffix)+3)].strip()
                break
        if not destination:
            return None
    if not label or label.lower() == 'default title':
        label = SINGLE_COLORS.get(handle, '')
    name = re.sub(r'\s*(?:\(RFID\)|-?\s*\d+(?:\.\d+)?\s*(?:kg|g))\s*$', '', name, flags=re.I)
    name = re.sub(r' \(RFID\)$', '', name).strip()
    color = HEX.sub('', label).strip()
    if not label or color.lower() == 'default title':
        return None
    if (not re.fullmatch('[0-9]{1,20}', ident) or not name or not color or
            len(name)+len(color) > 97 or not (name+color).isprintable()):
        raise ValueError('Invalid variant')
    codes = HEX.search(label)
    colors = ['#'+v.upper() for v in codes.groups() if v] if codes else ['']
    return dict(id=ident, handle=handle, material=material, name=name, color=color, hex=colors,
                destination=destination)


def store_products(read, store):
    page = last = 1
    while page <= last:
        products, pages = parse_page(read(page) if read else fetch(store, page))
        last = max(last, pages)
        if last > MAX_PAGES:
            raise ValueError('Too many pages')
        yield from products
        page += 1


def parse_products(products, store):
    rows = {}
    seen = set()
    for product in products:
        if product['handle'] in seen:
            raise ValueError('Inconsistent pagination')
        seen.add(product['handle'])
        for item in product['variants']:
            row = variant(product, item, store)
            if row:
                if row['id'] in rows or len(rows) >= 1500:
                    raise ValueError('Inconsistent variants')
                rows[row['id']] = row
    if not rows or (store == 'shop' and {v['destination'] for v in rows.values()} != set(DESTINATIONS)):
        raise ValueError('No filament variants')
    return rows


def collect(read=None, store='eu'):
    return parse_products(store_products(read, store), store)


def mirror(store, previous):
    if store not in STORES.values():
        raise ValueError('Unknown store')
    connection = http.client.HTTPSConnection('raw.githubusercontent.com', timeout=12)
    try:
        connection.request('GET', '/manwhocode/print-companion/catalog-data/'+store+'.json',
                           headers={'User-Agent':'PrintCompanion/1.0', 'Accept':'application/json'})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError('Catalog mirror unavailable')
        raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError('Oversized catalog')
    finally:
        connection.close()
    feed = json.loads(raw)
    stamp = feed['updated']
    now = time.time()
    if (feed['schema'] != 1 or feed['store'] != store or type(stamp) is not int
            or not max(previous, now - 7*86400) <= stamp <= now + 300):
        raise ValueError('Invalid or stale catalog')
    products = (dict(handle=p['handle'], variants=p['variants'], vendor='Snapmaker', type='Materials')
                for p in feed['products'])
    return parse_products(products, store), stamp


class Catalog:
    def __init__(self, folder):
        self.preference = folder / 'snapmaker-region.json'
        try:
            region = json.loads(self.preference.read_text('utf-8'))
        except (OSError, ValueError):
            region = None
        self.region = region if isinstance(region, str) and region in STORES else 'EU'
        self.worker = None
        self.retry_at = {}
        self.failed = set()

    @property
    def path(self):
        store = STORES[self.region]
        # Keep the original EU file on upgrades.
        suffix = '' if store == 'eu' else '-' + store
        return self.preference.with_name('snapmaker-catalog'+suffix+'-v1.json')

    def cached(self):
        try:
            data = json.loads(self.path.read_text('utf-8'))
            if isinstance(data, dict) and isinstance(data.get('rows'), dict):
                return data
        except (OSError, ValueError):
            pass
        return {'updated': 0, 'rows': {}}

    def refresh(self):
        store = STORES[self.region]
        try:
            cached = self.cached()
            rows = cached['rows']
            try:
                incoming = collect(store=store)
                updated = int(time.time())
                source = 'snapmaker'
            except StoreUnavailable as exc:
                self.retry_at[store] = time.monotonic() + exc.delay
                previous = cached.get('updated', 0)
                try:
                    incoming, updated = mirror(store, previous)
                except (ConnectionResetError, http.client.IncompleteRead):
                    time.sleep(1)
                    incoming, updated = mirror(store, previous)
                source = 'github'
            added = sorted(set(incoming)-set(rows)) if rows else []
            for key, row in incoming.items():
                if not row['hex'][0] and key in rows:
                    row['hex'] = rows[key]['hex']
                rows[key] = row
            if len(rows) > 2500:
                raise ValueError('Catalog full')
            atomic(self.path, {'updated': updated, 'source': source, 'rows': rows, 'added': added})
        except Exception:
            self.failed.add(store)

    def request(self, payload):
        # Dispatcher serializes starts. Network I/O must never hold the print control queue.
        select = (type(payload) is dict and set(payload) == {'action','region'} and
                  payload['action'] == 'select' and type(payload['region']) is str and payload['region'] in STORES)
        if not select and payload not in ({}, {'action': 'refresh'}):
            raise ValueError('Invalid catalog action')
        if self.worker and self.worker.is_alive():
            if select and payload['region'] != self.region:
                raise ValueError('Catalog busy')
            return dict(busy=True, region=self.region)
        if select and self.region != payload['region']:
            atomic(self.preference, payload['region'])
            self.region = payload['region']
        store = STORES[self.region]
        data = self.cached()
        retry = self.retry_at.get(store, 0)
        if (payload.get('action') == 'refresh' or (select and not data.get('updated'))) and time.monotonic() >= retry:
            self.retry_at[store] = time.monotonic() + 60
            self.failed.discard(store)
            self.worker = threading.Thread(target=self.refresh, daemon=True)
            self.worker.start()
            return dict(busy=True, region=self.region)
        rows = [v for v in data['rows'].values() if store != 'shop' or v.get('destination') == self.region]
        added = set(data.get('added', []))
        return dict(busy=False, region=self.region, failed=store in self.failed, updated=data.get('updated', 0),
                    source=data.get('source'),
                    rows=rows, added=[v['id'] for v in rows if v['id'] in added],
                    retryAfter=max(0, int(retry-time.monotonic())+1))
