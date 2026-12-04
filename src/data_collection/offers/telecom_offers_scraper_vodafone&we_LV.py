"""
Telecom offers scraper: WE (Home + Mobile) and Vodafone Egypt.

FIXED VERSION - changes vs. the previous script:
    * JSON never contains NaN (valid JSON for every parser); empty values are null.
    * validity_days is filled for annual plans (365) and monthly plans (30).
    * Offer titles are unique (price / speed label added when two offers share a title).
    * Only te.eg / www.te.eg pages are crawled (no look-alike domains).
    * Vodafone requests are retried; one scraper failing no longer loses the others.

Pipeline:
    1. WE Home    -> crawl /personal/home, parse plan cards      -> we_home_all_offers.json
    2. WE Mobile  -> crawl mobile pages, tokenize + split cards
    3. Vodafone   -> mobile bundles + home DSL                   -> vodafone_offers.json
    4. Merge all three (same 13-column schema)                   -> we & vodafone_offers_all_offers.json
"""

# =============================================================================
# 1) Imports
# =============================================================================
import re
import sys
import json
import time
from datetime import datetime
from collections import deque, Counter
from functools import partial
from urllib.parse import urljoin, urlparse, parse_qs, urldefrag

import requests
import pandas as pd
from bs4 import BeautifulSoup, NavigableString, Comment, Tag

# UTF-8 console output so Arabic text prints correctly on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# =============================================================================
# 2) Shared settings, schema and helpers
# =============================================================================
BASE = "https://www.te.eg"
WE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "ar,en;q=0.8",
}
VODAFONE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
}

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

SCHEMA_COLUMNS = [
    "provider_name", "offer_title", "offer_type", "price_egp",
    "quota_amount", "quota_unit", "speed_limit", "speed_unit",
    "validity_days", "auto_renewal", "offer_description",
    "terms_conditions", "availability", "target_customer",
    "scraped_at", "source_url",
]
REQUIRED = ["provider_name", "offer_title", "offer_type", "price_egp", "scraped_at", "source_url"]
DROP_COLUMNS = ["terms_conditions", "availability", "auto_renewal"]

SKIP_EXT = (".pdf", ".jpg", ".jpeg", ".png", ".svg", ".webp", ".css", ".js", ".zip", ".mp4")

session = requests.Session()
session.headers.update(WE_HEADERS)


def to_num(text):
    """'١٬٢٠٠ جنيه' -> 1200.0 (None if there is no number)."""
    if not text:
        return None
    text = str(text).translate(AR_DIGITS).replace(",", "").replace("٬", "")
    m = re.search(r"\d+(?:\.\d+)?", text)
    return float(m.group()) if m else None


def normalize_text(text):
    return " ".join(str(text).translate(AR_DIGITS).split())


def get_html(url, retries=2, encoding=None):
    print(f"Scraping: {url}")
    last = None
    for i in range(retries + 1):
        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            if encoding:
                r.encoding = encoding
            return r.text
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def to_schema(raw):
    """Force a raw dict into the fixed schema (column order + types)."""
    def as_float(x):
        return float(x) if x is not None else None

    validity = raw.get("validity_days")
    if validity is not None:
        validity = round(float(validity), 4)
        validity = int(validity) if validity == int(validity) else validity  # 0.125 day = 3 hours stays as is

    rec = {
        "provider_name": raw.get("provider_name"),
        "offer_title": raw.get("offer_title"),
        "offer_type": raw.get("offer_type"),
        "price_egp": as_float(raw.get("price_egp")),
        "quota_amount": as_float(raw.get("quota_amount")),
        "quota_unit": raw.get("quota_unit"),
        "speed_limit": as_float(raw.get("speed_limit")),
        "speed_unit": raw.get("speed_unit"),
        "validity_days": validity,
        "auto_renewal": raw.get("auto_renewal"),
        "offer_description": raw.get("offer_description") or None,
        "terms_conditions": raw.get("terms_conditions") or None,
        "availability": raw.get("availability"),
        "target_customer": raw.get("target_customer"),
        "scraped_at": raw.get("scraped_at"),
        "source_url": raw.get("source_url"),
    }
    return {col: rec[col] for col in SCHEMA_COLUMNS}


def validate(offers):
    problems = []
    for i, o in enumerate(offers):
        if list(o.keys()) != SCHEMA_COLUMNS:
            problems.append(f"Row {i}: columns or their order differ")
        for col in REQUIRED:
            if o.get(col) in (None, ""):
                problems.append(f"Row {i}: column {col} is empty ({o.get('offer_title')})")
    return problems


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def _clean_value(v):
    """NaN / NaT / pandas NA -> None, integral floats stay as they are."""
    try:
        if v is None or (not isinstance(v, (str, bytes, list, dict)) and pd.isna(v)):
            return None
    except (TypeError, ValueError):
        pass
    return v


def save_json(records, path):
    """Writes strictly valid JSON (allow_nan=False makes any leftover NaN fail loudly)."""
    safe = [{k: _clean_value(v) for k, v in r.items()} for r in records]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(safe, f, ensure_ascii=False, indent=2, allow_nan=False)


def to_records(df):
    """DataFrame -> list of dicts with None instead of NaN and int validity_days (30, not 30.0)."""
    recs = []
    for row in df.astype(object).to_dict(orient="records"):
        row = {k: _clean_value(v) for k, v in row.items()}
        v = row.get("validity_days")
        if isinstance(v, float) and v == int(v):
            row["validity_days"] = int(v)
        recs.append(row)
    return recs


