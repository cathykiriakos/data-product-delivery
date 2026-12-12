"""
Databricks Path Helper Utility

This module provides robust path detection and handling for Databricks notebooks,
supporting both legacy Repos and new Git folders formats.

Databricks Git Folders Changes:
- Legacy: /Repos/<username>/NiData
- New: /Workspace/Repos/<username>/NiData or /Workspace/Users/<user-email>/...

Path Types:
1. Notebook Path: Full path to current notebook (from dbutils context)
2. Workspace Path: Path for Python imports and notebook operations
3. DBFS Path: Path for dbutils.fs operations (without /Workspace prefix)
4. Physical Path: Path for file I/O operations (with /dbfs/Workspace prefix)
"""


class DatabricksPathHelper:
    """Helper class to manage different path formats in Databricks"""

    def __init__(self, dbutils):
        """
        Initialize path helper with dbutils context

        Args:
            dbutils: Databricks utilities object
        """
        self.dbutils = dbutils
        self.notebook_path = self._get_notebook_path()
        self.repo_root = self._detect_repo_root()

    def _get_notebook_path(self):
        """Get the current notebook path from dbutils context"""
        try:
            return self.dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
        except Exception as e:
            raise RuntimeError(f"Failed to get notebook path: {e}")

    def _detect_repo_root(self):
        """
        Detect the repository root path

        Handles both formats:
        - /Workspace/Repos/<username>/NiData/databricks/notebooks/...
        - /Repos/<username>/NiData/databricks/notebooks/...
        - /Workspace/Users/<email>/NiData/databricks/notebooks/...

        Returns:
            str: Repository root path (Workspace format)
        """
        path_parts = self.notebook_path.split('/')

        # Find the index of 'NiData' (our repo name)
        try:
            repo_index = path_parts.index('NiData')
            # Reconstruct path up to and including 'NiData'
            repo_root = '/'.join(path_parts[:repo_index + 1])

            # Ensure it starts with /Workspace for consistency
            if not repo_root.startswith('/Workspace') and not repo_root.startswith('/dbfs'):
                # Legacy format - add /Workspace prefix
                repo_root = '/Workspace' + repo_root

            return repo_root

        except ValueError:
            # Fallback: go up 3 levels from notebooks directory
            # notebooks/<notebook_name> -> databricks -> repo_root
            fallback_root = '/'.join(path_parts[:-3])

            if not fallback_root.startswith('/Workspace') and not fallback_root.startswith('/dbfs'):
                fallback_root = '/Workspace' + fallback_root

            return fallback_root

    def get_workspace_path(self, relative_path=''):
        """
        Get path for Python imports and notebook operations

        Args:
            relative_path: Relative path from repo root (e.g., 'docker/app')

        Returns:
            str: Full workspace path
        """
        if relative_path:
            return f"{self.repo_root}/{relative_path}"
        return self.repo_root

    def get_dbfs_path(self, relative_path=''):
        """
        Get path for dbutils.fs operations (without /Workspace prefix)

        Args:
            relative_path: Relative path from repo root (e.g., 'docker/app')

        Returns:
            str: DBFS path suitable for dbutils.fs operations
        """
        workspace_path = self.get_workspace_path(relative_path)

        # Remove /Workspace prefix for DBFS operations
        if workspace_path.startswith('/Workspace/'):
            return workspace_path.replace('/Workspace/', '/', 1)
        elif workspace_path.startswith('/Workspace'):
            return workspace_path.replace('/Workspace', '', 1)

        return workspace_path

    def get_physical_path(self, relative_path=''):
        """
        Get path for file I/O operations (reading files with open())

        Args:
            relative_path: Relative path from repo root (e.g., 'docker/config/config.dev.yaml')

        Returns:
            str: Physical file system path
        """
        workspace_path = self.get_workspace_path(relative_path)

        # Convert to physical path
        if workspace_path.startswith('/Workspace/'):
            return '/dbfs' + workspace_path
        elif workspace_path.startswith('/'):
            return '/dbfs/Workspace' + workspace_path

        return workspace_path

    def verify_paths(self):
        """
        Verify that paths are accessible and print diagnostic information

        Returns:
            dict: Path information and status
        """
        info = {
            'notebook_path': self.notebook_path,
            'repo_root_workspace': self.get_workspace_path(),
            'repo_root_dbfs': self.get_dbfs_path(),
            'repo_root_physical': self.get_physical_path(),
            'app_path_workspace': self.get_workspace_path('docker/app'),
            'app_path_dbfs': self.get_dbfs_path('docker/app'),
            'config_path_workspace': self.get_workspace_path('docker/config'),
            'config_path_physical': self.get_physical_path('docker/config'),
        }

        # Test DBFS access
        try:
            files = self.dbutils.fs.ls(self.get_dbfs_path('docker/app'))
            info['dbfs_access'] = 'SUCCESS'
            info['files_found'] = len(files)
        except Exception as e:
            info['dbfs_access'] = f'FAILED: {e}'
            info['files_found'] = 0

        return info

    def print_path_info(self):
        """Print formatted path information for debugging"""
        info = self.verify_paths()

        print("=" * 80)
        print("DATABRICKS PATH HELPER - PATH INFORMATION")
        print("=" * 80)
        print(f"Notebook path:           {info['notebook_path']}")
        print(f"")
        print(f"Repository root paths:")
        print(f"  Workspace:             {info['repo_root_workspace']}")
        print(f"  DBFS:                  {info['repo_root_dbfs']}")
        print(f"  Physical:              {info['repo_root_physical']}")
        print(f"")
        print(f"Application paths:")
        print(f"  App (Workspace):       {info['app_path_workspace']}")
        print(f"  App (DBFS):            {info['app_path_dbfs']}")
        print(f"  Config (Workspace):    {info['config_path_workspace']}")
        print(f"  Config (Physical):     {info['config_path_physical']}")
        print(f"")
        print(f"DBFS Access Test:        {info['dbfs_access']}")
        if info['files_found'] > 0:
            print(f"Files found in app/:     {info['files_found']}")
        print("=" * 80)

        return info


def create_path_helper(dbutils):
    """
    Factory function to create a DatabricksPathHelper instance

    Args:
        dbutils: Databricks utilities object

    Returns:
        DatabricksPathHelper: Configured path helper instance
    """
    return DatabricksPathHelper(dbutils)


# Example usage in a notebook:
"""
# COMMAND ----------

# Import path helper
import sys
sys.path.insert(0, '<repo-root>/databricks/utils')
from path_helper import create_path_helper

# Create helper
path_helper = create_path_helper(dbutils)

# Print diagnostic info
path_helper.print_path_info()

# Use for application imports
app_path = path_helper.get_workspace_path('docker/app')
if app_path not in sys.path:
    sys.path.insert(0, app_path)

# Use for file operations
config_file = path_helper.get_physical_path('docker/config/config.dev.yaml')
with open(config_file, 'r') as f:
    config = yaml.safe_load(f)

# Use for DBFS operations
files = dbutils.fs.ls(path_helper.get_dbfs_path('docker/app'))
"""
