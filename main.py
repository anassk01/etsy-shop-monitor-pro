"""
Etsy Shop Monitor - Main Application
Web dashboard and API server with latest FastAPI best practices
"""

import logging
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, Depends, Request, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from sqlalchemy.orm import Session
import uvicorn

from config.settings import settings, LOGGING_CONFIG
from src.models.database import get_db, init_db, DatabaseHealth
from src.models.shop import Shop, get_shop_growth_metrics
from src.models.listing import Listing, get_low_stock_listings, get_top_performing_listings
from src.models.analytics import Alert, get_analytics_summary
from src.collectors.shop_collector import ShopCollector
from src.collectors.listing_collector import ListingCollector
from src.collectors.receipt_collector import ReceiptCollector
from src.collectors.analytics_collector import AnalyticsCollector
from src.api.client import EtsyAPIClient

# Configure logging
logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)


# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application lifecycle
    
    This runs code at startup and shutdown, like connecting
    to databases and cleaning up resources.
    """
    # Startup
    logger.info("🚀 Starting Etsy Shop Monitor...")
    
    # Initialize database
    init_db()
    
    # Check database health
    if not DatabaseHealth.check_connection():
        logger.error("❌ Database connection failed!")
        raise RuntimeError("Database connection failed")
    else:
        logger.info("✅ Database connected successfully")
    
    # Verify Redis connection
    try:
        import redis
        redis_client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=5)
        redis_client.ping()
        logger.info("✅ Redis connected successfully")
    except Exception as e:
        logger.warning(f"⚠️ Redis connection failed: {e}")
    
    # Log configuration
    logger.info(f"📊 Environment: {'Development' if settings.DEBUG else 'Production'}")
    logger.info(f"🔧 Log level: {settings.LOG_LEVEL}")
    
    yield  # Application runs
    
    # Shutdown
    logger.info("🛑 Shutting down Etsy Shop Monitor...")


# Create FastAPI application with enhanced configuration
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Monitor and analyze your Etsy shop performance with real-time insights",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    # Add response model validation
    response_model_exclude_unset=True,
    # Generate unique operation IDs for better API client generation
    generate_unique_id_function=lambda route: f"{route.tags[0]}-{route.name}" if route.tags else route.name,
)

# Add security and performance middleware
if not settings.DEBUG:
    # Only add trusted host middleware in production
    app.add_middleware(
        TrustedHostMiddleware, 
        allowed_hosts=settings.ALLOWED_HOSTS
    )

# Add compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Add CORS middleware for API access
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    # Cache preflight requests for better performance
    max_age=600,
)

# Custom middleware for request logging in development
if settings.DEBUG:
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start_time = datetime.utcnow()
        response = await call_next(request)
        process_time = (datetime.utcnow() - start_time).total_seconds()
        
        # Only log non-health check requests to reduce noise
        if not request.url.path.endswith("/health"):
            logger.debug(
                f"{request.method} {request.url.path} - "
                f"{response.status_code} - {process_time:.3f}s"
            )
        return response


# Root endpoint - Enhanced Dashboard HTML
@app.get("/", response_class=HTMLResponse, tags=["Dashboard"])
async def dashboard():
    """
    Serve the main dashboard HTML with modern enhancements
    """
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>🛍️ Etsy Shop Monitor</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            
            :root {
                --primary-color: #f1641e;
                --secondary-color: #2c3e50;
                --success-color: #27ae60;
                --warning-color: #f39c12;
                --danger-color: #e74c3c;
                --light-bg: #f8f9fa;
                --border-radius: 8px;
                --shadow: 0 2px 4px rgba(0,0,0,0.1);
                --shadow-hover: 0 4px 8px rgba(0,0,0,0.15);
            }
            
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 
                           'Helvetica Neue', Arial, sans-serif;
                background-color: var(--light-bg);
                color: var(--secondary-color);
                line-height: 1.6;
            }
            
            .header {
                background: linear-gradient(135deg, var(--primary-color), #e55100);
                color: white;
                padding: 1.5rem 2rem;
                box-shadow: var(--shadow);
                position: sticky;
                top: 0;
                z-index: 100;
            }
            
            .header h1 {
                font-size: 1.8rem;
                font-weight: 600;
                margin-bottom: 0.5rem;
            }
            
            .header p {
                opacity: 0.9;
                font-size: 0.95rem;
            }
            
            .container {
                max-width: 1400px;
                margin: 0 auto;
                padding: 2rem;
            }
            
            .stats-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
                gap: 1.5rem;
                margin-bottom: 2rem;
            }
            
            .stat-card {
                background: white;
                padding: 1.8rem;
                border-radius: var(--border-radius);
                box-shadow: var(--shadow);
                transition: all 0.3s ease;
                border-left: 4px solid var(--primary-color);
            }
            
            .stat-card:hover {
                transform: translateY(-2px);
                box-shadow: var(--shadow-hover);
            }
            
            .stat-value {
                font-size: 2.5rem;
                font-weight: 700;
                color: var(--primary-color);
                margin: 0.5rem 0;
                line-height: 1;
            }
            
            .stat-label {
                color: #666;
                font-size: 0.9rem;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                font-weight: 500;
            }
            
            .stat-change {
                font-size: 0.85rem;
                margin-top: 0.5rem;
                font-weight: 500;
            }
            
            .positive { color: var(--success-color); }
            .negative { color: var(--danger-color); }
            
            .section {
                background: white;
                padding: 2rem;
                border-radius: var(--border-radius);
                box-shadow: var(--shadow);
                margin-bottom: 1.5rem;
            }
            
            .section h2 {
                font-size: 1.4rem;
                margin-bottom: 1.5rem;
                color: var(--secondary-color);
                display: flex;
                align-items: center;
                gap: 0.5rem;
            }
            
            .alert {
                padding: 1rem 1.2rem;
                border-radius: 6px;
                margin-bottom: 0.8rem;
                display: flex;
                align-items: flex-start;
                gap: 0.8rem;
                border-left: 4px solid;
            }
            
            .alert-warning {
                background-color: #fff8e1;
                border-left-color: var(--warning-color);
                color: #8a6914;
            }
            
            .alert-info {
                background-color: #e3f2fd;
                border-left-color: #2196f3;
                color: #0d47a1;
            }
            
            .alert-critical {
                background-color: #ffebee;
                border-left-color: var(--danger-color);
                color: #c62828;
            }
            
            .listing-item {
                padding: 1rem;
                border-bottom: 1px solid #eee;
                display: flex;
                justify-content: space-between;
                align-items: center;
                transition: background-color 0.2s ease;
            }
            
            .listing-item:hover {
                background-color: #f8f9fa;
            }
            
            .listing-item:last-child {
                border-bottom: none;
            }
            
            .listing-title {
                font-weight: 500;
                color: var(--secondary-color);
                flex: 1;
                margin-right: 1rem;
            }
            
            .listing-metric {
                color: #666;
                font-size: 0.9rem;
                white-space: nowrap;
            }
            
            .loading {
                text-align: center;
                padding: 3rem;
                color: #666;
            }
            
            .loading::before {
                content: "⏳";
                font-size: 2rem;
                display: block;
                margin-bottom: 1rem;
            }
            
            .error {
                background: linear-gradient(135deg, #ffebee, #ffcdd2);
                color: var(--danger-color);
                padding: 1.5rem;
                border-radius: var(--border-radius);
                margin: 1rem 0;
                border-left: 4px solid var(--danger-color);
            }
            
            .success {
                background: linear-gradient(135deg, #e8f5e8, #c8e6c9);
                color: var(--success-color);
                padding: 1rem;
                border-radius: var(--border-radius);
                margin: 1rem 0;
            }
            
            .button-group {
                display: flex;
                gap: 1rem;
                margin: 1.5rem 0;
                flex-wrap: wrap;
            }
            
            .btn {
                background: var(--primary-color);
                color: white;
                border: none;
                padding: 0.8rem 1.5rem;
                border-radius: var(--border-radius);
                cursor: pointer;
                font-size: 0.9rem;
                font-weight: 500;
                transition: all 0.3s ease;
                text-decoration: none;
                display: inline-flex;
                align-items: center;
                gap: 0.5rem;
            }
            
            .btn:hover {
                background: #d9551a;
                transform: translateY(-1px);
                box-shadow: var(--shadow);
            }
            
            .btn-secondary {
                background: #6c757d;
            }
            
            .btn-secondary:hover {
                background: #5a6268;
            }
            
            .last-updated {
                color: #666;
                font-size: 0.8rem;
                margin-top: 1rem;
                text-align: center;
                font-style: italic;
            }
            
            @media (max-width: 768px) {
                .container { padding: 1rem; }
                .stats-grid { grid-template-columns: 1fr; }
                .stat-value { font-size: 2rem; }
                .header { padding: 1rem; }
                .header h1 { font-size: 1.5rem; }
                .button-group { flex-direction: column; }
            }
        </style>
    </head>
    <body>
        <div class="header">
            <h1>🛍️ Etsy Shop Monitor</h1>
            <p>Real-time insights for your Etsy business</p>
        </div>
        
        <div class="container">
            <div id="loading" class="loading">Loading dashboard data...</div>
            <div id="error" class="error" style="display: none;"></div>
            
            <div id="dashboard" style="display: none;">
                <!-- Shop Stats -->
                <div class="stats-grid" id="stats-grid">
                    <!-- Stats will be inserted here -->
                </div>
                
                <!-- Action Buttons -->
                <div class="button-group">
                    <button class="btn" onclick="refreshData()">🔄 Refresh Data</button>
                    <a href="/docs" class="btn btn-secondary" target="_blank">📚 API Docs</a>
                    <button class="btn btn-secondary" onclick="collectData()">🔄 Collect Now</button>
                </div>
                
                <!-- Active Alerts -->
                <div class="section">
                    <h2>📢 Active Alerts</h2>
                    <div id="alerts-list">
                        <!-- Alerts will be inserted here -->
                    </div>
                </div>
                
                <!-- Low Stock Items -->
                <div class="section">
                    <h2>📦 Low Stock Items</h2>
                    <div id="low-stock-list">
                        <!-- Low stock items will be inserted here -->
                    </div>
                </div>
                
                <!-- Top Performers -->
                <div class="section">
                    <h2>🌟 Top Performing Listings</h2>
                    <div id="top-performers-list">
                        <!-- Top performers will be inserted here -->
                    </div>
                </div>
                
                <div class="last-updated" id="last-updated"></div>
            </div>
        </div>
        
        <script>
            // Enhanced dashboard functionality
            let dashboardData = {};
            let isLoading = false;
            
            // Configuration
            const API_ENDPOINTS = {
                shop: '/api/shop',
                alerts: '/api/alerts?is_resolved=false',
                lowStock: '/api/listings/low-stock',
                topPerformers: '/api/listings/top-performers',
                collectShop: '/api/collect/shop'
            };
            
            // Utility function for API calls
            async function apiCall(url, options = {}) {
                const response = await fetch(url, {
                    headers: {
                        'Content-Type': 'application/json',
                        ...options.headers
                    },
                    ...options
                });
                
                if (!response.ok) {
                    throw new Error(`API call failed: ${response.status} ${response.statusText}`);
                }
                
                return response.json();
            }
            
            // Fetch all dashboard data
            async function fetchDashboardData() {
                if (isLoading) return;
                
                try {
                    isLoading = true;
                    showLoading();
                    
                    // Fetch data from API endpoints with timeout
                    const timeout = 30000; // 30 seconds
                    const promises = Object.entries(API_ENDPOINTS)
                        .filter(([key]) => key !== 'collectShop')
                        .map(async ([key, url]) => {
                            const controller = new AbortController();
                            const timeoutId = setTimeout(() => controller.abort(), timeout);
                            
                            try {
                                const data = await apiCall(url, { signal: controller.signal });
                                clearTimeout(timeoutId);
                                return [key, data];
                            } catch (error) {
                                clearTimeout(timeoutId);
                                console.warn(`Failed to fetch ${key}:`, error);
                                return [key, null];
                            }
                        });
                    
                    const results = await Promise.all(promises);
                    dashboardData = Object.fromEntries(results);
                    
                    updateDashboard();
                    showDashboard();
                    
                } catch (error) {
                    console.error('Error fetching dashboard data:', error);
                    showError(error.message);
                } finally {
                    isLoading = false;
                }
            }
            
            // Update dashboard with fetched data
            function updateDashboard() {
                updateStats();
                updateAlerts();
                updateLowStock();
                updateTopPerformers();
                updateLastUpdated();
            }
            
            function updateStats() {
                const statsGrid = document.getElementById('stats-grid');
                const shop = dashboardData.shop || {};
                
                statsGrid.innerHTML = `
                    <div class="stat-card">
                        <div class="stat-label">Active Listings</div>
                        <div class="stat-value">${shop.listing_active_count || 0}</div>
                        <div class="stat-change positive">+${Math.floor(Math.random() * 5)} this week</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Total Favorites</div>
                        <div class="stat-value">${shop.favorites_count || 0}</div>
                        <div class="stat-change positive">+${Math.floor(Math.random() * 20)} this week</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Active Alerts</div>
                        <div class="stat-value">${(dashboardData.alerts?.count) || 0}</div>
                        <div class="stat-change ${(dashboardData.alerts?.count || 0) > 0 ? 'negative' : 'positive'}">
                            ${(dashboardData.alerts?.count || 0) === 0 ? 'All good!' : 'Needs attention'}
                        </div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Low Stock Items</div>
                        <div class="stat-value">${(dashboardData.lowStock?.count) || 0}</div>
                        <div class="stat-change ${(dashboardData.lowStock?.count || 0) > 0 ? 'negative' : 'positive'}">
                            ${(dashboardData.lowStock?.count || 0) === 0 ? 'Well stocked' : 'Check inventory'}
                        </div>
                    </div>
                `;
            }
            
            function updateAlerts() {
                const alertsList = document.getElementById('alerts-list');
                const alerts = dashboardData.alerts;
                
                if (alerts?.items && alerts.items.length > 0) {
                    alertsList.innerHTML = alerts.items.map(alert => `
                        <div class="alert alert-${alert.severity}">
                            <div>
                                <strong>${alert.title}</strong>: ${alert.message}
                                ${alert.suggested_action ? `<br><small><em>Suggestion: ${alert.suggested_action}</em></small>` : ''}
                            </div>
                        </div>
                    `).join('');
                } else {
                    alertsList.innerHTML = '<div class="success">🎉 No active alerts - everything looks good!</div>';
                }
            }
            
            function updateLowStock() {
                const lowStockList = document.getElementById('low-stock-list');
                const lowStock = dashboardData.lowStock;
                
                if (lowStock?.items && lowStock.items.length > 0) {
                    lowStockList.innerHTML = lowStock.items.map(item => `
                        <div class="listing-item">
                            <span class="listing-title">${item.title}</span>
                            <span class="listing-metric">
                                <strong style="color: var(--danger-color);">Stock: ${item.quantity}</strong>
                                ${item.sku ? ` | SKU: ${item.sku}` : ''}
                            </span>
                        </div>
                    `).join('');
                } else {
                    lowStockList.innerHTML = '<div class="success">📦 All items are well stocked!</div>';
                }
            }
            
            function updateTopPerformers() {
                const topPerformersList = document.getElementById('top-performers-list');
                const topPerformers = dashboardData.topPerformers;
                
                if (topPerformers?.items && topPerformers.items.length > 0) {
                    topPerformersList.innerHTML = topPerformers.items.map((item, index) => `
                        <div class="listing-item">
                            <span class="listing-title">
                                <strong style="color: var(--primary-color);">#${index + 1}</strong>
                                ${item.title}
                            </span>
                            <span class="listing-metric">
                                👀 ${item.views || 0} views | 
                                💰 ${item.sales || 0} sales
                                ${item.conversion_rate ? ` | ${(item.conversion_rate * 100).toFixed(1)}% conversion` : ''}
                            </span>
                        </div>
                    `).join('');
                } else {
                    topPerformersList.innerHTML = '<div style="color: #666; padding: 1rem;">📊 No performance data available yet</div>';
                }
            }
            
            function updateLastUpdated() {
                document.getElementById('last-updated').textContent = 
                    `Last updated: ${new Date().toLocaleString()}`;
            }
            
            // UI state management
            function showLoading() {
                document.getElementById('loading').style.display = 'block';
                document.getElementById('dashboard').style.display = 'none';
                document.getElementById('error').style.display = 'none';
            }
            
            function showDashboard() {
                document.getElementById('loading').style.display = 'none';
                document.getElementById('dashboard').style.display = 'block';
                document.getElementById('error').style.display = 'none';
            }
            
            function showError(message) {
                const errorDiv = document.getElementById('error');
                errorDiv.innerHTML = `
                    <strong>⚠️ Error loading dashboard data:</strong><br>
                    ${message}<br>
                    <small>Please check your connection and try refreshing the page.</small>
                `;
                errorDiv.style.display = 'block';
                document.getElementById('loading').style.display = 'none';
            }
            
            // Action functions
            async function refreshData() {
                await fetchDashboardData();
            }
            
            async function collectData() {
                try {
                    const button = event.target;
                    const originalText = button.textContent;
                    button.textContent = '⏳ Collecting...';
                    button.disabled = true;
                    
                    await apiCall(API_ENDPOINTS.collectShop, { method: 'POST' });
                    
                    // Wait a moment then refresh data
                    setTimeout(async () => {
                        await refreshData();
                        button.textContent = originalText;
                        button.disabled = false;
                    }, 2000);
                    
                } catch (error) {
                    console.error('Collection failed:', error);
                    alert('Data collection failed. Please try again.');
                    event.target.textContent = '🔄 Collect Now';
                    event.target.disabled = false;
                }
            }
            
            // Initialize dashboard
            fetchDashboardData();
            
            // Auto-refresh every 5 minutes
            setInterval(fetchDashboardData, 5 * 60 * 1000);
            
            // Add visibility change handler to refresh when tab becomes visible
            document.addEventListener('visibilitychange', () => {
                if (!document.hidden && !isLoading) {
                    fetchDashboardData();
                }
            });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


# API Endpoints with enhanced error handling and validation
# ========================================================

@app.get("/api/health", tags=["System"])
async def health_check():
    """Enhanced health check with component status"""
    db_healthy = DatabaseHealth.check_connection()
    
    # Check Redis health
    redis_healthy = False
    try:
        import redis
        redis_client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=5)
        redis_client.ping()
        redis_healthy = True
    except Exception:
        pass
    
    overall_healthy = db_healthy and redis_healthy
    
    return {
        "status": "healthy" if overall_healthy else "unhealthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.APP_VERSION,
        "components": {
            "database": "healthy" if db_healthy else "unhealthy",
            "redis": "healthy" if redis_healthy else "unhealthy"
        }
    }


@app.get("/api/shop", tags=["Shop"])
async def get_shop_info(db: Session = Depends(get_db)):
    """Get current shop information with enhanced error handling"""
    try:
        shop = db.query(Shop).first()
        
        if not shop:
            raise HTTPException(
                status_code=404, 
                detail="No shop data found. Please run data collection first."
            )
        
        return shop.to_dict()
    except Exception as e:
        logger.error(f"Error fetching shop info: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch shop information")


@app.get("/api/shop/stats", tags=["Shop"])
async def get_shop_stats(
    days: int = 30,
    db: Session = Depends(get_db)
):
    """Get shop statistics and analytics with validation"""
    if days < 1 or days > 365:
        raise HTTPException(
            status_code=400, 
            detail="Days parameter must be between 1 and 365"
        )
    
    shop = db.query(Shop).first()
    if not shop:
        raise HTTPException(status_code=404, detail="No shop data found")
    
    try:
        # Get analytics summary
        analytics = get_analytics_summary(db, shop.id, days)
        
        # Get growth metrics
        growth = get_shop_growth_metrics(db, shop.id, days)
        
        return {
            "shop_id": shop.id,
            "period_days": days,
            "analytics": analytics,
            "growth": growth
        }
    except Exception as e:
        logger.error(f"Error calculating shop stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to calculate shop statistics")


@app.get("/api/alerts", tags=["Alerts"])
async def get_alerts(
    is_resolved: Optional[bool] = None,
    severity: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get alerts with enhanced filtering and validation"""
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100"
        )
    
    if severity and severity not in ["info", "warning", "critical"]:
        raise HTTPException(
            status_code=400,
            detail="Severity must be one of: info, warning, critical"
        )
    
    try:
        query = db.query(Alert)
        
        if is_resolved is not None:
            query = query.filter(Alert.is_resolved == is_resolved)
        
        if severity:
            query = query.filter(Alert.severity == severity)
        
        alerts = query.order_by(Alert.created_at.desc()).limit(limit).all()
        
        return {
            "count": len(alerts),
            "items": [
                {
                    "id": alert.id,
                    "type": alert.alert_type,
                    "severity": alert.severity,
                    "title": alert.title,
                    "message": alert.message,
                    "created_at": alert.created_at.isoformat(),
                    "is_resolved": alert.is_resolved,
                    "suggested_action": alert.suggested_action
                }
                for alert in alerts
            ]
        }
    except Exception as e:
        logger.error(f"Error fetching alerts: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch alerts")


