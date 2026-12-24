#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenerate a latest-only static site from report text files.

This file is used by both public mirrors. Set SITE_KIND below:
  leadership — 中國報告入口（只顯示最新一期中國高層動向）
  hot        — 中國熱門事件深度報導（只顯示最新一期熱門事件）
Source .txt files in /workspace/china-leadership-reports/ are never modified.
"""

from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

REPORT_DIR = Path("/workspace/china-leadership-reports")
SITE_DIR = Path(__file__).resolve().parent

# --- site config (edit this block per repo) ---
SITE_KIND = "leadership"
# ----------------------------------------------

if SITE_KIND == "leadership":
    SITE_TITLE = "中國報告入口"
    SERIES_FILTER = "a"
    SERIES_HEADING = "最新一期 中國高層動向"
    STANDFIRST = "本站只刊登最新一期中國高層動向。"
    DEFAULT_DESC = "《深挖洞》中國高層動向公開鏡像，只刊登最新一期。"
    HOME_HREF_LABEL = "中國報告入口"
    PAGES_URL = "https://6doeditor.github.io/china-reports/"
    CROSS_URL = "https://6doeditor.github.io/china-hot-events/"
    CROSS_LABEL = "中國熱門事件深度報導"
elif SITE_KIND == "hot":
    SITE_TITLE = "中國熱門事件深度報導"
    SERIES_FILTER = "b"
    SERIES_HEADING = "最新一期 中國熱門事件深度報導"
    STANDFIRST = "本站只刊登最新一期中國熱門事件深度報導。"
    DEFAULT_DESC = "《深挖洞》中國熱門事件深度報導公開鏡像，只刊登最新一期。"
    HOME_HREF_LABEL = "中國熱門事件深度報導"
    PAGES_URL = "https://6doeditor.github.io/china-hot-events/"
    CROSS_URL = "https://6doeditor.github.io/china-reports/"
    CROSS_LABEL = "中國報告入口"
else:
    raise SystemExit(f"未知 SITE_KIND：{SITE_KIND}")

LATEST_ONLY = True

EDITIONS = {
    "早報": {"slug": "am", "label": "早報", "series": "a", "rank": 1},
    "午報": {"slug": "noon", "label": "午報", "series": "a", "rank": 2},
    "晚報": {"slug": "pm", "label": "晚報", "series": "a", "rank": 3},
    "熱門事件": {"slug": "hot", "label": "熱門事件", "series": "b", "rank": 0},
}

SERIES_NAME = {
    "a": "中國高層動向",
    "b": "中國熱門事件深度報導",
}

WEEKDAYS = "週一 週二 週三 週四 週五 週六 週日".split()

FNAME_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})-(?P<edition>早報|午報|晚報|熱門事件)\.txt$"
)
URL_RE = re.compile(r"https?://[^\s<>\"']+")
TRAIL_PUNCT = ".,;:!?)]}>，。；：！？、」』》】）…—–-"


def weekday_zh(iso: str) -> str:
    y, m, d = (int(x) for x in iso.split("-"))
    return WEEKDAYS[date(y, m, d).weekday()]


def display_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{y}年{int(m)}月{int(d)}日"


def load_reports() -> list[dict]:
    reports: list[dict] = []
    if not REPORT_DIR.is_dir():
        raise SystemExit(f"找不到報告目錄：{REPORT_DIR}")
    for path in sorted(REPORT_DIR.glob("*.txt")):
        m = FNAME_RE.match(path.name)
        if not m:
            continue
        iso = m.group("date")
        edition_key = m.group("edition")
        meta = EDITIONS[edition_key]
        if meta["series"] != SERIES_FILTER:
            continue
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
        if text.startswith("\ufeff"):
            text = text[1:]
        title, lede, body = split_title_lede(text, iso, edition_key, meta)
        slug = f"{iso}-{meta['slug']}"
        reports.append(
            {
                "iso": iso,
                "edition": meta["label"],
                "series": meta["series"],
                "rank": meta["rank"],
                "slug": slug,
                "filename": f"{slug}.html",
                "title": title,
                "lede": lede,
                "body": body,
                "source_name": path.name,
            }
        )
    reports.sort(key=lambda r: (r["iso"], r["rank"]), reverse=True)
    if LATEST_ONLY and reports:
        reports = reports[:1]
    return reports


def _skip_blank(lines: list[str], i: int) -> int:
    while i < len(lines) and not lines[i].strip():
        i += 1
    return i


def _is_marker(line: str) -> bool:
    return line.strip() in ("## 標題與導語", "## 導言")


def split_title_lede(text: str, iso: str, edition_key: str, meta: dict) -> tuple[str, str, str]:
    lines = text.split("\n")
    title = ""
    lede = ""
    i = _skip_blank(lines, 0)

    def take_title(idx: int) -> int:
        nonlocal title
        if idx < len(lines) and "《深挖洞》" in lines[idx]:
            title = lines[idx].strip().lstrip("#").strip()
            return idx + 1
        return idx

    if i < len(lines) and _is_marker(lines[i]):
        i = _skip_blank(lines, i + 1)
    i = take_title(i)
    i = _skip_blank(lines, i)
    if i < len(lines) and _is_marker(lines[i]):
        i = _skip_blank(lines, i + 1)
        i = take_title(i)
        i = _skip_blank(lines, i)

    lede_parts: list[str] = []
    while i < len(lines):
        candidate = lines[i].strip()
        if not candidate:
            i += 1
            if lede_parts:
                break
            continue
        if candidate.startswith("（資料截至") or candidate.startswith("【本期") or candidate.startswith("【相較"):
            break
        if candidate.startswith("## "):
            if not lede_parts and not candidate.startswith("## 一") and "選題熱度" not in candidate and "記者" not in candidate:
                lede_parts.append(candidate[3:].strip())
                i += 1
            break
        if candidate.startswith("#"):
            break
        lede_parts.append(candidate)
        i += 1
        nxt = _skip_blank(lines, i)
        if nxt < len(lines) and lines[nxt].strip().startswith("（附"):
            lede_parts.append(lines[nxt].strip())
            i = nxt + 1
        break
    lede = " ".join(lede_parts)
    start = i
    if not title:
        if meta["series"] == "b":
            extra = "（首期）" if iso == "2026-12-04" else ""
            title = f"《深挖洞》中國熱門事件深度報導｜{display_date(iso)}{extra}"
        else:
            title = f"《深挖洞》中國高層動向｜{display_date(iso)} {meta['label']}"
    body = "\n".join(lines[start:]).lstrip("\n")
    return title, lede, body


def linkify(escaped: str) -> str:
    def repl(m: re.Match[str]) -> str:
        url = m.group(0)
        trail = ""
        while url and url[-1] in TRAIL_PUNCT:
            trail = url[-1] + trail
            url = url[:-1]
        if not url:
            return m.group(0)
        href = url
        return f'<a href="{href}" rel="noopener noreferrer" target="_blank">{url}</a>{html.escape(trail)}'

    return URL_RE.sub(repl, escaped)


def _youtube_id(url: str) -> str:
    m = re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([A-Za-z0-9_-]{6,})", url)
    return m.group(1) if m else ""


def _media_link(label: str, url: str) -> str:
    safe = html.escape(url, quote=True)
    return f'<p class="media-url">{html.escape(label)}<a href="{safe}" rel="noopener noreferrer" target="_blank">{html.escape(url)}</a></p>'


VIDEO_EXTS = (".mp4", ".webm", ".m3u8", ".mov", ".m4v", ".ogv")
MEDIA_PROBLEMS: list[str] = []


def _is_direct_video(url: str) -> bool:
    m = re.match(r"^https?://[^?#]+", url.strip())
    return bool(m) and m.group(0).lower().endswith(VIDEO_EXTS)


def _local_exists(rel: str) -> bool:
    rel = rel.strip()
    if not rel or rel.startswith(("http://", "https://", "/")) or ".." in rel:
        return False
    p = SITE_DIR / rel
    return p.is_file() and p.stat().st_size > 0


def _local_video_for(poster: str) -> str:
    """同名 .mp4（與縮圖同檔名）存在於 media/ 時，優先使用站內託管的影片，避免 X 對 github.io 的防盜鏈 403。"""
    if poster and poster.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        cand = poster.rsplit(".", 1)[0] + ".mp4"
        if _local_exists(cand):
            return cand
    return ""


def render_media_block(kind: str, caption: str, fields: list[tuple[str, str]]) -> str:
    locals_ = [v for k, v in fields if k == "本地檔"]
    images = [v for k, v in fields if k == "圖片網址"]
    videos = [v for k, v in fields if k == "影片網址"]
    sources = [v for k, v in fields if k == "來源網址"]
    parts = ['<figure class="article-media">']
    if caption:
        parts.append(f"<figcaption>{html.escape(caption)}</figcaption>")
    alt = html.escape(caption or "配圖", quote=True)
    if kind == "image":
        shown: list[str] = []
        for src in locals_:
            if _local_exists(src):
                shown.append(src)
            else:
                MEDIA_PROBLEMS.append(f"缺少本地圖片：{src}")
        if not shown:
            shown = [u for u in images if u.startswith("https://")]
        for src in shown:
            parts.append(f'<img src="{html.escape(src, quote=True)}" alt="{alt}" loading="lazy" referrerpolicy="no-referrer">')
        for url in images:
            parts.append(_media_link("圖片網址：", url))
    else:
        poster = next((v for v in locals_ if _local_exists(v)), "")
        for v in locals_:
            if not _local_exists(v):
                MEDIA_PROBLEMS.append(f"缺少本地縮圖：{v}")
        poster_attr = f' poster="{html.escape(poster, quote=True)}"' if poster else ""
        for url in videos:
            yid = _youtube_id(url)
            local_mp4 = _local_video_for(poster)
            if yid:
                parts.append(
                    '<div class="video-frame"><iframe src="https://www.youtube.com/embed/'
                    + html.escape(yid, quote=True)
                    + '" title="'
                    + html.escape(caption or "影片", quote=True)
                    + '" loading="lazy" allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>'
                )
            elif local_mp4:
                parts.append(
                    f'<video controls playsinline preload="metadata"{poster_attr} src="{html.escape(local_mp4, quote=True)}"></video>'
                )
            elif _is_direct_video(url):
                parts.append(
                    f'<video controls playsinline preload="metadata" referrerpolicy="no-referrer"{poster_attr} src="{html.escape(url, quote=True)}"></video>'
                )
            else:
                # 網頁網址（如 x.com 貼文）無法直接播放：顯示縮圖與明顯的前往按鈕，不產生壞掉的 <video>
                if poster:
                    parts.append(f'<img src="{html.escape(poster, quote=True)}" alt="{alt}" loading="lazy">')
                parts.append(
                    f'<p class="video-go"><a class="video-btn" href="{html.escape(url, quote=True)}" rel="noopener noreferrer" target="_blank">前往原貼文觀看影片</a></p>'
                )
            parts.append(_media_link("影片網址：", url))
        if not videos and poster:
            parts.append(f'<img src="{html.escape(poster, quote=True)}" alt="{alt}" loading="lazy">')
    for url in sources:
        parts.append(_media_link("來源網址：", url))
    parts.append("</figure>")
    return "\n".join(parts)


# 简体区块字样 -> 繁体内部键（保持对繁体旧报告的兼容）
MEDIA_HEAD_MAP = {"【配图】": "【配圖】", "【配圖】": "【配圖】", "【影片】": "【影片】"}
MEDIA_KEY_MAP = {
    "本地档": "本地檔",
    "本地檔": "本地檔",
    "图片网址": "圖片網址",
    "圖片網址": "圖片網址",
    "影片网址": "影片網址",
    "影片網址": "影片網址",
    "来源网址": "來源網址",
    "來源網址": "來源網址",
}


def render_body(body: str) -> str:
    chunks: list[str] = []
    lines = body.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        head = stripped[:4]
        if head in MEDIA_HEAD_MAP:
            kind = "image" if MEDIA_HEAD_MAP[head] == "【配圖】" else "video"
            caption = stripped[4:].strip()
            fields: list[tuple[str, str]] = []
            i += 1
            while i < len(lines):
                nxt = lines[i].strip()
                if not nxt:
                    i += 1
                    break
                matched = False
                for key, canon in MEDIA_KEY_MAP.items():
                    prefix = key + "："
                    if nxt.startswith(prefix):
                        fields.append((canon, nxt[len(prefix):].strip()))
                        matched = True
                        break
                if not matched:
                    break
                i += 1
            chunks.append(render_media_block(kind, caption, fields))
            continue
        if stripped.startswith("### "):
            chunks.append(f"<h3>{linkify(html.escape(stripped[4:]))}</h3>")
        elif stripped.startswith("## "):
            chunks.append(f"<h2>{linkify(html.escape(stripped[3:]))}</h2>")
        else:
            chunks.append(f"<p>{linkify(html.escape(line))}</p>")
        i += 1
    return "\n".join(chunks)


def page_shell(title: str, body: str, description: str = "") -> str:
    desc = description or DEFAULT_DESC
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}">
  <link rel="stylesheet" href="styles.css">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700&family=Noto+Serif+TC:wght@600;700&display=swap" rel="stylesheet">
</head>
<body>
{body}
</body>
</html>
"""


