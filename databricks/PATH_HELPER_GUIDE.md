# Databricks Path Helper - Quick Reference

## 🚀 Quick Start

The path helper automatically detects and handles Databricks Git folders paths. Just run the bootstrap code in your notebook:

```python
# Import Path Helper from utils
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
path_parts = notebook_path.split('/')
utils_workspace_path = '/'.join(path_parts[:-2]) + '/utils'

# Convert to physical path for imports
if utils_workspace_path.startswith('/Workspace/'):
    utils_physical_path = '/dbfs' + utils_workspace_path
elif utils_workspace_path.startswith('/Repos/'):
    utils_physical_path = '/dbfs/Workspace' + utils_workspace_path
else:
    utils_physical_path = utils_workspace_path

# Add to sys.path
import sys
if utils_physical_path not in sys.path:
    sys.path.insert(0, utils_physical_path)

# Now you can import
from path_helper import create_path_helper
path_helper = create_path_helper(dbutils)
```

## 🔍 Common Errors

### Error: `ModuleNotFoundError: No module named 'path_helper'`

**Cause:** The utils directory path is incorrect or not in sys.path

**Solution:**
1. Print the notebook path to see what it is:
   ```python
   print(notebook_path)
   ```

2. Verify the utils directory exists:
   ```python
   dbutils.fs.ls('/Repos/<your-username>/NiData/databricks/utils')
   ```

3. Make sure you're using the **physical path** (starting with `/dbfs/`), not the Workspace path

### Error: `FileNotFoundError` when accessing files

**Cause:** Using Workspace path instead of DBFS/Physical path

**Solution:** Use the appropriate path type:
- **Python imports**: Physical path (`/dbfs/Workspace/...`)
- **File operations**: Physical path (`/dbfs/Workspace/...`)
- **dbutils.fs**: DBFS path (without `/Workspace` prefix)

## 📋 Path Types Explained

### 1. Workspace Path
- **Format**: `/Workspace/Repos/<user>/NiData/...`
- **Use for**: References, display
- **Example**: `/Workspace/Repos/user@email.com/NiData/databricks/utils`

### 2. DBFS Path
- **Format**: `/Repos/<user>/NiData/...` (no `/Workspace` prefix)
- **Use for**: `dbutils.fs` operations
- **Example**: `/Repos/user@email.com/NiData/databricks/utils`

### 3. Physical Path
- **Format**: `/dbfs/Workspace/Repos/<user>/NiData/...`
- **Use for**: Python imports, file I/O (`open()`, etc.)
- **Example**: `/dbfs/Workspace/Repos/user@email.com/NiData/databricks/utils`

## 🛠️ Using the Path Helper

Once imported, use the path helper to get correct paths:

```python
# Get workspace path (for display)
app_path = path_helper.get_workspace_path('docker/app')
# → /Workspace/Repos/<user>/NiData/docker/app

# Get DBFS path (for dbutils.fs operations)
app_path_dbfs = path_helper.get_dbfs_path('docker/app')
# → /Repos/<user>/NiData/docker/app
dbutils.fs.ls(app_path_dbfs)

# Get physical path (for file operations)
config_file = path_helper.get_physical_path('docker/config/config.dev.yaml')
# → /dbfs/Workspace/Repos/<user>/NiData/docker/config/config.dev.yaml
with open(config_file, 'r') as f:
    config = yaml.safe_load(f)
```

## 🔧 Diagnostic Commands

### Print all path information
```python
path_helper.print_path_info()
```

### Check if utils exists
```python
# Using DBFS path (no /Workspace prefix)
notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
utils_dbfs = notebook_path.split('/')
utils_dbfs = '/'.join(utils_dbfs[:-2]) + '/utils'
utils_dbfs = utils_dbfs.replace('/Workspace/', '/')

print(f"Checking: {utils_dbfs}")
files = dbutils.fs.ls(utils_dbfs)
for f in files:
    print(f"  {f.name}")
```

### Verify path_helper.py exists
```python
try:
    content = dbutils.fs.head(f"{utils_dbfs}/path_helper.py", 100)
    print("✅ path_helper.py exists")
    print(content)
except:
    print("❌ path_helper.py not found")
```

## 📖 Examples

### Example 1: Import application modules
```python
from path_helper import create_path_helper

path_helper = create_path_helper(dbutils)
app_path = path_helper.get_workspace_path('docker/app')

if app_path not in sys.path:
    sys.path.insert(0, app_path)

from schema_setup import SchemaSetup
```

### Example 2: Load configuration file
```python
config_file = path_helper.get_physical_path('docker/config/config.dev.yaml')

import yaml
with open(config_file, 'r') as f:
    config = yaml.safe_load(f)
```

### Example 3: List files with dbutils
```python
app_path_dbfs = path_helper.get_dbfs_path('docker/app')
files = dbutils.fs.ls(app_path_dbfs)

for file in files:
    print(f"{file.name}: {file.size} bytes")
```

## ❓ Still Having Issues?

1. **Verify Git sync**: Make sure you pulled the latest code
   ```
   Repos → NiData → Pull from Git
   ```

2. **Check file exists**: Verify the utils directory and path_helper.py exist
   ```python
   dbutils.fs.ls('/Repos/<username>/NiData/databricks/utils')
   ```

3. **Print diagnostic info**: Use the built-in diagnostics
   ```python
   path_helper.print_path_info()
   ```

4. **Review notebook path**: Print the notebook path to see the format
   ```python
   notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
   print(f"Notebook path: {notebook_path}")
   ```

5. **Check Python path**: See what's in sys.path
   ```python
   import sys
   for p in sys.path:
       print(p)
   ```

## 📚 Documentation

- [Path Helper Module](../utils/path_helper.py)
- [Databricks Git Folders Docs](https://docs.databricks.com/aws/en/repos/)
- [Migration Guide](../../MIGRATION_GUIDE.md)

---

**Last Updated:** January 2026