def make_titles_unique(rows):
    """Two different offers sharing one title get a distinguishing label.
    Tries: speed, price, speed + price, price + validity. Identical offers are left alone."""
    def fmt(x):
        return str(int(x)) if isinstance(x, float) and x == int(x) else str(x)

    def speed(r):
        return f"{fmt(r['speed_limit'])} {r['speed_unit'] or ''}".strip() if r.get("speed_limit") else ""

    def price(r):
        return f"{fmt(r['price_egp'])} EGP" if r.get("price_egp") is not None else ""

    options = [
        speed,
        price,
        lambda r: " - ".join(x for x in (speed(r), price(r)) if x),
        lambda r: " - ".join(x for x in (price(r), f"{fmt(r['validity_days'])} days" if r.get("validity_days") else "") if x),
    ]
    groups = {}
    for i, r in enumerate(rows):
        groups.setdefault((r["provider_name"], r["offer_type"], r["offer_title"]), []).append(i)
    for (_prov, _typ, title), idxs in groups.items():
        if len(idxs) < 2:
            continue
        for opt in options:
            labels = [opt(rows[i]) for i in idxs]
            if all(labels) and len(set(labels)) == len(labels):
                for i, lab in zip(idxs, labels):
                    rows[i]["offer_title"] = f"{title} ({lab})"
                break
    return rows


def build_df(offers):
    """Offers -> DataFrame with the fixed columns, minus the extra ones."""
    df = pd.DataFrame(offers, columns=SCHEMA_COLUMNS)
    return df.drop(columns=DROP_COLUMNS, errors="ignore")


# =============================================================================
# 3) Shared crawler (used by WE Home and WE Mobile)
# =============================================================================
def norm_path(path):
    """Strip /web/guest and /ar|/en so the same page isn't scraped twice."""
    path = re.sub(r"^/web/guest(?=/)", "", path)
    path = re.sub(r"^/(ar|en)(?=/)", "", path)
    return path.rstrip("/")


def url_key(url):
    p = urlparse(url)
    q = parse_qs(p.query)
    return (norm_path(p.path).lower(), q.get("filterBy", [""])[0].lower())


def is_valid_page(url, prefixes, skip_words):
    p = urlparse(url)
    if p.netloc and p.netloc.lower() not in ("te.eg", "www.te.eg"):
        return False
    path = norm_path(p.path).lower()
    if not any(path == pre or path.startswith(pre + "/") for pre in prefixes):
        return False
    if path.endswith(SKIP_EXT) or any(w in path for w in skip_words):
        return False
    return True


def discover_links(html, page_url, link_regex, is_valid, use_anchors=False):
    """Finds links in raw text (JSON/JS inside the page) and optionally in <a href>."""
    found = set()
    if use_anchors:
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.find_all("a", href=True):
            h = a["href"].strip()
            if h.startswith(("javascript", "mailto", "tel", "#")):
                continue
            found.add(urldefrag(urljoin(page_url, h))[0])
    raw = html.replace("&amp;", "&").replace("\\/", "/")
    for p in re.findall(link_regex, raw):
        found.add(urldefrag(urljoin(BASE, p.rstrip(",;")))[0])
    return {u for u in found if is_valid(u)}


def crawl(seeds, link_finder, max_pages, depth_limit, candidates=(), encoding=None):
    """BFS crawl. `candidates` are tried but never expanded; failures are skipped."""
    queue = deque((u, 0) for u in seeds)
    queue.extend((c, depth_limit) for c in candidates)
    seen, pages = set(), {}

    while queue and len(pages) < max_pages:
        url, depth = queue.popleft()
        key = url_key(url)
        if key in seen:
            continue
        seen.add(key)
        try:
            html = get_html(url, encoding=encoding)
        except Exception as e:
            print(f"✗ Failed: {url} ({e})")
            continue
        pages[url] = html
        if depth < depth_limit:
            for link in link_finder(html, url):
                if url_key(link) not in seen:
                    queue.append((link, depth + 1))
        time.sleep(1)
    return pages


# =============================================================================
# 4) Shared run helpers (parse pages -> dedupe -> report -> DataFrame)
# =============================================================================
def parse_pages(pages, parse_page, group_of):
    """Runs `parse_page(html, url)` on every page. Returns (offers, report DataFrame)."""
    offers, report = [], []
    for url, html in pages.items():
        rows = parse_page(html, url)
        offers.extend(rows)
        report.append({"url": url, "group": group_of(url), "cards_found": len(rows)})
        if rows:
            print(f"✓ {len(rows):>2} offers [{group_of(url)}] <- {url}")
    return offers, pd.DataFrame(report)


def dedupe(offers, key_fn, require_price=False):
    unique = {}
    for o in offers:
        unique.setdefault(key_fn(o), o)
    result = list(unique.values())
    return [o for o in result if o["price_egp"]] if require_price else result


def print_summary(offers, report, group_title):
    problems = validate(offers)
    print("\n" + "=" * 50)
    print(f"Done! Total offers: {len(offers)}")
    if problems:
        print(f"Schema warnings ({len(problems)}):")
        for p in problems[:15]:
            print("  -", p)

    print(f"\n--- Summary by {group_title} ---")
    print(report.groupby("group")["cards_found"].sum().to_string())
    empty = report[report.cards_found == 0]
    if len(empty):
        print("\n--- Pages scraped but with no offers (review them) ---")
        print(empty.url.to_string(index=False))


# =============================================================================
# 5) WE Home scraper (Space / Sonic / Life)
# =============================================================================
HOME_PREFIXES = ("/personal/home",)
HOME_SKIP_WORDS = ("subscribe", "login", "register", "cart", "payment", "/qr/", "terms", "faq", "store")
HOME_LINK_RE = r"/(?:ar/|en/)?personal/home[^\"'\s<>\\)]*"
HOME_MAX_PAGES = 80
HOME_DEPTH = 3

HOME_SEEDS = [
    f"{BASE}/personal/home",
    f"{BASE}/ar/personal/home",
    f"{BASE}/personal/home/we-internet",
    f"{BASE}/personal/home/we-internet/we-space/super?filterBy=we-internet-space-super",
    f"{BASE}/ar/personal/home/we-internet/we-sonic",
    f"{BASE}/personal/home/we-internet/we-life",
    # Add any link that doesn't show up on its own here (e.g. the One Home page):
    # f"{BASE}/personal/home/one-home",
]
# Tried but not expanded from; failing is fine
HOME_CANDIDATES = (
    [f"{BASE}/personal/home/we-internet/we-space/{s}?filterBy=we-internet-space-{s}"
     for s in ["super", "mega", "ultra", "max", "elite"]]
    + [f"{BASE}/personal/home/we-internet/we-life?filterBy=we-life-{s}"
       for s in ["375", "570", "800", "1100", "1450", "1850", "2850"]]
)

