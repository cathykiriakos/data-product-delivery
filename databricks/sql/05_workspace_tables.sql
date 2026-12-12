-- ============================================================================
-- NiData Workspace and App Tables for Databricks
-- Tables supporting the Databricks Streamlit App frontend
-- ============================================================================

-- ============================================================================
-- USE CASE WORKSPACES
-- ============================================================================

-- Tracks dedicated workspaces created for use cases
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.use_case_workspaces (
    workspace_id STRING DEFAULT UUID() COMMENT 'Unique workspace identifier',
    use_case_id STRING NOT NULL COMMENT 'Associated use case ID',
    workspace_name STRING NOT NULL COMMENT 'Workspace folder name',
    workspace_path STRING NOT NULL COMMENT 'Full path to workspace',
    schema_name STRING COMMENT 'Dedicated schema name if created',
    status STRING DEFAULT 'ACTIVE' COMMENT 'CREATING, ACTIVE, ARCHIVED, DELETED',
    artifacts_deployed ARRAY<STRING> COMMENT 'List of deployed artifact paths',
    permissions MAP<STRING, STRING> COMMENT 'Permission mappings',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Creation timestamp',
    created_by STRING DEFAULT CURRENT_USER() COMMENT 'Created by user',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Last update timestamp',
    archived_at TIMESTAMP COMMENT 'Archive timestamp if archived',
    metadata STRING COMMENT 'JSON metadata',
    CONSTRAINT pk_workspaces PRIMARY KEY (workspace_id)
)
USING DELTA
COMMENT 'Tracks use case workspaces and their artifacts'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- Index for use case lookup
CREATE INDEX IF NOT EXISTS idx_workspaces_use_case
ON {catalog}.{use_cases_schema}.use_case_workspaces (use_case_id);

-- ============================================================================
-- AGENT EXECUTION QUEUE
-- ============================================================================

-- Queue for agent execution requests
CREATE TABLE IF NOT EXISTS {catalog}.{orchestration_schema}.agent_execution_queue (
    queue_id STRING DEFAULT UUID() COMMENT 'Unique queue entry ID',
    use_case_id STRING NOT NULL COMMENT 'Use case to process',
    agent_type STRING NOT NULL COMMENT 'REQUIREMENTS_ANALYZER, ARCHITECTURE_DESIGNER, etc.',
    priority INT DEFAULT 5 COMMENT 'Execution priority (1=highest)',
    status STRING DEFAULT 'PENDING' COMMENT 'PENDING, RUNNING, COMPLETED, FAILED, CANCELLED',
    dependencies ARRAY<STRING> COMMENT 'Queue IDs that must complete first',
    input_parameters STRING COMMENT 'JSON input parameters',
    output_location STRING COMMENT 'Path to output artifacts',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Queue entry creation time',
    started_at TIMESTAMP COMMENT 'Execution start time',
    completed_at TIMESTAMP COMMENT 'Execution completion time',
    error_message STRING COMMENT 'Error message if failed',
    retry_count INT DEFAULT 0 COMMENT 'Number of retry attempts',
    max_retries INT DEFAULT 3 COMMENT 'Maximum retry attempts',
    created_by STRING DEFAULT CURRENT_USER() COMMENT 'User who queued the request',
    CONSTRAINT pk_execution_queue PRIMARY KEY (queue_id)
)
USING DELTA
COMMENT 'Queue for agent execution requests'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- Index for pending queue items
CREATE INDEX IF NOT EXISTS idx_queue_status
ON {catalog}.{orchestration_schema}.agent_execution_queue (status, priority, created_at);

-- ============================================================================
-- ARTIFACT REGISTRY
-- ============================================================================

-- Registry of all generated artifacts
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.artifact_registry (
    artifact_id STRING DEFAULT UUID() COMMENT 'Unique artifact ID',
    use_case_id STRING NOT NULL COMMENT 'Associated use case',
    workspace_id STRING COMMENT 'Associated workspace',
    artifact_type STRING NOT NULL COMMENT 'DDL, NOTEBOOK, PIPELINE, CONFIG, DASHBOARD, QUERY',
    artifact_name STRING NOT NULL COMMENT 'Artifact name',
    artifact_path STRING NOT NULL COMMENT 'Full path to artifact',
    artifact_version INT DEFAULT 1 COMMENT 'Version number',
    content_hash STRING COMMENT 'SHA256 hash of content',
    generated_by STRING NOT NULL COMMENT 'Agent or user that generated',
    status STRING DEFAULT 'DRAFT' COMMENT 'DRAFT, REVIEW, APPROVED, DEPLOYED, DEPRECATED',
    deployed_at TIMESTAMP COMMENT 'Deployment timestamp',
    deployed_by STRING COMMENT 'User who deployed',
    metadata STRING COMMENT 'JSON metadata',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Creation timestamp',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Update timestamp',
    CONSTRAINT pk_artifacts PRIMARY KEY (artifact_id)
)
USING DELTA
COMMENT 'Registry of generated artifacts for use cases'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- Index for use case artifacts
CREATE INDEX IF NOT EXISTS idx_artifacts_use_case
ON {catalog}.{use_cases_schema}.artifact_registry (use_case_id, artifact_type);

