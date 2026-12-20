from html import escape
import json
import re


def markdown_text(value):
    return re.sub(r"([\\`*_{}\[\]<>()#+.!|])", r"\\\1", " ".join(str(value).split()))


def reports(name, mode, fallback, ranked, evidence):
    title = f"TracePilot incident report: {name}"
    md = [f"# {markdown_text(title)}", "", f"Ranking method: {markdown_text(mode)}", ""]
    html = ["<!doctype html><html lang=\"en\"><meta charset=\"utf-8\"><title>TracePilot report</title>",
            f"<body><main><h1>{escape(title)}</h1><p>Ranking method: {escape(mode)}</p>"]
    if fallback:
        md.extend([f"Fallback: {markdown_text(fallback)}", ""])
        html.append(f"<p>Fallback: {escape(fallback)}</p>")
    md.extend(["## Ranked services", ""])
    html.append("<h2>Ranked services</h2><ol>")
    for row in ranked:
        service, reason = row["service"], row["reason"]
        refs = row["evidence_refs"]
        links_md = ", ".join(f"[{ref}](#{ref.lower()})" for ref in refs)
        links_html = ", ".join(f'<a href="#{escape(ref.lower(), quote=True)}">{escape(ref)}</a>' for ref in refs)
        md.append(f"{row['rank']}. **{markdown_text(service)}** {markdown_text(reason or '')} {links_md}".rstrip())
        html.append(f"<li><strong>{escape(service)}</strong> {escape(reason or '')} {links_html}</li>")
    md.extend(["", "## Evidence", ""])
    html.append("</ol><h2>Evidence</h2><dl>")
    for entry in evidence:
        evidence_id = entry["id"]
        body = json.dumps({key: value for key, value in entry.items() if key != "id"}, ensure_ascii=False)
        md.extend([f'<a id="{evidence_id.lower()}"></a>', f"- **{markdown_text(evidence_id)}** {markdown_text(body)}"])
        html.append(f'<dt id="{escape(evidence_id.lower(), quote=True)}">{escape(evidence_id)}</dt>'
                    f"<dd>{escape(body)}</dd>")
    html.append("</dl></main></body></html>")
    return "\n".join(md) + "\n", "\n".join(html)
