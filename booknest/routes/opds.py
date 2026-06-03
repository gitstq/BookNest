"""
OPDS (Open Publication Distribution System) feed routes.
Compatible with OPDS 1.2 for integration with reading apps.
"""

from flask import Blueprint, request, jsonify, current_app, render_template_string
from booknest.models.database import get_all_books, get_libraries, get_book_by_id

opds_bp = Blueprint('opds', __name__)

OPDS_TEMPLATE = '''<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:opds="http://opds-spec.org/2010/catalog"
      xmlns:dcterms="http://purl.org/dc/terms/">
  <id>{{ feed_id }}</id>
  <title>{{ title }}</title>
  <updated>{{ updated }}</updated>
  <link rel="self" href="{{ self_link }}" type="application/atom+xml;profile=opds-catalog;kind=navigation"/>
  <link rel="start" href="{{ start_link }}" type="application/atom+xml;profile=opds-catalog;kind=navigation"/>
  {% for entry in entries %}
  <entry>
    <title>{{ entry.title }}</title>
    <id>{{ entry.id }}</id>
    <updated>{{ entry.updated }}</updated>
    <author><name>{{ entry.author }}</name></author>
    {% if entry.summary %}<summary>{{ entry.summary }}</summary>{% endif %}
    {% if entry.cover %}
    <link rel="http://opds-spec.org/image/thumbnail" href="{{ entry.cover }}" type="image/jpeg"/>
    {% endif %}
    <link rel="http://opds-spec.org/acquisition" href="{{ entry.download }}" type="{{ entry.mime_type }}"/>
    <category term="{{ entry.format }}" label="{{ entry.format }}"/>
  </entry>
  {% endfor %}
</feed>'''

OPDS_NAV_TEMPLATE = '''<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:opds="http://opds-spec.org/2010/catalog">
  <id>{{ feed_id }}</id>
  <title>{{ title }}</title>
  <updated>{{ updated }}</updated>
  <link rel="self" href="{{ self_link }}" type="application/atom+xml;profile=opds-catalog;kind=navigation"/>
  <link rel="start" href="{{ start_link }}" type="application/atom+xml;profile=opds-catalog;kind=navigation"/>
  {% for entry in entries %}
  <entry>
    <title>{{ entry.title }}</title>
    <id>{{ entry.id }}</id>
    <link rel="subsection" href="{{ entry.href }}" type="application/atom+xml;profile=opds-catalog;kind=navigation"/>
    {% if entry.content %}<content type="text">{{ entry.content }}</content>{% endif %}
  </entry>
  {% endfor %}
</feed>'''


@opds_bp.route('/opds')
def opds_root():
    """OPDS root catalog - list all libraries."""
    if not current_app.config.get('OPDS_ENABLED'):
        return jsonify({'error': 'OPDS disabled'}), 404

    db_path = current_app.config['DATABASE']
    host = request.host_url
    libraries = get_libraries(db_path)

    entries = []
    for lib in libraries:
        entries.append({
            'title': lib['name'],
            'id': f"urn:booknest:library:{lib['id']}",
            'href': f"{host}opds/library/{lib['id']}",
            'content': f"{lib.get('book_count', 0)} books"
        })

    # Add special feeds
    entries.extend([
        {
            'title': 'All Books',
            'id': 'urn:booknest:all',
            'href': f'{host}opds/all',
            'content': 'Browse all books'
        },
        {
            'title': 'Recent Additions',
            'id': 'urn:booknest:recent',
            'href': f'{host}opds/recent',
            'content': 'Recently added books'
        },
        {
            'title': 'Favorites',
            'id': 'urn:booknest:favorites',
            'href': f'{host}opds/favorites',
            'content': 'Your favorite books'
        },
    ])

    xml = render_template_string(
        OPDS_NAV_TEMPLATE,
        feed_id='urn:booknest:root',
        title='📚 BookNest Library',
        updated=_now_iso(),
        self_link=f'{host}opds',
        start_link=f'{host}opds',
        entries=entries
    )
    return xml, 200, {'Content-Type': 'application/atom+xml;profile=opds-catalog;kind=navigation'}


