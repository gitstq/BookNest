"""
Metadata extraction utilities for various book formats.
Supports EPUB, PDF, and basic text formats.
"""

import os
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime


def extract_metadata(file_path, filename=''):
    """Extract metadata from a book file based on its format."""
    ext = os.path.splitext(file_path)[1].lower()

    extractors = {
        '.epub': _extract_epub_metadata,
        '.pdf': _extract_pdf_metadata,
        '.mobi': _extract_mobi_metadata,
        '.txt': _extract_text_metadata,
        '.html': _extract_html_metadata,
    }

    extractor = extractors.get(ext)
    if extractor:
        try:
            return extractor(file_path, filename)
        except Exception:
            pass

    # Fallback: use filename
    name = os.path.splitext(filename or os.path.basename(file_path))[0]
    return {
        'title': name.replace('_', ' ').replace('-', ' '),
        'author': 'Unknown',
        'format': ext.lstrip('.'),
        'page_count': 0,
        'word_count': 0,
    }


def _extract_epub_metadata(file_path, filename=''):
    """Extract metadata from EPUB files."""
    metadata = {
        'title': '',
        'author': '',
        'publisher': '',
        'language': '',
        'description': '',
        'isbn': '',
        'publish_year': 0,
        'format': 'epub',
        'page_count': 0,
        'word_count': 0,
    }

    try:
        with zipfile.ZipFile(file_path, 'r') as zf:
            # Find and parse container.xml
            container_xml = None
            if 'META-INF/container.xml' in zf.namelist():
                container_xml = zf.read('META-INF/container.xml')
                root = ET.fromstring(container_xml)
                ns = {'c': 'urn:oasis:names:tc:opendocument:xmlns:container'}
                rootfile = root.find('.//c:rootfile', ns)
                if rootfile is not None:
                    opf_path = rootfile.get('full-path', '')

                    if opf_path and opf_path in zf.namelist():
                        opf_data = zf.read(opf_path)
                        opf_root = ET.fromstring(opf_data)

                        # Parse OPF metadata
                        ns_opf = {'opf': 'http://www.idpf.org/2007/opf',
                                  'dc': 'http://purl.org/dc/elements/1.1/'}

                        title_el = opf_root.find('.//dc:title', ns_opf)
                        if title_el is not None and title_el.text:
                            metadata['title'] = title_el.text.strip()

                        creator_el = opf_root.find('.//dc:creator', ns_opf)
                        if creator_el is not None and creator_el.text:
                            metadata['author'] = creator_el.text.strip()

                        publisher_el = opf_root.find('.//dc:publisher', ns_opf)
                        if publisher_el is not None and publisher_el.text:
                            metadata['publisher'] = publisher_el.text.strip()

                        lang_el = opf_root.find('.//dc:language', ns_opf)
                        if lang_el is not None and lang_el.text:
                            metadata['language'] = lang_el.text.strip()

                        desc_el = opf_root.find('.//dc:description', ns_opf)
                        if desc_el is not None and desc_el.text:
                            metadata['description'] = desc_el.text.strip()[:2000]

                        # Extract ISBN from identifiers
                        for ident in opf_root.findall('.//dc:identifier', ns_opf):
                            if ident.text and ('isbn' in (ident.get('scheme', '') or ident.text).lower()):
                                metadata['isbn'] = ident.text.strip()

                        # Extract date
                        date_el = opf_root.find('.//dc:date', ns_opf)
                        if date_el is not None and date_el.text:
                            try:
                                metadata['publish_year'] = int(date_el.text[:4])
                            except (ValueError, TypeError):
                                pass

                        # Count words in content files
                        total_words = 0
                        for item in zf.namelist():
                            if item.endswith(('.html', '.xhtml', '.htm')):
                                try:
                                    content = zf.read(item).decode('utf-8', errors='ignore')
                                    total_words += len(content.split())
                                except Exception:
                                    pass
                        metadata['word_count'] = total_words
                        # Estimate pages (avg 300 words per page)
                        metadata['page_count'] = max(1, total_words // 300)
    except Exception:
        pass

    # Fallback to filename
    if not metadata['title']:
        name = os.path.splitext(filename or os.path.basename(file_path))[0]
        metadata['title'] = name.replace('_', ' ').replace('-', ' ')

    return metadata


def _extract_pdf_metadata(file_path, filename=''):
    """Extract metadata from PDF files (basic extraction without external deps)."""
    metadata = {
        'title': '',
        'author': '',
        'publisher': '',
        'language': '',
        'description': '',
        'isbn': '',
        'publish_year': 0,
        'format': 'pdf',
        'page_count': 0,
        'word_count': 0,
    }

    try:
        with open(file_path, 'rb') as f:
            content = f.read()

            # Count pages by looking for /Type /Page patterns
            page_count = content.count(b'/Type /Page') - content.count(b'/Type /Pages')
            if page_count > 0:
                metadata['page_count'] = page_count

            # Try to extract text for word count (first 100KB)
            text_sample = content[:102400]
            # Remove binary noise and extract readable text
            readable = ''.join(chr(b) if 32 <= b < 127 else ' ' for b in text_sample)
            words = [w for w in readable.split() if len(w) > 2]
            metadata['word_count'] = len(words) * (len(content) // 102400 + 1) // 10

            # Look for basic metadata in PDF header area
            header_end = content.find(b'%%EOF')
            if header_end > 0:
                header = content[:min(header_end + 100, 4096)].decode('latin-1', errors='ignore')

                # Try to find title
                if '/Title' in header:
                    start = header.find('/Title')
                    if start >= 0:
                        # Look for parenthesized value
                        paren_start = header.find('(', start)
                        paren_end = header.find(')', paren_start + 1)
                        if paren_start >= 0 and paren_end >= 0:
                            metadata['title'] = header[paren_start+1:paren_end].strip()

                if '/Author' in header:
                    start = header.find('/Author')
                    if start >= 0:
                        paren_start = header.find('(', start)
                        paren_end = header.find(')', paren_start + 1)
                        if paren_start >= 0 and paren_end >= 0:
                            metadata['author'] = header[paren_start+1:paren_end].strip()
    except Exception:
        pass

    if not metadata['title']:
        name = os.path.splitext(filename or os.path.basename(file_path))[0]
        metadata['title'] = name.replace('_', ' ').replace('-', ' ')

    return metadata


def _extract_mobi_metadata(file_path, filename=''):
    """Basic metadata extraction for MOBI files."""
    name = os.path.splitext(filename or os.path.basename(file_path))[0]
    return {
        'title': name.replace('_', ' ').replace('-', ' '),
        'author': 'Unknown',
        'format': 'mobi',
        'page_count': 0,
        'word_count': 0,
    }


def _extract_text_metadata(file_path, filename=''):
    """Extract metadata from plain text files."""
    name = os.path.splitext(filename or os.path.basename(file_path))[0]
    word_count = 0
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read(102400)
            word_count = len(content.split())
    except Exception:
        pass

    return {
        'title': name.replace('_', ' ').replace('-', ' '),
        'author': 'Unknown',
        'format': 'txt',
        'page_count': max(1, word_count // 300),
        'word_count': word_count,
    }


def _extract_html_metadata(file_path, filename=''):
    """Extract metadata from HTML files."""
    name = os.path.splitext(filename or os.path.basename(file_path))[0]
    metadata = {
        'title': name,
        'author': 'Unknown',
        'format': 'html',
        'page_count': 0,
        'word_count': 0,
    }

    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # Try to extract <title>
        import re
        title_match = re.search(r'<title[^>]*>(.*?)</title>', content, re.IGNORECASE | re.DOTALL)
        if title_match:
            metadata['title'] = title_match.group(1).strip()

        # Try to extract <meta name="author">
        author_match = re.search(r'<meta[^>]*name=["\']author["\'][^>]*content=["\']([^"\']*)["\']', content, re.IGNORECASE)
        if author_match:
            metadata['author'] = author_match.group(1).strip()

        # Word count
        text = re.sub(r'<[^>]+>', ' ', content)
        metadata['word_count'] = len(text.split())
        metadata['page_count'] = max(1, metadata['word_count'] // 300)
    except Exception:
        pass

    return metadata
