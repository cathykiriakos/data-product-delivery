"""
NiData Agent Orchestration
AI-powered automation framework for requirements analysis and code generation

This module handles:
- Base agent class with LLM integration
- Agent execution orchestration
- Execution logging and tracking
- Cost tracking
- Artifact storage
"""

import yaml
import os
import uuid
import json
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging
from abc import ABC, abstractmethod


class BaseAgent(ABC):
    """
    Base Agent class for NiData Agent Framework
    
    Provides core functionality:
    - LLM interaction
    - Database connectivity
    - Execution logging
    - Error handling with retries
    - Artifact storage
    """
    
    def __init__(
        self,
        agent_name: str,
        config: Dict,
        workflow_id: Optional[str] = None
    ):
        """
        Initialize BaseAgent
        
        Args:
            agent_name: Name of the agent
            config: Configuration dictionary
            workflow_id: Optional workflow ID if part of orchestrated workflow
        """
        self.agent_name = agent_name
        self.config = config
        self.workflow_id = workflow_id
        
        # Extract agent configuration
        agent_config = config['agents']
        self.model_name = agent_config['model']['name']
        self.temperature = agent_config['model']['temperature']
        self.max_tokens = agent_config['model']['max_tokens']
        
        # Cost tracking
        self.cost_per_million_input = agent_config['costs']['input_tokens']
        self.cost_per_million_output = agent_config['costs']['output_tokens']
        
        # Logging
        self.enable_logging = agent_config['logging']['enabled']
        self.logger = logging.getLogger(f"{__name__}.{agent_name}")
        
        # Execution tracking
        self.execution_id = str(uuid.uuid4())
        self.execution_start_time = datetime.now()
        self.retry_count = 0
        self.total_cost = 0.0
        
        # Database configuration
        self.catalog = config['database']['catalog']
        self.schema = config['database']['schemas']['use_cases']
        
        # Platform-specific initialization
        if config['platform']['type'] == 'databricks':
            self._init_databricks()
        else:
            self._init_generic()
        
        self.logger.info(f"✅ {agent_name} initialized")
        self.logger.info(f"   Model: {self.model_name}")
        self.logger.info(f"   Execution ID: {self.execution_id}")
        if workflow_id:
            self.logger.info(f"   Workflow ID: {workflow_id}")
    
    def _init_databricks(self):
        """Initialize Databricks-specific components"""
        try:
            from databricks.sdk import WorkspaceClient
            from databricks.sdk.service.serving import ChatMessage, ChatMessageRole
            from pyspark.sql import SparkSession
            
            self.workspace_client = WorkspaceClient()
            self.spark = SparkSession.builder.getOrCreate()
            self.ChatMessage = ChatMessage
            self.ChatMessageRole = ChatMessageRole
            self.platform = "databricks"
            
            # Get user context
            try:
                self.user_name = self.spark.sql("SELECT current_user()").collect()[0][0]
            except:
                self.user_name = "unknown"
                
        except ImportError:
            raise RuntimeError("Databricks SDK required for Databricks platform")
    
    def _init_generic(self):
        """Initialize generic LLM connection"""
        self.platform = "generic"
        self.user_name = "system"
        # Would initialize OpenAI, Anthropic, or other LLM client here
    
    def calculate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """
        Calculate estimated cost based on token usage
        
        Args:
            prompt_tokens: Number of input tokens
            completion_tokens: Number of output tokens
            
        Returns:
            Estimated cost in USD
        """
        input_cost = (prompt_tokens / 1_000_000) * self.cost_per_million_input
        output_cost = (completion_tokens / 1_000_000) * self.cost_per_million_output
        return input_cost + output_cost
    
    def call_llm(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Call LLM with retry logic
        
        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Override default temperature
            max_tokens: Override default max_tokens
            
        Returns:
            Dict with response, usage, and metadata
        """
        max_attempts = self.config['agents']['retry']['max_attempts']
        
        for attempt in range(1, max_attempts + 1):
            try:
                call_start_time = datetime.now()
                
                if self.platform == "databricks":
                    result = self._call_databricks_llm(
                        prompt, system_prompt, temperature, max_tokens
                    )
                else:
                    result = self._call_generic_llm(
                        prompt, system_prompt, temperature, max_tokens
                    )
                
                # Calculate cost
                cost = self.calculate_cost(
                    result['usage']['prompt_tokens'],
                    result['usage']['completion_tokens']
                )
                self.total_cost += cost
                
                result['cost'] = cost
                result['duration'] = (datetime.now() - call_start_time).total_seconds()
                
                self.logger.info(f"✅ LLM call completed in {result['duration']:.2f}s")
                self.logger.info(f"   Cost: ${cost:.4f}")
                
                return result
                
            except Exception as e:
                self.retry_count = attempt
                self.logger.warning(f"⚠️  LLM call attempt {attempt} failed: {str(e)}")
                
                if attempt < max_attempts:
                    import time
                    wait_time = min(
                        self.config['agents']['retry']['multiplier'] * (2 ** attempt),
                        self.config['agents']['retry']['max_wait']
                    )
                    self.logger.info(f"   Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    raise
    
    def _call_databricks_llm(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: Optional[float],
        max_tokens: Optional[int]
    ) -> Dict[str, Any]:
        """Call Databricks Foundation Model"""
        messages = []
        
        if system_prompt:
            messages.append(
                self.ChatMessage(
                    role=self.ChatMessageRole.SYSTEM,
                    content=system_prompt
                )
            )
        
        messages.append(
            self.ChatMessage(
                role=self.ChatMessageRole.USER,
                content=prompt
            )
        )
        
        response = self.workspace_client.serving_endpoints.query(
            name=self.model_name,
            messages=messages,
            temperature=temperature or self.temperature,
            max_tokens=max_tokens or self.max_tokens
        )
        
        return {
            'response': response.choices[0].message.content,
            'usage': {
                'prompt_tokens': response.usage.prompt_tokens,
                'completion_tokens': response.usage.completion_tokens,
                'total_tokens': response.usage.total_tokens
            }
        }
    
    def _call_generic_llm(
        self,
        prompt: str,
        system_prompt: Optional[str],
        temperature: Optional[float],
        max_tokens: Optional[int]
    ) -> Dict[str, Any]:
        """Call generic LLM (e.g., OpenAI, Anthropic)"""
        # Placeholder - would implement based on LLM provider
        raise NotImplementedError("Generic LLM not implemented")
    
    def log_execution(
        self,
        use_case_id: str,
        status: str,
        output_data: Optional[Dict] = None,
        error_message: Optional[str] = None
    ):
        """
        Log agent execution to Unity Catalog

        Args:
            use_case_id: Use case ID being processed
            status: Execution status (PENDING, RUNNING, COMPLETED, FAILED)
            output_data: Optional output data dictionary
            error_message: Optional error message if failed
        """
        if not self.enable_logging:
            return

        try:
            execution_log = {
                'execution_id': self.execution_id,
                'workflow_id': self.workflow_id,
                'agent_name': self.agent_name,
                'use_case_id': use_case_id,
                'status': status,
                'model_name': self.model_name,
                'retry_count': self.retry_count,
                'total_cost': self.total_cost,
                'execution_start_time': self.execution_start_time.isoformat(),
                'execution_end_time': datetime.now().isoformat(),
                'output_data': json.dumps(output_data) if output_data else None,
                'error_message': error_message,
                'executed_by': self.user_name
            }

            if self.platform == "databricks":
                self._log_to_unity_catalog(execution_log)
            else:
                self._log_to_file(execution_log)
        except Exception as e:
            # Logging should never cause agent execution to fail
            self.logger.warning(f"Could not log execution: {e}")
    
    def _log_to_unity_catalog(self, execution_log: Dict):
        """Log to Unity Catalog table"""
        from pyspark.sql.types import StructType, StructField, StringType, IntegerType, DoubleType

        # Define explicit schema to avoid type inference errors with None values
        execution_schema = StructType([
            StructField("execution_id", StringType(), False),
            StructField("workflow_id", StringType(), True),
            StructField("agent_name", StringType(), False),
            StructField("use_case_id", StringType(), False),
            StructField("status", StringType(), False),
            StructField("model_name", StringType(), True),
            StructField("retry_count", IntegerType(), True),
            StructField("total_cost", DoubleType(), True),
            StructField("execution_start_time", StringType(), True),
            StructField("execution_end_time", StringType(), True),
            StructField("output_data", StringType(), True),
            StructField("error_message", StringType(), True),
            StructField("executed_by", StringType(), True)
        ])

        # Convert dict to tuple in schema order
        execution_record = [(
            execution_log.get('execution_id'),
            execution_log.get('workflow_id'),
            execution_log.get('agent_name'),
            execution_log.get('use_case_id'),
            execution_log.get('status'),
            execution_log.get('model_name'),
            execution_log.get('retry_count', 0),
            float(execution_log.get('total_cost', 0.0)),
            execution_log.get('execution_start_time'),
            execution_log.get('execution_end_time'),
            execution_log.get('output_data'),
            execution_log.get('error_message'),
            execution_log.get('executed_by')
        )]

        try:
            df = self.spark.createDataFrame(execution_record, schema=execution_schema)
            table_name = f"{self.catalog}.orchestration.agent_executions"
            df.write.mode("append").saveAsTable(table_name)
        except Exception as e:
            self.logger.warning(f"Could not log to Unity Catalog: {e}")
    
    def _log_to_file(self, execution_log: Dict):
        """Log to file (for non-Databricks platforms)"""
        log_file = f"logs/agent_executions_{datetime.now().strftime('%Y%m%d')}.jsonl"
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        
        with open(log_file, 'a') as f:
            f.write(json.dumps(execution_log) + '\n')
    
    def store_artifact(
        self,
        use_case_id: str,
        artifact_type: str,
        artifact_content: str,
        artifact_format: str = "text"
    ) -> str:
        """
        Store generated artifact

        Args:
            use_case_id: Use case ID
            artifact_type: Type of artifact (e.g., 'architecture', 'code', 'documentation')
            artifact_content: Content to store
            artifact_format: Format (text, json, markdown, python, sql)

        Returns:
            Artifact ID
        """
        artifact_id = f"ART_{datetime.now().strftime('%Y%m%d%H%M%S')}_{str(uuid.uuid4())[:8]}"

        try:
            if self.platform == "databricks":
                # Store in Unity Catalog volume
                volume_path = f"/Volumes/{self.catalog}/{self.schema}/app_data/artifacts"
                file_path = f"{volume_path}/{use_case_id}/{artifact_type}_{artifact_id}.{artifact_format}"

                dbutils.fs.put(file_path, artifact_content, overwrite=True)

                # Log to artifact_catalog table using explicit schema
                from pyspark.sql.types import StructType, StructField, StringType, TimestampType

                artifact_schema = StructType([
                    StructField("artifact_id", StringType(), False),
                    StructField("use_case_id", StringType(), False),
                    StructField("agent_name", StringType(), False),
                    StructField("execution_id", StringType(), False),
                    StructField("artifact_type", StringType(), False),
                    StructField("artifact_format", StringType(), True),
                    StructField("file_path", StringType(), True),
                    StructField("created_by", StringType(), True),
                    StructField("created_date", StringType(), True)
                ])

                artifact_record = [(
                    artifact_id,
                    use_case_id,
                    self.agent_name,
                    self.execution_id,
                    artifact_type,
                    artifact_format,
                    file_path,
                    self.user_name,
                    datetime.now().isoformat()
                )]

                df = self.spark.createDataFrame(artifact_record, schema=artifact_schema)
                df.write.mode("append").saveAsTable(f"{self.catalog}.{self.schema}.artifact_catalog")
            else:
                # Store to local filesystem
                artifact_dir = f"artifacts/{use_case_id}"
                os.makedirs(artifact_dir, exist_ok=True)

                file_path = f"{artifact_dir}/{artifact_type}_{artifact_id}.{artifact_format}"
                with open(file_path, 'w') as f:
                    f.write(artifact_content)
        except Exception as e:
            self.logger.warning(f"Could not store artifact: {e}")

        self.logger.info(f"Artifact stored: {artifact_id}")
        return artifact_id
    
    @abstractmethod
    def execute(self, use_case_id: str, **kwargs) -> Dict[str, Any]:
        """
        Execute agent logic
        
        Args:
            use_case_id: Use case ID to process
            **kwargs: Additional agent-specific parameters
            
        Returns:
            Dictionary with execution results
        """
        pass


class AgentOrchestrator:
    """
    Orchestrates multiple agents in a workflow
    """
    
    def __init__(self, config_path: str = "config.yaml", environment: str = "dev"):
        """
        Initialize agent orchestrator
        
        Args:
            config_path: Path to configuration file
            environment: Environment name
        """
        self.config = self._load_config(config_path, environment)
        self.logger = self._setup_logging()
        self.workflow_id = str(uuid.uuid4())
        
        # Initialize agents
        self.agents = {}
        self._initialize_agents()
    
    def _load_config(self, base_path: str, environment: str) -> Dict:
        """Load and merge configuration files"""
        with open(base_path, 'r') as f:
            config = yaml.safe_load(f)
        
        env_config_path = base_path.replace('.yaml', f'.{environment}.yaml')
        if os.path.exists(env_config_path):
            with open(env_config_path, 'r') as f:
                env_config = yaml.safe_load(f)
                config = self._deep_merge(config, env_config)
        
        return config
    
    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """Deep merge two dictionaries"""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration"""
        log_level = getattr(logging, self.config['logging']['level'])
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        
        logging.basicConfig(level=log_level, format=log_format)
        return logging.getLogger(__name__)
    
    def _initialize_agents(self):
        """Initialize all enabled agents"""
        for agent_config in self.config['agents']['agent_types']:
            if agent_config['enabled']:
                agent_name = agent_config['name']
                # Agents would be instantiated here based on agent_name
                # For now, this is a placeholder
                self.logger.info(f"Agent registered: {agent_name}")
    
    def execute_workflow(
        self,
        use_case_id: str,
        agent_names: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Execute workflow with specified agents
        
        Args:
            use_case_id: Use case ID to process
            agent_names: Optional list of agent names to execute (all if None)
            
        Returns:
            Dictionary with workflow results
        """
        self.logger.info("="*80)
        self.logger.info(f"Starting Workflow: {self.workflow_id}")
        self.logger.info(f"Use Case ID: {use_case_id}")
        self.logger.info("="*80)
        
        workflow_start = datetime.now()
        results = {
            'workflow_id': self.workflow_id,
            'use_case_id': use_case_id,
            'agent_results': {},
            'total_cost': 0.0,
            'status': 'RUNNING'
        }
        
        # Determine which agents to run
        agents_to_run = agent_names or [
            a['name'] for a in self.config['agents']['agent_types'] if a['enabled']
        ]
        
        # Execute each agent
        for agent_name in agents_to_run:
            try:
                self.logger.info(f"\nExecuting agent: {agent_name}")
                
                # Agent execution would happen here
                # For now, this is a placeholder
                agent_result = {
                    'status': 'COMPLETED',
                    'execution_time': 0.0,
                    'cost': 0.0
                }
                
                results['agent_results'][agent_name] = agent_result
                results['total_cost'] += agent_result['cost']
                
                self.logger.info(f"✅ Agent completed: {agent_name}")
                
            except Exception as e:
                self.logger.error(f"❌ Agent failed: {agent_name} - {str(e)}")
                results['agent_results'][agent_name] = {
                    'status': 'FAILED',
                    'error': str(e)
                }
                results['status'] = 'FAILED'
                break
        
        # Calculate workflow duration
        workflow_duration = (datetime.now() - workflow_start).total_seconds()
        results['duration'] = workflow_duration
        
        # Update final status if not failed
        if results['status'] != 'FAILED':
            results['status'] = 'COMPLETED'
        
        self.logger.info(f"\n{'='*80}")
        self.logger.info(f"Workflow {results['status']}")
        self.logger.info(f"Duration: {workflow_duration:.2f}s")
        self.logger.info(f"Total Cost: ${results['total_cost']:.4f}")
        self.logger.info(f"{'='*80}")
        
        return results


def main():
    """Main entry point for agent orchestration"""
    import argparse
    
    parser = argparse.ArgumentParser(description='NiData Agent Orchestration')
    parser.add_argument('--config', default='config.yaml', help='Path to configuration file')
    parser.add_argument('--environment', default='dev', choices=['dev', 'staging', 'prod'],
                       help='Environment to use')
    parser.add_argument('--use-case-id', required=True, help='Use case ID to process')
    parser.add_argument('--agents', nargs='+', help='Specific agents to run (optional)')
    
    args = parser.parse_args()
    
    # Initialize orchestrator
    orchestrator = AgentOrchestrator(
        config_path=args.config,
        environment=args.environment
    )
    
    # Execute workflow
    results = orchestrator.execute_workflow(
        use_case_id=args.use_case_id,
        agent_names=args.agents
    )
    
    # Exit with appropriate code
    exit(0 if results['status'] == 'COMPLETED' else 1)


if __name__ == "__main__":
    main()
