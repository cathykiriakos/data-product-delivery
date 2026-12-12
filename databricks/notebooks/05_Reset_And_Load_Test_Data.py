# Databricks notebook source
# MAGIC %md
# MAGIC # NiData - Reset & Load Test Data (Single-Click)
# MAGIC
# MAGIC ## Purpose
# MAGIC Complete database reset and load test data for the **Credit Risk Analyst** use case.
# MAGIC
# MAGIC ## When to Use
# MAGIC - ✅ Initial test environment setup
# MAGIC - ✅ Reset to known state for QA testing
# MAGIC - ❌ Production (will raise error)
# MAGIC - ❌ Adding to existing data
# MAGIC
# MAGIC ## ⚠️ WARNING: Deletes all existing data!

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

ENVIRONMENT = "dev"
CATALOG_NAME = f"nidata_{ENVIRONMENT}"
SCHEMA_NAME = "use_cases"

# Path where CSV files are located (already in csv_uploads)
CSV_PATH = f"/Volumes/{CATALOG_NAME}/{SCHEMA_NAME}/app_data/csv_uploads"

# Safety check
if ENVIRONMENT == "prod":
    raise ValueError("🛑 Cannot run against production!")

print(f"Catalog:  {CATALOG_NAME}")
print(f"Schema:   {SCHEMA_NAME}")
print(f"CSV Path: {CSV_PATH}")

