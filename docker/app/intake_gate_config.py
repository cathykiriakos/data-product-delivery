"""
NiData Intake Gate Configuration Manager
Loads and manages configuration for the intake gate system.
Provides runtime access to configurable settings including:
- Business units
- Validation thresholds
- Admin override rules
- Source discovery settings
"""

import yaml
import os
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class BusinessUnit:
    """Represents a business unit from configuration."""
    code: str
    name: str
    parent: Optional[str] = None
    type: str = "DIVISION"
    description: str = ""
    data_steward: Optional[str] = None
    technical_contact: Optional[str] = None
    active: bool = True
    sort_order: int = 100


@dataclass
class GateConfig:
    """Configuration for a validation gate."""
    gate_code: str
    enabled: bool
    blocking: bool
    name: str
    description: str
    severity: str


@dataclass
class AdminOverrideConfig:
    """Configuration for admin override capability."""
    enabled: bool
    require_justification: bool
    min_justification_length: int
    overridable_gates: List[str]
    non_overridable_gates: List[str]
    override_roles: List[str]
    log_all_attempts: bool
    notify_on_override: bool
    notification_recipients: List[str]


@dataclass
class CompletionThresholds:
    """Configuration for completion thresholds."""
    minimum_submission_percentage: float
    section_complete_threshold: float
    section_acceptable_threshold: float
    section_warning_threshold: float


@dataclass
class SourceDiscoveryConfig:
    """Configuration for source discovery."""
    enabled: bool
    auto_discover_on_create: bool
    auto_discover_on_source_add: bool
    unity_catalog_enabled: bool
    tableau_enabled: bool
    powerbi_enabled: bool
    tableau_config: Dict[str, Any]
    powerbi_config: Dict[str, Any]
    behavior: Dict[str, Any]


