"""Build one page per surgeon (dr-<slug>.html) from surgeon.html, so each profile has its own
address, title, Google description and link preview.

surgeon.html stays the single source (it is the design's "Nivam Surgeon" page). Run this after
editing surgeon.html or after a re-export from Claude Design, then run tools/prerender.py:

    python3 tools/surgeon-pages.py
    python3 tools/prerender.py

It also points the surgeon links on every other page at the new addresses, and writes a
link-preview picture for each surgeon (assets/share-dr-<slug>.jpg). Old surgeon.html?s=<slug>
links are redirected in netlify.toml.
"""
import html, json, os, re, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import importlib.util
spec = importlib.util.spec_from_file_location('prerender', os.path.join(ROOT, 'tools', 'prerender.py'))
prerender = importlib.util.module_from_spec(spec); spec.loader.exec_module(prerender)

BASE = 'https://nivamortho.com/'
OLD_LINK = "'surgeon.html?s=' + "
NEW_LINK = "'dr-' + "


def slug_of(name):
    return re.sub(r'^-|-$', '', re.sub(r'[^a-z]+', '-', re.sub(r'^Dr\.\s*', '', name).lower()))


def must_sub(pattern, repl, text, what):
    new, n = re.subn(pattern, repl, text, count=1)
    if not n:
        raise SystemExit(f'surgeon-pages: could not find {what} in surgeon.html; update this tool')
    return new


def esc(s):
    return html.escape(s, quote=True)


def share_image(slug, crop):
    """1200x630 preview: the surgeon's photo, face-centred, beside the Nivam logo on paper."""
    out = os.path.join(ROOT, 'assets', f'share-dr-{slug}.jpg')
    photo = Image.open(os.path.join(ROOT, 'assets', 'surgeons', f'{slug}.webp')).convert('RGB')
    w, h = photo.size
    eye, chin, x = crop
    side = min(w, int((chin - eye) * h * 3.2))
    cx, cy = int(x * w), int(((eye + chin) / 2) * h)
    left = max(0, min(w - side, cx - side // 2)); top = max(0, min(h - side, cy - side // 2))
    face = photo.crop((left, top, left + side, top + side)).resize((630, 630), Image.LANCZOS)
    card = Image.new('RGB', (1200, 630), (239, 236, 226))
    card.paste(face, (0, 0))
    logo = Image.open(os.path.join(ROOT, 'assets', 'nivam-logo-blue.png')).convert('RGBA')
    logo.thumbnail((440, 180), Image.LANCZOS)
    card.paste(logo, (630 + (570 - logo.width) // 2, (630 - logo.height) // 2), logo)
    card.save(out, quality=85)


def main():
    src_path = os.path.join(ROOT, 'surgeon.html')
    raw = prerender.unwrap(open(src_path, encoding='utf-8').read())
    surgeons = re.findall(r'\["(Dr\. [^"]+)", \[[^\]]*\], "([^"]+)"\]', raw)
    if len(surgeons) < 2:
        raise SystemExit('surgeon-pages: surgeon list not found in surgeon.html')
    crops = {k: [float(v) for v in vals.split(',')] for k, vals in re.findall(r"'([a-z-]+)':\[([\d.,]+)\]", raw)}

    # Links between surgeon pages (previous / next) go to the new addresses.
    base = raw.replace("return 'surgeon.html?s=' + this.slugOf(n);", "return 'dr-' + this.slugOf(n);")
    if "return 'dr-' + this.slugOf(n);" not in base:
        raise SystemExit('surgeon-pages: could not find href() in surgeon.html; update this tool')
    # Each page shows its own surgeon and ignores any ?s= in the address.
    base = must_sub(r"this\.sync\(\); this\.readSlug\(\);", "this.sync();", base, 'readSlug call')

    made = []
    for name, short in surgeons:
        slug = slug_of(name)
        page = 'dr-' + slug
        url = BASE + page
        title = f'{name} | Orthopaedic Surgeon in Mumbai | Nivam Ortho'
        p = must_sub(r"state = \{ wide: true, menuOpen: false, slug: '[^']*' \}",
                     f"state = {{ wide: true, menuOpen: false, slug: '{slug}' }}", base, 'state')
        p = must_sub(r'<title>.*?</title>', f'<title>{esc(title)}</title>', p, 'title')
        p = must_sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(short)}">', p, 'description')
        person = {'@context': 'https://schema.org', '@type': 'Person', 'name': name,
                  'jobTitle': 'Orthopaedic Surgeon', 'url': url,
                  'image': BASE + f'assets/surgeons/{slug}.webp', 'description': short,
                  'worksFor': {'@id': BASE + '#organization'}}
        tags = '\n'.join([
            f'<link rel="canonical" href="{url}">',
            '<meta property="og:type" content="profile">',
            '<meta property="og:site_name" content="Nivam Ortho">',
            '<meta property="og:locale" content="en_IN">',
            f'<meta property="og:url" content="{url}">',
            f'<meta property="og:title" content="{esc(title)}">',
            f'<meta property="og:description" content="{esc(short)}">',
            f'<meta property="og:image" content="{BASE}assets/share-dr-{slug}.jpg">',
            '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
            '<meta name="twitter:card" content="summary_large_image">',
            '<script type="application/ld+json">' + json.dumps(person, ensure_ascii=False) + '</script>'])
        p = must_sub(r'(<meta name="description" content="[^"]*">)', lambda m: m.group(1) + '\n' + tags, p, 'description tag')
        open(os.path.join(ROOT, page + '.html'), 'w', encoding='utf-8').write(p)
        if slug in crops:
            share_image(slug, crops[slug])
        made.append(page)

    # Surgeon links on the other pages.
    for f in sorted(os.listdir(ROOT)):
        if not f.endswith('.html') or f == 'surgeon.html' or f.startswith('dr-'):
            continue
        path = os.path.join(ROOT, f)
        s = open(path, encoding='utf-8').read()
        if OLD_LINK in s:
            open(path, 'w', encoding='utf-8').write(s.replace(OLD_LINK, NEW_LINK))
            print(f'{f}: surgeon links updated')
    print('made:', ', '.join(made))


if __name__ == '__main__':
    main()
