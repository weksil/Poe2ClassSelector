import argparse
import hashlib
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://poe2db.tw"
LANGS = {"us": "en_US", "ru": "ru_RU", "de": "de_DE", "fr": "fr_FR", "es": "es_ES",
         "br": "pt_BR", "th": "th_TH", "jp": "ja_JP", "kr": "ko_KR"}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128 Safari/537.36"
HI_OPEN, HI_CLOSE = "\u0001", "\u0002"
GENERIC_KEYWORDS = set(json.loads((ROOT / "tools/generic_keywords.json").read_text(encoding="utf8")))
SECONDARY = r'<span class="secondary[^"]*">.*?</span>'
KEYWORD = r'class="KeywordPopups"[^>]*data-hover="([^"]+)"[^>]*>(.*?)</(?:span|a)>'
DATA_HEAD = ("// Path of Exile 2 ascendancies: class list, official names in 9 languages and the passive trees.\n"
             "// Scraped from https://poe2db.tw/us/Ascendancy_class (ascendancy SVG + passive list on each class page).\n"
             "const POE2 = ")
SKILLS_HEAD = ("// Skills, and effects with a description of their own (k:1), granted by Path of Exile 2 ascendancy nodes, {lc}. "
               "From the gem popups on poe2db.tw.\n"
               "// Highlighted values sit between the control characters U+0001 and U+0002.\n"
               "(window.SKILLS = window.SKILLS || {{}})[\"poe2:{lc}\"] = ")


class Fetcher:
    def __init__(self, cache, refresh):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.refresh = refresh

    def bytes(self, url, ref=SITE + "/"):
        path = self.cache / hashlib.sha1(url.encode()).hexdigest()
        if path.exists() and not self.refresh:
            return path.read_bytes()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": ref})
        for attempt in range(4):
            try:
                data = urllib.request.urlopen(req, timeout=30).read()
                break
            except Exception as e:
                print("retry", url, e, file=sys.stderr)
                time.sleep(2 + attempt * 2)
        else:
            raise SystemExit("failed: " + url)
        path.write_bytes(data)
        time.sleep(0.15)
        return data

    def text(self, url, ref=SITE + "/"):
        return self.bytes(url, ref).decode("utf8")

    def page(self, lang, slug):
        return self.text(f"{SITE}/{lang}/{slug}", f"{SITE}/{lang}/")

    def hover(self, lang, url):
        if url.startswith("?"):
            url = f"{SITE}/{lang}/hover" + url
        return self.text(url, f"{SITE}/{lang}/")


def key_of(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def clean(frag):
    frag = re.sub(SECONDARY, "", frag, flags=re.S)
    frag = re.sub(r'<span class="ndash">[^<]*</span>', "–", frag)
    frag = re.sub(r"<br\s*/?>\s*", "\n", frag)
    out, stack = [], []
    for tok in re.split(r"(<span[^>]*>|</span>)", frag):
        if tok.startswith("<span"):
            hi = ("colourDefault" in tok or "mod-value" in tok) and HI_OPEN not in stack
            stack.append(HI_OPEN if hi else "")
            if hi:
                out.append(HI_OPEN)
        elif tok == "</span>":
            if stack and stack.pop():
                out.append(HI_CLOSE)
        else:
            out.append(tok)
    t = re.sub(r"<[^>]+>", "", "".join(out))
    t = html.unescape(t)
    t = re.sub(r"<size:\d+>", "", t)
    t = t.replace("{", "").replace("}", "")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" *\n *", "\n", t).strip()
    return t.replace(HI_OPEN + HI_CLOSE, "")


def norm(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t))).strip()


def is_system(mod):
    if re.search(SECONDARY, mod, re.S) and not re.sub(r"<[^>]+>|\s", "", re.sub(SECONDARY, "", mod, flags=re.S)):
        return True
    return bool(re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)+", norm(mod)))


def line_text(mod, lc):
    t = re.sub(r"<br\s*/?>", "\n", mod)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
    if lc == "th_TH":
        t = t.replace("{", "").replace("}", "")
    return t


