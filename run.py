"""
AI Study Assistant — Entry Point
Initializes the database, loads models, and starts the Flask server.
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from backend.database import init_db
from backend.app import app


def main():
    """Initialize and start the application."""
    print("=" * 50)
    print("🎓 AI Study Assistant")
    print("=" * 50)

    # Initialize database
    print("\n📁 Initializing database...")
    init_db()

    # Start Flask server
    print("\n🚀 Starting server at http://localhost:5000")
    print("   Press Ctrl+C to stop\n")

    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True,
        use_reloader=False  # Avoid loading models twice
    )


if __name__ == '__main__':
    main()
