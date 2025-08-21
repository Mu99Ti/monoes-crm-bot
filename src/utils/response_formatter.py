"""
Response formatting utilities for the Monoes CRM Telegram Bot.
"""


class ResponseFormatter:
    """Formats check results into user-friendly messages."""
    
    def format_success(self, url: str, status_code: int, response_time: float) -> str:
        """
        Format a successful website check result.
        
        Args:
            url: The website URL that was checked
            status_code: HTTP status code (should be 2xx for success)
            response_time: Response time in seconds
            
        Returns:
            str: Formatted success message
        """
        return (
            f"✅ Website is available!\n\n"
            f"🌐 URL: {url}\n"
            f"📊 Status: {status_code} OK\n"
            f"⏱️ Response time: {response_time:.2f}s"
        )
    
    def format_error(self, url: str, status_code: int, response_time: float) -> str:
        """
        Format an error response (4xx/5xx status codes).
        
        Args:
            url: The website URL that was checked
            status_code: HTTP status code (4xx or 5xx)
            response_time: Response time in seconds
            
        Returns:
            str: Formatted error message
        """
        # Determine error category and description
        if 400 <= status_code < 500:
            error_category = "Client Error"
            if status_code == 400:
                error_desc = "Bad Request"
            elif status_code == 401:
                error_desc = "Unauthorized"
            elif status_code == 403:
                error_desc = "Forbidden"
            elif status_code == 404:
                error_desc = "Not Found"
            elif status_code == 408:
                error_desc = "Request Timeout"
            elif status_code == 429:
                error_desc = "Too Many Requests"
            else:
                error_desc = f"Error {status_code}"
        elif 500 <= status_code < 600:
            error_category = "Server Error"
            if status_code == 500:
                error_desc = "Internal Server Error"
            elif status_code == 502:
                error_desc = "Bad Gateway"
            elif status_code == 503:
                error_desc = "Service Unavailable"
            elif status_code == 504:
                error_desc = "Gateway Timeout"
            else:
                error_desc = f"Error {status_code}"
        else:
            error_category = "Error"
            error_desc = f"Status {status_code}"
        
        return (
            f"❌ Website has issues!\n\n"
            f"🌐 URL: {url}\n"
            f"📊 Status: {status_code} ({error_desc})\n"
            f"🏷️ Category: {error_category}\n"
            f"⏱️ Response time: {response_time:.2f}s"
        )
    
    def format_failure(self, url: str, error_message: str, response_time: float) -> str:
        """
        Format a network/timeout failure message.
        
        Args:
            url: The website URL that was checked
            error_message: Error message from the exception
            response_time: Response time in seconds (time until failure)
            
        Returns:
            str: Formatted failure message
        """
        # Categorize common error types for user-friendly messages
        error_lower = error_message.lower()
        
        if "timeout" in error_lower or "timed out" in error_lower:
            user_friendly_error = "⏰ Request timed out"
            description = "The website took too long to respond"
        elif "connection refused" in error_lower:
            user_friendly_error = "🚫 Connection refused"
            description = "The server is not accepting connections"
        elif "domain not found" in error_lower or "name or service not known" in error_lower:
            user_friendly_error = "🔍 Domain not found"
            description = "The website domain could not be resolved"
        elif "ssl certificate" in error_lower or "certificate verify failed" in error_lower:
            user_friendly_error = "🔒 SSL certificate error"
            description = "There's an issue with the website's security certificate"
        elif "ssl handshake" in error_lower:
            user_friendly_error = "🔒 SSL handshake failed"
            description = "Failed to establish secure connection"
        elif "network unreachable" in error_lower:
            user_friendly_error = "🌐 Network unreachable"
            description = "Cannot reach the website's network"
        elif "unable to connect" in error_lower or "connection error" in error_lower or "clientconnectorerror" in error_lower:
            user_friendly_error = "🔌 Unable to connect"
            description = "Cannot establish a connection to the website"
        elif "too many redirects" in error_lower:
            user_friendly_error = "🔄 Too many redirects"
            description = "The website has a redirect loop"
        else:
            user_friendly_error = "⚠️ Network error"
            description = "An unexpected network error occurred"
        
        return (
            f"🔴 Website check failed!\n\n"
            f"🌐 URL: {url}\n"
            f"❗ Error: {user_friendly_error}\n"
            f"📝 Details: {description}\n"
            f"⏱️ Time to failure: {response_time:.2f}s"
        )