def parse_class_list(h, lang):
    out = {}
    pat = (r'<figure class="text-center mb-0"><a class="(\w+)" data-hover="[^"]+" href="/' + lang +
           r'/([^"]+)">.*?<figcaption><a [^>]*>([^<]*)</a></figcaption>')
    for base, slug, name in re.findall(pat, h, re.S):
        out.setdefault(slug, (base, html.unescape(name).strip()))
    return out


def parse_tree(h):
    i = h.find('<svg id="passive_skill_tree"')
    if i < 0:
        return None
    svg = h[i:h.find("</svg>", i)]
    vb = [round(float(x), 2) for x in re.search(r"viewBox='([-\d. ]+)'", svg).group(1).split()]
    vb = [int(v) if v.is_integer() else v for v in vb]
    conns = [m for m in re.findall(r"<path d='([^']+)' id='[^']+'/>", svg)]
    conns += [[int(v) for v in m] for m in re.findall(r"<line x1='(-?\d+)' y1='(-?\d+)' x2='(-?\d+)' y2='(-?\d+)' id='[^']+'/>", svg)]
    nodes = []
    pat = (r'<image class="circle-image" x="(-?\d+)" y="(-?\d+)" width="(\d+)" height="(\d+)" xlink:href="([^"]+)" />\s*'
           r'<a xlink:href="([^"#]+)#"><use x="-?\d+" y="-?\d+" id="n\d+" data-hover="[^"]+" xlink:href="#(\w+)"/></a>')
    for x, y, w, hh, icon, ref, frame in re.findall(pat, svg):
        big = frame.startswith("notable") or frame.startswith("keystone")
        nodes.append({"x": int(x), "y": int(y), "w": int(w), "h": int(hh), "url": icon,
                      "i": urllib.parse.unquote(icon.rsplit("/", 1)[1]).replace(" ", "_"),
                      "b": 1 if big else 0, "f": 240 if big else 150, "ref": ref.rsplit("/", 1)[-1]})
    art = re.search(r'xlink:href="([^"]+BaseClassIllustrations[^"]+)"', svg)
    bg = re.search(r"https?://cdn\.poe2db\.tw/image/character-classes/backgrounds/[^\"') ]+", h)
    return {"vb": vb, "c": conns, "nodes": nodes, "art": art and art.group(1), "bg": bg and bg.group(0)}


def choices(blk, own):
    ul = re.search(r"<ul>(.*?)</ul>", blk, re.S)
    if not ul:
        return []
    out = []
    for li in re.findall(r"<li>(.*?)</li>", ul.group(1), re.S):
        parts = [re.sub(r"^(\s|<img[^>]*>)+", "", p) for p in re.split(r"<br\s*/?>", li)]
        parts = [p for p in parts if norm(p) and norm(p) not in own and not is_system(p)]
        if parts:
            out.append(f"{len(out) + 1}. " + "<br/>".join(parts))
    return out


def parse_passives(h):
    out = {}
    for blk in h.split('<div class="col">')[1:]:
        m = re.search(r'<a class="PassiveSkills"[^>]*href="([^"#]+)"[^>]*>([^<]*)</a>', blk)
        if m:
            mods = re.findall(r'<div class="(?:implicitMod|explicitMod)">(.*?)</div>', blk, re.S)
            mods += choices(blk, {norm(x) for x in mods})
            out.setdefault(m.group(1).rsplit("/", 1)[-1], (html.unescape(m.group(2)), mods))
    return out


GEM_ROWS = {"property": "p", "requirements": "p", "secDescrText": "d", "explicitMod": "m",
            "qualityMod": "qm", "hybridProperty": "p", "ItemType align-middle": "t"}


