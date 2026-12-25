"""Structural checks against a separately transcribed publication proof."""
import json
from overlay_check import expected
import posixpath
import sys
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path
from urllib.parse import unquote, urlsplit


INPUTS = Path(__file__).resolve().parents[1] / "inputs"
DRAFT = INPUTS / "draft"
X = "{http://www.w3.org/1999/xhtml}"
P = "{http://www.idpf.org/2007/opf}"
N = "{http://www.daisy.org/z3986/2005/ncx/}"
TYPE = "{http://www.idpf.org/2007/ops}type"
BOOK = {
    "coast": ("一、潮线与芦苇", ["tide", "reed"], "yes"),
    "marsh": ("二、滩涂生境", ["bird", "salt"], "yes"),
    "key": ("图例", ["map"], "no"),
}
TITLES = dict(tide="找潮线", reed="芦苇荡", bird="观鸟点", salt="盐度层", map="阅读地图")
PAGES = [("1", "coast#tide-p1"), ("2", "coast#tide-p2"), ("14", "coast#reed-p14"),
         ("6", "marsh#bird-p6"), ("9", "marsh#salt-p9"), ("附1", "key#map-p1")]
LINKS = {
    "tide": ["coast#reed-bank", "coast#tide-bank"],
    "reed": ["coast#tide-bank", "marsh#salt-layer"],
    "bird": ["coast#reed", "coast#tide"],
    "salt": ["marsh#bird-flight", "key#map-symbols", "coast#reed-bank"],
    "map": ["marsh#bird", "marsh#salt"],
}
NOTES = [
    ("coast", "以同一次低潮的水痕为准。", ["coast#tide-r", "coast#reed-s", "marsh#bird-u"]),
    ("coast", "芦苇线只在夏季记录。", ["coast#tide-s", "coast#reed-r"]),
    ("marsh", "拐点在图中用空心点表示。", ["marsh#bird-v", "key#map-r"]),
    ("marsh", "盐度断面与水线垂直。", ["marsh#salt-u"]),
]
LABELS = {
    "package": "ZIP 首项、文件清单、容器及插图原件",
    "spine": "出版元数据、资源声明及线性阅读顺序",
    "body": "卷标题、选文顺序、原文与锚点命名",
    "links": "旧链接重定向、卷内外引用和图像定位",
    "notes": "脚注归卷、正文调用编号与实际目标",
    "backlinks": "逐条脚注能按顺序返回所有调用点",
    "toc": "新版双层目录和按正文出现顺序的页码表",
    "ncx": "旧版两级目录与先序播放编号",
    "matches": "各设备与各篇终校正文的最大配对数",
    "variants": "全部设备合并后按可见结果去重的精确数量",
    "coverage": "所有码点上各颜色在不同合并结果中的支持数",
    "samples": "三个代表样本的逐色 UTF-16 极大区间",
}


def target(src, href):
    uri = urlsplit(href)
    raw = unquote(uri.path)
    if uri.scheme or uri.netloc or uri.query or raw.startswith("/") or "\\" in raw:
        return None
    path = posixpath.normpath(posixpath.join(posixpath.dirname(src), raw)) if raw else src
    return path + ("#" + unquote(uri.fragment) if uri.fragment else "")


def uri(short):
    return "Text/" + short.replace("#", ".xhtml#")


def text(s):
    return (s or "").strip()


def tree(node, src="", skip_refs=False):
    attrs = dict(node.attrib)
    for key in ("href", "src"):
        if key in attrs:
            if skip_refs:
                attrs[key] = "*"
            else:
                attrs[key] = target(src, attrs[key])
    value = "*" if skip_refs and node.get(TYPE) == "noteref" else text(node.text)
    return (node.tag, attrs, value, [(tree(c, src, skip_refs), text(c.tail)) for c in node])


def same(node, tag, attrs=None, value="", count=0):
    return (node.tag == tag and node.attrib == (attrs or {}) and text(node.text) == value
            and len(node) == count and all(not text(child.tail) for child in node))


def anchor(node, src, label, href):
    return (same(node, X + "a", {"href": node.get("href")}, label)
            and target(src, node.attrib["href"]) == href)


