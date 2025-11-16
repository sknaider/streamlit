# Copyright (c) Streamlit Inc. (2018-2022) Snowflake Inc. (2022-2025)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Security middleware for enterprise-grade HTTP security headers and rate limiting."""

from __future__ import annotations

import time
from collections import defaultdict
from typing import TYPE_CHECKING, Final

from streamlit import config
from streamlit.logger import get_logger

if TYPE_CHECKING:
    import tornado.web

_LOGGER: Final = get_logger(__name__)


# Rate limiting configuration
class RateLimiter:
    """Simple in-memory rate limiter for request throttling."""

    def __init__(
        self,
        requests_per_minute: int = 60,
        requests_per_hour: int = 1000,
    ) -> None:
        """Initialize the rate limiter.

        Parameters
        ----------
        requests_per_minute : int
            Maximum requests per minute per IP
        requests_per_hour : int
            Maximum requests per hour per IP
        """
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour
        self._minute_requests: dict[str, list[float]] = defaultdict(list)
        self._hour_requests: dict[str, list[float]] = defaultdict(list)
        self._cleanup_interval = 3600  # Clean up old entries every hour
        self._last_cleanup = time.time()

    def is_rate_limited(self, client_ip: str) -> tuple[bool, str]:
        """Check if a client IP is rate limited.

        Parameters
        ----------
        client_ip : str
            The client IP address

        Returns
        -------
        tuple[bool, str]
            (is_limited, reason) - True if limited, and reason for limiting
        """
        now = time.time()

        # Periodic cleanup
        if now - self._last_cleanup > self._cleanup_interval:
            self._cleanup_old_requests(now)

        # Clean requests older than 1 minute
        minute_ago = now - 60
        self._minute_requests[client_ip] = [
            t for t in self._minute_requests[client_ip] if t > minute_ago
        ]

        # Clean requests older than 1 hour
        hour_ago = now - 3600
        self._hour_requests[client_ip] = [
            t for t in self._hour_requests[client_ip] if t > hour_ago
        ]

        # Check limits
        if len(self._minute_requests[client_ip]) >= self.requests_per_minute:
            return True, f"Rate limit exceeded: {self.requests_per_minute} requests per minute"

        if len(self._hour_requests[client_ip]) >= self.requests_per_hour:
            return True, f"Rate limit exceeded: {self.requests_per_hour} requests per hour"

        # Record this request
        self._minute_requests[client_ip].append(now)
        self._hour_requests[client_ip].append(now)

        return False, ""

    def _cleanup_old_requests(self, now: float) -> None:
        """Remove old entries to prevent memory leaks."""
        hour_ago = now - 3600

        # Remove IPs with no recent requests
        for ip in list(self._minute_requests.keys()):
            if not self._minute_requests[ip] or max(self._minute_requests[ip]) < hour_ago:
                del self._minute_requests[ip]

        for ip in list(self._hour_requests.keys()):
            if not self._hour_requests[ip] or max(self._hour_requests[ip]) < hour_ago:
                del self._hour_requests[ip]

        self._last_cleanup = now


# Global rate limiter instance
_rate_limiter: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    """Get or create the global rate limiter instance."""
    global _rate_limiter
    if _rate_limiter is None:
        # Get configuration from config
        requests_per_minute = config.get_option("server.rateLimitPerMinute")
        requests_per_hour = config.get_option("server.rateLimitPerHour")
        _rate_limiter = RateLimiter(
            requests_per_minute=requests_per_minute,
            requests_per_hour=requests_per_hour,
        )
    return _rate_limiter


def set_security_headers(handler: tornado.web.RequestHandler) -> None:
    """Set enterprise-grade security headers on the response.

    This function adds the following security headers:
    - Content-Security-Policy: Prevents XSS and injection attacks
    - X-Frame-Options: Prevents clickjacking
    - X-Content-Type-Options: Prevents MIME sniffing
    - Strict-Transport-Security: Enforces HTTPS (when SSL is enabled)
    - Referrer-Policy: Controls referrer information
    - Permissions-Policy: Controls browser features

    Parameters
    ----------
    handler : tornado.web.RequestHandler
        The request handler to add headers to
    """
    # Only add security headers if enabled in config
    if not config.get_option("server.enableSecurityHeaders"):
        return

    # Content Security Policy
    # Note: This is permissive to support Streamlit's dynamic nature
    # Customize this based on your security requirements
    csp_directives = [
        "default-src 'self'",
        "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' data: https://fonts.gstatic.com",
        "img-src 'self' data: https: http:",
        "connect-src 'self' ws: wss:",
        "frame-ancestors 'self'",
        "base-uri 'self'",
        "form-action 'self'",
    ]

    # Allow customization of CSP via config
    custom_csp = config.get_option("server.customCSP")
    if custom_csp:
        handler.set_header("Content-Security-Policy", custom_csp)
    else:
        handler.set_header("Content-Security-Policy", "; ".join(csp_directives))

    # X-Frame-Options: Prevent clickjacking
    frame_options = config.get_option("server.frameOptions")
    handler.set_header("X-Frame-Options", frame_options)

    # X-Content-Type-Options: Prevent MIME sniffing
    handler.set_header("X-Content-Type-Options", "nosniff")

    # Strict-Transport-Security (HSTS) - only if SSL is enabled
    if config.get_option("server.sslCertFile") and config.get_option("server.sslKeyFile"):
        hsts_max_age = config.get_option("server.hstsMaxAge")
        handler.set_header(
            "Strict-Transport-Security",
            f"max-age={hsts_max_age}; includeSubDomains; preload",
        )

    # Referrer-Policy: Control referrer information
    handler.set_header("Referrer-Policy", "strict-origin-when-cross-origin")

    # Permissions-Policy: Disable unnecessary browser features
    permissions_directives = [
        "geolocation=()",
        "microphone=()",
        "camera=()",
        "payment=()",
        "usb=()",
        "magnetometer=()",
        "gyroscope=()",
        "accelerometer=()",
    ]
    handler.set_header("Permissions-Policy", ", ".join(permissions_directives))


def check_rate_limit(handler: tornado.web.RequestHandler) -> bool:
    """Check if the request should be rate limited.

    Parameters
    ----------
    handler : tornado.web.RequestHandler
        The request handler

    Returns
    -------
    bool
        True if the request is allowed, False if rate limited
    """
    # Skip rate limiting if disabled
    if not config.get_option("server.enableRateLimiting"):
        return True

    # Get client IP
    client_ip = handler.request.remote_ip or "unknown"

    # Check against rate limiter
    limiter = get_rate_limiter()
    is_limited, reason = limiter.is_rate_limited(client_ip)

    if is_limited:
        _LOGGER.warning(
            f"Rate limit exceeded for IP {client_ip}: {reason}"
        )
        handler.set_status(429)  # Too Many Requests
        handler.set_header("Retry-After", "60")
        handler.write({
            "error": "Rate limit exceeded",
            "message": reason,
            "retry_after": 60,
        })
        handler.finish()
        return False

    return True
