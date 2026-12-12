# NiData Intake Gate Configuration Guide

This guide explains how to configure the Use Case Intake Gate system to meet your organization's specific needs. All configuration is done through YAML files, making it easy to customize without code changes.

---

## Table of Contents

1. [Configuration File Location](#configuration-file-location)
2. [Completion Thresholds](#completion-thresholds)
3. [Business Units](#business-units)
4. [Mandatory Gates](#mandatory-gates)
5. [Admin Override](#admin-override)
6. [Source Discovery](#source-discovery)
7. [Tableau Integration](#tableau-integration)
8. [Power BI Integration](#power-bi-integration)
9. [Section Weights](#section-weights)
10. [Troubleshooting](#troubleshooting)

---

## Configuration File Location

The main configuration file is located at:

```
docker/config/intake_gate_config.yaml
```

For Databricks deployments, you can also place the configuration in:

```
databricks/config/intake_gate_config.yaml
```

**Important:** After modifying the configuration file, restart the Streamlit application for changes to take effect.

---

## Completion Thresholds

### What is Configurable

You can adjust the minimum completion percentage required for use case submission.

### Configuration

```yaml
completion_thresholds:
  # Minimum overall completion percentage required for submission (0-100)
  minimum_submission_percentage: 80  # Default: 80

  # Threshold for a section to be "complete"
  section_complete_threshold: 100

  # Threshold for a section to be "acceptable"
  section_acceptable_threshold: 60

  # Sections below this show warnings
  section_warning_threshold: 40
```

### Examples

**Strict Environment (Production):**
```yaml
completion_thresholds:
  minimum_submission_percentage: 90
  section_warning_threshold: 60
```

**Lenient Environment (Development/Pilot):**
```yaml
completion_thresholds:
  minimum_submission_percentage: 60
  section_warning_threshold: 30
```

---

## Business Units

### Overview

Business units define your organizational structure. Users select a business unit when creating use cases, which affects routing and reporting.

### Configuration

```yaml
business_units:
  # Top-level unit
  - code: "ENTERPRISE"
    name: "Enterprise"
    parent: null
    type: "DIVISION"
    description: "Enterprise-wide data initiatives"
    data_steward: "john.doe@company.com"  # Optional
    technical_contact: "jane.smith@company.com"  # Optional
    active: true
    sort_order: 1

  # Child unit
  - code: "CORP_BANKING"
    name: "Corporate Banking"
    parent: "ENTERPRISE"  # References parent's code
    type: "LOB"
    description: "Corporate and commercial banking services"
    active: true
    sort_order: 10
```

### Unit Types

| Type | Description |
|------|-------------|
| `DIVISION` | Major organizational division |
| `LOB` | Line of Business |
| `DEPARTMENT` | Department within a division |
| `TEAM` | Specific team |

### Best Practices

1. **Keep it simple**: Start with major business lines, add detail as needed
2. **Use clear codes**: Codes should be UPPERCASE with underscores
3. **Maintain hierarchy**: Use `parent` to create logical groupings
4. **Set sort_order**: Lower numbers appear first in dropdowns

### How to Customize for Your Organization

1. Open `docker/config/intake_gate_config.yaml`
2. Delete the example business units
3. Add your organization's structure
4. Restart the application

**Example for a Retail Company:**
```yaml
business_units:
  - code: "CORPORATE"
    name: "Corporate"
    parent: null
    type: "DIVISION"
    active: true
    sort_order: 1

  - code: "RETAIL_STORES"
    name: "Retail Stores"
    parent: "CORPORATE"
    type: "LOB"
    active: true
    sort_order: 10

  - code: "ECOMMERCE"
    name: "E-Commerce"
    parent: "CORPORATE"
    type: "LOB"
    active: true
    sort_order: 20

  - code: "SUPPLY_CHAIN"
    name: "Supply Chain"
    parent: "CORPORATE"
    type: "LOB"
    active: true
    sort_order: 30
```

---

## Mandatory Gates

### Overview

Mandatory gates are validation checks that must pass before a use case can be submitted. By default, all gates are blocking, but you can configure them to be advisory only.

### Configuration

```yaml
mandatory_gates:
  primary_key_all_sources:
    enabled: true       # Whether the gate is active
    blocking: true      # If true, gate must pass to submit
    name: "Primary Key Required"
    description: "Every source table must have at least one PK defined"
    severity: "CRITICAL"

  foreign_key_documented:
    enabled: true
    blocking: true
    name: "Foreign Keys Documented"
    description: "All foreign key relationships must be documented"
    severity: "CRITICAL"

  dq_rule_per_source:
    enabled: true
    blocking: true
    name: "Data Quality Rules Required"
    description: "At least one data quality rule must be defined"
    severity: "CRITICAL"

  owner_identified:
    enabled: true
    blocking: true
    name: "Owners Identified"
    description: "Business and technical owners must be identified"
    severity: "CRITICAL"

  approver_assigned:
    enabled: true
    blocking: true
    name: "Approver Assigned"
    description: "At least one approver must be assigned"
    severity: "CRITICAL"
```

### Making a Gate Advisory (Non-Blocking)

To make a gate show warnings but not block submission:

```yaml
mandatory_gates:
  dq_rule_per_source:
    enabled: true
    blocking: false  # Changed from true
    name: "Data Quality Rules Recommended"
    severity: "WARNING"  # Changed from CRITICAL
```

### Disabling a Gate Entirely

```yaml
mandatory_gates:
  dq_rule_per_source:
    enabled: false  # Gate is completely disabled
```

---

## Admin Override

### Overview

Admin override allows authorized users to bypass certain validation gates when there's a legitimate business reason. All overrides are logged for audit purposes.

### Configuration

```yaml
admin_override:
  # Master switch to enable/disable overrides
  enabled: true

  # Require written justification for overrides
  require_justification: true

  # Minimum characters for justification
  min_justification_length: 50

  # Gates that CAN be overridden
  overridable_gates:
    - "primary_key_all_sources"
    - "foreign_key_documented"
    - "dq_rule_per_source"
    - "owner_identified"
    - "approver_assigned"

  # Gates that can NEVER be overridden (highest priority)
  non_overridable_gates: []

  # Roles allowed to perform overrides
  override_roles:
    - "admin"
    - "data_governance_lead"
    - "platform_owner"

  # Audit settings
  audit:
    log_all_attempts: true
    notify_on_override: true
    notification_recipients:
      - "data-governance-team"
```

### Making a Gate Non-Overridable

To ensure a gate can never be bypassed, add it to `non_overridable_gates`:

```yaml
admin_override:
  non_overridable_gates:
    - "owner_identified"  # This gate can never be overridden
```

### Adding Override Roles

```yaml
admin_override:
  override_roles:
    - "admin"
    - "data_governance_lead"
    - "project_manager"  # Added new role
    - "senior_architect"  # Added new role
```

### Disabling Override Feature

```yaml
admin_override:
  enabled: false  # Completely disables override capability
```

---

## Source Discovery

### Overview

Source discovery automatically identifies metadata from various sources to help users complete their use case definitions.

### Configuration

```yaml
source_discovery:
  # Master switch
  enabled: true

  # Auto-discover when use case is created
  auto_discover_on_create: false

  # Auto-discover when source system is added
  auto_discover_on_source_add: true

  # Unity Catalog integration
  unity_catalog:
    enabled: true
    metadata_tables:
      source_systems: "source_systems"
      source_tables: "source_tables"
      source_columns: "source_columns"
    lineage_tables:
      reports: "report_catalog"
      report_lineage: "report_lineage"

  # Behavior settings
  behavior:
    max_tables_per_source: 100
    max_columns_per_table: 500
    include_system_tables: false
    suggest_primary_keys: true
    pk_column_patterns:
      - "^id$"
      - "_id$"
      - "^pk_"
```

---

## Tableau Integration

### Overview

NiData can connect to Tableau's PostgreSQL repository to discover report metadata, datasources, and calculated fields.

### Prerequisites

1. Access to Tableau Server's PostgreSQL repository (typically port 8060)
2. Read-only credentials for the Tableau repository
3. Network connectivity from NiData to Tableau Server

### Configuration

```yaml
source_discovery:
  tableau:
    enabled: true
    connection_method: "postgres"  # "rest_api" or "postgres"

    # PostgreSQL Repository settings
    postgres_repository:
      host: "tableau-server.company.com"
      port: 8060
      database: "workgroup"
      # username and password should be in environment variables or secrets

    # What to discover
    discover:
      workbooks: true
      datasources: true
      calculated_fields: true
      custom_sql: true
      connections: true
      usage_stats: true
```

### Environment Variables for Credentials

```bash
export TABLEAU_POSTGRES_HOST="tableau-server.company.com"
export TABLEAU_POSTGRES_USER="readonly_user"
export TABLEAU_POSTGRES_PASSWORD="secure_password"
```

### For Databricks Deployments

Store credentials in Databricks Secrets:

```python
# In a notebook:
dbutils.secrets.put(scope="nidata", key="tableau_postgres_host", string_value="tableau-server.company.com")
dbutils.secrets.put(scope="nidata", key="tableau_postgres_user", string_value="readonly_user")
dbutils.secrets.put(scope="nidata", key="tableau_postgres_password", string_value="secure_password")
```

### What Tableau Discovery Provides

| Data | Description |
|------|-------------|
| Workbooks | All published workbooks with metadata |
| Datasources | Published datasources with connection details |
| Connections | Database connections (tables, servers, etc.) |
| Calculated Fields | Business logic in calculated fields |
| Columns | Field definitions from datasources |
| Views | Dashboard views/sheets |
| Usage Stats | Last 90 days of usage statistics |

---

## Power BI Integration

### Overview

Power BI integration is provided as a placeholder for future implementation. Full integration requires Azure AD authentication.

### Prerequisites

1. Azure AD application registration with Power BI API permissions
2. Client ID and Client Secret
3. Appropriate Power BI workspace access

### Configuration

```yaml
source_discovery:
  powerbi:
    enabled: false  # Set to true when configured
    connection_method: "rest_api"

    rest_api:
      tenant_id: "your-azure-tenant-id"
      client_id: "your-app-client-id"
      api_base_url: "https://api.powerbi.com/v1.0/myorg"

    discover:
      workspaces: true
      datasets: true
      reports: true
      dataflows: true
      lineage: true
```

### Environment Variables for Credentials

```bash
export POWERBI_TENANT_ID="your-tenant-id"
export POWERBI_CLIENT_ID="your-client-id"
export POWERBI_CLIENT_SECRET="your-client-secret"
```

### What Power BI Discovery Provides

| Data | Description |
|------|-------------|
| Workspaces | All accessible workspaces |
| Datasets | Datasets with tables and columns |
| Reports | Reports with associated datasets |
| Dataflows | Dataflows for data preparation |
| Datasources | Underlying data connections |

---

## Section Weights

### Overview

Section weights determine how much each section contributes to the overall completion percentage.

### Configuration

```yaml
section_weights:
  basic_info:
    weight: 0.15  # 15% of overall score
    display_name: "Basic Information"
    required: true

  source_systems:
    weight: 0.15
    display_name: "Source Systems"
    required: true

  functional_requirements:
    weight: 0.10
    display_name: "Functional Requirements"
    required: true

  data_quality_rules:
    weight: 0.10
    display_name: "Data Quality Rules"
    required: true

  technical_requirements:
    weight: 0.10
    display_name: "Technical Requirements"
    required: true

  transformations:
    weight: 0.10
    display_name: "Transformation Rules"
    required: false  # Optional section

  dimensional_model:
    weight: 0.10
    display_name: "Dimensional Model"
    required: true

  performance_sla:
    weight: 0.10
    display_name: "Performance & SLA"
    required: true

  stakeholders:
    weight: 0.10
    display_name: "Stakeholders"
    required: true
```

**Note:** Weights should sum to 1.0 (100%).

### Custom Weighting Example

To emphasize data quality and source systems:

```yaml
section_weights:
  basic_info:
    weight: 0.10
  source_systems:
    weight: 0.20  # Increased
  data_quality_rules:
    weight: 0.20  # Increased
  functional_requirements:
    weight: 0.05  # Decreased
  # ... other sections adjusted to sum to 1.0
```

---

## Troubleshooting

### Configuration Not Loading

1. Check file location matches expected paths
2. Verify YAML syntax (use a YAML validator)
3. Check file permissions
4. Look for error messages in application logs

### Business Units Not Appearing

1. Verify `active: true` is set
2. Check for YAML indentation errors
3. Restart the Streamlit application

### Tableau Connection Failing

1. Verify network connectivity to Tableau server port 8060
2. Check credentials in environment variables
3. Ensure user has read access to Tableau repository
4. Review application logs for specific errors

### Override Not Working

1. Verify `admin_override.enabled: true`
2. Check user role is in `override_roles` list
3. Verify gate is in `overridable_gates` (not in `non_overridable_gates`)
4. Ensure justification meets minimum length

---

## Configuration Validation

To validate your configuration:

```python
from intake_gate_config import get_config_manager

config = get_config_manager()

# Check thresholds
print(f"Submission threshold: {config.get_minimum_submission_percentage()}%")

# Check business units
units = config.get_business_units()
print(f"Active business units: {len(units)}")

# Check gates
gates = config.get_all_gates()
for gate in gates:
    print(f"Gate: {gate.name}, Blocking: {gate.blocking}")
```

---

## Support

For issues or questions:
1. Check the [Implementation Plan](INTAKE_GATE_IMPLEMENTATION_PLAN.md) for architecture details
2. Review the [Admin Override Documentation](admin_override_documentation.md)
3. Submit issues at https://github.com/anthropics/claude-code/issues

---

*Document Version: 1.0*
*Last Updated: 2026-01-25*
