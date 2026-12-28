"""Build the 200 priority books for Google Merchant: live price and at least 4 photos each."""
import asyncio, aiohttp, csv, html, json, re
FEED = 'feeds/google-merchant-top.tsv'
keys = open('feeds/top200-candidates.txt').read().split()
clean = lambda s: re.sub(r'\s+', ' ', html.unescape(html.unescape(s or ''))).strip()
full = lambda u: re.sub(r'^https://payhip\.com/cdn-cgi/image/[^/]*/', '', html.unescape(u)).split('?')[0]
async def one(s, sem, k):
    err = ''
    for a in range(5):
        async with sem:
            try:
                async with s.get('https://dollarclassics.com/b/' + k, timeout=aiohttp.ClientTimeout(total=60)) as r:
                    h = await r.text(); err = r.status
                    if r.status == 200:
                        for m in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', h, re.S):
                            j = json.loads(m)
                            if j.get('@type') == 'Product': return k, j, h
            except Exception as e: err = repr(e)
        await asyncio.sleep(2 + 3 * a)
    print('FAIL', k, err); return k, None, ''
async def main():
    sem = asyncio.Semaphore(4)
    async with aiohttp.ClientSession(headers={'User-Agent': 'Mozilla/5.0 (compatible; DollarClassicsFeedBot/1.0)'}) as s:
        res = await asyncio.gather(*[one(s, sem, k) for k in keys])
    rows = []
    for k, j, h in res:
        if not j: continue
        o = j.get('offers') or {}; o = o[0] if isinstance(o, list) else o
        price = float(o.get('price') or 0)
        im = j.get('image') or []; im = [im] if isinstance(im, str) else im
        im += re.findall(r'data-src="([^"]*pe56d[^"]*)"', (re.search(r'slideshow-block(.*?)media-and-details|slideshow-block(.{0,20000})', h, re.S) or [''])[0]) if len(im) < 4 else []
        im = list(dict.fromkeys(full(u) for u in im))
        if price <= 0 or len(im) < 4 or 'OutOfStock' in str(o.get('availability')):
            print('SKIP', k, price, len(im), o.get('availability')); continue
        t = clean(j['name'])
        rows.append(dict(id=k, title=t[:150], description=clean(j.get('description'))[:4900] or t, link='https://dollarclassics.com/b/' + k, image_link=im[0],
            availability='in_stock', price='%.2f %s' % (price, o.get('priceCurrency') or 'USD'), condition='new', brand='Dollar Classics', identifier_exists='no',
            google_product_category='784', product_type='Books > eBooks > Top 200', is_bundle='no', additional_image_link=','.join(im[1:11])))
    rows = rows[:200]
    old = list(csv.DictReader(open(FEED, encoding='utf8'), delimiter='\t', quoting=csv.QUOTE_NONE))
    cols = [c for c in old[0] if c and c != 'additional_image_link'] + ['additional_image_link']
    top = {r['id'] for r in rows}
    out = rows + [r for r in old if r['id'] not in top]
    raw = 'https://raw.githubusercontent.com/'
    with open(FEED, 'w', encoding='utf8') as f:
        f.write('\t'.join(cols) + '\n')
        for r in out:
            if r['image_link'].startswith(raw): r['image_link'] = 'https://books.dollarclassics.com/' + r['image_link'].split('/main/')[1]
            f.write('\t'.join((r.get(c) or '').replace('\t', ' ').replace('\n', ' ') for c in cols) + '\n')
    print('TOP', len(rows), 'TOTAL', len(out))
asyncio.run(main())
