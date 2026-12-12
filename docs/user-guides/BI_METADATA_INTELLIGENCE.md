# BI Metadata Intelligence Guide

Complete guide for integrating Tableau and Power BI metadata extraction with NiData.

---

## Overview

NiData's BI Metadata Intelligence module enables automated extraction of business logic and metadata from enterprise BI platforms. This includes:

- **Calculated Fields**: Tableau LOD expressions, Power BI DAX measures
- **Data Sources**: Connection details, database mappings
- **Visualizations**: Charts, dashboards, report structures
- **Lineage**: Source-to-visualization data flow
- **Business Rules**: Embedded logic in BI calculations

---

## Supported Platforms

| Platform | Extraction Methods | Metadata Types |
|----------|-------------------|----------------|
| **Tableau** | PostgreSQL (8060), REST API, TWB/TWBX files | Calculated fields, datasources, workbooks, views |
| **Power BI** | XMLA endpoint, Azure SQL, REST API | DAX measures, tables, relationships, datasets |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    BI METADATA DISCOVERY                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────┐  ┌──────────────────┐  ┌────────────────┐│
│  │   File Parsing   │  │ Database Connect │  │   REST API     ││
│  │   TWB/TWBX       │  │ Tableau PG 8060  │  │   Tableau      ││
│  │   PBIX metadata  │  │ Power BI XMLA    │  │   Power BI     ││
│  └────────┬─────────┘  └────────┬─────────┘  └───────┬────────┘│
│           │                     │                     │         │
│           └─────────────────────┼─────────────────────┘         │
│                                 │                               │
│                    ┌────────────▼────────────┐                  │
│                    │  BIMetadataDiscovery    │                  │
│                    │      Service            │                  │
│                    └────────────┬────────────┘                  │
│                                 │                               │
└─────────────────────────────────┼───────────────────────────────┘
                                  │
                    ┌─────────────▼─────────────┐
                    │     Common BIWorkbook     │
                    │        Format             │
                    └─────────────┬─────────────┘
                                  │
         ┌────────────────────────┼────────────────────────┐
         │                        │                        │
┌────────▼────────┐    ┌──────────▼──────────┐  ┌─────────▼─────────┐
│  Knowledge      │    │   Enhanced AI       │  │  Gold Layer       │
│  Graph Layer    │    │   Agents            │  │  Reconciliation   │
└─────────────────┘    └─────────────────────┘  └───────────────────┘
```

---

## Tableau Integration

### Method 1: PostgreSQL Direct Connection (Recommended)

Tableau Server maintains an internal PostgreSQL repository containing all metadata.

**Connection Details:**
- **Port**: 8060 (default)
- **Database**: workgroup
- **Tables**: `_workbooks`, `_datasources`, `_customizable_fields`, `_views`

**Setup Steps:**

1. **Enable readonly user on Tableau Server:**
   ```sql
   -- Run on Tableau Server PostgreSQL
   CREATE USER readonly WITH PASSWORD 'secure_password';
   GRANT CONNECT ON DATABASE workgroup TO readonly;
   GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly;
   ```

2. **Configure firewall** to allow connections on port 8060

3. **Configure NiData:**
   ```python
   from bi_database_connectors import TableauPostgresConnector

   connector = TableauPostgresConnector(
       host="tableau-server.company.com",
       port=8060,
       database="workgroup",
       username="readonly",
       password="secure_password"
   )

   # Extract all metadata
   metadata = connector.extract_full_metadata()
   ```

**Extracted Data:**

| Table | Description |
|-------|-------------|
| `_workbooks` | Workbook metadata, owners, projects |
| `_datasources` | Data source configurations |
| `_customizable_fields` | Calculated fields with LOD expressions |
| `_views` | Dashboard and view definitions |

### Method 2: REST API

Use the Tableau Server REST API for metadata extraction.

```python
from tableau_integration import TableauIntegration

integration = TableauIntegration(
    config_path="config.yaml",
    environment="prod"
)

