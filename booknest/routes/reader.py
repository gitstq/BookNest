"""
Reader routes - online book reading and page tracking.
"""

import os
from flask import Blueprint, request, jsonify, current_app, send_file, send_from_directory
from booknest.models.database import get_book_by_id, record_reading

reader_bp = Blueprint('reader', __name__)


@reader_bp.route('/read/<book_id>')
def read_book(book_id):
    """Serve the online reader for a book."""
    db_path = current_app.config['DATABASE']
    book = get_book_by_id(db_path, book_id)
    if not book:
        return "Book not found", 404

    file_path = book['file_path']
    file_format = book.get('format', '').lower()

    if file_format == 'pdf':
        return send_file(file_path, mimetype='application/pdf')
    elif file_format in ('epub',):
        # Serve the web reader for EPUB
        from booknest.utils.epub_reader import serve_epub
        return serve_epub(file_path, book)
    else:
        # Serve as plain text if possible
        try:
            return send_file(file_path)
        except Exception:
            return "Unsupported format", 400


@reader_bp.route('/api/reader/<book_id>/progress', methods=['POST'])
def update_progress(book_id):
    """Update reading progress for a book."""
    db_path = current_app.config['DATABASE']
    data = request.get_json()
    pages_read = data.get('pages_read', 0)
    duration = data.get('duration', 0)

    record_reading(db_path, book_id, pages_read, duration)
    return jsonify({'message': 'Progress updated'})


@reader_bp.route('/api/reader/<book_id>/bookmark', methods=['POST'])
def set_bookmark(book_id):
    """Set bookmark at current page."""
    db_path = current_app.config['DATABASE']
    data = request.get_json()
    page = data.get('page', 0)

    from booknest.models.database import update_book
    update_book(db_path, book_id, current_page=page)
    return jsonify({'message': 'Bookmark saved', 'page': page})
