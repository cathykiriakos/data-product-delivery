# Managing Reference Data in NiData

> **Out of date since slice U6.** The `ref_*` tables and the migration script this guide
> describes no longer exist. Pick lists now live in one table, `nidata.reference_value`, and are
> seeded from `reference_data` in `docker/config/config.yaml` when a list is empty. To change a
> list before first start, edit that file. After first start, edit the unit list on the Units screen of the web app,
> and this guide is rewritten with it.

This guide explains how to manage reference data in the NiData platform, with a focus on customizing business domains and other configurable values.

## Table of Contents

- [Overview](#overview)
- [Business Domains](#business-domains)
  - [Using the Admin UI](#using-the-admin-ui)
  - [Using SQL](#using-sql)
  - [Via CSV Upload](#via-csv-upload)
- [Other Reference Tables](#other-reference-tables)
- [Best Practices](#best-practices)
- [Migration Guide](#migration-guide)

---

## Overview

NiData uses **reference tables** to maintain configurable dropdown values and lookup data. This design allows administrators to customize the platform for their organization without modifying code.

### Key Reference Tables

| Table Name | Purpose | User-Customizable |
|------------|---------|-------------------|
| `ref_business_domains` | Business domain categories | ✅ Yes |
| `ref_priority_levels` | Priority levels for use cases | ⚠️ Modify with caution |
| `ref_status_types` | Workflow status values | ⚠️ Modify with caution |
| `ref_use_case_types` | Types of use cases | ✅ Yes |
| `ref_complexity_levels` | Complexity ratings | ⚠️ Modify with caution |
| `ref_dq_rule_types` | Data quality rule categories | ✅ Yes |

---

## Business Domains

Business domains categorize use cases by organizational area (e.g., Sales, Finance, IT). NiData provides default domains but allows full customization.

### Default Business Domains

The following domains are pre-configured:

| Code | Name | Category | Description |
|------|------|----------|-------------|
| `SALES` | Sales | REVENUE | Sales and revenue generation activities |
| `MARKETING` | Marketing | REVENUE | Marketing campaigns and customer acquisition |
| `FINANCE` | Finance | CORPORATE | Financial planning, accounting, and reporting |
| `RISK` | Risk | CORPORATE | Risk management and compliance |
| `OPERATIONS` | Operations | OPERATIONAL | Business operations and process management |
| `CUSTOMER_SVC` | Customer Service | OPERATIONAL | Customer support and service management |
| `HR` | Human Resources | CORPORATE | HR, talent management, and employee services |
| `IT` | Information Technology | CORPORATE | IT infrastructure and technology services |
| `PRODUCT` | Product | OPERATIONAL | Product development and management |
| `DATA_ANALYTICS` | Data & Analytics | CORPORATE | Data science, analytics, and business intelligence |
| `SUPPLY_CHAIN` | Supply Chain | OPERATIONAL | Supply chain and logistics |

**System domains** (marked with `is_system = TRUE`) cannot be deleted but can be deactivated.

---

## Using the Admin UI

The easiest way to manage business domains is through the Streamlit Admin UI.

### Accessing Admin Settings

1. Open the NiData Streamlit app
2. Click **"⚙️ Admin Settings"** in the sidebar
3. Navigate to the **"Business Domains"** tab

### Adding a Custom Business Domain

1. Click **"➕ Add New Business Domain"** to expand the form
2. Fill in the required fields:
   - **Domain Code**: Unique identifier (e.g., `LEGAL`, `COMPLIANCE`)
     - Use UPPERCASE letters and underscores
     - Maximum 20 characters
   - **Domain Name**: Display name (e.g., `Legal`, `Compliance`)
   - **Category**: Optional grouping (e.g., `CORPORATE`, `OPERATIONAL`, `CUSTOM`)
   - **Sort Order**: Display order in dropdowns (lower numbers appear first)
   - **Description**: Optional explanation of the domain
3. Click **"Add Domain"**

### Editing Business Domains

- **Activating/Deactivating**: Use the "Active" checkbox next to each domain
  - Inactive domains are hidden from dropdowns but preserved in the database
- **Deleting**: Click the 🗑️ Delete button (only for custom domains)
  - Domains in use cannot be deleted; deactivate them instead

### Example: Adding "Legal" Domain

```text
Domain Code: LEGAL
Domain Name: Legal
Category: CORPORATE
Sort Order: 50
Description: Legal affairs, contracts, and regulatory compliance
```

---

## Using SQL

For bulk operations or automation, you can manage reference data directly via SQL.

### Adding a Business Domain (PostgreSQL)

```sql
INSERT INTO ref_business_domains (
    domain_code,
    domain_name,
    domain_category,
    description,
    is_active,
    sort_order,
    is_system,
    created_by
) VALUES (
    'LEGAL',
    'Legal',
    'CORPORATE',
    'Legal affairs, contracts, and regulatory compliance',
    TRUE,
    50,
    FALSE,
    'ADMIN'
);
```

### Adding a Business Domain (Databricks / Unity Catalog)

```sql
INSERT INTO nidata_prod.use_cases.ref_business_domains (
    domain_code,
    domain_name,
    domain_category,
    description,
    is_active,
    sort_order,
    is_system,
    created_by
) VALUES (
    'LEGAL',
    'Legal',
    'CORPORATE',
    'Legal affairs, contracts, and regulatory compliance',
    TRUE,
    50,
    FALSE,
    'ADMIN'
);
```

### Updating a Business Domain

```sql
UPDATE ref_business_domains
SET
    domain_name = 'Legal & Compliance',
    description = 'Legal affairs, contracts, and regulatory compliance',
    updated_at = CURRENT_TIMESTAMP,
    updated_by = 'ADMIN'
WHERE domain_code = 'LEGAL';
```

### Deactivating a Business Domain

```sql
UPDATE ref_business_domains
SET
    is_active = FALSE,
    updated_at = CURRENT_TIMESTAMP,
    updated_by = 'ADMIN'
WHERE domain_code = 'LEGAL';
```

### Deleting a Business Domain

⚠️ **WARNING**: Only delete domains that are NOT in use.

```sql
-- First, check if the domain is in use
SELECT COUNT(*) as use_cases_using_domain
FROM use_case_master
WHERE business_domain_code = 'LEGAL';

-- If the count is 0, safe to delete
DELETE FROM ref_business_domains
WHERE domain_code = 'LEGAL'
AND is_system = FALSE;  -- Prevent deletion of system domains
```

### Bulk Insert from CSV Data

```sql
-- Example: Add multiple domains at once
INSERT INTO ref_business_domains (domain_code, domain_name, domain_category, description, is_active, sort_order, is_system, created_by)
VALUES
    ('LEGAL', 'Legal', 'CORPORATE', 'Legal affairs and compliance', TRUE, 50, FALSE, 'ADMIN'),
    ('COMPLIANCE', 'Compliance', 'CORPORATE', 'Regulatory compliance and auditing', TRUE, 51, FALSE, 'ADMIN'),
    ('SECURITY', 'Security', 'CORPORATE', 'Information security and cybersecurity', TRUE, 52, FALSE, 'ADMIN')
ON CONFLICT (domain_code) DO NOTHING;
```

---

## Via CSV Upload

For organizations that prefer file-based configuration, you can prepare a CSV file and load it using SQL or the CSV bulk loader.

### CSV Format

Create a file named `ref_business_domains.csv`:

```csv
domain_code,domain_name,domain_category,description,is_active,sort_order,is_system,created_by
LEGAL,Legal,CORPORATE,Legal affairs and compliance,TRUE,50,FALSE,ADMIN
COMPLIANCE,Compliance,CORPORATE,Regulatory compliance and auditing,TRUE,51,FALSE,ADMIN
SECURITY,Security,CORPORATE,Information security and cybersecurity,TRUE,52,FALSE,ADMIN
```

### Loading via SQL (PostgreSQL)

```sql
COPY ref_business_domains (domain_code, domain_name, domain_category, description, is_active, sort_order, is_system, created_by)
FROM '/path/to/ref_business_domains.csv'
DELIMITER ','
CSV HEADER;
```

### Loading via Databricks

```python
from pyspark.sql import SparkSession

spark = SparkSession.builder.getOrCreate()

# Read CSV
df = spark.read.format("csv") \
    .option("header", "true") \
    .option("inferSchema", "true") \
    .load("/Volumes/nidata_prod/use_cases/app_data/ref_business_domains.csv")

# Write to table (append mode to avoid overwriting system domains)
df.write.format("delta") \
    .mode("append") \
    .option("mergeSchema", "true") \
    .saveAsTable("nidata_prod.use_cases.ref_business_domains")
```

---

## Other Reference Tables

While business domains are the most commonly customized, you can also manage other reference tables using similar approaches.

### Use Case Types

Add custom use case types:

```sql
INSERT INTO ref_use_case_types (
    type_code, type_name, type_category, description,
    complexity_weight, avg_duration_days, display_icon
) VALUES (
    'MASTER_DATA', 'Master Data Management', 'GOVERNANCE',
    'Master data creation and management',
    2.0, 45, '📇'
);
```

### Data Quality Rule Types

Add custom DQ rule types:

```sql
INSERT INTO ref_dq_rule_types (
    rule_type_code, rule_type_name, rule_category, description
) VALUES (
    'DOMAIN_CHECK', 'Domain Value Check', 'VALIDITY',
    'Verify values belong to allowed domain'
);
```

---

## Best Practices

### Naming Conventions

- **Domain Codes**: Use UPPERCASE with underscores (e.g., `CUSTOMER_SVC`, `DATA_ANALYTICS`)
- **Domain Names**: Use proper capitalization (e.g., `Customer Service`, `Data & Analytics`)
- **Categories**: Standardize on a few categories (e.g., `CORPORATE`, `OPERATIONAL`, `REVENUE`, `CUSTOM`)

### Sort Order Guidelines

- **System domains**: 1-99
- **Custom domains**: 100+
- **Leave gaps** for future insertions (e.g., 10, 20, 30 instead of 1, 2, 3)

### Change Management

1. **Test in DEV first**: Add custom domains to your development environment before production
2. **Document changes**: Keep a changelog of custom domains added
3. **Communicate**: Notify users when new domains are added
4. **Backup**: Export reference data before major changes

### Performance

- **Caching**: The Streamlit app caches reference data for performance
- **Refresh cache**: The app automatically refreshes when domains are added/updated
- **Indexing**: The migration script creates indexes for optimal performance

---

## Migration Guide

If you're upgrading from a version that used YAML configuration for business domains, follow these steps:

### Step 1: Backup Your Data

```sql
-- Backup existing use cases
CREATE TABLE use_case_master_backup AS
SELECT * FROM use_case_master;
```

### Step 2: Run the Migration Script

```bash
# For Docker deployment
docker exec -i nidata-postgres psql -U nidata -d nidata < docker/docker/migration_add_business_domains.sql

# For Databricks deployment
# Upload the migration script and run via SQL Editor or notebook
```

### Step 3: Verify the Migration

```sql
-- Check that domains were created
SELECT * FROM ref_business_domains ORDER BY sort_order;

-- Check that use cases were migrated
SELECT
    use_case_id,
    business_domain,  -- Old column (may still exist)
    business_domain_code  -- New column
FROM use_case_master
LIMIT 10;

-- Check for unmigrated records
SELECT COUNT(*) as unmigrated_count
FROM use_case_master
WHERE business_domain IS NOT NULL
AND business_domain_code IS NULL;
```

### Step 4: (Optional) Drop Old Column

⚠️ **Only after confirming all data is migrated and the application is working correctly:**

```sql
ALTER TABLE use_case_master DROP COLUMN IF EXISTS business_domain;
ALTER TABLE report_catalog DROP COLUMN IF EXISTS business_domain;
```

---

## Troubleshooting

### Issue: Business Domain Dropdown is Empty

**Cause**: Database connection issue or no active domains

**Solution**:
1. Check database connectivity
2. Verify domains exist: `SELECT * FROM ref_business_domains WHERE is_active = TRUE;`
3. Check application logs for errors

### Issue: Custom Domain Not Appearing in Dropdown

**Cause**: Domain is inactive or cache not refreshed

**Solution**:
1. Verify `is_active = TRUE` in database
2. Refresh the Streamlit app (F5)
3. Clear session state via "Clear Form" button

### Issue: Cannot Delete Custom Domain

**Cause**: Domain is in use by existing use cases

**Solution**:
1. Check usage: `SELECT COUNT(*) FROM use_case_master WHERE business_domain_code = 'YOUR_CODE';`
2. Either:
   - Reassign use cases to a different domain
   - Deactivate the domain instead of deleting it

---

## Support

For additional help:
- Check the [main README](README.md)
- Review [deployment guides](docker/README.md) or [Databricks guide](databricks/README.md)
- Contact your platform administrator
- Submit an issue on GitHub

---

**Last Updated**: 2026-01-07
**Version**: 2.1.0
