#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""站点生成脚本：扫描每个专题文件夹，生成首页、专题列表页、文章页和关于页。

写完或修改文章后，在仓库根目录运行：
    python3 _build/build.py

目录约定：
    <专题>/_category.json     专题信息：title、description、order
    <专题>/<文章名>.md        文章（Markdown，开头写 title / date / description）
    about.md                  关于页
    site.json                 站点信息
"""
import html
import json
import pathlib
import re
import sys
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP = {"assets", "_build", "_template", "Miles"}   # Miles 为 Obsidian 私人笔记目录，不进站点
SITE = {}

FAVICON = ("%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23111'/%3E"
           "%3Ctext x='32' y='44' font-family='Helvetica,Arial' font-size='34' font-weight='600' fill='%23fff' "
           "text-anchor='middle'%3EM%3C/text%3E%3C/svg%3E")


# ---------- Markdown 转换（够用的子集：标题、段落、列表、代码块、引用、表格、图片、链接、粗斜体、行内代码） ----------
def _inline(text):
    stash = []

    def keep(fragment):
        stash.append(fragment)
        return "\x00%d\x00" % (len(stash) - 1)

    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", lambda m: keep("<code>%s</code>" % m.group(1)), text)
    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
                  lambda m: keep('<img src="%s" alt="%s" loading="lazy">' % (m.group(2), m.group(1))), text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                  lambda m: keep('<a href="%s">%s</a>' % (m.group(2), m.group(1))), text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: stash[int(m.group(1))], text)


_LIST = re.compile(r"^(\s*)([-*+]|\d+\.)\s+(.*)$")
_HR = re.compile(r"^\s*(-{3,}|\*{3,})\s*$")
_CELLSEP = re.compile(r"^\s*\|?\s*:?-{3,}.*\|")


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _parse_list(lines, i):
    first = _LIST.match(lines[i])
    indent, ordered = len(first.group(1)), first.group(2)[0].isdigit()
    items = []
    while i < len(lines):
        m = _LIST.match(lines[i])
        if not m or len(m.group(1)) != indent:
            break
        content = [m.group(3)]
        i += 1
        while i < len(lines) and lines[i].strip() and (len(lines[i]) - len(lines[i].lstrip())) > indent \
                and not _LIST.match(lines[i]):
            content.append(lines[i].strip())
            i += 1
        item = _inline(" ".join(content))
        if i < len(lines) and _LIST.match(lines[i]) and len(_LIST.match(lines[i]).group(1)) > indent:
            sub, i = _parse_list(lines, i)
            item += sub
        items.append("<li>%s</li>" % item)
    tag = "ol" if ordered else "ul"
    return "<%s>%s</%s>" % (tag, "".join(items), tag), i


def _parse_table(lines, i):
    rows = [_cells(lines[i])]
    i += 2
    while i < len(lines) and lines[i].strip() and "|" in lines[i]:
        rows.append(_cells(lines[i]))
        i += 1
    head = "".join("<th>%s</th>" % _inline(c) for c in rows[0])
    body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % _inline(c) for c in r) for r in rows[1:])
    return "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (head, body), i


def _starts_block(line):
    s = line.lstrip()
    return (not s.strip() or s.startswith(("#", ">", "```")) or bool(_LIST.match(line))
            or bool(_HR.match(line)) or ("|" in line and bool(_CELLSEP.match(line))))


def md_to_html(src):
    out, i, heading_no = [], 0, 0
    lines = src.split("\n")
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.lstrip().startswith("```"):
            lang, buf = line.lstrip()[3:].strip(), []
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            cls = ' class="language-%s"' % html.escape(lang) if lang else ""
            out.append("<pre><code%s>%s\n</code></pre>" % (cls, html.escape("\n".join(buf), quote=False)))
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if m:
            heading_no += 1
            level = len(m.group(1))
            out.append('<h%d id="s%d">%s<a class="anchor" href="#s%d" aria-label="段落链接"></a></h%d>'
                       % (level, heading_no, _inline(m.group(2)), heading_no, level))
            i += 1
            continue
        if _HR.match(line):
            out.append("<hr>")
            i += 1
            continue
        if line.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i][1:].lstrip())
                i += 1
            out.append("<blockquote>%s</blockquote>" % md_to_html("\n".join(buf)))
            continue
        if _LIST.match(line):
            block, i = _parse_list(lines, i)
            out.append(block)
            continue
        if i + 1 < len(lines) and _CELLSEP.match(lines[i + 1]):
            block, i = _parse_table(lines, i)
            out.append(block)
            continue
        if line.lstrip().startswith("<"):
            out.append(line)
            i += 1
            continue
        buf = []
        while i < len(lines) and not _starts_block(lines[i]):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % _inline(" ".join(buf)))
    return "\n".join(out)


# ---------- 读取文章与专题 ----------
def split_front_matter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip("\"'")
    return meta, text[m.end():]


def load_markdown(path, url):
    meta, body = split_front_matter(path.read_text(encoding="utf-8"))
    for key in ("title", "date"):
        if not meta.get(key):
            sys.exit("错误：%s 缺少 %s，请在文件开头的 --- 之间补上 %s: ..." % (path.relative_to(ROOT), key, key))
    return {"title": meta["title"], "date": meta["date"], "description": meta.get("description", ""),
            "url": url, "body": md_to_html(body), "source": path}


def scan():
    categories = []
    for folder in sorted(ROOT.iterdir()):
        if not folder.is_dir() or folder.name.startswith((".", "_")) or folder.name in SKIP:
            continue
        info = {}
        if (folder / "_category.json").exists():
            info = json.loads((folder / "_category.json").read_text(encoding="utf-8"))
        notes = []
        for f in sorted(folder.iterdir()):
            if f.name.startswith(("_", ".")):
                continue
            if f.is_file() and f.suffix == ".md":
                notes.append(load_markdown(f, "%s/%s/index.html" % (folder.name, f.stem)))
        if not info and not notes:
            sys.exit("错误：文件夹 %s 缺少 _category.json，请按 _template/_category.json 的样子补一个。" % folder.name)
        notes.sort(key=lambda n: (n["date"], n["title"]), reverse=True)
        categories.append({"name": folder.name, "title": info.get("title", folder.name),
                           "description": info.get("description", ""), "order": info.get("order", 99),
                           "url": "%s/index.html" % folder.name, "notes": notes})
    categories.sort(key=lambda c: (c["order"], c["title"]))
    return categories


# ---------- 页面 ----------


def e(text):
    return html.escape(str(text), quote=True)


GITHUB = '<a class="nav-cta" href="%s" target="_blank" rel="noopener" aria-label="GitHub"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .5A11.5 11.5 0 0 0 .5 12a11.5 11.5 0 0 0 7.86 10.92c.58.1.79-.25.79-.56v-2c-3.2.7-3.87-1.36-3.87-1.36-.53-1.32-1.28-1.68-1.28-1.68-1.05-.71.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.75 2.7 1.25 3.36.95.1-.74.4-1.25.73-1.54-2.55-.29-5.23-1.28-5.23-5.68 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.18 1.18a11 11 0 0 1 5.8 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.41-2.69 5.38-5.25 5.67.41.36.78 1.05.78 2.13v3.16c0 .31.2.67.8.56A11.5 11.5 0 0 0 23.5 12 11.5 11.5 0 0 0 12 .5z"/></svg></a>' % e(SITE.get("github", "https://github.com/talitammd"))


NAV_CATS = []   # 吸顶导航栏里展示的专题 tab，由 main() 在 scan() 后填充


def layout(title, description, active, body, base=""):
    items = [("home", base + "index.html", "首页")]
    for c in NAV_CATS:
        items.append((c["name"], base + c["url"], c["title"]))
    items.append(("about", base + "about.html", "关于"))
    nav = "".join('<a href="%s"%s>%s</a>' % (href, ' class="active"' if key == active else "", label)
                  for key, href, label in items)
    return """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<link rel="icon" href="data:image/svg+xml,%s">
