/**
 * BookNest - Digital Library Management Engine
 * Frontend JavaScript Application
 */

(function() {
    'use strict';

    // ===== STATE =====
    const state = {
        currentView: 'dashboard',
        currentPage: 1,
        totalPages: 1,
        perPage: 20,
        sortBy: 'added_at',
        libraryFilter: '',
        books: [],
        stats: {},
    };

    // ===== API HELPERS =====
    async function api(url, options = {}) {
        try {
            const response = await fetch(url, options);
            if (!response.ok) {
                const err = await response.json().catch(() => ({}));
                throw new Error(err.error || `HTTP ${response.status}`);
            }
            return await response.json();
        } catch (error) {
            console.error('API Error:', error);
            showToast(error.message, 'error');
            throw error;
        }
    }

    // ===== NAVIGATION =====
    function navigate(view) {
        state.currentView = view;
        document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
        document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));

        const viewEl = document.getElementById(`view-${view}`);
        const navEl = document.querySelector(`.nav-item[data-view="${view}"]`);

        if (viewEl) viewEl.classList.add('active');
        if (navEl) navEl.classList.add('active');

        // Close sidebar on mobile
        document.getElementById('sidebar').classList.remove('open');

        // Load data for the view
        switch(view) {
            case 'dashboard': loadDashboard(); break;
            case 'library': loadLibrary(); break;
            case 'favorites': loadFavorites(); break;
            case 'reading': loadReading(); break;
            case 'settings': loadSettings(); break;
        }
    }

    // ===== DASHBOARD =====
    async function loadDashboard() {
        try {
            const stats = await api('/api/stats');
            state.stats = stats;

            document.getElementById('totalBooks').textContent = stats.total_books || 0;
            document.getElementById('totalPages').textContent = formatNumber(stats.total_pages || 0);
            document.getElementById('totalFavorites').textContent = stats.total_favorites || 0;
            document.getElementById('totalRead').textContent = stats.total_read || 0;
            document.getElementById('totalAuthors').textContent = stats.total_authors || 0;
            document.getElementById('totalSize').textContent = stats.total_size_formatted || '0 B';

            const recentContainer = document.getElementById('recentBooks');
            if (stats.recent_books && stats.recent_books.length > 0) {
                recentContainer.innerHTML = stats.recent_books.map(book => createBookCard(book)).join('');
            } else {
                recentContainer.innerHTML = createEmptyState('📚', 'No books yet', 'Upload your first book to get started!');
            }
        } catch (e) {
            console.error('Failed to load dashboard:', e);
        }
    }

    // ===== LIBRARY =====
    async function loadLibrary() {
        try {
            const params = new URLSearchParams({
                sort: state.sortBy,
                order: 'desc',
                page: state.currentPage,
                per_page: state.perPage,
            });
            if (state.libraryFilter) params.set('library', state.libraryFilter);

            const data = await api(`/api/books?${params}`);
            state.books = data.books;
            state.totalPages = data.total_pages;

            const container = document.getElementById('libraryBooks');
            if (data.books.length > 0) {
                container.innerHTML = data.books.map(book => createBookCard(book)).join('');
                renderPagination();
            } else {
                container.innerHTML = createEmptyState('📖', 'No books found', 'Upload books or adjust your filters.');
            }

            // Load libraries dropdown
            loadLibraries();
        } catch (e) {
            console.error('Failed to load library:', e);
        }
    }

    async function loadLibraries() {
        try {
            const data = await api('/api/libraries');
            const select = document.getElementById('librarySelect');
            select.innerHTML = '<option value="">All Libraries</option>' +
                data.libraries.map(lib =>
                    `<option value="${lib.id}" ${lib.id === state.libraryFilter ? 'selected' : ''}>${lib.name} (${lib.book_count})</option>`
                ).join('');
        } catch (e) {
            console.error('Failed to load libraries:', e);
        }
    }

    // ===== FAVORITES =====
    async function loadFavorites() {
        try {
            const data = await api('/api/books?sort=added_at&order=desc&per_page=100');
            const favorites = data.books.filter(b => b.is_favorite);
            const container = document.getElementById('favoritesBooks');
            if (favorites.length > 0) {
                container.innerHTML = favorites.map(book => createBookCard(book)).join('');
            } else {
                container.innerHTML = createEmptyState('⭐', 'No favorites yet', 'Mark books as favorites to see them here.');
            }
        } catch (e) {
            console.error('Failed to load favorites:', e);
        }
    }

    // ===== READING =====
    async function loadReading() {
        try {
            const data = await api('/api/books?sort=last_read_at&order=desc&per_page=100');
            const reading = data.books.filter(b => !b.is_read && b.current_page > 0);
            const container = document.getElementById('readingBooks');
            if (reading.length > 0) {
                container.innerHTML = reading.map(book => createBookCard(book)).join('');
            } else {
                container.innerHTML = createEmptyState('📖', 'Not reading anything', 'Start reading a book to track your progress.');
            }
        } catch (e) {
            console.error('Failed to load reading list:', e);
        }
    }

    // ===== SETTINGS =====
    async function loadSettings() {
        try {
            const info = await api('/api/info');
            document.getElementById('opdsUrl').textContent = `${window.location.origin}/opds`;

            const systemInfo = document.getElementById('systemInfo');
            systemInfo.innerHTML = `
                <div class="info-item">
                    <span class="label">Version</span>
                    <span class="value">${info.version}</span>
                </div>
                <div class="info-item">
                    <span class="label">Books Directory</span>
                    <span class="value">${info.config.books_dir}</span>
                </div>
                <div class="info-item">
                    <span class="label">Total Books</span>
                    <span class="value">${info.stats.total_books}</span>
                </div>
                <div class="info-item">
                    <span class="label">Total Size</span>
                    <span class="value">${info.stats.total_size_formatted}</span>
                </div>
                <div class="info-item">
                    <span class="label">OPDS</span>
                    <span class="value">${info.config.opds_enabled ? '✅ Enabled' : '❌ Disabled'}</span>
                </div>
                <div class="info-item">
                    <span class="label">Authors</span>
                    <span class="value">${info.stats.total_authors}</span>
                </div>
            `;
        } catch (e) {
            console.error('Failed to load settings:', e);
        }
    }

    // ===== BOOK CARD =====
    function createBookCard(book) {
        const coverHtml = book.cover_path
            ? `<img src="/api/books/${book.id}/cover" alt="${escapeHtml(book.title)}" loading="lazy">`
            : `<div class="book-cover-placeholder">
                   <div class="book-icon">📖</div>
                   <div class="format-badge">${book.format || '?'}</div>
               </div>`;

        const stars = '★'.repeat(book.rating || 0) + '☆'.repeat(5 - (book.rating || 0));

        return `
            <div class="book-card" onclick="showBookDetail('${book.id}')" data-book-id="${book.id}">
                <div class="book-cover">
                    ${coverHtml}
                    <button class="book-favorite ${book.is_favorite ? 'active' : ''}"
                            onclick="event.stopPropagation(); toggleFavorite('${book.id}')"
                            title="Toggle favorite">
                        ${book.is_favorite ? '⭐' : '☆'}
                    </button>
                </div>
                <div class="book-info">
                    <div class="book-title">${escapeHtml(book.title)}</div>
                    <div class="book-author">${escapeHtml(book.author)}</div>
                    <div class="book-meta">
                        <span class="book-format">${book.format || '?'}</span>
                        <span class="book-rating">${book.rating ? stars : ''}</span>
                    </div>
                </div>
            </div>
        `;
    }

    // ===== BOOK DETAIL MODAL =====
    async function showBookDetail(bookId) {
        try {
            const book = await api(`/api/books/${bookId}`);
            const modal = document.getElementById('bookModal');
            const body = document.getElementById('modalBody');

            const stars = [1,2,3,4,5].map(i =>
                `<span class="btn-icon" onclick="rateBook('${bookId}', ${i})" title="${i} star">${i <= (book.rating||0) ? '⭐' : '☆'}</span>`
            ).join('');

            body.innerHTML = `
                <div class="book-detail">
                    <div class="book-detail-cover">
                        ${book.cover_path
                            ? `<img src="/api/books/${book.id}/cover" style="width:100%;height:100%;object-fit:cover;border-radius:8px">`
                            : `<div style="text-align:center"><div style="font-size:48px">📖</div><div style="margin-top:8px;font-size:14px">${book.format?.toUpperCase() || ''}</div></div>`
                        }
                    </div>
                    <div class="book-detail-info">
                        <h2>${escapeHtml(book.title)}</h2>
                        <div class="author">by ${escapeHtml(book.author)}</div>
                        <div class="book-detail-meta">
                            <div class="meta-item">
                                <span class="meta-label">Format</span>
                                <span class="meta-value">${(book.format || 'N/A').toUpperCase()}</span>
                            </div>
                            <div class="meta-item">
                                <span class="meta-label">Pages</span>
                                <span class="meta-value">${book.page_count || 'N/A'}</span>
                            </div>
                            <div class="meta-item">
                                <span class="meta-label">Language</span>
                                <span class="meta-value">${book.language || 'N/A'}</span>
                            </div>
                            <div class="meta-item">
                                <span class="meta-label">Size</span>
                                <span class="meta-value">${formatFileSize(book.file_size)}</span>
                            </div>
                            <div class="meta-item">
                                <span class="meta-label">Publisher</span>
                                <span class="meta-value">${book.publisher || 'N/A'}</span>
                            </div>
                            <div class="meta-item">
                                <span class="meta-label">Year</span>
                                <span class="meta-value">${book.publish_year || 'N/A'}</span>
                            </div>
                        </div>
                        <div style="margin-bottom:12px">
                            <span class="meta-label">Rating:</span> ${stars}
                        </div>
                        <div class="book-detail-actions">
                            <a href="/read/${book.id}" class="btn btn-primary" target="_blank">📖 Read</a>
                            <a href="/api/books/${book.id}/download" class="btn btn-secondary" download>📥 Download</a>
                            <button class="btn btn-secondary" onclick="toggleFavorite('${book.id}')">
                                ${book.is_favorite ? '⭐ Unfavorite' : '☆ Favorite'}
                            </button>
                            <button class="btn btn-secondary" onclick="toggleRead('${book.id}')">
                                ${book.is_read ? '✅ Unmark Read' : '☐ Mark Read'}
                            </button>
                            <button class="btn btn-danger" onclick="deleteBook('${book.id}')">🗑️ Delete</button>
                        </div>
                        ${book.description ? `<div class="book-description">${escapeHtml(book.description)}</div>` : ''}
                        ${book.tags ? `<div class="book-description"><strong>Tags:</strong> ${escapeHtml(book.tags)}</div>` : ''}
                    </div>
                </div>
            `;

            modal.classList.add('active');
        } catch (e) {
            console.error('Failed to load book detail:', e);
        }
    }

    // ===== BOOK ACTIONS =====
    async function toggleFavorite(bookId) {
        try {
            const result = await api(`/api/books/${bookId}/favorite`, { method: 'POST' });
            showToast(result.is_favorite ? '⭐ Added to favorites' : 'Removed from favorites', 'success');
            // Refresh current view
            navigate(state.currentView);
        } catch (e) {}
    }

    async function toggleRead(bookId) {
        try {
            const result = await api(`/api/books/${bookId}/read`, { method: 'POST' });
            showToast(result.is_read ? '✅ Marked as read' : 'Marked as unread', 'success');
            navigate(state.currentView);
        } catch (e) {}
    }

    async function rateBook(bookId, rating) {
        try {
            await api(`/api/books/${bookId}/rate`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ rating }),
            });
            showToast(`Rated ${rating} star${rating > 1 ? 's' : ''}`, 'success');
            showBookDetail(bookId);
        } catch (e) {}
    }

    async function deleteBook(bookId) {
        if (!confirm('Are you sure you want to delete this book? This cannot be undone.')) return;
        try {
            await api(`/api/books/${bookId}`, { method: 'DELETE' });
            showToast('🗑️ Book deleted', 'success');
            document.getElementById('bookModal').classList.remove('active');
            navigate(state.currentView);
        } catch (e) {}
    }

    // ===== UPLOAD =====
    function setupUpload() {
        const uploadArea = document.getElementById('uploadArea');
        const fileInput = document.getElementById('fileInput');

        uploadArea.addEventListener('click', () => fileInput.click());

        uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadArea.classList.add('dragover');
        });

        uploadArea.addEventListener('dragleave', () => {
            uploadArea.classList.remove('dragover');
        });

        uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('dragover');
            handleFiles(e.dataTransfer.files);
        });

        fileInput.addEventListener('change', (e) => {
            handleFiles(e.target.files);
            fileInput.value = '';
        });
    }

    async function handleFiles(files) {
        if (!files.length) return;

        const progress = document.getElementById('uploadProgress');
        const progressFill = document.getElementById('progressFill');
        const progressText = document.getElementById('progressText');

        progress.style.display = 'block';

        for (let i = 0; i < files.length; i++) {
            const file = files[i];
            const percent = Math.round(((i + 1) / files.length) * 100);
            progressFill.style.width = `${percent}%`;
            progressText.textContent = `Uploading ${i + 1}/${files.length}: ${file.name}`;

            const formData = new FormData();
            formData.append('file', file);

            try {
                await api('/api/books', {
                    method: 'POST',
                    body: formData,
                });
                showToast(`✅ Uploaded: ${file.name}`, 'success');
            } catch (e) {
                showToast(`❌ Failed: ${file.name}`, 'error');
            }
        }

        setTimeout(() => {
            progress.style.display = 'none';
            progressFill.style.width = '0%';
            navigate('library');
        }, 500);
    }

    // ===== SEARCH =====
    async function searchBooks() {
        const query = document.getElementById('searchInput').value.trim();
        if (!query) return;

        try {
            const data = await api(`/api/books/search?q=${encodeURIComponent(query)}`);
            const modal = document.getElementById('searchModal');
            const results = document.getElementById('searchResults');

            if (data.books.length > 0) {
                results.innerHTML = `<div class="book-grid">${data.books.map(book => createBookCard(book)).join('')}</div>`;
            } else {
                results.innerHTML = createEmptyState('🔍', 'No results found', `No books matching "${escapeHtml(query)}"`);
            }

            modal.classList.add('active');
        } catch (e) {}
    }

    // ===== PAGINATION =====
    function renderPagination() {
        const container = document.getElementById('pagination');
        if (state.totalPages <= 1) {
            container.innerHTML = '';
            return;
        }

        let html = '';
        html += `<button class="page-btn" ${state.currentPage <= 1 ? 'disabled' : ''} onclick="goToPage(${state.currentPage - 1})">‹</button>`;

        const start = Math.max(1, state.currentPage - 2);
        const end = Math.min(state.totalPages, state.currentPage + 2);

        if (start > 1) {
            html += `<button class="page-btn" onclick="goToPage(1)">1</button>`;
            if (start > 2) html += `<span style="padding:0 4px">...</span>`;
        }

        for (let i = start; i <= end; i++) {
            html += `<button class="page-btn ${i === state.currentPage ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
        }

        if (end < state.totalPages) {
            if (end < state.totalPages - 1) html += `<span style="padding:0 4px">...</span>`;
            html += `<button class="page-btn" onclick="goToPage(${state.totalPages})">${state.totalPages}</button>`;
        }

        html += `<button class="page-btn" ${state.currentPage >= state.totalPages ? 'disabled' : ''} onclick="goToPage(${state.currentPage + 1})">›</button>`;

        container.innerHTML = html;
    }

    window.goToPage = function(page) {
        state.currentPage = page;
        loadLibrary();
        window.scrollTo(0, 0);
    };

    // ===== UTILITIES =====
    function escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    function formatNumber(num) {
        if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
        if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
        return num.toString();
    }

    function formatFileSize(bytes) {
        if (!bytes) return 'N/A';
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
        if (bytes < 1073741824) return (bytes / 1048576).toFixed(1) + ' MB';
        return (bytes / 1073741824).toFixed(1) + ' GB';
    }

    function createEmptyState(icon, title, description) {
        return `
            <div class="empty-state">
                <div class="icon">${icon}</div>
                <h3>${title}</h3>
                <p>${description}</p>
            </div>
        `;
    }

    function showToast(message, type = '') {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        document.body.appendChild(toast);
        setTimeout(() => toast.remove(), 3000);
    }

    function copyToClipboard(text) {
        navigator.clipboard.writeText(text).then(() => {
            showToast('📋 Copied to clipboard', 'success');
        }).catch(() => {
            showToast('Failed to copy', 'error');
        });
    }

    // ===== EXPOSE GLOBAL FUNCTIONS =====
    window.showBookDetail = showBookDetail;
    window.toggleFavorite = toggleFavorite;
    window.toggleRead = toggleRead;
    window.rateBook = rateBook;
    window.deleteBook = deleteBook;
    window.copyToClipboard = copyToClipboard;

    // ===== INITIALIZATION =====
    document.addEventListener('DOMContentLoaded', function() {
        // Navigation
        document.querySelectorAll('.nav-item').forEach(item => {
            item.addEventListener('click', () => navigate(item.dataset.view));
        });

        // Menu toggle (mobile)
        document.getElementById('menuToggle').addEventListener('click', () => {
            document.getElementById('sidebar').classList.toggle('open');
        });

        // Search
        document.getElementById('searchBtn').addEventListener('click', searchBooks);
        document.getElementById('searchInput').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') searchBooks();
        });

        // Upload button
        document.getElementById('uploadBtn').addEventListener('click', () => navigate('upload'));

        // Sort & Filter
        document.getElementById('sortSelect').addEventListener('change', (e) => {
            state.sortBy = e.target.value;
            state.currentPage = 1;
            loadLibrary();
        });

        document.getElementById('librarySelect').addEventListener('change', (e) => {
            state.libraryFilter = e.target.value;
            state.currentPage = 1;
            loadLibrary();
        });

        // Modals close
        document.getElementById('modalClose').addEventListener('click', () => {
            document.getElementById('bookModal').classList.remove('active');
        });
        document.getElementById('searchModalClose').addEventListener('click', () => {
            document.getElementById('searchModal').classList.remove('active');
        });

        // Close modals on backdrop click
        document.querySelectorAll('.modal').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) modal.classList.remove('active');
            });
        });

        // Upload setup
        setupUpload();

        // Load dashboard
        loadDashboard();
    });

})();
