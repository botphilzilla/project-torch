"""Copy official award-show logos (data/award_logos.csv) into site/awlogos/.
Some sites only serve their logo to their own pages, so we send their own page as the referer.
The site shows the copy, and falls back to the show's favicon if a file is missing."""
import csv, os, urllib.request
OUT = 'site/awlogos'
os.makedirs(OUT, exist_ok=True)
for r in csv.DictReader(open('data/award_logos.csv')):
    dst = os.path.join(OUT, r['file'])
    if os.path.exists(dst) and os.path.getsize(dst) > 200:
        continue
    try:
        req = urllib.request.Request(r['url'], headers={'User-Agent': 'Mozilla/5.0 (TORCH charts)', 'Referer': r.get('referer') or r['url']})
        b = urllib.request.urlopen(req, timeout=30).read()
        if b[:4] in (b'\x89PNG', b'GIF8') or b[:3] == b'\xff\xd8\xff' or b[:4] == b'RIFF' or b'<svg' in b[:300]:
            open(dst, 'wb').write(b); print('saved', r['show'], len(b))
        else:
            print('not an image', r['show'])
    except Exception as e:
        print('failed', r['show'], e)