# Extract via REST API
workbooks = integration.extract_workbooks()
datasources = integration.extract_datasources()
```

### Method 3: File Parsing

Parse TWB/TWBX files directly.

```python
from bi_parser_utility import BIParserUtility

parser = BIParserUtility()
workbook = parser.parse_tableau_workbook("/path/to/workbook.twbx")

# Access extracted data
for field in workbook.calculated_fields:
    print(f"{field.name}: {field.formula}")
    print(f"  Type: {field.calculation_type}")  # LOD_FIXED, LOD_INCLUDE, etc.
```

---

## Power BI Integration

### Method 1: XMLA Endpoint (Premium/PPU Required)

Connect to Power BI datasets via XMLA endpoint.

**Prerequisites:**
- Power BI Premium or Premium Per User (PPU) workspace
- XMLA endpoint enabled in workspace settings
- Service principal with appropriate permissions

**Setup Steps:**

1. **Enable XMLA endpoint:**
   - Go to Power BI Admin Portal
   - Settings → Premium per user → Dataset workload settings
   - Enable "XMLA Endpoint"

2. **Create service principal:**
   ```powershell
   # Azure AD App Registration
   $app = New-AzADApplication -DisplayName "NiData BI Integration"
   $sp = New-AzADServicePrincipal -ApplicationId $app.AppId
   ```

3. **Grant workspace access:**
   ```powershell
   Add-PowerBIWorkspaceUser -Id <workspace-id> -AccessRight Admin -PrincipalType App -Identifier <app-id>
   ```

4. **Configure NiData:**
   ```python
   from bi_database_connectors import PowerBIXMLAConnector

   connector = PowerBIXMLAConnector(
       workspace_connection_string="powerbi://api.powerbi.com/v1.0/myorg/WorkspaceName",
       dataset_name="Sales Analytics",
       client_id="your_client_id",
       client_secret="your_client_secret",
       tenant_id="your_tenant_id"
   )

   # Extract DAX measures
   measures = connector.extract_dax_measures()
   ```

**DMV Queries Used:**

| DMV | Purpose |
|-----|---------|
| `MDSCHEMA_MEASURES` | Extract DAX measures |
| `MDSCHEMA_DIMENSIONS` | Extract tables and columns |
| `MDSCHEMA_HIERARCHIES` | Extract hierarchies |
| `TMSCHEMA_RELATIONSHIPS` | Extract table relationships |

### Method 2: Azure SQL

If Power BI metadata is stored in Azure SQL:

```python
from bi_database_connectors import PowerBIAzureSQLConnector

connector = PowerBIAzureSQLConnector(
    server="server.database.windows.net",
    database="powerbi_metadata",
    username="reader",
    password="password"
)

metadata = connector.extract_metadata()
```

---

## LOD Expression Parsing

Tableau Level of Detail (LOD) expressions are parsed and categorized:

| Type | Pattern | Example |
|------|---------|---------|
| **FIXED** | `{FIXED [dim] : AGG(measure)}` | `{FIXED [Region] : SUM([Sales])}` |
| **INCLUDE** | `{INCLUDE [dim] : AGG(measure)}` | `{INCLUDE [Product] : AVG([Price])}` |
| **EXCLUDE** | `{EXCLUDE [dim] : AGG(measure)}` | `{EXCLUDE [Date] : COUNT([Orders])}` |
| **TABLE** | Table calculations | `RUNNING_SUM(SUM([Sales]))` |
| **ROW** | Row-level calculations | `[Price] * [Quantity]` |

**Example Output:**

```python
{
    "field_id": "CF_12345",
    "name": "Regional Average Sales",
    "formula": "{FIXED [Region] : AVG([Sales])}",
    "calculation_type": "LOD_FIXED",
    "referenced_fields": ["Region", "Sales"],
    "aggregation": "AVG"
}
```

---

## DAX Measure Parsing

Power BI DAX measures are extracted with dependencies:

```python
{
    "measure_id": "M_001",
    "name": "Total Revenue",
    "expression": "SUM(Sales[Amount])",
    "table": "Measures",
    "dependencies": ["Sales[Amount]"],
    "is_hidden": false,
    "format_string": "$#,##0.00"
}
```

---

## Knowledge Graph Integration

BI metadata is loaded into the knowledge graph for lineage and impact analysis.

### Node Types

| Node Type | Description |
|-----------|-------------|
| `TABLE` | Database tables |
| `COLUMN` | Table columns |
| `DATA_SOURCE` | BI data sources |
| `CALCULATED_FIELD` | Calculated fields/measures |
| `VISUALIZATION` | Charts and dashboards |
| `REPORT` | BI reports/workbooks |

### Edge Types

| Edge Type | Description |
|-----------|-------------|
| `CONTAINS` | Parent contains child |
| `REFERENCES` | References another entity |
| `DERIVED_FROM` | Calculated from source |
| `VISUALIZES` | Visualization uses data |
| `FILTERS` | Filter relationship |
| `IMPACTS` | Change impact relationship |

### Multi-Hop Impact Analysis

```python
from graph_query_layer import GraphQueryLayer, ChangeType