def spine(doc):
    path = "package.opf"
    old = ET.parse(DRAFT / path).getroot()
    if not same(doc, old.tag, old.attrib, count=3) or tree(doc[0]) != tree(old[0]):
        return False
    if not same(doc[1], P + "manifest", count=6) or not same(doc[2], P + "spine", {"toc": "ncx"}, count=3):
        return False
    manifest = {item.get("id"): tree(item, path) for item in doc[1]}
    if any(tree(item, path) != manifest.get(item.get("id")) for item in old[1][:3]):
        return False
    for (file, (_, _, linear)), ref in zip(BOOK.items(), doc[2]):
        item = ET.Element(P + "item", {"id": file, "href": "Text/" + file + ".xhtml",
                                       "media-type": "application/xhtml+xml"})
        if manifest.get(file) != tree(item, path) or not same(
                ref, P + "itemref", {"idref": file, "linear": linear}):
            return False
    return True


def body(docs):
    originals = {a.get("data-key"): a for f in (DRAFT / "Text").glob("*.xhtml")
                 for a in ET.parse(f).iter(X + "article")}
    for name, (title, keys, _) in BOOK.items():
        root = docs[name]
        if not (same(root, X + "html", {"{http://www.w3.org/XML/1998/namespace}lang": "zh"}, count=2)
                and same(root[0], X + "head", count=1) and same(root[0][0], X + "title", value=title)
                and same(root[1], X + "body", count=len(root[1]))):
            return False
        for idx, key in enumerate(keys):
            original = originals[key]
            for e in original.iter():
                if "id" in e.attrib:
                    e.set("id", key if e is original else key + "-" + e.get("id"))
            if tree(root[1][idx], skip_refs=True) != tree(original, skip_refs=True):
                return False
        if any(e.tag != X + "aside" for e in root[1][len(keys):]):
            return False
    return True


def links(docs):
    for name, (_, keys, _) in BOOK.items():
        src = "Text/" + name + ".xhtml"
        for i, key in enumerate(keys):
            article = docs[name][1][i]
            targets = [target(src, a.attrib["href"]) for a in article.iter(X + "a")
                       if a.get(TYPE) != "noteref"]
            images = [target(src, img.attrib["src"]) for img in article.iter(X + "img")]
            if targets != list(map(uri, LINKS[key])) or images != (["Images/key.svg"] if key == "map" else []):
                return False
    return True


def note_checks(docs, reverse):
    actual = {}
    for file, root in docs.items():
        src = "Text/" + file + ".xhtml"
        notes = list(root[1].findall(X + "aside"))
        expected = [(i, n) for i, n in enumerate(NOTES, 1) if n[0] == file]
        if len(notes) != len(expected):
            return False
        for node, (i, (_, content, refs)) in zip(notes, expected):
            if reverse:
                if len(node) != len(refs) + 1 or not all(
                        anchor(node[j], src, f"返回{j}", uri(addr)) for j, addr in enumerate(refs, 1)):
                    return False
            elif not (same(node, X + "aside", {TYPE: "footnote", "id": f"fn-{i}"}, count=len(node))
                      and same(node[0], X + "p", value=content)):
                return False
        for a in root.iter(X + "a"):
            if a.get(TYPE) == "noteref":
                addr = file + "#" + a.attrib["id"]
                if addr in actual:
                    return False
                actual[addr] = (text(a.text), target(src, a.attrib["href"]))
    wanted = {ref: (f"[{i}]", uri(f"{file}#fn-{i}"))
              for i, (file, _, refs) in enumerate(NOTES, 1) for ref in refs}
    return reverse or actual == wanted


def menu():
    for file, (title, keys, _) in BOOK.items():
        path = f"Text/{file}.xhtml"
        yield title, path, [(TITLES[k], path + "#" + k, []) for k in keys]


def toc(doc):
    old = ET.parse(DRAFT / "nav.xhtml").getroot()

    def listing(ol, items):
        return same(ol, X + "ol", count=len(items)) and all(
            same(li, X + "li", count=2 if sub else 1) and anchor(li[0], "nav.xhtml", label, href)
            and (not sub or listing(li[1], sub))
            for li, (label, href, sub) in zip(ol, items))

    if not listing(doc[1][0][1], list(menu())) or not listing(
            doc[1][1][1], [(label, uri(addr), []) for label, addr in PAGES]):
        return False
    for root in (old, doc):
        for nav in root[1]:
            nav[1].clear()
    return tree(doc) == tree(old)


