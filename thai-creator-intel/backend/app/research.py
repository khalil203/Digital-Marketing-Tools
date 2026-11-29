"""Public Web Research Engine (Phase 4).

Fetches ONE public web page that a researcher points to, and looks for brand names from
the Brand Database. Every hit becomes a *pending finding* with the source URL, date and
the exact excerpt. A human must accept a finding before it becomes a relationship.

Safety rules built in:
  * only http/https, public internet addresses (blocks localhost / private networks — SSRF)
  * robots.txt is checked and respected
  * no login, no cookies, no JavaScript execution, size and time limits
  * pages of major social platforms are not fetched (their terms forbid automated
    collection) — use the official provider APIs for those instead
"""
import html
import ipaddress
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from .config import get_settings

MAX_BYTES = 2_000_000
BLOCKED_HOSTS = ("instagram.com", "facebook.com", "tiktok.com", "x.com", "twitter.com", "threads.net",
                 "youtube.com", "youtu.be", "linkedin.com")

# (pattern, suggested relationship type, evidence type, collaboration kind, label)
SIGNALS = [
    (r"paid partnership|ชำระเงินเพื่อเป็นพาร์ทเนอร์|พาร์ทเนอร์แบบชำระเงิน", "collaborated", "paid_partnership_label", "paid_partnership", "paid-partnership wording"),
    (r"#ad\b|#sponsored|sponsored by|in partnership with|ได้รับการสนับสนุน|สปอนเซอร์|#โฆษณา", "collaborated", "sponsored_post", "sponsored_content", "sponsorship wording"),
    (r"brand ambassador|แบรนด์แอมบาสเดอร์|พรีเซ็นเตอร์|presenter", "collaborated", "ambassador_announcement", "brand_ambassador", "ambassador wording"),
    (r"gifted|pr package|ได้รับของขวัญ|ได้รับมาจาก|ของขวัญจาก", "collaborated", "gifted_product", "gifted_product", "gifted-product wording"),
    (r"affiliate|discount code|promo code|ใช้โค้ด|โค้ดส่วนลด|ลิงก์ในไบโอ", "collaborated", "affiliate_content", "affiliate", "affiliate wording"),
    (r"campaign|แคมเปญ", "collaborated", "campaign_announcement", "campaign", "campaign wording"),
    (r"would love to work with|dream (?:brand|collab)|hope to work with|อยากร่วมงานกับ|แบรนด์ในฝัน|อยากเป็นพรีเซ็นเตอร์", "wishlist", "public_post_statement", None, "wish-to-collaborate wording"),
]


class ResearchError(Exception):
    pass


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.title, self._in_title, self._skip = [], "", False, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in ("p", "br", "div", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)


def html_to_text(raw: str) -> tuple[str, str]:
    p = _Text()
    p.feed(raw)
    text = re.sub(r"[ \t\r\f\v]+", " ", html.unescape("".join(p.parts)))
    return p.title.strip()[:500], re.sub(r"\n\s*\n+", "\n", text).strip()


def check_url_is_public(url: str) -> None:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ResearchError("Only http(s) URLs are allowed.")
    host = u.hostname.lower()
    if any(host == b or host.endswith("." + b) for b in BLOCKED_HOSTS):
        raise ResearchError(f"{host} is a social platform — its terms forbid automated collection. "
                            "Record evidence manually or use the official provider API.")
    try:
        infos = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80))
    except socket.gaierror:
        raise ResearchError("Could not resolve that address.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ResearchError("That address is not on the public internet.")


def robots_allows(url: str, client: httpx.Client, agent: str) -> bool:
    u = urlparse(url)
    rp = RobotFileParser()
    try:
        r = client.get(f"{u.scheme}://{u.netloc}/robots.txt", timeout=8)
    except httpx.HTTPError:
        return True  # unreachable robots.txt = no rules published
    if r.status_code in (401, 403):
        return False
    if r.status_code >= 400:
        return True
    rp.parse(r.text.splitlines())
    return rp.can_fetch(agent, url)


def fetch_page(url: str, client: httpx.Client | None = None) -> tuple[str, str]:
    """Return (title, text) of a public page, respecting robots.txt."""
    check_url_is_public(url)
    agent = get_settings().research_user_agent
    client = client or httpx.Client(timeout=15, follow_redirects=False, headers={"User-Agent": agent})
    if not robots_allows(url, client, agent):
        raise ResearchError("This site's robots.txt does not allow automated access to that page.")
    r = client.get(url)
    if r.status_code in (301, 302, 303, 307, 308):
        raise ResearchError(f"The page redirects to {r.headers.get('location')} — submit that URL instead.")
    if r.status_code != 200:
        raise ResearchError(f"The page returned HTTP {r.status_code}.")
    if "html" not in r.headers.get("content-type", "html") and "text" not in r.headers.get("content-type", ""):
        raise ResearchError("Not an HTML page.")
    return html_to_text(r.text[:MAX_BYTES])


def find_brand_mentions(text: str, brands: list[dict], window: int = 220) -> list[dict]:
    """brands: [{"id", "names": [...]}]. Returns candidate findings with excerpt and signals."""
    out, low = [], text.lower()
    for b in brands:
        for name in sorted({n for n in b["names"] if n and len(n) >= 3}, key=len, reverse=True):
            pattern = r"(?<![\w])" + re.escape(name.lower()) + r"(?![\w])"
            m = re.search(pattern, low)
            if not m:
                continue
            start, end = max(0, m.start() - window), min(len(text), m.end() + window)
            excerpt = text[start:end].replace("\n", " ").strip()
            hits = [(t, e, k, label) for (rx, t, e, k, label) in SIGNALS if re.search(rx, excerpt, re.I)]
            if hits:
                t, e, k, _ = hits[0]
            else:
                t, e, k = "mentioned", "tag_or_mention", None
            out.append({"brand_id": b["id"], "matched_name": name, "excerpt": ("…" if start else "") + excerpt + ("…" if end < len(text) else ""),
                        "suggested_type": t, "suggested_evidence_type": e, "suggested_collaboration_kind": k,
                        "signals": [f"brand name '{name}' found"] + [f"{h[3]} near the brand name" for h in hits]})
            break  # one finding per brand per page
    return out
