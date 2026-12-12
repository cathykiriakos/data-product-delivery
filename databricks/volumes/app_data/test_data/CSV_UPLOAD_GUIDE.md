# NiData CSV Upload Guide

## Overview

This guide documents the format requirements and best practices for uploading CSV files to the NiData Databricks catalog. Following these guidelines will prevent common data loading errors.

---

## General CSV Format Requirements

### File Encoding
- **Encoding**: UTF-8 (without BOM)
- **Line Endings**: Unix-style LF (`\n`) preferred; Windows CRLF (`\r\n`) accepted
- **No trailing blank lines**: Remove empty rows at end of file

### Header Row
- First row MUST contain column headers
- Headers are **case-insensitive** (matched to target table schema)
- Header names must match target table column names exactly

### Field Delimiters
- **Delimiter**: Comma (`,`)
- **Quote Character**: Double quote (`"`) for fields containing commas or quotes
- **Escape Character**: Double quote (`""`) to escape quotes within quoted fields

---

## Data Type Formatting Rules

### STRING / VARCHAR
```
column_name
Simple text value
"Text with, comma"
"Text with ""quotes"" inside"
```
- Empty string → NULL
- Whitespace is trimmed

### BOOLEAN
```
is_active
true
false
TRUE
FALSE
1
0
yes
no
```
**Accepted values**:
- TRUE: `true`, `TRUE`, `1`, `yes`, `YES`
- FALSE: `false`, `FALSE`, `0`, `no`, `NO`
- NULL: empty field

**Common Error**: Do NOT put boolean values in numeric columns (see Column Alignment below)

### INTEGER / BIGINT / LONG
```
record_count
100
0
-50
```
- Empty field → NULL
- No commas in large numbers (use `1000000` not `1,000,000`)
- No decimal points

### DECIMAL / NUMERIC
```
amount,precision_value,scale_value
125.50,,
1000.0000,,
```
**Important**: DECIMAL columns in table schemas have `precision` and `scale` attributes. When documenting DECIMAL columns in metadata CSVs:

| Column | max_length | precision_value | scale_value |
|--------|------------|-----------------|-------------|
| DECIMAL(18,2) | *(empty)* | 18 | 2 |
| VARCHAR(50) | 50 | *(empty)* | *(empty)* |

See **Column Alignment for DECIMAL Types** section below.

### DATE
```
effective_date
2025-01-15
2025-12-31
```
**Format**: `YYYY-MM-DD` (ISO 8601)
- Empty field → NULL
- Do NOT use: `MM/DD/YYYY`, `DD-MON-YYYY`, `01/15/2025`

### TIMESTAMP
```
created_at
2025-01-15T10:30:00
2025-01-15 14:30:00
```
**Formats accepted**:
- `YYYY-MM-DDTHH:MM:SS` (ISO 8601)
- `YYYY-MM-DD HH:MM:SS`
- Empty field → `current_timestamp()` for audit columns (`created_at`, `updated_at`)

---

## Column Alignment (Critical)

### The Problem

CSV files must have the correct number of fields per row, with empty fields represented by consecutive commas. **Missing commas cause all subsequent columns to shift**, resulting in type conversion errors.

### Column Alignment for DECIMAL Types

When working with column metadata tables (`source_columns`, `target_columns`), DECIMAL types require careful formatting:

**Incorrect** (missing empty `max_length`):
```csv
column_name,data_type,max_length,precision_value,scale_value,is_nullable,...
quantity,DECIMAL,18,4,false,false,...
```
Result: `18` goes into `max_length`, `4` into `precision_value`, and `false` into `scale_value`

**Correct** (empty `max_length` for DECIMAL):
```csv
column_name,data_type,max_length,precision_value,scale_value,is_nullable,...
quantity,DECIMAL,,18,4,false,...
```
Result: `max_length` is NULL, `18` goes into `precision_value`, `4` into `scale_value`

### Data Type to Column Mapping