def parse_gem(h):
    h = h[h.index('<div class="newItemPopup'):]
    h = h[:h.index('<div class="itemboximage">') + 400]
    head = re.search(r'<div class="itemName">\s*<span class="lc">(.*?)</span>', h, re.S)
    tl = clean(re.search(r'<div class="itemName typeLine">\s*<span class="lc">(.*?)</span>', h, re.S).group(1))
    name, tl = (clean(head.group(1)), tl) if head else (tl, "")
    icon = re.search(r'<div class="itemboximage">\s*<img[^>]* src="([^"]+)"', h)
    if not name or not icon:
        return None, None
    icon = icon.group(1)
    body = h[h.index('<div class="content">'):h.index('<div class="itemboximage">')]
    rows = []
    pat = (r'<(div|span) class="(property|requirements|separator|secDescrText|explicitMod|qualityMod|hybridProperty|'
           r'ItemType align-middle|quality-text|default fst-italic)"\s*>(.*?)</\1>')
    for _, cls, inner in re.findall(pat, body, re.S):
        if cls == "separator":
            if rows and rows[-1][0] != "-":
                rows.append(["-"])
        elif cls == "quality-text":
            rows.append(["qh", clean(inner)])
        elif cls == "default fst-italic":
            if rows and rows[-1][0] != "-":
                rows.append(["-"])
            rows.append(["f", clean(inner)])
        else:
            txt = clean(inner)
            if not txt:
                continue
            if GEM_ROWS[cls] == "t":
                while rows and rows[-1][0] == "-":
                    rows.pop()
            rows.append([GEM_ROWS[cls], txt])
    rows = [r for i, r in enumerate(rows) if r[0] != "t" or (i + 1 < len(rows) and rows[i + 1][0] not in ("t", "-", "qh", "f"))]
    while rows and rows[-1][0] == "-":
        rows.pop()
    return {"n": name, "tl": tl, "r": rows}, icon


def parse_keyword(h):
    name = clean(re.search(r'class="card-header">(.*?)</h5>', h, re.S).group(1))
    body = h[h.index('<div class="keyword-body">'):]
    body = re.sub(r'^<div class="keyword-body">\s*(<div class="ItemRareSeparator"></div>)?', "", body)
    body = body[:body.rindex("</div></div>")]
    body = re.sub(r"</div>\s*</div>\s*$", "", body.strip())
    kid = re.search(r'class="card-header">\s*<a href="([^"]*)"', h).group(1).rsplit("/", 1)[-1]
    return {"n": name, "tl": "", "r": [["d", clean(body)]]}, kid


def load_js(path, marker):
    s = path.read_text(encoding="utf8")
    return json.loads(s[s.index(marker) + len(marker):s.rindex(";")])


