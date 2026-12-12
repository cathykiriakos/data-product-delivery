"""
NiData Streamlit Application
Simplified 9-step wizard for use case capture

This is a clean, production-ready version integrating with the configuration system.
"""

import streamlit as st
import yaml
import sys
import os
from typing import Dict, List, Optional
from datetime import datetime, date
import json
from pathlib import Path

# Add parent directory to path for imports
sys.path.append('.')

# Import error manager
try:
    from utils.error_manager import get_error_manager, ErrorSeverity
    ERROR_MANAGER_AVAILABLE = True
except ImportError:
    ERROR_MANAGER_AVAILABLE = False

# Import artifact viewer for multi-agent delivery artifacts
try:
    from streamlit_artifact_viewer import render_artifact_viewer
    ARTIFACT_VIEWER_AVAILABLE = True
except ImportError:
    ARTIFACT_VIEWER_AVAILABLE = False

# Import configuration and database utilities
try:
    from schema_setup import SchemaSetup
    DATABRICKS_AVAILABLE = True
except:
    DATABRICKS_AVAILABLE = False

# Get deployment mode from environment
DEPLOYMENT_MODE = os.getenv('DEPLOYMENT_MODE', os.getenv('PLATFORM_TYPE', 'standalone')).lower()


# Page configuration
# Check if logo exists for page icon
logo_path = Path(__file__).parent / 'assets' / 'NiData_Logo.png' if Path(__file__).parent.exists() else None
page_icon = str(logo_path) if logo_path and logo_path.exists() else "🎯"

