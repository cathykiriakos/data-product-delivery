# NiData Testing - Quick Start Guide

## 🎯 Which Testing Approach Should You Use?

Use this decision tree to determine the best testing approach for your needs:

```
START HERE
    ↓
Do you have Unity Catalog access?
    ↓                           ↓
   YES                         NO
    ↓                           ↓
Use DATABRICKS              Use VS CODE
(Full Integration)          (Local Development)
```

---

## Option 1: Test in Databricks (Recommended First)

**✅ Best for:**
- Testing Unity Catalog integration
- Testing with real Databricks features
- End-to-end testing
- Production-like environment

**⏱️ Time to first test:** 15 minutes

**📋 Steps:**
1. Connect GitHub repo to Databricks Repos
2. Create config.personal.yaml
3. Run schema setup notebook
4. Verify tables created

**📖 Full Guide:** [TESTING_GUIDE_DATABRICKS.md](TESTING_GUIDE_DATABRICKS.md)

---

## Option 2: Test in VS Code/Codespaces

**✅ Best for:**
- Quick iteration and development
- Testing without Databricks access
- Code quality checks
- UI development and testing

**⏱️ Time to first test:** 10 minutes

**📋 Steps:**
1. Launch GitHub Codespace
2. Install dependencies
3. Run unit tests
4. Start Streamlit app

**📖 Full Guide:** [TESTING_GUIDE_VSCODE.md](TESTING_GUIDE_VSCODE.md)

---

## 🚀 Fastest Path to Success

### For Complete Testing (Both Environments)

**Day 1: VS Code Testing (2 hours)**
```bash
# 1. Launch Codespace (5 min)
- Go to github.com/cathykiriakos/NiData
- Click Code → Codespaces → Create

# 2. Set up environment (10 min)
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Run basic tests (15 min)
python tests/test_config.py
python tests/test_schema_setup.py

# 4. Test Streamlit (30 min)
streamlit run streamlit_app.py
# Test the UI, fill out forms

# 5. Run full test suite (1 hour)
pytest tests/ -v
black *.py
flake8 *.py
```

**Day 2: Databricks Testing (3 hours)**
```python
# 1. Connect repo to Databricks (15 min)
# Workspace → Repos → Add Repo
# URL: https://github.com/cathykiriakos/NiData

# 2. Create personal config (15 min)
# Create config.personal.yaml with your settings

# 3. Test schema setup (30 min)
# Create and run schema_setup test notebook

# 4. Test CSV loading (30 min)
# Create test data and run CSV loader

# 5. Test Streamlit in Databricks (1.5 hours)
# Deploy Databricks App
# Test end-to-end workflow
```

---

## 📊 Testing Comparison Matrix

| Feature | VS Code/Codespaces | Databricks |
|---------|-------------------|------------|
| **Setup Time** | 10 min | 15 min |
| **Cost** | Free (60hrs/mo) | Requires Databricks |
| **Unity Catalog** | ❌ Mock only | ✅ Real integration |
| **Streamlit** | ✅ Fast iteration | ✅ Production-like |
| **Code Quality** | ✅ Full suite | ⚠️ Limited |
| **Agent Testing** | ⚠️ Mock LLM | ✅ Real LLM |
| **CSV Loading** | ⚠️ Local DB | ✅ Delta Tables |
| **Best For** | Development | Integration |

---

## 🎯 Recommended Testing Sequence

### Phase 1: Quick Validation (VS Code - 1 hour)
```bash
# Verify everything is correct before Databricks testing
✅ Config files load
✅ Python files have no syntax errors
✅ Streamlit UI works
✅ Form validation works
```

### Phase 2: Integration Testing (Databricks - 2 hours)
```python
# Test with real Databricks features
✅ Unity Catalog tables created
✅ Data loads successfully
✅ Agent framework initializes
✅ End-to-end workflow completes
```

### Phase 3: Production Prep (Both - 2 hours)
```bash
# Final validation before deployment
✅ All tests pass in VS Code
✅ All tests pass in Databricks
✅ Code quality checks pass
✅ Documentation updated
```

---

## 📝 Test Script Examples

### Quick Test Script (VS Code)

**Create `quick_test.sh`:**
```bash
#!/bin/bash
echo "🚀 NiData Quick Test Script"
echo "================================"

# Activate virtual environment
source venv/bin/activate

# Run configuration test
echo "📋 Testing configuration..."
python -c "import yaml; print('✅ Config OK' if yaml.safe_load(open('config.yaml')) else '❌ Config Failed')"

# Check file structure
echo "📁 Checking file structure..."
for file in schema_setup.py csv_bulk_loader.py agent_orchestration.py streamlit_app.py; do
    if [ -f "$file" ]; then
        echo "  ✅ $file"
    else
        echo "  ❌ $file missing"
    fi
done

# Run Python syntax check
echo "🐍 Checking Python syntax..."
python -m py_compile *.py 2>/dev/null && echo "✅ No syntax errors" || echo "❌ Syntax errors found"

# Check imports
echo "📦 Checking imports..."
python -c "from schema_setup import SchemaSetup; print('✅ SchemaSetup imports')"
python -c "from streamlit_app import NiDataApp; print('✅ NiDataApp imports')"

echo "================================"
echo "✨ Quick test complete!"
```

**Run it:**
```bash
chmod +x quick_test.sh
./quick_test.sh
```

