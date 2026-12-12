# NiData Databricks - Quick Start Guide

Get NiData running on Databricks in 5 minutes!

## Step 1: Add Git Repository to Databricks (2 minutes)

1. Open your Databricks workspace
2. Click **Repos** in the left sidebar
3. Click **"Add Repo"**
4. Enter:
   - **Git URL**: `https://github.com/cathykiriakos/NiData`
   - **Branch**: `claude/fix-databricks-git-folder-A5kVz`
5. Click **"Create Repo"**

✅ **Done!** The repository is now in: `/Repos/<your-username>/NiData`

## Step 2: Run Getting Started Notebook (1 minute)

1. Navigate to: `/Repos/<your-username>/NiData/databricks/notebooks/`
2. Open: **00_Getting_Started.py**
3. Attach to a cluster (or create one)
4. Run all cells

✅ **Done!** Environment verified.

## Step 3: Deploy Schema (2 minutes)

1. Open: **01_Deploy_Schema.py**
2. Run all cells
3. Wait for deployment to complete

✅ **Done!** Database schema deployed with 26+ tables.

## You're Done! 🎉

Your NiData instance is ready to use!

### Next Steps (Optional)

- **Load data**: Run `02_Load_CSV_Data.py` to upload CSV files
- **Test deployment**: Run `03_Test_Application.py` to verify everything works
- **Deploy web UI**: Create a Streamlit App pointing to `/docker/app/streamlit_app.py`
- **Schedule workflows**: Import `/databricks/workflows/nidata_etl_workflow.json`

## Troubleshooting

### Can't find the repository?

- Make sure you clicked **Repos** (not Workspace → Users)
- The path should be `/Repos/<your-username>/NiData`, not `/Users/<your-username>/NiData`

### Import errors in notebooks?

- The notebooks auto-detect the repository path
- If issues persist, verify the files exist in `/Repos/<your-username>/NiData/docker/app/`

### Unity Catalog not available?

- This is normal for Community Edition
- Tables will be created in the default Hive metastore instead
- Everything will still work!

### Permission errors?

- Contact your workspace admin to grant CREATE SCHEMA permissions
- Or use an existing catalog/schema you have access to

## Need Help?

- See full documentation: [databricks/README.md](README.md)
- Detailed deployment guide: [databricks/DATABRICKS_DEPLOYMENT.md](DATABRICKS_DEPLOYMENT.md)
- Testing guide: [shared/docs/TESTING_GUIDE_DATABRICKS.md](../shared/docs/TESTING_GUIDE_DATABRICKS.md)