graph = GraphQueryLayer(connection_string)

# Assess impact of changing a column
impact = graph.assess_impact(
    node_id="COL_customer_id",
    change_type=ChangeType.SCHEMA_CHANGE,
    max_hops=5
)

print(f"Affected calculated fields: {impact.affected_calculated_fields}")
print(f"Affected reports: {impact.affected_reports}")
print(f"Risk score: {impact.risk_score}")
```

---

## PII Detection

The enhanced Quality Validator agent includes automated PII detection.

### Supported PII Types

| PII Type | Detection Patterns |
|----------|-------------------|
| SSN | `ssn`, `social_security`, `\d{3}-\d{2}-\d{4}` |
| Email | `email`, `e_mail`, `.*@.*\..*` |
| Phone | `phone`, `mobile`, `cell`, `\d{10}` |
| Credit Card | `card_number`, `cc_num`, `\d{16}` |
| Bank Account | `bank_account`, `account_num`, `routing` |
| IP Address | `ip_address`, `\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}` |
| Date of Birth | `dob`, `birth_date`, `birthdate` |

### Masking Strategies

| Strategy | Description | Example |
|----------|-------------|---------|
| `HASH` | SHA-256 hash | `a1b2c3d4e5...` |
| `TRUNCATE` | Partial masking | `***-**-6789` |
| `REDACT` | Full replacement | `[REDACTED]` |
| `TOKENIZE` | Token replacement | `TOK_a1b2c3` |
| `ENCRYPT` | AES encryption | `encrypted_blob` |
| `GENERALIZE` | Generalization | `1990-01-01` |

### Configuration

```yaml
pii_detection:
  enabled: true
  auto_mask: true
  default_strategy: HASH
  field_overrides:
    email: TOKENIZE
    ssn: REDACT
    credit_card: TOKENIZE
  custom_patterns:
    employee_id: ['emp_id', 'employee_number']
```

---

## Gold Layer Reconciliation

Automated testing between BI report calculations and source data.

### How It Works

1. **Extract BI calculated fields** from Tableau/Power BI
2. **Generate equivalent SQL** for each calculation
3. **Compare results** between BI report and Gold Layer
4. **Report discrepancies** with severity levels

### Example

```python
from bi_enhanced_agents import EnhancedTestCaseGenerator

generator = EnhancedTestCaseGenerator(config)

# Generate reconciliation tests
tests = generator.generate_gold_layer_reconciliation_tests(
    bi_workbook=tableau_metadata,
    gold_layer_schema="nidata_prod.gold"
)

for test in tests:
    print(f"Test: {test.name}")
    print(f"  BI Expression: {test.bi_expression}")
    print(f"  SQL Equivalent: {test.sql_equivalent}")
    print(f"  Tolerance: {test.tolerance}")
