"""
S3 Integration Service Module

This module handles uploading generated DAG files to Amazon S3 bucket.
It provides methods for secure file uploads, bucket management, and error handling.
"""

import os
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path
from datetime import datetime

import boto3
from botocore.exceptions import ClientError, NoCredentialsError, PartialCredentialsError
from decouple import config


logger = logging.getLogger(__name__)


class S3Service:
    """
    Service class for handling S3 operations for DAG files.

    This service provides methods to:
    - Upload DAG files to S3 bucket
    - Manage S3 bucket operations
    - Handle AWS credentials and errors
    - Provide upload status and metadata
    """

    def __init__(self,
                 aws_access_key_id: str = None,
                 aws_secret_access_key: str = None,
                 bucket_name: str = None,
                 region_name: str = None):
        """
        Initialize the S3 Service.

        Args:
            aws_access_key_id (str): AWS Access Key ID
            aws_secret_access_key (str): AWS Secret Access Key
            bucket_name (str): S3 bucket name for DAG files
            region_name (str): AWS region name
        """
        # Load configuration from environment or parameters
        self.aws_access_key_id = aws_access_key_id or config(
            'AWS_ACCESS_KEY_ID', default='')
        self.aws_secret_access_key = aws_secret_access_key or config(
            'AWS_SECRET_ACCESS_KEY', default='')
        self.bucket_name = bucket_name or config(
            'AWS_STORAGE_BUCKET_NAME', default='')
        self.region_name = region_name or config(
            'AWS_S3_REGION_NAME', default='us-east-1')

        # Initialize S3 client
        self.s3_client = None
        self._initialize_s3_client()

    def _initialize_s3_client(self):
        """Initialize the S3 client with credentials."""
        try:
            if self.aws_access_key_id and self.aws_secret_access_key:
                self.s3_client = boto3.client(
                    's3',
                    aws_access_key_id=self.aws_access_key_id,
                    aws_secret_access_key=self.aws_secret_access_key,
                    region_name=self.region_name
                )
            else:
                # Use default credentials (IAM role, environment, etc.)
                self.s3_client = boto3.client(
                    's3', region_name=self.region_name)

            logger.info("S3 client initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize S3 client: {str(e)}")
            self.s3_client = None

    def check_credentials(self) -> Dict[str, Any]:
        """
        Check if AWS credentials are valid and S3 is accessible.

        Returns:
            Dict[str, Any]: Status information about credentials and S3 access
        """
        result = {
            'credentials_valid': False,
            'bucket_accessible': False,
            'error': None,
            'bucket_exists': False
        }

        if not self.s3_client:
            result['error'] = "S3 client not initialized"
            return result

        try:
            # Test credentials by listing buckets
            self.s3_client.list_buckets()
            result['credentials_valid'] = True

            # Check if bucket exists and is accessible
            if self.bucket_name:
                try:
                    self.s3_client.head_bucket(Bucket=self.bucket_name)
                    result['bucket_exists'] = True
                    result['bucket_accessible'] = True

                except ClientError as e:
                    error_code = e.response['Error']['Code']
                    if error_code == '404':
                        result['error'] = f"Bucket '{self.bucket_name}' does not exist"
                    elif error_code == '403':
                        result['error'] = f"Access denied to bucket '{self.bucket_name}'"
                    else:
                        result['error'] = f"Error accessing bucket: {str(e)}"
            else:
                result['error'] = "No bucket name configured"

        except NoCredentialsError:
            result['error'] = "AWS credentials not found"

        except PartialCredentialsError:
            result['error'] = "Incomplete AWS credentials"

        except ClientError as e:
            result['error'] = f"AWS client error: {str(e)}"

        except Exception as e:
            result['error'] = f"Unexpected error: {str(e)}"

        return result

    def upload_dag_file(self,
                        local_file_path: str,
                        s3_key: str = None,
                        dag_folder_prefix: str = 'dags') -> Dict[str, Any]:
        """
        Upload a DAG file to S3 bucket.

        Args:
            local_file_path (str): Path to the local DAG file
            s3_key (str): S3 object key. If None, uses filename with dag_folder_prefix
            dag_folder_prefix (str): Prefix folder for DAG files in S3

        Returns:
            Dict[str, Any]: Upload result with status and metadata
        """
        result = {
            'success': False,
            's3_key': None,
            's3_url': None,
            'file_size': 0,
            'upload_time': None,
            'error': None
        }

        if not self.s3_client:
            result['error'] = "S3 client not initialized"
            return result

        if not self.bucket_name:
            result['error'] = "S3 bucket name not configured"
            return result

        try:
            # Check if local file exists
            local_path = Path(local_file_path)
            if not local_path.exists():
                result['error'] = f"Local file does not exist: {local_file_path}"
                return result

            # Determine S3 key
            if s3_key is None:
                filename = local_path.name
                s3_key = f"{dag_folder_prefix}/{filename}" if dag_folder_prefix else filename

            # Get file size
            file_size = local_path.stat().st_size
            result['file_size'] = file_size
            result['s3_key'] = s3_key

            # Upload file to S3
            upload_start = datetime.now()

            with open(local_file_path, 'rb') as file:
                self.s3_client.upload_fileobj(
                    file,
                    self.bucket_name,
                    s3_key,
                    ExtraArgs={
                        'ContentType': 'text/x-python',
                        'Metadata': {
                            'uploaded_at': upload_start.isoformat(),
                            'original_filename': local_path.name,
                            'file_type': 'airflow_dag'
                        }
                    }
                )

            upload_end = datetime.now()
            upload_duration = (upload_end - upload_start).total_seconds()

            # Generate S3 URL
            s3_url = f"s3://{self.bucket_name}/{s3_key}"

            result.update({
                'success': True,
                's3_url': s3_url,
                'upload_time': upload_duration,
                'uploaded_at': upload_end.isoformat()
            })

            logger.info(f"Successfully uploaded DAG file to S3: {s3_url}")

        except ClientError as e:
            error_msg = f"S3 client error during upload: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        except Exception as e:
            error_msg = f"Unexpected error during upload: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        return result

    def upload_multiple_dag_files(self,
                                  file_paths: List[str],
                                  dag_folder_prefix: str = 'dags') -> Dict[str, Any]:
        """
        Upload multiple DAG files to S3 bucket.

        Args:
            file_paths (List[str]): List of local file paths to upload
            dag_folder_prefix (str): Prefix folder for DAG files in S3

        Returns:
            Dict[str, Any]: Batch upload results
        """
        results = {
            'total_files': len(file_paths),
            'successful_uploads': 0,
            'failed_uploads': 0,
            'upload_results': [],
            'summary': {
                'total_size': 0,
                'total_duration': 0,
                'started_at': datetime.now().isoformat()
            }
        }

        start_time = datetime.now()

        for file_path in file_paths:
            upload_result = self.upload_dag_file(
                file_path, dag_folder_prefix=dag_folder_prefix)

            if upload_result['success']:
                results['successful_uploads'] += 1
                results['summary']['total_size'] += upload_result['file_size']
                results['summary']['total_duration'] += upload_result.get(
                    'upload_time', 0)
            else:
                results['failed_uploads'] += 1

            results['upload_results'].append({
                'file_path': file_path,
                'result': upload_result
            })

        end_time = datetime.now()
        results['summary']['completed_at'] = end_time.isoformat()
        results['summary']['batch_duration'] = (
            end_time - start_time).total_seconds()

        logger.info(
            f"Batch upload completed: {results['successful_uploads']}/{results['total_files']} files uploaded successfully")

        return results

    def list_dag_files_in_s3(self, dag_folder_prefix: str = 'dags') -> Dict[str, Any]:
        """
        List all DAG files in the S3 bucket.

        Args:
            dag_folder_prefix (str): Prefix folder for DAG files in S3

        Returns:
            Dict[str, Any]: List of DAG files with metadata
        """
        result = {
            'success': False,
            'files': [],
            'total_files': 0,
            'total_size': 0,
            'error': None
        }

        if not self.s3_client or not self.bucket_name:
            result['error'] = "S3 client or bucket not configured"
            return result

        try:
            # List objects with the specified prefix
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=f"{dag_folder_prefix}/" if dag_folder_prefix else ""
            )

            if 'Contents' in response:
                for obj in response['Contents']:
                    if obj['Key'].endswith('.py'):
                        file_info = {
                            'key': obj['Key'],
                            'size': obj['Size'],
                            'last_modified': obj['LastModified'].isoformat(),
                            's3_url': f"s3://{self.bucket_name}/{obj['Key']}",
                            'filename': Path(obj['Key']).name
                        }
                        result['files'].append(file_info)
                        result['total_size'] += obj['Size']

                result['total_files'] = len(result['files'])
                result['success'] = True

            else:
                result['success'] = True  # Empty bucket is still successful

        except ClientError as e:
            error_msg = f"Error listing S3 objects: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        except Exception as e:
            error_msg = f"Unexpected error listing S3 objects: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        return result

    def delete_dag_file(self, s3_key: str) -> Dict[str, Any]:
        """
        Delete a DAG file from S3 bucket.

        Args:
            s3_key (str): S3 object key to delete

        Returns:
            Dict[str, Any]: Deletion result
        """
        result = {
            'success': False,
            'deleted_key': s3_key,
            'error': None
        }

        if not self.s3_client or not self.bucket_name:
            result['error'] = "S3 client or bucket not configured"
            return result

        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=s3_key)
            result['success'] = True
            logger.info(f"Successfully deleted S3 object: {s3_key}")

        except ClientError as e:
            error_msg = f"Error deleting S3 object: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        except Exception as e:
            error_msg = f"Unexpected error deleting S3 object: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        return result

    def get_bucket_info(self) -> Dict[str, Any]:
        """
        Get information about the configured S3 bucket.

        Returns:
            Dict[str, Any]: Bucket information and statistics
        """
        result = {
            'bucket_name': self.bucket_name,
            'region': self.region_name,
            'accessible': False,
            'total_objects': 0,
            'total_size': 0,
            'dag_files_count': 0,
            'error': None
        }

        if not self.s3_client or not self.bucket_name:
            result['error'] = "S3 client or bucket not configured"
            return result

        try:
            # Check bucket access
            self.s3_client.head_bucket(Bucket=self.bucket_name)
            result['accessible'] = True

            # Get bucket statistics
            response = self.s3_client.list_objects_v2(Bucket=self.bucket_name)

            if 'Contents' in response:
                result['total_objects'] = len(response['Contents'])
                result['total_size'] = sum(obj['Size']
                                           for obj in response['Contents'])
                result['dag_files_count'] = len([
                    obj for obj in response['Contents']
                    if obj['Key'].endswith('.py')
                ])

        except ClientError as e:
            error_msg = f"Error accessing bucket info: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        except Exception as e:
            error_msg = f"Unexpected error getting bucket info: {str(e)}"
            result['error'] = error_msg
            logger.error(error_msg)

        return result


def get_s3_service(**kwargs) -> S3Service:
    """
    Factory function to create and return an S3Service instance.

    Args:
        **kwargs: Optional parameters to override default configuration

    Returns:
        S3Service: Configured service instance
    """
    return S3Service(**kwargs)
