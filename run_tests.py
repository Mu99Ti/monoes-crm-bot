#!/usr/bin/env python3
"""
Test runner for the Monoes CRM Telegram Bot.

This script runs all tests for the modular bot architecture including:
- Unit tests for individual components
- Integration tests for the plugin system
- Error handling and monitoring tests
"""

import sys
import os
import subprocess
import argparse
from pathlib import Path


def run_command(cmd, description):
    """Run a command and handle errors."""
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Command: {' '.join(cmd)}")
    print('='*60)
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"ERROR: {description} failed!")
        print(f"Exit code: {e.returncode}")
        print(f"STDOUT: {e.stdout}")
        print(f"STDERR: {e.stderr}")
        return False


def main():
    """Main test runner function."""
    parser = argparse.ArgumentParser(description="Run tests for Monoes CRM Bot")
    parser.add_argument("--unit", action="store_true", help="Run only unit tests")
    parser.add_argument("--integration", action="store_true", help="Run only integration tests")
    parser.add_argument("--coverage", action="store_true", help="Run with coverage report")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--fast", action="store_true", help="Skip slow tests")
    parser.add_argument("--file", help="Run specific test file")
    
    args = parser.parse_args()
    
    # Add src to Python path
    src_path = Path(__file__).parent / "src"
    if str(src_path) not in sys.path:
        sys.path.insert(0, str(src_path))
    
    # Base pytest command
    pytest_cmd = ["python", "-m", "pytest"]
    
    if args.verbose:
        pytest_cmd.append("-v")
    
    if args.coverage:
        pytest_cmd.extend(["--cov=src", "--cov-report=html", "--cov-report=term"])
    
    if args.fast:
        pytest_cmd.extend(["-m", "not slow"])
    
    # Determine which tests to run
    test_files = []
    
    if args.file:
        test_files.append(args.file)
    elif args.unit:
        test_files.extend([
            "test_base_module.py",
            "test_plugin_manager.py", 
            "test_error_handling.py",
            "test_health_monitor_module.py"
        ])
    elif args.integration:
        test_files.extend([
            "test_modular_integration.py",
            "test_integration.py"
        ])
    else:
        # Run all tests
        test_files.extend([
            "test_base_module.py",
            "test_plugin_manager.py",
            "test_error_handling.py", 
            "test_health_monitor_module.py",
            "test_modular_integration.py",
            # Legacy tests (updated for modular structure)
            "test_bot_config.py",
            "test_website_checker.py",
            "test_response_formatter.py",
            "test_telegram_bot_handlers.py",
            "test_error_scenarios.py",
            "test_integration.py"
        ])
    
    # Filter existing test files
    existing_files = []
    for test_file in test_files:
        if os.path.exists(test_file):
            existing_files.append(test_file)
        else:
            print(f"Warning: Test file {test_file} not found, skipping...")
    
    if not existing_files:
        print("No test files found to run!")
        return 1
    
    pytest_cmd.extend(existing_files)
    
    print("Monoes CRM Telegram Bot - Test Runner")
    print("="*50)
    print(f"Running tests: {', '.join(existing_files)}")
    print(f"Coverage: {'Yes' if args.coverage else 'No'}")
    print(f"Verbose: {'Yes' if args.verbose else 'No'}")
    
    # Run the tests
    success = run_command(pytest_cmd, "Running tests")
    
    if success:
        print("\n" + "="*60)
        print("✅ All tests passed!")
        
        if args.coverage:
            print("\n📊 Coverage report generated in htmlcov/index.html")
            
        print("\n🔧 Test Categories Covered:")
        print("  • Plugin Architecture Tests")
        print("  • Error Handling Tests") 
        print("  • Health Monitor Module Tests")
        print("  • Integration Tests")
        print("  • Legacy Component Tests")
        
        return 0
    else:
        print("\n" + "="*60)
        print("❌ Some tests failed!")
        return 1


if __name__ == "__main__":
    sys.exit(main())