"""
URL Configuration for DAG Factory Application

This module defines URL patterns for the DAG factory API endpoints.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    DAGConfigurationViewSet,
    GeneratedDAGViewSet,
    S3UploadViewSet,
    ConversionHistoryViewSet
)

# Create a router and register our viewsets with it
router = DefaultRouter()
router.register(r'configurations', DAGConfigurationViewSet,
                basename='dagconfiguration')
router.register(r'generated-dags', GeneratedDAGViewSet,
                basename='generateddag')
router.register(r's3-uploads', S3UploadViewSet, basename='s3upload')
router.register(r'history', ConversionHistoryViewSet,
                basename='conversionhistory')

# The API URLs are now determined automatically by the router
app_name = 'dag_factory_app'
urlpatterns = [
    path('', include(router.urls)),
]
