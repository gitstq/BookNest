"""
Cover image extraction utilities.
"""

import os
import zipfile
import io


def extract_cover(file_path, cover_dir, book_filename=''):
    """Extract cover image from a book file."""
    ext = os.path.splitext(file_path)[1].lower()

    extractors = {
        '.epub': _extract_epub_cover,
        '.pdf': _extract_pdf_cover,
    }

    extractor = extractors.get(ext)
    if extractor:
        try:
            cover_path = extractor(file_path, cover_dir, book_filename)
            if cover_path:
                return cover_path
        except Exception:
            pass

    return ''


def _extract_epub_cover(file_path, cover_dir, book_filename):
    """Extract cover from EPUB file."""
    cover_name = f"cover_{os.urandom(4).hex()}.jpg"
    cover_path = os.path.join(cover_dir, cover_name)

    with zipfile.ZipFile(file_path, 'r') as zf:
        # Common cover paths in EPUB files
        cover_candidates = [
            'cover.jpg', 'cover.jpeg', 'cover.png',
            'OEBPS/cover.jpg', 'OEBPS/cover.jpeg', 'OEBPS/cover.png',
            'OEBPS/Images/cover.jpg', 'OEBPS/Images/cover.jpeg',
            'Images/cover.jpg', 'Images/cover.png',
        ]

        # Also look for cover in OPF manifest
        try:
            if 'META-INF/container.xml' in zf.namelist():
                container_xml = zf.read('META-INF/container.xml').decode('utf-8')
                import xml.etree.ElementTree as ET
                root = ET.fromstring(container_xml)
                ns = {'c': 'urn:oasis:names:tc:opendocument:xmlns:container'}
                rootfile = root.find('.//c:rootfile', ns)
                if rootfile is not None:
                    opf_path = rootfile.get('full-path', '')
                    if opf_path and opf_path in zf.namelist():
                        opf_data = zf.read(opf_path).decode('utf-8')
                        opf_root = ET.fromstring(opf_data)

                        # Look for cover-image meta
                        for meta in opf_root.iter():
                            if meta.get('name') == 'cover':
                                cover_id = meta.get('content', '')
                                # Find item with this id
                                for item in opf_root.iter():
                                    if item.get('id') == cover_id:
                                        href = item.get('href', '')
                                        opf_dir = os.path.dirname(opf_path)
                                        full_path = os.path.join(opf_dir, href).replace('\\', '/')
                                        if full_path in zf.namelist():
                                            cover_candidates.insert(0, full_path)
                                        break
                                break

                        # Look for cover in manifest items
                        for item in opf_root.iter():
                            if 'cover' in (item.get('id', '') or item.get('href', '')).lower():
                                href = item.get('href', '')
                                if href:
                                    opf_dir = os.path.dirname(opf_path)
                                    full_path = os.path.join(opf_dir, href).replace('\\', '/')
                                    if full_path in zf.namelist():
                                        cover_candidates.insert(0, full_path)
        except Exception:
            pass

        # Try each candidate
        for candidate in cover_candidates:
            if candidate in zf.namelist():
                data = zf.read(candidate)
                if data[:4] in (b'\xff\xd8\xff\xe0', b'\xff\xd8\xff\xe1',  # JPEG
                                b'\x89PNG',  # PNG
                                b'GIF8'):  # GIF
                    with open(cover_path, 'wb') as f:
                        f.write(data)
                    return cover_path

    return ''


def _extract_pdf_cover(file_path, cover_dir, book_filename):
    """Extract first page as cover from PDF (basic implementation)."""
    # For a zero-dependency approach, we skip PDF cover extraction
    # as it requires a full PDF parser. Users can manually upload covers.
    return ''