FAMILY_NAMES = {
    "we-space": "WE Space", "we-sonic": "WE Sonic", "we-life": "WE Life",
    "one-home": "ONE Home", "we-one-home": "ONE Home",
}

CARD_SELECTORS = [
    "div.comparison_card",
    "div.choose_plan_card",
    "[class*='plan-card']", "[class*='package-card']", "[class*='offer-card']",
    "[class*='plan_card']", "[class*='package_card']",
]
CARD_PRICE_RE = r"\d[\d,٬.]*\s*(?:جنيه|EGP|ج\.م)"
HOME_QUOTA_RE = r"\d[\d,٬.]*\s*(?:جيجابايت|جيجا بايت|جيجا|GB|تيرابايت|تيرا|TB|ميجابايت|MB)"
HOME_NOISE = ["اشترك", "subscribe", "أضف للمقارنة", "add to compare", "remove", "حذف",
              "تفاصيل", "details", "egp", "جنيه / شهر", "شهر"]

is_home_page = partial(is_valid_page, prefixes=HOME_PREFIXES, skip_words=HOME_SKIP_WORDS)
find_home_links = lambda html, url: discover_links(html, url, HOME_LINK_RE, is_home_page)


def family_of(url):
    """Category name (WE Space / WE Sonic / ONE Home ...) from the URL."""
    segs = [s for s in norm_path(urlparse(url).path).split("/") if s]
    if "home" in segs:
        segs = segs[segs.index("home") + 1:]
    for s in list(reversed(segs)) + segs:
        if s in FAMILY_NAMES:
            return FAMILY_NAMES[s]
    slugs = [s for s in segs if s != "we-internet"]
    s = slugs[0] if slugs else (segs[0] if segs else "home")
    return s.replace("-", " ").title()


def infer_home_offer_type(url, text=""):
    path = norm_path(urlparse(url).path).lower()
    if "life" in path or "iptv" in text.lower():
        return "home_internet_and_iptv"
    if any(w in path for w in ("landline", "voice", "fixed", "one-home", "home-phone")):
        return "landline_bundle" if "internet" in path or "one-home" in path else "landline"
    if "internet" in path or "space" in path or "sonic" in path:
        return "home_internet"
    return "home_bundle"


def home_unit_of(text, default=None):
    t = text.lower()
    if "تيرا" in t or "tb" in t:
        return "TB"
    if "ميجابايت" in t or "ميجا بايت" in t or re.search(r"\bmb\b", t):
        return "MB"
    if "جيجا" in t or "gb" in t:
        return "GB"
    return default


def find_cards(soup):
    for sel in CARD_SELECTORS:
        cards = [el for el in soup.select(sel)
                 if re.search(CARD_PRICE_RE, normalize_text(el.get_text(" ", strip=True)), re.I)]
        # Drop large cards that contain other cards
        ids = {id(c) for c in cards}
        cards = [c for c in cards if not any(id(d) in ids for d in c.descendants if d is not c)]
        if cards:
            return cards
    return []


def parse_home_card(card, page_url):
    family = family_of(page_url)
    text = normalize_text(card.get_text(" ", strip=True))

    # --- Name ---
    info = card.select_one("div.choose_plan_card")
    data_info = info.get("data-info", "") if info else ""
    parts = [p.strip() for p in data_info.split(",")]
    slug = parts[1] if len(parts) > 1 else ""
    short = (slug.replace("we-internet-", "").replace("we-life-", "Life ")
                 .replace("-", " ").title().strip()) if slug else ""

    heading = next((t for t in (normalize_text(h.get_text(" ", strip=True))
                                for h in card.select("h1, h2, h3, h4, h5")) if t), None)

    # --- Price ---
    monthly_el = card.select_one("div.card_price:not(.card_price_2) span.card_price")
    yearly_el = card.select_one("div.card_price_2 span.card_price_2")
    price = to_num(monthly_el.get_text()) if monthly_el else None
    if price is None:
        m = re.search(r"(\d[\d,٬.]*)\s*(?:جنيه|EGP|ج\.م)", text, re.I)
        price = to_num(m.group(1)) if m else None
    yearly = to_num(yearly_el.get_text()) if yearly_el else None

    # --- Quota ---
    quota_el = card.select_one("div.default_title span")
    quota_text = quota_el.get_text(strip=True) if quota_el else ""
    if not quota_text:
        m = re.search(HOME_QUOTA_RE, text, re.I)
        quota_text = m.group(0) if m else ""
    quota = to_num(quota_text)
    q_unit = home_unit_of(quota_text) if quota_text else None

    # --- Speed ---
    speed, s_unit, speed_desc = None, None, ""
    m = re.search(r"(?:سرعة|تصل إل[يى]|speed)[^\d]{0,25}(\d+(?:\.\d+)?)\s*(ميجا|ميغا|ميجابيت|جيجا|جيجابيت|Mbps|Gbps)", text, re.I)
    if not m:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(ميجابت|ميجابيت|Mbps|Mb/s|جيجابيت|Gbps)", text, re.I)
    if m:
        speed = float(m.group(1))
        s_unit = "Gbps" if ("جيجا" in m.group(2) or "gbps" in m.group(2).lower()) else "Mbps"
        speed_desc = normalize_text(m.group(0))

    # --- Validity ---
    validity = None
    url_l = page_url.lower()
    m = re.search(r"(\d+)\s*(?:يوم|days?)", text, re.I)
    if m:
        validity = int(m.group(1))
    elif price and re.search(r"annual|yearly", url_l):
        validity = 365                       # annual plans (e.g. one-home-annually-7200mins)
    elif price and re.search(r"شهر|month", text, re.I):
        validity = 30
    elif price and "monthly" in url_l:
        validity = 30
    elif price and infer_home_offer_type(page_url, text) in ("home_internet", "home_internet_and_iptv"):
        validity = 30                        # WE home internet plans are monthly

    # --- Description (noise removed) ---
    all_texts = list(card.stripped_strings)
    start_idx = next((i for i, t in enumerate(all_texts) if "تصل" in t or "سرعة" in t), 0)
    clean_desc = [t.strip() for t in all_texts[start_idx:]
                  if t.strip() and not any(n in t.lower() for n in HOME_NOISE)
                  and t.strip() != str(price) and t.strip() != quota_text]
    desc = " | ".join(dict.fromkeys(clean_desc))
    if not desc and speed_desc:
        desc = speed_desc
    if yearly:
        desc += (" | " if desc else "") + f"السعر السنوي: {int(yearly)} جنيه"

    # --- Title ---
    if short:
        title = f"WE {short} - {quota_text}".strip(" -")
    elif heading:
        title = heading if heading.lower().startswith(("we", "one")) else f"{family} - {heading}"
    else:
        title = f"{family} - {quota_text}".strip(" -") if quota_text else family

    return to_schema({
        "provider_name": "WE",
        "offer_title": title,
        "offer_type": infer_home_offer_type(page_url, text),
        "price_egp": price,
        "quota_amount": quota,
        "quota_unit": q_unit,
        "speed_limit": speed,
        "speed_unit": s_unit,
        "validity_days": validity,
        "offer_description": desc,
        "target_customer": "home",
        "scraped_at": now_iso(),
        "source_url": page_url,
    })


