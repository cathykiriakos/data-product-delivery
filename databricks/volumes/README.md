# Databricks Unity Catalog Volumes - Sample Data

This directory contains sample CSV files that can be uploaded to Unity Catalog Volumes for testing and development purposes.

## Directory Structure

```
volumes/
├── app_data/
│   └── samples/              # Reference data CSVs
│       ├── ref_priority_levels.csv
│       ├── ref_status_types.csv
│       ├── ref_use_case_types.csv
│       └── ref_complexity_levels.csv
└── working_data/
    └── uploads/              # Sample use case data CSVs
        ├── use_case_master_sample.csv
        ├── use_case_requirements_sample.csv
        └── use_case_stakeholders_sample.csv
```

## Usage

### 1. Upload to Unity Catalog Volumes

Upload these sample files to your Unity Catalog volumes:

```python
# In a Databricks notebook
import shutil

# Copy sample reference data to app_data volume
dbutils.fs.cp(
    "file:/Workspace/Users/{username}/NiData/databricks/volumes/app_data/samples/",
    f"/Volumes/{catalog}/use_cases/app_data/samples/",
    recurse=True
)

# Copy sample working data to working_data volume
dbutils.fs.cp(
    "file:/Workspace/Users/{username}/NiData/databricks/volumes/working_data/uploads/",
    f"/Volumes/{catalog}/use_cases/working_data/uploads/",
    recurse=True
)
```

### 2. Load CSVs Using the Bulk Loader

```python
from databricks.app.csv_bulk_loader_databricks import DatabricksCSVBulkLoader

# Initialize the loader
loader = DatabricksCSVBulkLoader(config_path="/Workspace/Users/{username}/NiData/databricks/config/config.dev.yaml")

# Load reference data first (no FK dependencies)
loader.load_csv_to_table("ref_priority_levels", "samples/ref_priority_levels.csv")
loader.load_csv_to_table("ref_status_types", "samples/ref_status_types.csv")
loader.load_csv_to_table("ref_use_case_types", "samples/ref_use_case_types.csv")
loader.load_csv_to_table("ref_complexity_levels", "samples/ref_complexity_levels.csv")

# Load use case data (has FK dependencies on reference tables)
loader.load_csv_to_table("use_case_master", "uploads/use_case_master_sample.csv")
loader.load_csv_to_table("use_case_requirements", "uploads/use_case_requirements_sample.csv")
loader.load_csv_to_table("use_case_stakeholders", "uploads/use_case_stakeholders_sample.csv")

# Print load summary
loader.print_summary()
```

### 3. Streamlit App Integration

The CSV bulk loader also supports single-row operations for Streamlit app integration:

```python
# Insert a new use case
result = loader.insert_row("use_case_master", {
    "use_case_id": "UC-2026-006",
    "use_case_name": "New Analytics Project",
    "use_case_type_code": "ANALYTICS",  # FK validated
    "priority_code": "P2",               # FK validated
    "status_code": "DRAFT",              # FK validated
    "complexity_code": "MODERATE",       # FK validated
    "description": "New project description"
})

# Update an existing use case
result = loader.update_row(
    "use_case_master",
    "use_case_id",
    "UC-2026-006",
    {"status_code": "IN_REVIEW", "priority_code": "P1"}
)
```

## Sample Data Description

### Reference Tables (`app_data/samples/`)

| File | Description | Records |
|------|-------------|---------|
| `ref_priority_levels.csv` | Priority levels (P1-P5) with SLA days | 5 |
| `ref_status_types.csv` | Workflow statuses with transitions | 8 |
| `ref_use_case_types.csv` | Use case type categories | 8 |
| `ref_complexity_levels.csv` | Complexity levels with effort multipliers | 5 |

### Working Data (`working_data/uploads/`)

| File | Description | Records |
|------|-------------|---------|
| `use_case_master_sample.csv` | Sample use cases across various types | 5 |
| `use_case_requirements_sample.csv` | Requirements linked to use cases | 7 |
| `use_case_stakeholders_sample.csv` | Stakeholders for sample use cases | 8 |

## Notes

- **FK Validation**: The CSV bulk loader performs application-level foreign key validation since Unity Catalog PK/FK constraints are declarative (NOT ENFORCED).
- **Load Order**: Always load reference tables before tables that depend on them.
- **Error Handling**: Failed rows are logged with detailed error messages for troubleshooting.
