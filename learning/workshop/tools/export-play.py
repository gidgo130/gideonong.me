"""export-play.py — export a module's marimo notebook as its "Play with the code" page.

    python learning/workshop/tools/export-play.py <slug>            export, then apply the tweaks
    python learning/workshop/tools/export-play.py <slug> --patch    re-apply the tweaks to the existing page

Reads   learning/workshop/modules/<slug>/notebook.py
Writes  learning/fits/<slug>/play/index.html   (ONE file, --single-file: marimo's editor is
        loaded from jsDelivr, version-pinned, like Pyodide; the folder is wiped first)

marimo regenerates index.html on every export, so the tweaks the site needs are applied
here, after the export, not by hand:
  * <meta name="robots" content="noindex">  (permanent on every /learning page; never remove)
  * the trailing-slash fix used by every /learning page (…/play → …/play/), so its URL
    matches the rest of /learning
  * the page title and description
  * the link-preview tags (Open Graph + Twitter card), like every /learning page: the module's
    card, og:url …/fits/<slug>/play/
  * three baked-in marimo settings: cells run on load, AI panels off, theme follows the OS

Needs marimo and uv in the same Python (python -m pip install marimo uv). On this machine
that Python is  %LOCALAPPDATA%\\Python\\pythoncore-3.14-64\\python.exe  (not `python`).
The page runs Python in the browser through Pyodide, which is fetched from a CDN on first
load; it only works over HTTP, never from file:.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # tools → workshop → learning → repo
NOINDEX = (
    '    <!-- /learning is unlisted on purpose: noindex is permanent (CLAUDE.md -> /learning). -->\n'
    '    <meta name="robots" content="noindex">\n'
)
DESCRIPTION = "The module's Python, editable and runnable in the browser (marimo + Pyodide)."
OG_START, OG_END = "    <!-- link preview (Open Graph / Twitter), static: scrapers don't run JS -->\n", "    <!-- /link preview -->\n"


def og_block(slug: str, title: str) -> str:
    """The same tag set as the module page, for the play page's own URL."""
    base = title.split(" · ")[0]
    esc = lambda s: s.replace("&", "&amp;").replace('"', "&quot;")
    tags = [("property", "og:type", "website"), ("property", "og:site_name", "Gideon A. Ong"), ("property", "og:locale", "en_US"),
            ("property", "og:title", f"{title} · Reading Your Fits"), ("property", "og:description", DESCRIPTION),
            ("property", "og:url", f"https://gideonong.me/learning/fits/{slug}/play/"),
            ("property", "og:image", f"https://gideonong.me/learning/assets/og/{slug}.png"),
            ("property", "og:image:width", "1200"), ("property", "og:image:height", "630"),
            ("property", "og:image:alt", f"{base}: a plot from the module beside its title, on lab-notebook paper."),
            ("name", "twitter:card", "summary_large_image")]
    return OG_START + "".join(f'    <meta {k}="{n}" content="{esc(v)}">\n' for k, n, v in tags) + OG_END


SLASH_FIX = (
    '    <script>\n'
    '      /* Relative links need a trailing slash on folder URLs (…/play/). Add it if missing. */\n'
    '      (function () {\n'
    '        var p = location.pathname;\n'
    '        if (/^https?:$/.test(location.protocol) && !/\\/$/.test(p) && !/\\.[a-z0-9]+$/i.test(p)) {\n'
    '          location.replace(p + "/" + location.search + location.hash);\n'
    '        }\n'
    '      })();\n'
    '    </script>\n'
)

ICON = (
    '    <link rel="icon" href="../../../assets/icon-fits.svg" type="image/svg+xml">\n'
    '    <script>\n'
    '      /* marimo swaps the tab icon for its own run states; keep the site\'s. */\n'
    '      (function () {\n'
    '        var link = document.querySelector(\'link[rel="icon"]\'), href = link.getAttribute("href");\n'
    '        new MutationObserver(function () {\n'
    '          if (link.getAttribute("href") !== href) link.setAttribute("href", href);\n'
    '        }).observe(link, { attributes: true, attributeFilter: ["href"] });\n'
    '      })();\n'
    '    </script>\n'
)