<link rel="stylesheet" href="%sassets/style.css">
</head>
<body id="top">
<div class="atmosphere" aria-hidden="true"><span class="dune dune-one"></span><span class="dune dune-two"></span><span class="dune dune-three"></span></div>
<header class="site-header">
<a class="brand" href="%sindex.html"><span class="brand-mark">M</span><span><strong>%s</strong><small>知识主页</small></span></a>
<nav class="site-nav" aria-label="主导航">%s</nav>
%s
</header>
%s
<footer class="site-footer"><span>&copy; %d %s</span><a href="#top">回到顶部</a></footer>
</body>
</html>
""" % (e(title), e(description), FAVICON, base, base, e(SITE["name"]), nav, GITHUB, body, date.today().year, e(SITE["name"]))


def render_index(categories):
    total = sum(len(c["notes"]) for c in categories)
    topics = "".join(
        '<a class="topic glass-panel" href="%s"><span class="icon-disc">%02d</span>'
        '<div><h3>%s</h3><p>%s</p></div><span class="topic-count">%d 篇 →</span></a>'
        % (e(c["url"]), i + 1, e(c["title"]), e(c["description"]), len(c["notes"]))
        for i, c in enumerate(categories)) or '<p class="empty">还没有专题。新建一个文件夹并放入 _category.json 即可。</p>'
    notes = [dict(n, category=c["title"]) for c in categories for n in c["notes"]]
    notes.sort(key=lambda n: n["date"], reverse=True)
    items = "".join(
        '<article class="timeline-item"><div class="timeline-date">%s</div><div>'
        '<a class="note-title" href="%s">%s</a><span class="note-meta">%s</span>%s</div></article>'
        % (e(n["date"]), e(n["url"]), e(n["title"]), e(n["category"]),
           "<p>%s</p>" % e(n["description"]) if n["description"] else "") for n in notes)
    lines = "".join("<span>%s</span>" % e(line) for line in SITE["hero_lines"])
    body = """
