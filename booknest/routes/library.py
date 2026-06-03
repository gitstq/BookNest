"""
Library routes - manage libraries and shelves.
"""

from flask import Blueprint, request, jsonify, current_app
from booknest.models.database import (
    get_libraries, add_library, get_db_stats,
    get_all_books, get_reading_stats
)

library_bp = Blueprint('library', __name__)


@library_bp.route('/api/libraries', methods=['GET'])
def list_libraries():
    """Get all libraries with book counts."""
    db_path = current_app.config['DATABASE']
    libraries = get_libraries(db_path)
    return jsonify({'libraries': libraries})


@library_bp.route('/api/libraries', methods=['POST'])
def create_library():
    """Create a new library."""
    db_path = current_app.config['DATABASE']
    data = request.get_json()
    name = data.get('name', '').strip()
    if not name:
        return jsonify({'error': 'Library name required'}), 400

    lib_id = add_library(db_path, name, data.get('description', ''))
    if not lib_id:
        return jsonify({'error': 'Library already exists'}), 409

    return jsonify({'message': 'Library created', 'library_id': lib_id}), 201


@library_bp.route('/api/stats', methods=['GET'])
def dashboard_stats():
    """Get library dashboard statistics."""
    db_path = current_app.config['DATABASE']
    stats = get_db_stats(db_path)

    # Recent books
    books, _ = get_all_books(db_path, sort_by='added_at', order='desc', limit=10)
    stats['recent_books'] = books

    # Reading stats
    stats['reading_history'] = get_reading_stats(db_path, days=30)

    return jsonify(stats)


@library_bp.route('/api/stats/reading', methods=['GET'])
def reading_stats():
    """Get reading statistics."""
    db_path = current_app.config['DATABASE']
    days = request.args.get('days', 30, type=int)
    stats = get_reading_stats(db_path, days)
    return jsonify({'stats': stats})
