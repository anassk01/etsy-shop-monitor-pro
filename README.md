# 🛍️ Etsy Shop Monitor

A comprehensive monitoring and analytics system for Etsy shop owners. Track your shop's performance, get alerts for important events, and make data-driven decisions to grow your business.

## ✨ Features

### 📊 Real-time Monitoring
- **Shop Overview**: Track active listings, favorites, and overall shop health
- **Inventory Management**: Get alerts for low stock items before they run out
- **Performance Metrics**: Monitor views, favorites, and conversion rates
- **Historical Tracking**: See how your shop grows over time

### 🚨 Smart Alerts
- Low inventory warnings
- Vacation mode reminders
- Stagnant growth notifications
- Customizable alert thresholds

### 📈 Analytics & Insights
- Top performing products
- Sales trends and patterns
- Customer behavior analysis
- Revenue tracking

### 🔄 Automated Data Collection
- Configurable update intervals
- Intelligent rate limiting
- Automatic token refresh
- Background task processing

## 🚀 Quick Start

### Prerequisites

- Python 3.11 or higher
- PostgreSQL 14+ (or Docker)
- Redis 6+ (or Docker)
- Etsy API credentials

### Option 1: Docker Installation (Recommended)

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/etsy-shop-monitor.git
   cd etsy-shop-monitor
   ```

2. **Copy environment configuration**
   ```bash
   cp config/.env.example config/.env
   ```

3. **Edit `.env` with your Etsy API credentials**
   ```bash
   # Edit with your favorite editor
   nano config/.env
   ```

4. **Start the application**
   ```bash
   docker-compose up -d
   ```

5. **Run initial authentication**
   ```bash
   docker-compose run --rm app python scripts/initial_auth.py
   ```

6. **Access the dashboard**
   
   Open http://localhost:8000 in your browser

### Option 2: Manual Installation

1. **Install system dependencies (Fedora)**
   ```bash
   sudo dnf install python3 python3-pip postgresql postgresql-server redis
   sudo systemctl start postgresql redis
   sudo systemctl enable postgresql redis
   ```

2. **Create Python virtual environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install Python packages**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up PostgreSQL**
   ```bash
   sudo -u postgres createuser etsy_user -P
   sudo -u postgres createdb etsy_monitor -O etsy_user
   ```

5. **Configure environment**
   ```bash
   cp config/.env.example config/.env
   # Edit .env with your settings
   ```

6. **Initialize database**
   ```bash
   python scripts/setup_database.py
   ```

7. **Authenticate with Etsy**
   ```bash
   python scripts/initial_auth.py
   ```

8. **Start the application**
   ```bash
   python main.py
   ```

## 📝 Configuration

### Etsy API Setup

1. Go to https://www.etsy.com/developers/register
2. Create a new app
3. Copy your keystring and shared secret to `.env`

### Environment Variables

Key settings in `.env`:

```bash
# Etsy API
ETSY_API_KEY=your_keystring_here
ETSY_API_SECRET=your_shared_secret_here

# Database
DATABASE_URL=postgresql://user:pass@localhost/etsy_monitor

# Update Intervals (seconds)
SHOP_UPDATE_INTERVAL=3600      # 1 hour
LISTING_UPDATE_INTERVAL=1800   # 30 minutes
ANALYTICS_UPDATE_INTERVAL=900  # 15 minutes

# Alerts
LOW_INVENTORY_THRESHOLD=5
ALERT_EMAIL=your-email@example.com
```

## 📖 Usage Guide

### Dashboard Overview

The web dashboard shows:
- **Shop Statistics**: Active listings, favorites, total sales
- **Active Alerts**: Important notifications requiring attention
- **Low Stock Items**: Products that need restocking
- **Top Performers**: Your best-selling and most-viewed items

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Web dashboard |
| `/api/health` | GET | Health check |
| `/api/shop` | GET | Shop information |
| `/api/shop/stats` | GET | Shop analytics |
| `/api/alerts` | GET | List alerts |
| `/api/listings/low-stock` | GET | Low stock items |
| `/api/listings/top-performers` | GET | Best products |
| `/api/collect/shop` | POST | Trigger manual data collection |

### Manual Data Collection

To manually update your data:

```bash
# Using the API
curl -X POST http://localhost:8000/api/collect/shop