```

---

## Configuration Reference

### Complete Configuration Example

```yaml
bi_metadata:
  enabled: true

  # Tableau Configuration
  tableau:
    connection_method: "hybrid"  # postgres, rest_api, hybrid

    postgres:
      host: "tableau-server.company.com"
      port: 8060
      database: "workgroup"
      username: "readonly"
      password_secret: "tableau-pg-password"  # Databricks secret

    rest_api:
      server_url: "https://tableau.company.com"
      site_id: "default"
      api_version: "3.19"
      username_secret: "tableau-api-user"
      password_secret: "tableau-api-password"

    extraction:
      extract_workbooks: true
      extract_datasources: true
      extract_calculated_fields: true
      extract_visualizations: true
      include_usage_stats: true

  # Power BI Configuration
  powerbi:
    connection_method: "xmla"  # xmla, azure_sql, rest_api

    xmla:
      workspace_connection_secret: "powerbi-workspace-connection"
      client_id_secret: "powerbi-client-id"
      client_secret_secret: "powerbi-client-secret"
      tenant_id: "your-tenant-id"
      datasets:
        - "Sales Analytics"
        - "Finance Dashboard"

    extraction:
      extract_dax_measures: true
      extract_tables: true
      extract_relationships: true
      extract_hierarchies: true

  # PII Detection
  pii_detection:
    enabled: true
    auto_mask: true
    default_strategy: "HASH"
    scan_calculated_fields: true
    scan_column_names: true
    field_overrides:
      email: "TOKENIZE"
      ssn: "REDACT"
      credit_card: "TOKENIZE"
    custom_patterns:
      employee_id: ['emp_id', 'employee_number', 'staff_id']

  # Knowledge Graph
  graph:
    enabled: true
    connection_string: "postgresql://localhost/nidata"
    max_traversal_hops: 5
    cache_enabled: true
    cache_ttl_minutes: 60

  # Gold Layer Reconciliation
  reconciliation:
    enabled: true
    gold_layer_schema: "nidata_prod.gold"
    tolerance_percentage: 0.01
    sample_size: 10000
```

---

## Troubleshooting

### Common Issues

#### Tableau PostgreSQL Connection Refused

**Symptoms:** Cannot connect to port 8060

**Solutions:**
1. Verify Tableau Server allows external PostgreSQL connections
2. Check firewall rules
3. Verify the readonly user exists
4. Check Tableau Server logs: `/var/opt/tableau/tableau_server/data/tabsvc/logs/`

#### Power BI XMLA Authentication Failed

**Symptoms:** 401 Unauthorized

**Solutions:**
1. Verify service principal has workspace access
2. Check client_id/client_secret/tenant_id
3. Ensure XMLA endpoint is enabled in workspace settings
4. Verify Premium/PPU license

#### LOD Expressions Not Parsed

**Symptoms:** Calculated fields show as "UNKNOWN" type

**Solutions:**
1. Ensure TWB file is not corrupted
2. Check for nested LOD expressions (may need custom handling)
3. Verify formula syntax is standard Tableau

#### PII Detection False Positives

**Symptoms:** Non-PII fields flagged

**Solutions:**
1. Add field names to exclusion list
2. Adjust pattern sensitivity in configuration
3. Use `field_overrides` to set specific handling

---

## Best Practices

1. **Start with database connections** over file parsing for production
2. **Use secrets management** for all credentials (Databricks secrets, env vars)
3. **Schedule regular extraction** to keep metadata current
4. **Enable PII detection** for compliance requirements
5. **Use graph traversal** for impact analysis before schema changes
6. **Validate Gold Layer reconciliation** before BI report deployments

---

## Related Documentation

- [Databricks Deployment Guide](deployment/DATABRICKS_DEPLOYMENT.md)
- [Docker Deployment Guide](deployment/docker-deployment.md)
- [Solution Architecture](../../SOLUTION_ARCHITECTURE.md)
- [Main README](../../README.md)

---

**Last Updated:** January 2026