def parse_home_page(html, url):
    rows = []
    for card in find_cards(BeautifulSoup(html, "html.parser")):
        try:
            rows.append(parse_home_card(card, url))
        except Exception as e:
            print(f"! Card skipped in {url}: {e}")
    return rows


def scrape_we_home():
    pages = crawl(HOME_SEEDS, find_home_links, HOME_MAX_PAGES, HOME_DEPTH,
                  candidates=HOME_CANDIDATES)
    print("\n" + "=" * 50)
    print(f"Pages scraped: {len(pages)}")

    offers, report = parse_pages(pages, parse_home_page, family_of)
    offers = dedupe(
        offers,
        key_fn=lambda o: (o["offer_title"], o["price_egp"], o["speed_limit"], o["quota_amount"]),
        require_price=True,
    )
    offers = make_titles_unique(offers)
    print_summary(offers, report, "category")

    df = build_df(offers)
    save_json(to_records(df), "we_home_all_offers.json")
    print("\nSaved successfully to file: we_home_all_offers.json")
    print(f"Dropped columns: {', '.join(DROP_COLUMNS)}\n")
    return df


# =============================================================================
# 6) WE Mobile scraper (prepaid / Control / postpaid / Nitro / Mifi)
# =============================================================================
MOBILE_PREFIXES = ("/personal/mobile", "/nitro-mifi", "/personal/nitro-mifi")
MOBILE_SKIP_WORDS = ("login", "register", "cart", "payment", "/qr/", "terms", "faq",
                     "store-locator", "sitemap", "promotions", "devices", "services")
MOBILE_LINK_RE = r"/(?:web/guest/)?(?:ar/|en/)?(?:personal/mobile|nitro-mifi|personal/nitro-mifi)[^\"'\s<>\\)]*"
MOBILE_MAX_PAGES = 60
MOBILE_DEPTH = 3

MOBILE_SEEDS = [
    f"{BASE}/web/guest/personal/mobile/prepaid",
    f"{BASE}/personal/mobile/prepaid/12pt",
    f"{BASE}/personal/mobile/prepaid/agda3-sha7na",
    f"{BASE}/web/guest/personal/mobile/control",
    f"{BASE}/personal/mobile/control-we-mix",
    f"{BASE}/personal/mobile/control/super-kix",
    f"{BASE}/personal/mobile/control-tazbeet",
    f"{BASE}/personal/mobile/control-we-club",
    f"{BASE}/web/guest/personal/mobile/we-gold",            # postpaid plans
    f"{BASE}/personal/mobile/we-mobile",                    # WE Gold Mobile
    f"{BASE}/web/guest/personal/mobile/nitro-mobile-internet/prime",
    f"{BASE}/personal/mobile/nitro-mobile-internet/nitro-x?filterBy=social",
    f"{BASE}/personal/mobile/nitro-mobile-internet/nitro-x?filterBy=VideoPlus",
    f"{BASE}/personal/mobile/nitro-mobile-internet/nitro-extra?filterBy=streaming",
    f"{BASE}/personal/mobile/nitro-mobile-internet/nitro-extra?filterBy=daily",
    f"{BASE}/personal/mobile/nitro-mobile-internet/nitro-extra?filterBy=monthly",
    f"{BASE}/personal/mobile/nitro-mobile-internet/nitro-exclusive?filterBy=learning",
    f"{BASE}/web/guest/nitro-mifi",
]

is_mobile_page = partial(is_valid_page, prefixes=MOBILE_PREFIXES, skip_words=MOBILE_SKIP_WORDS)
find_mobile_links = lambda html, url: discover_links(html, url, MOBILE_LINK_RE, is_mobile_page, use_anchors=True)

# ---- Page -> tokens (independent of class names) ----
SKIP_PARENTS = {"script", "style", "noscript", "template", "head", "title"}
SUB_RE = re.compile(r"^\s*[إا]شترك")
BUY_RE = re.compile(r"^\s*شراء\s*$")          # "Buy" button on WE Gold pages
DET_RE = re.compile(r"تفاصيل")
NOISE = {"remove", "حذف", "add to compare", "أضف للمقارنة", "compare", "المقارنة", "المزيد"}
END_MARKERS = ("Latest Devices", "أحدث الأجهزة", "الباقات الاخري", "الباقات الأخرى", "باقات أخرى", "باقات اخرى",
               "Return To Top", "الرجوع الي الأعلي", "الرجوع الى الأعلى", "للتحويل لشبكة WE",
               "تواصل معنا", "المصريه للاتصالات", "هدفنا و رؤيتنا")


