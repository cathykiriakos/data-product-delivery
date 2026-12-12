"""
NiData CSV Bulk Loader for Databricks
Automated CSV upload and validation for use case data in Unity Catalog

This module handles:
- CSV file upload to Unity Catalog Volumes
- CSV validation and loading into Delta tables
- Application-level foreign key validation (since PK/FK constraints are NOT ENFORCED)
- Error logging and tracking
- Bulk data insertion using Spark

Designed for Databricks environments with Unity Catalog.
"""

import yaml
import os
import uuid
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import logging


class DatabricksCSVBulkLoader:
    """
    Handles bulk loading of use case data from CSV files into Databricks Delta tables

    Supports:
    - Reading from Unity Catalog Volumes
    - Application-level FK validation
    - Error logging
    - Batch processing with Spark
    """

    # Table loading order (respects foreign key dependencies)
    TABLE_LOAD_ORDER = [
        # Reference tables first (no dependencies)
        'ref_priority_levels',
        'ref_status_types',
        'ref_use_case_types',
        'ref_complexity_levels',
        'ref_dq_rule_types',
        'ref_business_domains',
        # Source systems (no FK dependencies on use_case_master)
        'source_systems',
        # Use case master (references ref tables)
        'use_case_master',
        # Tables that depend on use_case_master
        'use_case_details',
        'functional_requirements',
        'nonfunctional_requirements',
        'stakeholders',
        # Source tables (depends on use_case_master and source_systems)
        'source_tables',
        # Source columns (depends on source_tables)
        'source_columns',
        # Target tables (depends on use_case_master)
        'target_tables',
        # Target columns (depends on target_tables)
        'target_columns',
        # Data quality and transformations (multiple dependencies)
        'data_quality_rules',
        'transformation_rules',
        # Execution logs
        'dq_execution_log',
    ]

    # Foreign key relationships for validation
    FK_RELATIONSHIPS = {
        'use_case_master': {
            'use_case_type_code': ('ref_use_case_types', 'type_code'),
            'priority_code': ('ref_priority_levels', 'priority_code'),
            'status_code': ('ref_status_types', 'status_code'),
            'complexity_code': ('ref_complexity_levels', 'complexity_code'),
            'business_domain_code': ('ref_business_domains', 'domain_code'),
        },
        'use_case_details': {
            'use_case_id': ('use_case_master', 'use_case_id'),
        },
        'functional_requirements': {
            'use_case_id': ('use_case_master', 'use_case_id'),
            'priority_code': ('ref_priority_levels', 'priority_code'),
            'status_code': ('ref_status_types', 'status_code'),
        },
        'nonfunctional_requirements': {
            'use_case_id': ('use_case_master', 'use_case_id'),
            'priority_code': ('ref_priority_levels', 'priority_code'),
            'status_code': ('ref_status_types', 'status_code'),
        },
        'source_tables': {
            'use_case_id': ('use_case_master', 'use_case_id'),
            'system_id': ('source_systems', 'system_id'),
        },
        'source_columns': {
            'source_table_id': ('source_tables', 'source_table_id'),
        },
        'target_tables': {
            'use_case_id': ('use_case_master', 'use_case_id'),
        },
        'target_columns': {
            'target_table_id': ('target_tables', 'target_table_id'),
        },
        'data_quality_rules': {
            'use_case_id': ('use_case_master', 'use_case_id'),
            'rule_type_code': ('ref_dq_rule_types', 'rule_type_code'),
            'target_table_id': ('target_tables', 'target_table_id'),
        },
        'dq_execution_log': {
            'rule_id': ('data_quality_rules', 'rule_id'),
            'use_case_id': ('use_case_master', 'use_case_id'),
        },
        'transformation_rules': {
            'use_case_id': ('use_case_master', 'use_case_id'),
            'source_table_id': ('source_tables', 'source_table_id'),
            'target_table_id': ('target_tables', 'target_table_id'),
        },
        'stakeholders': {
            'use_case_id': ('use_case_master', 'use_case_id'),
        },
    }

    def __init__(self, config_path: str = None, environment: str = "dev"):
        """
        Initialize Databricks CSV bulk loader

        Args:
            config_path: Path to configuration file
            environment: Environment name (dev, prod, staging)
        """
        self.environment = environment
        self.config = self._load_config(config_path, environment)
        self.logger = self._setup_logging()
        self._init_spark()

        # Initialize paths from config
        self.catalog_name = self.config['database']['catalog']
        self.schema_name = self.config['database']['schemas'].get('use_cases', 'use_cases')

        # Volume paths
        self.upload_volume_path = self._get_volume_path('app_data', 'csv_uploads')
        self.error_log_path = self._get_volume_path('working_data', 'csv_load_errors')

        # Load results tracking
        self.load_results = {
            'successful_files': [],
            'failed_files': [],
            'rows_loaded': {},
            'fk_violations': [],
            'errors': []
        }

    def _load_config(self, config_path: Optional[str], environment: str) -> Dict:
        """Load configuration file"""
        config_paths_to_try = []

        if config_path:
            config_paths_to_try.append(config_path)

        # Try workspace paths
        try:
            from pyspark.dbutils import DBUtils
            from pyspark.sql import SparkSession
            spark = SparkSession.builder.getOrCreate()
            dbutils = DBUtils(spark)
            notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()

            workspace_base = '/'.join(notebook_path.split('/')[:-2])
            config_paths_to_try.extend([
                f"/Workspace{workspace_base}/databricks/config/config.{environment}.yaml",
                f"/Workspace{workspace_base}/databricks/config/config.databricks.yaml",
            ])
        except:
            pass

        config_paths_to_try.extend([
            f"config.{environment}.yaml",
            "config.yaml",
        ])

        for path in config_paths_to_try:
            try:
                with open(path, 'r') as f:
                    return yaml.safe_load(f)
            except FileNotFoundError:
                continue

        raise FileNotFoundError(f"Configuration file not found. Tried: {config_paths_to_try}")

    def _setup_logging(self) -> logging.Logger:
        """Setup logging"""
        log_level_str = self.config.get('logging', {}).get('level', 'INFO')
        log_level = getattr(logging, log_level_str, logging.INFO)

        logger = logging.getLogger('csv_bulk_loader')
        logger.setLevel(log_level)

        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setLevel(log_level)
            formatter = logging.Formatter('%(levelname)s:%(name)s:%(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _init_spark(self):
        """Initialize Spark session"""
        try:
            from pyspark.sql import SparkSession
            from pyspark.sql import functions as F
            import pyspark.sql.types as T

            self.spark = SparkSession.builder.getOrCreate()
            self.F = F
            self.T = T
            self.logger.info("Spark session initialized")
        except ImportError:
            raise RuntimeError("Databricks environment required but PySpark not available")

    def _get_volume_path(self, volume_name: str, subfolder: str = None) -> str:
        """Get Unity Catalog volume path"""
        base_path = f"/Volumes/{self.catalog_name}/{self.schema_name}/{volume_name}"
        if subfolder:
            return f"{base_path}/{subfolder}"
        return base_path

    def _get_full_table_name(self, table_name: str) -> str:
        """Get fully qualified table name"""
        return f"{self.catalog_name}.{self.schema_name}.{table_name}"

    def upload_csv_to_volume(self, local_path: str, filename: str = None) -> str:
        """
        Upload a CSV file to the Unity Catalog Volume

        Args:
            local_path: Local path to the CSV file
            filename: Optional filename override

        Returns:
            Volume path where file was uploaded
        """
        if filename is None:
            filename = os.path.basename(local_path)

        volume_file_path = f"{self.upload_volume_path}/{filename}"

        try:
            # Read local file and write to volume
            with open(local_path, 'r') as f:
                content = f.read()

            # Ensure directory exists
            self.spark.sql(f"CREATE VOLUME IF NOT EXISTS {self.catalog_name}.{self.schema_name}.app_data")

            # Write to volume using dbutils
            try:
                from pyspark.dbutils import DBUtils
                dbutils = DBUtils(self.spark)
                dbutils.fs.put(volume_file_path.replace('/Volumes/', '/Volumes/'), content, overwrite=True)
            except:
                # Fallback: write directly
                with open(volume_file_path, 'w') as f:
                    f.write(content)

            self.logger.info(f"✅ Uploaded {filename} to {volume_file_path}")
            return volume_file_path

        except Exception as e:
            self.logger.error(f"❌ Failed to upload {filename}: {str(e)}")
            raise

    def validate_foreign_keys(self, table_name: str, df) -> Tuple[bool, List[Dict]]:
        """
        Validate foreign key relationships for a DataFrame

        Since Unity Catalog PK/FK constraints are NOT ENFORCED,
        this provides application-level validation.

        Args:
            table_name: Name of the table being loaded
            df: Spark DataFrame with data to validate

        Returns:
            Tuple of (is_valid, list of violations)
        """
        violations = []

        if table_name not in self.FK_RELATIONSHIPS:
            return True, violations

        fk_config = self.FK_RELATIONSHIPS[table_name]

        for fk_column, (ref_table, ref_column) in fk_config.items():
            if fk_column not in df.columns:
                continue

            # Get distinct FK values from the DataFrame
            fk_values = df.select(fk_column).filter(self.F.col(fk_column).isNotNull()).distinct()

            if fk_values.count() == 0:
                continue

            # Get valid PK values from reference table
            ref_full_name = self._get_full_table_name(ref_table)
            try:
                ref_df = self.spark.table(ref_full_name)
                valid_values = ref_df.select(ref_column).distinct()

                # Find invalid FK values
                invalid_values = fk_values.join(valid_values, fk_values[fk_column] == valid_values[ref_column], 'left_anti')

                if invalid_values.count() > 0:
                    invalid_list = [row[fk_column] for row in invalid_values.collect()]
                    violations.append({
                        'table': table_name,
                        'column': fk_column,
                        'references': f"{ref_table}.{ref_column}",
                        'invalid_values': invalid_list[:10],  # Limit to first 10
                        'total_violations': len(invalid_list)
                    })

            except Exception as e:
                self.logger.warning(f"Could not validate FK {fk_column} -> {ref_table}: {str(e)}")

        return len(violations) == 0, violations

    def load_csv_to_table(
        self,
        csv_path: str,
        table_name: str,
        validate_fk: bool = True,
        mode: str = "append"
    ) -> Dict:
        """
        Load a CSV file into a Delta table

        Args:
            csv_path: Path to CSV file (in Volume or local)
            table_name: Target table name
            validate_fk: Whether to validate foreign keys
            mode: Write mode ('append', 'overwrite', 'merge')

        Returns:
            Dictionary with load results
        """
        result = {
            'table': table_name,
            'csv_path': csv_path,
            'status': 'unknown',
            'rows_loaded': 0,
            'fk_violations': [],
            'error': None
        }

        try:
            self.logger.info(f"📄 Loading {csv_path} -> {table_name}")

            # Read CSV with schema inference
            df = self.spark.read.option("header", "true").option("inferSchema", "true").csv(csv_path)

            initial_count = df.count()
            self.logger.info(f"   Read {initial_count} rows from CSV")

            # Validate foreign keys if enabled
            if validate_fk:
                is_valid, violations = self.validate_foreign_keys(table_name, df)
                if not is_valid:
                    result['fk_violations'] = violations
                    self.logger.warning(f"   ⚠️  FK violations found: {len(violations)} issues")

                    # Filter out invalid rows if strict mode
                    if self.config.get('csv_loader', {}).get('validation', {}).get('strict_mode', False):
                        self.logger.error(f"   ❌ Strict mode: aborting load due to FK violations")
                        result['status'] = 'failed'
                        result['error'] = 'FK validation failed in strict mode'
                        return result

            # Get full table name
            full_table_name = self._get_full_table_name(table_name)

            # Add audit columns if not present
            if 'created_at' not in df.columns:
                df = df.withColumn('created_at', self.F.current_timestamp())
            if 'updated_at' not in df.columns:
                df = df.withColumn('updated_at', self.F.current_timestamp())

            # Write to table
            if mode == 'merge':
                # Use MERGE for upsert
                pk_column = self._get_primary_key_column(table_name)
                if pk_column:
                    df.createOrReplaceTempView("source_data")

                    merge_sql = f"""
                    MERGE INTO {full_table_name} AS target
                    USING source_data AS source
                    ON target.{pk_column} = source.{pk_column}
                    WHEN MATCHED THEN UPDATE SET *
                    WHEN NOT MATCHED THEN INSERT *
                    """
                    self.spark.sql(merge_sql)
                else:
                    # Fall back to append if no PK
                    df.write.mode('append').saveAsTable(full_table_name)
            else:
                df.write.mode(mode).saveAsTable(full_table_name)

            result['rows_loaded'] = initial_count
            result['status'] = 'success'
            self.logger.info(f"   ✅ Loaded {initial_count} rows to {table_name}")

        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            self.logger.error(f"   ❌ Failed to load {table_name}: {str(e)}")

        return result

    def _get_primary_key_column(self, table_name: str) -> Optional[str]:
        """Get the primary key column for a table"""
        pk_mapping = {
            'ref_priority_levels': 'priority_code',
            'ref_status_types': 'status_code',
            'ref_use_case_types': 'type_code',
            'ref_complexity_levels': 'complexity_code',
            'ref_dq_rule_types': 'rule_type_code',
            'ref_business_domains': 'domain_code',
            'use_case_master': 'use_case_id',
            'use_case_details': 'detail_id',
            'functional_requirements': 'requirement_id',
            'nonfunctional_requirements': 'requirement_id',
            'source_systems': 'system_id',
            'source_tables': 'source_table_id',
            'source_columns': 'column_id',
            'target_tables': 'target_table_id',
            'target_columns': 'column_id',
            'data_quality_rules': 'rule_id',
            'dq_execution_log': 'execution_id',
            'transformation_rules': 'transformation_id',
            'stakeholders': 'stakeholder_id',
        }
        return pk_mapping.get(table_name)

    def bulk_load_from_volume(
        self,
        volume_folder: str = None,
        validate_fk: bool = True,
        mode: str = "append"
    ) -> Dict:
        """
        Bulk load all CSV files from a volume folder

        Args:
            volume_folder: Folder in volume (default: csv_uploads)
            volume_folder: Folder in volume (default: csv_uploads)
            validate_fk: Whether to validate foreign keys
            mode: Write mode

        Returns:
            Summary of all load operations
        """
        if volume_folder is None:
            volume_folder = self.upload_volume_path

        self.logger.info("=" * 80)
        self.logger.info("STARTING BULK CSV LOAD")
        self.logger.info(f"Source: {volume_folder}")
        self.logger.info("=" * 80)

        # List files in volume
        try:
            from pyspark.dbutils import DBUtils
            dbutils = DBUtils(self.spark)
            files = dbutils.fs.ls(volume_folder.replace('/Volumes/', '/Volumes/'))
            csv_files = [f.path for f in files if f.path.endswith('.csv')]
        except:
            # Fallback: list files directly
            csv_files = [
                os.path.join(volume_folder, f)
                for f in os.listdir(volume_folder)
                if f.endswith('.csv')
            ]

        if not csv_files:
            self.logger.warning("No CSV files found in volume")
            return {'status': 'no_files', 'files_processed': 0}

        self.logger.info(f"Found {len(csv_files)} CSV files")

        # Create mapping of filename to table
        file_to_table = {}
        for csv_path in csv_files:
            filename = os.path.basename(csv_path).replace('.csv', '')
            # Match to table in load order
            for table in self.TABLE_LOAD_ORDER:
                if table in filename or filename in table:
                    file_to_table[csv_path] = table
                    break

        # Load files in dependency order
        results = []
        for table in self.TABLE_LOAD_ORDER:
            matching_files = [f for f, t in file_to_table.items() if t == table]
            for csv_path in matching_files:
                result = self.load_csv_to_table(csv_path, table, validate_fk, mode)
                results.append(result)

                if result['status'] == 'success':
                    self.load_results['successful_files'].append(csv_path)
                    self.load_results['rows_loaded'][table] = result['rows_loaded']
                else:
                    self.load_results['failed_files'].append(csv_path)
                    self.load_results['errors'].append(result['error'])

                if result['fk_violations']:
                    self.load_results['fk_violations'].extend(result['fk_violations'])

        # Summary
        self.logger.info("")
        self.logger.info("=" * 80)
        self.logger.info("BULK LOAD SUMMARY")
        self.logger.info("=" * 80)
        self.logger.info(f"Files processed: {len(results)}")
        self.logger.info(f"Successful: {len(self.load_results['successful_files'])}")
        self.logger.info(f"Failed: {len(self.load_results['failed_files'])}")
        self.logger.info(f"FK violations: {len(self.load_results['fk_violations'])}")
        self.logger.info(f"Total rows loaded: {sum(self.load_results['rows_loaded'].values())}")

        return {
            'status': 'completed',
            'files_processed': len(results),
            'successful': len(self.load_results['successful_files']),
            'failed': len(self.load_results['failed_files']),
            'results': results
        }

    def insert_row(self, table_name: str, data: Dict, validate_fk: bool = True) -> Dict:
        """
        Insert a single row into a table (for Streamlit app integration)

        Args:
            table_name: Target table name
            data: Dictionary of column -> value

        Returns:
            Insert result
        """
        result = {
            'table': table_name,
            'status': 'unknown',
            'error': None
        }

        try:
            # Create DataFrame from dictionary
            df = self.spark.createDataFrame([data])

            # Validate FK if enabled
            if validate_fk:
                is_valid, violations = self.validate_foreign_keys(table_name, df)
                if not is_valid:
                    result['status'] = 'failed'
                    result['error'] = f"FK validation failed: {violations}"
                    return result

            # Add timestamps
            if 'created_at' not in data:
                df = df.withColumn('created_at', self.F.current_timestamp())
            if 'updated_at' not in data:
                df = df.withColumn('updated_at', self.F.current_timestamp())

            # Insert
            full_table_name = self._get_full_table_name(table_name)
            df.write.mode('append').saveAsTable(full_table_name)

            result['status'] = 'success'
            self.logger.info(f"✅ Inserted row into {table_name}")

        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            self.logger.error(f"❌ Failed to insert into {table_name}: {str(e)}")

        return result

    def update_row(self, table_name: str, pk_column: str, pk_value: str, updates: Dict) -> Dict:
        """
        Update a single row in a table (for Streamlit app integration)

        Args:
            table_name: Target table name
            pk_column: Primary key column name
            pk_value: Primary key value
            updates: Dictionary of column -> new_value

        Returns:
            Update result
        """
        result = {
            'table': table_name,
            'pk_value': pk_value,
            'status': 'unknown',
            'error': None
        }

        try:
            full_table_name = self._get_full_table_name(table_name)

            # Build SET clause
            set_clauses = []
            for col, val in updates.items():
                if isinstance(val, str):
                    set_clauses.append(f"{col} = '{val}'")
                elif val is None:
                    set_clauses.append(f"{col} = NULL")
                else:
                    set_clauses.append(f"{col} = {val}")

            # Add updated_at
            set_clauses.append("updated_at = CURRENT_TIMESTAMP()")

            set_clause = ", ".join(set_clauses)

            # Execute update
            update_sql = f"""
            UPDATE {full_table_name}
            SET {set_clause}
            WHERE {pk_column} = '{pk_value}'
            """
            self.spark.sql(update_sql)

            result['status'] = 'success'
            self.logger.info(f"✅ Updated row in {table_name} where {pk_column}={pk_value}")

        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            self.logger.error(f"❌ Failed to update {table_name}: {str(e)}")

        return result


# Convenience function for notebook usage
def load_csvs_to_databricks(
    config_path: str = None,
    environment: str = "dev",
    volume_folder: str = None,
    validate_fk: bool = True
) -> Dict:
    """
    Load CSV files from Unity Catalog Volume into Delta tables

    Args:
        config_path: Path to configuration file
        environment: Environment (dev, prod)
        volume_folder: Path to folder containing CSVs
        validate_fk: Whether to validate foreign keys

    Returns:
        Load summary
    """
    loader = DatabricksCSVBulkLoader(config_path=config_path, environment=environment)
    return loader.bulk_load_from_volume(volume_folder=volume_folder, validate_fk=validate_fk)
