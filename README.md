# DAG Factory Microservice

A Django-based microservice for converting YAML configurations to Apache Airflow DAG files using dag-factory, with S3 integration for seamless deployment.

## Features

- **YAML to DAG Conversion**: Convert YAML configurations to Apache Airflow DAG Python files using dag-factory
- **REST API**: Comprehensive REST API for managing DAG configurations and generated files
- **S3 Integration**: Upload generated DAG files directly to Amazon S3 buckets
- **Validation**: YAML configuration validation before processing
- **History Tracking**: Complete audit trail of all operations
- **Django Admin**: Web interface for managing configurations and monitoring
- **Authentication**: Token-based authentication for API access

## Project Structure

```
aurasim_ci_backend/
├── dag_microservice/          # Django project settings
├── dag_factory_app/           # Main application
│   ├── models.py             # Database models
│   ├── views.py              # REST API views
│   ├── serializers.py        # DRF serializers
│   ├── services.py           # DAG factory service
│   ├── s3_service.py         # S3 integration service
│   ├── admin.py              # Django admin configuration
│   └── urls.py               # URL patterns
├── requirements.txt          # Python dependencies
├── .env                      # Environment variables
└── manage.py                 # Django management script
```

## Installation and Setup

### Prerequisites

- Python 3.8+
- PostgreSQL (optional, SQLite used by default)
- Redis (for Celery, optional)
- AWS Account with S3 bucket (for DAG file uploads)

### Quick Start

1. **Clone the repository**

   ```bash
   git clone <repository-url>
   cd aurasim_ci_backend
   ```

2. **Create virtual environment**

   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**

   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

5. **Run database migrations**

   ```bash
   python manage.py migrate
   ```

6. **Create superuser**

   ```bash
   python manage.py createsuperuser
   ```

7. **Start development server**
   ```bash
   python manage.py runserver
   ```

The API will be available at `http://localhost:8000`

## Environment Configuration

Create a `.env` file with the following variables:

```bash
# Django Settings
DEBUG=True
SECRET_KEY=your-secret-key-here
ALLOWED_HOSTS=localhost,127.0.0.1

# Database (PostgreSQL example)
DATABASE_URL=postgresql://user:password@localhost:5432/dag_microservice

# AWS S3 Configuration
AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key
AWS_STORAGE_BUCKET_NAME=your-dag-bucket
AWS_S3_REGION_NAME=us-east-1

# Airflow Configuration
AIRFLOW_DAG_FOLDER=/opt/airflow/dags
AIRFLOW_BASE_URL=http://localhost:8080

# Redis (for Celery)
REDIS_URL=redis://localhost:6379/0

# Email Configuration
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
EMAIL_USE_TLS=True
```

## API Endpoints

### Authentication

```bash
# Get authentication token
POST /api/auth/token/
Content-Type: application/json

{
    "username": "your-username",
    "password": "your-password"
}

# Use token in requests
Authorization: Token your-token-here
```

### DAG Configurations

```bash
# List all configurations
GET /api/v1/configurations/

# Create new configuration
POST /api/v1/configurations/
{
    "name": "My DAG Config",
    "description": "Description of the DAG",
    "yaml_content": "yaml content here"
}

# Upload YAML file
POST /api/v1/configurations/upload_yaml/
Content-Type: multipart/form-data
name: My DAG Config
yaml_file: file.yml
auto_process: true
auto_upload_to_s3: true

# Get specific configuration
GET /api/v1/configurations/{id}/

# Process configuration to generate DAGs
POST /api/v1/configurations/{id}/process/
{
    "force_reprocess": false,
    "upload_to_s3": true
}

# Validate YAML without creating configuration
POST /api/v1/configurations/validate_yaml/
{
    "yaml_content": "your yaml content"
}

# Get generated DAGs for a configuration
GET /api/v1/configurations/{id}/generated_dags/
```

### Generated DAGs

```bash
# List all generated DAGs
GET /api/v1/generated-dags/

# Get DAG details
GET /api/v1/generated-dags/{id}/

# Get DAG file content
GET /api/v1/generated-dags/{id}/content/

# Upload specific DAG to S3
POST /api/v1/generated-dags/{id}/upload_to_s3/
{
    "overwrite": false
}
```

### S3 Uploads

```bash
# List all S3 uploads
GET /api/v1/s3-uploads/

# Check S3 service status
GET /api/v1/s3-uploads/status_check/
```

### Conversion History

```bash
# List conversion history
GET /api/v1/history/

# Filter by configuration
GET /api/v1/history/?configuration_id={uuid}

# Filter by operation type
GET /api/v1/history/?operation_type=dag_generation
```

## YAML Configuration Format

Here's an example YAML configuration for dag-factory:

```yaml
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

  data_processing_dag:
    description: 'Data processing pipeline'
    schedule_interval: '0 2 * * *' # Daily at 2 AM
    tasks:
      extract_data:
        operator: airflow.operators.bash_operator.BashOperator
        bash_command: 'python /scripts/extract.py'

      transform_data:
        operator: airflow.operators.bash_operator.BashOperator
        bash_command: 'python /scripts/transform.py'
        dependencies: [extract_data]

      load_data:
        operator: airflow.operators.bash_operator.BashOperator
        bash_command: 'python /scripts/load.py'
        dependencies: [transform_data]
```

