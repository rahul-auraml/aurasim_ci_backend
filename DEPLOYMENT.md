# Deployment Guide

This guide provides detailed instructions for deploying the DAG Factory Microservice in various environments.

## Quick Start Deployment

### Using Docker

1. **Build the Docker image:**

```bash
docker build -t dag-factory-microservice .
```

2. **Run with Docker Compose:**

```bash
docker-compose up -d
```

### Manual Deployment

1. **Install dependencies:**

```bash
pip install -r requirements.txt
```

2. **Set up environment variables:**

```bash
export DEBUG=False
export SECRET_KEY="your-production-secret-key"
export DATABASE_URL="postgresql://user:pass@localhost:5432/db"
export AWS_ACCESS_KEY_ID="your-aws-key"
export AWS_SECRET_ACCESS_KEY="your-aws-secret"
export AWS_STORAGE_BUCKET_NAME="your-s3-bucket"
```

3. **Run migrations and collect static files:**

```bash
python manage.py migrate
python manage.py collectstatic --noinput
```

4. **Start the server:**

```bash
gunicorn dag_microservice.wsgi:application --bind 0.0.0.0:8000
```

## Production Deployment

### Environment Configuration

Create a production `.env` file:

```bash
DEBUG=False
SECRET_KEY=your-very-secure-secret-key-here
ALLOWED_HOSTS=your-domain.com,api.your-domain.com

# Database
DATABASE_URL=postgresql://username:password@db-host:5432/database_name

# AWS Configuration
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_STORAGE_BUCKET_NAME=your-production-dag-bucket
AWS_S3_REGION_NAME=us-east-1

# Security
SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True

# Email
EMAIL_HOST=smtp.mailgun.org
EMAIL_PORT=587
EMAIL_HOST_USER=your-smtp-user
EMAIL_HOST_PASSWORD=your-smtp-password
EMAIL_USE_TLS=True
```

### Using systemd (Ubuntu/CentOS)

1. **Create systemd service file:**

```bash
sudo nano /etc/systemd/system/dag-factory.service
```

```ini
[Unit]
Description=DAG Factory Microservice
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/opt/dag-factory-microservice
Environment=DJANGO_SETTINGS_MODULE=dag_microservice.settings
EnvironmentFile=/opt/dag-factory-microservice/.env
ExecStart=/opt/dag-factory-microservice/venv/bin/gunicorn \
    --workers 3 \
    --bind unix:/run/dag-factory.sock \
    dag_microservice.wsgi:application
Restart=always

[Install]
WantedBy=multi-user.target
```

2. **Enable and start the service:**

```bash
sudo systemctl enable dag-factory
sudo systemctl start dag-factory
sudo systemctl status dag-factory
```

