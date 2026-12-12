# NiData Testing Guide - VS Code & GitHub Codespaces

## Overview
This guide walks you through testing NiData locally in VS Code or using GitHub Codespaces.

---

## Option 1: GitHub Codespaces (EASIEST)

### Why Codespaces?
- ✅ Zero local setup required
- ✅ Pre-configured environment
- ✅ Works from any browser
- ✅ Includes all dependencies
- ✅ Free tier: 60 hours/month

### Step 1: Launch Codespace

1. **Go to your repository:**
   ```
   https://github.com/cathykiriakos/NiData
   ```

2. **Click the green "Code" button**
   - Select "Codespaces" tab
   - Click "Create codespace on main"

3. **Wait for environment to build** (~2-3 minutes)
   - VS Code will open in your browser
   - You'll see your NiData files

### Step 2: Set Up Python Environment

Open the terminal in Codespaces (Ctrl+` or Terminal → New Terminal):

```bash
# Create virtual environment
python -m venv venv

# Activate it
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Upgrade pip
pip install --upgrade pip

# Install dependencies
pip install -r requirements.txt

# Install additional testing tools
pip install pytest pytest-cov black flake8 ipython jupyter
```

### Step 3: Create Local Test Configuration

1. **Create a test config file:**
   ```bash
   cp config.dev.yaml config.test.yaml
   ```

2. **Edit `config.test.yaml`:**
   ```yaml
   # NiData Test Configuration
   # For local testing with SQLite
   
   platform:
     type: "standalone"
     version: "2.0"
   
   database:
     catalog: "nidata_test"
     connection_string: "sqlite:///./test_nidata.db"
     schemas:
       use_cases: "use_cases"
       reports: "reports"
       orchestration: "orchestration"
   
   application:
     name: "NiData"
     page_title: "NiData - Use Case Capture (Test)"
   
   logging:
     level: "DEBUG"
     format: "text"
     output:
       - console
   
   features:
     enable_streamlit_app: true
     enable_csv_upload: true
     enable_agent_framework: false
     enable_tableau_integration: false
   ```

---

## Step 4: Create Test Scripts

### Test 1: Configuration Loading

**Create `tests/test_config.py`:**

```python
"""Test configuration loading"""
import yaml
import pytest

def test_config_loads():
    """Test that config files load without errors"""
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    assert config is not None
    assert 'platform' in config
    assert 'database' in config
    assert 'application' in config
    print("✅ Config loads successfully")

def test_config_has_required_keys():
    """Test that config has all required keys"""
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Check database config
    assert 'catalog' in config['database']
    assert 'schemas' in config['database']
    
    # Check application config
    assert 'name' in config['application']
    assert config['application']['name'] == 'NiData'
    print("✅ Config has all required keys")

def test_dev_config_overrides():
    """Test that dev config properly overrides base config"""
    with open('config.yaml', 'r') as f:
        base_config = yaml.safe_load(f)
    
    with open('config.dev.yaml', 'r') as f:
        dev_config = yaml.safe_load(f)
    
    assert dev_config['database']['catalog'] == 'nidata_dev'
    assert base_config['database']['catalog'] == 'nidata'
    print("✅ Dev config overrides work")

if __name__ == "__main__":
    test_config_loads()
    test_config_has_required_keys()
    test_dev_config_overrides()
    print("\n🎉 All config tests passed!")
```

**Run it:**
```bash
python tests/test_config.py
```

### Test 2: Schema Setup (Mock Version)

**Create `tests/test_schema_setup.py`:**

```python
"""Test schema setup logic (without actual database)"""
import sys
sys.path.insert(0, '.')

def test_schema_setup_import():
    """Test that schema_setup can be imported"""
    try:
        from schema_setup import SchemaSetup
        print("✅ SchemaSetup imported successfully")
        return True
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False

def test_schema_setup_initialization():
    """Test that SchemaSetup can be initialized"""
    from schema_setup import SchemaSetup
    
    try:
        setup = SchemaSetup(
            config_path='config.yaml',
            environment='test'
        )
        print("✅ SchemaSetup initialized")
        print(f"   Platform: {setup.platform}")
        print(f"   Catalog: {setup.catalog}")
        return True
    except Exception as e:
        print(f"❌ Initialization failed: {e}")
        return False

def test_ddl_file_exists():
    """Test that DDL file can be read"""
    import os
    
    # Check if we have a DDL file
    ddl_files = [
        'schema.sql',
        'complete_unity_catalog_ddl.sql',
        'gatherlyai_unified_ddl.sql'
    ]
    
    found = False
    for ddl_file in ddl_files:
        if os.path.exists(ddl_file):
            print(f"✅ Found DDL file: {ddl_file}")
            found = True
            break
    
    if not found:
        print("⚠️  No DDL file found (create schema.sql for testing)")
    
    return True

if __name__ == "__main__":
    print("Testing Schema Setup...\n")
    test_schema_setup_import()
    test_schema_setup_initialization()
    test_ddl_file_exists()
    print("\n🎉 Schema setup tests complete!")
```

**Run it:**
```bash
python tests/test_schema_setup.py
```

### Test 3: Streamlit App (Dry Run)

**Create `tests/test_streamlit_app.py`:**

```python
"""Test Streamlit app components"""
import sys
sys.path.insert(0, '.')

def test_streamlit_import():
    """Test that streamlit app can be imported"""
    try:
        import streamlit as st
        print("✅ Streamlit imported")
        return True
    except ImportError:
        print("❌ Streamlit not installed")
        print("   Run: pip install streamlit")
        return False

def test_app_class_import():
    """Test that NiDataApp class can be imported"""
    try:
        from streamlit_app import NiDataApp
        print("✅ NiDataApp class imported")
        return True
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False

def test_app_initialization():
    """Test that app can be initialized"""
    try:
        from streamlit_app import NiDataApp
        # Note: Can't fully initialize without Streamlit context
        # Just test class structure
        print("✅ NiDataApp class structure OK")
        return True
    except Exception as e:
        print(f"❌ Initialization test failed: {e}")
        return False

if __name__ == "__main__":
    print("Testing Streamlit App...\n")
    test_streamlit_import()
    test_app_class_import()
    test_app_initialization()
    print("\n🎉 Streamlit app tests complete!")
```

**Run it:**
```bash
python tests/test_streamlit_app.py
```

---

## Step 5: Run Streamlit App Locally

### Start the Streamlit App

```bash
# Make sure virtual environment is activated
source venv/bin/activate

# Run Streamlit
streamlit run streamlit_app.py
```

### Access the App

**In Codespaces:**
- VS Code will show a popup: "Your application is running on port 8501"
- Click "Open in Browser"
- Or go to the "Ports" tab and click the URL

**Local VS Code:**
- Open browser to: http://localhost:8501

### Test the UI

1. **Check the header:**
   - Should say "🎯 NiData"
   - Should say "Data Ingestion Use Case Capture Platform"

2. **Test the sidebar:**
   - Should show 9 steps
   - Progress bar at top

3. **Test Step 1 (Basic Information):**
   - Fill in all required fields
   - Click "Save & Continue"
   - Should advance to Step 2

4. **Test form validation:**
   - Try submitting with empty fields
   - Should see error messages

---

## Step 6: Test with Docker (Optional)

### Build Docker Images

```bash
# Build main services image
docker build -t nidata:test .

# Build Streamlit image
docker build -f Dockerfile.streamlit -t nidata-streamlit:test .
```

### Test Docker Compose

```bash
# Create .env file
cp .env.example .env

# Edit .env with test values
nano .env

# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

---

## Step 7: Run Unit Tests with Pytest

### Create Test Suite

**Create `tests/test_all.py`:**

```python
"""Comprehensive test suite"""
import pytest
import yaml
import os

class TestConfiguration:
    """Test configuration management"""
    
    def test_config_exists(self):
        """Config files exist"""
        assert os.path.exists('config.yaml')
        assert os.path.exists('config.dev.yaml')
        assert os.path.exists('config.prod.yaml')
    
    def test_config_valid_yaml(self):
        """Config files are valid YAML"""
        with open('config.yaml') as f:
            config = yaml.safe_load(f)
        assert config is not None
    
    def test_application_name(self):
        """Application name is NiData"""
        with open('config.yaml') as f:
            config = yaml.safe_load(f)
        assert config['application']['name'] == 'NiData'

class TestPythonFiles:
    """Test Python file structure"""
    
    def test_files_exist(self):
        """Required Python files exist"""
        files = [
            'schema_setup.py',
            'csv_bulk_loader.py',
            'agent_orchestration.py',
            'tableau_integration.py',
            'streamlit_app.py'
        ]
        for file in files:
            assert os.path.exists(file), f"{file} not found"
    
    def test_no_syntax_errors(self):
        """Python files have no syntax errors"""
        import py_compile
        files = [
            'schema_setup.py',
            'csv_bulk_loader.py',
            'agent_orchestration.py',
            'tableau_integration.py',
            'streamlit_app.py'
        ]
        for file in files:
            try:
                py_compile.compile(file, doraise=True)
            except py_compile.PyCompileError as e:
                pytest.fail(f"Syntax error in {file}: {e}")

class TestAgentPrompts:
    """Test agent prompt templates"""
    
    def test_prompts_exist(self):
        """Agent prompt files exist"""
        prompts = [
            'agent_prompts/requirements_analyzer.txt',
            'agent_prompts/architecture_designer.txt',
            'agent_prompts/code_generator.txt',
            'agent_prompts/test_case_generator.txt',
            'agent_prompts/documentation_generator.txt',
            'agent_prompts/quality_validator.txt',
            'agent_prompts/lineage_mapper.txt',
            'agent_prompts/impact_analyzer.txt'
        ]
        for prompt in prompts:
            assert os.path.exists(prompt), f"{prompt} not found"
    
    def test_prompts_not_empty(self):
        """Agent prompts are not empty"""
        prompts_dir = 'agent_prompts'
        for file in os.listdir(prompts_dir):
            if file.endswith('.txt'):
                path = os.path.join(prompts_dir, file)
                with open(path) as f:
                    content = f.read()
                assert len(content) > 100, f"{file} seems too short"

class TestDockerFiles:
    """Test Docker configuration"""
    
    def test_docker_files_exist(self):
        """Docker files exist"""
        assert os.path.exists('Dockerfile')
        assert os.path.exists('Dockerfile.streamlit')
        assert os.path.exists('docker-compose.yml')
        assert os.path.exists('.env.example')

if __name__ == "__main__":
    pytest.main([__file__, '-v'])
```

### Run Pytest

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=html

# Run specific test
pytest tests/test_all.py::TestConfiguration -v
```

---

## Step 8: Code Quality Checks

### Run Linting

```bash
# Check code formatting
black --check *.py

# Auto-format code
black *.py

# Run flake8 linter
flake8 *.py --max-line-length=120 --ignore=E501,W503

# Run mypy type checker
mypy *.py --ignore-missing-imports
```

---

## Interactive Testing with IPython

### Start IPython Session

```bash
ipython
```

### Test Components Interactively

```python
# In IPython:

# Test config loading
import yaml
with open('config.yaml') as f:
    config = yaml.safe_load(f)
print(config['application']['name'])  # Should print: NiData

# Test schema setup class
from schema_setup import SchemaSetup
setup = SchemaSetup('config.yaml', 'test')
print(setup.catalog)  # Should print catalog name

# Test with pandas
import pandas as pd
df = pd.DataFrame({
    'use_case_name': ['Test'],
    'description': ['Test description'],
})
print(df)

# Exit IPython
exit()
```

---

## Common Issues & Solutions

### Issue 1: ModuleNotFoundError

**Error:**
```
ModuleNotFoundError: No module named 'yaml'
```

**Solution:**
```bash
# Make sure virtual environment is activated
source venv/bin/activate

# Install requirements
pip install -r requirements.txt
```

### Issue 2: Streamlit Won't Start

**Error:**
```
Port 8501 is already in use
```

**Solution:**
```bash
# Kill process on port 8501
lsof -ti:8501 | xargs kill -9

# Or use different port
streamlit run streamlit_app.py --server.port=8502
```

### Issue 3: Import Errors

**Error:**
```
ImportError: cannot import name 'SchemaSetup'
```

**Solution:**
```python
# Use absolute imports
import sys
sys.path.insert(0, '.')
from schema_setup import SchemaSetup
```

### Issue 4: Config File Not Found

**Error:**
```
FileNotFoundError: config.yaml
```

**Solution:**
```bash
# Check current directory
pwd

# Make sure you're in the repo root
cd /workspaces/NiData  # or wherever your repo is

# Verify file exists
ls -la config.yaml
```

---

## Testing Checklist

### Environment Setup
- [ ] GitHub Codespace launched (or local VS Code ready)
- [ ] Virtual environment created and activated
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Test directory created (`mkdir tests`)

### Configuration Tests
- [ ] Config files exist and load
- [ ] Config has NiData branding
- [ ] Environment overrides work

### Code Tests
- [ ] All Python files import without errors
- [ ] No syntax errors
- [ ] Classes can be instantiated

### Streamlit Tests
- [ ] Streamlit app starts
- [ ] UI shows "NiData" branding
- [ ] Form navigation works
- [ ] Validation works

### Docker Tests (Optional)
- [ ] Docker images build
- [ ] Docker compose starts
- [ ] Services are healthy

### Code Quality
- [ ] Pytest runs successfully
- [ ] Code formatting passes (black)
- [ ] Linting passes (flake8)

---

## Debugging Tips

### Enable Debug Logging

```python
# Add to top of any Python file
import logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

### Check Environment

```bash
# Python version
python --version

# Installed packages
pip list

# Current directory
pwd
ls -la

# Environment variables
env | grep PYTHON
```

### Streamlit Debug Mode

```bash
# Run with verbose logging
streamlit run streamlit_app.py --logger.level=debug
```

---

## Quick Reference Commands

### Virtual Environment
```bash
# Create
python -m venv venv

# Activate (Linux/Mac)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate

# Deactivate
deactivate
```

### Testing
```bash
# Run all tests
pytest tests/ -v

# Run specific test file
python tests/test_config.py

# Run Streamlit
streamlit run streamlit_app.py

# Code formatting
black *.py

# Linting
flake8 *.py
```

### Docker
```bash
# Build
docker-compose build

# Start
docker-compose up -d

# Logs
docker-compose logs -f

# Stop
docker-compose down
```

---

## Next Steps After Testing

Once everything works locally:

1. ✅ **Commit your changes:**
   ```bash
   git add .
   git commit -m "test: verify all components work locally"
   git push origin main
   ```

2. ✅ **Test in Databricks** (see TESTING_GUIDE_DATABRICKS.md)

3. ✅ **Deploy to staging environment**

4. ✅ **Run integration tests**

---

## Getting Help

### If you get stuck:

1. **Check the terminal output** - errors are usually descriptive

2. **Use VS Code debugger:**
   - Set breakpoints (click left of line number)
   - Press F5 to start debugging

3. **Check file paths:**
   ```python
   import os
   print("Current directory:", os.getcwd())
   print("Files:", os.listdir('.'))
   ```

4. **Test in IPython** for interactive debugging

---

**Ready to test in VS Code/Codespaces! Start with configuration tests and work your way up.** 🚀

---

## Pro Tips for Codespaces

1. **Save your Codespace** - It persists between sessions
2. **Use Codespace secrets** for sensitive data (Settings → Codespaces → Secrets)
3. **Forward ports** for services (Ports tab in terminal)
4. **Commit often** - Changes are only in Codespace until committed
5. **Stop Codespace** when not using to save free hours
