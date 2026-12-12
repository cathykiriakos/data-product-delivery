# 🎯 NiData Testing - Complete Guide

## You Asked: "How do I test from Databricks and VS Code?"

## I Delivered: Complete Testing Framework ✅

---

## 📦 What You Now Have

### **3 Comprehensive Testing Guides**
1. **TESTING_QUICK_START.md** - Decision tree and quick reference
2. **TESTING_GUIDE_VSCODE.md** - Complete VS Code/Codespaces guide
3. **TESTING_GUIDE_DATABRICKS.md** - Complete Databricks guide

### **4 Ready-to-Run Test Scripts**
1. **quick_test.sh** - Bash script for instant validation
2. **tests/test_config.py** - Configuration testing
3. **tests/test_imports.py** - Import and syntax testing
4. **tests/run_all_tests.py** - Master test runner

---

## 🚀 Start Testing NOW (Choose Your Path)

### Path A: GitHub Codespaces (Fastest - 10 minutes)

**Step 1: Launch Codespace**
```
1. Go to: https://github.com/cathykiriakos/NiData
2. Click "Code" → "Codespaces" → "Create codespace on main"
3. Wait 2-3 minutes for environment to build
```

**Step 2: Set Up**
```bash
# In Codespace terminal:
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**Step 3: Test!**
```bash
# Quick test
chmod +x quick_test.sh
./quick_test.sh

# Comprehensive test
python tests/run_all_tests.py

# Test Streamlit
streamlit run streamlit_app.py
```

**Expected Output:**
```
🚀 NiData Quick Test Script
================================
✅ In correct directory
✅ Python 3.9.x
✅ All files present
✅ All imports work
✨ All quick tests passed!
```

---

### Path B: Personal Databricks (Integration - 30 minutes)

**Step 1: Connect Repo**
```
1. In Databricks: Workspace → Repos → Add Repo
2. URL: https://github.com/cathykiriakos/NiData
3. Create Repo
```

**Step 2: Create Config**
```yaml
# In repo, create: config.personal.yaml
platform:
  type: "databricks"

database:
  catalog: "nidata_personal"  # or your catalog name

application:
  name: "NiData"
```

**Step 3: Test in Notebook**
```python
# Create notebook: test_nidata

# Cell 1: Install dependencies
%pip install pyyaml

# Cell 2: Import
from schema_setup import SchemaSetup

# Cell 3: Initialize
setup = SchemaSetup('config.yaml', 'personal')

# Cell 4: Create catalog/schemas
setup.create_catalog(drop_existing=False)
setup.create_schemas()

# Cell 5: Verify
setup.verify_deployment()
# Should see all ✅ checks pass
```

---

## 📊 Testing Matrix - What to Test Where

| Test Type | VS Code/Codespaces | Databricks |
|-----------|-------------------|------------|
| **Config files load** | ✅ Test here first | Then verify |
| **Python syntax** | ✅ Test here first | Then verify |
| **Imports work** | ✅ Test here first | Then verify |
| **Streamlit UI** | ✅ Fast iteration | Production-like |
| **Unity Catalog** | ❌ Mock only | ✅ Real testing |
| **CSV Loading** | ⚠️ Local DB only | ✅ Delta Tables |
| **Agent Framework** | ⚠️ Mock LLM | ✅ Real LLM |
| **Code Quality** | ✅ Full suite | Limited |

**Recommendation:** Test in VS Code first, then Databricks for integration.

---

## ⚡ Super Quick Test (5 minutes)

### In VS Code/Codespaces:
```bash
# 1. Open terminal
# 2. Run quick test
chmod +x quick_test.sh && ./quick_test.sh

# 3. If that passes, test Streamlit
streamlit run streamlit_app.py
```

### In Databricks:
```python
# 1. Create notebook
# 2. Run this code:

import sys
sys.path.insert(0, '/Workspace/Repos/{your_email}/NiData')

