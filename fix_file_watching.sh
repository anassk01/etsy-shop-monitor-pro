#!/bin/bash
# Quick fix for excessive file watching messages
# Run this script to reduce the noise from watchfiles

echo "🔧 Applying quick fixes for file watching noise..."

# Option 1: Filter logs to hide watchfiles messages
echo "📝 Creating log filtering alias..."
echo 'alias docker-logs-clean="docker-compose logs app | grep -v watchfiles"' >> ~/.bashrc

# Option 2: Create a .dockerignore file to reduce files being watched
echo "📁 Creating .dockerignore to reduce watched files..."
cat > .dockerignore << 'EOF'
# Reduce files copied to Docker context
logs/
*.log
__pycache__/
*.pyc
*.pyo
.pytest_cache/
.coverage
htmlcov/
.git/
.gitignore
README.md
*.md
.env.example
collect_files.sh
collected_files.md

# Development files
.vscode/
.idea/
*.swp
*.swo
*~

# OS files
.DS_Store
Thumbs.db

# Build artifacts
dist/
build/
*.egg-info/
EOF

# Option 3: Create a production docker-compose override
echo "🚀 Creating docker-compose.override.yml for cleaner development..."
cat > docker-compose.override.yml << 'EOF'
# Override for development to reduce file watching noise
services:
  app:
    environment:
      # Disable reload in development if needed
      # RELOAD_ENABLED: "false"
      
      # Reduce Python buffer for immediate log output
      PYTHONUNBUFFERED: "1"
      
      # Optimize file watching
      WATCHFILES_FORCE_POLLING: "false"
      
    # Override command to use production mode (no file watching)
    # Uncomment the line below to disable auto-reload completely
    # command: ["python", "main.py"]
    
    # More specific volume mounts to reduce file watching scope
    volumes:
      - ./logs:/app/logs:z
      # Only mount source in development - comment out for production
      - ./src:/app/src:z
      - ./config:/app/config:z
      # Exclude problematic directories from the container
      - /app/src/__pycache__
      - /app/config/__pycache__
EOF

# Option 4: Create environment variable file for production mode
echo "⚙️ Creating .env.production for production-like development..."
cat > .env.production << 'EOF'
# Production-like environment for development
# Use this to run without file watching: docker-compose --env-file .env.production up

DEBUG=False
RELOAD_ENABLED=False
LOG_LEVEL=INFO

# Keep all your other settings from .env
# ETSY_API_KEY=your_key_here
# ETSY_API_SECRET=your_secret_here
# etc...
EOF

echo "✅ Applied the following fixes:"
echo "   1. Created .dockerignore to reduce Docker context"
echo "   2. Added docker-compose.override.yml for development options"
echo "   3. Created .env.production for production-like mode"
echo "   4. Added log filtering alias to ~/.bashrc"
echo ""
echo "💡 To use these fixes:"
echo ""
echo "🔇 Option 1 - Filter logs (immediate):"
echo "   source ~/.bashrc"
echo "   docker-logs-clean"
echo ""
echo "🔇 Option 2 - Run without auto-reload:"
echo "   Uncomment the command line in docker-compose.override.yml"
echo "   docker-compose down && docker-compose up -d"
echo ""
echo "🔇 Option 3 - Production mode:"
echo "   docker-compose --env-file .env.production up -d"
echo ""
echo "🔇 Option 4 - View only important logs:"
echo "   docker-compose logs app | grep -E '(ERROR|WARNING|INFO.*Starting|INFO.*Application)'"
echo ""
echo "🔄 To undo: Remove the created files and restart containers" 