def excerpt_of(r: dict) -> str:
    excerpt = r["lede"] or ""
    if not excerpt:
        for raw in r["body"].split("\n"):
            s = raw.strip()
            if not s or s.startswith("#") or s.startswith("（資料截至"):
                continue
            excerpt = s
            break
    if len(excerpt) > 120:
        excerpt = excerpt[:117] + "…"
    return excerpt


def cross_link_html() -> str:
    return f'<p class="cross-link"><a href="{html.escape(CROSS_URL)}">{html.escape(CROSS_LABEL)}</a></p>'


def fixed_urls_html() -> str:
    a = "https://6doeditor.github.io/china-reports/"
    b = "https://6doeditor.github.io/china-hot-events/"
    return (
        '<div class="fixed-urls">'
        "<p>固定網址（任何人可閱讀，每期在原址更新）：</p>"
        f'<p>中國高層動向：<a href="{a}">{a}</a></p>'
        f'<p>中國熱門事件深度報導：<a href="{b}">{b}</a></p>'
        "</div>"
    )


def render_index(reports: list[dict]) -> str:
    lis = []
    for r in reports:
        excerpt = excerpt_of(r)
        lede_html = f'<p class="excerpt">{html.escape(excerpt)}</p>' if excerpt else ""
        lis.append(
            f"""        <li>
          <a href="{html.escape(r["filename"])}">
            <div class="meta"><time datetime="{r["iso"]}">{display_date(r["iso"])} {weekday_zh(r["iso"])}</time><span class="edition">{html.escape(r["edition"])}</span></div>
            <h3>{html.escape(r["title"])}</h3>
            {lede_html}
          </a>
        </li>"""
        )
    body = f"""  <header class="masthead">
    <p class="kicker">《深挖洞》</p>
    <h1>{html.escape(SITE_TITLE)}</h1>
    <p class="standfirst">{html.escape(STANDFIRST)}</p>
  </header>
  <main class="home">
    <section class="series" id="latest">
      <h2>{html.escape(SERIES_HEADING)}</h2>
      <ul class="issues">
{chr(10).join(lis)}
      </ul>
    </section>
  </main>
  <footer>
    <p>公開唯讀鏡像。文中時間除另註外，以美東時間為準。</p>
    {cross_link_html()}
  </footer>
"""
    return page_shell(SITE_TITLE, body)


