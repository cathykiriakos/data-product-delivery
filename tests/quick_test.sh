#!/bin/bash
# NiData Quick Test Script
# Run this to quickly verify your setup

echo "🚀 NiData Quick Test Script"
echo "================================"
echo ""

# Check if we're in the right directory
if [ ! -f "config.yaml" ]; then
    echo "❌ Error: config.yaml not found"
    echo "   Please run this script from the NiData repository root"
    exit 1
fi

echo "✅ In correct directory"
echo ""

# Check Python
echo "📋 Checking Python..."
if command -v python &> /dev/null; then
    PYTHON_VERSION=$(python --version)
    echo "✅ $PYTHON_VERSION"
else
    echo "❌ Python not found"
    exit 1
fi
echo ""

# Check virtual environment
echo "📦 Checking virtual environment..."
if [ -d "venv" ]; then
    echo "✅ Virtual environment exists"
    if [[ "$VIRTUAL_ENV" != "" ]]; then
        echo "✅ Virtual environment is activated"
    else
        echo "⚠️  Virtual environment exists but not activated"
        echo "   Run: source venv/bin/activate (Linux/Mac)"
        echo "   Or: venv\\Scripts\\activate (Windows)"
    fi
else
    echo "⚠️  No virtual environment found"
    echo "   Create one with: python -m venv venv"
fi
echo ""

# Check dependencies
echo "📚 Checking dependencies..."
python -c "import yaml" 2>/dev/null && echo "  ✅ pyyaml" || echo "  ❌ pyyaml (pip install pyyaml)"
python -c "import pandas" 2>/dev/null && echo "  ✅ pandas" || echo "  ❌ pandas (pip install pandas)"
python -c "import streamlit" 2>/dev/null && echo "  ✅ streamlit" || echo "  ⚠️  streamlit (optional)"
echo ""

# Check file structure
echo "📁 Checking file structure..."
for file in schema_setup.py csv_bulk_loader.py agent_orchestration.py streamlit_app.py; do
    if [ -f "$file" ]; then
        echo "  ✅ $file"
    else
        echo "  ❌ $file missing"
    fi
done
echo ""

# Check configuration
echo "⚙️  Checking configuration..."
python -c "
import yaml
try:
    with open('config.yaml') as f:
        config = yaml.safe_load(f)
    app_name = config.get('application', {}).get('name', 'NOT FOUND')
    catalog = config.get('database', {}).get('catalog', 'NOT FOUND')
    print(f'  ✅ Application: {app_name}')
    print(f'  ✅ Catalog: {catalog}')
    if app_name != 'NiData':
        print(f'  ⚠️  Expected application name: NiData')
    if catalog != 'nidata':
        print(f'  ⚠️  Expected catalog: nidata')
except Exception as e:
    print(f'  ❌ Config error: {e}')
"
echo ""

# Check Python syntax
echo "🐍 Checking Python syntax..."
SYNTAX_OK=true
for file in *.py; do
    if [ -f "$file" ]; then
        python -m py_compile "$file" 2>/dev/null
        if [ $? -eq 0 ]; then
            echo "  ✅ $file"
        else
            echo "  ❌ $file has syntax errors"
            SYNTAX_OK=false
        fi
    fi
done
echo ""

# Try importing modules
echo "📦 Checking imports..."
python -c "
import sys
import os
sys.path.insert(0, '.')

modules_ok = True

try:
    from schema_setup import SchemaSetup
    print('  ✅ schema_setup.py')
except Exception as e:
    print(f'  ❌ schema_setup.py: {e}')
    modules_ok = False

try:
    from csv_bulk_loader import CSVBulkLoader
    print('  ✅ csv_bulk_loader.py')
except Exception as e:
    print(f'  ❌ csv_bulk_loader.py: {e}')
    modules_ok = False

try:
    from agent_orchestration import BaseAgent
    print('  ✅ agent_orchestration.py')
except Exception as e:
    print(f'  ❌ agent_orchestration.py: {e}')
    modules_ok = False

try:
    import streamlit
    from streamlit_app import NiDataApp
    print('  ✅ streamlit_app.py')
except Exception as e:
    if 'streamlit' in str(e):
        print('  ⚠️  streamlit_app.py (streamlit not installed)')
    else:
        print(f'  ❌ streamlit_app.py: {e}')
        modules_ok = False

exit(0 if modules_ok else 1)
"

if [ $? -eq 0 ]; then
    IMPORTS_OK=true
else
    IMPORTS_OK=false
fi
echo ""

# Final summary
echo "================================"
echo "📊 Test Summary"
echo "================================"

if [ "$SYNTAX_OK" = true ] && [ "$IMPORTS_OK" = true ]; then
    echo "✨ All quick tests passed!"
    echo ""
    echo "Next steps:"
    echo "  1. Run comprehensive tests: python tests/run_all_tests.py"
    echo "  2. Start Streamlit app: streamlit run streamlit_app.py"
    echo "  3. See TESTING_GUIDE_VSCODE.md for more tests"
    exit 0
else
    echo "⚠️  Some tests failed"
    echo ""
    echo "Troubleshooting:"
    echo "  1. Install dependencies: pip install -r requirements.txt"
    echo "  2. Check for syntax errors in Python files"
    echo "  3. Run: python tests/run_all_tests.py for detailed info"
    exit 1
fi
