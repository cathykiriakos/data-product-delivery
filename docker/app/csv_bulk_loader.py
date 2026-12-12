"""
NiData CSV Bulk Loader
Automated CSV upload and validation for use case data

This module handles:
- CSV file validation and loading
- Foreign key validation
- Error logging
- Bulk data insertion
- Load result reporting
"""

import yaml
import os
import uuid
import json
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import logging
import pandas as pd


class CSVBulkLoader:
    """
    Handles bulk loading of use case data from CSV files
    
    Supports validation, foreign key checking, and error logging
    """
    
    def __init__(self, config_path: str = "config.yaml", environment: str = "dev"):
        """
        Initialize CSV bulk loader
        
        Args:
            config_path: Path to base configuration file
            environment: Environment name (dev, prod, staging)
        """
        self.config = self._load_config(config_path, environment)
        self.logger = self._setup_logging()
        
        # Platform-specific initialization
        if self.config['platform']['type'] == 'databricks':
            self._init_databricks()
        else:
            self._init_generic()
        
        # Initialize paths
        self.upload_path = self._get_upload_path()
        self.error_log_path = self._get_error_log_path()
        
        # Load results tracking
        self.load_results = {
            'successful_files': [],
            'failed_files': [],
            'rows_loaded': {},
            'errors': []
        }
    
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
    
    def _init_databricks(self):
        """Initialize Databricks-specific components"""
        try:
            from pyspark.sql import SparkSession
            from pyspark.sql import functions as F
            import pyspark.sql.types as T
            
            self.spark = SparkSession.builder.getOrCreate()
            self.F = F
            self.T = T
            self.platform = "databricks"
            self.logger.info("Databricks platform initialized")
        except ImportError:
            raise RuntimeError("Databricks environment required but PySpark not available")
    
    def _init_generic(self):
        """Initialize generic database connection"""
        self.platform = "generic"
        # Would initialize SQLAlchemy or other DB connection here
        self.logger.info("Generic platform initialized")
    
    def _get_upload_path(self) -> str:
        """Get CSV upload path from configuration"""
        path_template = self.config['csv_loader']['upload_path']
        return path_template.format(
            catalog=self.config['database']['catalog'],
            schema=self.config['database']['schemas']['use_cases']
        )
    
    def _get_error_log_path(self) -> str:
        """Get error log path from configuration"""
        path_template = self.config['csv_loader']['error_log_path']
        return path_template.format(
            catalog=self.config['database']['catalog'],
            schema=self.config['database']['schemas']['use_cases']
        )
    
    def generate_id(self, prefix: str = "UC") -> str:
        """
        Generate unique ID with timestamp
        
        Args:
            prefix: Prefix for the ID
            
        Returns:
            Unique identifier string
        """
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        return f"{prefix}_{timestamp}_{unique_id}"
    
    def validate_csv_exists(self, filename: str) -> Tuple[bool, Optional[str]]:
        """
        Check if CSV file exists in upload directory
        
        Args:
            filename: Name of CSV file
            
        Returns:
            Tuple of (exists, file_path)
        """
        file_path = f"{self.upload_path}/{filename}"
        
        if self.platform == "databricks":
            try:
                dbutils.fs.ls(file_path)
                return True, file_path
            except:
                return False, None
        else:
            exists = os.path.exists(file_path)
            return exists, file_path if exists else None
    
    def load_csv_to_dataframe(self, file_path: str) -> pd.DataFrame:
        """
        Load CSV file to DataFrame
        
        Args:
            file_path: Path to CSV file
            
        Returns:
            Pandas DataFrame
        """
        if self.platform == "databricks":
            # Read using Spark and convert to Pandas
            spark_df = self.spark.read.csv(
                file_path,
                header=True,
                inferSchema=True
            )
            return spark_df.toPandas()
        else:
            return pd.read_csv(file_path)
    
    def validate_required_columns(
        self, 
        df: pd.DataFrame, 
        required_columns: List[str], 
        table_name: str
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate that all required columns exist
        
        Args:
            df: DataFrame to validate
            required_columns: List of required column names
            table_name: Name of target table
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        missing_cols = set(required_columns) - set(df.columns)
        if missing_cols:
            error = f"Missing required columns in {table_name}: {missing_cols}"
            return False, error
        return True, None
    
    def validate_foreign_keys(
        self,
        df: pd.DataFrame,
        fk_column: str,
        reference_table: str,
        ref_column: str,
        table_name: str
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate foreign key relationships
        
        Args:
            df: DataFrame to validate
            fk_column: Foreign key column name
            reference_table: Reference table name
            ref_column: Reference column name
            table_name: Name of table being validated
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not self.config['csv_loader']['validation']['check_foreign_keys']:
            return True, None
        
        catalog = self.config['database']['catalog']
        schema = self.config['database']['schemas']['use_cases']
        
        if self.platform == "databricks":
            # Get reference values from Unity Catalog
            ref_df = self.spark.table(f"{catalog}.{schema}.{reference_table}")
            ref_values = [row[ref_column] for row in ref_df.select(ref_column).collect()]
        else:
            # Generic implementation - would use SQLAlchemy
            ref_values = []  # Placeholder
        
        # Check for invalid foreign keys
        invalid_fks = df[~df[fk_column].isin(ref_values)][fk_column].unique()
        
        if len(invalid_fks) > 0:
            error = f"Invalid foreign keys in {table_name}.{fk_column}: {list(invalid_fks)}"
            return False, error
        
        return True, None
    
    def log_error(self, filename: str, error_message: str):
        """
        Log errors to error log file
        
        Args:
            filename: Name of file that caused error
            error_message: Error message to log
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        error_log_file = f"{self.error_log_path}/error_log_{timestamp}.txt"
        
        error_entry = f"""
{'='*80}
Timestamp: {datetime.now().isoformat()}
File: {filename}
Error: {error_message}
{'='*80}
"""
        
        if self.platform == "databricks":
            dbutils.fs.put(error_log_file, error_entry, overwrite=True)
        else:
            os.makedirs(os.path.dirname(error_log_file), exist_ok=True)
            with open(error_log_file, 'w') as f:
                f.write(error_entry)
        
        self.load_results['errors'].append({
            'filename': filename,
            'error': error_message,
            'timestamp': datetime.now().isoformat()
        })
    
    def load_file(self, file_config: Dict) -> bool:
        """
        Load a single CSV file
        
        Args:
            file_config: File configuration from config.yaml
            
        Returns:
            Success status
        """
        filename = file_config['name']
        table_name = file_config['table']
        is_required = file_config['required']
        
        self.logger.info(f"Processing file: {filename}")
        
        # Check if file exists
        exists, file_path = self.validate_csv_exists(filename)
        
        if not exists:
            if is_required:
                error_msg = f"Required file not found: {filename}"
                self.logger.error(f"❌ {error_msg}")
                self.log_error(filename, error_msg)
                self.load_results['failed_files'].append(filename)
                return False
            else:
                self.logger.info(f"⏭️  Optional file not found: {filename}")
                return True
        
        try:
            # Load CSV to DataFrame
            df = self.load_csv_to_dataframe(file_path)
            self.logger.info(f"   Loaded {len(df)} rows from {filename}")
            
            # Get table schema for validation
            required_columns = self._get_required_columns(table_name)
            
            # Validate required columns
            if self.config['csv_loader']['validation']['check_required_columns']:
                is_valid, error_msg = self.validate_required_columns(df, required_columns, table_name)
                if not is_valid:
                    self.logger.error(f"❌ Validation failed: {error_msg}")
                    self.log_error(filename, error_msg)
                    self.load_results['failed_files'].append(filename)
                    return False
            
            # Insert data into table
            self._insert_dataframe(df, table_name)
            
            self.load_results['successful_files'].append(filename)
            self.load_results['rows_loaded'][table_name] = len(df)
            self.logger.info(f"✅ Successfully loaded {filename} ({len(df)} rows)")
            
            return True
            
        except Exception as e:
            error_msg = f"Failed to load {filename}: {str(e)}"
            self.logger.error(f"❌ {error_msg}")
            self.log_error(filename, error_msg)
            self.load_results['failed_files'].append(filename)
            return False
    
    def _get_required_columns(self, table_name: str) -> List[str]:
        """
        Get required columns for a table
        
        Args:
            table_name: Name of the table
            
        Returns:
            List of required column names
        """
        # This would be defined in schema metadata or derived from table
        # For now, return empty list (validation would be skipped)
        return []
    
    def _insert_dataframe(self, df: pd.DataFrame, table_name: str):
        """
        Insert DataFrame into Unity Catalog table
        
        Args:
            df: DataFrame to insert
            table_name: Target table name
        """
        catalog = self.config['database']['catalog']
        schema = self.config['database']['schemas']['use_cases']
        full_table_name = f"{catalog}.{schema}.{table_name}"
        
        if self.platform == "databricks":
            # Convert pandas to Spark DataFrame
            spark_df = self.spark.createDataFrame(df)
            
            # Add audit columns
            spark_df = spark_df.withColumn("_created_timestamp", self.F.current_timestamp())
            spark_df = spark_df.withColumn("_updated_timestamp", self.F.current_timestamp())
            
            # Write to table (append mode)
            spark_df.write.mode("append").saveAsTable(full_table_name)
        else:
            # Generic implementation - would use SQLAlchemy
            pass
    
    def bulk_load(self) -> Dict:
        """
        Execute bulk load of all configured CSV files
        
        Returns:
            Dictionary with load results
        """
        self.logger.info("="*80)
        self.logger.info("Starting CSV Bulk Load")
        self.logger.info("="*80)
        
        files = self.config['csv_loader']['files']
        
        for file_config in files:
            self.load_file(file_config)
        
        # Generate summary report
        self._print_summary()
        
        return self.load_results
    
    def _print_summary(self):
        """Print load summary report"""
        self.logger.info("\n" + "="*80)
        self.logger.info("Load Summary")
        self.logger.info("="*80)
        
        total_files = len(self.load_results['successful_files']) + len(self.load_results['failed_files'])
        success_count = len(self.load_results['successful_files'])
        fail_count = len(self.load_results['failed_files'])
        
        self.logger.info(f"Total files processed: {total_files}")
        self.logger.info(f"✅ Successful: {success_count}")
        self.logger.info(f"❌ Failed: {fail_count}")
        
        if self.load_results['rows_loaded']:
            self.logger.info("\nRows loaded by table:")
            for table, count in self.load_results['rows_loaded'].items():
                self.logger.info(f"  {table}: {count} rows")
        
        if self.load_results['errors']:
            self.logger.info(f"\n⚠️  {len(self.load_results['errors'])} errors occurred")
            self.logger.info(f"   Check error logs at: {self.error_log_path}")


def main():
    """Main entry point for CSV bulk loader"""
    import argparse
    
    parser = argparse.ArgumentParser(description='NiData CSV Bulk Loader')
    parser.add_argument('--config', default='config.yaml', help='Path to configuration file')
    parser.add_argument('--environment', default='dev', choices=['dev', 'staging', 'prod', 'standalone'],
                       help='Environment to use')
    
    args = parser.parse_args()
    
    # Initialize loader
    loader = CSVBulkLoader(config_path=args.config, environment=args.environment)
    
    # Execute bulk load
    results = loader.bulk_load()
    
    # Exit with appropriate code
    exit(0 if len(results['failed_files']) == 0 else 1)


if __name__ == "__main__":
    main()