def tweak_head(html: str, slug: str, title: str) -> str:
    """noindex, the link-preview tags and the slash fix after <meta charset>, plus tab icon, title and description.
    Idempotent: a page that already carries them (a --patch run) gets them replaced."""
    html = re.sub(r"[ \t]*<!-- /learning is unlisted on purpose[^\n]*\n[ \t]*<meta name=\"robots\" content=\"noindex\">\n", "", html, count=1)
    html = re.sub(re.escape(OG_START) + r"[\s\S]*?" + re.escape(OG_END), "", html, count=1)
    html = html.replace(SLASH_FIX, "", 1)
    html, n = re.subn(r'(\s*<meta charset="utf-8" />\n)', lambda m: m.group(1) + NOINDEX + og_block(slug, title) + SLASH_FIX, html, count=1)
    if n != 1:
        raise SystemExit("could not find <meta charset> in index.html; marimo's template changed")
    # The site's own tab icon in place of marimo's, and no home-screen icon (the other pages have none).
    html = html.replace(ICON[ICON.index("    <script>"):], "", 1)
    html, n = re.subn(r'[ \t]*<link rel="icon"[^>]*>\n', lambda m: ICON, html)
    if n != 1:
        raise SystemExit(f"expected exactly one tab icon in index.html, found {n}; marimo's template changed")
    html = re.sub(r'[ \t]*<link rel="apple-touch-icon"[^>]*>\n', "", html)
    html = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", html, count=1)
    html = re.sub(r'<meta name="description" content="[^"]*" />', f'<meta name="description" content="{DESCRIPTION}" />', html, count=1)
    return html


def patch(slug: str) -> int:
    notebook = ROOT / "learning" / "workshop" / "modules" / slug / "notebook.py"
    page = ROOT / "learning" / "fits" / slug / "play" / "index.html"
    if not page.is_file():
        print(f"No play page at {page}; export it first")
        return 1
    title = re.search(r'app_title="([^"]+)"', notebook.read_text(encoding="utf-8"))
    title = title.group(1) if title else f"{slug} · play with the code"
    page.write_text(tweak_head(page.read_text(encoding="utf-8"), slug, title), encoding="utf-8", newline="\n")
    print(f"Patched {page.relative_to(ROOT)}: noindex, link-preview tags, slash fix, tab icon, title, description")
    return 0


def main(slug: str) -> int:
    notebook = ROOT / "learning" / "workshop" / "modules" / slug / "notebook.py"
    out = ROOT / "learning" / "fits" / slug / "play"
    if not notebook.is_file():
        print(f"No notebook at {notebook}")
        return 1
    if not (ROOT / "learning" / "fits" / slug / "index.html").is_file():
        print(f"No module page at learning/fits/{slug}/ — make the module first")
        return 1

    title = re.search(r'app_title="([^"]+)"', notebook.read_text(encoding="utf-8"))
    title = title.group(1) if title else f"{slug} · play with the code"

    if out.exists():
        shutil.rmtree(out)          # also clears the 480-file assets/ of a pre-single-file export
    out.mkdir()
    page = out / "index.html"

    # marimo shells out to `uv`; make sure the one next to this interpreter is found.
    env = dict(os.environ)
    scripts = Path(sys.executable).parent / ("Scripts" if os.name == "nt" else "")
    env["PATH"] = str(scripts) + os.pathsep + env.get("PATH", "")
    cmd = [sys.executable, "-m", "marimo", "export", "html-wasm", str(notebook),
           "-o", str(page), "--mode", "edit", "--single-file", "--force"]
    print(" ".join(cmd))
    subprocess.run(cmd, check=True, env=env)

    html = page.read_text(encoding="utf-8")
    if "cdn.jsdelivr.net/npm/@marimo-team/frontend@" not in html:
        raise SystemExit("expected the editor assets to come from jsDelivr; did --single-file change?")
    if "robots" in html:
        raise SystemExit("index.html already has a robots tag; check the export")
    html = tweak_head(html, slug, title)
    # marimo's WASM export bakes its own defaults into __MARIMO_MOUNT_CONFIG__ and ignores the
    # user/project config except for `display`. Three of those defaults are wrong for a public
    # teaching page, so fix them in the baked JSON (each one must be found exactly once).
    for old, new in (
        ('"auto_instantiate": false', '"auto_instantiate": true'),   # run every cell on load (0.25 default: off)
        ('"ai": {"allow_provider_config": true, "custom_providers": {}, "enabled": true',
         '"ai": {"allow_provider_config": false, "custom_providers": {}, "enabled": false'),  # no AI panels
        ('"theme": "light"', '"theme": "system"'),                    # follow the OS, like a phone expects
    ):
        if html.count(old) != 1:
            raise SystemExit(f"expected exactly one {old!r} in index.html; marimo's config layout changed")
        html = html.replace(old, new)
    page.write_text(html, encoding="utf-8", newline="\n")

    stray = [p.name for p in out.iterdir() if p != page]
    if stray:
        raise SystemExit(f"the export left extra files next to index.html: {stray}")
    # ASCII only: the Windows console may be cp1252.
    print(f"\nWrote {page.relative_to(ROOT)}: {page.stat().st_size / 1e3:.0f} KB, one file (noindex added)")
    print(f"Check it over HTTP, e.g. Live Server: /learning/fits/{slug}/play/")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        sys.exit(2)
    sys.exit(patch(args[0]) if "--patch" in sys.argv else main(args[0]))
