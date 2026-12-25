"""Migrate article and note identities before rewriting any link."""
from overlay import migrate

import copy
import json
import posixpath
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urldefrag
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile


X = "{http://www.w3.org/1999/xhtml}"
E = "{http://www.idpf.org/2007/ops}"
P = "{http://www.idpf.org/2007/opf}"
N = "{http://www.daisy.org/z3986/2005/ncx/}"
ET.register_namespace("epub", E[1:-1])
ET.register_namespace("dc", "http://purl.org/dc/elements/1.1/")


def resolve(path, href):
    file, frag = urldefrag(href)
    target = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(file))) if file else path
    return target, unquote(frag)


def relative(source, dest, frag):
    return posixpath.relpath(dest, posixpath.dirname(source)) + ("#" + frag if frag else "")


def xml(root):
    ET.register_namespace("", root.tag[1:].split("}")[0])
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def solve(workspace):
    base = workspace / "inputs"
    draft = base / "draft"
    volumes = json.loads((base / "edition.json").read_text(encoding="utf-8"))
    # Apply the signed proof.
    volumes[0].update(title="一、潮线与芦苇", articles=["tide", "reed"])
    volumes[1]["articles"] = ["bird", "salt"]
    docs = {f.relative_to(draft).as_posix(): ET.parse(f).getroot()
            for f in draft.glob("*/*.xhtml")}
    articles = {a.get("data-key"): (src, a) for src, doc in docs.items()
                for a in doc.iter(X + "article")}
    notes = {(src, a.get("id")): a for src, doc in docs.items() for a in doc.iter(X + "aside")}
    migrated = {("Images/key.svg", ""): ("Images/key.svg", "")}
    chapters, links, calls, pages = {}, [], {}, []
    for v in volumes:
        path = v["path"] = f'Text/{v["file"]}.xhtml'
        root = chapters[path] = copy.deepcopy(docs["Text/south.xhtml"])
        root.find(f"{X}head/{X}title").text = v["title"]
        body = root.find(X + "body")
        body.clear()
        for key in v["articles"]:
            src, article = articles[key]
            body.append(article)
            for node in article.iter():
                old = node.get("id")
                if old:
                    new = key if node is article else key + "-" + old
                    migrated[src, old] = path, new
                    node.set("id", new)
                if node.get(E + "type") == "pagebreak":
                    pages.append((node.get("title"), path + "#" + node.get("id")))
                for attr in ("href", "src"):
                    if attr not in node.attrib:
                        continue
                    target = resolve(src, node.get(attr))
                    links.append((path, node, attr, target))
                    if node.get(E + "type") == "noteref":
                        calls.setdefault(target, []).append((path, node))
    migrated["Text/misc.xhtml", "legend"] = migrated["Text/misc.xhtml", "symbols"]
    for i, (target, refs) in enumerate(calls.items(), 1):
        path = refs[0][0]
        note = notes[target]
        note.set("id", f"fn-{i}")
        migrated[target] = path, note.get("id")
        chapters[path].find(X + "body").append(note)
        for j, (dest, ref) in enumerate(refs, 1):
            ref.text = f"[{i}]"
            ET.SubElement(note, X + "a", href=relative(path, dest, ref.get("id"))).text = f"返回{j}"
    for path, node, attr, target in links:
        node.set(attr, relative(path, *migrated[target]))

    opf, nav, ncx = [ET.parse(draft / f).getroot() for f in ("package.opf", "nav.xhtml", "toc.ncx")]
    manifest, spine = opf.find(P + "manifest"), opf.find(P + "spine")
    manifest.remove(manifest.find("*[@id='sample']"))
    spine[:] = []
    toc, listing = nav.iter(X + "nav")
    ol, page_ol = toc.find(X + "ol"), listing.find(X + "ol")
    nav_map = ncx.find(N + "navMap")
    ol.clear()
    page_ol.clear()
    nav_map.clear()
    for title, href in pages:
        ET.SubElement(ET.SubElement(page_ol, X + "li"), X + "a", href=href).text = title

    serial = 0

    def add(parent, ncx_parent, title, href):
        nonlocal serial
        serial += 1
        li = ET.SubElement(parent, X + "li")
        ET.SubElement(li, X + "a", href=href).text = title
        point = ET.SubElement(ncx_parent, N + "navPoint", id=f"pt{serial}", playOrder=str(serial))
        ET.SubElement(ET.SubElement(point, N + "navLabel"), N + "text").text = title
        ET.SubElement(point, N + "content", src=href)
        return li, point

    for v in volumes:
        ET.SubElement(manifest, P + "item", id=v["file"], href=v["path"],
                      **{"media-type": "application/xhtml+xml"})
        ET.SubElement(spine, P + "itemref", idref=v["file"], linear=v["linear"])
        li, point = add(ol, nav_map, v["title"], v["path"])
        sub = ET.SubElement(li, X + "ol")
        for key in v["articles"]:
            title = articles[key][1].findtext(X + "h1")
            add(sub, point, title, v["path"] + "#" + key)
    out = workspace / "out"
    out.mkdir(exist_ok=True)
    migrate(base, out, articles)
    with ZipFile(out / "coast.epub", "w", ZIP_DEFLATED) as z:
        z.writestr("mimetype", b"application/epub+zip", compress_type=ZIP_STORED)
        z.write(base / "META-INF/container.xml", "META-INF/container.xml")
        z.write(draft / "Images/key.svg", "Book/Images/key.svg")
        for filename, root in {"package.opf": opf, "nav.xhtml": nav, "toc.ncx": ncx, **chapters}.items():
            z.writestr("Book/" + filename, xml(root))


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