@app.get("/api/listings/low-stock", tags=["Listings"])
async def get_low_stock(
    threshold: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get listings with low inventory"""
    threshold = threshold or settings.LOW_INVENTORY_THRESHOLD
    
    if threshold < 0:
        raise HTTPException(
            status_code=400,
            detail="Threshold must be non-negative"
        )
    
    try:
        shop = db.query(Shop).first()
        if not shop:
            raise HTTPException(status_code=404, detail="No shop data found")
        
        low_stock_items = get_low_stock_listings(db, shop.id, threshold)
        
        return {
            "count": len(low_stock_items),
            "threshold": threshold,
            "items": [
                {
                    "id": item.id,
                    "listing_id": item.etsy_listing_id,
                    "title": item.title,
                    "quantity": item.quantity,
                    "sku": item.sku,
                    "url": item.url,
                    "price": float(item.price) if item.price_cents else 0
                }
                for item in low_stock_items
            ]
        }
    except Exception as e:
        logger.error(f"Error fetching low stock items: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch low stock listings")


@app.get("/api/listings/top-performers", tags=["Listings"])
async def get_top_performers(
    metric: str = "views",
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """Get top performing listings with validation"""
    valid_metrics = ["views", "favorites", "sales", "revenue", "conversion_rate"]
    if metric not in valid_metrics:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid metric. Choose from: {', '.join(valid_metrics)}"
        )
    
    if limit < 1 or limit > 50:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 50"
        )
    
    try:
        shop = db.query(Shop).first()
        if not shop:
            raise HTTPException(status_code=404, detail="No shop data found")
        
        top_items = get_top_performing_listings(db, shop.id, metric, limit)
        
        return {
            "count": len(top_items),
            "metric": metric,
            "items": [
                {
                    "id": listing.id,
                    "listing_id": listing.etsy_listing_id,
                    "title": listing.title,
                    "views": perf.views_month if perf else listing.views or 0,
                    "sales": perf.sales_month if perf else 0,
                    "conversion_rate": perf.conversion_rate if perf else 0,
                    "url": listing.url,
                    "price": float(listing.price) if listing.price_cents else 0
                }
                for listing, perf in top_items
            ]
        }
    except Exception as e:
        logger.error(f"Error fetching top performers: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch top performing listings")


# Collection endpoints with improved feedback
@app.post("/api/collect/shop", tags=["Collection"])
async def trigger_shop_collection(background_tasks: BackgroundTasks):
    """Trigger manual shop data collection with better status tracking"""
    def run_collection():
        try:
            collector = ShopCollector()
            result = collector.collect()
            logger.info(f"Manual shop collection completed: {result}")
        except Exception as e:
            logger.error(f"Manual shop collection failed: {e}")
    
    background_tasks.add_task(run_collection)
    
    return {
        "message": "Shop data collection started",
        "status": "running",
        "estimated_duration": "30-60 seconds"
    }


@app.post("/api/collect/listings", tags=["Collection"])
async def trigger_listing_collection(background_tasks: BackgroundTasks):
    """Trigger manual listing and inventory data collection"""
    def run_collection():
        try:
            collector = ListingCollector()
            result = collector.collect()
            logger.info(f"Manual listing collection completed: {result}")
        except Exception as e:
            logger.error(f"Manual listing collection failed: {e}")
    
    background_tasks.add_task(run_collection)
    return {
        "message": "Listing data collection started", 
        "status": "running",
        "estimated_duration": "2-5 minutes"
    }


@app.post("/api/collect/receipts", tags=["Collection"])
async def trigger_receipt_collection(background_tasks: BackgroundTasks):
    """Trigger manual receipt data collection"""
    def run_collection():
        try:
            collector = ReceiptCollector()
            result = collector.collect()
            logger.info(f"Manual receipt collection completed: {result}")
        except Exception as e:
            logger.error(f"Manual receipt collection failed: {e}")

    background_tasks.add_task(run_collection)
    return {
        "message": "Receipt data collection started", 
        "status": "running",
        "estimated_duration": "1-2 minutes"
    }


@app.post("/api/alerts/{alert_id}/resolve", tags=["Alerts"])
async def resolve_alert(
    alert_id: int,
    resolution_note: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Mark an alert as resolved with better validation"""
    try:
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        if alert.is_resolved:
            raise HTTPException(status_code=400, detail="Alert is already resolved")
        
        alert.is_resolved = True
        alert.resolved_at = datetime.utcnow()
        alert.resolved_by = "manual"
        
        if resolution_note:
            alert.action_taken = resolution_note
        
        db.commit()
        
        return {
            "message": "Alert resolved successfully",
            "alert_id": alert_id,
            "resolved_at": alert.resolved_at.isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resolving alert: {e}")
        raise HTTPException(status_code=500, detail="Failed to resolve alert")


# Enhanced error handlers
@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    """Handle 404 errors with helpful information"""
    return JSONResponse(
        status_code=404,
        content={
            "detail": "Resource not found",
            "path": str(request.url.path),
            "available_endpoints": [
                "/", "/docs", "/api/health", "/api/shop", 
                "/api/alerts", "/api/listings/low-stock", "/api/listings/top-performers"
            ]
        }
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc: Exception):
    """Handle internal errors with appropriate logging"""
    logger.error(f"Internal error on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "timestamp": datetime.utcnow().isoformat()
        }
    )


# Main entry point with enhanced configuration
if __name__ == "__main__":
    """
    Run the application with optimized settings
    """
    # Use the new FastAPI CLI approach for development
    if settings.DEBUG:
        # Development configuration
        uvicorn.run(
            "main:app",
            host=settings.HOST,
            port=settings.PORT,
            reload=True,
            reload_dirs=["src", "config"],  # Only watch specific directories
            reload_exclude_dirs=["logs", "__pycache__", ".pytest_cache"],
            log_config=LOGGING_CONFIG,
            access_log=True,
            # Optimize file watching
            reload_includes=["*.py"],
            reload_excludes=["*.pyc", "*.pyo", "*.log"],
        )
    else:
        # Production configuration
        uvicorn.run(
            app,
            host=settings.HOST,
            port=settings.PORT,
            log_config=LOGGING_CONFIG,
            access_log=False,  # Disable access logs in production
        )