class Importer:
    def __init__(self, fetch, assets):
        self.fetch = fetch
        self.assets = assets
        self.data = load_js(ROOT / "data/poe2.js", "const POE2 = ")
        self.old_skills = {lc: load_js(ROOT / f"data/poe2-skills/{lc}.js", "] = ") for lc in LANGS.values()}
        self.gems = {}
        self.keywords = []
        self.report = {"new classes": [], "imported trees": [], "kept trees": [], "new keywords": set(), "bad keyword links": [], "empty skill popups": [],
                       "assets": [], "missing text": []}

    def run(self):
        lists = {lc: parse_class_list(self.fetch.page(l, "Ascendancy_class"), l) for l, lc in LANGS.items()}
        ascs = [(slug, base) for slug, (base, _) in lists["en_US"].items() if slug != base]
        self.merge_classes(ascs, lists)
        trees = {}
        for c in self.data["classes"]:
            slug = c["en"].replace(" ", "_")
            tree = self.import_tree(c, slug) if slug in lists["en_US"] else None
            if tree:
                trees[c["key"]] = tree
                self.report["imported trees"].append(c["key"])
            elif c["key"] in self.data["trees"]:
                trees[c["key"]] = self.data["trees"][c["key"]]
                self.report["kept trees"].append(c["key"])
        self.data["trees"] = trees
        return self.data, self.build_skills(trees)

    def merge_classes(self, ascs, lists):
        classes = self.data["classes"]
        known = {c["en"] for c in classes}
        for slug, base in ascs:
            en = slug.replace("_", " ")
            if en in known:
                continue
            c = {"key": key_of(en), "base": base, "en": en}
            same = [i for i, x in enumerate(classes) if x["base"] == base]
            classes.insert(same[-1] + 1 if same else len(classes), c)
            self.report["new classes"].append(c["key"])
        for lc, names in self.data["names"].items():
            local = {s.replace("_", " "): n for s, (_, n) in lists.get(lc, {}).items()}
            for c in classes:
                for en in (c["en"], c["base"]):
                    if en not in names:
                        names[en] = en if lc == "en_US" else local.get(en, en)
            self.data["names"][lc] = dict(sorted(names.items()))

    def import_tree(self, c, slug):
        pages = {lc: self.fetch.page(l, slug) for l, lc in LANGS.items()}
        tree = parse_tree(pages["en_US"])
        if not tree or not tree["nodes"]:
            return None
        passives = {lc: parse_passives(h) for lc, h in pages.items()}
        self.sync_assets(c, tree)
        texts, index, nodes = [], {}, []
        for n in tree["nodes"]:
            entry = self.node_text(c["key"], n["ref"], passives)
            sig = json.dumps(entry, ensure_ascii=False, sort_keys=True)
            if sig not in index:
                index[sig] = len(texts)
                texts.append(entry)
            nodes.append({k: n[k] for k in ("x", "y", "w", "h", "i", "b", "f")} | {"t": index[sig]})
        return {"vb": tree["vb"], "c": tree["c"], "t": texts, "n": nodes}

    def node_text(self, ckey, ref, passives):
        names, descs, links = {}, {}, []
        for lc, table in passives.items():
            if ref not in table:
                self.report["missing text"].append(f"{ckey}/{ref}/{lc}")
                continue
            name, mods = table[ref]
            kept = [m for m in mods if not is_system(m) and line_text(m, lc)]
            names[lc] = name
            descs[lc] = [line_text(m, lc) for m in kept]
            for m in kept:
                self.collect_links(lc, m)
            if lc == "en_US":
                links = self.line_links(kept)
        entry = {"n": names, "d": descs}
        if links:
            entry["s"] = links
        return entry

    def collect_links(self, lc, mod):
        for url, slug in re.findall(r'<a class="gemitem" data-hover="([^"]+)" href="/[a-z]+/([^"]+)"', mod):
            self.gems.setdefault(slug, {})[lc] = url
        for url, txt in re.findall(KEYWORD, mod, re.S):
            self.keywords.append((lc, url, clean(txt).replace(HI_OPEN, "").replace(HI_CLOSE, "")))

    def line_links(self, mods):
        links = []
        for i, m in enumerate(mods):
            for slug in re.findall(r'<a class="gemitem" data-hover="[^"]+" href="/[a-z]+/([^"]+)"', m):
                links.append([i, "gem:" + slug])
            for tok, _ in re.findall(KEYWORD, m, re.S):
                if [i, "tok:" + tok] not in links:
                    links.append([i, "tok:" + tok])
        return links

    def sync_assets(self, c, tree):
        base = ROOT / "assets/poe2"
        if tree["art"]:
            self.save(tree["art"], base / "art" / f"{c['key']}.webp", always=True)
        if tree["bg"]:
            self.save(tree["bg"], base / "bg" / f"{c['key']}.webp")
        for n in tree["nodes"]:
            self.save(n["url"], base / "nodes" / n["i"])

    def save(self, url, dst, always=False):
        if dst.exists() and not always:
            return
        if not self.assets:
            if not dst.exists():
                self.report["assets"].append(f"missing {dst.relative_to(ROOT)}")
            return
        data = self.fetch.bytes(url)
        if not dst.exists() or dst.read_bytes() != data:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            self.report["assets"].append(f"wrote {dst.relative_to(ROOT)}")

    def prune(self, data, skills):
        used = {"nodes": {n["i"] for t in data["trees"].values() for n in t["n"]},
                "skills": {v["i"] for v in skills["en_US"].values() if "i" in v}}
        for folder, keep in used.items():
            for f in (ROOT / "assets/poe2" / folder).iterdir():
                if f.name not in keep:
                    f.unlink()
                    self.report["assets"].append(f"removed {f.relative_to(ROOT)}")

    def build_skills(self, trees):
        gem_keys = {}
        entries = {}
        for slug, urls in sorted(self.gems.items()):
            per = {}
            icon = None
            for l, lc in LANGS.items():
                row, ic = parse_gem(self.fetch.hover(l, urls[lc])) if lc in urls else (None, None)
                if row:
                    per[lc] = row
                    icon = ic if lc == "en_US" else icon
            if "en_US" not in per:
                flat = key_of(urllib.parse.unquote(slug)).replace("-", "")
                gem_keys[slug] = next((k for k in self.old_skills["en_US"] if k.replace("-", "") == flat), None)
                self.report["empty skill popups"].append(f"{slug} -> {gem_keys[slug]}")
                continue
            key = key_of(per["en_US"]["n"])
            gem_keys[slug] = key
            self.save(icon, ROOT / "assets/poe2/skills" / f"{key}.webp", always=True)
            entries[key] = {"per": per, "i": f"{key}.webp"}
        known_kw = {v["n"]: k for k, v in self.old_skills["en_US"].items() if k.startswith("kw-")}
        codes = {lc: l for l, lc in LANGS.items()}
        cards, ids = {}, {}
        for lc, url, alias in self.keywords:
            try:
                card, kid = parse_keyword(self.fetch.hover(codes[lc], url))
            except (AttributeError, ValueError, SystemExit) as e:
                self.report["bad keyword links"].append(f"{lc} {url} {e}")
                continue
            ids[url] = kid
            per = cards.setdefault(kid, {})
            row = per.setdefault(lc, card)
            if alias and alias not in row.setdefault("a", []):
                row["a"].append(alias)
        kw_keys = {}
        for kid, per in cards.items():
            en = per.get("en_US")
            if not en or en["n"] in GENERIC_KEYWORDS:
                continue
            key = known_kw.get(en["n"]) or "kw-" + re.sub(r"[^A-Za-z0-9]", "", en["n"].title())
            if en["n"] not in known_kw:
                self.report["new keywords"].add(en["n"])
            kw_keys[kid] = key
            for row in per.values():
                if not row.get("a"):
                    row.pop("a", None)
            entries[key] = {"per": per, "k": 1}
        used = set()
        for tree in trees.values():
            for t in tree["t"]:
                links = []
                for i, ref in t.get("s", []):
                    if ref.startswith("gem:"):
                        ref = gem_keys[ref[4:]]
                    elif ref.startswith("tok:"):
                        ref = kw_keys.get(ids.get(ref[4:]))
                    if ref and [i, ref] not in links:
                        links.append([i, ref])
                        used.add(ref)
                t.pop("s", None)
                if links:
                    t["s"] = links
        out = {lc: {} for lc in LANGS.values()}
        for key in sorted(used, key=lambda k: (k.startswith("kw-"), k)):
            for lc in LANGS.values():
                if key in entries:
                    e = entries[key]
                    row = dict(e["per"].get(lc, e["per"]["en_US"]))
                    row.update({"k": 1} if e.get("k") else {"i": e["i"]})
                elif key in self.old_skills[lc]:
                    row = self.old_skills[lc][key]
                else:
                    raise SystemExit(f"no skill data for {key} ({lc})")
                out[lc][key] = row
        return out


