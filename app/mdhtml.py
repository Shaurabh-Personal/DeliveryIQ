"""A small Markdown-to-HTML converter (standard library only).

Covers what this repository's reports use: headings, paragraphs, bullet and
numbered lists, tables, code fences, block quotes, rules, bold, italic,
inline code and links. Everything is HTML-escaped first, so text from
documents or from a model is displayed, never executed.
"""
import html
import re


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*([^*\s][^*]*)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, text)
    return text


def _link(m):
    label, url = m.group(1), m.group(2)
    if not re.match(r"^(https?://|mailto:|\.{0,2}/|#|[\w\-./]+$)", url):
        return label                      # drop javascript: and other schemes
    return f'<a href="{html.escape(url, quote=True)}">{label}</a>'


def _row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def render(text, link_map=None):
    """Convert Markdown to HTML. `link_map(url)` may rewrite link targets."""
    lines = text.replace("\r\n", "\n").split("\n")
    out, i, n = [], 0, len(lines)

    def fix(s):
        s = inline(s)
        if link_map:
            s = re.sub(r'href="([^"]+)"', lambda m: f'href="{html.escape(link_map(html.unescape(m.group(1))), quote=True)}"', s)
        return s

    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            lang = line[3:].strip()
            body = []
            i += 1
            while i < n and not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            i += 1
            cls = f' class="{html.escape(lang, quote=True)}"' if lang else ""
            out.append(f"<pre{cls}>" + html.escape("\n".join(body), quote=False) + "</pre>")
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            out.append(f"<h{level}>{fix(m.group(2))}</h{level}>")
            i += 1
            continue
        if re.match(r"^-{3,}\s*$", line):
            out.append("<hr>")
            i += 1
            continue
        if line.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|\-]+\|\s*$", lines[i + 1]):
            head, aligns = _row(line), _row(lines[i + 1])
            right = [a.endswith(":") for a in aligns]
            i += 2
            rows = []
            while i < n and lines[i].startswith("|"):
                rows.append(_row(lines[i]))
                i += 1

            def cell(tag, value, k):
                cls = ' class="num"' if k < len(right) and right[k] else ""
                return f"<{tag}{cls}>{fix(value)}</{tag}>"

            out.append("<table><thead><tr>" + "".join(cell("th", h, k) for k, h in enumerate(head)) + "</tr></thead><tbody>")
            for r in rows:
                out.append("<tr>" + "".join(cell("td", v, k) for k, v in enumerate(r)) + "</tr>")
            out.append("</tbody></table>")
            continue
        if line.startswith(">"):
            body = []
            while i < n and lines[i].startswith(">"):
                body.append(lines[i].lstrip(">").strip())
                i += 1
            out.append("<blockquote>" + fix(" ".join(b for b in body if b)) + "</blockquote>")
            continue
        m = re.match(r"^(\s*)([-*]|\d+[.)])\s+(.*)$", line)
        if m:
            tag = "ul" if m.group(2) in "-*" else "ol"
            out.append(f"<{tag}>")
            while i < n:
                m = re.match(r"^(\s*)([-*]|\d+[.)])\s+(.*)$", lines[i])
                if not m:
                    break
                cls = ' class="sub"' if len(m.group(1)) >= 2 else ""
                out.append(f"<li{cls}>{fix(m.group(3))}</li>")
                i += 1
            out.append(f"</{tag}>")
            continue
        para = []
        while i < n and lines[i].strip() and not re.match(r"^(#{1,4}\s|```|\||>|\s*([-*]|\d+[.)])\s|-{3,}\s*$)", lines[i]):
            para.append(lines[i])
            i += 1
        out.append("<p>" + "<br>".join(fix(p.rstrip()) for p in para) + "</p>")
    return "\n".join(out)
