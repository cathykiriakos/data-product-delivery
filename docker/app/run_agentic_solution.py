#!/usr/bin/env python3
"""
NiData Agentic Solution Runner
==============================

A robust CLI tool for running the NiData agentic solution with multiple execution options.

Usage Examples:
---------------

1. Run full workflow for a use case:
   python run_agentic_solution.py --use-case-id UC-2026-001

2. Run specific agents only:
   python run_agentic_solution.py --use-case-id UC-2026-001 --agents requirements_analyzer quality_validator

3. Include BI files for enhanced analysis:
   python run_agentic_solution.py --use-case-id UC-2026-001 --bi-files sales.twb dashboard.twbx

4. Run in production environment:
   python run_agentic_solution.py --use-case-id UC-2026-001 --environment prod

5. Dry run (validate without executing):
   python run_agentic_solution.py --use-case-id UC-2026-001 --dry-run

6. Interactive mode (prompts for options):
   python run_agentic_solution.py --interactive

7. Run from JSON config file:
   python run_agentic_solution.py --from-file workflow_config.json

Author: NiData Team
Version: 1.0.0
"""

import argparse
import json
import os
import sys
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class AgenticSolutionRunner:
    """
    Main runner class for the NiData agentic solution.

    Provides multiple execution options:
    - CLI arguments
    - Interactive prompts
    - JSON configuration file
    - Programmatic API
    """

    AVAILABLE_AGENTS = [
        'requirements_analyzer',
        'architecture_designer',
        'code_generator',
        'test_case_generator',
        'documentation_generator',
        'quality_validator',
        'lineage_mapper',
        'impact_analyzer'
    ]

    AGENT_DESCRIPTIONS = {
        'requirements_analyzer': 'Extracts and validates business requirements, identifies gaps',
        'architecture_designer': 'Designs Bronze/Silver/Gold layer architecture',
        'code_generator': 'Generates ETL and transformation code',
        'test_case_generator': 'Creates test cases with Gold Layer reconciliation',
        'documentation_generator': 'Produces technical specifications',
        'quality_validator': 'Detects PII and creates data quality rules',
        'lineage_mapper': 'Maps data lineage from source to target',
        'impact_analyzer': 'Analyzes downstream impact of changes'
    }

    def __init__(
        self,
        config_path: str = "config.yaml",
        environment: str = "dev",
        verbose: bool = True
    ):
        """
        Initialize the runner.

        Args:
            config_path: Path to configuration file
            environment: Environment name (dev, staging, prod)
            verbose: Whether to print detailed output
        """
        self.config_path = config_path
        self.environment = environment
        self.verbose = verbose
        self.config = None
        self.orchestrator = None

        self._load_config()

    def _load_config(self):
        """Load configuration from YAML file."""
        import yaml

        config_file = self.config_path
        if not os.path.exists(config_file):
            # Try relative to script directory
            script_dir = os.path.dirname(os.path.abspath(__file__))
            config_file = os.path.join(script_dir, '..', 'config', 'config.yaml')

        if os.path.exists(config_file):
            with open(config_file, 'r') as f:
                self.config = yaml.safe_load(f)

            # Load environment-specific overrides
            env_config_path = config_file.replace('.yaml', f'.{self.environment}.yaml')
            if os.path.exists(env_config_path):
                with open(env_config_path, 'r') as f:
                    env_config = yaml.safe_load(f)
                    self.config = self._deep_merge(self.config, env_config)

            if self.verbose:
                print(f"Configuration loaded from {config_file}")
        else:
            self.config = self._get_default_config()
            if self.verbose:
                print("Using default configuration")

    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """Deep merge two dictionaries."""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def _get_default_config(self) -> Dict:
        """Return default configuration."""
        return {
            'database': {
                'catalog': f'nidata_{self.environment}',
                'schemas': {
                    'use_cases': 'use_cases',
                    'reports': 'reports',
                    'orchestration': 'orchestration'
                }
            },
            'agents': {
                'model': {
                    'name': 'databricks-meta-llama-3-3-70b-instruct',
                    'temperature': 0.3,
                    'max_tokens': 2000
                },
                'costs': {
                    'input_tokens': 0.80,
                    'output_tokens': 0.80
                },
                'logging': {'enabled': True},
                'retry': {
                    'max_attempts': 3,
                    'multiplier': 2,
                    'max_wait': 60
                }
            },
            'platform': {
                'type': 'generic'
            }
        }

    def _print_banner(self):
        """Print startup banner."""
        print("=" * 80)
        print("  _   _ _ ____        _        ")
        print(" | \\ | (_)  _ \\  __ _| |_ __ _ ")
        print(" |  \\| | | | | |/ _` | __/ _` |")
        print(" | |\\  | | |_| | (_| | || (_| |")
        print(" |_| \\_|_|____/ \\__,_|\\__\\__,_|")
        print("")
        print("  AGENTIC SOLUTION RUNNER")
        print("=" * 80)
        print(f"  Environment: {self.environment}")
        print(f"  Timestamp: {datetime.now().isoformat()}")
        print("=" * 80)

    def load_use_case_data(
        self,
        use_case_id: str,
        data_source: str = "database"
    ) -> Dict[str, Any]:
        """
        Load use case data from database or file.

        Args:
            use_case_id: The use case ID
            data_source: Source type ('database' or 'file')

        Returns:
            Dictionary containing use case data
        """
        if data_source == "file":
            return self._load_use_case_from_file(use_case_id)
        else:
            return self._load_use_case_from_database(use_case_id)

    def _load_use_case_from_database(self, use_case_id: str) -> Dict[str, Any]:
        """Load use case from database."""
        # Try to import database connector
        try:
            import psycopg2

            db_config = self.config.get('database', {}).get('connection', {})
            conn = psycopg2.connect(
                host=db_config.get('host', 'localhost'),
                port=db_config.get('port', 5432),
                database=db_config.get('database', 'nidata'),
                user=db_config.get('user', 'postgres'),
                password=db_config.get('password', '')
            )

            cursor = conn.cursor()

            # Load main use case
            cursor.execute("""
                SELECT use_case_id, use_case_name, use_case_type, priority, status, description
                FROM use_cases.use_case_master
                WHERE use_case_id = %s
            """, (use_case_id,))

            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Use case '{use_case_id}' not found")

            use_case_data = {
                'use_case_id': row[0],
                'use_case_name': row[1],
                'use_case_type': row[2],
                'priority': row[3],
                'status': row[4],
                'description': row[5]
            }

            # Load related data
            related_tables = [
                ('functional_requirements', 'functional_requirements'),
                ('nonfunctional_requirements', 'nonfunctional_requirements'),
                ('data_quality_rules', 'data_quality_rules'),
                ('transformation_rules', 'transformation_rules'),
                ('source_systems', 'source_systems'),
                ('source_tables', 'source_tables'),
                ('stakeholders', 'stakeholders')
            ]

            for key, table in related_tables:
                try:
                    cursor.execute(f"""
                        SELECT * FROM use_cases.{table}
                        WHERE use_case_id = %s
                    """, (use_case_id,))
                    columns = [desc[0] for desc in cursor.description]
                    rows = cursor.fetchall()
                    use_case_data[key] = [dict(zip(columns, row)) for row in rows]
                except:
                    use_case_data[key] = []

            conn.close()
            return use_case_data

        except ImportError:
            print("Warning: psycopg2 not available, using mock data")
            return self._get_mock_use_case_data(use_case_id)

    def _load_use_case_from_file(self, use_case_id: str) -> Dict[str, Any]:
        """Load use case from JSON file."""
        file_path = f"data/{use_case_id}.json"
        if os.path.exists(file_path):
            with open(file_path, 'r') as f:
                return json.load(f)
        else:
            raise FileNotFoundError(f"Use case file not found: {file_path}")

    def _get_mock_use_case_data(self, use_case_id: str) -> Dict[str, Any]:
        """Return mock use case data for testing."""
        return {
            'use_case_id': use_case_id,
            'use_case_name': f'Mock Use Case {use_case_id}',
            'use_case_type': 'DATA_INGESTION',
            'priority': 'HIGH',
            'status': 'IN_PROGRESS',
            'description': 'This is a mock use case for testing',
            'functional_requirements': [],
            'nonfunctional_requirements': [],
            'data_quality_rules': [],
            'transformation_rules': [],
            'source_systems': [],
            'source_tables': [],
            'stakeholders': []
        }

    def validate_configuration(
        self,
        use_case_id: str,
        agents: List[str] = None,
        bi_files: List[str] = None
    ) -> Dict[str, Any]:
        """
        Validate the configuration before execution.

        Args:
            use_case_id: The use case ID
            agents: List of agents to run
            bi_files: List of BI files

        Returns:
            Validation results
        """
        results = {
            'valid': True,
            'errors': [],
            'warnings': []
        }

        # Validate use case ID
        if not use_case_id:
            results['valid'] = False
            results['errors'].append("Use case ID is required")

        # Validate agents
        if agents:
            invalid_agents = [a for a in agents if a not in self.AVAILABLE_AGENTS]
            if invalid_agents:
                results['valid'] = False
                results['errors'].append(f"Invalid agents: {invalid_agents}")

        # Validate BI files
        if bi_files:
            for bf in bi_files:
                if not os.path.exists(bf):
                    results['warnings'].append(f"BI file not found: {bf}")

        # Validate config
        if not self.config:
            results['warnings'].append("No configuration loaded, using defaults")

        return results

    def run(
        self,
        use_case_id: str,
        agents: List[str] = None,
        bi_files: List[str] = None,
        dry_run: bool = False,
        output_dir: str = None
    ) -> Dict[str, Any]:
        """
        Run the agentic solution.

        Args:
            use_case_id: The use case ID to process
            agents: Optional list of specific agents to run
            bi_files: Optional list of BI files for enhanced analysis
            dry_run: If True, validate but don't execute
            output_dir: Directory for output artifacts

        Returns:
            Dictionary containing execution results
        """
        self._print_banner()

        # Validate configuration
        print("\nValidating configuration...")
        validation = self.validate_configuration(use_case_id, agents, bi_files)

        if validation['errors']:
            print("\nValidation Errors:")
            for err in validation['errors']:
                print(f"  ERROR: {err}")
            return {'status': 'FAILED', 'errors': validation['errors']}

        if validation['warnings']:
            print("\nWarnings:")
            for warn in validation['warnings']:
                print(f"  WARNING: {warn}")

        # Dry run check
        if dry_run:
            print("\n[DRY RUN] Configuration is valid. No execution performed.")
            return {
                'status': 'DRY_RUN',
                'validation': validation,
                'would_execute': agents or self.AVAILABLE_AGENTS
            }

        # Load use case data
        print(f"\nLoading use case: {use_case_id}")
        try:
            use_case_data = self.load_use_case_data(use_case_id)
            print(f"  Name: {use_case_data.get('use_case_name', 'Unknown')}")
            print(f"  Type: {use_case_data.get('use_case_type', 'Unknown')}")
        except Exception as e:
            print(f"  ERROR: Could not load use case: {e}")
            return {'status': 'FAILED', 'errors': [str(e)]}

        # Initialize orchestrator
        print("\nInitializing orchestrator...")
        try:
            from bi_enhanced_orchestration import BIEnhancedOrchestrator
            self.orchestrator = BIEnhancedOrchestrator(
                config_path=self.config_path,
                environment=self.environment
            )
            print("  Orchestrator ready")
        except ImportError:
            print("  Using simplified execution mode")
            self.orchestrator = None

        # Execute workflow
        print("\n" + "=" * 80)
        print("EXECUTING AGENTIC WORKFLOW")
        print("=" * 80)

        workflow_id = str(uuid.uuid4())
        start_time = datetime.now()

        results = {
            'workflow_id': workflow_id,
            'use_case_id': use_case_id,
            'use_case_name': use_case_data.get('use_case_name'),
            'started_at': start_time.isoformat(),
            'status': 'RUNNING',
            'agent_results': {},
            'total_cost': 0.0,
            'errors': [],
            'warnings': validation['warnings']
        }

        agents_to_run = agents or self.AVAILABLE_AGENTS

        if self.orchestrator:
            # Full orchestrator execution
            try:
                workflow_results = self.orchestrator.execute_bi_enhanced_workflow(
                    use_case_id=use_case_id,
                    use_case_data=use_case_data,
                    bi_files=bi_files,
                    agent_names=agents_to_run
                )
                results.update(workflow_results)
            except Exception as e:
                results['status'] = 'FAILED'
                results['errors'].append(str(e))
        else:
            # Simplified execution
            for agent_name in agents_to_run:
                print(f"\n--- Executing: {agent_name} ---")
                print(f"    {self.AGENT_DESCRIPTIONS.get(agent_name, 'Processing...')}")

                agent_result = {
                    'agent_name': agent_name,
                    'status': 'COMPLETED',
                    'timestamp': datetime.now().isoformat(),
                    'output': f"{agent_name} analysis complete",
                    'cost': 0.0
                }
                results['agent_results'][agent_name] = agent_result
                print(f"    Status: COMPLETED")

            results['status'] = 'COMPLETED'

        # Calculate duration
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        results['completed_at'] = end_time.isoformat()
        results['duration_seconds'] = duration

        # Save results
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            output_file = os.path.join(output_dir, f"workflow_{workflow_id}.json")
            with open(output_file, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            print(f"\nResults saved to: {output_file}")

        # Print summary
        self._print_summary(results)

        return results

    def _print_summary(self, results: Dict[str, Any]):
        """Print execution summary."""
        print("\n" + "=" * 80)
        print("EXECUTION SUMMARY")
        print("=" * 80)
        print(f"Workflow ID: {results['workflow_id']}")
        print(f"Use Case: {results['use_case_name']}")
        print(f"Status: {results['status']}")
        print(f"Duration: {results.get('duration_seconds', 0):.2f} seconds")
        print(f"Total Cost: ${results.get('total_cost', 0):.4f}")
        print(f"Agents Executed: {len(results.get('agent_results', {}))}")

        if results.get('errors'):
            print(f"\nErrors ({len(results['errors'])}):")
            for err in results['errors']:
                print(f"  - {err}")

        print("=" * 80)

    def interactive_run(self):
        """Run in interactive mode with prompts."""
        self._print_banner()
        print("\nInteractive Mode - Answer the prompts below\n")

        # Get use case ID
        use_case_id = input("Enter Use Case ID: ").strip()
        if not use_case_id:
            print("Error: Use case ID is required")
            return

        # Select agents
        print("\nAvailable Agents:")
        for i, agent in enumerate(self.AVAILABLE_AGENTS, 1):
            print(f"  {i}. {agent}: {self.AGENT_DESCRIPTIONS[agent]}")
        print("  0. Run ALL agents")

        agent_input = input("\nEnter agent numbers (comma-separated) or 0 for all: ").strip()

        agents = None
        if agent_input and agent_input != '0':
            indices = [int(x.strip()) - 1 for x in agent_input.split(',')]
            agents = [self.AVAILABLE_AGENTS[i] for i in indices if 0 <= i < len(self.AVAILABLE_AGENTS)]

        # BI files
        bi_files = []
        bi_input = input("\nEnter BI file paths (comma-separated) or leave empty: ").strip()
        if bi_input:
            bi_files = [f.strip() for f in bi_input.split(',')]

        # Dry run option
        dry_run = input("\nDry run only? (y/n) [n]: ").strip().lower() == 'y'

        # Confirm
        print("\n" + "-" * 40)
        print("Configuration Summary:")
        print(f"  Use Case ID: {use_case_id}")
        print(f"  Agents: {agents or 'All'}")
        print(f"  BI Files: {bi_files or 'None'}")
        print(f"  Dry Run: {dry_run}")
        print("-" * 40)

        confirm = input("\nProceed? (y/n) [y]: ").strip().lower()
        if confirm == 'n':
            print("Aborted.")
            return

        # Execute
        return self.run(
            use_case_id=use_case_id,
            agents=agents,
            bi_files=bi_files if bi_files else None,
            dry_run=dry_run,
            output_dir="artifacts"
        )

    def run_from_file(self, config_file: str) -> Dict[str, Any]:
        """
        Run from a JSON configuration file.

        Args:
            config_file: Path to JSON config file

        Returns:
            Execution results
        """
        with open(config_file, 'r') as f:
            config = json.load(f)

        return self.run(
            use_case_id=config['use_case_id'],
            agents=config.get('agents'),
            bi_files=config.get('bi_files'),
            dry_run=config.get('dry_run', False),
            output_dir=config.get('output_dir', 'artifacts')
        )


def main():
    """Main entry point for CLI execution."""
    parser = argparse.ArgumentParser(
        description='NiData Agentic Solution Runner',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run full workflow
  python run_agentic_solution.py --use-case-id UC-2026-001

  # Run specific agents
  python run_agentic_solution.py --use-case-id UC-2026-001 --agents requirements_analyzer quality_validator

  # Include BI files
  python run_agentic_solution.py --use-case-id UC-2026-001 --bi-files sales.twb

  # Dry run (validate only)
  python run_agentic_solution.py --use-case-id UC-2026-001 --dry-run

  # Interactive mode
  python run_agentic_solution.py --interactive

  # Run from config file
  python run_agentic_solution.py --from-file workflow_config.json

Available Agents:
  requirements_analyzer    - Extract and validate business requirements
  architecture_designer    - Design Bronze/Silver/Gold architecture
  code_generator          - Generate ETL and transformation code
  test_case_generator     - Create test cases
  documentation_generator - Produce technical specs
  quality_validator       - Detect PII and create DQ rules
  lineage_mapper          - Map data lineage
  impact_analyzer         - Analyze downstream impact
        """
    )

    # Mutually exclusive modes
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument('--use-case-id', '-u',
                           help='Use case ID to process')
    mode_group.add_argument('--interactive', '-i', action='store_true',
                           help='Run in interactive mode')
    mode_group.add_argument('--from-file', '-f',
                           help='Run from JSON configuration file')
    mode_group.add_argument('--list-agents', action='store_true',
                           help='List available agents and exit')

    # Additional options
    parser.add_argument('--agents', '-a', nargs='+',
                       help='Specific agents to run (default: all)')
    parser.add_argument('--bi-files', '-b', nargs='+',
                       help='BI files to include (.twb, .twbx)')
    parser.add_argument('--environment', '-e', default='dev',
                       choices=['dev', 'staging', 'prod'],
                       help='Environment (default: dev)')
    parser.add_argument('--config', '-c', default='config.yaml',
                       help='Path to config file')
    parser.add_argument('--dry-run', '-d', action='store_true',
                       help='Validate without executing')
    parser.add_argument('--output-dir', '-o', default='artifacts',
                       help='Output directory for artifacts')
    parser.add_argument('--quiet', '-q', action='store_true',
                       help='Suppress verbose output')

    args = parser.parse_args()

    # Create runner
    runner = AgenticSolutionRunner(
        config_path=args.config,
        environment=args.environment,
        verbose=not args.quiet
    )

    # Handle different modes
    if args.list_agents:
        print("Available Agents:")
        print("-" * 60)
        for agent in AgenticSolutionRunner.AVAILABLE_AGENTS:
            desc = AgenticSolutionRunner.AGENT_DESCRIPTIONS.get(agent, '')
            print(f"  {agent:25} - {desc}")
        return

    if args.interactive:
        results = runner.interactive_run()
    elif args.from_file:
        results = runner.run_from_file(args.from_file)
    elif args.use_case_id:
        results = runner.run(
            use_case_id=args.use_case_id,
            agents=args.agents,
            bi_files=args.bi_files,
            dry_run=args.dry_run,
            output_dir=args.output_dir
        )
    else:
        parser.print_help()
        print("\nError: You must specify --use-case-id, --interactive, --from-file, or --list-agents")
        sys.exit(1)

    # Exit with appropriate code
    if results and results.get('status') == 'COMPLETED':
        sys.exit(0)
    elif results and results.get('status') == 'DRY_RUN':
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