def render_issue(report: dict) -> str:
    nav = f'<a href="index.html">返回{html.escape(HOME_HREF_LABEL)}</a>'
    lede_html = f'<p class="standfirst">{html.escape(report["lede"])}</p>' if report["lede"] else ""
    body = f"""  <header class="masthead compact">
    <p class="kicker"><a href="index.html">{html.escape(HOME_HREF_LABEL)}</a> · 《深挖洞》 · <a href="{html.escape(CROSS_URL)}">{html.escape(CROSS_LABEL)}</a></p>
    <p class="meta"><time datetime="{report["iso"]}">{display_date(report["iso"])} {weekday_zh(report["iso"])}</time><span class="edition">{html.escape(report["edition"])}</span><span class="series-name">{html.escape(SERIES_NAME[report["series"]])}</span></p>
    <h1>{html.escape(report["title"])}</h1>
    {lede_html}
  </header>
  <main class="article">
    <article>
{render_body(report["body"])}
{"" if "https://6doeditor.github.io/china-reports/" in report["body"] else fixed_urls_html()}
    </article>
  </main>
  <nav class="pager" aria-label="導覽">{nav} · <a href="{html.escape(CROSS_URL)}">{html.escape(CROSS_LABEL)}</a></nav>
  <footer>
    <p>公開唯讀鏡像。文中時間除另註外，以美東時間為準。</p>
    {cross_link_html()}
  </footer>
"""
    desc = report["lede"] or report["title"]
    return page_shell(report["title"], body, desc)