from schema_setup import SchemaSetup
print("✅ NiData is ready!")
```

---

## 🎯 Testing Checklist

### Phase 1: Basic Validation (VS Code - 30 min)
- [ ] Run `./quick_test.sh` - passes
- [ ] Run `python tests/run_all_tests.py` - passes
- [ ] Run `streamlit run streamlit_app.py` - starts
- [ ] Open UI and test form - works

### Phase 2: Integration Testing (Databricks - 1 hour)
- [ ] Repo connected to Databricks
- [ ] config.personal.yaml created
- [ ] Schema setup notebook runs
- [ ] Catalog and tables created
- [ ] Can query data

### Phase 3: End-to-End (Both - 2 hours)
- [ ] CSV data loads successfully
- [ ] Streamlit app fully functional
- [ ] Agent framework initializes
- [ ] All workflows complete

---

## 📁 File Structure You Should Have

```
NiData/
├── config.yaml                     # Base config ✅
├── config.dev.yaml                 # Dev config ✅
├── config.prod.yaml                # Prod config ✅
├── schema_setup.py                 # Schema deployment ✅
├── csv_bulk_loader.py              # CSV loading ✅
├── agent_orchestration.py          # AI agents ✅
├── tableau_integration.py          # Tableau ✅
├── streamlit_app.py                # Web UI ✅
├── requirements.txt                # Dependencies ✅
├── quick_test.sh                   # Quick test script ✅ NEW
├── tests/
│   ├── test_config.py              # Config tests ✅ NEW
│   ├── test_imports.py             # Import tests ✅ NEW
│   └── run_all_tests.py            # Test runner ✅ NEW
├── TESTING_QUICK_START.md          # Quick start guide ✅ NEW
├── TESTING_GUIDE_VSCODE.md         # VS Code guide ✅ NEW
└── TESTING_GUIDE_DATABRICKS.md     # Databricks guide ✅ NEW
```

---

## 🐛 Common Issues & Quick Fixes

### Issue: "ModuleNotFoundError: No module named 'yaml'"
```bash
# Fix: Install dependencies
pip install -r requirements.txt
```

### Issue: "FileNotFoundError: config.yaml"
```bash
# Fix: Check you're in repo root
pwd
cd /path/to/NiData
ls -la config.yaml
```

### Issue: "Streamlit won't start"
```bash
# Fix: Kill existing process
lsof -ti:8501 | xargs kill -9
streamlit run streamlit_app.py
```

### Issue: "Can't import SchemaSetup in Databricks"
```python
# Fix: Add repo to path
import sys
sys.path.insert(0, '/Workspace/Repos/{your_email}/NiData')
from schema_setup import SchemaSetup
```

---

## 💡 Pro Tips

### For VS Code Testing:
1. **Use Codespaces** - Zero setup, works from browser
2. **Activate venv** - Always activate before testing
3. **Test incrementally** - Run quick_test.sh first
4. **Use IPython** - Great for interactive testing

### For Databricks Testing:
1. **Use Repos** - Don't upload files manually
2. **Create personal config** - Don't modify main configs
3. **Test with small data** - Start with 5-10 rows
4. **Use notebooks** - Easier than running .py files

---

## 📞 Next Steps by Timeline

### Today (2 hours)
1. ✅ Run `quick_test.sh` in VS Code/Codespaces
2. ✅ Run `python tests/run_all_tests.py`
3. ✅ Start Streamlit and test UI
4. ✅ Document any issues

### Tomorrow (3 hours)
1. ✅ Connect repo to Databricks
2. ✅ Create config.personal.yaml
3. ✅ Run schema setup notebook
4. ✅ Verify tables created

### This Week
1. ✅ Test CSV loading
2. ✅ Test end-to-end workflow
3. ✅ Deploy Streamlit in Databricks
4. ✅ Run integration tests

---

## 🎉 Success Criteria

### You're Ready to Deploy When:

**VS Code Tests:**
- ✅ `quick_test.sh` passes
- ✅ All Python imports work
- ✅ Streamlit UI loads
- ✅ Form validation works
- ✅ No syntax errors

**Databricks Tests:**
- ✅ Repo connected
- ✅ Catalog created
- ✅ Schemas created
- ✅ Tables created
- ✅ Can insert/query data

**Integration Tests:**
- ✅ CSV data loads
- ✅ End-to-end workflow completes
- ✅ No errors in logs
- ✅ Performance acceptable

---

## 📚 Which Guide to Read?

### Read This First:
**TESTING_QUICK_START.md** - Decision tree and overview

### Then Choose One:
- **TESTING_GUIDE_VSCODE.md** - For local development
- **TESTING_GUIDE_DATABRICKS.md** - For integration testing

### Reference When Needed:
- **test_config.py** - Configuration test examples
- **test_imports.py** - Import test examples
- **run_all_tests.py** - How to run all tests

---

## 🚨 Important Notes

### VS Code/Codespaces:
- ✅ Free tier: 60 hours/month
- ✅ Zero setup required
- ✅ Works from any browser
- ⚠️ Unity Catalog testing is mocked

### Databricks:
- ✅ Real Unity Catalog
- ✅ Production-like environment
- ✅ Real data processing
- ⚠️ Requires workspace access

### Both:
- ✅ Test code quality in VS Code
- ✅ Test integration in Databricks
- ✅ Use version control (commit often)
- ✅ Document issues as you find them

---

## 🎊 You're All Set!

**You now have:**
- ✅ 3 comprehensive testing guides
- ✅ 4 ready-to-run test scripts
- ✅ Clear decision tree
- ✅ Troubleshooting guides
- ✅ Step-by-step instructions

**Choose your path:**
1. **Fast validation** → Run `quick_test.sh`
2. **Full local testing** → Follow TESTING_GUIDE_VSCODE.md
3. **Integration testing** → Follow TESTING_GUIDE_DATABRICKS.md

**Start here:**
```bash
# In your NiData repo:
chmod +x quick_test.sh
./quick_test.sh
```

**Expected time to first successful test:** 5-10 minutes

---

**Ready to start testing! Pick VS Code or Databricks and let's go! 🚀**
