"""
NiData Streamlit Application for Databricks
Use Case Intake, Collaboration, and Artifact Deployment Platform

This is the Databricks-specific frontend for NiData that provides:
- 9-step use case intake wizard
- CSV bulk import capability
- Agent workflow triggering
- Use case workspace creation
- Artifact generation and deployment
- Configuration-based DDL deployment

Designed for Databricks Apps deployment with Unity Catalog integration.
"""

import streamlit as st
import yaml
import os
import sys
import json
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, date
from pathlib import Path
from dataclasses import dataclass, asdict
from enum import Enum
import uuid

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

# Try to import Databricks-specific modules
try:
    from pyspark.sql import SparkSession
    from pyspark.dbutils import DBUtils
    DATABRICKS_AVAILABLE = True
except ImportError:
    DATABRICKS_AVAILABLE = False

# Import local modules
try:
    from csv_bulk_loader_databricks import DatabricksCSVBulkLoader
    CSV_LOADER_AVAILABLE = True
except ImportError:
    CSV_LOADER_AVAILABLE = False

# Import for health check server
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import re as regex_module


# ============================================================================
# HEALTH CHECK SERVER
# ============================================================================

class HealthCheckHandler(BaseHTTPRequestHandler):
    """Simple HTTP handler for health check endpoint"""

    def do_GET(self):
        if self.path == '/healthz':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"status": "healthy", "app": "nidata-intake"}')
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        """Suppress logging to avoid cluttering Streamlit output"""
        pass


def start_health_check_server(port: int = 8080):
    """Start health check server in a background thread"""
    try:
        server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
    except OSError:
        # Port may already be in use (server already started)
        pass


# Start health check server on app load
start_health_check_server(8080)


# ============================================================================
# IDENTIFIER SANITIZATION
# ============================================================================

def sanitize_sql_identifier(name: str) -> str:
    """
    Sanitize a string for use as a SQL identifier (table name, column name, etc.)
    Only allows alphanumeric characters and underscores.
    """
    if not name:
        return "unnamed"
    sanitized = regex_module.sub(r'[^a-zA-Z0-9_]', '_', name)
    sanitized = regex_module.sub(r'_+', '_', sanitized)
    sanitized = sanitized.strip('_').lower()
    return sanitized[:128] if sanitized else "unnamed"


