# nivamortho.com — how to change this site

Public website for Nivam Ortho. Plain static pages, hosted on Netlify (site `cheery-gumption-e3d407`).
**Every push to `main` goes live within a minute.** The repo is public.

## Rules
- Show the owner (Dr Manan Shah) exactly what will change and wait for his "go" in chat before pushing to `main`.
- Never put passwords, keys, patient data or personal emails in this repo.
- Facts (surgeons, centres, hours, numbers, wording rules) come from the **Nivam Ortho Facts** doc. Never invent details.
- Look and feel: the **web & screen** track of the **Nivam Ortho Design System** (Marcellus headings, DM Sans body, paper neutrals, one rust `#B03A18` primary action, flat, pill buttons, no emoji).
- Keep user-supplied copy verbatim. STARR Knee™ always with ™.

## How each page is built
Every `*.html` page holds its content twice:
1. `<template id="dc-src"> … </template>` — **the source.** Edit text and layout here only.
2. `<div id="dc-prerender"> … </div>` — a snapshot for search engines. **Never edit by hand.**

After changing any page's source, rebuild the snapshots:

```
python3 tools/prerender.py              # all pages
python3 tools/prerender.py index.html   # one page
```

It fails loudly if a snapshot is left with `{{ }}` placeholders. Needs Python Playwright and Chrome; React comes from `tools/react-bundle.js`, so no internet is needed. If the tool can't run in your session, say so rather than pushing a page whose snapshot doesn't match its source.

## Copy changes (text, hours, names, numbers)
1. Edit the text inside `<template id="dc-src">` of the page(s).
2. Run `tools/prerender.py` on those pages.
3. Check the new text appears in `#dc-prerender` and nothing else changed (`git diff`).
4. Show the owner, get "go", commit, push to `main`.

## Design changes (layout, colours, sections, new pages)
These are fine to make here: the template is ordinary HTML with inline styles, `{{ }}` bindings, `sc-if`/`sc-for` and a `<script type="text/x-dc">` logic class.
- Follow the design system's web track; reuse existing sections as patterns.
- For a new page: copy the closest existing page, change its content, add it to the nav/footer on every page, then pre-render all pages.
- Before pushing, render the page in headless Chrome and look at a screenshot at desktop (1440px) and phone (390px) widths.

## Keep the design project in step
The pages were exported from the Claude Design project **"Brand website starter"** (its `site/` folder; source pages are `Nivam *.dc.html`, Homepage B → `index.html`). When you change a page here, make the same edit to its `.dc.html` there, so a future re-export doesn't undo it. A re-export replaces the pages here; then run `tools/surgeon-pages.py`, then `tools/prerender.py` on all of them.

## Other notes
- Forms post to Formspree (`nivam-forms.js`); there is no file upload.
- Surgeon profiles: `surgeon.html` is the single source (the design's "Nivam Surgeon" page). `python3 tools/surgeon-pages.py` builds one page per surgeon from it (`dr-<slug>.html`, served as `/dr-<slug>`, with its own title, description, canonical URL, link preview and `share-dr-<slug>.jpg`), and points the surgeon links on other pages at them. Run it after editing `surgeon.html` or after a re-export, then `tools/prerender.py`. Never edit `dr-*.html` by hand. Old `surgeon.html?s=<slug>` links redirect in `netlify.toml`; add a redirect and a sitemap entry if a surgeon is added.
- SEO files: `robots.txt` and `sitemap.xml` (add new public pages to it). Each page's `<helmet>` carries its canonical URL and link-preview tags; keep them when copying a page.
- Old versions: every deploy is kept in Netlify and every change in git history.
