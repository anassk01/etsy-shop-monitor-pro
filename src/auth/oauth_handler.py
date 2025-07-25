"""
OAuth 2.0 Authentication Handler for Etsy API v3
Implements the Authorization Code flow with PKCE (Proof Key for Code Exchange)
"""

import base64
import hashlib
import secrets
import json
import time
from typing import Optional, Dict, Tuple
from urllib.parse import urlencode, parse_qs, urlparse
import logging

import httpx
from cryptography.fernet import Fernet

from config.settings import settings

logger = logging.getLogger(__name__)


class OAuthHandler:
    """
    Manages OAuth 2.0 authentication flow with Etsy API
    
    The OAuth flow works in several steps:
    1. Generate a code verifier and challenge (PKCE)
    2. Build authorization URL for user consent
    3. Exchange authorization code for access token
    4. Refresh tokens when they expire
    """
    
    def __init__(self):
        self.client_id = settings.ETSY_API_KEY
        self.client_secret = settings.ETSY_API_SECRET
        self.redirect_uri = settings.ETSY_REDIRECT_URI
        self.base_url = "https://www.etsy.com"
        self.token_url = f"{settings.ETSY_API_BASE_URL}/oauth/token"
        
        # Initialize encryption for secure token storage
        self.cipher_suite = Fernet(self._get_or_create_encryption_key())
        
        # HTTP client with timeout and retry logic
        self.http_client = httpx.Client(
            timeout=30.0,
            headers={"x-api-key": self.client_id}
        )
    
    def _get_or_create_encryption_key(self) -> bytes:
        """
        Generate or retrieve encryption key for token storage
        This ensures tokens are encrypted at rest
        """
        key_file = Path("config/.encryption_key")
        
        if key_file.exists():
            with open(key_file, "rb") as f:
                return f.read()
        else:
            # Generate new key and save it securely
            key = Fernet.generate_key()
            key_file.parent.mkdir(exist_ok=True)
            with open(key_file, "wb") as f:
                f.write(key)
            # Set restrictive permissions (owner read/write only)
            key_file.chmod(0o600)
            return key
    
    def _base64_url_encode(self, data: bytes) -> str:
        """
        Base64 URL encoding without padding
        Required for PKCE challenge generation
        """
        # Standard base64 encoding
        encoded = base64.urlsafe_b64encode(data).decode('utf-8')
        # Remove padding characters
        return encoded.rstrip('=')
    
    def generate_pkce_pair(self) -> Tuple[str, str]:
        """
        Generate PKCE (Proof Key for Code Exchange) verifier and challenge
        
        PKCE adds an extra layer of security to the OAuth flow by:
        1. Creating a random verifier (like a password)
        2. Hashing it to create a challenge
        3. Sending only the challenge in the initial request
        4. Proving ownership by sending the verifier when exchanging the code
        
        Returns:
            Tuple of (code_verifier, code_challenge)
        """
        # Generate cryptographically secure random verifier (43-128 characters)
        code_verifier = self._base64_url_encode(secrets.token_bytes(32))
        
        # Create SHA256 hash of verifier for the challenge
        challenge_bytes = hashlib.sha256(code_verifier.encode('utf-8')).digest()
        code_challenge = self._base64_url_encode(challenge_bytes)
        
        logger.debug(f"Generated PKCE pair - Verifier length: {len(code_verifier)}")
        
        return code_verifier, code_challenge
    
    def generate_state(self) -> str:
        """
        Generate secure state parameter to prevent CSRF attacks
        
        The state parameter is like a unique ticket that we check later
        to ensure the response came from our request
        """
        return secrets.token_urlsafe(32)
    
    def build_authorization_url(self, state: str, code_challenge: str) -> str:
        """
        Build the URL where users grant permission to your app
        
        This URL takes users to Etsy's consent page where they can:
        - See what permissions your app is requesting
        - Approve or deny access
        - Get redirected back to your app with an authorization code
        """
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(settings.get_oauth_scopes()),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",  # SHA256 hashing method
        }
        
        auth_url = f"{self.base_url}/oauth/connect?{urlencode(params)}"
        logger.info(f"Generated authorization URL for scopes: {params['scope']}")
        
        return auth_url
    
    def exchange_code_for_token(self, 
                               authorization_code: str, 
                               code_verifier: str) -> Dict[str, any]:
        """
        Exchange the authorization code for access and refresh tokens
        
        After user approval, Etsy redirects back with a code.
        We exchange this code (plus our PKCE verifier) for tokens that
        actually let us make API calls.
        
        Returns:
            Dict containing access_token, refresh_token, expires_in, etc.
        """
        data = {
            "grant_type": "authorization_code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "code": authorization_code,
            "code_verifier": code_verifier,
        }
        
        try:
            # Make POST request with form-encoded data
            response = self.http_client.post(
                self.token_url,
                data=data,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "x-api-key": self.client_id,
                }
            )
            response.raise_for_status()
            
            token_data = response.json()
            
            # Add timestamp for token expiry calculation
            token_data["obtained_at"] = int(time.time())
            
            logger.info("Successfully obtained access token")
            logger.debug(f"Token expires in {token_data.get('expires_in')} seconds")
            
            return token_data
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Token exchange failed: {e.response.status_code}")
            logger.error(f"Response: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error during token exchange: {str(e)}")
            raise
    
    def refresh_access_token(self, refresh_token: str) -> Dict[str, any]:
        """
        Refresh an expired access token using the refresh token
        
        Access tokens expire (usually after 1 hour), but refresh tokens
        last longer. This method gets a new access token without requiring
        user interaction.
        """
        data = {
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "refresh_token": refresh_token,
        }
        
        try:
            response = self.http_client.post(
                self.token_url,
                data=data,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "x-api-key": self.client_id,
                }
            )
            response.raise_for_status()
            
            token_data = response.json()
            token_data["obtained_at"] = int(time.time())
            
            logger.info("Successfully refreshed access token")
            
            return token_data
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                # Refresh token might be expired or revoked
                logger.error("Refresh token is invalid or expired")
                raise TokenExpiredError("Refresh token expired - re-authentication required")
            else:
                logger.error(f"Token refresh failed: {e.response.status_code}")
                raise
    
    def encrypt_token_data(self, token_data: Dict[str, any]) -> str:
        """
        Encrypt token data for secure storage
        
        Never store tokens in plain text! This method encrypts the token
        data so even if someone accesses your database, they can't use the tokens.
        """
        json_data = json.dumps(token_data)
        encrypted = self.cipher_suite.encrypt(json_data.encode())
        return encrypted.decode()
    
    def decrypt_token_data(self, encrypted_data: str) -> Dict[str, any]:
        """
        Decrypt stored token data
        """
        decrypted = self.cipher_suite.decrypt(encrypted_data.encode())
        return json.loads(decrypted.decode())
    
    def is_token_expired(self, token_data: Dict[str, any]) -> bool:
        """
        Check if access token has expired or is about to expire
        
        We check a bit early (using TOKEN_REFRESH_BUFFER) to ensure
        we refresh before the token actually expires, avoiding failed requests.
        """
        if "obtained_at" not in token_data or "expires_in" not in token_data:
            return True
        
        current_time = int(time.time())
        token_age = current_time - token_data["obtained_at"]
        
        # Consider expired if within buffer time of expiry
        return token_age >= (token_data["expires_in"] - settings.TOKEN_REFRESH_BUFFER)
    
    def validate_callback(self, callback_url: str, expected_state: str) -> str:
        """
        Validate OAuth callback and extract authorization code
        
        When Etsy redirects back to your app, this method:
        1. Verifies the state parameter matches (prevents CSRF)
        2. Checks for errors from Etsy
        3. Extracts the authorization code
        
        Returns:
            Authorization code for token exchange
        """
        parsed_url = urlparse(callback_url)
        params = parse_qs(parsed_url.query)
        
        # Check for OAuth errors
        if "error" in params:
            error = params["error"][0]
            error_description = params.get("error_description", ["Unknown error"])[0]
            raise OAuthError(f"OAuth error: {error} - {error_description}")
        
        # Validate state parameter
        if "state" not in params or params["state"][0] != expected_state:
            raise OAuthError("Invalid state parameter - possible CSRF attack")
        
        # Extract authorization code
        if "code" not in params:
            raise OAuthError("No authorization code in callback")
        
        return params["code"][0]
    
    def __del__(self):
        """Cleanup HTTP client on deletion"""
        if hasattr(self, 'http_client'):
            self.http_client.close()


