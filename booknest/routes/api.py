"""
API routes - system info, health check, and utility endpoints.
"""

from flask import Blueprint, jsonify, current_app, render_template
from booknest.models.database import get_db_stats

api_bp = Blueprint('api', __name__)


@api_bp.route('/')
def index():
    """Serve the main web UI."""
    return render_template('index.html')


@api_bp.route('/api/health')
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'service': 'BookNest',
        'version': '1.0.0'
    })


@api_bp.route('/api/info')
def system_info():
    """Get system information."""
    db_path = current_app.config['DATABASE']
    stats = get_db_stats(db_path)
    return jsonify({
        'service': 'BookNest',
        'version': '1.0.0',
        'config': {
            'books_dir': current_app.config['BOOKS_DIR'],
            'opds_enabled': current_app.config.get('OPDS_ENABLED', True),
        },
        'stats': stats
    })
