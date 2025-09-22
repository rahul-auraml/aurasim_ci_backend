"""
Django REST Framework Views for DAG Factory Application

This module defines API endpoints for DAG configuration management,
YAML processing, and S3 operations.
"""

import hashlib
import logging
from typing import Dict, Any

from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import transaction
from django.contrib.auth.models import User

from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, JSONParser
from rest_framework.pagination import PageNumberPagination

from .models import DAGConfiguration, GeneratedDAG, S3Upload, ConversionHistory
from .serializers import (
    DAGConfigurationSerializer, DAGConfigurationListSerializer,
    GeneratedDAGSerializer, GeneratedDAGListSerializer,
    S3UploadSerializer, ConversionHistorySerializer,
    YAMLUploadSerializer, DAGProcessingSerializer,
    S3UploadRequestSerializer, DAGValidationSerializer,
    BulkOperationSerializer
)
from .services import get_dag_factory_service
from .s3_service import get_s3_service


logger = logging.getLogger(__name__)


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class DAGConfigurationViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing DAG configurations.

    Provides CRUD operations for DAG configurations and additional
    actions for YAML processing and validation.
    """

    queryset = DAGConfiguration.objects.all()
    serializer_class = DAGConfigurationSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    parser_classes = [MultiPartParser, JSONParser]

    def get_serializer_class(self):
        if self.action == 'list':
            return DAGConfigurationListSerializer
        return DAGConfigurationSerializer

    def perform_create(self, serializer):
        # Calculate YAML hash
        yaml_content = serializer.validated_data['yaml_content']
        yaml_hash = hashlib.sha256(yaml_content.encode()).hexdigest()

        # Save with current user and hash
        serializer.save(
            created_by=self.request.user,
            yaml_hash=yaml_hash
        )

        # Create history entry
        ConversionHistory.objects.create(
            configuration=serializer.instance,
            operation_type='yaml_upload',
            operation_status='completed',
            performed_by=self.request.user
        )

    @action(detail=False, methods=['post'])
    def upload_yaml(self, request):
        """
        Upload YAML file or content to create a new DAG configuration.
        """
        serializer = YAMLUploadSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data

        # Extract YAML content
        yaml_content = data.get('yaml_content')
        yaml_filename = data.get('yaml_filename')

        if data.get('yaml_file'):
            yaml_file = data['yaml_file']
            yaml_content = yaml_file.read().decode('utf-8')
            yaml_filename = yaml_file.name

        # Create DAG configuration
        yaml_hash = hashlib.sha256(yaml_content.encode()).hexdigest()

        dag_config = DAGConfiguration.objects.create(
            name=data['name'],
            description=data.get('description', ''),
            yaml_content=yaml_content,
            yaml_filename=yaml_filename,
            yaml_hash=yaml_hash,
            created_by=request.user
        )

        # Create history entry
        ConversionHistory.objects.create(
            configuration=dag_config,
            operation_type='yaml_upload',
            operation_status='completed',
            performed_by=request.user
        )

        # Auto-process if requested
        if data.get('auto_process', False):
            self._process_dag_configuration(
                dag_config, data.get('auto_upload_to_s3', False))

        serializer = DAGConfigurationSerializer(dag_config)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def process(self, request, pk=None):
        """
        Process a DAG configuration to generate DAG files.
        """
        dag_config = get_object_or_404(DAGConfiguration, pk=pk)

        serializer = DAGProcessingSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data
        force_reprocess = data.get('force_reprocess', False)
        upload_to_s3 = data.get('upload_to_s3', False)

        # Check if already processed and not forcing reprocess
        if not force_reprocess and dag_config.status == 'completed':
            return Response(
                {'error': 'Configuration already processed. Use force_reprocess=true to reprocess.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Process the configuration
        result = self._process_dag_configuration(dag_config, upload_to_s3)

        if result['success']:
            return Response({
                'message': 'DAG processing completed successfully',
                'configuration': DAGConfigurationSerializer(dag_config).data,
                'generated_dags': result['generated_dags'],
                's3_uploads': result.get('s3_uploads', [])
            })
        else:
            return Response(
                {'error': result['error']},
                status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=True, methods=['get'])
    def generated_dags(self, request, pk=None):
        """
        Get generated DAGs for a configuration.
        """
        dag_config = get_object_or_404(DAGConfiguration, pk=pk)
        generated_dags = dag_config.generated_dags.all()

        serializer = GeneratedDAGListSerializer(generated_dags, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def validate_yaml(self, request):
        """
        Validate YAML content without creating a configuration.
        """
        serializer = DAGValidationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        yaml_content = serializer.validated_data['yaml_content']

        # Use DAG factory service to validate
        dag_service = get_dag_factory_service()
        is_valid, error_msg, yaml_data = dag_service.validate_yaml_config(
            yaml_content)

        response_data = {
            'valid': is_valid,
            'error': error_msg,
        }

        if is_valid and yaml_data:
            # Extract metadata for preview
            response_data['preview'] = {
                'dags_count': len(yaml_data.get('dags', {})),
                'dag_ids': list(yaml_data.get('dags', {}).keys()),
                'has_default_config': 'default' in yaml_data
            }

        return Response(response_data)

    @action(detail=False, methods=['post'])
    def bulk_operations(self, request):
        """
        Perform bulk operations on multiple configurations.
        """
        serializer = BulkOperationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data
        configuration_ids = data['configuration_ids']
        operation = data['operation']
        options = data.get('options', {})

        configurations = DAGConfiguration.objects.filter(
            id__in=configuration_ids)

        results = []

        for config in configurations:
            try:
                if operation == 'delete':
                    config.delete()
                    results.append({'id': str(config.id), 'status': 'deleted'})

                elif operation == 'reprocess':
                    result = self._process_dag_configuration(
                        config, options.get('upload_to_s3', False))
                    results.append({
                        'id': str(config.id),
                        'status': 'processed' if result['success'] else 'failed',
                        'error': result.get('error')
                    })

                elif operation == 'upload_to_s3':
                    # Upload existing generated DAGs to S3
                    upload_results = self._upload_dags_to_s3(
                        config.generated_dags.all())
                    results.append({
                        'id': str(config.id),
                        'status': 'uploaded',
                        'uploads': upload_results
                    })

            except Exception as e:
                results.append({
                    'id': str(config.id),
                    'status': 'error',
                    'error': str(e)
                })

        return Response({
            'operation': operation,
            'total_processed': len(results),
            'results': results
        })

    def _process_dag_configuration(self, dag_config: DAGConfiguration, upload_to_s3: bool = False) -> Dict[str, Any]:
        """
        Internal method to process a DAG configuration.
        """
        result = {
            'success': False,
            'generated_dags': [],
            'error': None,
            's3_uploads': []
        }

        try:
            with transaction.atomic():
                # Update status
                dag_config.status = 'processing'
                dag_config.processing_started_at = timezone.now()
                dag_config.save()

                # Create history entry
                ConversionHistory.objects.create(
                    configuration=dag_config,
                    operation_type='dag_generation',
                    operation_status='started',
                    performed_by=self.request.user
                )

                # Use DAG factory service
                dag_service = get_dag_factory_service()
                conversion_result = dag_service.convert_yaml_to_dag(
                    dag_config.yaml_content)

                if not conversion_result['success']:
                    # Handle conversion failure
                    dag_config.status = 'failed'
                    dag_config.error_message = conversion_result['error']
                    dag_config.processing_completed_at = timezone.now()
                    dag_config.save()

                    ConversionHistory.objects.create(
                        configuration=dag_config,
                        operation_type='dag_generation',
                        operation_status='failed',
                        error_details={'error': conversion_result['error']},
                        performed_by=self.request.user
                    )

                    result['error'] = conversion_result['error']
                    return result

                # Clear existing generated DAGs
                dag_config.generated_dags.all().delete()

                # Create GeneratedDAG instances
                generated_dags = []
                for dag_file in conversion_result['dag_files']:
                    dag_content = dag_service.get_dag_file_content(dag_file)
                    if dag_content:
                        dag_filename = dag_file.split('/')[-1]
                        dag_id = dag_filename.replace('.py', '')

                        # Get metadata
                        dag_metadata = conversion_result['metadata'].get(
                            dag_id, {})

                        generated_dag = GeneratedDAG.objects.create(
                            configuration=dag_config,
                            dag_id=dag_metadata.get('dag_id', dag_id),
                            dag_filename=dag_filename,
                            dag_content=dag_content,
                            dag_file_path=dag_file,
                            dag_description=dag_metadata.get(
                                'description', ''),
                            schedule_interval=dag_metadata.get(
                                'schedule_interval', ''),
                            start_date=dag_metadata.get('start_date', ''),
                            task_count=dag_metadata.get('task_count', 0),
                            task_list=dag_metadata.get('tasks', []),
                            file_size=len(dag_content.encode()),
                            file_hash=hashlib.sha256(
                                dag_content.encode()).hexdigest()
                        )
                        generated_dags.append(generated_dag)

                # Update configuration status
                dag_config.status = 'completed'
                dag_config.processing_completed_at = timezone.now()
                dag_config.save()

                # Create success history entry
                ConversionHistory.objects.create(
                    configuration=dag_config,
                    operation_type='dag_generation',
                    operation_status='completed',
                    operation_details={
                        'generated_dags_count': len(generated_dags),
                        'dag_files': conversion_result['dag_files']
                    },
                    performed_by=self.request.user
                )

                result['success'] = True
                result['generated_dags'] = [
                    GeneratedDAGSerializer(dag).data for dag in generated_dags
                ]

                # Upload to S3 if requested
                if upload_to_s3:
                    s3_results = self._upload_dags_to_s3(generated_dags)
                    result['s3_uploads'] = s3_results

        except Exception as e:
            logger.error(
                f"Error processing DAG configuration {dag_config.id}: {str(e)}")

            # Update failure status
            dag_config.status = 'failed'
            dag_config.error_message = str(e)
            dag_config.processing_completed_at = timezone.now()
            dag_config.save()

            result['error'] = str(e)

        return result

    def _upload_dags_to_s3(self, generated_dags):
        """
        Internal method to upload generated DAGs to S3.
        """
        s3_service = get_s3_service()
        upload_results = []

        for generated_dag in generated_dags:
            try:
                # Check if already uploaded
                if hasattr(generated_dag, 's3_upload') and generated_dag.s3_upload:
                    upload_results.append({
                        'dag_id': generated_dag.dag_id,
                        'status': 'already_uploaded',
                        's3_url': generated_dag.s3_upload.s3_url
                    })
                    continue

                # Create temporary file for upload
                import tempfile
                with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as temp_file:
                    temp_file.write(generated_dag.dag_content)
                    temp_file_path = temp_file.name

                # Upload to S3
                upload_result = s3_service.upload_dag_file(
                    temp_file_path,
                    f"dags/{generated_dag.dag_filename}"
                )

                if upload_result['success']:
                    # Create S3Upload record
                    s3_upload = S3Upload.objects.create(
                        generated_dag=generated_dag,
                        s3_bucket=s3_service.bucket_name,
                        s3_key=upload_result['s3_key'],
                        s3_url=upload_result['s3_url'],
                        s3_region=s3_service.region_name,
                        upload_status='completed',
                        upload_started_at=timezone.now(),
                        upload_completed_at=timezone.now(),
                        upload_duration=upload_result.get('upload_time', 0),
                        uploaded_file_size=upload_result['file_size']
                    )

                    upload_results.append({
                        'dag_id': generated_dag.dag_id,
                        'status': 'uploaded',
                        's3_url': upload_result['s3_url'],
                        's3_upload_id': str(s3_upload.id)
                    })
                else:
                    upload_results.append({
                        'dag_id': generated_dag.dag_id,
                        'status': 'failed',
                        'error': upload_result['error']
                    })

                # Clean up temporary file
                import os
                os.unlink(temp_file_path)

            except Exception as e:
                upload_results.append({
                    'dag_id': generated_dag.dag_id,
                    'status': 'error',
                    'error': str(e)
                })

        return upload_results


class GeneratedDAGViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing generated DAGs.
    """

    queryset = GeneratedDAG.objects.all()
    serializer_class = GeneratedDAGSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_serializer_class(self):
        if self.action == 'list':
            return GeneratedDAGListSerializer
        return GeneratedDAGSerializer

    @action(detail=True, methods=['get'])
    def content(self, request, pk=None):
        """
        Get the DAG file content.
        """
        generated_dag = get_object_or_404(GeneratedDAG, pk=pk)

        return Response({
            'dag_id': generated_dag.dag_id,
            'filename': generated_dag.dag_filename,
            'content': generated_dag.dag_content,
            'file_size': generated_dag.file_size,
            'generated_at': generated_dag.generated_at
        })

    @action(detail=True, methods=['post'])
    def upload_to_s3(self, request, pk=None):
        """
        Upload a specific DAG to S3.
        """
        generated_dag = get_object_or_404(GeneratedDAG, pk=pk)

        # Check if already uploaded
        if hasattr(generated_dag, 's3_upload') and generated_dag.s3_upload:
            if not request.data.get('overwrite', False):
                return Response(
                    {'error': 'DAG already uploaded to S3. Use overwrite=true to re-upload.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Upload to S3
        s3_service = get_s3_service()

        # Create temporary file
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as temp_file:
            temp_file.write(generated_dag.dag_content)
            temp_file_path = temp_file.name

        try:
            upload_result = s3_service.upload_dag_file(
                temp_file_path,
                f"dags/{generated_dag.dag_filename}"
            )

            if upload_result['success']:
                # Create or update S3Upload record
                s3_upload, created = S3Upload.objects.get_or_create(
                    generated_dag=generated_dag,
                    defaults={
                        's3_bucket': s3_service.bucket_name,
                        's3_key': upload_result['s3_key'],
                        's3_url': upload_result['s3_url'],
                        's3_region': s3_service.region_name,
                        'upload_status': 'completed',
                        'upload_started_at': timezone.now(),
                        'upload_completed_at': timezone.now(),
                        'upload_duration': upload_result.get('upload_time', 0),
                        'uploaded_file_size': upload_result['file_size']
                    }
                )

                if not created:
                    # Update existing record
                    s3_upload.s3_url = upload_result['s3_url']
                    s3_upload.upload_status = 'completed'
                    s3_upload.upload_completed_at = timezone.now()
                    s3_upload.upload_duration = upload_result.get(
                        'upload_time', 0)
                    s3_upload.save()

                serializer = S3UploadSerializer(s3_upload)
                return Response(serializer.data)
            else:
                return Response(
                    {'error': upload_result['error']},
                    status=status.HTTP_400_BAD_REQUEST
                )

        finally:
            # Clean up temporary file
            import os
            os.unlink(temp_file_path)


class S3UploadViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing S3 uploads.
    """

    queryset = S3Upload.objects.all()
    serializer_class = S3UploadSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    @action(detail=False, methods=['get'])
    def status_check(self, request):
        """
        Check S3 service status and configuration.
        """
        s3_service = get_s3_service()

        credentials_check = s3_service.check_credentials()
        bucket_info = s3_service.get_bucket_info()

        return Response({
            'credentials_valid': credentials_check['credentials_valid'],
            'bucket_accessible': credentials_check['bucket_accessible'],
            'bucket_info': bucket_info,
            'configuration': {
                'bucket_name': s3_service.bucket_name,
                'region': s3_service.region_name
            }
        })


class ConversionHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing conversion history.
    """

    queryset = ConversionHistory.objects.all()
    serializer_class = ConversionHistorySerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        queryset = super().get_queryset()

        # Filter by configuration if provided
        configuration_id = self.request.query_params.get('configuration_id')
        if configuration_id:
            queryset = queryset.filter(configuration_id=configuration_id)

        # Filter by operation type if provided
        operation_type = self.request.query_params.get('operation_type')
        if operation_type:
            queryset = queryset.filter(operation_type=operation_type)

        # Filter by status if provided
        operation_status = self.request.query_params.get('operation_status')
        if operation_status:
            queryset = queryset.filter(operation_status=operation_status)

        return queryset


# Create your views here.