CSS = """/* 中國報告入口 — mobile-first, CJK reading */
:root {
  --bg: #f3efe6;
  --paper: #fbf8f1;
  --ink: #1c1914;
  --muted: #5c574c;
  --rule: #d5cdbb;
  --accent: #8f1d1d;
  --link: #7a1a1a;
  --card: #fffcf6;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #161410;
    --paper: #1c1914;
    --ink: #f3eee4;
    --muted: #b4ad9e;
    --rule: #3a342c;
    --accent: #e07070;
    --link: #e88a8a;
    --card: #221e18;
  }
}

* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0 auto;
  max-width: 42rem;
  padding: 1.25rem 1.15rem 3.5rem;
  background: var(--bg);
  color: var(--ink);
  font-family: "Noto Sans TC", "PingFang TC", "Hiragino Sans CNS", "Microsoft JhengHei", sans-serif;
  font-size: 17px;
  line-height: 1.85;
}
a { color: var(--link); text-decoration-thickness: 1px; text-underline-offset: 0.18em; }
a:hover { color: var(--accent); }
.masthead { border-bottom: 3px solid var(--ink); padding-bottom: 1.25rem; margin-bottom: 1.75rem; }
.masthead.compact { border-bottom-width: 2px; margin-bottom: 1.4rem; padding-bottom: 1rem; }
.kicker {
  font-family: "Noto Serif TC", "Songti TC", "PMingLiU", serif;
  letter-spacing: 0.18em;
  font-size: 0.82rem;
  color: var(--accent);
  margin: 0 0 0.35rem;
}
.kicker a { color: inherit; text-decoration: none; }
h1 {
  font-family: "Noto Serif TC", "Songti TC", "PMingLiU", serif;
  font-weight: 700;
  font-size: 1.85rem;
  line-height: 1.35;
  letter-spacing: 0.04em;
  margin: 0.15rem 0 0.7rem;
}
.masthead .standfirst, p.standfirst {
  margin: 0;
  color: var(--muted);
  font-size: 0.98rem;
  line-height: 1.7;
}
.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem 0.8rem;
  align-items: baseline;
  color: var(--muted);
  font-size: 0.9rem;
  margin: 0 0 0.55rem;
}
.edition {
  display: inline-block;
  border: 1px solid var(--accent);
  color: var(--accent);
  padding: 0 0.4rem;
  font-size: 0.78rem;
  letter-spacing: 0.08em;
  line-height: 1.5;
}
.series-name { color: var(--muted); }

.series { margin-bottom: 2.4rem; }
.series h2, article h2 {
  font-family: "Noto Serif TC", "Songti TC", serif;
  font-size: 1.25rem;
  letter-spacing: 0.06em;
  margin: 0 0 0.3rem;
  padding-bottom: 0.3rem;
  border-bottom: 1px solid var(--rule);
}
.series .count { margin: 0 0 0.9rem; color: var(--muted); font-size: 0.9rem; }
.issues { list-style: none; margin: 0; padding: 0; }
.issues li { margin: 0 0 0.75rem; }
.issues a {
  display: block;
  background: var(--card);
  border: 1px solid var(--rule);
  border-left: 3px solid var(--accent);
  padding: 0.85rem 1rem 0.95rem;
  text-decoration: none;
  color: inherit;
}
.issues a:hover { border-color: var(--accent); }
.issues h3 {
  font-family: "Noto Serif TC", "Songti TC", serif;
  font-size: 1.05rem;
  font-weight: 600;
  line-height: 1.45;
  margin: 0 0 0.35rem;
}
.issues .excerpt {
  margin: 0;
  color: var(--muted);
  font-size: 0.92rem;
  line-height: 1.65;
}

article h2 { margin: 1.6rem 0 0.7rem; }
article h3 {
  font-size: 1.05rem;
  margin: 1.2rem 0 0.5rem;
  font-weight: 700;
}
article p {
  margin: 0 0 0.95em;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.pager {
  margin: 2.2rem 0 1rem;
  padding-top: 1rem;
  border-top: 1px solid var(--rule);
  font-size: 0.95rem;
}
footer {
  margin-top: 1.5rem;
  padding-top: 0.8rem;
  border-top: 1px solid var(--rule);
  color: var(--muted);
  font-size: 0.82rem;
}
footer p { margin: 0 0 0.35rem; }
footer p:last-child { margin-bottom: 0; }
.cross-link { margin-top: 0.85rem; font-size: 0.92rem; }

.article-media { margin: 0.4rem 0 1.2rem; padding: 0.7rem 0 0.2rem; }
.article-media figcaption { font-size: 0.92rem; color: var(--muted); margin: 0 0 0.45rem; }
.article-media img, .article-media video { display: block; width: 100%; height: auto; margin: 0 0 0.55rem; background: #000; }
.video-frame { position: relative; width: 100%; padding-top: 56.25%; margin: 0 0 0.55rem; background: #000; }
.video-frame iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }
.video-go { margin: 0 0 0.55rem; }\n.video-btn { display: inline-block; padding: 0.55rem 1rem; background: var(--link); color: #fff !important; border-radius: 6px; text-decoration: none; font-weight: 600; }\n.media-url { font-size: 0.86rem; margin: 0 0 0.2rem; overflow-wrap: anywhere; }

.fixed-urls { margin: 0 0 0.85rem; }
.fixed-urls p { margin: 0 0 0.25rem; }
.fixed-urls a { color: var(--link); overflow-wrap: anywhere; }
.cross-link a { color: var(--link); }

@media (max-width: 420px) {
  body { font-size: 16px; padding: 1rem 0.9rem 3rem; }
  h1 { font-size: 1.55rem; }
}
"""