| Data Type | max_length | precision_value | scale_value | Example |
|-----------|------------|-----------------|-------------|---------|
| VARCHAR(50) | 50 | *(empty)* | *(empty)* | `VARCHAR,50,,,` |
| TEXT | *(empty)* | *(empty)* | *(empty)* | `TEXT,,,,` |
| INT | *(empty)* | *(empty)* | *(empty)* | `INT,,,,` |
| BIGINT | *(empty)* | *(empty)* | *(empty)* | `BIGINT,,,,` |
| DECIMAL(18,2) | *(empty)* | 18 | 2 | `DECIMAL,,18,2,` |
| DECIMAL(5,2) | *(empty)* | 5 | 2 | `DECIMAL,,5,2,` |
| DATE | *(empty)* | *(empty)* | *(empty)* | `DATE,,,,` |
| TIMESTAMP | *(empty)* | *(empty)* | *(empty)* | `TIMESTAMP,,,,` |
| BOOLEAN | *(empty)* | *(empty)* | *(empty)* | `BOOLEAN,,,,` |

---

## Common Errors and Solutions

### Error: STRING cannot be cast to BIGINT
```
[CAST_INVALID_INPUT] The value 'true' of the type "STRING" cannot be cast to "BIGINT"
```

**Cause**: Column misalignment - a boolean value (`true`/`false`) is in a numeric column position

**Solution**: Check that DECIMAL rows have empty `max_length`:
```csv
# Wrong
amount,DECIMAL,18,2,true,false
# Correct
amount,DECIMAL,,18,2,true,false
```

### Error: DELTA_FAILED_TO_MERGE_FIELDS
```
Failed to merge fields ... and ... due to conflicting types
```

**Cause**: Spark inferred wrong data types from CSV values

**Solution**: The loader reads all fields as strings first, then casts to target schema. Ensure your values match expected formats.

### Error: FILE_NOT_FOUND
```
⚠️ table_name: FILE_NOT_FOUND
```

**Cause**: CSV file doesn't exist in expected location

**Solution**:
- Verify file is in `/Volumes/nidata_dev/use_cases/app_data/csv_uploads/`
- Check filename matches exactly (case-sensitive): `table_name.csv`

### Error: Row count mismatch
```
⚠️ source_columns: 85 rows (expected 90)
```

**Cause**: Some rows failed validation or parsing

**Solution**: Check for:
- Unescaped commas in text fields
- Unbalanced quotes
- Truncated rows

---

## Validation Checklist

Before uploading CSV files, verify:

- [ ] **Header row exists** with correct column names
- [ ] **Column count matches** on every row (count commas)
- [ ] **Empty fields** use consecutive commas (not spaces or `NULL`)
- [ ] **DECIMAL columns** have empty `max_length` with values in `precision_value`/`scale_value`
- [ ] **Boolean values** are lowercase: `true`, `false` (not `TRUE`, `True`)
- [ ] **Dates** use ISO format: `YYYY-MM-DD`
- [ ] **No trailing commas** at end of rows
- [ ] **No blank lines** at end of file
- [ ] **UTF-8 encoding** without BOM

### Quick Validation Command

Count fields per row (should be consistent):
```bash
awk -F',' '{print NF}' your_file.csv | sort | uniq -c
```

Expected output (all rows have same field count):
```
  90 13
   1 13  # header row
```

---

## Table-Specific Notes

### source_columns.csv

**Columns**: 13 fields
```
column_id,source_table_id,column_name,data_type,max_length,precision_value,scale_value,is_nullable,is_primary_key,is_foreign_key,default_value,column_description,sample_values
```

**Special handling**:
- `created_at` and `updated_at` are auto-populated if not in CSV
- DECIMAL types: leave `max_length` empty, put precision/scale in their columns
- Boolean columns: `is_nullable`, `is_primary_key`, `is_foreign_key`

**Example rows**:
```csv
SC-001,ST-001,trade_id,VARCHAR,20,,,false,true,false,,Trade identifier,TRD-001|TRD-002
SC-002,ST-001,amount,DECIMAL,,18,2,false,false,false,,Trade amount,1000.50|2500.00
SC-003,ST-001,is_active,BOOLEAN,,,,false,false,false,true,Active flag,true|false
```

