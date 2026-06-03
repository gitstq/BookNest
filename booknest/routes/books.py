"""
Book routes - handle book CRUD operations, upload, and management.
"""

import os
from flask import Blueprint, request, jsonify, current_app, send_file
from booknest.models.database import (
    add_book, get_all_books, get_book_by_id, update_book,
    delete_book, search_books, get_libraries, add_library, get_db_stats
)

books_bp = Blueprint('books', __name__)


@books_bp.route('/api/books', methods=['GET'])
def list_books():
    """Get paginated list of books with optional filtering."""
    db_path = current_app.config['DATABASE']
    library_id = request.args.get('library')
    sort_by = request.args.get('sort', 'added_at')
    order = request.args.get('order', 'desc')
    search = request.args.get('q', '')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    offset = (page - 1) * per_page
    books, total = get_all_books(
        db_path, library_id=library_id, sort_by=sort_by,
        order=order, limit=per_page, offset=offset, search=search
    )

    return jsonify({
        'books': books,
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': (total + per_page - 1) // per_page
    })


@books_bp.route('/api/books/<book_id>', methods=['GET'])
def get_book(book_id):
    """Get a single book's details."""
    db_path = current_app.config['DATABASE']
    book = get_book_by_id(db_path, book_id)
    if not book:
        return jsonify({'error': 'Book not found'}), 404
    return jsonify(book)


@books_bp.route('/api/books', methods=['POST'])
def create_book():
    """Upload and add a new book."""
    from booknest.utils.metadata import extract_metadata
    from booknest.utils.cover import extract_cover

    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']
    if not file.filename:
        return jsonify({'error': 'Empty filename'}), 400

    db_path = current_app.config['DATABASE']
    books_dir = current_app.config['BOOKS_DIR']
    cover_dir = current_app.config['COVER_DIR']

    # Get library
    library_id = request.form.get('library_id')
    if not library_id:
        libs = get_libraries(db_path)
        library_id = libs[0]['id'] if libs else None
    if not library_id:
        return jsonify({'error': 'No library available'}), 400

    # Save file
    ext = os.path.splitext(file.filename)[1].lower()
    book_filename = f"{os.urandom(8).hex()}{ext}"
    file_path = os.path.join(books_dir, book_filename)
    file.save(file_path)

    # Extract metadata
    metadata = extract_metadata(file_path, file.filename)
    title = request.form.get('title', metadata.get('title', file.filename))
    author = request.form.get('author', metadata.get('author', 'Unknown'))

    # Extract cover
    cover_path = ''
    try:
        cover_path = extract_cover(file_path, cover_dir, book_filename)
    except Exception:
        pass

    # Add to database
    book_id = add_book(
        db_path, library_id, title, author, file_path,
        isbn=request.form.get('isbn', metadata.get('isbn', '')),
        publisher=request.form.get('publisher', metadata.get('publisher', '')),
        publish_year=request.form.get('publish_year', metadata.get('publish_year', 0), type=int),
        language=request.form.get('language', metadata.get('language', '')),
        description=request.form.get('description', metadata.get('description', '')),
        format=ext.lstrip('.'),
        cover_path=cover_path,
        page_count=metadata.get('page_count', 0),
        word_count=metadata.get('word_count', 0),
        tags=request.form.get('tags', '')
    )

    return jsonify({
        'message': 'Book added successfully',
        'book_id': book_id,
        'title': title,
        'author': author
    }), 201


@books_bp.route('/api/books/<book_id>', methods=['PUT'])
def edit_book(book_id):
    """Update book metadata."""
    db_path = current_app.config['DATABASE']
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    # Remove protected fields
    for field in ['id', 'file_path', 'added_at']:
        data.pop(field, None)

    success = update_book(db_path, book_id, **data)
    if not success:
        return jsonify({'error': 'Failed to update book'}), 500

    return jsonify({'message': 'Book updated successfully'})


@books_bp.route('/api/books/<book_id>', methods=['DELETE'])
def remove_book(book_id):
    """Delete a book."""
    db_path = current_app.config['DATABASE']
    book = get_book_by_id(db_path, book_id)
    if not book:
        return jsonify({'error': 'Book not found'}), 404

    delete_book(db_path, book_id)
    return jsonify({'message': 'Book deleted successfully'})


@books_bp.route('/api/books/<book_id>/favorite', methods=['POST'])
def toggle_favorite(book_id):
    """Toggle book favorite status."""
    db_path = current_app.config['DATABASE']
    book = get_book_by_id(db_path, book_id)
    if not book:
        return jsonify({'error': 'Book not found'}), 404

    new_status = 0 if book['is_favorite'] else 1
    update_book(db_path, book_id, is_favorite=new_status)
    return jsonify({'is_favorite': bool(new_status)})


@books_bp.route('/api/books/<book_id>/read', methods=['POST'])
def toggle_read(book_id):
    """Toggle book read status."""
    db_path = current_app.config['DATABASE']
    book = get_book_by_id(db_path, book_id)
    if not book:
        return jsonify({'error': 'Book not found'}), 404

    new_status = 0 if book['is_read'] else 1
    update_book(db_path, book_id, is_read=new_status)
    return jsonify({'is_read': bool(new_status)})


@books_bp.route('/api/books/<book_id>/rate', methods=['POST'])
def rate_book(book_id):
    """Rate a book (1-5 stars)."""
    db_path = current_app.config['DATABASE']
    data = request.get_json()
    rating = data.get('rating', 0)
    rating = max(0, min(5, int(rating)))
    update_book(db_path, book_id, rating=rating)
    return jsonify({'rating': rating})


@books_bp.route('/api/books/search', methods=['GET'])
def search():
    """Search books by keyword."""
    db_path = current_app.config['DATABASE']
    keyword = request.args.get('q', '')
    field = request.args.get('field', 'all')
    if not keyword:
        return jsonify({'error': 'Search query required'}), 400
    results = search_books(db_path, keyword, field)
    return jsonify({'books': results, 'total': len(results)})


@books_bp.route('/api/books/<book_id>/download', methods=['GET'])
def download_book(book_id):
    """Download a book file."""
    db_path = current_app.config['DATABASE']
    book = get_book_by_id(db_path, book_id)
    if not book:
        return jsonify({'error': 'Book not found'}), 404

    file_path = book['file_path']
    if not os.path.exists(file_path):
        return jsonify({'error': 'File not found'}), 404

    return send_file(file_path, as_attachment=True,
                     download_name=f"{book['title']}.{book.get('format', 'txt')}")