spark.sql(f"USE CATALOG {CATALOG_NAME}")
spark.sql(f"USE SCHEMA {SCHEMA_NAME}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Confirm Reset

# COMMAND ----------

CONFIRM_RESET = True  # Change to True to proceed

if not CONFIRM_RESET:
    dbutils.notebook.exit("Reset not confirmed")
print("✅ Reset confirmed")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Table Load Order

# COMMAND ----------

# Tables in FK dependency order with expected row counts
TABLES = [
    ("ref_priority_levels", 5),
    ("ref_status_types", 8),
    ("ref_use_case_types", 8),
    ("ref_complexity_levels", 5),
    ("ref_dq_rule_types", 12),
    ("ref_business_domains", 10),
    ("ref_business_units", 8),
    ("ref_implementation_types", 5),
    ("ref_validation_rule_types", 6),
    ("source_systems", 4),
    ("use_case_master", 1),
    ("data_implementation", 3),
    ("use_case_implementation", 6),
    ("functional_requirements", 8),
    ("nonfunctional_requirements", 5),
    ("stakeholders", 6),
    ("source_tables", 15),
    ("source_columns", 90),
    ("target_tables", 5),
    ("target_columns", 49),
    ("data_quality_rules", 12),
    ("transformation_rules", 10),
]

print(f"📋 {len(TABLES)} tables to load")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Truncate All Tables

# COMMAND ----------

print("=" * 60)
print("TRUNCATING TABLES (reverse order)")
print("=" * 60)

for table_name, _ in reversed(TABLES):
    try:
        spark.sql(f"TRUNCATE TABLE {table_name}")
        print(f"  🗑️ {table_name}")
    except:
        print(f"  ⚠️ {table_name} - skipped")

print("=" * 60)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load Function with Type Casting
# MAGIC
# MAGIC Reads CSV as strings, then casts to match target table schema.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Debug Function (Optional)
# MAGIC
# MAGIC Run this cell to diagnose CSV structure issues for a specific table.

# COMMAND ----------

def debug_csv_structure(table_name, csv_path):
    """
    Debug helper to show CSV structure vs target table schema.
    Use this to diagnose column alignment issues.
    """
    csv_file = f"{csv_path}/{table_name}.csv"

    print("=" * 70)
    print(f"DEBUG: {table_name}")
    print("=" * 70)

    # Read CSV as strings
    df_raw = (spark.read
              .option("header", "true")
              .option("inferSchema", "false")
              .csv(csv_file))

    # Get target schema
    target_schema = spark.table(table_name).schema

    # Show CSV columns
    print("\n📄 CSV COLUMNS (in order):")
    for i, col in enumerate(df_raw.columns):
        print(f"  {i+1:2d}. {col}")

    # Show target schema
    print("\n🎯 TARGET TABLE SCHEMA (in order):")
    for i, field in enumerate(target_schema):
        print(f"  {i+1:2d}. {field.name:25s} -> {field.dataType}")

    # Show sample data for key columns
    print("\n📊 SAMPLE DATA (first 3 rows, key columns):")

    # For source_columns/target_columns, show the problematic columns
    if table_name == "source_columns":
        cols_to_show = ["column_id", "data_type", "max_length", "precision_value",
                        "scale_value", "is_nullable", "is_primary_key"]
    elif table_name == "target_columns":
        cols_to_show = ["column_id", "data_type", "max_length", "precision_value",
                        "scale_value", "is_nullable", "is_primary_key"]
    else:
        cols_to_show = df_raw.columns[:7]

    # Filter to columns that exist
    cols_to_show = [c for c in cols_to_show if c in df_raw.columns]

    df_raw.select(cols_to_show).show(3, truncate=False)

    # Check for DECIMAL rows specifically
    if "data_type" in df_raw.columns:
        print("\n🔍 DECIMAL ROWS (checking column alignment):")
        decimal_rows = df_raw.filter(F.col("data_type") == "DECIMAL")
        if decimal_rows.count() > 0:
            decimal_rows.select(cols_to_show).show(5, truncate=False)

            # Check if scale_value contains boolean strings (indicates misalignment)
            if "scale_value" in df_raw.columns:
                bad_rows = decimal_rows.filter(
                    F.lower(F.col("scale_value")).isin("true", "false")
                )
                if bad_rows.count() > 0:
                    print("⚠️  WARNING: scale_value contains boolean values!")
                    print("   This indicates column misalignment in DECIMAL rows.")
                    print("   DECIMAL rows should have: data_type,DECIMAL,,precision,scale,...")
                    print("   (empty max_length, then precision and scale as numbers)")
                else:
                    print("✅ DECIMAL rows appear correctly aligned")
        else:
            print("   No DECIMAL rows found")

    print("=" * 70)

# Uncomment to debug specific tables:
# debug_csv_structure("source_columns", CSV_PATH)
# debug_csv_structure("target_columns", CSV_PATH)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load Function with Type Casting
# MAGIC
# MAGIC Reads CSV as strings, then casts to match target table schema.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import *

def load_csv_with_schema(table_name, csv_path):
    """
    Load CSV file into Delta table with proper type casting.

    This handles:
    - Boolean: 'true'/'false' strings to BOOLEAN
    - Numeric: empty strings to NULL, then cast
    - Date/Timestamp: parse with proper format
    """
    csv_file = f"{csv_path}/{table_name}.csv"

    # Check if file exists
    try:
        dbutils.fs.ls(csv_file)
    except:
        return 0, "FILE_NOT_FOUND"

    # Read CSV as ALL STRINGS (no inference)
    # escape='"' handles JSON with escaped quotes like ""{""key"":""value""}""
    df_raw = (spark.read
              .option("header", "true")
              .option("inferSchema", "false")
              .option("escape", '"')
              .option("multiLine", "true")
              .csv(csv_file))

    if df_raw.count() == 0:
        return 0, "EMPTY_FILE"

    # Get target table schema
    target_schema = spark.table(table_name).schema
    csv_cols_lower = {c.lower(): c for c in df_raw.columns}

    # Build select expressions with proper casting
    select_exprs = []

    for field in target_schema:
        col_name = field.name
        col_type = field.dataType

        # Find matching CSV column (case-insensitive)
        csv_col = csv_cols_lower.get(col_name.lower())

        if csv_col:
            raw_col = F.col(csv_col)

            # Trim and handle empty strings
            trimmed = F.trim(raw_col)
            is_empty = (trimmed == "") | trimmed.isNull()

            # Type-specific casting
            if isinstance(col_type, BooleanType):
                # Boolean: Convert string to 1/0 then cast to boolean
                # This is more reliable than F.when() with mixed types
                bool_str = F.lower(trimmed)
                expr = (F.when(is_empty, F.lit(None))
                        .when(bool_str.isin("true", "1", "yes"), F.lit(1))
                        .when(bool_str.isin("false", "0", "no"), F.lit(0))
                        .otherwise(F.lit(None))).cast("boolean")

            elif isinstance(col_type, (IntegerType, LongType)):
                expr = F.when(is_empty, None).otherwise(trimmed.cast("long"))

            elif isinstance(col_type, (FloatType, DoubleType)):
                expr = F.when(is_empty, None).otherwise(trimmed.cast("double"))

            elif isinstance(col_type, DecimalType):
                expr = F.when(is_empty, None).otherwise(
                    trimmed.cast(f"decimal({col_type.precision},{col_type.scale})")
                )

            elif isinstance(col_type, DateType):
                expr = F.when(is_empty, None).otherwise(F.to_date(trimmed))

            elif isinstance(col_type, TimestampType):
                # For audit columns, use current_timestamp if empty
                if col_name.lower() in ("created_at", "updated_at"):
                    expr = F.when(is_empty, F.current_timestamp()).otherwise(F.to_timestamp(trimmed))
                else:
                    expr = F.when(is_empty, None).otherwise(F.to_timestamp(trimmed))

            else:
                # String types - just handle empty as null
                expr = F.when(is_empty, None).otherwise(trimmed)

            select_exprs.append(expr.alias(col_name))

        # Handle missing columns
        elif col_name.lower() in ("created_at", "updated_at"):
            select_exprs.append(F.current_timestamp().alias(col_name))
        else:
            # Column not in CSV - add as NULL with correct type
            null_expr = F.lit(None)
            if isinstance(col_type, StringType):
                null_expr = null_expr.cast("string")
            elif isinstance(col_type, BooleanType):
                null_expr = null_expr.cast("boolean")
            elif isinstance(col_type, IntegerType):
                null_expr = null_expr.cast("int")
            elif isinstance(col_type, LongType):
                null_expr = null_expr.cast("long")
            elif isinstance(col_type, DoubleType):
                null_expr = null_expr.cast("double")
            elif isinstance(col_type, DecimalType):
                null_expr = null_expr.cast(f"decimal({col_type.precision},{col_type.scale})")
            elif isinstance(col_type, DateType):
                null_expr = null_expr.cast("date")
            elif isinstance(col_type, TimestampType):
                null_expr = null_expr.cast("timestamp")
            select_exprs.append(null_expr.alias(col_name))

    # Apply transformations
    df_typed = df_raw.select(select_exprs)

    # Create temp view and use SQL INSERT (more reliable than insertInto)
    temp_view = f"_tmp_{table_name}"
    df_typed.createOrReplaceTempView(temp_view)

    # Build column list for INSERT
    col_list = ", ".join([f.name for f in target_schema])

    # Use SQL INSERT which handles types more reliably
    spark.sql(f"""
        INSERT INTO {CATALOG_NAME}.{SCHEMA_NAME}.{table_name} ({col_list})
        SELECT {col_list} FROM {temp_view}
    """)

    # Get final count
    count = spark.sql(f"SELECT COUNT(*) as c FROM {table_name}").collect()[0]["c"]
    return count, "OK"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load All Tables

# COMMAND ----------

print("=" * 60)
print("LOADING CSV FILES")
print("=" * 60)

results = []
for table_name, expected in TABLES:
    try:
        count, status = load_csv_with_schema(table_name, CSV_PATH)

        if status == "OK":
            icon = "✅" if count == expected else "⚠️"
            print(f"{icon} {table_name}: {count} rows (expected {expected})")
        else:
            print(f"⚠️ {table_name}: {status}")
            count = 0

        results.append({
            "table": table_name,
            "expected": expected,
            "loaded": count,
            "status": status
        })

    except Exception as e:
        err_msg = str(e)[:80]
        print(f"❌ {table_name}: {err_msg}")

        # Auto-debug on CAST errors to help diagnose column alignment
        if "CAST_INVALID_INPUT" in str(e):
            print(f"\n🔍 Auto-debugging {table_name}...")
            try:
                debug_csv_structure(table_name, CSV_PATH)
            except Exception as debug_err:
                print(f"   Debug failed: {debug_err}")

        results.append({
            "table": table_name,
            "expected": expected,
            "loaded": 0,
            "status": f"ERROR: {err_msg}"
        })

print("=" * 60)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

success = sum(1 for r in results if r["status"] == "OK")
total = len(results)
total_rows = sum(r["loaded"] for r in results)

print("=" * 60)
print("LOAD SUMMARY")
print("=" * 60)
print(f"Tables loaded:  {success}/{total}")
print(f"Total rows:     {total_rows}")
print("=" * 60)

# Show failures
failures = [r for r in results if r["status"] != "OK"]
if failures:
    print("\n⚠️ Tables with issues:")
    for r in failures:
        print(f"  - {r['table']}: {r['status']}")
else:
    print("\n🎉 All tables loaded successfully!")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Verify Key Data

# COMMAND ----------

print("=" * 60)
print("DATA VERIFICATION")
print("=" * 60)

# Use case exists
try:
    uc = spark.sql("SELECT use_case_name FROM use_case_master LIMIT 1").collect()
    print(f"✅ Use Case: {uc[0]['use_case_name'] if uc else 'None'}")
except:
    print("❌ use_case_master check failed")

# Source systems
try:
    cnt = spark.sql("SELECT COUNT(*) as c FROM source_systems").collect()[0]["c"]
    print(f"✅ Source Systems: {cnt}")
except:
    print("❌ source_systems check failed")

# Mappings
try:
    cnt = spark.sql("SELECT COUNT(*) as c FROM use_case_implementation").collect()[0]["c"]
    print(f"✅ Implementation Mappings: {cnt}")
except:
    print("❌ use_case_implementation check failed")

# DQ Rules
try:
    cnt = spark.sql("SELECT COUNT(*) as c FROM data_quality_rules").collect()[0]["c"]
    print(f"✅ Data Quality Rules: {cnt}")
except:
    print("❌ data_quality_rules check failed")

print("=" * 60)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Done!
# MAGIC
# MAGIC The test database has been reset and loaded with Credit Risk use case data.