def write(out_dir, data, skills):
    (out_dir / "data/poe2-skills").mkdir(parents=True, exist_ok=True)
    (out_dir / "data/poe2.js").write_text(
        DATA_HEAD + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf8", newline="\n")
    for lc, table in skills.items():
        body = json.dumps(table, ensure_ascii=False, separators=(",", ":"))
        body = body.replace(HI_OPEN, "\\u0001").replace(HI_CLOSE, "\\u0002")
        (out_dir / f"data/poe2-skills/{lc}.js").write_text(
            SKILLS_HEAD.format(lc=lc) + body + ";\n", encoding="utf8", newline="\n")


def main():
    ap = argparse.ArgumentParser(description="Rebuild the Path of Exile 2 trees, node texts, skills and icons from poe2db.tw.")
    ap.add_argument("--cache", default=str(ROOT / "tools/.cache"), help="folder for downloaded pages")
    ap.add_argument("--refresh", action="store_true", help="download pages again instead of using the cache")
    ap.add_argument("--out", default=str(ROOT), help="where data/ is written (default: this repository)")
    ap.add_argument("--no-assets", action="store_true", help="do not download art, backgrounds or icons")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    imp = Importer(Fetcher(args.cache, args.refresh), not args.no_assets)
    data, skills = imp.run()
    if not args.no_assets and Path(args.out) == ROOT:
        imp.prune(data, skills)
    write(Path(args.out), data, skills)
    for k, v in imp.report.items():
        print(f"{k}: {len(v)}", *sorted(v)[:40] if v else [])
    print(f"classes {len(data['classes'])}, trees {len(data['trees'])}, "
          f"nodes {sum(len(t['n']) for t in data['trees'].values())}, skills+effects {len(skills['en_US'])}")


if __name__ == "__main__":
    main()
