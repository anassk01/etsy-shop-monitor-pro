"""
Initial Authentication Script
Guides users through the OAuth 2.0 authentication process
"""

import sys
import os
import time
import webbrowser
import json
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import logging

# Add parent directory to path so we can import our modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.auth.oauth_handler import OAuthSession, OAuthError
from src.auth.token_manager import TokenManager
from src.api.client import EtsyAPIClient
from config.settings import settings

logger = logging.getLogger(__name__)

# Global variables for the OAuth callback server
auth_code = None
auth_error = None
server_ready = threading.Event()


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """
    Simple HTTP server to handle OAuth callback
    
    When Etsy redirects back to your app after authorization,
    this server captures the authorization code.
    """
    
    def do_GET(self):
        """Handle GET request from Etsy OAuth callback"""
        global auth_code, auth_error
        
        # Parse the callback URL
        parsed_url = urlparse(self.path)
        params = parse_qs(parsed_url.query)
        
        # Check for authorization code or error
        if 'code' in params:
            auth_code = params['code'][0]
            self.send_success_response()
        elif 'error' in params:
            auth_error = params.get('error_description', ['Unknown error'])[0]
            self.send_error_response()
        else:
            self.send_error_response("Invalid callback")
        
        # Shutdown the server after handling the request
        threading.Thread(target=self.server.shutdown).start()
    
    def send_success_response(self):
        """Send success page to browser"""
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        
        html = """
        <html>
        <head>
            <title>Etsy Authorization Successful</title>
            <style>
                body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
                .success { color: #4CAF50; font-size: 48px; }
                .message { margin-top: 20px; font-size: 18px; }
            </style>
        </head>
        <body>
            <div class="success">✓</div>
            <h1>Authorization Successful!</h1>
            <p class="message">You can now close this window and return to the terminal.</p>
        </body>
        </html>
        """
        self.wfile.write(html.encode())
    
    def send_error_response(self, error_msg="Authorization failed"):
        """Send error page to browser"""
        self.send_response(200)  # Still send 200 to show the page
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        
        html = f"""
        <html>
        <head>
            <title>Etsy Authorization Failed</title>
            <style>
                body {{ font-family: Arial, sans-serif; text-align: center; padding: 50px; }}
                .error {{ color: #f44336; font-size: 48px; }}
                .message {{ margin-top: 20px; font-size: 18px; color: #666; }}
            </style>
        </head>
        <body>
            <div class="error">✗</div>
            <h1>Authorization Failed</h1>
            <p class="message">{error_msg}</p>
            <p class="message">Please return to the terminal and try again.</p>
        </body>
        </html>
        """
        self.wfile.write(html.encode())
    
    def log_message(self, format, *args):
        """Override to suppress server logs"""
        pass


def run_callback_server(port: int = 8000):
    """
    Run a temporary web server to handle OAuth callback
    
    This server listens for Etsy's redirect after user authorization.
    """
    global server_ready
    
    server = HTTPServer(('localhost', port), OAuthCallbackHandler)
    server_ready.set()  # Signal that server is ready
    
    print(f"\n🌐 Callback server listening on http://localhost:{port}")
    print("   Waiting for Etsy to redirect back after authorization...")
    
    server.serve_forever()
    server.server_close()


def print_banner():
    """Print a nice welcome banner"""
    print("\n" + "="*60)
    print("🛍️  Etsy Shop Monitor - Initial Authentication Setup")
    print("="*60)
    print("\nThis wizard will help you connect your Etsy shop to the")
    print("monitoring application. You'll need:")
    print("  ✓ Your Etsy API key (you have: " + settings.ETSY_API_KEY[:8] + "...)")
    print("  ✓ A web browser to authorize the connection")
    print("  ✓ About 2 minutes of your time")
    print("\n" + "="*60 + "\n")


def check_existing_tokens() -> bool:
    """
    Check if we already have valid tokens
    
    Returns:
        True if valid tokens exist, False otherwise
    """
    try:
        token_manager = TokenManager()
        token_info = token_manager.get_token_info()
        
        if token_info and not token_info['is_expired']:
            print("✓ Found existing valid authentication tokens!")
            print(f"  Shop ID: {token_info['shop_id']}")
            print(f"  Last updated: {token_info['last_updated']}")
            print(f"  Expires in: {token_info['expires_in_seconds']} seconds")
            
            response = input("\nDo you want to re-authenticate anyway? (y/N): ")
            return response.lower() != 'y'
        
    except Exception:
        pass
    
    return False


