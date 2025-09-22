"""
Django Models for DAG Factory Application

This module defines the database models for tracking DAG metadata,
conversion history, and S3 upload status.
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid


class DAGConfiguration(models.Model):
    """
    Model to store YAML configurations and their metadata.
    """

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(
        max_length=255, help_text="Human-readable name for this DAG configuration")
    description = models.TextField(
        blank=True, null=True, help_text="Description of the DAG configuration")

    # YAML Configuration
    yaml_content = models.TextField(help_text="YAML configuration content")
    yaml_filename = models.CharField(
        max_length=255, blank=True, null=True, help_text="Original YAML filename")
    yaml_hash = models.CharField(
        max_length=64, help_text="SHA256 hash of YAML content for change detection")

    # Processing Status
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='pending')
    processing_started_at = models.DateTimeField(blank=True, null=True)
    processing_completed_at = models.DateTimeField(blank=True, null=True)

    # Error Information
    error_message = models.TextField(
        blank=True, null=True, help_text="Error message if processing failed")
    validation_errors = models.JSONField(
        blank=True, null=True, help_text="Detailed validation errors")

    # Metadata
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'dag_configurations'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
            models.Index(fields=['yaml_hash']),
        ]

    def __str__(self):
        return f"{self.name} ({self.status})"

    def is_processing_complete(self):
        return self.status in ['completed', 'failed']

    def get_processing_duration(self):
        """Get processing duration in seconds if available."""
        if self.processing_started_at and self.processing_completed_at:
            return (self.processing_completed_at - self.processing_started_at).total_seconds()
        return None


class GeneratedDAG(models.Model):
    """
    Model to store information about generated DAG files.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    configuration = models.ForeignKey(
        DAGConfiguration, on_delete=models.CASCADE, related_name='generated_dags')

    # DAG Information
    dag_id = models.CharField(max_length=255, help_text="Airflow DAG ID")
    dag_filename = models.CharField(
        max_length=255, help_text="Generated Python DAG filename")
    dag_content = models.TextField(
        help_text="Generated Python DAG file content")
    dag_file_path = models.CharField(
        max_length=500, blank=True, null=True, help_text="Local path to generated DAG file")

    # DAG Metadata
    dag_description = models.TextField(
        blank=True, null=True, help_text="DAG description from YAML")
    schedule_interval = models.CharField(
        max_length=100, blank=True, null=True, help_text="DAG schedule interval")
    start_date = models.CharField(
        max_length=100, blank=True, null=True, help_text="DAG start date")
    task_count = models.IntegerField(
        default=0, help_text="Number of tasks in the DAG")
    task_list = models.JSONField(
        blank=True, null=True, help_text="List of task IDs in the DAG")

    # File Information
    file_size = models.IntegerField(
        default=0, help_text="Size of generated DAG file in bytes")
    file_hash = models.CharField(
        max_length=64, blank=True, null=True, help_text="SHA256 hash of generated file")

    # Timestamps
    generated_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'generated_dags'
        ordering = ['-generated_at']
        unique_together = [['configuration', 'dag_id']]
        indexes = [
            models.Index(fields=['dag_id']),
            models.Index(fields=['generated_at']),
            models.Index(fields=['configuration', 'dag_id']),
        ]

    def __str__(self):
        return f"{self.dag_id} (from {self.configuration.name})"


class S3Upload(models.Model):
    """
    Model to track S3 upload status and metadata.
    """

    UPLOAD_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('uploading', 'Uploading'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    generated_dag = models.OneToOneField(
        GeneratedDAG, on_delete=models.CASCADE, related_name='s3_upload')

    # S3 Information
    s3_bucket = models.CharField(max_length=255, help_text="S3 bucket name")
    s3_key = models.CharField(max_length=500, help_text="S3 object key")
    s3_url = models.URLField(help_text="Full S3 URL")
    s3_region = models.CharField(
        max_length=50, blank=True, null=True, help_text="S3 bucket region")

    # Upload Status
    upload_status = models.CharField(
        max_length=20, choices=UPLOAD_STATUS_CHOICES, default='pending')
    upload_started_at = models.DateTimeField(blank=True, null=True)
    upload_completed_at = models.DateTimeField(blank=True, null=True)
    upload_duration = models.FloatField(
        blank=True, null=True, help_text="Upload duration in seconds")

    # Upload Metadata
    uploaded_file_size = models.IntegerField(
        default=0, help_text="Size of uploaded file in bytes")
    content_type = models.CharField(max_length=100, default='text/x-python')
    upload_metadata = models.JSONField(
        blank=True, null=True, help_text="Additional S3 upload metadata")

    # Error Information
    upload_error = models.TextField(
        blank=True, null=True, help_text="Error message if upload failed")
    retry_count = models.IntegerField(
        default=0, help_text="Number of upload retry attempts")

    # Timestamps
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 's3_uploads'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['upload_status']),
            models.Index(fields=['created_at']),
            models.Index(fields=['s3_bucket', 's3_key']),
        ]

    def __str__(self):
        return f"S3 Upload: {self.generated_dag.dag_id} ({self.upload_status})"

    def is_upload_complete(self):
        return self.upload_status in ['completed', 'failed']

    def get_s3_console_url(self):
        """Generate AWS S3 console URL for this object."""
        if self.s3_region and self.s3_bucket and self.s3_key:
            return f"https://s3.console.aws.amazon.com/s3/object/{self.s3_bucket}?region={self.s3_region}&prefix={self.s3_key}"
        return None


class ConversionHistory(models.Model):
    """
    Model to track the history of DAG conversions and operations.
    """

    OPERATION_TYPES = [
        ('yaml_upload', 'YAML Upload'),
        ('validation', 'YAML Validation'),
        ('dag_generation', 'DAG Generation'),
        ('s3_upload', 'S3 Upload'),
        ('dag_deletion', 'DAG Deletion'),
        ('configuration_update', 'Configuration Update'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    configuration = models.ForeignKey(
        DAGConfiguration, on_delete=models.CASCADE, related_name='history')

    # Operation Information
    operation_type = models.CharField(max_length=30, choices=OPERATION_TYPES)
    operation_status = models.CharField(max_length=20, choices=[
        ('started', 'Started'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ])

    # Operation Details
    operation_details = models.JSONField(
        blank=True, null=True, help_text="Detailed operation information")
    error_details = models.JSONField(
        blank=True, null=True, help_text="Error details if operation failed")

    # User and Timestamps
    performed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, blank=True, null=True)
    performed_at = models.DateTimeField(default=timezone.now)
    duration_seconds = models.FloatField(
        blank=True, null=True, help_text="Operation duration in seconds")

    class Meta:
        db_table = 'conversion_history'
        ordering = ['-performed_at']
        indexes = [
            models.Index(fields=['configuration', 'performed_at']),
            models.Index(fields=['operation_type']),
            models.Index(fields=['operation_status']),
            models.Index(fields=['performed_at']),
        ]

    def __str__(self):
        return f"{self.operation_type} - {self.operation_status} ({self.performed_at.strftime('%Y-%m-%d %H:%M:%S')})"


# Create your models here.