def tokenize(soup):
    """Flattens the page into ('t', text) tokens and ('sub'|'buy'|'det', href) button tokens."""
    root = soup.body or soup
    tokens, skip = [], set()
    for node in root.descendants:
        if isinstance(node, Tag):
            if node.name != "a":
                continue
            txt = normalize_text(node.get_text(" ", strip=True))
            href = (node.get("href") or "").strip()
            kind = None
            if href and not href.startswith(("javascript", "#")):
                if SUB_RE.match(txt):
                    kind = "sub"
                elif BUY_RE.match(txt):
                    kind = "buy"
                elif DET_RE.search(txt):
                    kind = "det"
            if kind:
                tokens.append((kind, href))
                skip.update(id(s) for s in node.descendants if isinstance(s, NavigableString))
        elif isinstance(node, NavigableString) and not isinstance(node, Comment):
            if id(node) in skip or (node.parent is not None and node.parent.name in SKIP_PARENTS):
                continue
            t = normalize_text(node)
            if t:
                tokens.append(("t", t))
    return tokens


def merge_labels(lines):
    """Joins 'label:' lines with the value on the next line."""
    out, i = [], 0
    while i < len(lines):
        cur = lines[i]
        if cur.endswith(":") and i + 1 < len(lines):
            cur = f"{cur} {lines[i + 1]}"
            i += 1
        out.append(cur)
        i += 1
    return out


def is_end_marker(text):
    return any(m in text for m in END_MARKERS)


def split_cards(tokens):
    """Each card = [header: remove/name/price/..] + subscribe/buy button + [offer body] up to the next card."""
    kinds = {k for k, _ in tokens}
    kind = "sub" if "sub" in kinds else ("buy" if "buy" in kinds else "det")
    anchors = [i for i, (k, _) in enumerate(tokens) if k == kind]

    starts = []
    for n, a in enumerate(anchors):
        prev = anchors[n - 1] if n else -1
        start = next((j for j in range(a - 1, max(a - 12, prev), -1)
                      if tokens[j][0] == "t" and tokens[j][1].lower().startswith("remove")), None)
        starts.append(start if start is not None else max(prev + 1, a - 5))

    cards = []
    for n, a in enumerate(anchors):
        nxt = starts[n + 1] if n + 1 < len(anchors) else len(tokens)
        end = next((j for j in range(a + 1, nxt)
                    if tokens[j][0] == "t" and is_end_marker(tokens[j][1])), nxt)
        hdr = [t for k, t in tokens[starts[n]:a] if k == "t"]
        body = merge_labels([t for k, t in tokens[a + 1:end] if k == "t"][:40])
        if kind == "det" and not tokens[starts[n]][1].lower().startswith("remove"):
            continue                      # fallback for detail links: a real header is required
        det = next((h for k, h in tokens[a + 1:a + 4] if k == "det"), "")
        cards.append((hdr, body, det))
    return cards


# ---- Field extraction ----
PERIOD_DAYS = {
    "ساعات": 1 / 24, "ساعة": 1 / 24, "ساعه": 1 / 24,
    "يومين": 2, "يوم": 1, "أيام": 1, "ايام": 1,
    "أسبوعين": 14, "اسبوعين": 14, "أسبوع": 7, "اسبوع": 7,
    "شهرين": 60, "شهور": 30, "شهر": 30, "أشهر": 30,
    "سنة": 365, "سنه": 365, "عام": 365,
}
UNIT_ALT = "|".join(sorted(PERIOD_DAYS, key=len, reverse=True))
PERIOD_RE = re.compile(rf"(\d+(?:\.\d+)?)?\s*({UNIT_ALT})")
VAL_NUM_RE = re.compile(rf"(?:صلاحي[ةه]|مدة)[^\d\n|]{{0,25}}?(\d+(?:\.\d+)?)\s*({UNIT_ALT})")
VAL_WORD_RE = re.compile(rf"(?:صلاحي[ةه]|مدة|لمدة)[^\d\n|]{{0,25}}?({UNIT_ALT})")

MOBILE_PRICE_RE = re.compile(r"(\d[\d,٬.]*)\s*(جنيه|ج\.م|EGP|قرش|قروش)", re.I)
PRICE_ONLY_RE = re.compile(r"\s*\d[\d,.]*\s*(?:جنيه|ج\.م|EGP)\s*(?:/.*)?$", re.I)
TAX_EXCL_RE = re.compile(r"غير شامل|بدون ضرايب|بدون ضرائب|بدون ضريبة")
UNL_RE = re.compile(r"بلا حدود|بدون حدود|غير محدود|unlimited", re.I)

QUOTA_CORE = (r"(\d[\d,٬.]*)\s*(تيرابايت|تيرا بايت|TB|جيجابايت|جيجا بايت|GB|جيجا(?!بيت|بت)|"
              r"ميجابايت|ميجا بايت|ميغابايت|MB|ميجا(?!بيت|بت|بايت)|ميغا(?!بيت|بت|بايت)|كيكس|Kix|وحدات|وحدة|دقيقة|دقيقه|دقائق|رسالة|رسائل|SMS)")
QUOTA_FULL = re.compile(QUOTA_CORE)
QUOTA_SEARCH = re.compile(QUOTA_CORE, re.I)
QUOTA_SKIP = ("=", "لو باقة", "اكسترا", "زياده", "زيادة", "افراد", "أفراد")

# (substring in url path, offer_type) - first match wins
MOBILE_TYPE_RULES = [
    (("mifi",), "mobile_internet_mifi"),
    (("nitro",), "mobile_internet"),
    (("control",), "control_mobile"),
    (("we-gold", "we-mobile", "postpaid", "bill"), "postpaid_mobile"),
    (("prepaid",), "prepaid_mobile"),
]
TARGET_BY_TYPE = {"prepaid_mobile": "prepaid", "control_mobile": "control",
                  "postpaid_mobile": "postpaid", "mobile_internet_mifi": "mifi_data_line"}