<main>
<section class="hero section">
<div class="hero-copy">
<p class="eyebrow">%s</p>
<h1>%s</h1>
<div class="hero-lines">%s</div>
<div class="action-row">
<a class="button primary" href="#topics">浏览专题</a>
<a class="button" href="about.html">关于我</a>
</div>
</div>
<div class="hero-stage" aria-hidden="true">
<article class="portrait-device glass-panel"><div class="monogram">M</div>
<div class="portrait-caption"><span>%s</span><strong>%s</strong></div></article>
<article class="floating-card glass-panel card-one"><span class="icon-disc">01</span><p><strong>%d</strong>个专题，按文件夹归档</p></article>
<article class="floating-card glass-panel card-two dark-glass"><span class="icon-disc">02</span><p><strong>%d</strong>篇文章，持续更新</p></article>
<article class="floating-card glass-panel card-three"><span class="icon-disc">03</span><p>%s</p></article>
</div>
</section>

<section class="section" id="topics">
<div class="section-heading centered"><p class="eyebrow">Topics</p><h2>按主题归档的知识。</h2></div>
<div class="topic-grid">%s</div>
</section>

<section class="section split-section" id="notes">
<div class="section-heading sticky-heading"><p class="eyebrow">Notes</p><h2>全部文章。</h2><p class="quiet-copy">共 %d 篇，按时间从新到旧排列。</p></div>
<div class="timeline glass-panel">%s</div>
</section>
</main>
<section class="about-band glass-panel" id="about">
<div><p class="eyebrow">About</p><h2>关于 %s。</h2><p>%s</p></div>
<div class="action-row"><a class="button" href="about.html">关于页</a><a class="button primary" href="%s" target="_blank" rel="noopener">GitHub</a></div>
</section>
""" % (e(SITE["eyebrow"]), e(SITE["hero_title"]), lines, e(SITE["card_role"]), e(SITE["card_caption"]),
       len(categories), total, e(SITE["card_three"]), topics, total, items, e(SITE["name"]), e(SITE["intro"]),
       e(SITE.get("github", "https://github.com/talitammd")))
    return layout(SITE["title"], SITE["description"], "home", body)


def render_category(category):
    items = "".join(
        '<a class="detail-item" href="%s"><div class="timeline-date">%s</div><div><h2>%s</h2>%s</div></a>'
        % ("../" + e(n["url"]), e(n["date"]), e(n["title"]),
           "<p>%s</p>" % e(n["description"]) if n["description"] else "") for n in category["notes"]) \
        or '<p class="empty">这个专题下还没有文章。</p>'
    body = """
