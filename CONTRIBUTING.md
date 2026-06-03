# Contributing to BookNest 📚

Thank you for your interest in contributing to BookNest! This guide outlines the process for contributing to the project.

## 🚀 Getting Started

### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)
- Git

### Setup
```bash
# Clone the repository
git clone https://github.com/gitstq/BookNest.git
cd BookNest

# Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate  # Windows

# Install dependencies
pip install -e ".[dev]"

# Run the application
booknest serve
```

## 📝 Contribution Guidelines

### Reporting Bugs
1. Check if the bug has already been reported in [Issues](https://github.com/gitstq/BookNest/issues)
2. If not, create a new issue with:
   - Clear description of the bug
   - Steps to reproduce
   - Expected behavior vs actual behavior
   - Environment details (OS, Python version, etc.)

### Suggesting Features
1. Open a new issue with the `[Feature]` prefix
2. Describe the feature and its use case
3. Explain why it would benefit the project

### Submitting Pull Requests
1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature-name`
3. Make your changes
4. Write/update tests for your changes
5. Ensure all tests pass: `pytest`
6. Format code: `black booknest/`
7. Commit with conventional commit messages:
   - `feat: add new feature`
   - `fix: resolve bug`
   - `docs: update documentation`
   - `refactor: code refactoring`
   - `test: add tests`
   - `chore: maintenance tasks`
8. Push to your fork: `git push origin feature/your-feature-name`
9. Create a Pull Request

### Code Style
- Follow PEP 8 guidelines
- Use `black` for code formatting (line length: 100)
- Add docstrings to all public functions and classes
- Keep functions focused and small

## 🧪 Testing
```bash
# Run all tests
pytest

# Run with coverage report
pytest --cov=booknest

# Run specific test file
pytest tests/test_database.py
```

## 📄 License
By contributing to BookNest, you agree that your contributions will be licensed under the MIT License.
