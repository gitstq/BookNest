"""
BookNest - Lightweight Personal Digital Library Management Engine
轻量级个人数字图书馆管理引擎
"""

import os
import sys
import click
from flask import Flask, jsonify
from flask_cors import CORS


def create_app(config=None):
    """Application factory pattern for creating Flask app instances."""
    app = Flask(
        __name__,
        template_folder=os.path.join(os.path.dirname(__file__), 'templates'),
        static_folder=os.path.join(os.path.dirname(__file__), 'templates', 'static'),
    )

    # Default configuration
    app.config.setdefault('SECRET_KEY', os.urandom(24).hex())
    app.config.setdefault('DATABASE', os.path.expanduser('~/.booknest/library.db'))
    app.config.setdefault('BOOKS_DIR', os.path.expanduser('~/.booknest/books'))
    app.config.setdefault('COVER_DIR', os.path.expanduser('~/.booknest/covers'))
    app.config.setdefault('UPLOAD_DIR', os.path.expanduser('~/.booknest/uploads'))
    app.config.setdefault('MAX_CONTENT_LENGTH', 512 * 1024 * 1024)  # 512MB
    app.config.setdefault('HOST', '0.0.0.0')
    app.config.setdefault('PORT', 7890)
    app.config.setdefault('DEBUG', False)
    app.config.setdefault('OPDS_ENABLED', True)

    # Apply custom config overrides
    if config:
        for key, value in config.items():
            app.config[key] = value

    # Ensure directories exist
    for dir_path in [app.config['BOOKS_DIR'], app.config['COVER_DIR'],
                     app.config['UPLOAD_DIR'], os.path.dirname(app.config['DATABASE'])]:
        os.makedirs(dir_path, exist_ok=True)

    # Enable CORS
    CORS(app)

    # Initialize database
    from booknest.models.database import init_db
    init_db(app)

    # Register blueprints (routes)
    from booknest.routes.books import books_bp
    from booknest.routes.library import library_bp
    from booknest.routes.reader import reader_bp
    from booknest.routes.opds import opds_bp
    from booknest.routes.api import api_bp

    app.register_blueprint(books_bp)
    app.register_blueprint(library_bp)
    app.register_blueprint(reader_bp)
    app.register_blueprint(opds_bp)
    app.register_blueprint(api_bp)

    # Error handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'error': 'Not found'}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({'error': 'Internal server error'}), 500

    return app


@click.group()
@click.version_option(version='1.0.0', prog_name='BookNest')
def cli():
    """📚 BookNest - Lightweight Personal Digital Library Management Engine"""
    pass


@cli.command()
@click.option('--host', default='0.0.0.0', help='Host to bind to')
@click.option('--port', default=7890, type=int, help='Port to listen on')
@click.option('--debug', is_flag=True, help='Enable debug mode')
@click.option('--books-dir', default=None, help='Custom books directory')
@click.option('--database', default=None, help='Custom database path')
def serve(host, port, debug, books_dir, database):
    """🚀 Start the BookNest web server"""
    config = {
        'HOST': host,
        'PORT': port,
        'DEBUG': debug,
    }
    if books_dir:
        config['BOOKS_DIR'] = os.path.abspath(books_dir)
    if database:
        config['DATABASE'] = os.path.abspath(database)

    app = create_app(config)
    click.echo(f"📚 BookNest v1.0.0 starting...")
    click.echo(f"🌐 Web UI: http://{host}:{port}")
    click.echo(f"📖 OPDS:  http://{host}:{port}/opds")
    click.echo(f"📂 Books: {app.config['BOOKS_DIR']}")
    click.echo(f"💾 DB:    {app.config['DATABASE']}")
    click.echo(f"{'⚠️  Debug mode' if debug else '✅ Production mode'}")
    click.echo("─" * 50)
    app.run(host=host, port=port, debug=debug)


@cli.command()
@click.argument('path', type=click.Path(exists=True))
@click.option('--library', default='Default', help='Target library name')
def import_dir(path, library):
    """📥 Import all books from a directory"""
    app = create_app()
    from booknest.utils.importer import batch_import
    count = batch_import(app, path, library)
    click.echo(f"✅ Imported {count} books into '{library}' library")


@cli.command()
@click.argument('keyword')
@click.option('--field', default='all', type=click.Choice(['all', 'title', 'author', 'isbn', 'tag']))
def search(keyword, field):
    """🔍 Search books in the library"""
    app = create_app()
    from booknest.models.database import search_books
    results = search_books(app.config['DATABASE'], keyword, field)
    if not results:
        click.echo("No books found.")
        return
    for book in results:
        click.echo(f"📖 {book['title']} by {book['author']} [{book.get('format', 'N/A')}]")
    click.echo(f"\nFound {len(results)} books")


@cli.command()
def info():
    """ℹ️ Show BookNest system information"""
    app = create_app()
    from booknest.models.database import get_db_stats
    stats = get_db_stats(app.config['DATABASE'])
    click.echo("📚 BookNest v1.0.0 - System Information")
    click.echo("─" * 40)
    click.echo(f"📂 Books Directory: {app.config['BOOKS_DIR']}")
    click.echo(f"💾 Database:        {app.config['DATABASE']}")
    click.echo(f"🖼️  Covers:         {app.config['COVER_DIR']}")
    click.echo(f"📊 Total Books:     {stats.get('total_books', 0)}")
    click.echo(f"📚 Total Libraries: {stats.get('total_libraries', 0)}")
    click.echo(f"📄 Total Pages:     {stats.get('total_pages', 0)}")
    click.echo(f"📡 OPDS Enabled:    {'Yes' if app.config['OPDS_ENABLED'] else 'No'}")


if __name__ == '__main__':
    cli()