-- ============================================================================
-- COLLABORATION ACTIVITY
-- ============================================================================

-- Tracks collaboration activity on use cases
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.collaboration_activity (
    activity_id STRING DEFAULT UUID() COMMENT 'Unique activity ID',
    use_case_id STRING NOT NULL COMMENT 'Associated use case',
    activity_type STRING NOT NULL COMMENT 'COMMENT, REVIEW, APPROVAL, EDIT, STATUS_CHANGE',
    activity_description STRING COMMENT 'Description of activity',
    previous_value STRING COMMENT 'Previous value if applicable',
    new_value STRING COMMENT 'New value if applicable',
    performed_by STRING DEFAULT CURRENT_USER() COMMENT 'User who performed activity',
    performed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Activity timestamp',
    metadata STRING COMMENT 'JSON metadata',
    CONSTRAINT pk_activity PRIMARY KEY (activity_id)
)
USING DELTA
COMMENT 'Tracks collaboration activity on use cases'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- Index for use case activity
CREATE INDEX IF NOT EXISTS idx_activity_use_case
ON {catalog}.{use_cases_schema}.collaboration_activity (use_case_id, performed_at);

-- ============================================================================
-- USER PREFERENCES
-- ============================================================================

-- Stores user preferences for the app
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.user_preferences (
    user_id STRING NOT NULL COMMENT 'User identifier (email)',
    preference_key STRING NOT NULL COMMENT 'Preference key',
    preference_value STRING COMMENT 'Preference value (JSON)',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Last update timestamp',
    CONSTRAINT pk_preferences PRIMARY KEY (user_id, preference_key)
)
USING DELTA
COMMENT 'User preferences for the NiData application'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- ============================================================================
-- APP SESSIONS
-- ============================================================================

-- Tracks app sessions for analytics
CREATE TABLE IF NOT EXISTS {catalog}.{use_cases_schema}.app_sessions (
    session_id STRING NOT NULL COMMENT 'Session identifier',
    user_id STRING NOT NULL COMMENT 'User identifier',
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP() COMMENT 'Session start',
    ended_at TIMESTAMP COMMENT 'Session end',
    duration_seconds BIGINT COMMENT 'Session duration',
    pages_viewed ARRAY<STRING> COMMENT 'Pages viewed in session',
    actions_performed ARRAY<STRING> COMMENT 'Actions performed',
    use_cases_accessed ARRAY<STRING> COMMENT 'Use cases accessed',
    client_info STRING COMMENT 'JSON client info',
    CONSTRAINT pk_sessions PRIMARY KEY (session_id)
)
USING DELTA
COMMENT 'Tracks app session analytics'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.logRetentionDuration' = 'interval 30 days'
);

-- ============================================================================
-- VIEWS
-- ============================================================================

-- Active workspaces view
CREATE OR REPLACE VIEW {catalog}.{use_cases_schema}.vw_active_workspaces AS
SELECT
    w.workspace_id,
    w.use_case_id,
    w.workspace_name,
    w.workspace_path,
    w.schema_name,
    w.status,
    w.created_at,
    w.created_by,
    u.use_case_name,
    u.business_owner,
    u.status_code as use_case_status
FROM {catalog}.{use_cases_schema}.use_case_workspaces w
LEFT JOIN {catalog}.{use_cases_schema}.use_case_master u
    ON w.use_case_id = u.use_case_id
WHERE w.status = 'ACTIVE';

-- Pending agent executions view
CREATE OR REPLACE VIEW {catalog}.{orchestration_schema}.vw_pending_executions AS
SELECT
    q.queue_id,
    q.use_case_id,
    q.agent_type,
    q.priority,
    q.status,
    q.created_at,
    q.retry_count,
    u.use_case_name
FROM {catalog}.{orchestration_schema}.agent_execution_queue q
LEFT JOIN {catalog}.{use_cases_schema}.use_case_master u
    ON q.use_case_id = u.use_case_id
WHERE q.status IN ('PENDING', 'RUNNING')
ORDER BY q.priority, q.created_at;

-- Artifact summary view
CREATE OR REPLACE VIEW {catalog}.{use_cases_schema}.vw_artifact_summary AS
SELECT
    use_case_id,
    artifact_type,
    COUNT(*) as artifact_count,
    SUM(CASE WHEN status = 'DEPLOYED' THEN 1 ELSE 0 END) as deployed_count,
    MAX(updated_at) as last_updated
FROM {catalog}.{use_cases_schema}.artifact_registry
GROUP BY use_case_id, artifact_type;

-- Recent collaboration activity view
CREATE OR REPLACE VIEW {catalog}.{use_cases_schema}.vw_recent_activity AS
SELECT
    a.activity_id,
    a.use_case_id,
    a.activity_type,
    a.activity_description,
    a.performed_by,
    a.performed_at,
    u.use_case_name
FROM {catalog}.{use_cases_schema}.collaboration_activity a
LEFT JOIN {catalog}.{use_cases_schema}.use_case_master u
    ON a.use_case_id = u.use_case_id
WHERE a.performed_at >= DATEADD(DAY, -7, CURRENT_TIMESTAMP())
ORDER BY a.performed_at DESC;
