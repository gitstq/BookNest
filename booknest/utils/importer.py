"""
Batch import utility for importing books from directories.
"""

import os
from flask import current_app
from booknest.models.database import add_book, get_libraries
from booknest.utils.metadata import extract_metadata
from booknest.utils.cover import extract_cover


SUPPORTED_EXTENSIONS = {'.pdf', '.epub', '.mobi', '.txt', '.html', '.htm'}


def batch_import(app, directory, library_name='Default'):
    """Import all supported book files from a directory."""
    db_path = app.config['DATABASE']
    books_dir = app.config['BOOKS_DIR']
    cover_dir = app.config['COVER_DIR']

    # Get or create library
    libraries = get_libraries(db_path)
    library_id = None
    for lib in libraries:
        if lib['name'] == library_name:
            library_id = lib['id']
            break

    if not library_id:
        from booknest.models.database import add_library
        library_id = add_library(db_path, library_name)

    if not library_id:
        return 0

    count = 0
    for root, dirs, files in os.walk(directory):
        for filename in files:
            ext = os.path.splitext(filename)[1].lower()
            if ext not in SUPPORTED_EXTENSIONS:
                continue

            src_path = os.path.join(root, filename)

            # Skip if file is already in books directory
            if os.path.dirname(src_path) == books_dir:
                continue

            try:
                # Copy file to books directory
                book_filename = f"{os.urandom(8).hex()}{ext}"
                dest_path = os.path.join(books_dir, book_filename)

                import shutil
                shutil.copy2(src_path, dest_path)

                # Extract metadata
                metadata = extract_metadata(dest_path, filename)

                # Extract cover
                cover_path = ''
                try:
                    cover_path = extract_cover(dest_path, cover_dir, book_filename)
                except Exception:
                    pass

                # Add to database
                add_book(
                    db_path, library_id,
                    metadata.get('title', filename),
                    metadata.get('author', 'Unknown'),
                    dest_path,
                    isbn=metadata.get('isbn', ''),
                    publisher=metadata.get('publisher', ''),
                    publish_year=metadata.get('publish_year', 0),
                    language=metadata.get('language', ''),
                    description=metadata.get('description', ''),
                    format=ext.lstrip('.'),
                    cover_path=cover_path,
                    page_count=metadata.get('page_count', 0),
                    word_count=metadata.get('word_count', 0),
                )

                count += 1
                print(f"  ✅ Imported: {metadata.get('title', filename)}")
            except Exception as e:
                print(f"  ❌ Failed: {filename} - {e}")

    return count
