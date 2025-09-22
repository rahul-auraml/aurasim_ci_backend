"""
Django REST Framework Serializers for DAG Factory Application

This module defines serializers for converting model instances to/from JSON
for API endpoints.
"""

from rest_framework import serializers
from django.contrib.auth.models import User
from .models import DAGConfiguration, GeneratedDAG, S3Upload, ConversionHistory


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model."""

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id']


class DAGConfigurationSerializer(serializers.ModelSerializer):
    """Serializer for DAGConfiguration model."""

    created_by = UserSerializer(read_only=True)
    generated_dags_count = serializers.SerializerMethodField()
    processing_duration = serializers.SerializerMethodField()

    class Meta:
        model = DAGConfiguration
        fields = [
            'id', 'name', 'description', 'yaml_content', 'yaml_filename',
            'yaml_hash', 'status', 'processing_started_at', 'processing_completed_at',
            'error_message', 'validation_errors', 'created_by', 'created_at',
            'updated_at', 'generated_dags_count', 'processing_duration'
        ]
        read_only_fields = [
            'id', 'yaml_hash', 'processing_started_at', 'processing_completed_at',
            'created_by', 'created_at', 'updated_at', 'generated_dags_count',
            'processing_duration'
        ]

    def get_generated_dags_count(self, obj):
        return obj.generated_dags.count()

    def get_processing_duration(self, obj):
        return obj.get_processing_duration()


class DAGConfigurationListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing DAG configurations."""

    created_by_username = serializers.CharField(
        source='created_by.username', read_only=True)
    generated_dags_count = serializers.SerializerMethodField()

    class Meta:
        model = DAGConfiguration
        fields = [
            'id', 'name', 'description', 'yaml_filename', 'status',
            'created_by_username', 'created_at', 'updated_at', 'generated_dags_count'
        ]
        read_only_fields = fields

    def get_generated_dags_count(self, obj):
        return obj.generated_dags.count()


class GeneratedDAGSerializer(serializers.ModelSerializer):
    """Serializer for GeneratedDAG model."""

    configuration_name = serializers.CharField(
        source='configuration.name', read_only=True)
    has_s3_upload = serializers.SerializerMethodField()
    s3_upload_status = serializers.SerializerMethodField()

    class Meta:
        model = GeneratedDAG
        fields = [
            'id', 'configuration', 'configuration_name', 'dag_id', 'dag_filename',
            'dag_content', 'dag_file_path', 'dag_description', 'schedule_interval',
            'start_date', 'task_count', 'task_list', 'file_size', 'file_hash',
            'generated_at', 'updated_at', 'has_s3_upload', 's3_upload_status'
        ]
        read_only_fields = [
            'id', 'configuration_name', 'generated_at', 'updated_at',
            'has_s3_upload', 's3_upload_status'
        ]

    def get_has_s3_upload(self, obj):
        return hasattr(obj, 's3_upload') and obj.s3_upload is not None

    def get_s3_upload_status(self, obj):
        if hasattr(obj, 's3_upload') and obj.s3_upload:
            return obj.s3_upload.upload_status
        return None


class GeneratedDAGListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing generated DAGs."""

    configuration_name = serializers.CharField(
        source='configuration.name', read_only=True)
    s3_upload_status = serializers.CharField(
        source='s3_upload.upload_status', read_only=True)
    s3_url = serializers.CharField(source='s3_upload.s3_url', read_only=True)

    class Meta:
        model = GeneratedDAG
        fields = [
            'id', 'configuration', 'configuration_name', 'dag_id', 'dag_filename',
            'dag_description', 'schedule_interval', 'task_count', 'file_size',
            'generated_at', 's3_upload_status', 's3_url'
        ]
        read_only_fields = fields


class S3UploadSerializer(serializers.ModelSerializer):
    """Serializer for S3Upload model."""

    dag_id = serializers.CharField(
        source='generated_dag.dag_id', read_only=True)
    dag_filename = serializers.CharField(
        source='generated_dag.dag_filename', read_only=True)
    configuration_name = serializers.CharField(
        source='generated_dag.configuration.name', read_only=True)
    upload_duration_formatted = serializers.SerializerMethodField()
    s3_console_url = serializers.SerializerMethodField()

    class Meta:
        model = S3Upload
        fields = [
            'id', 'generated_dag', 'dag_id', 'dag_filename', 'configuration_name',
            's3_bucket', 's3_key', 's3_url', 's3_region', 'upload_status',
            'upload_started_at', 'upload_completed_at', 'upload_duration',
            'upload_duration_formatted', 'uploaded_file_size', 'content_type',
            'upload_metadata', 'upload_error', 'retry_count', 'created_at',
            'updated_at', 's3_console_url'
        ]
        read_only_fields = [
            'id', 'dag_id', 'dag_filename', 'configuration_name',
            'upload_started_at', 'upload_completed_at', 'upload_duration',
            'upload_duration_formatted', 'uploaded_file_size', 'upload_error',
            'created_at', 'updated_at', 's3_console_url'
        ]

    def get_upload_duration_formatted(self, obj):
        if obj.upload_duration:
            return f"{obj.upload_duration:.2f}s"
        return None

    def get_s3_console_url(self, obj):
        return obj.get_s3_console_url()


class ConversionHistorySerializer(serializers.ModelSerializer):
    """Serializer for ConversionHistory model."""

    performed_by_username = serializers.CharField(
        source='performed_by.username', read_only=True)
    configuration_name = serializers.CharField(
        source='configuration.name', read_only=True)
    duration_formatted = serializers.SerializerMethodField()

    class Meta:
        model = ConversionHistory
        fields = [
            'id', 'configuration', 'configuration_name', 'operation_type',
            'operation_status', 'operation_details', 'error_details',
            'performed_by', 'performed_by_username', 'performed_at',
            'duration_seconds', 'duration_formatted'
        ]
        read_only_fields = [
            'id', 'configuration_name', 'performed_by_username',
            'performed_at', 'duration_formatted'
        ]

    def get_duration_formatted(self, obj):
        if obj.duration_seconds:
            return f"{obj.duration_seconds:.2f}s"
        return None


class YAMLUploadSerializer(serializers.Serializer):
    """Serializer for YAML file upload."""

    name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True)
    yaml_file = serializers.FileField(required=False)
    yaml_content = serializers.CharField(required=False, allow_blank=True)
    yaml_filename = serializers.CharField(
        max_length=255, required=False, allow_blank=True)
    auto_process = serializers.BooleanField(default=False)
    auto_upload_to_s3 = serializers.BooleanField(default=False)

    def validate(self, data):
        """Ensure either yaml_file or yaml_content is provided."""
        yaml_file = data.get('yaml_file')
        yaml_content = data.get('yaml_content')

        if not yaml_file and not yaml_content:
            raise serializers.ValidationError(
                "Either 'yaml_file' or 'yaml_content' must be provided."
            )

        if yaml_file and yaml_content:
            raise serializers.ValidationError(
                "Provide either 'yaml_file' or 'yaml_content', not both."
            )

        return data


class DAGProcessingSerializer(serializers.Serializer):
    """Serializer for DAG processing requests."""

    configuration_id = serializers.UUIDField()
    force_reprocess = serializers.BooleanField(default=False)
    upload_to_s3 = serializers.BooleanField(default=False)
    s3_folder_prefix = serializers.CharField(default='dags', allow_blank=True)


class S3UploadRequestSerializer(serializers.Serializer):
    """Serializer for S3 upload requests."""

    dag_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="List of GeneratedDAG IDs to upload to S3"
    )
    s3_folder_prefix = serializers.CharField(default='dags', allow_blank=True)
    overwrite_existing = serializers.BooleanField(default=False)


class DAGValidationSerializer(serializers.Serializer):
    """Serializer for YAML validation requests."""

    yaml_content = serializers.CharField(help_text="YAML content to validate")


class BulkOperationSerializer(serializers.Serializer):
    """Serializer for bulk operations."""

    configuration_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="List of DAGConfiguration IDs for bulk operation"
    )
    operation = serializers.ChoiceField(
        choices=[
            ('delete', 'Delete'),
            ('reprocess', 'Reprocess'),
            ('upload_to_s3', 'Upload to S3'),
        ]
    )
    options = serializers.JSONField(
        required=False,
        help_text="Additional options for the bulk operation"
    )