class IntakeGateConfigManager:
    """
    Manages intake gate configuration.
    Loads from YAML and provides typed access to settings.
    """

    DEFAULT_CONFIG_PATHS = [
        'config/intake_gate_config.yaml',
        '/app/config/intake_gate_config.yaml',
        '../config/intake_gate_config.yaml',
        'intake_gate_config.yaml'
    ]

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the configuration manager.

        Args:
            config_path: Optional path to configuration file
        """
        self._config: Dict[str, Any] = {}
        self._config_path: Optional[str] = None
        self._loaded_at: Optional[datetime] = None

        self._load_config(config_path)

    def _load_config(self, config_path: Optional[str] = None):
        """Load configuration from YAML file."""
        paths_to_try = [config_path] if config_path else self.DEFAULT_CONFIG_PATHS

        for path in paths_to_try:
            if path and os.path.exists(path):
                try:
                    with open(path, 'r') as f:
                        self._config = yaml.safe_load(f) or {}
                    self._config_path = path
                    self._loaded_at = datetime.now()
                    logger.info(f"Loaded intake gate config from: {path}")
                    return
                except Exception as e:
                    logger.error(f"Error loading config from {path}: {e}")

        # Use defaults if no config found
        logger.warning("No intake gate config found, using defaults")
        self._config = self._get_default_config()

    def reload(self):
        """Reload configuration from file."""
        self._load_config(self._config_path)

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            'completion_thresholds': {
                'minimum_submission_percentage': 80,
                'section_complete_threshold': 100,
                'section_acceptable_threshold': 60,
                'section_warning_threshold': 40
            },
            'mandatory_gates': {
                'primary_key_all_sources': {
                    'enabled': True,
                    'blocking': True,
                    'name': 'Primary Key Required',
                    'description': 'Every source table must have PK defined',
                    'severity': 'CRITICAL'
                },
                'foreign_key_documented': {
                    'enabled': True,
                    'blocking': True,
                    'name': 'Foreign Keys Documented',
                    'description': 'All FK relationships must be documented',
                    'severity': 'CRITICAL'
                },
                'dq_rule_per_source': {
                    'enabled': True,
                    'blocking': True,
                    'name': 'Data Quality Rules Required',
                    'description': 'At least one DQ rule required',
                    'severity': 'CRITICAL'
                },
                'owner_identified': {
                    'enabled': True,
                    'blocking': True,
                    'name': 'Owners Identified',
                    'description': 'Business and technical owners required',
                    'severity': 'CRITICAL'
                },
                'approver_assigned': {
                    'enabled': True,
                    'blocking': True,
                    'name': 'Approver Assigned',
                    'description': 'At least one approver required',
                    'severity': 'CRITICAL'
                }
            },
            'admin_override': {
                'enabled': True,
                'require_justification': True,
                'min_justification_length': 50,
                'overridable_gates': [
                    'primary_key_all_sources',
                    'foreign_key_documented',
                    'dq_rule_per_source',
                    'owner_identified',
                    'approver_assigned'
                ],
                'non_overridable_gates': [],
                'override_roles': ['admin', 'data_governance_lead'],
                'audit': {
                    'log_all_attempts': True,
                    'notify_on_override': True,
                    'notification_recipients': []
                }
            },
            'business_units': [
                {'code': 'ENTERPRISE', 'name': 'Enterprise', 'parent': None,
                 'type': 'DIVISION', 'active': True, 'sort_order': 1}
            ],
            'source_discovery': {
                'enabled': True,
                'auto_discover_on_create': False,
                'auto_discover_on_source_add': True
            }
        }

    # -------------------------------------------------------------------------
    # COMPLETION THRESHOLDS
    # -------------------------------------------------------------------------

    def get_completion_thresholds(self) -> CompletionThresholds:
        """Get completion threshold configuration."""
        thresholds = self._config.get('completion_thresholds', {})
        return CompletionThresholds(
            minimum_submission_percentage=thresholds.get('minimum_submission_percentage', 80),
            section_complete_threshold=thresholds.get('section_complete_threshold', 100),
            section_acceptable_threshold=thresholds.get('section_acceptable_threshold', 60),
            section_warning_threshold=thresholds.get('section_warning_threshold', 40)
        )

    def get_minimum_submission_percentage(self) -> float:
        """Get minimum percentage required for submission."""
        return self.get_completion_thresholds().minimum_submission_percentage

    # -------------------------------------------------------------------------
    # MANDATORY GATES
    # -------------------------------------------------------------------------

    def get_gate_config(self, gate_code: str) -> Optional[GateConfig]:
        """Get configuration for a specific gate."""
        gates = self._config.get('mandatory_gates', {})
        gate_data = gates.get(gate_code)

        if not gate_data:
            return None

        return GateConfig(
            gate_code=gate_code,
            enabled=gate_data.get('enabled', True),
            blocking=gate_data.get('blocking', True),
            name=gate_data.get('name', gate_code),
            description=gate_data.get('description', ''),
            severity=gate_data.get('severity', 'ERROR')
        )

    def get_all_gates(self) -> List[GateConfig]:
        """Get all gate configurations."""
        gates = self._config.get('mandatory_gates', {})
        return [
            self.get_gate_config(code)
            for code in gates.keys()
            if self.get_gate_config(code) is not None
        ]

    def get_blocking_gates(self) -> List[str]:
        """Get list of gate codes that are blocking."""
        return [
            gate.gate_code for gate in self.get_all_gates()
            if gate.enabled and gate.blocking
        ]

    def is_gate_blocking(self, gate_code: str) -> bool:
        """Check if a gate is blocking (prevents submission)."""
        gate = self.get_gate_config(gate_code)
        return gate.blocking if gate else True

    # -------------------------------------------------------------------------
    # ADMIN OVERRIDE
    # -------------------------------------------------------------------------

    def get_admin_override_config(self) -> AdminOverrideConfig:
        """Get admin override configuration."""
        override = self._config.get('admin_override', {})
        audit = override.get('audit', {})

        return AdminOverrideConfig(
            enabled=override.get('enabled', True),
            require_justification=override.get('require_justification', True),
            min_justification_length=override.get('min_justification_length', 50),
            overridable_gates=override.get('overridable_gates', []),
            non_overridable_gates=override.get('non_overridable_gates', []),
            override_roles=override.get('override_roles', ['admin']),
            log_all_attempts=audit.get('log_all_attempts', True),
            notify_on_override=audit.get('notify_on_override', True),
            notification_recipients=audit.get('notification_recipients', [])
        )

    def is_override_enabled(self) -> bool:
        """Check if admin override is enabled."""
        return self.get_admin_override_config().enabled

    def can_override_gate(self, gate_code: str) -> bool:
        """Check if a specific gate can be overridden."""
        config = self.get_admin_override_config()

        if not config.enabled:
            return False

        # Non-overridable gates can never be overridden
        if gate_code in config.non_overridable_gates:
            return False

        # If overridable_gates is empty, all gates can be overridden
        # Otherwise, gate must be in the list
        if config.overridable_gates:
            return gate_code in config.overridable_gates

        return True

    def get_override_roles(self) -> List[str]:
        """Get roles that can perform overrides."""
        return self.get_admin_override_config().override_roles

    # -------------------------------------------------------------------------
    # BUSINESS UNITS
    # -------------------------------------------------------------------------

    def get_business_units(self, active_only: bool = True) -> List[BusinessUnit]:
        """
        Get business units from configuration.

        Args:
            active_only: If True, only return active units

        Returns:
            List of BusinessUnit objects
        """
        units_data = self._config.get('business_units', [])
        units = []

        for unit_data in units_data:
            unit = BusinessUnit(
                code=unit_data.get('code', ''),
                name=unit_data.get('name', ''),
                parent=unit_data.get('parent'),
                type=unit_data.get('type', 'DIVISION'),
                description=unit_data.get('description', ''),
                data_steward=unit_data.get('data_steward'),
                technical_contact=unit_data.get('technical_contact'),
                active=unit_data.get('active', True),
                sort_order=unit_data.get('sort_order', 100)
            )

            if active_only and not unit.active:
                continue

            units.append(unit)

        # Sort by sort_order
        units.sort(key=lambda u: u.sort_order)

        return units

    def get_business_unit(self, code: str) -> Optional[BusinessUnit]:
        """Get a specific business unit by code."""
        units = self.get_business_units(active_only=False)
        for unit in units:
            if unit.code == code:
                return unit
        return None

    def get_business_unit_hierarchy(self) -> Dict[str, List[BusinessUnit]]:
        """Get business units organized by parent."""
        units = self.get_business_units()
        hierarchy = {}

        for unit in units:
            parent = unit.parent or 'root'
            if parent not in hierarchy:
                hierarchy[parent] = []
            hierarchy[parent].append(unit)

        return hierarchy

    # -------------------------------------------------------------------------
    # SECTION WEIGHTS
    # -------------------------------------------------------------------------

    def get_section_weights(self) -> Dict[str, Dict[str, Any]]:
        """Get section weight configuration."""
        return self._config.get('section_weights', {})

    def get_section_weight(self, section_key: str) -> float:
        """Get weight for a specific section."""
        sections = self.get_section_weights()
        section = sections.get(section_key, {})
        return section.get('weight', 0.1)

    # -------------------------------------------------------------------------
    # SOURCE DISCOVERY
    # -------------------------------------------------------------------------

    def get_source_discovery_config(self) -> SourceDiscoveryConfig:
        """Get source discovery configuration."""
        discovery = self._config.get('source_discovery', {})
        unity = discovery.get('unity_catalog', {})
        tableau = discovery.get('tableau', {})
        powerbi = discovery.get('powerbi', {})

        return SourceDiscoveryConfig(
            enabled=discovery.get('enabled', True),
            auto_discover_on_create=discovery.get('auto_discover_on_create', False),
            auto_discover_on_source_add=discovery.get('auto_discover_on_source_add', True),
            unity_catalog_enabled=unity.get('enabled', True),
            tableau_enabled=tableau.get('enabled', False),
            powerbi_enabled=powerbi.get('enabled', False),
            tableau_config=tableau,
            powerbi_config=powerbi,
            behavior=discovery.get('behavior', {})
        )

    def is_tableau_enabled(self) -> bool:
        """Check if Tableau integration is enabled."""
        return self.get_source_discovery_config().tableau_enabled

    def is_powerbi_enabled(self) -> bool:
        """Check if Power BI integration is enabled."""
        return self.get_source_discovery_config().powerbi_enabled

    # -------------------------------------------------------------------------
    # EFFORT ESTIMATION
    # -------------------------------------------------------------------------

    def get_effort_base_hours(self) -> Dict[str, int]:
        """Get base hours for effort estimation."""
        estimation = self._config.get('effort_estimation', {})
        return estimation.get('base_hours', {})

    # -------------------------------------------------------------------------
    # UTILITY METHODS
    # -------------------------------------------------------------------------

    def get_raw_config(self) -> Dict[str, Any]:
        """Get the raw configuration dictionary."""
        return self._config.copy()

    def get_config_path(self) -> Optional[str]:
        """Get the path to the loaded config file."""
        return self._config_path

    def get_loaded_at(self) -> Optional[datetime]:
        """Get when config was last loaded."""
        return self._loaded_at


# Singleton instance
_config_manager: Optional[IntakeGateConfigManager] = None


def get_config_manager(config_path: Optional[str] = None) -> IntakeGateConfigManager:
    """
    Get or create the configuration manager singleton.

    Args:
        config_path: Optional path to config file (only used on first call)

    Returns:
        IntakeGateConfigManager instance
    """
    global _config_manager

    if _config_manager is None:
        _config_manager = IntakeGateConfigManager(config_path)

    return _config_manager


def reload_config():
    """Reload the configuration from file."""
    global _config_manager
    if _config_manager:
        _config_manager.reload()


# Convenience functions
def get_minimum_submission_percentage() -> float:
    """Get minimum submission percentage."""
    return get_config_manager().get_minimum_submission_percentage()


def get_business_units() -> List[BusinessUnit]:
    """Get list of business units."""
    return get_config_manager().get_business_units()


def can_override_gate(gate_code: str) -> bool:
    """Check if a gate can be overridden."""
    return get_config_manager().can_override_gate(gate_code)


def is_gate_blocking(gate_code: str) -> bool:
    """Check if a gate is blocking."""
    return get_config_manager().is_gate_blocking(gate_code)
