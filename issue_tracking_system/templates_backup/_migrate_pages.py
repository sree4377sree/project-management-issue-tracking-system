"""Migrate existing standalone templates to extend base.html."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # templates dir? (script inside templates)
TPL = Path(__file__).resolve().parent


def title_and_extrahead(head):
    # Extract <title>...</title>
    m = re.search(r'<title>(.*?)</title>', head, re.S | re.I)
    title = (m.group(1) if m else 'ProjectHub').strip()
    head = re.sub(r'<title>.*?</title>', '', head, flags=re.S | re.I)
    # Drop duplicate meta tags already in base.html
    head = re.sub(r'<meta[^>]*charset[^>]*>', '', head, flags=re.I)
    head = re.sub(r'<meta[^>]*name="viewport"[^>]*>', '', head, flags=re.I)
    head = re.sub(r'<meta[^>]*name="description"[^>]*>', '', head, flags=re.I)
    head = re.sub(r'<link[^>]*rel="icon"[^>]*>', '', head, flags=re.I)
    # Drop the load-static line; it will be re-added at top of the new file
    head = re.sub(r'\{%\s*load static\s*%\}', '', head, flags=re.I)
    return title, head.strip()


def strip_body_tail(body):
    # remove doctype tail already separated; just normalize trailing whitespace
    return body.strip()


def migrate(path):
    src = path.read_text(encoding='utf-8')
    original = src

    # Split head
    m = re.search(r'<html\b([^>]*)>(.*?)</head>\s*<body\b([^>]*)>(.*?)</body>\s*</html>\s*$', src, re.S | re.I)
    if not m:
        return False, 'no <html>...<body>...</body></html> match'
    html_attrs, head_raw, body_attrs, body_raw = m.groups()

    title, extra_head = title_and_extrahead(head_raw)

    # Extract class from body attrs
    cls_match = re.search(r'class="([^"]*)"', body_attrs, re.I)
    body_class = cls_match.group(1) if cls_match else ''
    if body_class and len(body_class) < 160 and '{' not in body_class:
        cls_line = f'{{% block body_class %}}{body_class}{{% endblock %}}\n'
    else:
        cls_line = '{% block body_class %}{% endblock %}\n'

    needs_static = '{% static' in src
    out = []
    if needs_static:
        out.append('{% load static %}\n')
    out.append('{% extends \'base.html\' %}\n\n')
    out.append(f'{{% block title %}}{title}{{% endblock %}}\n')
    out.append(cls_line)
    out.append('{% block extra_head %}\n')
    if extra_head:
        # Do not fall back to double braces inside Django tags if any remain
        out.append(extra_head)
        out.append('\n')
    out.append('{% endblock %}\n\n')
    out.append('{% block content %}\n')
    out.append(body_raw.strip())
    out.append('\n{% endblock %}\n')

    new_src = ''.join(out)
    if new_src == original:
        return False, 'no change'
    path.write_text(new_src, encoding='utf-8')
    return True, f'title={title[:60]!r}, body_class={body_class[:60]!r}'


if __name__ == '__main__':
    files = sys.argv[1:]
    for f in files:
        p = Path(f)
        ok, info = migrate(p)
        print(('OK  ' if ok else 'FAIL') + '  ' + p.name + '  — ' + info)