### Nginx Configuration

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /path/to/ssl/cert.pem;
    ssl_certificate_key /path/to/ssl/private.key;

    location / {
        proxy_pass http://unix:/run/dag-factory.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        alias /opt/dag-factory-microservice/staticfiles/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    location /media/ {
        alias /opt/dag-factory-microservice/media/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

## Container Deployment

### Dockerfile

```dockerfile
FROM python:3.9-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        postgresql-client \
        build-essential \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project
COPY . .

# Collect static files
RUN python manage.py collectstatic --noinput

# Create non-root user
RUN adduser --disabled-password --gecos '' appuser
RUN chown -R appuser:appuser /app
USER appuser

# Expose port
EXPOSE 8000

# Run gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "dag_microservice.wsgi:application"]
```

### Docker Compose

```yaml
version: '3.8'

services:
  web:
    build: .
    ports:
      - '8000:8000'
    environment:
      - DEBUG=False
      - DATABASE_URL=postgresql://postgres:password@db:5432/dag_microservice
    depends_on:
      - db
      - redis
    volumes:
      - ./logs:/app/logs
      - ./media:/app/media

  db:
    image: postgres:13
    environment:
      - POSTGRES_DB=dag_microservice
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=password
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:6-alpine
    ports:
      - '6379:6379'

  celery:
    build: .
    command: celery -A dag_microservice worker -l info
    environment:
      - DEBUG=False
      - DATABASE_URL=postgresql://postgres:password@db:5432/dag_microservice
    depends_on:
      - db
      - redis
    volumes:
      - ./logs:/app/logs

volumes:
  postgres_data:
```

## Kubernetes Deployment

### Namespace

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: dag-factory
```

### ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: dag-factory-config
  namespace: dag-factory
data:
  DEBUG: 'False'
  ALLOWED_HOSTS: 'dag-factory-api.example.com'
  AWS_S3_REGION_NAME: 'us-east-1'
  CELERY_BROKER_URL: 'redis://redis:6379/0'
```

### Secret

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: dag-factory-secrets
  namespace: dag-factory
type: Opaque
stringData:
  SECRET_KEY: 'your-secret-key'
  DATABASE_URL: 'postgresql://user:pass@postgres:5432/dag_microservice'
  AWS_ACCESS_KEY_ID: 'AKIA...'
  AWS_SECRET_ACCESS_KEY: '...'
  AWS_STORAGE_BUCKET_NAME: 'your-dag-bucket'
```

### Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: dag-factory-web
  namespace: dag-factory
spec:
  replicas: 3
  selector:
    matchLabels:
      app: dag-factory-web
  template:
    metadata:
      labels:
        app: dag-factory-web
    spec:
      containers:
        - name: web
          image: your-registry/dag-factory:latest
          ports:
            - containerPort: 8000
          envFrom:
            - configMapRef:
                name: dag-factory-config
            - secretRef:
                name: dag-factory-secrets
          livenessProbe:
            httpGet:
              path: /api/
              port: 8000
            initialDelaySeconds: 30
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /api/
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 5
```

### Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: dag-factory-service
  namespace: dag-factory
spec:
  selector:
    app: dag-factory-web
  ports:
    - protocol: TCP
      port: 80
      targetPort: 8000
  type: LoadBalancer
```

### Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: dag-factory-ingress
  namespace: dag-factory
  annotations:
    kubernetes.io/ingress.class: 'nginx'
    cert-manager.io/cluster-issuer: 'letsencrypt-prod'
spec:
  tls:
    - hosts:
        - dag-factory-api.example.com
      secretName: dag-factory-tls
  rules:
    - host: dag-factory-api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: dag-factory-service
                port:
                  number: 80
```

## AWS ECS Deployment

### Task Definition

```json
{
  "family": "dag-factory",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "executionRoleArn": "arn:aws:iam::account:role/ecsTaskExecutionRole",
  "taskRoleArn": "arn:aws:iam::account:role/ecsTaskRole",
  "containerDefinitions": [
    {
      "name": "dag-factory-web",
      "image": "your-account.dkr.ecr.region.amazonaws.com/dag-factory:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "DEBUG",
          "value": "False"
        }
      ],
      "secrets": [
        {
          "name": "DATABASE_URL",
          "valueFrom": "arn:aws:secretsmanager:region:account:secret:dag-factory/database-url"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/dag-factory",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
```

## Database Setup

### PostgreSQL

```sql
-- Create database
CREATE DATABASE dag_microservice;

-- Create user
CREATE USER dag_user WITH PASSWORD 'secure_password';

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE dag_microservice TO dag_user;
```

### Database Migration

```bash
# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Load initial data (optional)
python manage.py loaddata initial_data.json
```

## Load Balancing

### Application Load Balancer (AWS)

1. Create target group pointing to your ECS service
2. Configure health check on `/api/`
3. Set up SSL certificate
4. Configure routing rules

### HAProxy Configuration

```
global
    daemon

defaults
    mode http
    timeout connect 5000ms
    timeout client 50000ms
    timeout server 50000ms

frontend dag_factory_frontend
    bind *:80
    bind *:443 ssl crt /path/to/certificate.pem
    redirect scheme https if !{ ssl_fc }
    default_backend dag_factory_backend

backend dag_factory_backend
    balance roundrobin
    option httpchk GET /api/
    server web1 10.0.1.10:8000 check
    server web2 10.0.1.11:8000 check
    server web3 10.0.1.12:8000 check
```

## Monitoring and Logging

### Prometheus Metrics

Add to `settings.py`:

```python
INSTALLED_APPS = [
    # ... other apps
    'django_prometheus',
]

MIDDLEWARE = [
    'django_prometheus.middleware.PrometheusBeforeMiddleware',
    # ... other middleware
    'django_prometheus.middleware.PrometheusAfterMiddleware',
]
```

### Log Aggregation

#### ELK Stack Configuration

```yaml
# docker-compose.yml for ELK
version: '3.8'

services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:7.14.0
    environment:
      - discovery.type=single-node
    ports:
      - '9200:9200'

  kibana:
    image: docker.elastic.co/kibana/kibana:7.14.0
    ports:
      - '5601:5601'
    depends_on:
      - elasticsearch

  logstash:
    image: docker.elastic.co/logstash/logstash:7.14.0
    volumes:
      - ./logstash.conf:/usr/share/logstash/pipeline/logstash.conf
    depends_on:
      - elasticsearch
```

## Security Considerations

### Production Security Checklist

- [ ] Use HTTPS everywhere
- [ ] Set secure headers (HSTS, CSP, etc.)
- [ ] Use strong SECRET_KEY
- [ ] Enable CSRF protection
- [ ] Set up proper CORS configuration
- [ ] Use environment variables for secrets
- [ ] Enable database connection SSL
- [ ] Set up AWS IAM roles with minimal permissions
- [ ] Regular security updates
- [ ] Set up intrusion detection
- [ ] Configure rate limiting
- [ ] Set up proper logging and monitoring

### Firewall Rules

```bash
# Allow HTTP and HTTPS
sudo ufw allow 80
sudo ufw allow 443

# Allow SSH (be specific about IP ranges)
sudo ufw allow from YOUR_IP_RANGE to any port 22

# Deny all other traffic
sudo ufw default deny incoming
sudo ufw enable
```

## Backup and Recovery

### Database Backup

```bash
# Backup
pg_dump -h localhost -U dag_user -d dag_microservice > backup_$(date +%Y%m%d).sql

# Restore
psql -h localhost -U dag_user -d dag_microservice < backup_20240101.sql
```

### S3 Bucket Backup

```bash
# Cross-region replication
aws s3api put-bucket-replication \
    --bucket your-dag-bucket \
    --replication-configuration file://replication.json
```

## Performance Optimization

### Database Optimization

1. **Add database indexes for frequently queried fields**
2. **Use database connection pooling**
3. **Configure query optimization**

### Caching

Add Redis caching:

```python
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        }
    }
}
```

### CDN Setup

Use CloudFront for static assets:

```python
# settings.py
AWS_S3_CUSTOM_DOMAIN = 'd1234567890.cloudfront.net'
STATIC_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/static/'
```

## Troubleshooting

### Common Deployment Issues

1. **Database connection errors**

   - Check DATABASE_URL format
   - Verify network connectivity
   - Check credentials

2. **S3 permission errors**

   - Verify IAM permissions
   - Check bucket policy
   - Validate AWS credentials

3. **Static files not loading**
   - Run `collectstatic`
   - Check STATIC_ROOT configuration
   - Verify nginx/web server config

### Health Checks

Create a health check endpoint:

```python
# views.py
from django.http import JsonResponse
from django.db import connection

def health_check(request):
    try:
        # Check database
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")

        return JsonResponse({
            'status': 'healthy',
            'database': 'ok'
        })
    except Exception as e:
        return JsonResponse({
            'status': 'unhealthy',
            'error': str(e)
        }, status=500)
```

This deployment guide covers various scenarios and environments. Choose the approach that best fits your infrastructure and requirements.
