#!/usr/bin/env python3
"""
Local Development Test Script
Tests that the NiData application can run locally without Docker
"""

import sys
import os
from pathlib import Path

# Add app directory to path
app_dir = Path(__file__).parent.parent / 'app'
sys.path.insert(0, str(app_dir))

print("="*80)
print("NiData Local Development Test")
print("="*80)
print()

# Test 1: Python version
print("✓ Testing Python version...")
print(f"  Python {sys.version}")
assert sys.version_info >= (3, 8), "Python 3.8+ required"

# Test 2: Import core dependencies
print("\n✓ Testing core dependencies...")
dependencies = {
    'yaml': 'PyYAML',
    'pandas': 'pandas',
    'streamlit': 'streamlit',
    'dotenv': 'python-dotenv'
}

for module, package in dependencies.items():
    try:
        __import__(module)
        print(f"  ✓ {package}")
    except ImportError:
        print(f"  ✗ {package} - NOT INSTALLED")
        print(f"    Install with: pip install {package}")

# Test 3: Import application modules
print("\n✓ Testing application modules...")
modules_to_test = [
    'schema_setup',
    'csv_bulk_loader',
    'agent_orchestration',
    'tableau_integration',
    'streamlit_app'
]

for module in modules_to_test:
    try:
        __import__(module)
        print(f"  ✓ {module}.py")
    except Exception as e:
        print(f"  ⚠ {module}.py - {str(e)[:50]}")

# Test 4: Configuration files
print("\n✓ Testing configuration files...")
config_dir = Path(__file__).parent.parent / 'config'
config_files = ['config.yaml', 'config.dev.yaml', 'config.prod.yaml', '.env']

for config_file in config_files:
    config_path = config_dir / config_file
    if config_path.exists():
        print(f"  ✓ {config_file}")
    else:
        print(f"  ✗ {config_file} - NOT FOUND")

# Test 5: Environment variables
print("\n✓ Testing environment setup...")
env_file = config_dir / '.env'
if env_file.exists():
    print(f"  ✓ .env file found")
    from dotenv import load_dotenv
    load_dotenv(env_file)

    # Check key environment variables
    env_vars = ['PLATFORM_TYPE', 'ENVIRONMENT', 'POSTGRES_PASSWORD']
    for var in env_vars:
        value = os.getenv(var)
        if value:
            # Mask password
            display_value = '***' if 'PASSWORD' in var else value
            print(f"  ✓ {var} = {display_value}")
        else:
            print(f"  ⚠ {var} not set")
else:
    print(f"  ⚠ .env file not found - using defaults")

# Test 6: Check database connection (if available)
print("\n✓ Testing database connection...")
db_url = os.getenv('DATABASE_URL', 'postgresql://nidata:nidata_dev_password_2024@localhost:5432/nidata')
print(f"  Database URL: {db_url.split('@')[0]}@***")

try:
    import psycopg2
    # Just test if psycopg2 is available
    print(f"  ✓ psycopg2 available")
except ImportError:
    print(f"  ⚠ psycopg2 not installed (needed for PostgreSQL)")
    print(f"    Install with: pip install psycopg2-binary")

# Summary
print()
print("="*80)
print("Local Development Setup Summary")
print("="*80)
print()
print("To run Streamlit locally:")
print("  cd docker")
print("  streamlit run app/streamlit_app.py")
print()
print("To run schema setup:")
print("  cd docker")
print("  python app/schema_setup.py --environment dev")
print()
print("To run tests:")
print("  cd docker/tests")
print("  ./run_all_tests.sh")
print()
print("Note: You need a PostgreSQL database running.")
print("  Option 1: docker-compose up -d postgres")
print("  Option 2: Local PostgreSQL installation")
print()
print("="*80)
