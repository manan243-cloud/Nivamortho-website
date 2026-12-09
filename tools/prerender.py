"""Rebuild the pre-rendered snapshot in every page of nivamortho.com.

Each page holds two copies of its content:
  1. <template id="dc-src"> ... </template>  -- the SOURCE. Edit text and layout here.
  2. <div id="dc-prerender"> ... </div>       -- a snapshot for search engines. Never edit by hand.

After any edit to a page's source, run this from the repo root:

    python3 tools/prerender.py            # all pages
    python3 tools/prerender.py index.html # just some pages

It also accepts raw pages straight from the Claude Design export (with a bare <x-dc> block)
and pre-renders them. Needs Python Playwright and Google Chrome (/usr/bin/google-chrome).
React comes from tools/react-bundle.js, so no internet access is needed.
"""
import asyncio, os, re, sys, subprocess, tempfile, shutil, time
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REACT = os.path.join(ROOT, 'tools', 'react-bundle.js')
CHROME = '/usr/bin/google-chrome'
PORT = 8791

SWAP_JS = """<script id="dc-prerender-swap">(function(){var t=document.getElementById('dc-src');if(t){document.body.appendChild(document.importNode(t.content,true));t.remove();}
var done=false;function swap(){if(done)return;var r=document.getElementById('dc-root');if(r&&r.childElementCount){done=true;var p=document.getElementById('dc-prerender');if(p)p.remove();document.querySelectorAll('[data-prerender]').forEach(function(e){e.remove()});mo.disconnect();}}
var mo=new MutationObserver(swap);mo.observe(document.documentElement,{childList:true,subtree:true});})();</script>"""


def unwrap(html):
    """Turn a pre-rendered page back into the raw export page (bare <x-dc> block)."""
    if '<template id="dc-src">' not in html:
        return html
    head_end = html.index('</head>')
    head = html[:head_end]
    head = re.sub(r'\n?<(style|title|script|template)\b[^>]*\sdata-prerender=""[^>]*>.*?</\1>', '', head, flags=re.S)
    head = re.sub(r'\n?<(?:link|meta)\b[^>]*\sdata-prerender=""[^>]*>', '', head)
    html = head + html[head_end:]
    a = html.index('<div id="dc-prerender">')
    t0 = html.index('<template id="dc-src">', a)
    x0 = t0 + len('<template id="dc-src">')
    x1 = html.rindex('</x-dc>') + len('</x-dc>')
    t1 = html.index('</template>', x1) + len('</template>')
    s1 = html.index('</script>', html.index('<script id="dc-prerender-swap">', t1)) + len('</script>')
    return html[:a] + html[x0:x1] + html[s1:]


def wrap(raw, head_html, body_html):
    m = re.search(r'<x-dc(?:\s[^>]*)?>.*</x-dc>', raw, re.S)
    if not m:
        raise ValueError('no <x-dc> block')
    out = raw[:m.start()] + '<div id="dc-prerender">' + body_html + '</div>\n<template id="dc-src">' + m.group(0) + '</template>\n' + SWAP_JS + raw[m.end():]
    # The export writes a bare <html>; declare the page language for search engines and screen readers.
    out = re.sub(r'<html(?![^>]*\blang=)', '<html lang="en"', out, count=1)
    return out.replace('</head>', head_html + '\n</head>', 1)


async def capture(pages, workdir):
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--directory', workdir],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    support = open(os.path.join(ROOT, 'support.js'), encoding='utf-8').read()
    support_nosri = support.replace('      if (integrity) {\n        s.integrity = integrity;', '      if (false) {\n        s.integrity = integrity;', 1)
    results = {}
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME)
            for name in pages:
                ctx = await b.new_context(viewport={'width': 1440, 'height': 900})
                pg = await ctx.new_page()

                async def ext(route):
                    u = route.request.url
                    if 'unpkg.com/react-dom' in u:
                        await route.fulfill(body='/* bundled in react */', content_type='text/javascript')
                    elif 'unpkg.com/react@' in u:
                        await route.fulfill(path=REACT, content_type='text/javascript')
                    else:
                        await route.abort()
                await pg.route('https://**/*', ext)
                await pg.route('**/support.js', lambda r: r.fulfill(body=support_nosri, content_type='text/javascript'))
                await pg.add_init_script("document.addEventListener('readystatechange',()=>{if(!window.__hb)window.__hb=[...document.head.children]});")
                errs = []
                pg.on('pageerror', lambda e: errs.append(str(e)))
                await pg.goto(f'http://localhost:{PORT}/{name}', wait_until='networkidle')
                await pg.wait_for_function("document.getElementById('dc-root') && document.getElementById('dc-root').childElementCount>0", timeout=20000)
                await pg.wait_for_timeout(1500)
                res = await pg.evaluate("""()=>{
                  const before=new Set(window.__hb||[]);
                  const added=[...document.head.children].filter(e=>!before.has(e) && !(e.tagName==='SCRIPT' && /unpkg|react/.test(e.src||'')));
                  return {head: added.map(e=>{const c=e.cloneNode(true);c.setAttribute('data-prerender','');return c.outerHTML}).join('\\n'),
                          body: document.getElementById('dc-root').innerHTML};
                }""")
                if re.search(r'\{\{[^}]*\}\}', res['body']):
                    raise RuntimeError(f'{name}: snapshot still has {{ }} placeholders')
                results[name] = res
                print(f'{name}: ok' + (f'  (page errors: {errs[:1]})' if errs else ''))
                await ctx.close()
            await b.close()
    finally:
        srv.terminate()
    return results


def main():
    pages = sys.argv[1:] or sorted(f for f in os.listdir(ROOT) if f.endswith('.html'))
    work = tempfile.mkdtemp()
    try:
        for f in os.listdir(ROOT):
            if f.endswith(('.js',)) or f == 'assets':
                src = os.path.join(ROOT, f)
                (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(work, f))
        raws = {}
        for name in pages:
            raws[name] = unwrap(open(os.path.join(ROOT, name), encoding='utf-8').read())
            open(os.path.join(work, name), 'w', encoding='utf-8').write(raws[name])
        results = asyncio.run(capture(pages, work))
        for name in pages:
            open(os.path.join(ROOT, name), 'w', encoding='utf-8').write(wrap(raws[name], results[name]['head'], results[name]['body']))
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    main()
