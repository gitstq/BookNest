"""
EPUB reader utility - converts EPUB content to web-readable HTML.
"""

import os
import zipfile
import xml.etree.ElementTree as ET
import re
import html


def serve_epub(file_path, book):
    """Serve EPUB content as a web-readable HTML page."""
    chapters = _parse_epub_chapters(file_path)

    html_content = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html.escape(book.get('title', 'Book Reader'))}</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: Georgia, 'Times New Roman', serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            background: #faf8f5;
            color: #333;
            line-height: 1.8;
        }}
        h1 {{ color: #2c3e50; margin-bottom: 20px; border-bottom: 2px solid #e0d8cf; padding-bottom: 10px; }}
        h2 {{ color: #34495e; margin: 30px 0 15px; }}
        h3 {{ color: #7f8c8d; margin: 25px 0 10px; }}
        p {{ margin: 15px 0; text-align: justify; }}
        .chapter {{ margin-bottom: 40px; padding: 20px; background: white; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
        .chapter-nav {{ position: sticky; top: 0; background: #faf8f5; padding: 10px 0; z-index: 100; }}
        .chapter-nav select {{
            padding: 8px 16px; border: 1px solid #ddd; border-radius: 4px;
            font-size: 14px; background: white;
        }}
        .toc {{ background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; }}
        .toc a {{ display: block; padding: 8px 0; color: #3498db; text-decoration: none; }}
        .toc a:hover {{ color: #2980b9; text-decoration: underline; }}
        img {{ max-width: 100%; height: auto; margin: 10px 0; }}
        @media (max-width: 600px) {{
            body {{ padding: 10px; }}
            .chapter {{ padding: 15px; }}
        }}
    </style>
</head>
<body>
    <h1>📖 {html.escape(book.get('title', 'Book'))}</h1>
    <p style="color: #7f8c8d; margin-bottom: 20px;">by {html.escape(book.get('author', 'Unknown'))}</p>
    <div class="chapter-nav">
        <select onchange="document.getElementById(this.value).scrollIntoView({{behavior:'smooth'}})">
            <option value="">📑 Table of Contents</option>
'''

    for i, chapter in enumerate(chapters):
        html_content += f'            <option value="chapter-{i}">{html.escape(chapter["title"][:80])}</option>\n'

    html_content += '''        </select>
    </div>
    <div class="toc">
'''

    for i, chapter in enumerate(chapters):
        html_content += f'        <a href="#chapter-{i}">{i+1}. {html.escape(chapter["title"][:100])}</a>\n'

    html_content += '''    </div>
'''

    for i, chapter in enumerate(chapters):
        html_content += f'    <div class="chapter" id="chapter-{i}">\n'
        html_content += f'        <h2>{html.escape(chapter["title"])}</h2>\n'
        html_content += f'        <div>{chapter["content"]}</div>\n'
        html_content += '    </div>\n'

    html_content += '''</body>
</html>'''

    return html_content, 200, {'Content-Type': 'text/html; charset=utf-8'}


def _parse_epub_chapters(file_path):
    """Parse EPUB file and extract chapters."""
    chapters = []

    try:
        with zipfile.ZipFile(file_path, 'r') as zf:
            # Find OPF file
            opf_path = ''
            if 'META-INF/container.xml' in zf.namelist():
                container = zf.read('META-INF/container.xml').decode('utf-8')
                root = ET.fromstring(container)
                ns = {'c': 'urn:oasis:names:tc:opendocument:xmlns:container'}
                rootfile = root.find('.//c:rootfile', ns)
                if rootfile is not None:
                    opf_path = rootfile.get('full-path', '')

            if not opf_path:
                return chapters

            opf_dir = os.path.dirname(opf_path)
            opf_data = zf.read(opf_path).decode('utf-8')
            opf_root = ET.fromstring(opf_data)

            # Find spine order
            spine_items = []
            ns_opf = {'opf': 'http://www.idpf.org/2007/opf'}
            spine = opf_root.find('.//opf:spine', ns_opf)
            if spine is not None:
                for itemref in spine.findall('opf:itemref', ns_opf):
                    idref = itemref.get('idref', '')
                    spine_items.append(idref)

            # Build manifest map
            manifest = {}
            for item in opf_root.findall('.//opf:manifest/opf:item', ns_opf):
                manifest[item.get('id', '')] = item.get('href', '')

            # Read chapters in spine order
            for item_id in spine_items:
                href = manifest.get(item_id, '')
                if not href:
                    continue

                full_path = os.path.join(opf_dir, href).replace('\\', '/')
                if full_path not in zf.namelist():
                    continue

                if not full_path.endswith(('.html', '.xhtml', '.htm')):
                    continue

                try:
                    content = zf.read(full_path).decode('utf-8', errors='ignore')
                    # Extract body content
                    body_match = re.search(r'<body[^>]*>(.*?)</body>', content, re.IGNORECASE | re.DOTALL)
                    if body_match:
                        body = body_match.group(1)
                        # Clean up
                        body = re.sub(r'<script[^>]*>.*?</script>', '', body, flags=re.IGNORECASE | re.DOTALL)
                        body = re.sub(r'<style[^>]*>.*?</style>', '', body, flags=re.IGNORECASE | re.DOTALL)

                        # Extract title
                        title_match = re.search(r'<title[^>]*>(.*?)</title>', content, re.IGNORECASE)
                        h_match = re.search(r'<h[1-3][^>]*>(.*?)</h[1-3]>', body, re.IGNORECASE | re.DOTALL)
                        title = ''
                        if title_match:
                            title = re.sub(r'<[^>]+>', '', title_match.group(1)).strip()
                        if h_match:
                            title = re.sub(r'<[^>]+>', '', h_match.group(1)).strip()
                        if not title:
                            title = f'Chapter {len(chapters) + 1}'

                        chapters.append({
                            'title': title,
                            'content': body
                        })

                        if len(chapters) >= 100:  # Limit chapters
                            break
                except Exception:
                    continue
    except Exception:
        pass

    return chapters