def unit_name(u):
    u = u.lower()
    if "تيرا" in u or u == "tb": return "TB"
    if "جيجا" in u or u == "gb": return "GB"
    if "ميجا" in u or "ميغا" in u or u == "mb": return "MB"
    if "كيكس" in u or u == "kix": return "KIX"
    if "وحد" in u: return "unit"
    if "دقيق" in u or "دقائق" in u: return "minute"
    if "رسال" in u or "رسائل" in u or u == "sms": return "SMS"
    return u


def price_from(text):
    m = MOBILE_PRICE_RE.search(text or "")
    if not m:
        return None
    val = to_num(m.group(1))
    if val is not None and m.group(2) in ("قرش", "قروش"):
        val /= 100          # price in piasters -> EGP
    return val


def days_from(num, unit):
    return (float(num) if num else 1.0) * PERIOD_DAYS[unit]


def pick_quota(lines):
    for ln in lines:                                   # 1) quota on its own line (750 KIX / 781 MB)
        m = QUOTA_FULL.fullmatch(ln.strip())
        if m:
            return to_num(m.group(1)), unit_name(m.group(2))
    for ln in lines:                                   # 2) first quota in the text (ignoring equations/add-ons)
        if any(s in ln for s in QUOTA_SKIP):
            continue
        m = QUOTA_SEARCH.search(ln)
        if m:
            return to_num(m.group(1)), unit_name(m.group(2))
    return None, None


def mobile_offer_type(url):
    path = norm_path(urlparse(url).path).lower()
    for keys, offer_type in MOBILE_TYPE_RULES:
        if any(k in path for k in keys):
            return offer_type
    return "mobile"


def parse_mobile_card(hdr, body, page_url, h1=""):
    hdr = [h for h in hdr if h.lower() not in NOISE and not h.lower().startswith("remove")]
    body = [b for b in body if b.lower() not in NOISE]
    cut = next((i for i, h in enumerate(hdr) if i > 0 and ("جنيه" in h or "/" in h or MOBILE_PRICE_RE.search(h))), len(hdr))

    # --- Title ---
    title = hdr[0] if hdr else h1
    if hdr and PRICE_ONLY_RE.fullmatch(hdr[0]):
        n = price_from(hdr[0])                          # WE Gold: header is only a price -> h1 + price
        title = f"{h1 or 'WE Gold'} {int(n) if n == int(n) else n}"
    elif hdr and re.fullmatch(r"\d+(?:\.\d+)?", title) and h1:
        title = f"{h1} {title}"                         # top-up card whose title is just a number
    elif hdr and not re.search(r"\d", title) and cut > 1 and re.fullmatch(r"\d+(?:\.\d+)?", hdr[1]):
        title = f"{title} {hdr[1]}"                     # e.g. Nitro X Social + 29

    price_line = next((h for h in hdr[1:] if MOBILE_PRICE_RE.search(h)), "")
    if not price_line and cut < len(hdr):
        price_line = " ".join(hdr[max(cut - 1, 1):cut + 1])
    body_text = " ".join(body)
    full_text = " | ".join(hdr + body)

    # --- Price (header -> price line in body -> any header text) ---
    price = price_from(price_line)
    if price is None:
        price = next((price_from(b) for b in body if "السعر" in b and MOBILE_PRICE_RE.search(b)), None)
    if price is None:
        price = price_from(" ".join(hdr))

    # --- Period the price is charged for (/ month, / 3 hours, / 3 months) ---
    period_text = next((h.split("/", 1)[1].strip() for h in hdr if "/" in h), "")

    # --- Validity: explicit value first, then the price period ---
    validity = None
    m = VAL_NUM_RE.search(body_text)
    if m:
        validity = days_from(m.group(1), m.group(2))
    else:
        m = VAL_WORD_RE.search(body_text)
        if m:
            validity = days_from(None, m.group(1))
    if validity is None and period_text:
        m = PERIOD_RE.search(period_text)
        if m:
            validity = days_from(m.group(1), m.group(2))

    # --- Quota ---
    quota, q_unit = pick_quota(body)
    if quota is None and UNL_RE.search(full_text):
        q_unit = "unlimited"

    # --- Speed (important for Mifi) ---
    speed, s_unit = None, None
    m = re.search(r"(\d+(?:\.\d+)?)\s*(ميجابت|ميجابيت|ميغابت|Mbps|Mb/s|جيجابيت|Gbps)", full_text, re.I)
    if m:
        speed = float(m.group(1))
        s_unit = "Gbps" if ("جيجا" in m.group(2) or "gbps" in m.group(2).lower()) else "Mbps"

    # --- Auto-renewal ---
    if re.search(r"بدون تجديد|لا يتجدد|غير قابل للتجديد", full_text):
        auto = False
    elif re.search(r"تجديد تلقائ", full_text):
        auto = True
    else:
        auto = None

    # --- Tax + terms ---
    terms = []
    if any(TAX_EXCL_RE.search(b) for b in body):
        terms.append("السعر غير شامل الضريبة")
    elif any("شامل الضريب" in b for b in body):
        terms.append("السعر شامل الضريبة")
    terms += [b for b in body if b.startswith("لو باقة")]

    # --- Description (excluding what became columns) ---
    desc_lines = [
        b for b in body
        if not (b.startswith("السعر") and MOBILE_PRICE_RE.search(b))
        and not (re.match(r"^صلاحي[ةه]", b) and (VAL_NUM_RE.search(b) or VAL_WORD_RE.search(b)))
        and not b.startswith("لو باقة")
    ]
    desc = " | ".join(dict.fromkeys(desc_lines))

    otype = mobile_offer_type(page_url)

    rec = to_schema({
        "provider_name": "WE",
        "offer_title": title,
        "offer_type": otype,
        "price_egp": price,
        "quota_amount": quota,
        "quota_unit": q_unit,
        "speed_limit": speed,
        "speed_unit": s_unit,
        "validity_days": validity,
        "auto_renewal": auto,
        "offer_description": desc,
        "terms_conditions": " | ".join(terms),
        "target_customer": "mobile",
        "scraped_at": now_iso(),
        "source_url": page_url,
    })
    return rec, period_text