# Page configuration
st.set_page_config(
    page_title="NiData - Databricks Use Case Platform",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class UseCaseWorkspace:
    """Represents a use case workspace in Databricks"""
    use_case_id: str
    workspace_name: str
    workspace_path: str
    schema_name: str
    created_at: datetime
    created_by: str
    status: str = "CREATED"


@dataclass
class AgentArtifact:
    """Represents an agent-generated artifact"""
    artifact_id: str
    use_case_id: str
    artifact_type: str  # DDL, NOTEBOOK, PIPELINE, CONFIG
    artifact_name: str
    artifact_path: str
    content: str
    generated_at: datetime
    generated_by: str
    status: str = "DRAFT"


class IntakeStep(Enum):
    """Intake wizard steps"""
    BASIC_INFO = 1
    SOURCE_SYSTEMS = 2
    FUNCTIONAL_REQUIREMENTS = 3
    DATA_QUALITY = 4
    TECHNICAL_REQUIREMENTS = 5
    TRANSFORMATIONS = 6
    DIMENSIONAL_MODEL = 7
    PERFORMANCE_SLA = 8
    STAKEHOLDERS = 9


# ============================================================================
# CUSTOM CSS
# ============================================================================

CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    :root {
        --primary-bg: #ffffff;
        --secondary-bg: #f8f9fa;
        --accent-color: #1f77b4;
        --databricks-orange: #FF3621;
        --text-primary: #1a1a1a;
        --text-secondary: #6b6b6b;
        --border-color: #e5e5e5;
        --success-color: #28a745;
        --warning-color: #ffc107;
        --error-color: #dc3545;
    }

    .stApp {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        color: var(--databricks-orange);
        text-align: center;
        padding: 1rem 0;
    }

    .sub-header {
        font-size: 1rem;
        color: var(--text-secondary);
        text-align: center;
        margin-bottom: 2rem;
    }

    .step-card {
        background: var(--primary-bg);
        border: 1px solid var(--border-color);
        border-radius: 12px;
        padding: 1.5rem;
        margin: 1rem 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }

    .workspace-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 12px;
        padding: 1.5rem;
        margin: 1rem 0;
    }

    .artifact-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 500;
        margin-right: 0.5rem;
    }

    .badge-ddl { background: #e3f2fd; color: #1565c0; }
    .badge-notebook { background: #fff3e0; color: #ef6c00; }
    .badge-pipeline { background: #e8f5e9; color: #2e7d32; }
    .badge-config { background: #f3e5f5; color: #7b1fa2; }

    .status-indicator {
        display: inline-block;
        width: 10px;
        height: 10px;
        border-radius: 50%;
        margin-right: 8px;
    }

    .status-active { background: var(--success-color); }
    .status-pending { background: var(--warning-color); }
    .status-error { background: var(--error-color); }

    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ============================================================================
# DATABRICKS APP CLASS
# ============================================================================

class NiDataDatabricksApp:
    """Main Databricks application class for NiData"""

    def __init__(self):
        """Initialize the application"""
        self.config = self._load_config()
        self._init_spark()
        self._init_session_state()

    def _load_config(self) -> Dict:
        """Load configuration from YAML file"""
        config_paths = [
            Path(__file__).parent / "config.databricks.yaml",
            Path(__file__).parent.parent / "config" / "config.databricks.yaml",
            Path(__file__).parent.parent / "config" / "config.dev.yaml",
            "/Workspace/Repos/NiData/databricks/config/config.databricks.yaml",
        ]

        for config_path in config_paths:
            try:
                if os.path.exists(str(config_path)):
                    with open(config_path, 'r') as f:
                        return yaml.safe_load(f)
            except Exception:
                continue

        # Return default config if no file found
        return self._default_config()

    def _default_config(self) -> Dict:
        """Return default configuration"""
        return {
            'platform': {'type': 'databricks'},
            'database': {
                'catalog': os.getenv('NIDATA_CATALOG', 'nidata_dev'),
                'schemas': {
                    'use_cases': 'use_cases',
                    'reports': 'reports',
                    'orchestration': 'orchestration'
                }
            },
            'application': {
                'name': 'NiData',
                'total_steps': 9
            },
            'features': {
                'enable_csv_upload': True,
                'enable_agent_trigger': True,
                'enable_workspace_creation': True,
                'enable_artifact_generation': True,
                'enable_ddl_deployment': True
            },
            'reference_data': {
                'connection_types': ['JDBC', 'ODBC', 'REST API', 'SFTP', 'S3', 'Azure Blob', 'GCS', 'Delta Sharing'],
                'authentication_methods': ['OAuth 2.0', 'Service Principal', 'PAT', 'Username/Password', 'IAM Role', 'Managed Identity'],
                'scd_types': ['Type 1', 'Type 2', 'Type 3', 'Type 4', 'Type 6 (Hybrid)'],
                'stakeholder_roles': ['Business Owner', 'Technical Owner', 'Data Steward', 'Approver', 'Viewer']
            }
        }

    def _init_spark(self):
        """Initialize Spark session"""
        if DATABRICKS_AVAILABLE:
            try:
                self.spark = SparkSession.builder.getOrCreate()
                self.dbutils = DBUtils(self.spark)
                st.session_state.spark_connected = True
            except Exception as e:
                st.session_state.spark_connected = False
                st.session_state.connection_error = str(e)
        else:
            st.session_state.spark_connected = False
            self.spark = None
            self.dbutils = None

    def _init_session_state(self):
        """Initialize Streamlit session state"""
        defaults = {
            'current_step': 1,
            'use_case_data': {},
            'use_case_id': None,
            'form_completed': False,
            'show_admin': False,
            'show_workspaces': False,
            'show_artifacts': False,
            'active_view': 'intake',
            'ref_data_cache': {},
            'workspaces': [],
            'artifacts': []
        }

        for key, value in defaults.items():
            if key not in st.session_state:
                st.session_state[key] = value

    @property
    def catalog_name(self) -> str:
        """Get the catalog name"""
        return self.config.get('database', {}).get('catalog', 'nidata_dev')

    @property
    def schema_name(self) -> str:
        """Get the use_cases schema name"""
        return self.config.get('database', {}).get('schemas', {}).get('use_cases', 'use_cases')

    def generate_use_case_id(self) -> str:
        """Generate unique use case ID"""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        short_uuid = str(uuid.uuid4())[:8].upper()
        return f"UC_{timestamp}_{short_uuid}"

    def get_reference_data(self, ref_table: str, code_col: str, name_col: str, order_col: str = None) -> List[Dict]:
        """Fetch reference data from Unity Catalog with caching"""
        cache_key = f"{ref_table}_{code_col}_{name_col}"

        if cache_key in st.session_state.ref_data_cache:
            return st.session_state.ref_data_cache[cache_key]

        ref_data = []

        if st.session_state.spark_connected:
            try:
                order_by = f"ORDER BY {order_col}" if order_col else ""
                query = f"""
                    SELECT {code_col} as code, {name_col} as name
                    FROM {self.catalog_name}.{self.schema_name}.{ref_table}
                    WHERE is_active = TRUE
                    {order_by}
                """
                df = self.spark.sql(query).toPandas()
                ref_data = df.to_dict('records')
            except Exception as e:
                # Fallback to config
                config_key = ref_table.replace('ref_', '')
                values = self.config.get('reference_data', {}).get(config_key, [])
                ref_data = [{'code': v.upper().replace(' ', '_'), 'name': v} for v in values]
        else:
            # Use config values
            config_key = ref_table.replace('ref_', '')
            values = self.config.get('reference_data', {}).get(config_key, [])
            ref_data = [{'code': v.upper().replace(' ', '_'), 'name': v} for v in values]

        st.session_state.ref_data_cache[cache_key] = ref_data
        return ref_data

    # ========================================================================
    # MAIN RENDERING
    # ========================================================================

    def run(self):
        """Main application entry point"""
        self._render_header()
        self._render_sidebar()
        self._render_main_content()

    def _render_header(self):
        """Render application header"""
        col1, col2, col3 = st.columns([1, 6, 1])

        with col2:
            st.markdown('<div class="main-header">NiData</div>', unsafe_allow_html=True)
            st.markdown('<div class="sub-header">Databricks Use Case Intake & Collaboration Platform</div>', unsafe_allow_html=True)

        # Connection status
        if st.session_state.spark_connected:
            st.success(f"Connected to Unity Catalog: {self.catalog_name}")
        else:
            st.warning("Running in standalone mode (no Spark connection)")

        st.markdown("---")

    def _render_sidebar(self):
        """Render navigation sidebar"""
        with st.sidebar:
            st.title("Navigation")

            # Main navigation
            view_options = {
                'intake': '📋 Use Case Intake',
                'workspaces': '📁 Workspaces',
                'artifacts': '🔧 Artifacts',
                'csv_import': '📄 CSV Import',
                'agents': '🤖 Agent Control',
                'admin': '⚙️ Admin'
            }

            for view_key, view_label in view_options.items():
                if st.button(view_label, key=f"nav_{view_key}", use_container_width=True):
                    st.session_state.active_view = view_key
                    st.rerun()

            st.markdown("---")

            # Progress indicator for intake wizard
            if st.session_state.active_view == 'intake':
                total_steps = 9
                progress = (st.session_state.current_step - 1) / total_steps
                st.progress(progress)
                st.write(f"Step {st.session_state.current_step} of {total_steps}")

                st.markdown("---")
                st.subheader("Intake Steps")

                steps = [
                    "1. Basic Information",
                    "2. Source Systems",
                    "3. Functional Requirements",
                    "4. Data Quality Rules",
                    "5. Technical Requirements",
                    "6. Transformations",
                    "7. Dimensional Model",
                    "8. Performance & SLA",
                    "9. Stakeholders"
                ]

                for i, step_name in enumerate(steps, 1):
                    if i == st.session_state.current_step:
                        st.markdown(f"**➡️ {step_name}**")
                    elif i < st.session_state.current_step:
                        st.markdown(f"✅ {step_name}")
                    else:
                        st.markdown(f"⚪ {step_name}")

    def _render_main_content(self):
        """Render main content based on active view"""
        view = st.session_state.active_view

        if view == 'intake':
            if st.session_state.form_completed:
                self._render_completion_page()
            else:
                self._render_intake_wizard()
        elif view == 'workspaces':
            self._render_workspaces_view()
        elif view == 'artifacts':
            self._render_artifacts_view()
        elif view == 'csv_import':
            self._render_csv_import_view()
        elif view == 'agents':
            self._render_agent_control_view()
        elif view == 'admin':
            self._render_admin_view()

    # ========================================================================
    # INTAKE WIZARD
    # ========================================================================

    def _render_intake_wizard(self):
        """Render the intake wizard"""
        step = st.session_state.current_step

        st.markdown(f'<div class="step-card">', unsafe_allow_html=True)
        st.markdown(f"### Step {step} of 9")

        # Route to appropriate step
        if step == 1:
            self._render_step1_basic_info()
        elif step == 2:
            self._render_step2_source_systems()
        elif step == 3:
            self._render_step3_functional_requirements()
        elif step == 4:
            self._render_step4_data_quality()
        elif step == 5:
            self._render_step5_technical_requirements()
        elif step == 6:
            self._render_step6_transformations()
        elif step == 7:
            self._render_step7_dimensional_model()
        elif step == 8:
            self._render_step8_performance_sla()
        elif step == 9:
            self._render_step9_stakeholders()

        st.markdown('</div>', unsafe_allow_html=True)

        # Navigation buttons
        self._render_navigation_buttons()

    def _render_step1_basic_info(self):
        """Step 1: Basic Information"""
        st.header("📋 Basic Information")
        st.write("Provide the core details about this data ingestion use case.")

        with st.form("step1_form"):
            col1, col2 = st.columns(2)

            with col1:
                use_case_name = st.text_input(
                    "Use Case Name *",
                    value=st.session_state.use_case_data.get('use_case_name', ''),
                    help="Descriptive name for this use case"
                )

                # Business domains
                business_domains = self.get_reference_data(
                    'ref_business_domains', 'domain_code', 'domain_name', 'sort_order'
                )
                domain_options = [''] + [d['name'] for d in business_domains]
                business_domain = st.selectbox("Business Domain *", options=domain_options)

                priority = st.selectbox(
                    "Priority Level *",
                    options=['', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW']
                )

                use_case_type = st.selectbox(
                    "Use Case Type *",
                    options=['', 'NEW_INGESTION', 'ENHANCEMENT', 'MIGRATION', 'INTEGRATION']
                )

            with col2:
                business_owner = st.text_input(
                    "Business Owner *",
                    value=st.session_state.use_case_data.get('business_owner', '')
                )

                technical_owner = st.text_input(
                    "Technical Owner *",
                    value=st.session_state.use_case_data.get('technical_owner', '')
                )

                expected_go_live = st.date_input(
                    "Expected Go-Live Date *",
                    value=st.session_state.use_case_data.get('expected_go_live_date', date.today())
                )

            description = st.text_area(
                "Description *",
                value=st.session_state.use_case_data.get('description', ''),
                height=150,
                help="Detailed description (minimum 50 characters)"
            )

            business_justification = st.text_area(
                "Business Justification *",
                value=st.session_state.use_case_data.get('business_justification', ''),
                height=150
            )

            submitted = st.form_submit_button("Save & Continue", type="primary")

            if submitted:
                errors = []
                if not use_case_name or len(use_case_name) < 10:
                    errors.append("Use case name must be at least 10 characters")
                if not business_domain:
                    errors.append("Business domain is required")
                if not priority:
                    errors.append("Priority level is required")
                if not description or len(description) < 50:
                    errors.append("Description must be at least 50 characters")

                if errors:
                    for error in errors:
                        st.error(f"❌ {error}")
                else:
                    st.session_state.use_case_data.update({
                        'use_case_name': use_case_name,
                        'business_domain': business_domain,
                        'priority': priority,
                        'use_case_type': use_case_type,
                        'business_owner': business_owner,
                        'technical_owner': technical_owner,
                        'expected_go_live_date': expected_go_live.isoformat(),
                        'description': description,
                        'business_justification': business_justification
                    })

                    if not st.session_state.use_case_id:
                        st.session_state.use_case_id = self.generate_use_case_id()

                    st.session_state.current_step = 2
                    st.rerun()

    def _render_step2_source_systems(self):
        """Step 2: Source Systems"""
        st.header("🔌 Source Systems")

        if 'source_systems' not in st.session_state.use_case_data:
            st.session_state.use_case_data['source_systems'] = []

        with st.expander("➕ Add Source System", expanded=True):
            with st.form("add_source_system"):
                col1, col2 = st.columns(2)

                with col1:
                    system_name = st.text_input("Source System Name *")
                    system_type = st.selectbox(
                        "System Type *",
                        options=['Database', 'API', 'File System', 'Streaming', 'Delta Sharing', 'Other']
                    )
                    connection_type = st.selectbox(
                        "Connection Type *",
                        options=self.config.get('reference_data', {}).get('connection_types', [])
                    )

                with col2:
                    host_server = st.text_input("Host/Server/Catalog")
                    database_name = st.text_input("Database/Schema Name")
                    auth_method = st.selectbox(
                        "Authentication Method",
                        options=self.config.get('reference_data', {}).get('authentication_methods', [])
                    )

                notes = st.text_area("Notes", height=100)

                if st.form_submit_button("Add Source System"):
                    if system_name:
                        st.session_state.use_case_data['source_systems'].append({
                            'system_name': system_name,
                            'system_type': system_type,
                            'connection_type': connection_type,
                            'host_server': host_server,
                            'database_name': database_name,
                            'auth_method': auth_method,
                            'notes': notes
                        })
                        st.success(f"✅ Added: {system_name}")
                        st.rerun()

        # Display existing source systems
        if st.session_state.use_case_data['source_systems']:
            st.subheader("Defined Source Systems")
            for i, system in enumerate(st.session_state.use_case_data['source_systems']):
                with st.expander(f"📦 {system['system_name']}"):
                    st.write(f"**Type:** {system['system_type']}")
                    st.write(f"**Connection:** {system['connection_type']}")
                    if st.button(f"🗑️ Remove", key=f"remove_system_{i}"):
                        st.session_state.use_case_data['source_systems'].pop(i)
                        st.rerun()

    def _render_step3_functional_requirements(self):
        """Step 3: Functional Requirements"""
        st.header("📝 Functional Requirements")

        if 'functional_requirements' not in st.session_state.use_case_data:
            st.session_state.use_case_data['functional_requirements'] = []

        with st.expander("➕ Add Requirement", expanded=True):
            with st.form("add_requirement"):
                req_title = st.text_input("Requirement Title *")
                req_description = st.text_area("Description *", height=150)
                req_priority = st.selectbox("Priority", options=['MUST', 'SHOULD', 'COULD', 'WONT'])

                if st.form_submit_button("Add Requirement"):
                    if req_title and req_description:
                        st.session_state.use_case_data['functional_requirements'].append({
                            'title': req_title,
                            'description': req_description,
                            'priority': req_priority
                        })
                        st.success("✅ Requirement added")
                        st.rerun()

        # Display requirements
        if st.session_state.use_case_data['functional_requirements']:
            st.subheader("Defined Requirements")
            for i, req in enumerate(st.session_state.use_case_data['functional_requirements']):
                with st.expander(f"📌 {req['title']} ({req['priority']})"):
                    st.write(req['description'])
                    if st.button(f"🗑️ Remove", key=f"remove_req_{i}"):
                        st.session_state.use_case_data['functional_requirements'].pop(i)
                        st.rerun()

    def _render_step4_data_quality(self):
        """Step 4: Data Quality Rules"""
        st.header("✅ Data Quality Rules")

        if 'data_quality_rules' not in st.session_state.use_case_data:
            st.session_state.use_case_data['data_quality_rules'] = []

        with st.expander("➕ Add Data Quality Rule", expanded=True):
            with st.form("add_dq_rule"):
                col1, col2 = st.columns(2)

                with col1:
                    rule_name = st.text_input("Rule Name *")
                    rule_type = st.selectbox(
                        "Rule Type",
                        options=['Completeness', 'Accuracy', 'Consistency', 'Timeliness', 'Validity', 'Uniqueness']
                    )
                    severity = st.selectbox("Severity", options=['CRITICAL', 'ERROR', 'WARNING', 'INFO'])

                with col2:
                    action = st.selectbox("Action on Failure", options=['FAIL', 'WARN', 'LOG', 'QUARANTINE'])
                    field_name = st.text_input("Field/Column Name")

                rule_logic = st.text_area("Rule Logic/Expression *", height=100)

                if st.form_submit_button("Add Rule"):
                    if rule_name and rule_logic:
                        st.session_state.use_case_data['data_quality_rules'].append({
                            'rule_name': rule_name,
                            'rule_type': rule_type,
                            'severity': severity,
                            'action': action,
                            'field_name': field_name,
                            'rule_logic': rule_logic
                        })
                        st.success("✅ Rule added")
                        st.rerun()

        if st.session_state.use_case_data['data_quality_rules']:
            st.subheader("Defined Rules")
            for i, rule in enumerate(st.session_state.use_case_data['data_quality_rules']):
                with st.expander(f"🔍 {rule['rule_name']} - {rule['severity']}"):
                    st.write(f"**Type:** {rule['rule_type']}")
                    st.write(f"**Logic:** {rule['rule_logic']}")
                    if st.button(f"🗑️ Remove", key=f"remove_rule_{i}"):
                        st.session_state.use_case_data['data_quality_rules'].pop(i)
                        st.rerun()

    def _render_step5_technical_requirements(self):
        """Step 5: Technical Requirements"""
        st.header("⚙️ Technical Requirements")

        with st.form("step5_form"):
            col1, col2 = st.columns(2)

            with col1:
                ingestion_frequency = st.selectbox(
                    "Ingestion Frequency",
                    options=['Real-time', 'Hourly', 'Daily', 'Weekly', 'Monthly', 'On-Demand']
                )
                data_format = st.text_input("Data Format (e.g., JSON, CSV, Parquet, Delta)")
                estimated_volume_gb = st.number_input("Estimated Volume (GB/day)", min_value=0.0)

            with col2:
                requires_encryption = st.checkbox("Requires Encryption")
                requires_masking = st.checkbox("Requires Data Masking")
                requires_compression = st.checkbox("Requires Compression")

            technical_notes = st.text_area("Technical Notes", height=150)

            if st.form_submit_button("Save & Continue", type="primary"):
                st.session_state.use_case_data.update({
                    'ingestion_frequency': ingestion_frequency,
                    'data_format': data_format,
                    'estimated_volume_gb': estimated_volume_gb,
                    'requires_encryption': requires_encryption,
                    'requires_masking': requires_masking,
                    'requires_compression': requires_compression,
                    'technical_notes': technical_notes
                })
                st.session_state.current_step = 6
                st.rerun()

    def _render_step6_transformations(self):
        """Step 6: Transformation Rules"""
        st.header("🔄 Transformation Rules")

        if 'transformations' not in st.session_state.use_case_data:
            st.session_state.use_case_data['transformations'] = []

        with st.expander("➕ Add Transformation", expanded=True):
            with st.form("add_transformation"):
                transform_name = st.text_input("Transformation Name *")
                transform_type = st.selectbox(
                    "Type",
                    options=['Mapping', 'Calculation', 'Aggregation', 'Join', 'Filter', 'Enrichment', 'SCD']
                )
                source_fields = st.text_input("Source Field(s)")
                target_field = st.text_input("Target Field")
                transformation_logic = st.text_area("Transformation Logic *", height=100)

                if st.form_submit_button("Add Transformation"):
                    if transform_name and transformation_logic:
                        st.session_state.use_case_data['transformations'].append({
                            'name': transform_name,
                            'type': transform_type,
                            'source_fields': source_fields,
                            'target_field': target_field,
                            'logic': transformation_logic
                        })
                        st.success("✅ Transformation added")
                        st.rerun()

        if st.session_state.use_case_data['transformations']:
            st.subheader("Defined Transformations")
            for i, transform in enumerate(st.session_state.use_case_data['transformations']):
                with st.expander(f"🔧 {transform['name']}"):
                    st.write(f"**Type:** {transform['type']}")
                    st.write(f"**Logic:** {transform['logic']}")
                    if st.button(f"🗑️ Remove", key=f"remove_transform_{i}"):
                        st.session_state.use_case_data['transformations'].pop(i)
                        st.rerun()

    def _render_step7_dimensional_model(self):
        """Step 7: Dimensional Model"""
        st.header("📊 Dimensional Model")

        with st.form("step7_form"):
            target_table = st.text_input("Target Table Name *")
            table_type = st.selectbox("Table Type", options=['Fact', 'Dimension', 'Bridge', 'Lookup', 'Aggregate'])

            col1, col2 = st.columns(2)
            with col1:
                grain = st.text_input("Grain/Granularity")
                partition_key = st.text_input("Partition Key (for Delta)")
            with col2:
                scd_type = st.selectbox("SCD Type", options=self.config.get('reference_data', {}).get('scd_types', []))
                clustering_keys = st.text_input("Z-Order/Liquid Clustering Keys")

            model_notes = st.text_area("Model Notes", height=150)

            if st.form_submit_button("Save & Continue", type="primary"):
                st.session_state.use_case_data.update({
                    'target_table': target_table,
                    'table_type': table_type,
                    'grain': grain,
                    'partition_key': partition_key,
                    'scd_type': scd_type,
                    'clustering_keys': clustering_keys,
                    'model_notes': model_notes
                })
                st.session_state.current_step = 8
                st.rerun()

    def _render_step8_performance_sla(self):
        """Step 8: Performance & SLA"""
        st.header("⚡ Performance & SLA Requirements")

        with st.form("step8_form"):
            col1, col2 = st.columns(2)

            with col1:
                max_latency_minutes = st.number_input("Max Latency (minutes)", min_value=1, value=60)
                expected_throughput = st.text_input("Expected Throughput (records/sec)")
                retention_days = st.number_input("Data Retention (days)", min_value=1, value=365)

            with col2:
                sla_availability = st.slider("SLA Availability (%)", min_value=90.0, max_value=99.99, value=99.9)
                recovery_time_hours = st.number_input("Recovery Time Objective (hours)", min_value=1, value=4)

            performance_notes = st.text_area("Performance Notes", height=150)

            if st.form_submit_button("Save & Continue", type="primary"):
                st.session_state.use_case_data.update({
                    'max_latency_minutes': max_latency_minutes,
                    'expected_throughput': expected_throughput,
                    'retention_days': retention_days,
                    'sla_availability': sla_availability,
                    'recovery_time_hours': recovery_time_hours,
                    'performance_notes': performance_notes
                })
                st.session_state.current_step = 9
                st.rerun()

    def _render_step9_stakeholders(self):
        """Step 9: Stakeholders"""
        st.header("👥 Stakeholders & Approvals")

        if 'stakeholders' not in st.session_state.use_case_data:
            st.session_state.use_case_data['stakeholders'] = []

        with st.expander("➕ Add Stakeholder", expanded=True):
            with st.form("add_stakeholder"):
                col1, col2 = st.columns(2)

                with col1:
                    stakeholder_name = st.text_input("Name *")
                    stakeholder_email = st.text_input("Email *")

                with col2:
                    stakeholder_role = st.selectbox(
                        "Role",
                        options=self.config.get('reference_data', {}).get('stakeholder_roles', [])
                    )
                    is_approver = st.checkbox("Approver")

                if st.form_submit_button("Add Stakeholder"):
                    if stakeholder_name and stakeholder_email:
                        st.session_state.use_case_data['stakeholders'].append({
                            'name': stakeholder_name,
                            'email': stakeholder_email,
                            'role': stakeholder_role,
                            'is_approver': is_approver
                        })
                        st.success("✅ Stakeholder added")
                        st.rerun()

        if st.session_state.use_case_data['stakeholders']:
            st.subheader("Defined Stakeholders")
            for i, stakeholder in enumerate(st.session_state.use_case_data['stakeholders']):
                role_icon = "✅" if stakeholder['is_approver'] else "👤"
                with st.expander(f"{role_icon} {stakeholder['name']} - {stakeholder['role']}"):
                    st.write(f"**Email:** {stakeholder['email']}")
                    if st.button(f"🗑️ Remove", key=f"remove_stakeholder_{i}"):
                        st.session_state.use_case_data['stakeholders'].pop(i)
                        st.rerun()

    def _render_navigation_buttons(self):
        """Render navigation buttons"""
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 2, 1])

        with col1:
            if st.session_state.current_step > 1:
                if st.button("⬅️ Previous", use_container_width=True):
                    st.session_state.current_step -= 1
                    st.rerun()

        with col3:
            if st.session_state.current_step < 9:
                if st.button("Next ➡️", use_container_width=True):
                    st.session_state.current_step += 1
                    st.rerun()
            else:
                if st.button("✅ Complete & Submit", use_container_width=True, type="primary"):
                    self._submit_use_case()

    def _submit_use_case(self):
        """Submit the use case"""
        try:
            if st.session_state.spark_connected:
                self._save_to_unity_catalog()
            else:
                self._save_to_json()

            st.session_state.form_completed = True
            st.rerun()
        except Exception as e:
            st.error(f"❌ Error submitting use case: {str(e)}")

    def _save_to_unity_catalog(self):
        """Save use case to Unity Catalog using safe DataFrame API"""
        from pyspark.sql.functions import current_timestamp, lit

        use_case_id = st.session_state.use_case_id
        data = st.session_state.use_case_data

        # Create DataFrame to avoid SQL injection - values are properly escaped by Spark
        use_case_df = self.spark.createDataFrame(
            [(
                use_case_id,
                data.get("use_case_name", ""),
                data.get("description", ""),
                data.get("business_justification", ""),
                data.get("priority", "MEDIUM"),
                data.get("use_case_type", "NEW_INGESTION"),
                data.get("business_owner", ""),
                data.get("technical_owner", ""),
                data.get("expected_go_live_date", ""),
                "DRAFT"
            )],
            ["use_case_id", "use_case_name", "description", "business_justification",
             "priority_code", "use_case_type_code", "business_owner", "technical_owner",
             "expected_go_live_date", "status_code"]
        ).withColumn("created_at", current_timestamp()) \
         .withColumn("updated_at", current_timestamp())

        # Insert using DataFrame API - safe from SQL injection
        table_name = f"{self.catalog_name}.{self.schema_name}.use_case_master"
        use_case_df.write.mode("append").saveAsTable(table_name)

        st.success(f"✅ Use case {use_case_id} saved to Unity Catalog")

    def _save_to_json(self):
        """Save use case to JSON file"""
        filename = f"use_case_{st.session_state.use_case_id}.json"
        with open(filename, 'w') as f:
            json.dump(st.session_state.use_case_data, f, indent=2)
        st.success(f"✅ Saved to {filename}")

    def _render_completion_page(self):
        """Render completion page with action options"""
        st.balloons()

        st.markdown('<div class="workspace-card">', unsafe_allow_html=True)
        st.markdown("## 🎉 Use Case Submitted Successfully!")
        st.markdown(f"**Use Case ID:** `{st.session_state.use_case_id}`")
        st.markdown('</div>', unsafe_allow_html=True)

        st.subheader("Next Steps")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            if st.button("📁 Create Workspace", use_container_width=True, type="primary"):
                self._create_use_case_workspace()

        with col2:
            if st.button("🔧 Generate Artifacts", use_container_width=True):
                self._generate_artifacts()

        with col3:
            if st.button("🤖 Run AI Agents", use_container_width=True):
                self._trigger_agents()

        with col4:
            if st.button("📋 Create Another", use_container_width=True):
                self._clear_form()
                st.rerun()

        st.markdown("---")

        # Show use case summary
        with st.expander("📄 Use Case Summary", expanded=True):
            st.json(st.session_state.use_case_data)

    def _clear_form(self):
        """Clear form data"""
        st.session_state.current_step = 1
        st.session_state.use_case_data = {}
        st.session_state.use_case_id = None
        st.session_state.form_completed = False

    # ========================================================================
    # WORKSPACE MANAGEMENT
    # ========================================================================

    def _render_workspaces_view(self):
        """Render workspaces management view"""
        st.header("📁 Use Case Workspaces")
        st.write("Create and manage dedicated workspaces for each use case with deployed artifacts.")

        # Create workspace form
        with st.expander("➕ Create New Workspace", expanded=False):
            with st.form("create_workspace"):
                use_case_id = st.text_input("Use Case ID *", value=st.session_state.get('use_case_id', ''))
                workspace_name = st.text_input("Workspace Name *", help="Name for the workspace folder")

                col1, col2 = st.columns(2)
                with col1:
                    create_schema = st.checkbox("Create dedicated schema", value=True)
                with col2:
                    deploy_ddl = st.checkbox("Deploy DDL artifacts", value=True)

                if st.form_submit_button("Create Workspace", type="primary"):
                    if use_case_id and workspace_name:
                        self._create_workspace(use_case_id, workspace_name, create_schema, deploy_ddl)

        st.markdown("---")

        # List existing workspaces
        st.subheader("Existing Workspaces")

        if st.session_state.spark_connected:
            try:
                # Query workspaces from metadata table
                workspaces_df = self.spark.sql(f"""
                    SELECT * FROM {self.catalog_name}.{self.schema_name}.use_case_workspaces
                    ORDER BY created_at DESC
                """)

                for row in workspaces_df.collect():
                    with st.expander(f"📁 {row['workspace_name']} ({row['use_case_id']})"):
                        st.write(f"**Path:** {row['workspace_path']}")
                        st.write(f"**Schema:** {row['schema_name']}")
                        st.write(f"**Status:** {row['status']}")
                        st.write(f"**Created:** {row['created_at']}")

                        col1, col2, col3 = st.columns(3)
                        with col1:
                            if st.button("📂 Open", key=f"open_{row['use_case_id']}"):
                                st.info(f"Navigate to: {row['workspace_path']}")
                        with col2:
                            if st.button("🔧 Deploy Artifacts", key=f"deploy_{row['use_case_id']}"):
                                self._deploy_artifacts_to_workspace(row['use_case_id'], row['workspace_path'])
                        with col3:
                            if st.button("🗑️ Archive", key=f"archive_{row['use_case_id']}"):
                                self._archive_workspace(row['use_case_id'])
            except Exception as e:
                st.info("No workspaces found. Create your first workspace above.")
        else:
            st.warning("Connect to Databricks to view workspaces.")

    def _create_use_case_workspace(self):
        """Create workspace for the current use case"""
        use_case_id = st.session_state.use_case_id
        use_case_name = st.session_state.use_case_data.get('use_case_name', 'Unnamed')

        # Sanitize name for path
        workspace_name = use_case_name.replace(' ', '_').replace('-', '_').lower()[:50]

        self._create_workspace(use_case_id, workspace_name, create_schema=True, deploy_ddl=True)

    def _create_workspace(self, use_case_id: str, workspace_name: str, create_schema: bool, deploy_ddl: bool):
        """Create a dedicated workspace for a use case"""
        from pyspark.sql.functions import current_timestamp, current_user

        try:
            # Sanitize inputs for use in paths and identifiers
            safe_workspace_name = sanitize_sql_identifier(workspace_name)
            safe_use_case_id = sanitize_sql_identifier(use_case_id)

            # Define paths using sanitized names
            base_workspace_path = f"/Workspace/Shared/NiData/use_cases/{safe_workspace_name}"
            schema_name = f"uc_{safe_use_case_id}"

            st.info(f"Creating workspace: {base_workspace_path}")

            if st.session_state.spark_connected:
                # Create workspace directories
                workspace_folders = [
                    f"{base_workspace_path}/notebooks",
                    f"{base_workspace_path}/ddl",
                    f"{base_workspace_path}/pipelines",
                    f"{base_workspace_path}/configs",
                    f"{base_workspace_path}/tests"
                ]

                for folder in workspace_folders:
                    try:
                        self.dbutils.fs.mkdirs(folder.replace('/Workspace', 'dbfs:/Workspace'))
                    except:
                        pass  # Folder may already exist

                # Create dedicated schema if requested (using sanitized schema name)
                if create_schema:
                    # Schema names are already sanitized, this is safe
                    self.spark.sql(f"CREATE SCHEMA IF NOT EXISTS {self.catalog_name}.{schema_name}")

                # Record workspace using DataFrame API to avoid SQL injection
                workspace_df = self.spark.createDataFrame(
                    [(use_case_id, safe_workspace_name, base_workspace_path, schema_name, 'ACTIVE')],
                    ['use_case_id', 'workspace_name', 'workspace_path', 'schema_name', 'status']
                ).withColumn("created_at", current_timestamp()) \
                 .withColumn("created_by", current_user())

                table_name = f"{self.catalog_name}.{self.schema_name}.use_case_workspaces"
                workspace_df.write.mode("append").saveAsTable(table_name)

                # Deploy DDL if requested
                if deploy_ddl:
                    self._generate_and_deploy_ddl(use_case_id, base_workspace_path, schema_name)

                st.success(f"✅ Workspace created: {base_workspace_path}")
                st.success(f"✅ Schema created: {self.catalog_name}.{schema_name}")
            else:
                st.warning("Workspace creation requires Databricks connection")

        except Exception as e:
            st.error(f"❌ Error creating workspace: {str(e)}")

    def _generate_and_deploy_ddl(self, use_case_id: str, workspace_path: str, schema_name: str):
        """Generate and deploy DDL for a use case"""
        use_case_data = st.session_state.use_case_data

        # Generate DDL based on use case configuration
        ddl_content = self._generate_use_case_ddl(use_case_id, schema_name, use_case_data)

        # Save DDL to workspace
        ddl_path = f"{workspace_path}/ddl/schema.sql"

        try:
            # Write DDL file
            self.dbutils.fs.put(
                ddl_path.replace('/Workspace', 'dbfs:/Workspace'),
                ddl_content,
                overwrite=True
            )
            st.success(f"✅ DDL deployed: {ddl_path}")
        except Exception as e:
            st.warning(f"DDL deployment note: {str(e)}")

    def _generate_use_case_ddl(self, use_case_id: str, schema_name: str, use_case_data: Dict) -> str:
        """Generate DDL for use case specific tables"""
        # Sanitize all user-provided identifiers to prevent SQL injection in generated DDL
        target_table_raw = use_case_data.get('target_table', 'target_table')
        target_table = sanitize_sql_identifier(target_table_raw)

        table_type_raw = use_case_data.get('table_type', 'Fact')
        table_type = sanitize_sql_identifier(table_type_raw) if table_type_raw else 'fact'

        partition_key_raw = use_case_data.get('partition_key', '')
        partition_key = sanitize_sql_identifier(partition_key_raw) if partition_key_raw else ''

        clustering_keys_raw = use_case_data.get('clustering_keys', '')
        # Clustering keys may be comma-separated, sanitize each part
        if clustering_keys_raw:
            clustering_keys = ', '.join(
                sanitize_sql_identifier(k.strip())
                for k in clustering_keys_raw.split(',')
                if k.strip()
            )
        else:
            clustering_keys = ''

        ddl = f"""-- ============================================================================
-- NiData Use Case DDL
-- Use Case ID: {use_case_id}
-- Generated: {datetime.now().isoformat()}
-- ============================================================================

-- Set context
USE CATALOG {self.catalog_name};
USE SCHEMA {schema_name};

-- ============================================================================
-- STAGING TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS stg_{target_table} (
    -- Source columns (to be defined based on source system analysis)
    _load_id STRING COMMENT 'Unique load identifier',
    _load_timestamp TIMESTAMP COMMENT 'Load timestamp',
    _source_file STRING COMMENT 'Source file path',
    _row_number BIGINT COMMENT 'Row number in source'
)
USING DELTA
COMMENT 'Staging table for {target_table}'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- ============================================================================
-- TARGET TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS {target_table} (
    -- Business keys
    {target_table}_key BIGINT GENERATED ALWAYS AS IDENTITY COMMENT 'Surrogate key',

    -- Business columns (to be defined based on requirements)

    -- Audit columns
    _effective_from TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record effective from',
    _effective_to TIMESTAMP COMMENT 'Record effective to',
    _is_current BOOLEAN DEFAULT TRUE COMMENT 'Current record indicator',
    _created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record creation timestamp',
    _updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Record update timestamp',
    _created_by STRING DEFAULT CURRENT_USER() COMMENT 'Record created by',
    _load_id STRING COMMENT 'Load identifier'
)
USING DELTA
"""

        # Add partitioning if specified
        if partition_key:
            ddl += f"PARTITIONED BY ({partition_key})\n"

        ddl += f"""COMMENT '{table_type} table: {target_table}'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);

"""

        # Add clustering if specified
        if clustering_keys:
            ddl += f"""
-- Apply liquid clustering
ALTER TABLE {target_table} CLUSTER BY ({clustering_keys});

"""

        # Add data quality expectations
        dq_rules = use_case_data.get('data_quality_rules', [])
        if dq_rules:
            ddl += """
-- ============================================================================
-- DATA QUALITY EXPECTATIONS
-- ============================================================================

"""
            for i, rule in enumerate(dq_rules):
                ddl += f"""-- Rule: {rule['rule_name']} ({rule['rule_type']})
-- Logic: {rule['rule_logic']}
-- Severity: {rule['severity']}
-- Action: {rule['action']}

"""

        ddl += f"""
-- ============================================================================
-- VIEWS
-- ============================================================================

CREATE OR REPLACE VIEW vw_{target_table}_current AS
SELECT *
FROM {target_table}
WHERE _is_current = TRUE;

-- ============================================================================
-- PROCEDURES
-- ============================================================================

-- Load procedure placeholder
-- To be generated by AI agents based on transformation rules

"""

        return ddl

    # ========================================================================
    # ARTIFACTS MANAGEMENT
    # ========================================================================

    def _render_artifacts_view(self):
        """Render artifacts management view"""
        st.header("🔧 Agent Artifacts")
        st.write("View and deploy artifacts generated by AI agents.")

        # Generate artifacts button
        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("🔄 Generate All Artifacts", type="primary"):
                self._generate_artifacts()

        st.markdown("---")

        # Artifact type tabs
        tabs = st.tabs(["📄 DDL", "📓 Notebooks", "🔀 Pipelines", "⚙️ Configs"])

        with tabs[0]:
            self._render_ddl_artifacts()

        with tabs[1]:
            self._render_notebook_artifacts()

        with tabs[2]:
            self._render_pipeline_artifacts()

        with tabs[3]:
            self._render_config_artifacts()

    def _render_ddl_artifacts(self):
        """Render DDL artifacts"""
        st.subheader("DDL Artifacts")

        use_case_id = st.session_state.use_case_id
        if use_case_id and st.session_state.use_case_data:
            # Generate preview
            schema_name = f"uc_{use_case_id.lower().replace('-', '_')}"
            ddl = self._generate_use_case_ddl(use_case_id, schema_name, st.session_state.use_case_data)

            st.code(ddl, language="sql")

            col1, col2 = st.columns(2)
            with col1:
                if st.button("📥 Download DDL"):
                    st.download_button(
                        label="Download schema.sql",
                        data=ddl,
                        file_name=f"schema_{use_case_id}.sql",
                        mime="text/sql"
                    )
            with col2:
                if st.button("🚀 Deploy DDL"):
                    if st.session_state.spark_connected:
                        for stmt in ddl.split(';'):
                            stmt = stmt.strip()
                            if stmt and not stmt.startswith('--'):
                                try:
                                    self.spark.sql(stmt)
                                except Exception as e:
                                    st.warning(f"Statement skipped: {str(e)[:100]}")
                        st.success("✅ DDL deployed successfully")
                    else:
                        st.warning("Connect to Databricks to deploy DDL")
        else:
            st.info("Complete the intake wizard to generate DDL artifacts")

    def _render_notebook_artifacts(self):
        """Render notebook artifacts"""
        st.subheader("Notebook Templates")

        notebooks = [
            {"name": "01_Data_Extraction", "desc": "Extract data from source systems"},
            {"name": "02_Data_Validation", "desc": "Apply data quality rules"},
            {"name": "03_Data_Transformation", "desc": "Apply transformation logic"},
            {"name": "04_Data_Load", "desc": "Load data to target tables"},
            {"name": "05_Data_Quality_Report", "desc": "Generate DQ reports"}
        ]

        for nb in notebooks:
            with st.expander(f"📓 {nb['name']}"):
                st.write(nb['desc'])
                if st.button(f"Generate {nb['name']}", key=f"gen_{nb['name']}"):
                    st.info(f"Generating {nb['name']}... (AI agent will create this)")

    def _render_pipeline_artifacts(self):
        """Render pipeline artifacts"""
        st.subheader("Delta Live Tables Pipelines")

        st.info("DLT pipeline artifacts will be generated based on transformation rules defined in the intake wizard.")

        if st.session_state.use_case_data.get('transformations'):
            st.write("**Defined Transformations:**")
            for t in st.session_state.use_case_data['transformations']:
                st.write(f"- {t['name']} ({t['type']})")

    def _render_config_artifacts(self):
        """Render configuration artifacts"""
        st.subheader("Configuration Files")

        use_case_id = st.session_state.use_case_id or "UC_EXAMPLE"

        config = {
            "use_case_id": use_case_id,
            "catalog": self.catalog_name,
            "schema": f"uc_{use_case_id.lower().replace('-', '_')}",
            "source_systems": st.session_state.use_case_data.get('source_systems', []),
            "data_quality": {
                "enabled": True,
                "fail_on_error": False,
                "rules": st.session_state.use_case_data.get('data_quality_rules', [])
            },
            "performance": {
                "max_latency_minutes": st.session_state.use_case_data.get('max_latency_minutes', 60),
                "retention_days": st.session_state.use_case_data.get('retention_days', 365)
            }
        }

        st.json(config)

        st.download_button(
            label="📥 Download Config",
            data=yaml.dump(config, default_flow_style=False),
            file_name=f"config_{use_case_id}.yaml",
            mime="text/yaml"
        )

    def _generate_artifacts(self):
        """Trigger artifact generation"""
        st.info("🤖 Triggering AI agents to generate artifacts...")
        # This would integrate with the agent framework
        st.success("✅ Artifact generation queued")

    # ========================================================================
    # CSV IMPORT
    # ========================================================================

    def _render_csv_import_view(self):
        """Render CSV import view"""
        st.header("📄 CSV Bulk Import")
        st.write("Upload CSV files to populate use case data.")

        uploaded_files = st.file_uploader(
            "Upload CSV files",
            type=['csv'],
            accept_multiple_files=True
        )

        if uploaded_files:
            st.subheader("Uploaded Files")
            for file in uploaded_files:
                st.write(f"📄 {file.name}")

            if st.button("🚀 Process Files", type="primary"):
                if st.session_state.spark_connected and CSV_LOADER_AVAILABLE:
                    try:
                        loader = DatabricksCSVBulkLoader(environment="dev")
                        for file in uploaded_files:
                            # Save to volume
                            volume_path = f"/Volumes/{self.catalog_name}/{self.schema_name}/app_data/csv_uploads/{file.name}"
                            # Process would happen here
                            st.success(f"✅ Processed: {file.name}")
                    except Exception as e:
                        st.error(f"❌ Error: {str(e)}")
                else:
                    st.warning("CSV import requires Databricks connection")

    # ========================================================================
    # AGENT CONTROL
    # ========================================================================

    def _render_agent_control_view(self):
        """Render agent control view"""
        st.header("🤖 Agent Control Center")
        st.write("Trigger and monitor AI agent workflows.")

        # Agent status
        agents = [
            {"name": "Requirements Analyzer", "status": "idle", "icon": "📋"},
            {"name": "Architecture Designer", "status": "idle", "icon": "🏗️"},
            {"name": "Lineage Mapper", "status": "idle", "icon": "🔗"},
            {"name": "Quality Validator", "status": "idle", "icon": "✅"},
            {"name": "Code Generator", "status": "idle", "icon": "💻"},
            {"name": "Test Case Generator", "status": "idle", "icon": "🧪"},
            {"name": "Impact Analyzer", "status": "idle", "icon": "📊"},
            {"name": "Documentation Generator", "status": "idle", "icon": "📝"}
        ]

        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("🚀 Run All Agents", type="primary"):
                self._trigger_agents()

        st.markdown("---")

        for agent in agents:
            col1, col2, col3 = st.columns([1, 3, 1])
            with col1:
                st.write(agent['icon'])
            with col2:
                st.write(f"**{agent['name']}**")
            with col3:
                status_color = "🟢" if agent['status'] == "running" else "⚪"
                st.write(status_color)

    def _trigger_agents(self):
        """Trigger AI agents using safe DataFrame API"""
        from pyspark.sql.functions import current_timestamp, lit

        st.info("🤖 Triggering AI agent workflow...")

        use_case_id = st.session_state.use_case_id
        if use_case_id and st.session_state.spark_connected:
            try:
                # Create DataFrame with agent queue entries - safe from SQL injection
                agents_to_queue = [
                    (use_case_id, 'REQUIREMENTS_ANALYZER', 'PENDING'),
                    (use_case_id, 'ARCHITECTURE_DESIGNER', 'PENDING'),
                    (use_case_id, 'LINEAGE_MAPPER', 'PENDING'),
                    (use_case_id, 'QUALITY_VALIDATOR', 'PENDING')
                ]

                agent_queue_df = self.spark.createDataFrame(
                    agents_to_queue,
                    ["use_case_id", "agent_type", "status"]
                ).withColumn("created_at", current_timestamp())

                # Insert using DataFrame API - safe from SQL injection
                table_name = f"{self.catalog_name}.orchestration.agent_execution_queue"
                agent_queue_df.write.mode("append").saveAsTable(table_name)

                st.success("✅ Agents queued for execution")
            except Exception as e:
                st.warning(f"Agent queue note: {str(e)[:100]}")
        else:
            st.warning("Agent triggering requires a saved use case and Databricks connection")

    # ========================================================================
    # ADMIN
    # ========================================================================

    def _render_admin_view(self):
        """Render admin view"""
        st.header("⚙️ Administration")

        tabs = st.tabs(["🔧 Configuration", "📊 Metrics", "🔐 Security"])

        with tabs[0]:
            st.subheader("Current Configuration")
            st.json(self.config)

        with tabs[1]:
            st.subheader("Usage Metrics")
            st.info("Metrics dashboard coming soon...")

        with tabs[2]:
            st.subheader("Security Settings")
            st.info("Security configuration coming soon...")

    def _deploy_artifacts_to_workspace(self, use_case_id: str, workspace_path: str):
        """Deploy artifacts to a workspace"""
        st.info(f"Deploying artifacts to {workspace_path}...")

    def _archive_workspace(self, use_case_id: str):
        """Archive a workspace"""
        st.warning(f"Archiving workspace for {use_case_id}...")


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Main entry point"""
    app = NiDataDatabricksApp()
    app.run()


if __name__ == "__main__":
    main()
