#!/usr/bin/env python3
"""
Unit tests for ResponseFormatter class.

Tests all formatting scenarios including success, error, and failure cases.
"""

import unittest
from bot import ResponseFormatter


class TestResponseFormatter(unittest.TestCase):
    """Test cases for ResponseFormatter class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.formatter = ResponseFormatter()
        self.test_url = "https://example.com"
    
    def test_format_success_200(self):
        """Test formatting for 200 OK response."""
        result = self.formatter.format_success(self.test_url, 200, 0.5)
        
        self.assertIn("✅ Website is available!", result)
        self.assertIn(self.test_url, result)
        self.assertIn("200 OK", result)
        self.assertIn("0.50s", result)
    
    def test_format_success_201(self):
        """Test formatting for 201 Created response."""
        result = self.formatter.format_success(self.test_url, 201, 1.23)
        
        self.assertIn("✅ Website is available!", result)
        self.assertIn(self.test_url, result)
        self.assertIn("201 OK", result)
        self.assertIn("1.23s", result)
    
    def test_format_success_fast_response(self):
        """Test formatting for very fast response."""
        result = self.formatter.format_success(self.test_url, 200, 0.01)
        
        self.assertIn("0.01s", result)
    
    def test_format_success_slow_response(self):
        """Test formatting for slow response."""
        result = self.formatter.format_success(self.test_url, 200, 5.67)
        
        self.assertIn("5.67s", result)
    
    def test_format_error_400_bad_request(self):
        """Test formatting for 400 Bad Request."""
        result = self.formatter.format_error(self.test_url, 400, 0.3)
        
        self.assertIn("❌ Website has issues!", result)
        self.assertIn(self.test_url, result)
        self.assertIn("400 (Bad Request)", result)
        self.assertIn("Client Error", result)
        self.assertIn("0.30s", result)
    
    def test_format_error_401_unauthorized(self):
        """Test formatting for 401 Unauthorized."""
        result = self.formatter.format_error(self.test_url, 401, 0.2)
        
        self.assertIn("❌ Website has issues!", result)
        self.assertIn("401 (Unauthorized)", result)
        self.assertIn("Client Error", result)
    
    def test_format_error_403_forbidden(self):
        """Test formatting for 403 Forbidden."""
        result = self.formatter.format_error(self.test_url, 403, 0.4)
        
        self.assertIn("403 (Forbidden)", result)
        self.assertIn("Client Error", result)
    
    def test_format_error_404_not_found(self):
        """Test formatting for 404 Not Found."""
        result = self.formatter.format_error(self.test_url, 404, 0.1)
        
        self.assertIn("404 (Not Found)", result)
        self.assertIn("Client Error", result)
    
    def test_format_error_408_timeout(self):
        """Test formatting for 408 Request Timeout."""
        result = self.formatter.format_error(self.test_url, 408, 2.0)
        
        self.assertIn("408 (Request Timeout)", result)
        self.assertIn("Client Error", result)
    
    def test_format_error_429_too_many_requests(self):
        """Test formatting for 429 Too Many Requests."""
        result = self.formatter.format_error(self.test_url, 429, 0.5)
        
        self.assertIn("429 (Too Many Requests)", result)
        self.assertIn("Client Error", result)
    
    def test_format_error_generic_4xx(self):
        """Test formatting for generic 4xx error."""
        result = self.formatter.format_error(self.test_url, 418, 0.3)
        
        self.assertIn("418 (Error 418)", result)
        self.assertIn("Client Error", result)
    
    def test_format_error_500_internal_server_error(self):
        """Test formatting for 500 Internal Server Error."""
        result = self.formatter.format_error(self.test_url, 500, 1.0)
        
        self.assertIn("❌ Website has issues!", result)
        self.assertIn("500 (Internal Server Error)", result)
        self.assertIn("Server Error", result)
        self.assertIn("1.00s", result)
    
    def test_format_error_502_bad_gateway(self):
        """Test formatting for 502 Bad Gateway."""
        result = self.formatter.format_error(self.test_url, 502, 0.8)
        
        self.assertIn("502 (Bad Gateway)", result)
        self.assertIn("Server Error", result)
    
    def test_format_error_503_service_unavailable(self):
        """Test formatting for 503 Service Unavailable."""
        result = self.formatter.format_error(self.test_url, 503, 0.6)
        
        self.assertIn("503 (Service Unavailable)", result)
        self.assertIn("Server Error", result)
    
    def test_format_error_504_gateway_timeout(self):
        """Test formatting for 504 Gateway Timeout."""
        result = self.formatter.format_error(self.test_url, 504, 10.0)
        
        self.assertIn("504 (Gateway Timeout)", result)
        self.assertIn("Server Error", result)
    
    def test_format_error_generic_5xx(self):
        """Test formatting for generic 5xx error."""
        result = self.formatter.format_error(self.test_url, 599, 2.5)
        
        self.assertIn("599 (Error 599)", result)
        self.assertIn("Server Error", result)
    
    def test_format_error_unusual_status_code(self):
        """Test formatting for unusual status code."""
        result = self.formatter.format_error(self.test_url, 999, 1.0)
        
        self.assertIn("999 (Status 999)", result)
        self.assertIn("Error", result)
    
    def test_format_failure_timeout(self):
        """Test formatting for timeout error."""
        result = self.formatter.format_failure(self.test_url, "Request timed out", 10.0)
        
        self.assertIn("🔴 Website check failed!", result)
        self.assertIn(self.test_url, result)
        self.assertIn("⏰ Request timed out", result)
        self.assertIn("took too long to respond", result)
        self.assertIn("10.00s", result)
    
    def test_format_failure_connection_refused(self):
        """Test formatting for connection refused error."""
        result = self.formatter.format_failure(self.test_url, "Connection refused", 0.1)
        
        self.assertIn("🚫 Connection refused", result)
        self.assertIn("not accepting connections", result)
    
    def test_format_failure_domain_not_found(self):
        """Test formatting for domain not found error."""
        result = self.formatter.format_failure(self.test_url, "Domain not found", 0.2)
        
        self.assertIn("🔍 Domain not found", result)
        self.assertIn("could not be resolved", result)
    
    def test_format_failure_dns_error(self):
        """Test formatting for DNS resolution error."""
        result = self.formatter.format_failure(self.test_url, "name or service not known", 0.3)
        
        self.assertIn("🔍 Domain not found", result)
        self.assertIn("could not be resolved", result)
    
    def test_format_failure_ssl_certificate_error(self):
        """Test formatting for SSL certificate error."""
        result = self.formatter.format_failure(self.test_url, "SSL certificate verification failed", 1.0)
        
        self.assertIn("🔒 SSL certificate error", result)
        self.assertIn("security certificate", result)
    
    def test_format_failure_ssl_verify_failed(self):
        """Test formatting for certificate verify failed error."""
        result = self.formatter.format_failure(self.test_url, "certificate verify failed", 0.5)
        
        self.assertIn("🔒 SSL certificate error", result)
        self.assertIn("security certificate", result)
    
    def test_format_failure_network_unreachable(self):
        """Test formatting for network unreachable error."""
        result = self.formatter.format_failure(self.test_url, "Network unreachable", 0.1)
        
        self.assertIn("🌐 Network unreachable", result)
        self.assertIn("Cannot reach the website's network", result)
    
    def test_format_failure_unable_to_connect(self):
        """Test formatting for unable to connect error."""
        result = self.formatter.format_failure(self.test_url, "Unable to connect", 0.2)
        
        self.assertIn("🔌 Unable to connect", result)
        self.assertIn("Cannot establish a connection", result)
    
    def test_format_failure_connection_error(self):
        """Test formatting for generic connection error."""
        result = self.formatter.format_failure(self.test_url, "Connection error occurred", 0.3)
        
        self.assertIn("🔌 Unable to connect", result)
        self.assertIn("Cannot establish a connection", result)
    
    def test_format_failure_too_many_redirects(self):
        """Test formatting for too many redirects error."""
        result = self.formatter.format_failure(self.test_url, "Too many redirects", 2.0)
        
        self.assertIn("🔄 Too many redirects", result)
        self.assertIn("redirect loop", result)
    
    def test_format_failure_generic_error(self):
        """Test formatting for generic/unknown error."""
        result = self.formatter.format_failure(self.test_url, "Some unexpected error", 1.5)
        
        self.assertIn("⚠️ Network error", result)
        self.assertIn("unexpected network error", result)
        self.assertIn("1.50s", result)
    
    def test_format_failure_empty_error_message(self):
        """Test formatting with empty error message."""
        result = self.formatter.format_failure(self.test_url, "", 0.1)
        
        self.assertIn("⚠️ Network error", result)
        self.assertIn("unexpected network error", result)
    
    def test_format_methods_contain_required_elements(self):
        """Test that all format methods contain required elements."""
        # Test success format
        success_result = self.formatter.format_success(self.test_url, 200, 1.0)
        self.assertIn("🌐 URL:", success_result)
        self.assertIn("📊 Status:", success_result)
        self.assertIn("⏱️ Response time:", success_result)
        
        # Test error format
        error_result = self.formatter.format_error(self.test_url, 404, 1.0)
        self.assertIn("🌐 URL:", error_result)
        self.assertIn("📊 Status:", error_result)
        self.assertIn("🏷️ Category:", error_result)
        self.assertIn("⏱️ Response time:", error_result)
        
        # Test failure format
        failure_result = self.formatter.format_failure(self.test_url, "timeout", 1.0)
        self.assertIn("🌐 URL:", failure_result)
        self.assertIn("❗ Error:", failure_result)
        self.assertIn("📝 Details:", failure_result)
        self.assertIn("⏱️ Time to failure:", failure_result)
    
    def test_format_methods_handle_special_characters_in_url(self):
        """Test formatting with URLs containing special characters."""
        special_url = "https://example.com/path?param=value&other=test"
        
        success_result = self.formatter.format_success(special_url, 200, 1.0)
        self.assertIn(special_url, success_result)
        
        error_result = self.formatter.format_error(special_url, 404, 1.0)
        self.assertIn(special_url, error_result)
        
        failure_result = self.formatter.format_failure(special_url, "timeout", 1.0)
        self.assertIn(special_url, failure_result)
    
    def test_format_methods_handle_zero_response_time(self):
        """Test formatting with zero response time."""
        success_result = self.formatter.format_success(self.test_url, 200, 0.0)
        self.assertIn("0.00s", success_result)
        
        error_result = self.formatter.format_error(self.test_url, 500, 0.0)
        self.assertIn("0.00s", error_result)
        
        failure_result = self.formatter.format_failure(self.test_url, "error", 0.0)
        self.assertIn("0.00s", failure_result)


if __name__ == '__main__':
    unittest.main()