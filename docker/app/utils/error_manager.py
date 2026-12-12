"""
Error Notification Manager for NiData Platform
Provides centralized error tracking and user-friendly notification system
"""

import streamlit as st
from datetime import datetime
from typing import List, Dict, Optional
from enum import Enum


class ErrorSeverity(Enum):
    """Error severity levels"""
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class ErrorNotification:
    """Represents a single error/warning notification"""

    def __init__(
        self,
        severity: ErrorSeverity,
        message: str,
        details: str = "",
        resolution: str = "",
        doc_link: str = "",
        dismissible: bool = True,
        error_code: str = ""
    ):
        self.severity = severity
        self.message = message
        self.details = details
        self.resolution = resolution
        self.doc_link = doc_link
        self.dismissible = dismissible
        self.error_code = error_code
        self.timestamp = datetime.now()

    def to_dict(self) -> Dict:
        """Convert to dictionary for session state storage"""
        return {
            'severity': self.severity.value,
            'message': self.message,
            'details': self.details,
            'resolution': self.resolution,
            'doc_link': self.doc_link,
            'dismissible': self.dismissible,
            'error_code': self.error_code,
            'timestamp': self.timestamp.isoformat()
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'ErrorNotification':
        """Create from dictionary"""
        obj = cls(
            severity=ErrorSeverity(data['severity']),
            message=data['message'],
            details=data.get('details', ''),
            resolution=data.get('resolution', ''),
            doc_link=data.get('doc_link', ''),
            dismissible=data.get('dismissible', True),
            error_code=data.get('error_code', '')
        )
        if 'timestamp' in data:
            obj.timestamp = datetime.fromisoformat(data['timestamp'])
        return obj


class ErrorManager:
    """Central error management system"""

    # Known error codes with predefined resolutions
    KNOWN_ERRORS = {
        'DB_DRIVER_MISSING': {
            'message': 'Database driver not installed',
            'details': 'PostgreSQL Python driver (psycopg2) is missing from the environment',
            'resolution': '''To fix this issue:
1. Add `psycopg2-binary==2.9.9` to requirements.txt
2. Rebuild Docker containers:
   ```bash
   cd docker/docker
   docker-compose down
   docker-compose build streamlit-app
   docker-compose --profile development up -d
   ```
3. Restart the application
''',
            'severity': ErrorSeverity.CRITICAL
        },
        'DB_CONNECTION_FAILED': {
            'message': 'Database connection failed',
            'details': 'Unable to connect to PostgreSQL database',
            'resolution': '''Check the following:
1. Ensure PostgreSQL container is running: `docker ps`
2. Verify DATABASE_URL environment variable is set correctly
3. Check network connectivity between containers
4. Verify database credentials in docker-compose.yml
''',
            'severity': ErrorSeverity.CRITICAL
        },
        'CONFIG_FILE_MISSING': {
            'message': 'Configuration file not found',
            'details': 'Expected configuration file is missing',
            'resolution': '''Verify configuration file location:
1. Check if config.yaml exists in /app/config/ (inside container)
2. Ensure Dockerfile copies config files correctly
3. For development: mount config directory in docker-compose.yml
4. Application will use default settings as fallback
''',
            'severity': ErrorSeverity.WARNING,
            'dismissible': True
        },
        'DATABRICKS_STANDALONE': {
            'message': 'Running in standalone mode',
            'details': 'Databricks features are disabled in standalone deployment',
            'resolution': '''This is normal for Docker/standalone deployments.
- Databricks integration is not available
- Using PostgreSQL database instead
- Unity Catalog features are disabled
- Agent orchestration uses local models

No action required unless you intend to deploy to Databricks.
''',
            'severity': ErrorSeverity.INFO,
            'dismissible': True
        },
        'DATABRICKS_CONNECTION_ERROR': {
            'message': 'Databricks connection unavailable',
            'details': 'Unable to connect to Databricks workspace',
            'resolution': '''If you are running in standalone mode, this is expected - dismiss this warning.

If you intended to connect to Databricks:
1. Verify DEPLOYMENT_MODE environment variable is set to 'databricks'
2. Check Databricks workspace credentials
3. Ensure network connectivity to Databricks
4. Verify authentication tokens are valid
''',
            'severity': ErrorSeverity.WARNING,
            'dismissible': True
        }
    }

    def __init__(self):
        """Initialize error manager with session state"""
        self._ensure_initialized()

    def _ensure_initialized(self):
        """Ensure session state keys exist (safe to call on every access)."""
        if 'error_notifications' not in st.session_state:
            st.session_state.error_notifications = []
        if 'dismissed_errors' not in st.session_state:
            st.session_state.dismissed_errors = set()

    def add_error(
        self,
        error_code: Optional[str] = None,
        severity: ErrorSeverity = ErrorSeverity.WARNING,
        message: str = "",
        details: str = "",
        resolution: str = "",
        doc_link: str = "",
        dismissible: bool = True
    ):
        """Add an error notification"""

        # Use predefined error if code is provided
        if error_code and error_code in self.KNOWN_ERRORS:
            error_info = self.KNOWN_ERRORS[error_code]
            notification = ErrorNotification(
                severity=error_info['severity'],
                message=error_info['message'],
                details=error_info.get('details', details),
                resolution=error_info.get('resolution', resolution),
                doc_link=doc_link,
                dismissible=error_info.get('dismissible', dismissible),
                error_code=error_code
            )
        else:
            # Custom error
            notification = ErrorNotification(
                severity=severity,
                message=message,
                details=details,
                resolution=resolution,
                doc_link=doc_link,
                dismissible=dismissible,
                error_code=error_code or ""
            )

        self._ensure_initialized()
        # Check if error already exists (avoid duplicates)
        error_dict = notification.to_dict()
        if not any(
            e.get('error_code') == error_dict['error_code'] and error_dict['error_code']
            for e in st.session_state.error_notifications
        ):
            st.session_state.error_notifications.append(error_dict)

    def dismiss_error(self, index: int):
        """Dismiss an error by index"""
        self._ensure_initialized()
        if 0 <= index < len(st.session_state.error_notifications):
            error = st.session_state.error_notifications[index]
            if error.get('error_code'):
                st.session_state.dismissed_errors.add(error['error_code'])
            st.session_state.error_notifications.pop(index)

    def clear_all_errors(self):
        """Clear all error notifications"""
        st.session_state.error_notifications = []

    def get_active_errors(self) -> List[ErrorNotification]:
        """Get list of active error notifications"""
        self._ensure_initialized()
        return [
            ErrorNotification.from_dict(e)
            for e in st.session_state.error_notifications
        ]

    def get_error_count(self, severity: Optional[ErrorSeverity] = None) -> int:
        """Get count of errors, optionally filtered by severity"""
        self._ensure_initialized()
        if severity:
            return sum(
                1 for e in st.session_state.error_notifications
                if e['severity'] == severity.value
            )
        return len(st.session_state.error_notifications)

    def has_critical_errors(self) -> bool:
        """Check if there are any critical errors"""
        return self.get_error_count(ErrorSeverity.CRITICAL) > 0

    def render_notification_widget(self):
        """Render the error notification widget in the UI"""
        errors = self.get_active_errors()

        if not errors:
            return

        # Count by severity
        critical_count = self.get_error_count(ErrorSeverity.CRITICAL)
        warning_count = self.get_error_count(ErrorSeverity.WARNING)
        info_count = self.get_error_count(ErrorSeverity.INFO)

        # Determine icon and color based on highest severity
        if critical_count > 0:
            icon = "🚨"
            color = "#dc2626"  # Red
            badge_text = f"{critical_count} Critical Error{'s' if critical_count > 1 else ''}"
        elif warning_count > 0:
            icon = "⚠️"
            color = "#f59e0b"  # Yellow
            badge_text = f"{warning_count} Warning{'s' if warning_count > 1 else ''}"
        else:
            icon = "ℹ️"
            color = "#3b82f6"  # Blue
            badge_text = f"{info_count} Info"

        # Render notification badge
        st.markdown(f"""
        <style>
            .error-notification-badge {{
                position: fixed;
                top: 20px;
                right: 20px;
                z-index: 999999;
                background-color: {color};
                color: white;
                padding: 12px 20px;
                border-radius: 8px;
                box-shadow: 0 4px 6px rgba(0, 0, 0, 0.2);
                font-weight: 600;
                cursor: pointer;
                transition: all 0.3s ease;
            }}
            .error-notification-badge:hover {{
                transform: scale(1.05);
                box-shadow: 0 6px 12px rgba(0, 0, 0, 0.3);
            }}
        </style>
        <div class="error-notification-badge">
            {icon} {badge_text}
        </div>
        """, unsafe_allow_html=True)

        # Render expandable error details
        with st.expander(f"{icon} System Notifications ({len(errors)})", expanded=False):
            for i, error in enumerate(errors):
                self._render_error_detail(i, error)

    def _render_error_detail(self, index: int, error: ErrorNotification):
        """Render detailed error information"""

        # Severity styling
        if error.severity == ErrorSeverity.CRITICAL:
            severity_color = "#dc2626"
            severity_icon = "🚨"
        elif error.severity == ErrorSeverity.WARNING:
            severity_color = "#f59e0b"
            severity_icon = "⚠️"
        else:
            severity_color = "#3b82f6"
            severity_icon = "ℹ️"

        # Error container
        st.markdown(f"""
        <div style="
            border-left: 4px solid {severity_color};
            padding: 16px;
            margin: 12px 0;
            background-color: rgba(0, 0, 0, 0.02);
            border-radius: 4px;
        ">
            <div style="display: flex; align-items: center; margin-bottom: 8px;">
                <span style="font-size: 20px; margin-right: 8px;">{severity_icon}</span>
                <strong style="font-size: 16px;">{error.message}</strong>
            </div>
        </div>
        """, unsafe_allow_html=True)

        if error.details:
            st.markdown(f"**Details:** {error.details}")

        if error.resolution:
            st.markdown("**Resolution:**")
            st.markdown(error.resolution)

        if error.doc_link:
            st.markdown(f"[📚 View detailed documentation]({error.doc_link})")

        st.caption(f"Occurred at: {error.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")

        # Dismiss button
        if error.dismissible:
            if st.button(f"✓ Dismiss", key=f"dismiss_error_{index}_{error.error_code}"):
                self.dismiss_error(index)
                st.rerun()

        st.markdown("---")


# Global error manager instance
_error_manager = None


def get_error_manager() -> ErrorManager:
    """Get or create global error manager instance"""
    global _error_manager
    if _error_manager is None:
        _error_manager = ErrorManager()
    return _error_manager