### Quick Test Notebook (Databricks)

**Create notebook: `quick_test_databricks`**

```python
# COMMAND ----------
# MAGIC %md
# MAGIC # NiData Quick Test - Databricks
# MAGIC Test basic functionality in Databricks workspace

# COMMAND ----------
# Test 1: Check repo is connected
import os
print("Current directory:", os.getcwd())
print("Files available:", os.listdir('.'))

# COMMAND ----------
# Test 2: Import main classes
from schema_setup import SchemaSetup
from csv_bulk_loader import CSVBulkLoader
from agent_orchestration import AgentOrchestrator
print("✅ All imports successful")

# COMMAND ----------
# Test 3: Load configuration
import yaml
with open('config.yaml') as f:
    config = yaml.safe_load(f)
print(f"✅ Application name: {config['application']['name']}")
print(f"✅ Catalog: {config['database']['catalog']}")

# COMMAND ----------
# Test 4: Check Unity Catalog connection
spark.sql("SHOW CATALOGS").show()
print("✅ Unity Catalog accessible")

# COMMAND ----------
# MAGIC %md
# MAGIC ## ✅ All quick tests passed!
```

---

## 🔍 Troubleshooting Guide

### Problem: "Can't import module"

**In VS Code:**
```bash
# Check Python path
python -c "import sys; print(sys.path)"

# Add current directory
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
```

**In Databricks:**
```python
# Add repo to path
import sys
sys.path.insert(0, '/Workspace/Repos/{your_email}/NiData')
```

### Problem: "Config file not found"

**Check your location:**
```bash
# VS Code
pwd
ls -la config.yaml

# If wrong directory
cd /workspaces/NiData
```

```python
# Databricks
import os
print(os.getcwd())
print(os.listdir('.'))

# Use absolute path
config_path = '/Workspace/Repos/{your_email}/NiData/config.yaml'
```

### Problem: "Streamlit won't start"

**VS Code:**
```bash
# Check if port is in use
lsof -ti:8501 | xargs kill -9

# Try different port
streamlit run streamlit_app.py --server.port=8502
```

**Databricks:**
- Use Databricks Apps feature
- Don't run streamlit directly in notebook

### Problem: "Permission denied" (Databricks)

**Solution:**
```sql
-- Check your permissions
SHOW GRANTS ON CATALOG main;

-- Use your personal catalog
-- Update config.personal.yaml:
database:
  catalog: "your_email_prefix"
```

---

## ✅ Success Criteria

### VS Code Testing Complete When:
- [ ] All config files load without errors
- [ ] All Python files import successfully
- [ ] Streamlit app starts and UI works
- [ ] Form validation works correctly
- [ ] Unit tests pass
- [ ] Code quality checks pass (black, flake8)

### Databricks Testing Complete When:
- [ ] Repo connected successfully
- [ ] Catalog and schemas created
- [ ] Volumes created (or DBFS alternative works)
- [ ] Test CSV data loads successfully
- [ ] Can query loaded data
- [ ] Streamlit app deploys (optional)

---

## 📞 Next Steps

### After VS Code Testing:
1. ✅ Commit your test scripts to repo
2. ✅ Document any issues found
3. ✅ Fix any bugs discovered
4. ✅ Move to Databricks testing

### After Databricks Testing:
1. ✅ Document Databricks setup steps
2. ✅ Create deployment runbook
3. ✅ Prepare for team/production deployment
4. ✅ Schedule demo for stakeholders

---

## 🎓 Testing Best Practices

1. **Start Simple**
   - Test config first
   - Then imports
   - Then functionality
   - Finally integration

2. **Test Incrementally**
   - Don't try to test everything at once
   - Fix issues as you find them
   - Build confidence gradually

3. **Document Issues**
   - Keep notes of what doesn't work
   - Document workarounds
   - Update guides as you learn

4. **Use Version Control**
   ```bash
   # Commit after each successful test
   git add tests/
   git commit -m "test: add working test scripts"
   git push origin main
   ```

5. **Keep Test Data Small**
   - Start with 1-5 rows
   - Gradually increase
   - Test edge cases separately

---

## 📚 Additional Resources

- **VS Code Guide:** [TESTING_GUIDE_VSCODE.md](TESTING_GUIDE_VSCODE.md)
- **Databricks Guide:** [TESTING_GUIDE_DATABRICKS.md](TESTING_GUIDE_DATABRICKS.md)
- **Implementation Guide:** [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md)
- **GitHub Setup:** [GITHUB_SETUP_GUIDE.md](GITHUB_SETUP_GUIDE.md)

---

## 🚀 Ready to Start Testing!

Choose your path:

**Option A - Quick Start (VS Code):**
```bash
# 1. Open GitHub Codespace
# 2. Run: source venv/bin/activate
# 3. Run: pip install -r requirements.txt
# 4. Run: streamlit run streamlit_app.py
# 5. Test the UI!
```

**Option B - Full Integration (Databricks):**
```
# 1. Go to Databricks
# 2. Workspace → Repos → Add Repo
# 3. Create config.personal.yaml
# 4. Run test notebook
# 5. Verify tables created
```

**Option C - Both (Recommended):**
```
Day 1: Test in VS Code (dev speed)
Day 2: Test in Databricks (integration)
Day 3: Deploy and celebrate! 🎉
```

---

**Let's get testing! Choose your approach and follow the detailed guide.** 🚀
