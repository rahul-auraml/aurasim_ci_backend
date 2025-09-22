"""
DAG Factory Service Module

This module handles the conversion of YAML configurations to Apache Airflow DAG files
using the dag-factory library. It provides validation, processing, and error handling
for YAML-based DAG definitions.
"""

import os
import yaml
import tempfile
import logging
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
from datetime import datetime

from dagfactory.dagfactory import _DagFactory as DagFactory
from dagfactory.exceptions import DagFactoryConfigException


logger = logging.getLogger(__name__)


class DAGFactoryService:
    """
    Service class for handling YAML to DAG conversion using dag-factory.

    This service provides methods to:
    - Validate YAML configuration files
    - Convert YAML to DAG Python files
    - Handle errors and provide detailed feedback
    - Generate DAG metadata
    """

    def __init__(self, output_dir: str = None):
        """
        Initialize the DAG Factory Service.

        Args:
            output_dir (str): Directory where generated DAG files will be stored.
                            If None, uses a temporary directory.
        """
        self.output_dir = output_dir or tempfile.mkdtemp(prefix='dags_')
        self.ensure_output_directory()

    def ensure_output_directory(self):
        """Ensure the output directory exists."""
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

    def validate_yaml_config(self, yaml_content: str) -> Tuple[bool, Optional[str], Optional[Dict]]:
        """
        Validate YAML configuration for DAG factory.

        Args:
            yaml_content (str): The YAML content as string

        Returns:
            Tuple[bool, Optional[str], Optional[Dict]]: 
                - success flag
                - error message if validation fails
                - parsed YAML data if successful
        """
        try:
            # Parse YAML content
            yaml_data = yaml.safe_load(yaml_content)

            if not yaml_data:
                return False, "Empty YAML content", None

            # Basic structure validation
            if not isinstance(yaml_data, dict):
                return False, "YAML must be a dictionary/object", None

            # Check for required top-level keys
            if 'default' not in yaml_data and 'dags' not in yaml_data:
                return False, "YAML must contain 'default' or 'dags' section", None

            # Validate DAG structure if 'dags' section exists
            if 'dags' in yaml_data:
                dags_section = yaml_data['dags']
                if not isinstance(dags_section, dict):
                    return False, "'dags' section must be a dictionary", None

                for dag_id, dag_config in dags_section.items():
                    if not isinstance(dag_config, dict):
                        return False, f"DAG '{dag_id}' configuration must be a dictionary", None

                    # Check required fields for each DAG
                    required_fields = ['tasks']
                    for field in required_fields:
                        if field not in dag_config:
                            return False, f"DAG '{dag_id}' missing required field: '{field}'", None

                    # Validate tasks structure
                    tasks = dag_config.get('tasks', {})
                    if not isinstance(tasks, dict):
                        return False, f"DAG '{dag_id}' tasks must be a dictionary", None

                    for task_id, task_config in tasks.items():
                        if not isinstance(task_config, dict):
                            return False, f"Task '{task_id}' in DAG '{dag_id}' must be a dictionary", None

                        # Check for operator
                        if 'operator' not in task_config:
                            return False, f"Task '{task_id}' in DAG '{dag_id}' missing 'operator' field", None

            logger.info("YAML validation successful")
            return True, None, yaml_data

        except yaml.YAMLError as e:
            error_msg = f"YAML parsing error: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None

        except Exception as e:
            error_msg = f"Validation error: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None

    def convert_yaml_to_dag(self, yaml_content: str, dag_filename: str = None) -> Dict[str, Any]:
        """
        Convert YAML content to DAG Python file using dag-factory.

        Args:
            yaml_content (str): The YAML configuration content
            dag_filename (str): Optional filename for the generated DAG file

        Returns:
            Dict[str, Any]: Result dictionary containing:
                - success (bool): Whether conversion was successful
                - dag_files (List[str]): List of generated DAG file paths
                - error (str): Error message if conversion failed
                - metadata (Dict): Metadata about generated DAGs
        """
        result = {
            'success': False,
            'dag_files': [],
            'error': None,
            'metadata': {}
        }

        try:
            # First validate the YAML
            is_valid, error_msg, yaml_data = self.validate_yaml_config(
                yaml_content)
            if not is_valid:
                result['error'] = error_msg
                return result

            # Create a temporary YAML file for dag-factory
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yml', delete=False) as temp_file:
                temp_file.write(yaml_content)
                temp_yaml_path = temp_file.name

            try:
                # Initialize dag-factory
                dag_factory = DagFactory(temp_yaml_path)

                # Generate DAGs
                dag_factory.clean_dags(self.output_dir)
                dag_factory.generate_dags(self.output_dir)

                # Collect generated DAG files
                dag_files = []
                metadata = {}

                # Get all Python files in output directory
                for file_path in Path(self.output_dir).glob('*.py'):
                    dag_files.append(str(file_path))

                # Extract metadata from YAML data
                if 'dags' in yaml_data:
                    for dag_id, dag_config in yaml_data['dags'].items():
                        metadata[dag_id] = {
                            'dag_id': dag_id,
                            'description': dag_config.get('description', ''),
                            'schedule_interval': dag_config.get('schedule_interval', None),
                            'start_date': str(dag_config.get('start_date', '')),
                            'task_count': len(dag_config.get('tasks', {})),
                            'tasks': list(dag_config.get('tasks', {}).keys()),
                            'generated_at': datetime.now().isoformat()
                        }

                result.update({
                    'success': True,
                    'dag_files': dag_files,
                    'metadata': metadata
                })

                logger.info(
                    f"Successfully generated {len(dag_files)} DAG files")

            finally:
                # Clean up temporary YAML file
                os.unlink(temp_yaml_path)

        except DagFactoryConfigException as e:
            error_msg = f"DAG Factory configuration error: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        except Exception as e:
            error_msg = f"Unexpected error during DAG conversion: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        return result

    def get_dag_file_content(self, dag_file_path: str) -> Optional[str]:
        """
        Read and return the content of a generated DAG file.

        Args:
            dag_file_path (str): Path to the DAG file

        Returns:
            Optional[str]: DAG file content or None if file doesn't exist
        """
        try:
            with open(dag_file_path, 'r') as file:
                return file.read()
        except FileNotFoundError:
            logger.warning(f"DAG file not found: {dag_file_path}")
            return None
        except Exception as e:
            logger.error(f"Error reading DAG file {dag_file_path}: {str(e)}")
            return None

    def list_generated_dags(self) -> List[Dict[str, str]]:
        """
        List all generated DAG files in the output directory.

        Returns:
            List[Dict[str, str]]: List of dictionaries containing DAG file info
        """
        dag_files = []

        try:
            for file_path in Path(self.output_dir).glob('*.py'):
                file_stats = file_path.stat()
                dag_files.append({
                    'filename': file_path.name,
                    'full_path': str(file_path),
                    'size': file_stats.st_size,
                    'modified_at': datetime.fromtimestamp(file_stats.st_mtime).isoformat(),
                    'created_at': datetime.fromtimestamp(file_stats.st_ctime).isoformat()
                })

        except Exception as e:
            logger.error(f"Error listing DAG files: {str(e)}")

        return dag_files

    def cleanup_output_directory(self):
        """Remove all files from the output directory."""
        try:
            for file_path in Path(self.output_dir).glob('*'):
                if file_path.is_file():
                    file_path.unlink()
            logger.info(f"Cleaned up output directory: {self.output_dir}")
        except Exception as e:
            logger.error(f"Error cleaning up output directory: {str(e)}")

    def create_example_yaml(self) -> str:
        """
        Create and return an example YAML configuration for testing.

        Returns:
            str: Example YAML configuration
        """
        example_yaml = """
default:
  owner: 'data-team'
  depends_on_past: false
  start_date: 2024-01-01
  email_on_failure: false
  email_on_retry: false
  retries: 1
  retry_delay_sec: 300

dags:
  example_dag:
    description: 'Example DAG created with dag-factory'
    schedule_interval: '@daily'
    default_args:
      owner: 'data-team'
    tasks:
      task_1:
        operator: airflow.operators.bash_operator.BashOperator
        bash_command: 'echo "Hello World from Task 1"'
      
      task_2:
        operator: airflow.operators.bash_operator.BashOperator
        bash_command: 'echo "Hello World from Task 2"'
        dependencies: [task_1]
      
      task_3:
        operator: airflow.operators.python_operator.PythonOperator
        python_callable_name: example_python_function
        python_callable_file: /path/to/python/functions.py
        dependencies: [task_2]
"""
        return example_yaml.strip()


def get_dag_factory_service(output_dir: str = None) -> DAGFactoryService:
    """
    Factory function to create and return a DAGFactoryService instance.

    Args:
        output_dir (str): Optional output directory for generated DAGs

    Returns:
        DAGFactoryService: Configured service instance
    """
    return DAGFactoryService(output_dir=output_dir)