def quota_label(row):
    if row["quota_amount"] is None:
        return ""
    q = row["quota_amount"]
    q = int(q) if q == int(q) else q
    return f'{q} {row["quota_unit"]}'


def disambiguate_titles(rows, periods):
    """Same title appearing twice (e.g. 12 piasters: 3 hours / 24 hours) -> add a distinguishing label."""
    counts = Counter(r["offer_title"] for r in rows)
    groups = {}
    for idx, r in enumerate(rows):
        if counts[r["offer_title"]] > 1:
            groups.setdefault(r["offer_title"], []).append(idx)

    label_options = [
        lambda i: periods[i],
        lambda i: quota_label(rows[i]),
        lambda i: " - ".join(x for x in (periods[i], quota_label(rows[i])) if x),
    ]
    for title, idxs in groups.items():
        for opt in label_options:
            labels = [opt(i) for i in idxs]
            if all(labels) and len(set(labels)) == len(labels):
                for i, lab in zip(idxs, labels):
                    rows[i]["offer_title"] = f"{title} ({lab})"
                break


def parse_mobile_page(html, url):
    soup = BeautifulSoup(html, "html.parser")
    h1_el = soup.find("h1")
    h1 = normalize_text(h1_el.get_text(" ", strip=True)) if h1_el else ""
    cards = split_cards(tokenize(soup))

    # Debug hint: cards were found but the first one has no parsable price
    if cards:
        hdr, body, _ = cards[0]
        try:
            ok = parse_mobile_card(hdr, body, url, h1)[0]["price_egp"] is not None
        except Exception:
            ok = False
        if not ok:
            print(f"?? Found {len(cards)} cards in {url} but the price can't be parsed. First card:\n   HDR: {hdr}\n   BODY: {body}")

    rows, periods = [], []
    for hdr, body, _det in cards:
        try:
            rec, period = parse_mobile_card(hdr, body, url, h1)
        except Exception as e:
            print(f"! Card skipped in {url}: {e}")
            continue
        if rec["price_egp"] is None:        # not an offer (e.g. a details link on a list page)
            continue
        rows.append(rec)
        periods.append(period)

    disambiguate_titles(rows, periods)
    return rows


def scrape_we_mobile():
    pages = crawl(MOBILE_SEEDS, find_mobile_links, MOBILE_MAX_PAGES, MOBILE_DEPTH, encoding="utf-8")
    print("\n" + "=" * 50)
    print(f"Pages scraped: {len(pages)}")

    offers, report = parse_pages(pages, parse_mobile_page, mobile_offer_type)
    offers = dedupe(
        offers,
        key_fn=lambda o: (o["offer_type"], o["offer_title"], o["price_egp"], o["validity_days"],
                          o["quota_amount"], o["quota_unit"]),
    )
    offers = make_titles_unique(offers)
    print_summary(offers, report, "type")
    return build_df(offers)


# =============================================================================
# 7) Vodafone scraper (mobile internet bundles + home DSL)
# =============================================================================
VODAFONE = "Vodafone"
URL_MOBILE = "https://web.vodafone.com.eg/en/mobile-internet-bundles"
URL_DSL = "https://web.vodafone.com.eg/en/HomeDSLcatalog"


def get_soup(url, retries=2):
    print(f"Scraping: {url}")
    last = None
    for i in range(retries + 1):
        try:
            r = requests.get(url, headers=VODAFONE_HEADERS, timeout=30)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def clean(t):
    return re.sub(r"[\s\u200b\xa0]+", " ", t or "").strip()


def find_card_container(node, pattern):
    """Walks up from the text to the largest container with exactly one match of the pattern = the card."""
    rx = re.compile(pattern, re.I)
    card = node.parent
    while card.parent is not None and card.parent.name not in ("body", "html"):
        parent = card.parent
        if len(parent.find_all(string=rx)) != 1:
            break
        card = parent
    return card


def new_row(**kw):
    row = {c: None for c in SCHEMA_COLUMNS}
    row.update(provider_name=VODAFONE, scraped_at=now_iso())
    row.update(kw)
    return row


def scrape_vodafone_mobile():
    soup = get_soup(URL_MOBILE)
    rows = []

    # FAQ -> terms
    faq_text = clean(" ".join(
        h.get_text(" ") + " " + (h.find_next("p").get_text(" ") if h.find_next("p") else "")
        for h in soup.find_all("h3") if re.match(r"\d+\.", clean(h.get_text()))
    ))

    # (a) Plus bundles: "1400 Mega" / "37 EGP"
    rx_quota = r"^\s*\d[\d,]*\s*(Mega|Megabytes|MB)\s*$"
    for q in soup.find_all(string=re.compile(rx_quota, re.I)):
        txt = clean(find_card_container(q, rx_quota).get_text(" "))
        m_q = re.search(r"(\d[\d,]*)\s*(Mega|Megabytes|MB)", txt, re.I)
        m_p = re.search(r"([\d.]+)\s*EGP", txt, re.I)
        if not (m_q and m_p) or "to be used on" in txt:   # app cards are handled below
            continue
        quota = int(m_q.group(1).replace(",", ""))
        price = float(m_p.group(1))
        rows.append(new_row(
            offer_title=f"Vodafone Plus {int(price)} EGP",
            offer_type="mobile_internet_plus",
            price_egp=price, quota_amount=quota, quota_unit="MB",
            validity_days=28, auto_renewal=True,
            offer_description=f"Vodafone Plus bundle: {quota} MB for {price:g} EGP. "
                              "Renews automatically every 28 days for prepaid (on-demand purchase for Flex); "
                              "unused quota rolls over if renewed on time.",
            terms_conditions=faq_text,
            availability="Subscribe via *00#, *2000# or Ana Vodafone app",
            target_customer="Prepaid and Flex customers (not Red)",
            source_url=URL_MOBILE))

    # (b) Plus Apps: "6.5 EGP 1000 Mega" + "The Megabytes to be used on YouTube"
    rx_app = r"^\s*[\d.]+\s*EGP\s+\d[\d,]*\s*Mega"
    for q in soup.find_all(string=re.compile(rx_app, re.I)):
        txt = clean(find_card_container(q, rx_app).get_text(" "))
        m = re.search(r"([\d.]+)\s*EGP\s+(\d[\d,]*)\s*Mega", txt, re.I)
        if not m:
            continue
        app = re.search(r"used on\s+([A-Za-z ]+?)(?:\s*Subscribe|$)", txt, re.I)
        cust = re.search(r"(Flex From \d+ EGP up to \d+ EGP|Prepaid lines)", txt, re.I)
        app_name = app.group(1).strip() if app else "App"
        cust_name = cust.group(1) if cust else None
        is_flex = bool(cust_name and cust_name.lower().startswith("flex"))
        rows.append(new_row(
            offer_title=f"Vodafone Plus {app_name} ({cust_name})",
            offer_type="mobile_internet_app_plus",
            price_egp=float(m.group(1)), quota_amount=int(m.group(2).replace(",", "")), quota_unit="MB",
            validity_days=None if is_flex else 28,
            auto_renewal=not is_flex,
            offer_description=f"{m.group(2)} MB dedicated to {app_name} only. "
                              + ("Valid with the Flex cycle." if is_flex else "Valid 28 days, renews automatically."),
            terms_conditions=faq_text,
            availability="Subscribe via *00# or Ana Vodafone app",
            target_customer=cust_name,
            source_url=URL_MOBILE))
    return rows


