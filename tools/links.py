#!/usr/bin/env python3
"""Study links for Placement Prep.

  python3 tools/links.py videos [id ...]   suggest YouTube videos for concepts (default: concepts with no video yet)
  python3 tools/links.py check             check every link in index.html still works

Links live in index.html between /*LINKS-START*/ and /*LINKS-END*/ as
  "concept-id": [[kind, "Title", "https://...", "source or channel"], ...]
kind: classic (HBR, McKinsey, BCG and other assigned MBA reading), read (free explainer), watch (video), book (standard book; no URL, the app searches for it)
To add a new concept's links: add a search phrase to tools/video_queries.json, run `videos`,
pick one video, add one or two specific articles, then run `check` before publishing.
"""
import json, math, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
GOOD = ["harvard business review", "harvard business school", "stanford graduate school of business", "y combinator", "a16z", "crafting cases",
        "management consulted", "casecoach", "victor cheng", "hacking the case interview", "my consulting offer", "the plain bagel",
        "khan academy", "corporate finance institute", "wall street prep", "kenji explains", "aswath damodaran", "investopedia",
        "the economist", "cnbc", "think school", "ca rachana phadke ranade", "economics explained", "two cents", "marketing91",
        "lenny's podcast", "the futur", "simon sinek", "farnam street", "big think", "ted", "tedx talks", "mckinsey", "bain",
        "the swedish investor", "accounting stuff", "the finance storyteller", "mba school", "soumi datta", "insidegyaan", "b2u",
        "business to you", "productplan", "atlassian", "hubspot", "ycombinator", "mit opencourseware", "wharton", "london business school"]

def get(url, timeout=20):
    ua = "PlacementPrepLinkCheck/1.0 (personal study tool)" if "wikipedia.org" in url else UA
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "ignore")

def secs(t):
    p = [int(x) for x in (t or "0").split(":") if x.isdigit()]
    s = 0
    for x in p: s = s * 60 + x
    return s

def views(t):
    m = re.sub(r"[^\d]", "", t or "")
    return int(m) if m else 0

def yt_search(q):
    _, h = get("https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&sp=EgIQAQ%253D%253D")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", h)
    out = []
    def walk(o):
        if isinstance(o, dict):
            if "videoRenderer" in o:
                v = o["videoRenderer"]
                out.append({"id": v.get("videoId"), "title": "".join(r.get("text", "") for r in v.get("title", {}).get("runs", [])),
                            "ch": "".join(r.get("text", "") for r in v.get("ownerText", {}).get("runs", [])),
                            "len": (v.get("lengthText") or {}).get("simpleText", ""), "views": views((v.get("viewCountText") or {}).get("simpleText"))})
            for x in o.values(): walk(x)
        elif isinstance(o, list):
            for x in o: walk(x)
    if m: walk(json.loads(m.group(1)))
    return out

def score(v, rank):
    s = math.log10(v["views"] + 10) * 2 - rank * 0.6
    if any(g in v["ch"].lower() for g in GOOD): s += 4
    d = secs(v["len"])
    if d < 90: s -= 8
    elif d > 3600: s -= 3
    elif 180 <= d <= 1800: s += 1.5
    if re.search(r"hindi|हिंदी|urdu|tamil|telugu", v["title"], re.I): s -= 1.5
    return s

def links_block():
    src = (ROOT / "index.html").read_text()
    m = re.search(r"/\*LINKS-START\*/(.*?)/\*LINKS-END\*/", src, re.S)
    return json.loads(re.sub(r"^\s*const LINKS = |;\s*$", "", m.group(1).strip())) if m else {}

def cmd_videos(ids):
    q = json.loads((ROOT / "tools/video_queries.json").read_text())
    have = links_block()
    ids = ids or [k for k in q if not any(l[0] == "watch" for l in have.get(k, []))]
    for k in ids:
        try:
            res = yt_search(q[k])[:8]
        except Exception as e:
            print(k, "| ERROR", e); continue
        best = sorted(((score(v, i), v) for i, v in enumerate(res)), key=lambda x: -x[0])[:3]
        for s, v in best:
            print(f"{k} | {v['id']} | {v['title'][:70]} | {v['ch'][:28]} | {v['len']} | {v['views']:,}")
        time.sleep(0.8)

def alive(url):
    try:
        if "youtube.com/watch" in url:
            try:
                st, body = get("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe=""))
                return st == 200
            except urllib.error.HTTPError as e:
                return e.code == 401  # exists, but the owner turned off embedding: still plays on YouTube
        try:
            st, _ = get(url)
            if st == 200: return True
        except Exception:
            pass
        # sites that block scripts (e.g. Investopedia): accept if the Internet Archive has a recent copy
        st, body = get("https://archive.org/wayback/available?url=" + urllib.parse.quote(url, safe=""))
        snap = json.loads(body).get("archived_snapshots", {}).get("closest", {})
        return snap.get("status") == "200"
    except Exception:
        return False

def cmd_check():
    bad = 0
    for k, ls in links_block().items():
        for l in ls:
            if l[0] == "book" or not l[2]: continue
            if not alive(l[2]):
                bad += 1; print("BROKEN", k, l[2])
            time.sleep(0.6 if "wikipedia" in l[2] else 0.2)
    print("all links work" if not bad else f"{bad} broken")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "videos": cmd_videos(a[1:])
    elif a and a[0] == "check": cmd_check()
    else: print(__doc__)
