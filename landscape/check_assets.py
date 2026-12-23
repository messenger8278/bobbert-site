"""Validate generated report pages and their resilient theme dependencies offline."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
REPORTS = PUBLIC / "landscape-reports"
EXPECTED = [
    "/landscape-reports/labs-theme-fallback.css",
    "/landscape-reports/theme-fallback.js",
    "/shared/labs-theme.css",
    "/landscape-reports/reports.css",
]

class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("link", "script", "img"):
            url = attrs.get("href") or attrs.get("src")
            if url:
                self.paths.append(urlsplit(url).path)

if not (REPORTS / "digimountains.png").is_file() or not (REPORTS / "labs-banner.css").is_file():
    raise SystemExit("Missing shared banner assets")
if '@import url("labs-banner.css")' not in (REPORTS / "labs-theme-fallback.css").read_text(encoding="utf-8") or 'url("digimountains.png")' not in (REPORTS / "labs-banner.css").read_text(encoding="utf-8"):
    raise SystemExit("Missing canonical banner reference")

for page in sorted(REPORTS.rglob("index.html")):
    source = page.read_text(encoding="utf-8")
    if any(marker in source for marker in ("<<<<<<< HEAD", "\n=======", ">>>>>>> ")):
        raise SystemExit(f"Unresolved conflict in {page}")
    if 'class="brand-logo rbia-wordmark"' not in source or 'am2-logo.png' in source:
        raise SystemExit(f"Incorrect RBIA wordmark: {page}")
    admin_page = page.parent == REPORTS / "admin"
    reports_current = ' aria-current="page"' if page == REPORTS / "index.html" else ""
    admin_current = ' aria-current="page"' if admin_page else ""
    for nav_url, nav_label, current in (("/landscape-reports/", "Reports", reports_current), ("/landscape-reports/admin/", "Admin", admin_current)):
        if source.count(f'<a class="report-nav-button" href="{nav_url}"{current}>{nav_label}</a>') != 1:
            raise SystemExit(f"Missing or duplicated {nav_label} navigation: {page}")
    if '>Labs home</a>' in source or (admin_page and '>All reports</a>' in source):
        raise SystemExit(f"Obsolete report navigation: {page}")
    parsed = Assets()
    parsed.feed(source)
    if any(parsed.paths.count(path) != 1 for path in EXPECTED):
        raise SystemExit(f"Missing or duplicated theme dependency: {page}")
    if [parsed.paths.index(path) for path in EXPECTED] != sorted(parsed.paths.index(path) for path in EXPECTED):
        raise SystemExit(f"Incorrect theme dependency order: {page}")
    for asset in parsed.paths:
        if asset.startswith("/landscape-reports/") and not (PUBLIC / asset.lstrip("/")).is_file():
            raise SystemExit(f"Missing local asset {asset} in {page}")
    for asset in ("/am2/theme.js", "/landscape-reports/rbia-mark.svg"):
        if parsed.paths.count(asset) != 1:
            raise SystemExit(f"Missing branding asset {asset} in {page}")
print("Landscape report theme dependencies and local assets verified.")