<main class="detail-page">
<nav class="breadcrumb"><a href="../index.html">首页</a><span>/</span><span>%s</span></nav>
<header class="page-hero"><p class="eyebrow">Topic</p><h1>%s</h1><p>%s</p><p class="page-meta">%d 篇文章</p></header>
<div class="detail-list">%s</div>
</main>
""" % (e(category["title"]), e(category["title"]), e(category["description"]), len(category["notes"]), items)
    return layout("%s · %s" % (category["title"], SITE["title"]), category["description"], category["name"], body, "../")


def render_article(note, category):
    body = """
<main class="detail-page">
<nav class="breadcrumb"><a href="../../index.html">首页</a><span>/</span><a href="../../%s">%s</a><span>/</span><span>%s</span></nav>
<div class="post-wrap"><article class="post">
<header class="page-hero"><h1>%s</h1><p class="page-meta"><time datetime="%s">%s</time></p></header>
%s
</article></div>
</main>
""" % (e(category["url"]), e(category["title"]), e(note["title"]), e(note["title"]),
       e(note["date"]), e(note["date"]), note["body"])
    return layout("%s · %s" % (note["title"], SITE["title"]), note["description"], category["name"], body, "../../")


def render_about():
    meta, body = split_front_matter((ROOT / "about.md").read_text(encoding="utf-8"))
    content = """
<main class="detail-page">
<nav class="breadcrumb"><a href="index.html">首页</a><span>/</span><span>关于</span></nav>
<div class="post-wrap"><article class="post">
<header class="page-hero"><p class="eyebrow">About</p><h1>%s</h1></header>
%s
</article></div>
</main>
""" % (e(meta.get("title", "关于")), md_to_html(body))
    return layout("关于 · %s" % SITE["title"], SITE["description"], "about", content)


MANIFEST = ROOT / "_build" / ".manifest.json"   # 记录生成过的页面，源文件删除后据此清理旧页面


def write(rel, text, generated):
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    generated.append(rel)


def clean_stale(generated):
    if not MANIFEST.exists():
        return
    for rel in json.loads(MANIFEST.read_text(encoding="utf-8")):
        if rel in generated:
            continue
        path = ROOT / rel
        if path.exists():
            path.unlink()
        folder = path.parent
        while folder != ROOT and folder.exists() and not any(folder.iterdir()):   # 只移除空文件夹
            folder.rmdir()
            folder = folder.parent


def main():
    global SITE, NAV_CATS
    SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    categories = scan()
    NAV_CATS = categories
    generated = []
    write("index.html", render_index(categories), generated)
    for category in categories:
        write(category["name"] + "/index.html", render_category(category), generated)
        for note in category["notes"]:
            write(note["url"], render_article(note, category), generated)
    write("about.html", render_about(), generated)
    clean_stale(generated)
    MANIFEST.write_text(json.dumps(generated, ensure_ascii=False), encoding="utf-8")
    print("已生成：首页 + %d 个专题 + %d 篇文章 + 关于页"
          % (len(categories), sum(len(c["notes"]) for c in categories)))


if __name__ == "__main__":
    main()