class OAuthError(Exception):
    """Custom exception for OAuth-related errors"""
    pass


class TokenExpiredError(OAuthError):
    """Raised when tokens cannot be refreshed and re-authentication is needed"""
    pass


# Helper class for managing OAuth sessions
class OAuthSession:
    """
    Manages the complete OAuth session lifecycle
    
    This class coordinates the OAuth flow and provides a simple interface
    for the rest of the application to authenticate with Etsy.
    """
    
    def __init__(self):
        self.handler = OAuthHandler()
        self.state = None
        self.code_verifier = None
        
    def start_auth_flow(self) -> str:
        """
        Start the OAuth authentication flow
        
        Returns:
            Authorization URL to redirect the user to
        """
        # Generate PKCE pair and state
        self.code_verifier, code_challenge = self.handler.generate_pkce_pair()
        self.state = self.handler.generate_state()
        
        # Store state with timestamp for cleanup
        self._store_auth_session()
        
        # Build and return authorization URL
        return self.handler.build_authorization_url(self.state, code_challenge)
    
    def complete_auth_flow(self, callback_url: str) -> Dict[str, any]:
        """
        Complete the OAuth flow after user authorization
        
        Args:
            callback_url: The full URL Etsy redirected to
            
        Returns:
            Token data including access_token and refresh_token
        """
        # Validate callback and extract code
        auth_code = self.handler.validate_callback(callback_url, self.state)
        
        # Exchange code for tokens
        token_data = self.handler.exchange_code_for_token(auth_code, self.code_verifier)
        
        # Clean up auth session data
        self._cleanup_auth_session()
        
        return token_data
    
    def _store_auth_session(self):
        """Store auth session data temporarily (implement based on your storage)"""
        # This would typically store in Redis or similar with TTL
        pass
    
    def _cleanup_auth_session(self):
        """Clean up stored auth session data"""
        # Remove stored state and verifier
        pass