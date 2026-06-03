"""
Tests for BookNest database module.
"""

import os
import sys
import tempfile
import pytest

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from booknest.models.database import (
    init_db, add_book, get_all_books, get_book_by_id,
    update_book, delete_book, search_books, get_libraries,
    add_library, get_db_stats, get_connection
)


@pytest.fixture
def app_config():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    yield db_path
    if os.path.exists(db_path):
        os.unlink(db_path)


@pytest.fixture
def test_app(app_config):
    """Create a minimal Flask app for testing."""
    from booknest.app import create_app
    app = create_app({
        'DATABASE': app_config,
        'BOOKS_DIR': tempfile.mkdtemp(),
        'COVER_DIR': tempfile.mkdtemp(),
        'UPLOAD_DIR': tempfile.mkdtemp(),
        'SECRET_KEY': 'test-secret-key',
        'TESTING': True,
    })
    return app


class TestDatabase:
    """Test database operations."""

    def test_init_db_creates_tables(self, test_app):
        """Test that init_db creates all required tables."""
        conn = get_connection(test_app.config['DATABASE'])
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()

        expected = {'libraries', 'books', 'reading_stats', 'shelves', 'book_shelves'}
        assert expected.issubset(tables)

    def test_init_db_creates_default_library(self, test_app):
        """Test that a default library is created."""
        libraries = get_libraries(test_app.config['DATABASE'])
        assert len(libraries) >= 1
        assert any(lib['name'] == 'Default' for lib in libraries)

    def test_add_book(self, test_app):
        """Test adding a book to the database."""
        libs = get_libraries(test_app.config['DATABASE'])
        library_id = libs[0]['id']

        # Create a temp file for the book
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
            f.write(b'%PDF-1.4 test content')
            temp_path = f.name

        book_id = add_book(
            test_app.config['DATABASE'], library_id,
            'Test Book', 'Test Author', temp_path,
            format='pdf', page_count=100, word_count=15000
        )

        assert book_id is not None
        assert len(book_id) == 36  # UUID format

        # Clean up
        os.unlink(temp_path)

    def test_get_all_books(self, test_app):
        """Test retrieving books."""
        books, total = get_all_books(test_app.config['DATABASE'])
        assert isinstance(books, list)
        assert isinstance(total, int)

    def test_search_books(self, test_app):
        """Test book search functionality."""
        results = search_books(test_app.config['DATABASE'], 'nonexistent')
        assert isinstance(results, list)

    def test_get_db_stats(self, test_app):
        """Test database statistics."""
        stats = get_db_stats(test_app.config['DATABASE'])
        assert 'total_books' in stats
        assert 'total_libraries' in stats
        assert 'total_pages' in stats
        assert 'total_size' in stats
        assert 'total_size_formatted' in stats

    def test_add_library(self, test_app):
        """Test creating a new library."""
        lib_id = add_library(test_app.config['DATABASE'], 'Test Library', 'A test library')
        assert lib_id is not None

        libraries = get_libraries(test_app.config['DATABASE'])
        assert any(lib['name'] == 'Test Library' for lib in libraries)

    def test_add_duplicate_library(self, test_app):
        """Test that duplicate library names are rejected."""
        add_library(test_app.config['DATABASE'], 'Unique Library')
        result = add_library(test_app.config['DATABASE'], 'Unique Library')
        assert result is None


class TestMetadata:
    """Test metadata extraction."""

    def test_extract_metadata_txt(self):
        """Test metadata extraction from text files."""
        from booknest.utils.metadata import extract_metadata

        with tempfile.NamedTemporaryFile(suffix='.txt', delete=False, mode='w') as f:
            f.write('Hello world this is a test file with some content.')
            temp_path = f.name

        metadata = extract_metadata(temp_path, 'test_file.txt')
        assert 'test file' in metadata['title']  # filename without extension used as title
        assert metadata['format'] == 'txt'
        assert metadata['word_count'] > 0

        os.unlink(temp_path)

    def test_extract_metadata_unknown_format(self):
        """Test metadata extraction for unknown formats."""
        from booknest.utils.metadata import extract_metadata

        with tempfile.NamedTemporaryFile(suffix='.xyz', delete=False) as f:
            f.write(b'test')
            temp_path = f.name

        metadata = extract_metadata(temp_path, 'test.xyz')
        assert metadata['title'] == 'test'  # fallback: filename without extension
        assert metadata['format'] == 'xyz'

        os.unlink(temp_path)


class TestAPIEndpoints:
    """Test Flask API endpoints."""

    def test_health_check(self, test_app):
        """Test health check endpoint."""
        with test_app.test_client() as client:
            response = client.get('/api/health')
            assert response.status_code == 200
            data = response.get_json()
            assert data['status'] == 'healthy'
            assert data['service'] == 'BookNest'

    def test_info_endpoint(self, test_app):
        """Test system info endpoint."""
        with test_app.test_client() as client:
            response = client.get('/api/info')
            assert response.status_code == 200
            data = response.get_json()
            assert data['service'] == 'BookNest'
            assert 'stats' in data

    def test_list_books_empty(self, test_app):
        """Test listing books when library is empty."""
        with test_app.test_client() as client:
            response = client.get('/api/books')
            assert response.status_code == 200
            data = response.get_json()
            assert 'books' in data
            assert 'total' in data

    def test_get_nonexistent_book(self, test_app):
        """Test getting a book that doesn't exist."""
        with test_app.test_client() as client:
            response = client.get('/api/books/nonexistent-id')
            assert response.status_code == 404

    def test_search_no_query(self, test_app):
        """Test search without query parameter."""
        with test_app.test_client() as client:
            response = client.get('/api/books/search')
            assert response.status_code == 400

    def test_opds_root(self, test_app):
        """Test OPDS root feed."""
        with test_app.test_client() as client:
            response = client.get('/opds')
            assert response.status_code == 200
            assert 'application/atom+xml' in response.content_type


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
