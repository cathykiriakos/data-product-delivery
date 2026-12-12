"""
NiData Admin Override Module
Provides capability for administrators to override validation gates.
Includes comprehensive audit logging and documentation.

IMPORTANT: Admin overrides should be used sparingly and only when there
is a legitimate business reason to bypass a validation gate. All overrides
are logged for audit purposes.
"""

import streamlit as st
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum
import json
import uuid
import logging

logger = logging.getLogger(__name__)

# Import config manager
try:
    from intake_gate_config import get_config_manager, AdminOverrideConfig
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False


class OverrideStatus(Enum):
    """Status of an override request."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    DENIED = "DENIED"
    EXPIRED = "EXPIRED"


@dataclass
class OverrideRequest:
    """Represents an admin override request."""
    override_id: str
    use_case_id: str
    gate_code: str
    gate_name: str
    requested_by: str
    requested_at: datetime
    justification: str
    status: OverrideStatus
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    denial_reason: Optional[str] = None
    expires_at: Optional[datetime] = None


@dataclass
class OverrideAuditEntry:
    """Audit log entry for override actions."""
    audit_id: str
    timestamp: datetime
    action: str  # REQUEST, APPROVE, DENY, EXPIRE, USE
    override_id: str
    use_case_id: str
    gate_code: str
    performed_by: str
    details: Dict[str, Any]


class AdminOverrideManager:
    """
    Manages admin overrides for validation gates.

    This class provides:
    - Override request creation and management
    - Role-based override permissions
    - Comprehensive audit logging
    - Override expiration handling
    """

    def __init__(self, config_manager=None):
        """
        Initialize the override manager.

        Args:
            config_manager: Optional config manager instance
        """
        if config_manager:
            self.config_manager = config_manager
        elif CONFIG_AVAILABLE:
            self.config_manager = get_config_manager()
        else:
            self.config_manager = None

        self._init_session_state()

    def _init_session_state(self):
        """Initialize session state for override tracking."""
        if 'override_requests' not in st.session_state:
            st.session_state.override_requests = {}

        if 'override_audit_log' not in st.session_state:
            st.session_state.override_audit_log = []

        if 'active_overrides' not in st.session_state:
            st.session_state.active_overrides = {}

    def get_override_config(self) -> Optional[AdminOverrideConfig]:
        """Get override configuration."""
        if self.config_manager:
            return self.config_manager.get_admin_override_config()
        return None

    def is_override_enabled(self) -> bool:
        """Check if override feature is enabled."""
        config = self.get_override_config()
        return config.enabled if config else False

    def can_user_override(self, user_role: str) -> bool:
        """
        Check if a user role can perform overrides.

        Args:
            user_role: Role of the current user

        Returns:
            True if user can override
        """
        config = self.get_override_config()
        if not config or not config.enabled:
            return False

        return user_role.lower() in [r.lower() for r in config.override_roles]

    def can_override_gate(self, gate_code: str) -> bool:
        """
        Check if a specific gate can be overridden.

        Args:
            gate_code: Code of the gate to check

        Returns:
            True if gate can be overridden
        """
        if self.config_manager:
            return self.config_manager.can_override_gate(gate_code)
        return False

    def request_override(
        self,
        use_case_id: str,
        gate_code: str,
        gate_name: str,
        justification: str,
        requested_by: str
    ) -> Optional[OverrideRequest]:
        """
        Request an override for a validation gate.

        Args:
            use_case_id: ID of the use case
            gate_code: Code of the gate to override
            gate_name: Display name of the gate
            justification: Reason for the override
            requested_by: Username of requester

        Returns:
            OverrideRequest if successful, None otherwise
        """
        config = self.get_override_config()

        # Validate override is allowed
        if not self.is_override_enabled():
            logger.warning("Override requested but feature is disabled")
            return None

        if not self.can_override_gate(gate_code):
            logger.warning(f"Override requested for non-overridable gate: {gate_code}")
            return None

        # Validate justification
        if config and config.require_justification:
            if not justification or len(justification) < config.min_justification_length:
                logger.warning(f"Justification too short: {len(justification or '')} chars")
                return None

        # Create override request
        override_id = str(uuid.uuid4())
        request = OverrideRequest(
            override_id=override_id,
            use_case_id=use_case_id,
            gate_code=gate_code,
            gate_name=gate_name,
            requested_by=requested_by,
            requested_at=datetime.now(),
            justification=justification,
            status=OverrideStatus.APPROVED  # Auto-approve if user has permission
        )

        # Store request
        key = f"{use_case_id}_{gate_code}"
        st.session_state.override_requests[key] = request
        st.session_state.active_overrides[key] = True

        # Log audit entry
        self._log_audit(
            action="APPROVE",
            override_id=override_id,
            use_case_id=use_case_id,
            gate_code=gate_code,
            performed_by=requested_by,
            details={
                'justification': justification,
                'gate_name': gate_name,
                'auto_approved': True
            }
        )

        logger.info(f"Override approved for gate {gate_code} on use case {use_case_id}")

        return request

    def has_active_override(self, use_case_id: str, gate_code: str) -> bool:
        """
        Check if there's an active override for a gate.

        Args:
            use_case_id: ID of the use case
            gate_code: Code of the gate

        Returns:
            True if active override exists
        """
        key = f"{use_case_id}_{gate_code}"
        return st.session_state.active_overrides.get(key, False)

    def get_override(self, use_case_id: str, gate_code: str) -> Optional[OverrideRequest]:
        """
        Get override request for a gate.

        Args:
            use_case_id: ID of the use case
            gate_code: Code of the gate

        Returns:
            OverrideRequest if exists
        """
        key = f"{use_case_id}_{gate_code}"
        return st.session_state.override_requests.get(key)

    def revoke_override(
        self,
        use_case_id: str,
        gate_code: str,
        revoked_by: str,
        reason: str = ""
    ):
        """
        Revoke an active override.

        Args:
            use_case_id: ID of the use case
            gate_code: Code of the gate
            revoked_by: Username of person revoking
            reason: Reason for revocation
        """
        key = f"{use_case_id}_{gate_code}"

        if key in st.session_state.active_overrides:
            del st.session_state.active_overrides[key]

        request = st.session_state.override_requests.get(key)
        if request:
            request.status = OverrideStatus.DENIED
            request.denial_reason = reason

        self._log_audit(
            action="REVOKE",
            override_id=request.override_id if request else "unknown",
            use_case_id=use_case_id,
            gate_code=gate_code,
            performed_by=revoked_by,
            details={'reason': reason}
        )

    def get_all_overrides_for_use_case(self, use_case_id: str) -> List[OverrideRequest]:
        """
        Get all override requests for a use case.

        Args:
            use_case_id: ID of the use case

        Returns:
            List of override requests
        """
        overrides = []
        for key, request in st.session_state.override_requests.items():
            if request.use_case_id == use_case_id:
                overrides.append(request)
        return overrides

    def _log_audit(
        self,
        action: str,
        override_id: str,
        use_case_id: str,
        gate_code: str,
        performed_by: str,
        details: Dict[str, Any]
    ):
        """Log an audit entry."""
        entry = OverrideAuditEntry(
            audit_id=str(uuid.uuid4()),
            timestamp=datetime.now(),
            action=action,
            override_id=override_id,
            use_case_id=use_case_id,
            gate_code=gate_code,
            performed_by=performed_by,
            details=details
        )

        st.session_state.override_audit_log.append(entry)

        # Also log to file/database if configured
        config = self.get_override_config()
        if config and config.log_all_attempts:
            logger.info(
                f"OVERRIDE_AUDIT: {action} | gate={gate_code} | "
                f"use_case={use_case_id} | by={performed_by} | "
                f"details={json.dumps(details)}"
            )

    def get_audit_log(self, use_case_id: Optional[str] = None) -> List[OverrideAuditEntry]:
        """
        Get audit log entries.

        Args:
            use_case_id: Optional filter by use case

        Returns:
            List of audit entries
        """
        entries = st.session_state.override_audit_log

        if use_case_id:
            entries = [e for e in entries if e.use_case_id == use_case_id]

        return sorted(entries, key=lambda e: e.timestamp, reverse=True)


class AdminOverrideUI:
    """
    Streamlit UI component for admin override management.
    """

    def __init__(self, override_manager: Optional[AdminOverrideManager] = None):
        """Initialize the UI component."""
        self.manager = override_manager or AdminOverrideManager()

    def render_override_panel(
        self,
        use_case_id: str,
        failed_gates: List[Dict[str, Any]],
        user_role: str = "admin"
    ):
        """
        Render the admin override panel.

        Args:
            use_case_id: ID of the use case
            failed_gates: List of failed gate results
            user_role: Role of the current user
        """
        if not self.manager.is_override_enabled():
            return

        if not self.manager.can_user_override(user_role):
            return

        if not failed_gates:
            return

        st.markdown("---")
        st.markdown("### Admin Override Options")

        st.info(
            "As an administrator, you can override certain validation gates. "
            "Overrides require justification and are logged for audit purposes."
        )

        # Show overridable gates
        overridable = [
            g for g in failed_gates
            if self.manager.can_override_gate(g.get('gate_code', ''))
        ]

        if not overridable:
            st.warning("No gates can be overridden for this use case.")
            return

        st.markdown("#### Gates Available for Override")

        for gate in overridable:
            gate_code = gate.get('gate_code', '')
            gate_name = gate.get('gate_name', gate_code)

            # Check if already overridden
            has_override = self.manager.has_active_override(use_case_id, gate_code)

            with st.expander(f"{'[OVERRIDDEN]' if has_override else ''} {gate_name}"):
                st.write(f"**Reason for failure:** {gate.get('message', 'Unknown')}")

                if has_override:
                    override = self.manager.get_override(use_case_id, gate_code)
                    st.success("This gate has been overridden.")
                    st.write(f"**Overridden by:** {override.requested_by}")
                    st.write(f"**Justification:** {override.justification}")

                    if st.button(f"Revoke Override", key=f"revoke_{gate_code}"):
                        self.manager.revoke_override(
                            use_case_id, gate_code, user_role,
                            "Manually revoked by administrator"
                        )
                        st.rerun()
                else:
                    self._render_override_form(use_case_id, gate_code, gate_name, user_role)

    def _render_override_form(
        self,
        use_case_id: str,
        gate_code: str,
        gate_name: str,
        user_role: str
    ):
        """Render the override request form."""
        config = self.manager.get_override_config()
        min_length = config.min_justification_length if config else 50

        st.markdown("**Request Override**")

        justification = st.text_area(
            "Justification (required)",
            key=f"justification_{gate_code}",
            height=100,
            help=f"Minimum {min_length} characters. Explain why this gate should be overridden."
        )

        char_count = len(justification) if justification else 0
        st.caption(f"{char_count}/{min_length} characters minimum")

        # Acknowledgment checkbox
        ack = st.checkbox(
            "I understand that overriding this gate bypasses an important validation "
            "and this action will be logged for audit purposes.",
            key=f"ack_{gate_code}"
        )

        if st.button(
            f"Override {gate_name}",
            key=f"override_btn_{gate_code}",
            disabled=not (ack and char_count >= min_length)
        ):
            result = self.manager.request_override(
                use_case_id=use_case_id,
                gate_code=gate_code,
                gate_name=gate_name,
                justification=justification,
                requested_by=user_role
            )

            if result:
                st.success(f"Override approved for {gate_name}")
                st.rerun()
            else:
                st.error("Override request failed. Check logs for details.")

    def render_audit_log(self, use_case_id: Optional[str] = None):
        """
        Render the audit log viewer.

        Args:
            use_case_id: Optional filter by use case
        """
        st.markdown("### Override Audit Log")

        entries = self.manager.get_audit_log(use_case_id)

        if not entries:
            st.info("No override activity recorded.")
            return

        for entry in entries[:20]:  # Show last 20 entries
            with st.expander(
                f"{entry.timestamp.strftime('%Y-%m-%d %H:%M:%S')} - "
                f"{entry.action} - {entry.gate_code}"
            ):
                st.write(f"**Action:** {entry.action}")
                st.write(f"**Gate:** {entry.gate_code}")
                st.write(f"**Use Case:** {entry.use_case_id}")
                st.write(f"**Performed By:** {entry.performed_by}")

                if entry.details:
                    st.write("**Details:**")
                    st.json(entry.details)


def render_override_documentation():
    """Render documentation for the admin override feature."""
    st.markdown("""
    ## Admin Override Documentation

    ### What is Admin Override?

    The Admin Override feature allows authorized administrators to bypass certain
    validation gates when there is a legitimate business reason to do so. This is
    designed for exceptional circumstances where strict validation would prevent
    necessary work from proceeding.

    ### When to Use Override

    **Appropriate use cases:**
    - Legacy data migration where complete metadata is unavailable
    - Emergency changes that cannot wait for full documentation
    - Pilot projects with intentionally reduced requirements
    - Technical limitations that prevent meeting a specific gate

    **NOT appropriate for:**
    - Skipping validation because it's inconvenient
    - Avoiding proper documentation
    - Routine submissions

    ### How to Override

    1. Navigate to the Intake Gate Review step
    2. If any gates have failed, the Override Panel will appear (for admins only)
    3. Click on the gate you wish to override
    4. Provide a detailed justification (minimum 50 characters)
    5. Acknowledge that the override will be logged
    6. Click "Override [Gate Name]"

    ### Audit Trail

    All override actions are logged with:
    - Timestamp
    - User who performed the action
    - Gate that was overridden
    - Justification provided
    - Use case ID

    This audit trail is retained for compliance and review purposes.

    ### Configuration

    Override settings can be configured in `config/intake_gate_config.yaml`:

    ```yaml
    admin_override:
      enabled: true
      require_justification: true
      min_justification_length: 50
      overridable_gates:
        - "primary_key_all_sources"
        - "foreign_key_documented"
        # Add or remove gates as needed
      non_overridable_gates: []
      override_roles:
        - "admin"
        - "data_governance_lead"
    ```

    ### Roles with Override Permission

    By default, the following roles can perform overrides:
    - `admin`
    - `data_governance_lead`
    - `platform_owner`

    These can be customized in the configuration file.

    ### Gates That Can Be Overridden

    By default, all mandatory gates can be overridden. To make a gate
    absolutely mandatory (no override possible), add it to the
    `non_overridable_gates` list in the configuration.

    ### Best Practices

    1. **Document thoroughly**: Provide detailed justification explaining why
       the override is necessary.

    2. **Plan to resolve**: Create a follow-up task to address the underlying
       issue that required the override.

    3. **Review regularly**: Periodically review the audit log to ensure
       overrides are being used appropriately.

    4. **Limit access**: Only grant override permissions to users who need them.
    """)


# Singleton instance
_override_manager: Optional[AdminOverrideManager] = None


def get_override_manager() -> AdminOverrideManager:
    """Get or create the override manager singleton."""
    global _override_manager
    if _override_manager is None:
        _override_manager = AdminOverrideManager()
    return _override_manager


def render_override_panel(
    use_case_id: str,
    failed_gates: List[Dict],
    user_role: str = "admin"
):
    """Convenience function to render override panel."""
    ui = AdminOverrideUI(get_override_manager())
    ui.render_override_panel(use_case_id, failed_gates, user_role)


def has_override(use_case_id: str, gate_code: str) -> bool:
    """Check if a gate has been overridden."""
    return get_override_manager().has_active_override(use_case_id, gate_code)