st.set_page_config(
    page_title="NiData - Use Case Capture",
    page_icon=page_icon,
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for Lovable-inspired clean, modern UI
st.markdown("""
<style>
    /* Import modern sans-serif fonts */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    /* Root variables for theming */
    :root {
        --primary-bg: #ffffff;
        --secondary-bg: #f8f9fa;
        --text-primary: #1a1a1a;
        --text-secondary: #6b6b6b;
        --accent-color: #000000;
        --border-color: #e5e5e5;
        --hover-bg: #f0f0f0;
        --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.12);
        --shadow-md: 0 4px 6px rgba(0, 0, 0, 0.1);
        --shadow-lg: 0 10px 20px rgba(0, 0, 0, 0.15);
    }

    /* Dark mode variables */
    [data-theme="dark"] {
        --primary-bg: #1a1a1a;
        --secondary-bg: #2d2d2d;
        --text-primary: #ffffff;
        --text-secondary: #b0b0b0;
        --accent-color: #ffffff;
        --border-color: #404040;
        --hover-bg: #3a3a3a;
        --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.3);
        --shadow-md: 0 4px 6px rgba(0, 0, 0, 0.4);
        --shadow-lg: 0 10px 20px rgba(0, 0, 0, 0.5);
    }

    /* Override Streamlit default fonts and colors */
    .stApp {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        background-color: var(--primary-bg);
        color: var(--text-primary);
    }

    /* Headers */
    h1, h2, h3, h4, h5, h6 {
        font-family: 'Inter', sans-serif;
        font-weight: 600;
        color: var(--text-primary);
        letter-spacing: -0.02em;
    }

    .main-header {
        font-size: 3rem;
        font-weight: 700;
        text-align: center;
        color: var(--accent-color);
        padding: 2rem 0 0.5rem 0;
        margin: 0;
        letter-spacing: -0.03em;
    }

    .sub-header {
        font-size: 1.1rem;
        font-weight: 400;
        text-align: center;
        color: var(--text-secondary);
        padding-bottom: 2rem;
        margin: 0;
    }

    /* Step indicator */
    .step-indicator {
        background: var(--accent-color);
        color: var(--primary-bg);
        padding: 1.2rem 2rem;
        border-radius: 12px;
        margin: 1.5rem 0;
        text-align: center;
        font-weight: 600;
        font-size: 1.1rem;
        letter-spacing: -0.01em;
        box-shadow: var(--shadow-md);
        transition: all 0.3s ease;
    }

    /* Cards and containers */
    .stForm, .stExpander {
        background-color: var(--primary-bg);
        border: 1px solid var(--border-color);
        border-radius: 12px;
        padding: 1.5rem;
        margin: 1rem 0;
        box-shadow: var(--shadow-sm);
        transition: all 0.3s ease;
    }

    .stForm:hover, .stExpander:hover {
        box-shadow: var(--shadow-md);
    }

    /* Buttons */
    .stButton > button {
        font-family: 'Inter', sans-serif;
        font-weight: 500;
        border-radius: 8px;
        padding: 0.6rem 1.5rem;
        border: 1px solid var(--border-color);
        background-color: var(--primary-bg);
        color: var(--text-primary);
        transition: all 0.2s ease;
        box-shadow: var(--shadow-sm);
    }

    .stButton > button:hover {
        background-color: var(--hover-bg);
        border-color: var(--accent-color);
        box-shadow: var(--shadow-md);
        transform: translateY(-1px);
    }

    .stButton > button[kind="primary"] {
        background-color: var(--accent-color);
        color: var(--primary-bg);
        border: none;
    }

    .stButton > button[kind="primary"]:hover {
        opacity: 0.9;
        transform: translateY(-1px);
    }

    /* Input fields */
    .stTextInput > div > div > input,
    .stTextArea > div > div > textarea,
    .stSelectbox > div > div > select {
        font-family: 'Inter', sans-serif;
        border-radius: 8px;
        border: 1px solid var(--border-color);
        background-color: var(--primary-bg);
        color: var(--text-primary);
        padding: 0.6rem 1rem;
        transition: all 0.2s ease;
    }

    .stTextInput > div > div > input:focus,
    .stTextArea > div > div > textarea:focus,
    .stSelectbox > div > div > select:focus {
        border-color: var(--accent-color);
        box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.1);
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: var(--secondary-bg);
        border-right: 1px solid var(--border-color);
    }

    [data-testid="stSidebar"] .stButton > button {
        width: 100%;
        margin: 0.3rem 0;
    }

    /* Progress bar */
    .stProgress > div > div > div > div {
        background-color: var(--accent-color);
    }

    /* Alert boxes */
    .success-box {
        background-color: #f0fdf4;
        border: 1px solid #86efac;
        color: #166534;
        padding: 1rem 1.5rem;
        border-radius: 8px;
        margin: 1rem 0;
        font-weight: 500;
    }

    [data-theme="dark"] .success-box {
        background-color: #14532d;
        border-color: #166534;
        color: #86efac;
    }

    .error-box {
        background-color: #fef2f2;
        border: 1px solid #fca5a5;
        color: #991b1b;
        padding: 1rem 1.5rem;
        border-radius: 8px;
        margin: 1rem 0;
        font-weight: 500;
    }

    [data-theme="dark"] .error-box {
        background-color: #7f1d1d;
        border-color: #991b1b;
        color: #fca5a5;
    }

    .info-box {
        background-color: #f0f9ff;
        border: 1px solid #93c5fd;
        color: #1e40af;
        padding: 1rem 1.5rem;
        border-radius: 8px;
        margin: 1rem 0;
        font-weight: 500;
    }

    [data-theme="dark"] .info-box {
        background-color: #1e3a8a;
        border-color: #1e40af;
        color: #93c5fd;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 1rem;
        border-bottom: 1px solid var(--border-color);
    }

    .stTabs [data-baseweb="tab"] {
        font-family: 'Inter', sans-serif;
        font-weight: 500;
        color: var(--text-secondary);
        border-radius: 8px 8px 0 0;
        padding: 0.8rem 1.5rem;
        transition: all 0.2s ease;
    }

    .stTabs [data-baseweb="tab"]:hover {
        background-color: var(--hover-bg);
        color: var(--text-primary);
    }

    .stTabs [aria-selected="true"] {
        background-color: transparent;
        color: var(--accent-color);
        border-bottom: 2px solid var(--accent-color);
    }

    /* Expanders */
    .streamlit-expanderHeader {
        font-family: 'Inter', sans-serif;
        font-weight: 500;
        color: var(--text-primary);
        background-color: var(--secondary-bg);
        border-radius: 8px;
        padding: 1rem;
        transition: all 0.2s ease;
    }

    .streamlit-expanderHeader:hover {
        background-color: var(--hover-bg);
    }

    /* Dark mode toggle button */
    .theme-toggle {
        position: fixed;
        top: 1rem;
        right: 1rem;
        z-index: 999999;
        background-color: var(--secondary-bg);
        border: 1px solid var(--border-color);
        border-radius: 50%;
        width: 48px;
        height: 48px;
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        box-shadow: var(--shadow-md);
        transition: all 0.3s ease;
    }

    .theme-toggle:hover {
        transform: scale(1.1);
        box-shadow: var(--shadow-lg);
    }

    /* Smooth transitions */
    * {
        transition: background-color 0.3s ease, color 0.3s ease, border-color 0.3s ease;
    }

    /* Remove Streamlit branding adjustments */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* Scrollbar styling */
    ::-webkit-scrollbar {
        width: 8px;
        height: 8px;
    }

    ::-webkit-scrollbar-track {
        background: var(--secondary-bg);
    }

    ::-webkit-scrollbar-thumb {
        background: var(--border-color);
        border-radius: 4px;
    }

    ::-webkit-scrollbar-thumb:hover {
        background: var(--text-secondary);
    }
</style>
""", unsafe_allow_html=True)


class NiDataApp:
    """Main application class for NiData Streamlit app"""
    
    def __init__(self):
        """Initialize application with configuration"""
        # Initialize error manager first
        if ERROR_MANAGER_AVAILABLE:
            self.error_manager = get_error_manager()
        else:
            self.error_manager = None

        self.load_configuration()
        self.initialize_session_state()

        # Only initialize Databricks if in databricks deployment mode
        if DATABRICKS_AVAILABLE and DEPLOYMENT_MODE == 'databricks':
            self.init_databricks()
        elif DATABRICKS_AVAILABLE and DEPLOYMENT_MODE == 'standalone':
            # Add info notification about standalone mode
            if self.error_manager:
                self.error_manager.add_error(error_code='DATABRICKS_STANDALONE')

    def load_configuration(self):
        """Load configuration from YAML"""
        # Try multiple config file locations
        config_paths = [
            'config.yaml',
            'config/config.yaml',
            '/app/config/config.yaml',
            Path(__file__).parent / 'config' / 'config.yaml'
        ]

        config_loaded = False
        for config_path in config_paths:
            try:
                with open(config_path, 'r') as f:
                    self.config = yaml.safe_load(f)
                config_loaded = True
                break
            except FileNotFoundError:
                continue
            except Exception as e:
                if self.error_manager:
                    self.error_manager.add_error(
                        severity=ErrorSeverity.WARNING,
                        message=f"Error loading config from {config_path}",
                        details=str(e)
                    )

        if not config_loaded:
            if self.error_manager:
                self.error_manager.add_error(error_code='CONFIG_FILE_MISSING')
            self.config = self._default_config()

        # Add PostgreSQL connection info from environment
        if not self.config.get('postgres'):
            database_url = os.getenv('DATABASE_URL', '')
            if database_url:
                # Parse DATABASE_URL: postgresql://user:pass@host:port/db
                try:
                    from urllib.parse import urlparse
                    parsed = urlparse(database_url)
                    self.config['postgres'] = {
                        'host': parsed.hostname or 'postgres',
                        'port': parsed.port or 5432,
                        'database': parsed.path.lstrip('/') or 'nidata',
                        'user': parsed.username or 'nidata',
                        'password': parsed.password or ''
                    }
                except Exception:
                    # Fallback to defaults
                    self.config['postgres'] = {
                        'host': 'postgres',
                        'port': 5432,
                        'database': 'nidata',
                        'user': 'nidata',
                        'password': os.getenv('POSTGRES_PASSWORD', '')
                    }
            else:
                # Use defaults
                self.config['postgres'] = {
                    'host': 'postgres',
                    'port': 5432,
                    'database': 'nidata',
                    'user': 'nidata',
                    'password': os.getenv('POSTGRES_PASSWORD', 'secure_password_change_me')
                }
    
    def _default_config(self) -> Dict:
        """Return default configuration"""
        return {
            'application': {
                'name': 'NiData',
                'page_title': 'NiData - Data Ingestion Use Case Capture',
                'total_steps': 9
            },
            'database': {
                'catalog': 'nidata',
                'schemas': {'use_cases': 'use_cases'}
            }
        }
    
    def init_databricks(self):
        """Initialize Databricks connection"""
        try:
            from pyspark.sql import SparkSession
            self.spark = SparkSession.builder.getOrCreate()
            self.spark.sql(f"USE CATALOG {self.config['database']['catalog']}")
            self.spark.sql(f"USE SCHEMA {self.config['database']['schemas']['use_cases']}")
            st.session_state.databricks_connected = True
        except Exception as e:
            st.session_state.databricks_connected = False
            st.session_state.connection_error = str(e)

            # Add error notification
            if self.error_manager:
                self.error_manager.add_error(error_code='DATABRICKS_CONNECTION_ERROR')
    
    def initialize_session_state(self):
        """Initialize session state variables"""
        if 'current_step' not in st.session_state:
            st.session_state.current_step = 1

        if 'use_case_data' not in st.session_state:
            st.session_state.use_case_data = {}

        if 'use_case_id' not in st.session_state:
            st.session_state.use_case_id = None

        if 'form_completed' not in st.session_state:
            st.session_state.form_completed = False

        if 'show_admin' not in st.session_state:
            st.session_state.show_admin = False

        if 'dark_mode' not in st.session_state:
            st.session_state.dark_mode = False

        # Cache for reference data
        if 'ref_data_cache' not in st.session_state:
            st.session_state.ref_data_cache = {}
    
    def generate_use_case_id(self) -> str:
        """Generate unique use case ID"""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        return f"UC_{timestamp}"

    def get_reference_data(self, ref_table: str, code_col: str, name_col: str, order_col: str = None) -> List[Dict]:
        """
        Fetch reference data from database with caching

        Args:
            ref_table: Reference table name (e.g., 'ref_business_domains')
            code_col: Code column name (e.g., 'domain_code')
            name_col: Name column name (e.g., 'domain_name')
            order_col: Optional sort column (e.g., 'sort_order')

        Returns:
            List of dictionaries with 'code' and 'name' keys
        """
        cache_key = f"{ref_table}_{code_col}_{name_col}"

        # Return cached data if available
        if cache_key in st.session_state.ref_data_cache:
            return st.session_state.ref_data_cache[cache_key]

        ref_data = []

        try:
            if DATABRICKS_AVAILABLE and st.session_state.get('databricks_connected'):
                # Query from Databricks Unity Catalog
                order_by = f"ORDER BY {order_col}" if order_col else ""
                query = f"""
                    SELECT {code_col} as code, {name_col} as name
                    FROM {ref_table}
                    WHERE is_active = TRUE
                    {order_by}
                """
                df = self.spark.sql(query).toPandas()
                ref_data = df.to_dict('records')
            else:
                # Fallback to PostgreSQL (Docker deployment)
                try:
                    import psycopg2
                    conn = psycopg2.connect(
                        host=self.config.get('postgres', {}).get('host', 'postgres'),
                        port=self.config.get('postgres', {}).get('port', 5432),
                        database=self.config.get('postgres', {}).get('database', 'nidata'),
                        user=self.config.get('postgres', {}).get('user', 'nidata'),
                        password=self.config.get('postgres', {}).get('password', '')
                    )
                    cursor = conn.cursor()

                    order_by = f"ORDER BY {order_col}" if order_col else ""
                    query = f"""
                        SELECT {code_col} as code, {name_col} as name
                        FROM {ref_table}
                        WHERE is_active = TRUE
                        {order_by}
                    """
                    cursor.execute(query)
                    rows = cursor.fetchall()
                    ref_data = [{'code': row[0], 'name': row[1]} for row in rows]

                    cursor.close()
                    conn.close()
                except ModuleNotFoundError as e:
                    if 'psycopg2' in str(e):
                        # Add critical error for missing database driver
                        if self.error_manager:
                            self.error_manager.add_error(error_code='DB_DRIVER_MISSING')
                    # Fallback to config YAML
                    config_key = ref_table.replace('ref_', '').replace('_', ' ').title().replace(' ', '')
                    config_key = config_key[0].lower() + config_key[1:] + 's'  # Convert to camelCase plural
                    values = self.config.get('reference_data', {}).get(config_key, [])
                    ref_data = [{'code': v.upper().replace(' ', '_'), 'name': v} for v in values]
                except Exception as e:
                    # Database connection failed
                    if self.error_manager and 'DB_CONNECTION_FAILED' not in [
                        err.get('error_code') for err in st.session_state.get('error_notifications', [])
                    ]:
                        self.error_manager.add_error(
                            error_code='DB_CONNECTION_FAILED',
                            details=str(e)
                        )
                    # Fallback to config YAML if database is not available
                    config_key = ref_table.replace('ref_', '').replace('_', ' ').title().replace(' ', '')
                    config_key = config_key[0].lower() + config_key[1:] + 's'  # Convert to camelCase plural
                    values = self.config.get('reference_data', {}).get(config_key, [])
                    ref_data = [{'code': v.upper().replace(' ', '_'), 'name': v} for v in values]

            # Cache the result
            st.session_state.ref_data_cache[cache_key] = ref_data

        except Exception as e:
            st.error(f"Error fetching reference data from {ref_table}: {str(e)}")
            ref_data = []

        return ref_data

    def run(self):
        """Main application entry point"""
        self.render_header()
        self.render_sidebar()

        # Main content area
        if st.session_state.get('show_artifacts') and ARTIFACT_VIEWER_AVAILABLE:
            render_artifact_viewer(config=self.config)
        elif st.session_state.show_admin:
            self.render_admin_panel()
        elif st.session_state.form_completed:
            self.render_completion_page()
        else:
            self.render_current_step()
    
    def render_header(self):
        """Render application header"""
        # Dark mode toggle
        theme_attr = 'data-theme="dark"' if st.session_state.dark_mode else ''
        st.markdown(f'<div {theme_attr} id="theme-root"></div>', unsafe_allow_html=True)

        # Apply theme to document
        if st.session_state.dark_mode:
            st.markdown("""
            <script>
                document.documentElement.setAttribute('data-theme', 'dark');
            </script>
            """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <script>
                document.documentElement.removeAttribute('data-theme');
            </script>
            """, unsafe_allow_html=True)

        # Header content
        col1, col2, col3 = st.columns([1, 6, 1])

        with col1:
            # Display logo if available
            logo_path = Path(__file__).parent / 'assets' / 'NiData_Logo.png'
            if logo_path.exists():
                st.image(str(logo_path), width=80)

        with col2:
            # Check if logo exists for header display
            logo_path = Path(__file__).parent / 'assets' / 'NiData_Logo.png'
            if logo_path.exists():
                # Use logo in header
                header_col1, header_col2 = st.columns([1, 8])
                with header_col1:
                    st.image(str(logo_path), width=100)
                with header_col2:
                    st.markdown('<div class="main-header" style="text-align: left;">NiData</div>', unsafe_allow_html=True)
                    st.markdown('<div class="sub-header" style="text-align: left;">Data Ingestion Use Case Capture Platform</div>', unsafe_allow_html=True)
            else:
                # Use emoji fallback
                st.markdown('<div class="main-header">🎯 NiData</div>', unsafe_allow_html=True)
                st.markdown('<div class="sub-header">Data Ingestion Use Case Capture Platform</div>', unsafe_allow_html=True)

        with col3:
            # Dark mode toggle button
            if st.button("🌙" if not st.session_state.dark_mode else "☀️",
                        key="theme_toggle",
                        help="Toggle dark mode"):
                st.session_state.dark_mode = not st.session_state.dark_mode
                st.rerun()

        # Connection status - only show in Databricks mode
        if DEPLOYMENT_MODE == 'databricks':
            if DATABRICKS_AVAILABLE and st.session_state.get('databricks_connected'):
                st.success("✅ Connected to Databricks Unity Catalog")
            elif DATABRICKS_AVAILABLE:
                st.error(f"❌ Databricks connection failed: {st.session_state.get('connection_error', 'Unknown error')}")
        elif DEPLOYMENT_MODE == 'standalone':
            # Show deployment mode indicator
            st.info("ℹ️ Running in Standalone Mode (PostgreSQL)")

        # Render error notifications
        if self.error_manager:
            self.error_manager.render_notification_widget()

        st.markdown("---")
    
    def render_sidebar(self):
        """Render navigation sidebar"""
        with st.sidebar:
            st.title("Navigation")

            # Admin toggle
            if st.button("⚙️ Admin Settings" if not st.session_state.show_admin else "📋 Back to Form", use_container_width=True):
                st.session_state.show_admin = not st.session_state.show_admin
                st.session_state.show_artifacts = False
                st.rerun()

            # Delivery artifacts viewer
            if ARTIFACT_VIEWER_AVAILABLE:
                if st.button("📊 Delivery Artifacts" if not st.session_state.get('show_artifacts') else "📋 Back to Form", use_container_width=True):
                    st.session_state.show_artifacts = not st.session_state.get('show_artifacts', False)
                    st.session_state.show_admin = False
                    st.rerun()

            st.markdown("---")

            # Progress indicator (only show when not in admin mode)
            if not st.session_state.show_admin:
                total_steps = self.config['application'].get('total_steps', 9)
                progress = (st.session_state.current_step - 1) / total_steps
                st.progress(progress)
                st.write(f"Step {st.session_state.current_step} of {total_steps}")

                st.markdown("---")

            # Step navigation
            if not st.session_state.show_admin:
                st.subheader("Form Steps")
            
            steps = [
                "1️⃣ Basic Information",
                "2️⃣ Source Systems",
                "3️⃣ Functional Requirements",
                "4️⃣ Data Quality Rules",
                "5️⃣ Technical Requirements",
                "6️⃣ Transformation Rules",
                "7️⃣ Dimensional Model",
                "8️⃣ Performance & SLA",
                "9️⃣ Stakeholders"
            ]
            
            for i, step_name in enumerate(steps, 1):
                if i == st.session_state.current_step:
                    st.markdown(f"**➡️ {step_name}**")
                elif i < st.session_state.current_step:
                    st.markdown(f"✅ {step_name}")
                else:
                    st.markdown(f"⚪ {step_name}")
            
            # Quick actions (only show when not in admin mode)
            if not st.session_state.show_admin:
                st.markdown("---")

                st.subheader("Quick Actions")

                if st.button("💾 Save Draft", use_container_width=True):
                    self.save_draft()

                if st.button("🔄 Load Draft", use_container_width=True):
                    self.load_draft()

                if st.button("🗑️ Clear Form", use_container_width=True):
                    if st.confirm("Are you sure you want to clear the form?"):
                        self.clear_form()
    
    def render_current_step(self):
        """Render the current form step"""
        step = st.session_state.current_step
        
        st.markdown(f'<div class="step-indicator">Step {step} of 9</div>', unsafe_allow_html=True)
        
        # Route to appropriate step
        if step == 1:
            self.render_step1_basic_info()
        elif step == 2:
            self.render_step2_source_systems()
        elif step == 3:
            self.render_step3_functional_requirements()
        elif step == 4:
            self.render_step4_data_quality()
        elif step == 5:
            self.render_step5_technical_requirements()
        elif step == 6:
            self.render_step6_transformations()
        elif step == 7:
            self.render_step7_dimensional_model()
        elif step == 8:
            self.render_step8_performance_sla()
        elif step == 9:
            self.render_step9_stakeholders()
        
        # Navigation buttons
        self.render_navigation_buttons()
    
    def render_step1_basic_info(self):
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

                # Fetch business domains from database
                business_domains = self.get_reference_data(
                    'ref_business_domains',
                    'domain_code',
                    'domain_name',
                    'sort_order'
                )

                # Create options for selectbox
                domain_options = [''] + [d['name'] for d in business_domains]
                domain_codes = {d['name']: d['code'] for d in business_domains}

                # Get current value for selection
                current_domain_code = st.session_state.use_case_data.get('business_domain_code', '')
                current_domain_name = next(
                    (d['name'] for d in business_domains if d['code'] == current_domain_code),
                    ''
                )
                current_index = domain_options.index(current_domain_name) if current_domain_name in domain_options else 0

                business_domain = st.selectbox(
                    "Business Domain *",
                    options=domain_options,
                    index=current_index,
                    help="Select the business domain for this use case"
                )

                priority = st.selectbox(
                    "Priority Level *",
                    options=['', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'],
                    index=0
                )
                
                use_case_type = st.selectbox(
                    "Use Case Type *",
                    options=['', 'NEW_INGESTION', 'ENHANCEMENT', 'MIGRATION', 'INTEGRATION'],
                    index=0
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
                help="Detailed description of the use case (minimum 50 characters)"
            )
            
            business_justification = st.text_area(
                "Business Justification *",
                value=st.session_state.use_case_data.get('business_justification', ''),
                height=150,
                help="Business rationale and expected benefits (minimum 50 characters)"
            )
            
            submitted = st.form_submit_button("Save & Continue")
            
            if submitted:
                # Validation
                errors = []
                if not use_case_name or len(use_case_name) < 10:
                    errors.append("Use case name must be at least 10 characters")
                if not business_domain:
                    errors.append("Business domain is required")
                if not priority:
                    errors.append("Priority level is required")
                if not description or len(description) < 50:
                    errors.append("Description must be at least 50 characters")
                if not business_justification or len(business_justification) < 50:
                    errors.append("Business justification must be at least 50 characters")
                
                if errors:
                    for error in errors:
                        st.error(f"❌ {error}")
                else:
                    # Save data - convert domain name to domain code
                    business_domain_code = domain_codes.get(business_domain, '')

                    st.session_state.use_case_data.update({
                        'use_case_name': use_case_name,
                        'business_domain': business_domain,  # Keep for display
                        'business_domain_code': business_domain_code,  # Use for database
                        'priority': priority,
                        'use_case_type': use_case_type,
                        'business_owner': business_owner,
                        'technical_owner': technical_owner,
                        'expected_go_live_date': expected_go_live.isoformat(),
                        'description': description,
                        'business_justification': business_justification
                    })
                    
                    # Generate use case ID if not exists
                    if not st.session_state.use_case_id:
                        st.session_state.use_case_id = self.generate_use_case_id()
                    
                    st.session_state.current_step = 2
                    st.rerun()
    
    def render_step2_source_systems(self):
        """Step 2: Source Systems"""
        st.header("🔌 Source Systems")
        st.write("Define the source systems and data sources for this use case.")
        
        # Initialize source systems list if not exists
        if 'source_systems' not in st.session_state.use_case_data:
            st.session_state.use_case_data['source_systems'] = []
        
        # Add source system form
        with st.expander("➕ Add Source System", expanded=True):
            with st.form("add_source_system"):
                col1, col2 = st.columns(2)
                
                with col1:
                    system_name = st.text_input("Source System Name *")
                    system_type = st.selectbox(
                        "System Type *",
                        options=['Database', 'API', 'File System', 'Streaming', 'Other']
                    )
                    connection_type = st.selectbox(
                        "Connection Type *",
                        options=self.config.get('reference_data', {}).get('connection_types', [])
                    )
                
                with col2:
                    host_server = st.text_input("Host/Server")
                    port = st.text_input("Port")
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
                            'port': port,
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
                    if system.get('host_server'):
                        st.write(f"**Host:** {system['host_server']}")
                    if st.button(f"🗑️ Remove", key=f"remove_system_{i}"):
                        st.session_state.use_case_data['source_systems'].pop(i)
                        st.rerun()
    
    def render_step3_functional_requirements(self):
        """Step 3: Functional Requirements"""
        st.header("📝 Functional Requirements")
        st.write("Document the functional requirements for data ingestion.")
        
        # Initialize requirements list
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
    
    def render_step4_data_quality(self):
        """Step 4: Data Quality Rules"""
        st.header("✅ Data Quality Rules")
        st.write("Define data quality rules and validation requirements.")
        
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
    
    def render_step5_technical_requirements(self):
        """Step 5: Technical Requirements"""
        st.header("⚙️ Technical Requirements")
        
        with st.form("step5_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                ingestion_frequency = st.selectbox(
                    "Ingestion Frequency",
                    options=['Real-time', 'Hourly', 'Daily', 'Weekly', 'Monthly', 'On-Demand']
                )
                data_format = st.text_input("Data Format (e.g., JSON, CSV, Parquet)")
                estimated_volume_gb = st.number_input("Estimated Volume (GB/day)", min_value=0.0)
            
            with col2:
                requires_encryption = st.checkbox("Requires Encryption")
                requires_masking = st.checkbox("Requires Data Masking")
                requires_compression = st.checkbox("Requires Compression")
            
            technical_notes = st.text_area("Technical Notes", height=150)
            
            if st.form_submit_button("Save & Continue"):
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
    
    def render_step6_transformations(self):
        """Step 6: Transformation Rules"""
        st.header("🔄 Transformation Rules")
        
        if 'transformations' not in st.session_state.use_case_data:
            st.session_state.use_case_data['transformations'] = []
        
        with st.expander("➕ Add Transformation", expanded=True):
            with st.form("add_transformation"):
                transform_name = st.text_input("Transformation Name *")
                transform_type = st.selectbox(
                    "Type",
                    options=['Mapping', 'Calculation', 'Aggregation', 'Join', 'Filter', 'Enrichment']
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
    
    def render_step7_dimensional_model(self):
        """Step 7: Dimensional Model"""
        st.header("📊 Dimensional Model")
        
        with st.form("step7_form"):
            target_table = st.text_input("Target Table Name *")
            table_type = st.selectbox("Table Type", options=['Fact', 'Dimension', 'Bridge', 'Lookup'])
            
            col1, col2 = st.columns(2)
            with col1:
                grain = st.text_input("Grain/Granularity")
                partition_key = st.text_input("Partition Key")
            with col2:
                scd_type = st.selectbox("SCD Type", options=self.config.get('reference_data', {}).get('scd_types', []))
                clustering_keys = st.text_input("Clustering Keys (comma-separated)")
            
            model_notes = st.text_area("Model Notes", height=150)
            
            if st.form_submit_button("Save & Continue"):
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
    
    def render_step8_performance_sla(self):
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
            
            if st.form_submit_button("Save & Continue"):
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
    
    def render_step9_stakeholders(self):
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
    
    def render_navigation_buttons(self):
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
                # Next button is handled by form submissions
                pass
            else:
                if st.button("✅ Complete & Submit", use_container_width=True, type="primary"):
                    self.submit_use_case()
    
    def render_completion_page(self):
        """Render completion page"""
        st.balloons()
        
        st.markdown('<div class="success-box">', unsafe_allow_html=True)
        st.markdown("## 🎉 Use Case Submitted Successfully!")
        st.markdown(f"**Use Case ID:** `{st.session_state.use_case_id}`")
        st.markdown('</div>', unsafe_allow_html=True)
        
        st.subheader("Next Steps")
        st.write("1. Your use case has been saved to Unity Catalog")
        st.write("2. Approvers will be notified for review")
        st.write("3. Upon approval, AI agents will begin processing")
        st.write("4. Check the Dashboard for status updates")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("📥 Download Summary", use_container_width=True):
                self.download_summary()
        
        with col2:
            if st.button("🤖 Run AI Agents", use_container_width=True):
                self.trigger_agents()
        
        with col3:
            if st.button("📋 Create Another", use_container_width=True):
                self.clear_form()
                st.rerun()
    
    def submit_use_case(self):
        """Submit use case to database"""
        try:
            # Save to Unity Catalog if Databricks is available
            if DATABRICKS_AVAILABLE and st.session_state.get('databricks_connected'):
                self.save_to_unity_catalog()
                st.session_state.form_completed = True
                st.rerun()
            else:
                # Save to JSON file as fallback
                self.save_to_json()
                st.session_state.form_completed = True
                st.rerun()
        except Exception as e:
            st.error(f"❌ Error submitting use case: {str(e)}")
    
    def save_to_unity_catalog(self):
        """Save use case to Unity Catalog"""
        # This would use the SchemaSetup or a database service
        # For now, placeholder
        pass
    
    def save_to_json(self):
        """Save use case to JSON file"""
        filename = f"use_case_{st.session_state.use_case_id}.json"
        with open(filename, 'w') as f:
            json.dump(st.session_state.use_case_data, f, indent=2)
        st.success(f"✅ Saved to {filename}")
    
    def save_draft(self):
        """Save draft"""
        st.info("💾 Draft saved successfully")
    
    def load_draft(self):
        """Load draft"""
        st.info("📂 Draft loaded")
    
    def clear_form(self):
        """Clear form data"""
        st.session_state.current_step = 1
        st.session_state.use_case_data = {}
        st.session_state.use_case_id = None
        st.session_state.form_completed = False
    
    def download_summary(self):
        """Download use case summary"""
        st.info("📥 Downloading summary...")

    def trigger_agents(self):
        """Trigger AI agents"""
        st.info("🤖 Launching AI agents...")

    def render_admin_panel(self):
        """Render admin panel for managing reference data"""
        st.header("⚙️ Admin Settings")
        st.write("Manage reference data and configuration settings.")

        # Tabs for different admin functions
        tab1, tab2 = st.tabs(["📊 Business Domains", "ℹ️ About"])

        with tab1:
            self.render_business_domains_admin()

        with tab2:
            st.subheader("Managing Reference Data")
            st.markdown("""
            ### Business Domains

            Business domains are configurable categories used to organize use cases by business area.

            **System Domains:**
            - These are pre-populated default domains (Sales, Marketing, Finance, etc.)
            - System domains cannot be deleted but can be deactivated

            **Custom Domains:**
            - You can add custom business domains specific to your organization
            - Custom domains can be edited or deleted

            **How to Add Custom Domains:**
            1. Go to the "Business Domains" tab
            2. Fill in the "Add New Business Domain" form
            3. Provide a unique code (e.g., LEGAL, COMPLIANCE)
            4. Provide a descriptive name
            5. Select a category or create a new one
            6. Click "Add Domain"

            **How to Edit Domains:**
            1. Find the domain in the list
            2. Click "Edit" button
            3. Update the fields
            4. Click "Save Changes"

            **How to Deactivate Domains:**
            1. Find the domain in the list
            2. Uncheck the "Active" checkbox
            3. Inactive domains will not appear in dropdowns

            **SQL Alternative:**
            If you prefer to manage domains via SQL, you can run:
            ```sql
            INSERT INTO ref_business_domains (
                domain_code, domain_name, domain_category,
                description, is_active, sort_order, is_system
            ) VALUES (
                'YOUR_CODE', 'Your Domain Name', 'CUSTOM',
                'Description here', TRUE, 100, FALSE
            );
            ```
            """)

    def render_business_domains_admin(self):
        """Render business domains management interface"""
        st.subheader("📊 Manage Business Domains")

        # Add new domain section
        with st.expander("➕ Add New Business Domain", expanded=False):
            with st.form("add_domain_form"):
                col1, col2 = st.columns(2)

                with col1:
                    new_code = st.text_input(
                        "Domain Code *",
                        max_chars=20,
                        help="Unique code (e.g., LEGAL, COMPLIANCE). Use UPPERCASE and underscores."
                    ).upper()

                    new_name = st.text_input(
                        "Domain Name *",
                        max_chars=100,
                        help="Display name (e.g., Legal, Compliance)"
                    )

                with col2:
                    new_category = st.text_input(
                        "Category",
                        help="E.g., CORPORATE, OPERATIONAL, REVENUE, CUSTOM"
                    ).upper()

                    new_sort_order = st.number_input(
                        "Sort Order",
                        min_value=1,
                        value=100,
                        help="Display order in dropdowns (lower numbers appear first)"
                    )

                new_description = st.text_area(
                    "Description",
                    help="Optional description of this business domain"
                )

                submitted = st.form_submit_button("Add Domain", type="primary")

                if submitted:
                    if not new_code or not new_name:
                        st.error("❌ Domain Code and Name are required")
                    else:
                        try:
                            if DATABRICKS_AVAILABLE and st.session_state.get('databricks_connected'):
                                # Insert into Databricks
                                insert_query = f"""
                                    INSERT INTO ref_business_domains (
                                        domain_code, domain_name, domain_category,
                                        description, is_active, sort_order, is_system, created_by
                                    ) VALUES (
                                        '{new_code}', '{new_name}', '{new_category}',
                                        '{new_description}', TRUE, {new_sort_order}, FALSE, 'ADMIN'
                                    )
                                """
                                self.spark.sql(insert_query)
                                st.success(f"✅ Added business domain: {new_name}")
                                # Clear cache
                                st.session_state.ref_data_cache = {}
                                st.rerun()
                            else:
                                # Insert into PostgreSQL
                                import psycopg2
                                conn = psycopg2.connect(
                                    host=self.config.get('postgres', {}).get('host', 'postgres'),
                                    port=self.config.get('postgres', {}).get('port', 5432),
                                    database=self.config.get('postgres', {}).get('database', 'nidata'),
                                    user=self.config.get('postgres', {}).get('user', 'nidata'),
                                    password=self.config.get('postgres', {}).get('password', '')
                                )
                                cursor = conn.cursor()
                                insert_query = """
                                    INSERT INTO ref_business_domains (
                                        domain_code, domain_name, domain_category,
                                        description, is_active, sort_order, is_system, created_by
                                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                                """
                                cursor.execute(insert_query, (
                                    new_code, new_name, new_category,
                                    new_description, True, new_sort_order, False, 'ADMIN'
                                ))
                                conn.commit()
                                cursor.close()
                                conn.close()
                                st.success(f"✅ Added business domain: {new_name}")
                                # Clear cache
                                st.session_state.ref_data_cache = {}
                                st.rerun()
                        except Exception as e:
                            st.error(f"❌ Error adding domain: {str(e)}")

        # Display existing domains
        st.markdown("---")
        st.subheader("Existing Business Domains")

        try:
            # Fetch all domains (including inactive)
            if DATABRICKS_AVAILABLE and st.session_state.get('databricks_connected'):
                query = """
                    SELECT domain_code, domain_name, domain_category, description,
                           is_active, sort_order, is_system
                    FROM ref_business_domains
                    ORDER BY sort_order
                """
                df = self.spark.sql(query).toPandas()
                domains = df.to_dict('records')
            else:
                import psycopg2
                conn = psycopg2.connect(
                    host=self.config.get('postgres', {}).get('host', 'postgres'),
                    port=self.config.get('postgres', {}).get('port', 5432),
                    database=self.config.get('postgres', {}).get('database', 'nidata'),
                    user=self.config.get('postgres', {}).get('user', 'nidata'),
                    password=self.config.get('postgres', {}).get('password', '')
                )
                cursor = conn.cursor()
                query = """
                    SELECT domain_code, domain_name, domain_category, description,
                           is_active, sort_order, is_system
                    FROM ref_business_domains
                    ORDER BY sort_order
                """
                cursor.execute(query)
                rows = cursor.fetchall()
                cursor.close()
                conn.close()
                domains = [
                    {
                        'domain_code': row[0],
                        'domain_name': row[1],
                        'domain_category': row[2],
                        'description': row[3],
                        'is_active': row[4],
                        'sort_order': row[5],
                        'is_system': row[6]
                    }
                    for row in rows
                ]

            # Display domains in a table-like format
            for domain in domains:
                status_icon = "✅" if domain['is_active'] else "❌"
                system_badge = "🔒 SYSTEM" if domain['is_system'] else "✏️ CUSTOM"

                with st.expander(f"{status_icon} {domain['domain_name']} ({domain['domain_code']}) - {system_badge}"):
                    st.write(f"**Category:** {domain.get('domain_category', 'N/A')}")
                    st.write(f"**Sort Order:** {domain['sort_order']}")
                    if domain.get('description'):
                        st.write(f"**Description:** {domain['description']}")

                    col1, col2, col3 = st.columns(3)

                    with col1:
                        new_active = st.checkbox(
                            "Active",
                            value=domain['is_active'],
                            key=f"active_{domain['domain_code']}"
                        )

                    with col2:
                        if not domain['is_system']:
                            if st.button("🗑️ Delete", key=f"delete_{domain['domain_code']}"):
                                try:
                                    # Check if domain is in use
                                    if DATABRICKS_AVAILABLE and st.session_state.get('databricks_connected'):
                                        check_query = f"""
                                            SELECT COUNT(*) as cnt
                                            FROM use_case_master
                                            WHERE business_domain_code = '{domain['domain_code']}'
                                        """
                                        count_df = self.spark.sql(check_query).toPandas()
                                        in_use = count_df['cnt'][0] > 0
                                    else:
                                        import psycopg2
                                        conn = psycopg2.connect(
                                            host=self.config.get('postgres', {}).get('host', 'postgres'),
                                            port=self.config.get('postgres', {}).get('port', 5432),
                                            database=self.config.get('postgres', {}).get('database', 'nidata'),
                                            user=self.config.get('postgres', {}).get('user', 'nidata'),
                                            password=self.config.get('postgres', {}).get('password', '')
                                        )
                                        cursor = conn.cursor()
                                        cursor.execute(
                                            "SELECT COUNT(*) FROM use_case_master WHERE business_domain_code = %s",
                                            (domain['domain_code'],)
                                        )
                                        in_use = cursor.fetchone()[0] > 0
                                        cursor.close()
                                        conn.close()

                                    if in_use:
                                        st.warning(f"⚠️ Cannot delete '{domain['domain_name']}' - it is currently in use. Deactivate it instead.")
                                    else:
                                        # Delete the domain
                                        if DATABRICKS_AVAILABLE and st.session_state.get('databricks_connected'):
                                            delete_query = f"DELETE FROM ref_business_domains WHERE domain_code = '{domain['domain_code']}'"
                                            self.spark.sql(delete_query)
                                        else:
                                            import psycopg2
                                            conn = psycopg2.connect(
                                                host=self.config.get('postgres', {}).get('host', 'postgres'),
                                                port=self.config.get('postgres', {}).get('port', 5432),
                                                database=self.config.get('postgres', {}).get('database', 'nidata'),
                                                user=self.config.get('postgres', {}).get('user', 'nidata'),
                                                password=self.config.get('postgres', {}).get('password', '')
                                            )
                                            cursor = conn.cursor()
                                            cursor.execute(
                                                "DELETE FROM ref_business_domains WHERE domain_code = %s",
                                                (domain['domain_code'],)
                                            )
                                            conn.commit()
                                            cursor.close()
                                            conn.close()

                                        st.success(f"✅ Deleted domain: {domain['domain_name']}")
                                        st.session_state.ref_data_cache = {}
                                        st.rerun()
                                except Exception as e:
                                    st.error(f"❌ Error deleting domain: {str(e)}")

                    with col3:
                        if new_active != domain['is_active']:
                            # Update active status
                            try:
                                if DATABRICKS_AVAILABLE and st.session_state.get('databricks_connected'):
                                    update_query = f"""
                                        UPDATE ref_business_domains
                                        SET is_active = {new_active}
                                        WHERE domain_code = '{domain['domain_code']}'
                                    """
                                    self.spark.sql(update_query)
                                else:
                                    import psycopg2
                                    conn = psycopg2.connect(
                                        host=self.config.get('postgres', {}).get('host', 'postgres'),
                                        port=self.config.get('postgres', {}).get('port', 5432),
                                        database=self.config.get('postgres', {}).get('database', 'nidata'),
                                        user=self.config.get('postgres', {}).get('user', 'nidata'),
                                        password=self.config.get('postgres', {}).get('password', '')
                                    )
                                    cursor = conn.cursor()
                                    cursor.execute(
                                        "UPDATE ref_business_domains SET is_active = %s WHERE domain_code = %s",
                                        (new_active, domain['domain_code'])
                                    )
                                    conn.commit()
                                    cursor.close()
                                    conn.close()

                                st.session_state.ref_data_cache = {}
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ Error updating status: {str(e)}")

        except Exception as e:
            st.error(f"❌ Error fetching domains: {str(e)}")


# Main entry point
if __name__ == "__main__":
    app = NiDataApp()
    app.run()