DSL_PLATFORMS = [("watch-it", "Watch iT"), ("osn", "OSN"), ("tod", "TOD"), ("amazone", "Amazon Prime")]


def scrape_vodafone_dsl():
    soup = get_soup(URL_DSL)
    rows = []

    # Terms
    terms = ""
    h = soup.find(string=re.compile(r"Terms and Conditions", re.I))
    if h:
        ul = h.find_next("ul")
        if ul:
            terms = " | ".join(clean(li.get_text(" ")) for li in ul.find_all("li"))

    # (a) Paid bundles: "50 GB/Month" / "150 EGP" / "30 Mbps speed"
    rx = r"^\s*\d[\d,]*\s*GB\s*/\s*Month\s*$"
    for q in soup.find_all(string=re.compile(rx, re.I)):
        card = find_card_container(q, rx)
        txt = clean(card.get_text(" "))
        gb = int(re.search(r"(\d[\d,]*)\s*GB", txt).group(1).replace(",", ""))
        price = float(re.search(r"([\d.]+)\s*EGP", txt).group(1))
        speed = int(re.search(r"(\d+)\s*Mbps", txt).group(1))
        extra = re.search(r"(\d+)%\s*Extra Quota", txt, re.I)

        # Platforms from logo file names
        platforms = []
        for img in card.find_all("img"):
            src = (img.get("src") or "").lower()
            for key, name in DSL_PLATFORMS:
                if key in src and name not in platforms:
                    platforms.append(name)

        desc = f"Home DSL {gb} GB/month at up to {speed} Mbps."
        if "Entertainment Benefits" in txt:
            desc += f" Entertainment benefits: {', '.join(platforms) if platforms else 'included'}."
        if extra:
            desc += f" {extra.group(1)}% extra quota."
        desc += " Speed drops to 256 Kbps after 100% of the quota is consumed."

        rows.append(new_row(
            offer_title=f"Vodafone Home DSL {gb} GB - {speed} Mbps",
            offer_type="home_dsl",
            price_egp=price, quota_amount=gb, quota_unit="GB",
            speed_limit=speed, speed_unit="Mbps",
            validity_days=30, auto_renewal=True,
            offer_description=desc, terms_conditions=terms,
            availability="Subject to technical availability; agent contacts within 24 hours",
            target_customer="Home DSL customers (landline)",
            source_url=URL_DSL))

    # (b) Free DSL for Red customers
    for h in soup.find_all(["h4", "h3"]):
        t = clean(h.get_text())
        if not re.match(r"RED\b", t):
            continue
        li = h.find_next("li")
        m = re.search(r"Home DSL\s*(\d+)\s*GB", li.get_text(" ") if li else "", re.I)
        if m:
            gb = int(m.group(1))
            rows.append(new_row(
                offer_title=f"Free Home DSL {gb} GB ({t})",
                offer_type="home_dsl_red_benefit",
                price_egp=0.0, quota_amount=gb, quota_unit="GB",
                validity_days=30, auto_renewal=True,
                offer_description=f"Free Home DSL {gb} GB bundle included with {t}.",
                terms_conditions=terms,
                availability="Red customers only",
                target_customer=t.title(),
                source_url=URL_DSL))
    return rows


def scrape_vodafone():
    rows = make_titles_unique(scrape_vodafone_mobile() + scrape_vodafone_dsl())
    save_json(rows, "vodafone_offers.json")          # raw rows (all columns), same as the notebook
    df = build_df(rows)
    print(df.groupby("offer_type").size())
    return df


# =============================================================================
# 8) Main: run all scrapers, merge, save
# =============================================================================
def _safe(name, fn):
    """One scraper failing must not lose the other two."""
    try:
        return fn()
    except Exception as e:
        print(f"!! {name} scraper failed: {type(e).__name__}: {e}")
        return pd.DataFrame(columns=build_df([]).columns)


def main():
    pd.set_option("display.max_colwidth", None)
    pd.set_option("display.max_columns", None)

    df_home = _safe("WE Home", scrape_we_home)
    df_mobile = _safe("WE Mobile", scrape_we_mobile)
    df_vodafone = _safe("Vodafone", scrape_vodafone)

    for name, d in (("WE Home", df_home), ("WE Mobile", df_mobile), ("Vodafone", df_vodafone)):
        if d.empty:
            print(f"!! WARNING: {name} returned 0 offers - check the site / your connection")

    df = pd.concat([df for df in (df_home, df_mobile, df_vodafone) if not df.empty], ignore_index=True)

    out_path = "we & vodafone_offers_all_offers.json"
    save_json(to_records(df), out_path)
    print(f"\nSaved to: {out_path}  ({len(df)} offers)")
    return df


if __name__ == "__main__":
    df = main()
