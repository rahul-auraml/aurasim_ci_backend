"""
URL Configuration for dag_microservice project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny


@api_view(['GET'])
@permission_classes([AllowAny])
def api_root(request):
    """
    API root endpoint providing information about available endpoints.
    """
    return Response({
        'message': 'DAG Factory Microservice API',
        'version': '1.0.0',
        'endpoints': {
            'configurations': '/api/v1/configurations/',
            'generated_dags': '/api/v1/generated-dags/',
            's3_uploads': '/api/v1/s3-uploads/',
            'history': '/api/v1/history/',
            'auth_token': '/api/auth/token/',
            'admin': '/admin/',
        },
        'documentation': {
            'api_docs': '/api/v1/',
            'swagger_ui': 'Coming soon',
        }
    })


urlpatterns = [
    path('admin/', admin.site.urls),

    # API authentication
    path('api/auth/token/', obtain_auth_token, name='api_token_auth'),

    # API root
    path('api/', api_root, name='api_root'),

    # DAG Factory app URLs
    path('api/v1/', include('dag_factory_app.urls')),

    # Django REST framework browsable API (for development)
    path('api-auth/', include('rest_framework.urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL,
                          document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL,
                          document_root=settings.STATIC_ROOT)