def main():
    """
    Main authentication flow
    
    This orchestrates the entire OAuth process:
    1. Start local callback server
    2. Generate authorization URL
    3. Open browser for user consent
    4. Capture authorization code
    5. Exchange for access tokens
    6. Test the connection
    """
    global auth_code, auth_error
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print_banner()
    
    # Check for existing tokens
    if check_existing_tokens():
        print("\n✓ Using existing authentication. Setup complete!")
        return 0
    
    # Check required settings
    if not settings.ETSY_API_KEY or not settings.ETSY_API_SECRET:
        print("❌ Error: Missing required settings!")
        print("   Please ensure ETSY_API_KEY and ETSY_API_SECRET are set in your .env file")
        return 1
    
    try:
        # Step 1: Start OAuth session
        print("Step 1: Initializing OAuth session...")
        oauth_session = OAuthSession()
        
        # Step 2: Start callback server
        print("Step 2: Starting callback server...")
        # Extract port from redirect URI
        parsed_uri = urlparse(settings.ETSY_REDIRECT_URI)
        port = parsed_uri.port or 8000
        
        # Start server in background thread
        server_thread = threading.Thread(target=run_callback_server, args=(port,))
        server_thread.daemon = True
        server_thread.start()
        
        # Wait for server to be ready
        server_ready.wait(timeout=5)
        
        # Step 3: Generate authorization URL
        print("Step 3: Generating authorization URL...")
        auth_url = oauth_session.start_auth_flow()
        
        print(f"\n📋 Authorization URL:")
        print(f"   {auth_url}")
        
        # Step 4: Open browser
        print("\nStep 4: Opening your browser for authorization...")
        print("   If the browser doesn't open automatically, please visit the URL above.")
        
        time.sleep(2)  # Give user time to read
        webbrowser.open(auth_url)
        
        # Step 5: Wait for callback
        print("\nStep 5: Waiting for authorization...")
        print("   Please approve the connection in your browser.")
        print("   Required permissions:")
        for scope in settings.get_oauth_scopes():
            print(f"     - {scope}")
        
        # Wait for the callback (max 5 minutes)
        timeout = 300  # 5 minutes
        start_time = time.time()
        
        while auth_code is None and auth_error is None:
            if time.time() - start_time > timeout:
                print("\n❌ Timeout: No response received within 5 minutes")
                return 1
            time.sleep(0.5)
        
        # Check if we got an error
        if auth_error:
            print(f"\n❌ Authorization failed: {auth_error}")
            return 1
        
        # Step 6: Exchange code for tokens
        print("\n✓ Authorization code received!")
        print("Step 6: Exchanging authorization code for access tokens...")
        
        # Build the full callback URL
        callback_url = f"{settings.ETSY_REDIRECT_URI}?code={auth_code}&state={oauth_session.state}"
        
        # Complete the OAuth flow
        token_data = oauth_session.complete_auth_flow(callback_url)
        
        print("✓ Successfully obtained access tokens!")
        
        # Step 7: Store tokens
        print("Step 7: Storing tokens securely...")
        token_manager = TokenManager()
        token_manager.store_tokens(token_data)
        
        # Step 8: Test the connection
        print("Step 8: Testing API connection...")
        
        api_client = EtsyAPIClient()
        
        # Get shop information
        shop_data = api_client.get_shop(api_client._get_current_shop_id())
        
        print("\n" + "="*60)
        print("🎉 SUCCESS! Your Etsy shop is now connected!")
        print("="*60)
        print(f"\nShop Details:")
        print(f"  Name: {shop_data.get('shop_name', 'Unknown')}")
        print(f"  Shop ID: {shop_data.get('shop_id', 'Unknown')}")
        print(f"  Active Listings: {shop_data.get('listing_active_count', 0)}")
        print(f"  Currency: {shop_data.get('currency_code', 'Unknown')}")
        
        # Save shop ID for future use
        with open('.shop_id', 'w') as f:
            f.write(str(shop_data.get('shop_id', '')))
        
        print("\n✓ Shop ID saved to .shop_id file")
        print("\nYou can now run the data collectors to start monitoring your shop!")
        print("\nNext steps:")
        print("  1. Run 'python scripts/setup_database.py' to initialize the database")
        print("  2. Run 'python scripts/run_collector.py' to collect initial data")
        print("  3. Start the web dashboard to view your data")
        
        return 0
        
    except KeyboardInterrupt:
        print("\n\n❌ Authentication cancelled by user")
        return 1
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        logger.exception("Authentication failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())