def ncx(doc):
    old = ET.parse(DRAFT / "toc.ncx").getroot()
    nums = iter(range(1, 9))

    def point(node, label, href, sub):
        seq = str(next(nums))
        return (same(node, N + "navPoint", {"id": "pt" + seq, "playOrder": seq}, count=2 + len(sub))
                and same(node[0], N + "navLabel", count=1)
                and same(node[0][0], N + "text", value=label)
                and same(node[1], N + "content", {"src": node[1].get("src")})
                and target("toc.ncx", node[1].attrib["src"]) == href
                and all(point(child, *item) for child, item in zip(node[2:], sub)))
    if not same(doc[2], N + "navMap", count=3) or not all(point(p, *item) for p, item in zip(doc[2], menu())):
        return False
    doc[2].clear()
    old[2].clear()
    return tree(doc) == tree(old)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


def exact(actual, correct):
    if type(actual) != type(correct):
        return False
    if isinstance(correct, dict):
        return actual.keys() == correct.keys() and all(exact(actual[k], v) for k, v in correct.items())
    if isinstance(correct, list):
        return len(actual) == len(correct) and all(exact(a, b) for a, b in zip(actual, correct))
    return actual == correct


def highlights(path, verdict):
    fields = {'matches', 'variants', 'coverage', 'samples'}
    try:
        if path.stat().st_size > 8_000_000:
            return
        got = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
        if not isinstance(got, dict) or set(got) != TITLES.keys():
            return
        if any(not isinstance(v, dict) or not v.keys() <= fields for v in got.values()):
            return
    except (OSError, ValueError, RecursionError):
        return
    proof = expected(INPUTS)
    for field in fields:
        verdict[field] = all(exact(got[k].get(field), v[field]) for k, v in proof.items())


def grade(workspace):
    verdict = dict.fromkeys(LABELS, False)
    highlights(workspace / "out/highlights.json", verdict)
    path = workspace / "out/coast.epub"
    files = {"mimetype", "META-INF/container.xml", "Book/Images/key.svg", "Book/nav.xhtml",
             "Book/toc.ncx", "Book/package.opf", *[f"Book/Text/{file}.xhtml" for file in BOOK]}
    try:
        with zipfile.ZipFile(path) as z:
            entries = z.infolist()
            names = [e.filename for e in entries if not e.is_dir()]
            if sum(e.file_size for e in entries) > 8_000_000:
                return verdict
            data = {name: z.read(name) for name in files.intersection(names)}
            verdict["package"] = (
                set(names) == files and len(set(z.namelist())) == len(entries)
                and entries[0].filename == "mimetype" and entries[0].compress_type == zipfile.ZIP_STORED
                and data["mimetype"] == b"application/epub+zip"
                and data["META-INF/container.xml"] == (INPUTS / "META-INF/container.xml").read_bytes()
                and data["Book/Images/key.svg"] == (DRAFT / "Images/key.svg").read_bytes())
    except (OSError, ValueError, IndexError, RuntimeError, EOFError, zipfile.BadZipFile, zlib.error):
        return verdict

    def parse(file):
        raw = data["Book/" + file].decode("utf-8-sig")
        if "<!DOCTYPE" in raw:
            raise ValueError
        return ET.fromstring(raw)

    docs = {}
    for name in BOOK:
        try:
            docs[name] = parse(f"Text/{name}.xhtml")
        except (KeyError, ValueError, ET.ParseError):
            pass
    checks = {
        "spine": lambda: spine(parse("package.opf")),
        "body": lambda: body(docs),
        "links": lambda: links(docs),
        "notes": lambda: len(docs) == 3 and note_checks(docs, False),
        "backlinks": lambda: len(docs) == 3 and note_checks(docs, True),
        "toc": lambda: toc(parse("nav.xhtml")),
        "ncx": lambda: ncx(parse("toc.ncx")),
    }
    for key, check in checks.items():
        try:
            verdict[key] = check()
        except (IndexError, ValueError, KeyError, TypeError, RecursionError, ET.ParseError):
            pass
    return verdict


if __name__ == "__main__":
    verdict = grade(Path(sys.argv[1]))
    passed = all(verdict.values())
    checks = [dict(id=k, passed=ok, detail=LABELS[k]) for k, ok in verdict.items()]
    print(json.dumps(dict(passed=passed, checks=checks)))
    sys.exit(0 if passed else 1)