@opds_bp.route('/opds/all')
def opds_all():
    """OPDS feed with all books."""
    db_path = current_app.config['DATABASE']
    host = request.host_url
    books, total = get_all_books(db_path, limit=100)

    entries = [_book_to_opds(book, host) for book in books]

    xml = render_template_string(
        OPDS_TEMPLATE,
        feed_id='urn:booknest:all',
        title='All Books',
        updated=_now_iso(),
        self_link=f'{host}opds/all',
        start_link=f'{host}opds',
        entries=entries
    )
    return xml, 200, {'Content-Type': 'application/atom+xml;profile=opds-catalog;kind=acquisition'}


@opds_bp.route('/opds/library/<library_id>')
def opds_library(library_id):
    """OPDS feed for a specific library."""
    db_path = current_app.config['DATABASE']
    host = request.host_url
    books, total = get_all_books(db_path, library_id=library_id, limit=100)

    entries = [_book_to_opds(book, host) for book in books]

    xml = render_template_string(
        OPDS_TEMPLATE,
        feed_id=f'urn:booknest:library:{library_id}',
        title=f'Library Books',
        updated=_now_iso(),
        self_link=f'{host}opds/library/{library_id}',
        start_link=f'{host}opds',
        entries=entries
    )
    return xml, 200, {'Content-Type': 'application/atom+xml;profile=opds-catalog;kind=acquisition'}


@opds_bp.route('/opds/recent')
def opds_recent():
    """OPDS feed with recently added books."""
    db_path = current_app.config['DATABASE']
    host = request.host_url
    books, total = get_all_books(db_path, sort_by='added_at', order='desc', limit=20)

    entries = [_book_to_opds(book, host) for book in books]

    xml = render_template_string(
        OPDS_TEMPLATE,
        feed_id='urn:booknest:recent',
        title='Recent Additions',
        updated=_now_iso(),
        self_link=f'{host}opds/recent',
        start_link=f'{host}opds',
        entries=entries
    )
    return xml, 200, {'Content-Type': 'application/atom+xml;profile=opds-catalog;kind=acquisition'}


@opds_bp.route('/opds/favorites')
def opds_favorites():
    """OPDS feed with favorite books."""
    db_path = current_app.config['DATABASE']
    host = request.host_url
    books, total = get_all_books(db_path, limit=100)
    favorites = [b for b in books if b.get('is_favorite')]

    entries = [_book_to_opds(book, host) for book in favorites]

    xml = render_template_string(
        OPDS_TEMPLATE,
        feed_id='urn:booknest:favorites',
        title='Favorites',
        updated=_now_iso(),
        self_link=f'{host}opds/favorites',
        start_link=f'{host}opds',
        entries=entries
    )
    return xml, 200, {'Content-Type': 'application/atom+xml;profile=opds-catalog;kind=acquisition'}


def _book_to_opds(book, host):
    """Convert a book dict to OPDS entry format."""
    mime_types = {
        'pdf': 'application/pdf',
        'epub': 'application/epub+zip',
        'mobi': 'application/x-mobipocket-ebook',
        'txt': 'text/plain',
        'html': 'text/html',
    }
    return {
        'title': book.get('title', 'Untitled'),
        'id': f"urn:booknest:book:{book['id']}",
        'updated': book.get('updated_at', ''),
        'author': book.get('author', 'Unknown'),
        'summary': book.get('description', '')[:500],
        'format': book.get('format', 'unknown').upper(),
        'cover': f"{host}api/books/{book['id']}/cover" if book.get('cover_path') else '',
        'download': f"{host}api/books/{book['id']}/download",
        'mime_type': mime_types.get(book.get('format', ''), 'application/octet-stream'),
    }


def _now_iso():
    """Get current time in ISO format."""
    from datetime import datetime
    return datetime.now().isoformat()