## S3 Setup Guide

### 1. Create S3 Bucket

```bash
# Using AWS CLI
aws s3 mb s3://your-dag-bucket --region us-east-1

# Or create through AWS Console
```

### 2. Set Bucket Policy (Optional)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowAirflowAccess",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::YOUR-ACCOUNT-ID:root"
      },
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:::your-dag-bucket",
        "arn:aws:s3:::your-dag-bucket/*"
      ]
    }
  ]
}
```

### 3. IAM Permissions

Ensure your AWS user/role has these permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::your-dag-bucket",
        "arn:aws:s3:::your-dag-bucket/*"
      ]
    }
  ]
}
```

### 4. Airflow Integration

Configure your Airflow to sync DAGs from S3:

```python
# airflow.cfg
[core]
dags_folder = /opt/airflow/dags

# Using S3 sync (in your Airflow deployment)
# Add to your Airflow startup script:
# aws s3 sync s3://your-dag-bucket/dags /opt/airflow/dags
```

## Usage Examples

### 1. Basic Workflow

```python
import requests

# 1. Get authentication token
auth_response = requests.post('http://localhost:8000/api/auth/token/', {
    'username': 'admin',
    'password': 'admin123'
})
token = auth_response.json()['token']
headers = {'Authorization': f'Token {token}'}

# 2. Upload and process YAML
with open('my_dag.yml', 'rb') as f:
    response = requests.post(
        'http://localhost:8000/api/v1/configurations/upload_yaml/',
        headers=headers,
        data={
            'name': 'My Data Pipeline',
            'description': 'Daily data processing pipeline',
            'auto_process': True,
            'auto_upload_to_s3': True
        },
        files={'yaml_file': f}
    )

config = response.json()
print(f"Configuration created: {config['id']}")

# 3. Check generated DAGs
dags_response = requests.get(
    f"http://localhost:8000/api/v1/configurations/{config['id']}/generated_dags/",
    headers=headers
)
dags = dags_response.json()
for dag in dags:
    print(f"Generated DAG: {dag['dag_id']}")
```

### 2. Validate YAML Before Upload

```python
import requests

yaml_content = """
default:
  owner: 'data-team'
  start_date: 2024-01-01

dags:
  test_dag:
    description: 'Test DAG'
    tasks:
      hello_world:
        operator: airflow.operators.bash_operator.BashOperator
        bash_command: 'echo "Hello World"'
"""

response = requests.post(
    'http://localhost:8000/api/v1/configurations/validate_yaml/',
    headers=headers,
    json={'yaml_content': yaml_content}
)

validation = response.json()
if validation['valid']:
    print("YAML is valid!")
    print(f"Will generate {validation['preview']['dags_count']} DAGs")
else:
    print(f"YAML validation failed: {validation['error']}")
```

## Deployment

### Production Settings

1. **Use PostgreSQL database**
2. **Set DEBUG=False**
3. **Use proper SECRET_KEY**
4. **Configure ALLOWED_HOSTS**
5. **Use HTTPS with SSL certificates**
6. **Set up proper logging**

### Docker Deployment

```dockerfile
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN python manage.py collectstatic --noinput
RUN python manage.py migrate

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "dag_microservice.wsgi:application"]
```

### Kubernetes Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: dag-factory-microservice
spec:
  replicas: 3
  selector:
    matchLabels:
      app: dag-factory
  template:
    metadata:
      labels:
        app: dag-factory
    spec:
      containers:
        - name: dag-factory
          image: your-registry/dag-factory:latest
          ports:
            - containerPort: 8000
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: dag-factory-secrets
                  key: database-url
            - name: AWS_ACCESS_KEY_ID
              valueFrom:
                secretKeyRef:
                  name: dag-factory-secrets
                  key: aws-access-key-id
```

## Monitoring and Logging

The application includes comprehensive logging:

- **Application logs**: `logs/dag_microservice.log`
- **Django logs**: Console and file output
- **API access logs**: Through Django REST framework
- **Database query logs**: Available in debug mode

## Troubleshooting

### Common Issues

1. **ImportError with dag-factory**

   ```bash
   # Make sure dag-factory is properly installed
   pip install dag-factory>=0.17.0
   ```

2. **S3 Access Denied**

   ```bash
   # Check AWS credentials and permissions
   aws s3 ls s3://your-bucket-name
   ```

3. **Database connection issues**

   ```bash
   # Check database URL and connection
   python manage.py dbshell
   ```

4. **YAML validation errors**
   - Check YAML syntax
   - Verify required fields (tasks, operator)
   - Ensure proper indentation

### Debug Mode

Enable detailed logging:

```bash
export DJANGO_LOG_LEVEL=DEBUG
python manage.py runserver --verbosity=2
```

## Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:

- Create an issue in the repository
- Check the troubleshooting section
- Review the API documentation at `/api/v1/`

## Changelog

### v1.0.0

- Initial release
- YAML to DAG conversion
- S3 integration
- REST API
- Django admin interface
- Authentication system
