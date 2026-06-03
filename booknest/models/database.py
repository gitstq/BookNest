"""
Database models and initialization for BookNest.
Uses SQLite for zero-dependency, portable storage.
"""

import sqlite3
import os
import uuid
from datetime import datetime


def get_connection(db_path):
    """Create a database connection with row factory."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(app):
    """Initialize the database schema."""
    db_path = app.config['DATABASE']
    conn = get_connection(db_path)

    conn.executescript('''
        CREATE TABLE IF NOT EXISTS libraries (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            description TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS books (
            id TEXT PRIMARY KEY,
            library_id TEXT NOT NULL,
            title TEXT NOT NULL,
            author TEXT DEFAULT 'Unknown',
            isbn TEXT DEFAULT '',
            publisher TEXT DEFAULT '',
            publish_year INTEGER DEFAULT 0,
            language TEXT DEFAULT '',
            description TEXT DEFAULT '',
            format TEXT DEFAULT '',
            file_path TEXT NOT NULL,
            file_size INTEGER DEFAULT 0,
            cover_path TEXT DEFAULT '',
            page_count INTEGER DEFAULT 0,
            word_count INTEGER DEFAULT 0,
            current_page INTEGER DEFAULT 0,
            is_favorite INTEGER DEFAULT 0,
            is_read INTEGER DEFAULT 0,
            rating INTEGER DEFAULT 0,
            tags TEXT DEFAULT '',
            added_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_read_at TEXT DEFAULT '',
            FOREIGN KEY (library_id) REFERENCES libraries(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS reading_stats (
            id TEXT PRIMARY KEY,
            book_id TEXT NOT NULL,
            date TEXT NOT NULL,
            pages_read INTEGER DEFAULT 0,
            duration_seconds INTEGER DEFAULT 0,
            FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
            UNIQUE(book_id, date)
        );

        CREATE TABLE IF NOT EXISTS shelves (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            description TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS book_shelves (
            book_id TEXT NOT NULL,
            shelf_id TEXT NOT NULL,
            added_at TEXT NOT NULL,
            PRIMARY KEY (book_id, shelf_id),
            FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
            FOREIGN KEY (shelf_id) REFERENCES shelves(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_books_library ON books(library_id);
        CREATE INDEX IF NOT EXISTS idx_books_title ON books(title);
        CREATE INDEX IF NOT EXISTS idx_books_author ON books(author);
        CREATE INDEX IF NOT EXISTS idx_books_format ON books(format);
        CREATE INDEX IF NOT EXISTS idx_books_favorite ON books(is_favorite);
        CREATE INDEX IF NOT EXISTS idx_books_tags ON books(tags);
        CREATE INDEX IF NOT EXISTS idx_stats_book ON reading_stats(book_id);
        CREATE INDEX IF NOT EXISTS idx_stats_date ON reading_stats(date);
    ''')

    # Create default library if none exists
    cursor = conn.execute("SELECT COUNT(*) FROM libraries")
    if cursor.fetchone()[0] == 0:
        now = datetime.now().isoformat()
        conn.execute(
            "INSERT INTO libraries (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), 'Default', 'Default library for all books', now, now)
        )

    # Create default shelves
    cursor = conn.execute("SELECT COUNT(*) FROM shelves")
    if cursor.fetchone()[0] == 0:
        now = datetime.now().isoformat()
        default_shelves = [
            ('Reading', 'Currently reading books'),
            ('To Read', 'Books planned to read'),
            ('Finished', 'Completed books'),
            ('Favorites', 'Favorite books collection'),
        ]
        for name, desc in default_shelves:
            conn.execute(
                "INSERT INTO shelves (id, name, description, created_at) VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), name, desc, now)
            )

    conn.commit()
    conn.close()


def add_book(db_path, library_id, title, author, file_path, **kwargs):
    """Add a new book to the database."""
    conn = get_connection(db_path)
    now = datetime.now().isoformat()
    book_id = str(uuid.uuid4())

    file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0

    conn.execute('''
        INSERT INTO books (id, library_id, title, author, isbn, publisher, publish_year,
                          language, description, format, file_path, file_size, cover_path,
                          page_count, word_count, tags, added_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        book_id, library_id, title, author,
        kwargs.get('isbn', ''), kwargs.get('publisher', ''),
        kwargs.get('publish_year', 0), kwargs.get('language', ''),
        kwargs.get('description', ''), kwargs.get('format', ''),
        file_path, file_size, kwargs.get('cover_path', ''),
        kwargs.get('page_count', 0), kwargs.get('word_count', 0),
        kwargs.get('tags', ''), now, now
    ))
    conn.commit()
    conn.close()
    return book_id


def get_all_books(db_path, library_id=None, sort_by='added_at', order='desc',
                  limit=50, offset=0, search=None):
    """Get all books with optional filtering."""
    conn = get_connection(db_path)
    query = "SELECT * FROM books WHERE 1=1"
    params = []

    if library_id:
        query += " AND library_id = ?"
        params.append(library_id)

    if search:
        query += " AND (title LIKE ? OR author LIKE ? OR tags LIKE ? OR isbn LIKE ?)"
        search_pattern = f"%{search}%"
        params.extend([search_pattern, search_pattern, search_pattern, search_pattern])

    valid_sorts = ['title', 'author', 'added_at', 'updated_at', 'rating', 'page_count']
    sort_by = sort_by if sort_by in valid_sorts else 'added_at'
    order = 'DESC' if order.upper() == 'DESC' else 'ASC'

    query += f" ORDER BY {sort_by} {order} LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor = conn.execute(query, params)
    books = [dict(row) for row in cursor.fetchall()]

    cursor = conn.execute("SELECT COUNT(*) FROM books WHERE 1=1" +
                          (" AND library_id = ?" if library_id else "") +
                          (" AND (title LIKE ? OR author LIKE ? OR tags LIKE ?)" if search else ""),
                          params[:len(params)-2] if search else (params[:1] if library_id else []))
    total = cursor.fetchone()[0]

    conn.close()
    return books, total


def get_book_by_id(db_path, book_id):
    """Get a single book by ID."""
    conn = get_connection(db_path)
    cursor = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,))
    book = dict(cursor.fetchone()) if cursor.fetchone() else None
    conn.close()
    return book


def update_book(db_path, book_id, **kwargs):
    """Update book fields."""
    if not kwargs:
        return False
    conn = get_connection(db_path)
    kwargs['updated_at'] = datetime.now().isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in kwargs.keys())
    values = list(kwargs.values()) + [book_id]
    conn.execute(f"UPDATE books SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return True


def delete_book(db_path, book_id):
    """Delete a book and its reading stats."""
    conn = get_connection(db_path)
    book = get_book_by_id(db_path, book_id)
    if book:
        # Delete file
        if book.get('file_path') and os.path.exists(book['file_path']):
            os.remove(book['file_path'])
        # Delete cover
        if book.get('cover_path') and os.path.exists(book['cover_path']):
            os.remove(book['cover_path'])
    conn.execute("DELETE FROM reading_stats WHERE book_id = ?", (book_id,))
    conn.execute("DELETE FROM book_shelves WHERE book_id = ?", (book_id,))
    conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    conn.commit()
    conn.close()
    return True


def search_books(db_path, keyword, field='all'):
    """Search books by keyword."""
    conn = get_connection(db_path)
    if field == 'all':
        query = "SELECT * FROM books WHERE title LIKE ? OR author LIKE ? OR tags LIKE ? OR isbn LIKE ?"
        params = [f"%{keyword}%"] * 4
    else:
        query = f"SELECT * FROM books WHERE {field} LIKE ?"
        params = [f"%{keyword}%"]

    cursor = conn.execute(query, params)
    results = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return results


def get_libraries(db_path):
    """Get all libraries with book counts."""
    conn = get_connection(db_path)
    cursor = conn.execute('''
        SELECT l.*, COUNT(b.id) as book_count
        FROM libraries l
        LEFT JOIN books b ON l.id = b.library_id
        GROUP BY l.id
        ORDER BY l.name
    ''')
    libraries = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return libraries


def add_library(db_path, name, description=''):
    """Create a new library."""
    conn = get_connection(db_path)
    now = datetime.now().isoformat()
    lib_id = str(uuid.uuid4())
    try:
        conn.execute(
            "INSERT INTO libraries (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (lib_id, name, description, now, now)
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return None
    conn.close()
    return lib_id


def record_reading(db_path, book_id, pages_read, duration_seconds):
    """Record reading session statistics."""
    conn = get_connection(db_path)
    today = datetime.now().strftime('%Y-%m-%d')
    stat_id = str(uuid.uuid4())

    conn.execute('''
        INSERT INTO reading_stats (id, book_id, date, pages_read, duration_seconds)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(book_id, date) DO UPDATE SET
            pages_read = pages_read + ?,
            duration_seconds = duration_seconds + ?
    ''', (stat_id, book_id, today, pages_read, duration_seconds,
          pages_read, duration_seconds))

    # Update book's current page
    conn.execute('''
        UPDATE books SET current_page = current_page + ?, last_read_at = ?, updated_at = ?
        WHERE id = ?
    ''', (pages_read, datetime.now().isoformat(), datetime.now().isoformat(), book_id))

    conn.commit()
    conn.close()


def get_reading_stats(db_path, days=30):
    """Get reading statistics for the past N days."""
    conn = get_connection(db_path)
    cursor = conn.execute('''
        SELECT date, SUM(pages_read) as total_pages, SUM(duration_seconds) as total_duration,
               COUNT(DISTINCT book_id) as books_read
        FROM reading_stats
        WHERE date >= date('now', '-' || ? || ' days')
        GROUP BY date
        ORDER BY date
    ''', (days,))
    stats = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return stats


def get_db_stats(db_path):
    """Get overall database statistics."""
    conn = get_connection(db_path)
    stats = {}

    cursor = conn.execute("SELECT COUNT(*) FROM books")
    stats['total_books'] = cursor.fetchone()[0]

    cursor = conn.execute("SELECT COUNT(*) FROM libraries")
    stats['total_libraries'] = cursor.fetchone()[0]

    cursor = conn.execute("SELECT COALESCE(SUM(page_count), 0) FROM books")
    stats['total_pages'] = cursor.fetchone()[0]

    cursor = conn.execute("SELECT COALESCE(SUM(file_size), 0) FROM books")
    stats['total_size'] = cursor.fetchone()[0]

    cursor = conn.execute("SELECT COUNT(*) FROM books WHERE is_favorite = 1")
    stats['total_favorites'] = cursor.fetchone()[0]

    cursor = conn.execute("SELECT COUNT(*) FROM books WHERE is_read = 1")
    stats['total_read'] = cursor.fetchone()[0]

    cursor = conn.execute("SELECT COUNT(DISTINCT author) FROM books")
    stats['total_authors'] = cursor.fetchone()[0]

    # Format stats
    stats['total_size_formatted'] = _format_size(stats['total_size'])

    conn.close()
    return stats


def _format_size(size_bytes):
    """Format bytes to human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} TB"