def write_site(reports: list[dict]) -> list[Path]:
    written: list[Path] = []
    # Drop previously generated issue pages so only the current latest remains
    for old in SITE_DIR.glob("20*-*-*.html"):
        old.unlink()

    index_path = SITE_DIR / "index.html"
    index_path.write_text(render_index(reports), encoding="utf-8")
    written.append(index_path)

    for r in reports:
        path = SITE_DIR / r["filename"]
        path.write_text(render_issue(r), encoding="utf-8")
        written.append(path)

    css_path = SITE_DIR / "styles.css"
    css_path.write_text(CSS, encoding="utf-8")
    written.append(css_path)

    nojekyll = SITE_DIR / ".nojekyll"
    nojekyll.write_text("", encoding="utf-8")
    written.append(nojekyll)
    return written


def main() -> None:
    reports = load_reports()
    if not reports:
        raise SystemExit(f"在 {REPORT_DIR} 沒有找到符合條件的報告檔")
    written = write_site(reports)
    if MEDIA_PROBLEMS:
        for msg in sorted(set(MEDIA_PROBLEMS)):
            print("警告：" + msg)
        raise SystemExit("媒體檔缺失，已中止（請補齊 media/ 後重跑）。")
    print(f"{SITE_TITLE}：已產生 {len(reports)} 期（只保留最新一期），寫入 {len(written)} 個檔案：")
    for r in reports:
        print(f"  {r['iso']} {r['edition']}  [{SERIES_NAME[r['series']]}]  -> {r['filename']}")


if __name__ == "__main__":
    main()