# Using the script
python scripts/run_collector.py
```

### Scheduling Updates

The system automatically collects data based on your configured intervals. You can also set up system cron jobs:

```bash
# Add to crontab
*/30 * * * * cd /path/to/etsy-shop-monitor && python scripts/run_collector.py
```

## 🔧 Development

### Project Structure

```
etsy-shop-monitor/
├── config/              # Configuration files
├── src/                 # Source code
│   ├── api/            # Etsy API client
│   ├── auth/           # OAuth handling
│   ├── collectors/     # Data collectors
│   ├── models/         # Database models
│   └── services/       # Business logic
├── scripts/            # Utility scripts
├── tests/              # Test suite
├── logs/               # Application logs
└── main.py            # Application entry point
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test
pytest tests/test_auth.py
```

### Code Quality

```bash
# Format code
black .

# Lint code
flake8 src tests

# Type checking
mypy src
```

## 🐛 Troubleshooting

### Common Issues

**Authentication Fails**
- Ensure your API credentials are correct
- Check that redirect URI matches exactly
- Try clearing tokens: `rm config/.encryption_key`

**Database Connection Error**
- Verify PostgreSQL is running
- Check database credentials
- Ensure database exists

**Rate Limiting**
- The app respects Etsy's limits automatically
- If hitting limits, reduce update frequencies
- Check daily usage in logs

### Logs

Check logs for detailed error information:

```bash
# Application logs
tail -f logs/app.log

# Docker logs
docker-compose logs -f app

# PostgreSQL logs
docker-compose logs -f postgres
```

## 📊 Advanced Features

### Custom Alerts

Create custom alerts by extending the alert system:

```python
from src.models.analytics import generate_alert

# In your collector or analyzer
if condition_met:
    generate_alert(
        db=db,
        shop_id=shop.id,
        alert_type='custom_alert',
        severity='warning',
        title='Custom Alert Title',
        message='Detailed message here'
    )
```

### Export Data

Export your data for external analysis:

```bash
# Export to CSV (example)
python scripts/export_data.py --format csv --output exports/

# Backup database
pg_dump etsy_monitor > backup.sql
```

## 🚢 Deployment

### Production Checklist

- [ ] Set `DEBUG=False` in `.env`
- [ ] Use strong passwords for database and Redis
- [ ] Configure proper SECRET_KEY
- [ ] Set up SSL/TLS certificates
- [ ] Configure firewall rules
- [ ] Set up monitoring (e.g., Sentry)
- [ ] Configure backups
- [ ] Use environment variables instead of .env file

### Docker Production

```bash
# Build production image
docker build -t etsy-monitor:prod .

# Run with production settings
docker run -d \
  --name etsy-monitor \
  --env-file .env.prod \
  -p 80:8000 \
  --restart unless-stopped \
  etsy-monitor:prod
```

### Systemd Service

Create `/etc/systemd/system/etsy-monitor.service`:

```ini
[Unit]
Description=Etsy Shop Monitor
After=network.target

[Service]
Type=exec
User=appuser
WorkingDirectory=/opt/etsy-shop-monitor
ExecStart=/opt/etsy-shop-monitor/venv/bin/python main.py
Restart=always

[Install]
WantedBy=multi-user.target
```

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Built with FastAPI, SQLAlchemy, and Redis
- Uses the Etsy API v3
- Inspired by the needs of Etsy shop owners

## 📞 Support

- Create an issue for bug reports
- Discussions for feature requests
- Email: your-email@example.com

---

Made with ❤️ for Etsy sellers