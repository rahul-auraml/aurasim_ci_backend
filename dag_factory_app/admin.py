"""
Django Admin Configuration for DAG Factory Application

This module defines admin interfaces for managing DAG configurations,
generated DAGs, S3 uploads, and conversion history.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
from .models import DAGConfiguration, GeneratedDAG, S3Upload, ConversionHistory


@admin.register(DAGConfiguration)
class DAGConfigurationAdmin(admin.ModelAdmin):
    """Admin interface for DAG configurations."""

    list_display = [
        'name', 'status', 'generated_dags_count', 'created_by',
        'created_at', 'processing_duration_display'
    ]
    list_filter = ['status', 'created_at', 'updated_at']
    search_fields = ['name', 'description', 'yaml_filename']
    readonly_fields = [
        'id', 'yaml_hash', 'processing_started_at', 'processing_completed_at',
        'created_at', 'updated_at', 'processing_duration_display'
    ]

    fieldsets = (
        (None, {
            'fields': ('name', 'description', 'status')
        }),
        ('YAML Configuration', {
            'fields': ('yaml_filename', 'yaml_content', 'yaml_hash'),
            'classes': ('collapse',)
        }),
        ('Processing Information', {
            'fields': (
                'processing_started_at', 'processing_completed_at',
                'processing_duration_display', 'error_message', 'validation_errors'
            ),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('id', 'created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def generated_dags_count(self, obj):
        """Display count of generated DAGs."""
        count = obj.generated_dags.count()
        if count > 0:
            url = reverse('admin:dag_factory_app_generateddag_changelist')
            return format_html('<a href="{}?configuration__id__exact={}">{} DAGs</a>', url, obj.id, count)
        return '0 DAGs'
    generated_dags_count.short_description = 'Generated DAGs'

    def processing_duration_display(self, obj):
        """Display processing duration in a readable format."""
        duration = obj.get_processing_duration()
        if duration is not None:
            if duration < 60:
                return f"{duration:.2f} seconds"
            elif duration < 3600:
                return f"{duration/60:.2f} minutes"
            else:
                return f"{duration/3600:.2f} hours"
        return "N/A"
    processing_duration_display.short_description = 'Processing Duration'


@admin.register(GeneratedDAG)
class GeneratedDAGAdmin(admin.ModelAdmin):
    """Admin interface for generated DAGs."""

    list_display = [
        'dag_id', 'configuration_name', 'task_count',
        'file_size_display', 's3_upload_status', 'generated_at'
    ]
    list_filter = ['generated_at', 'schedule_interval']
    search_fields = ['dag_id', 'dag_filename',
                     'dag_description', 'configuration__name']
    readonly_fields = [
        'id', 'file_hash', 'generated_at', 'updated_at',
        'file_size_display', 'configuration_link'
    ]

    fieldsets = (
        (None, {
            'fields': ('configuration_link', 'dag_id', 'dag_filename', 'dag_description')
        }),
        ('DAG Details', {
            'fields': ('schedule_interval', 'start_date', 'task_count', 'task_list'),
        }),
        ('File Information', {
            'fields': ('dag_file_path', 'file_size_display', 'file_hash'),
        }),
        ('Content', {
            'fields': ('dag_content',),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('id', 'generated_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def configuration_name(self, obj):
        """Display configuration name with link."""
        if obj.configuration:
            url = reverse('admin:dag_factory_app_dagconfiguration_change', args=[
                          obj.configuration.id])
            return format_html('<a href="{}">{}</a>', url, obj.configuration.name)
        return "N/A"
    configuration_name.short_description = 'Configuration'

    def configuration_link(self, obj):
        """Display configuration link in form."""
        if obj.configuration:
            url = reverse('admin:dag_factory_app_dagconfiguration_change', args=[
                          obj.configuration.id])
            return format_html('<a href="{}">{}</a>', url, obj.configuration.name)
        return "N/A"
    configuration_link.short_description = 'Configuration'

    def file_size_display(self, obj):
        """Display file size in a readable format."""
        size = obj.file_size
        if size < 1024:
            return f"{size} bytes"
        elif size < 1024 * 1024:
            return f"{size/1024:.2f} KB"
        else:
            return f"{size/(1024*1024):.2f} MB"
    file_size_display.short_description = 'File Size'

    def s3_upload_status(self, obj):
        """Display S3 upload status."""
        if hasattr(obj, 's3_upload') and obj.s3_upload:
            status = obj.s3_upload.upload_status
            if status == 'completed':
                return format_html('<span style="color: green;">✓ Uploaded</span>')
            elif status == 'failed':
                return format_html('<span style="color: red;">✗ Failed</span>')
            elif status == 'uploading':
                return format_html('<span style="color: orange;">⟳ Uploading</span>')
            else:
                return format_html('<span style="color: gray;">○ Pending</span>')
        return format_html('<span style="color: gray;">○ Not uploaded</span>')
    s3_upload_status.short_description = 'S3 Status'


@admin.register(S3Upload)
class S3UploadAdmin(admin.ModelAdmin):
    """Admin interface for S3 uploads."""

    list_display = [
        'dag_id_display', 'upload_status', 's3_bucket',
        'uploaded_file_size_display', 'upload_duration_display', 'created_at'
    ]
    list_filter = ['upload_status', 'created_at', 's3_bucket', 's3_region']
    search_fields = ['generated_dag__dag_id', 's3_key', 's3_url']
    readonly_fields = [
        'id', 'upload_started_at', 'upload_completed_at',
        'upload_duration_display', 'uploaded_file_size_display',
        'created_at', 'updated_at', 's3_console_url_display'
    ]

    fieldsets = (
        (None, {
            'fields': ('generated_dag', 'upload_status')
        }),
        ('S3 Information', {
            'fields': ('s3_bucket', 's3_key', 's3_url', 's3_region', 's3_console_url_display'),
        }),
        ('Upload Details', {
            'fields': (
                'upload_started_at', 'upload_completed_at', 'upload_duration_display',
                'uploaded_file_size_display', 'content_type', 'upload_metadata'
            ),
        }),
        ('Error Information', {
            'fields': ('upload_error', 'retry_count'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def dag_id_display(self, obj):
        """Display DAG ID with link."""
        if obj.generated_dag:
            url = reverse('admin:dag_factory_app_generateddag_change', args=[
                          obj.generated_dag.id])
            return format_html('<a href="{}">{}</a>', url, obj.generated_dag.dag_id)
        return "N/A"
    dag_id_display.short_description = 'DAG ID'

    def uploaded_file_size_display(self, obj):
        """Display uploaded file size in a readable format."""
        size = obj.uploaded_file_size
        if size < 1024:
            return f"{size} bytes"
        elif size < 1024 * 1024:
            return f"{size/1024:.2f} KB"
        else:
            return f"{size/(1024*1024):.2f} MB"
    uploaded_file_size_display.short_description = 'File Size'

    def upload_duration_display(self, obj):
        """Display upload duration in a readable format."""
        if obj.upload_duration:
            if obj.upload_duration < 1:
                return f"{obj.upload_duration*1000:.0f} ms"
            elif obj.upload_duration < 60:
                return f"{obj.upload_duration:.2f} seconds"
            else:
                return f"{obj.upload_duration/60:.2f} minutes"
        return "N/A"
    upload_duration_display.short_description = 'Upload Duration'

    def s3_console_url_display(self, obj):
        """Display S3 console URL as a link."""
        console_url = obj.get_s3_console_url()
        if console_url:
            return format_html('<a href="{}" target="_blank">View in AWS Console</a>', console_url)
        return "N/A"
    s3_console_url_display.short_description = 'AWS Console'


@admin.register(ConversionHistory)
class ConversionHistoryAdmin(admin.ModelAdmin):
    """Admin interface for conversion history."""

    list_display = [
        'configuration_name', 'operation_type', 'operation_status',
        'performed_by', 'performed_at', 'duration_display'
    ]
    list_filter = ['operation_type', 'operation_status', 'performed_at']
    search_fields = ['configuration__name', 'operation_type']
    readonly_fields = [
        'id', 'performed_at', 'duration_display', 'configuration_link'
    ]

    fieldsets = (
        (None, {
            'fields': ('configuration_link', 'operation_type', 'operation_status')
        }),
        ('Details', {
            'fields': ('operation_details', 'error_details'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('id', 'performed_by', 'performed_at', 'duration_display'),
            'classes': ('collapse',)
        }),
    )

    def configuration_name(self, obj):
        """Display configuration name with link."""
        if obj.configuration:
            url = reverse('admin:dag_factory_app_dagconfiguration_change', args=[
                          obj.configuration.id])
            return format_html('<a href="{}">{}</a>', url, obj.configuration.name)
        return "N/A"
    configuration_name.short_description = 'Configuration'

    def configuration_link(self, obj):
        """Display configuration link in form."""
        if obj.configuration:
            url = reverse('admin:dag_factory_app_dagconfiguration_change', args=[
                          obj.configuration.id])
            return format_html('<a href="{}">{}</a>', url, obj.configuration.name)
        return "N/A"
    configuration_link.short_description = 'Configuration'

    def duration_display(self, obj):
        """Display operation duration in a readable format."""
        if obj.duration_seconds:
            if obj.duration_seconds < 1:
                return f"{obj.duration_seconds*1000:.0f} ms"
            elif obj.duration_seconds < 60:
                return f"{obj.duration_seconds:.2f} seconds"
            else:
                return f"{obj.duration_seconds/60:.2f} minutes"
        return "N/A"
    duration_display.short_description = 'Duration'


# Customize admin site headers
admin.site.site_header = "DAG Factory Microservice Admin"
admin.site.site_title = "DAG Factory Admin"
admin.site.index_title = "DAG Factory Administration"