### target_columns.csv

**Columns**: 12 fields
```
column_id,target_table_id,column_name,data_type,max_length,precision_value,scale_value,is_nullable,is_primary_key,default_value,column_description,business_definition
```

**Note**: No `is_foreign_key` column (different from source_columns)

### target_tables.csv

**Columns with JSON arrays**: `partition_columns`, `clustering_columns`, `table_properties`

**Format for JSON in CSV**:
```csv
partition_columns,clustering_columns,table_properties
"[""trade_date""]","[""counterparty_id""]","{""delta.enableChangeDataFeed"":""true""}"
```

**Rules for embedded JSON**:
- Wrap entire JSON in double quotes
- Escape internal double quotes by doubling them (`"` → `""`)
- Use `multiLine: true` option when parsing

### data_quality_rules.csv

**Columns with SQL**: `rule_sql`

The `rule_sql` column may contain complex SQL with commas and quotes:
```csv
rule_sql
"SELECT COUNT(*) FROM trades WHERE trade_id IS NULL"
"SELECT trade_id, COUNT(*) FROM trades GROUP BY trade_id HAVING COUNT(*) > 1"
```

---

## Upload Process

### Method 1: Single-Click Notebook (Recommended)

Use the `05_Reset_And_Load_Test_Data.py` notebook:

1. Upload CSV files to `/Volumes/nidata_dev/use_cases/app_data/csv_uploads/`
2. Open notebook in Databricks workspace
3. Set `CONFIRM_RESET = True`
4. Run All cells

The notebook:
- Truncates tables in reverse FK order
- Loads CSVs with proper type casting
- Reports success/failure per table
- Validates data after load

### Method 2: Manual Upload

1. Place CSV in volume: `/Volumes/nidata_dev/use_cases/app_data/csv_uploads/`
2. Load using SQL:
```sql
-- Read as strings, cast explicitly
CREATE OR REPLACE TEMP VIEW _tmp_source_columns AS
SELECT * FROM csv.`/Volumes/nidata_dev/use_cases/app_data/csv_uploads/source_columns.csv`;

INSERT INTO nidata_dev.use_cases.source_columns
SELECT
    column_id,
    source_table_id,
    column_name,
    data_type,
    CAST(NULLIF(max_length, '') AS INT),
    CAST(NULLIF(precision_value, '') AS INT),
    CAST(NULLIF(scale_value, '') AS INT),
    CASE LOWER(is_nullable) WHEN 'true' THEN true WHEN 'false' THEN false END,
    CASE LOWER(is_primary_key) WHEN 'true' THEN true WHEN 'false' THEN false END,
    CASE LOWER(is_foreign_key) WHEN 'true' THEN true WHEN 'false' THEN false END,
    NULLIF(default_value, ''),
    column_description,
    sample_values,
    current_timestamp(),
    current_timestamp()
FROM _tmp_source_columns;
```

---

## Load Order (FK Dependencies)

Tables must be loaded in this order to satisfy foreign key relationships:

| Phase | Tables |
|-------|--------|
| 1. Reference Data | ref_priority_levels, ref_status_types, ref_use_case_types, ref_complexity_levels, ref_dq_rule_types, ref_business_domains, ref_business_units, ref_implementation_types, ref_validation_rule_types |
| 2. Master Data | source_systems, use_case_master, data_implementation |
| 3. Junction Tables | use_case_implementation |
| 4. Requirements | functional_requirements, nonfunctional_requirements, stakeholders |
| 5. Schema Metadata | source_tables, source_columns, target_tables, target_columns |
| 6. Rules | data_quality_rules, transformation_rules |

---

## Support

For CSV upload issues:
1. Check this guide for format requirements
2. Validate CSV structure using the checklist above
3. Review error messages in notebook output
4. Contact NiData Platform Team if issues persist

**Document Version**: 1.0
**Last Updated**: 2026-02-04
