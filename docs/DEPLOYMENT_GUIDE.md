# Deployment Guide

This guide provides comprehensive documentation for building and deploying the Tala Financial Assistant application.

## Table of Contents

- [Overview](#overview)
- [Build Architecture](#build-architecture)
- [Prerequisites](#prerequisites)
- [Build Process Overview](#build-process-overview)
- [Lambda Layer Build Process](#lambda-layer-build-process)
- [Lambda Functions Build Process](#lambda-functions-build-process)
- [App Runner Service Build Process](#app-runner-service-build-process)
- [Deployment Order](#deployment-order)
- [Complete Deployment Workflow](#complete-deployment-workflow)
- [Build Scripts Reference](#build-scripts-reference)
- [Troubleshooting](#troubleshooting)
- [CI/CD Integration](#cicd-integration)

---

## Overview

The Tala Financial Assistant consists of three types of deployable components:

1. **Lambda Layer** (`common`) - Shared Python libraries used by all Lambda functions
2. **Lambda Functions** (4 functions) - Serverless business logic
3. **App Runner Service** (`invoice-service`) - Containerized PDF generation service

Each component has specific build requirements and must be built in a specific order due to dependencies.

---

## Build Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Build Pipeline                          │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 1: Build Lambda Layer (common)                        │
│  ├─ Install dependencies (boto3, sqlalchemy, etc.)          │
│  ├─ Copy rvlib (custom shared library)                      │
│  └─ Output: build/layers/common/                            │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 2: Build Lambda Functions (4 functions)               │
│  ├─ action_group_handler/                                   │
│  ├─ twilio_webhook_handler/                                 │
│  ├─ invoice_proxy/                                           │
│  └─ url_shortener/                                           │
│                                                              │
│  For each function:                                          │
│  ├─ Copy Python source files                                │
│  ├─ Install function-specific dependencies (if any)         │
│  └─ Output: build/lambda/{function_name}/                   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 3: Terraform Apply (Lambda resources)                 │
│  ├─ Creates Lambda Layer version                            │
│  ├─ Creates/updates Lambda functions                        │
│  └─ Lambda functions use the common layer                   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  Step 4: Build & Deploy App Runner Service (parallel)       │
│  ├─ Build Docker image (invoice-service)                    │
│  ├─ Push to ECR                                              │
│  └─ Terraform Apply (App Runner uses latest image)          │
└─────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

### Required Tools

1. **Python 3.10+**
   ```bash
   python3 --version
   # Should output: Python 3.10.x or higher
   ```

2. **pip** (Python package manager)
   ```bash
   pip --version
   ```

3. **Docker** (for App Runner)
   ```bash
   docker --version
   docker info  # Verify Docker is running
   ```

4. **AWS CLI** (authenticated and configured)
   ```bash
   aws --version
   aws sts get-caller-identity  # Verify credentials
   ```

5. **Terraform** (>= 1.5.0)
   ```bash
   terraform version
   ```

6. **Bash** (for build scripts)
   ```bash
   bash --version
   ```

### AWS Permissions

Your IAM user/role needs permissions for:
- Lambda (create/update functions and layers)
- ECR (push Docker images)
- App Runner (deploy services)
- STS (get caller identity)

---

## Build Process Overview

### Build Scripts

The project has two main build scripts:

1. **`build.sh`** - Builds Lambda layer and functions
2. **`deploy_apprunner.sh`** - Builds and deploys the invoice service

### Build Output Structure

After running `build.sh`, the following structure is created:

```
build/
├── layers/
│   └── common/
│       └── python/
│           ├── boto3/
│           ├── sqlalchemy/
│           ├── psycopg2/
│           ├── PIL/
│           ├── requests/
│           └── rvlib/           ← Custom shared library
│               ├── __init__.py
│               ├── database/
│               ├── models/
│               └── services/
│
└── lambda/
    ├── action_group_handler/
    │   └── app.py
    ├── twilio_webhook_handler/
    │   └── app.py
    ├── invoice_proxy/
    │   ├── app.py
    │   ├── boto3/            ← Function-specific dependencies
    │   └── requests/
    └── url_shortener/
        └── app.py
```

---

## Lambda Layer Build Process

### Purpose of the Lambda Layer

The **common layer** provides shared functionality to all Lambda functions:

**Dependencies**:
- `boto3` - AWS SDK for Python
- `sqlalchemy` - Database ORM
- `psycopg2-binary` - PostgreSQL adapter
- `Pillow` (10.0.0) - Image processing (for logo uploads)
- `requests` (2.31.0) - HTTP library

**Custom Library** (`rvlib`):
- Database connection utilities
- SQLAlchemy models
- Business logic services (logo handler, URL shortener)

### Build Process Details

**Location**: `build_common_layer()` function in `build.sh` (lines 43-77)

**Steps**:

1. **Clean and create directory structure**:
   ```bash
   rm -rf build/layers/common
   mkdir -p build/layers/common/python
   ```

2. **Install dependencies with Lambda-compatible flags**:
   ```bash
   pip install \
       --platform manylinux2014_x86_64 \
       --implementation cp \
       --python-version 3.10 \
       --only-binary=:all: \
       -r layers/common/requirements.txt \
       -t build/layers/common/python
   ```

   **Why these flags?**
   - `--platform manylinux2014_x86_64`: Ensures compatibility with Lambda's Linux environment
   - `--implementation cp`: Uses CPython implementation
   - `--python-version 3.10`: Matches Lambda runtime
   - `--only-binary=:all:`: Uses pre-compiled binaries (faster, more reliable)
   - `-t build/layers/common/python`: Target directory (Lambda expects `python/` subdirectory)

3. **Copy custom library**:
   ```bash
   cp -r layers/common/python/rvlib build/layers/common/python/
   ```

**Output**: `build/layers/common/` ready for Terraform to zip and deploy

### Layer Size Considerations

- **Uncompressed size limit**: 250 MB
- **Current layer size**: ~30-40 MB (well within limits)
- Heavy dependencies: `psycopg2-binary` (~10 MB), `Pillow` (~8 MB)

### Testing the Layer Locally

```bash
# After building, test imports
cd build/layers/common
python3 -c "
import sys
sys.path.insert(0, 'python')
from rvlib.database import get_db_connection
from rvlib.models import User, Business
print('✅ Layer imports successful')
"
```

---

## Lambda Functions Build Process

### Four Lambda Functions

1. **`action_group_handler`** - Main business logic for Bedrock agent
   - Handles user, business, and transaction operations
   - Depends on: Common layer only (no extra dependencies)
   - Entry point: `app.handler`

2. **`twilio_webhook_handler`** - WhatsApp message ingress
   - Receives Twilio webhooks
   - Invokes Bedrock agent
   - Depends on: Common layer only
   - Entry point: `app.handler`

3. **`invoice_proxy`** - Invoice generation coordinator
   - Calls invoice service via HTTP
   - Manages S3 uploads and URL shortening
   - Depends on: Common layer + `boto3` + `requests`
   - Entry point: `app.handler`

4. **`url_shortener`** - URL shortening service
   - Generates short codes for long URLs
   - Redirects to S3 presigned URLs
   - Depends on: Common layer only
   - Entry point: `app.handler`

### Build Process Details

**Location**: `build_lambda_package()` function in `build.sh` (lines 14-40)

**Steps for each function**:

1. **Clean and create build directory**:
   ```bash
   rm -rf build/lambda/{function_name}
   mkdir -p build/lambda/{function_name}
   ```

2. **Copy Python source files**:
   ```bash
   cp -r src/{function_name}/*.py build/lambda/{function_name}/
   ```

3. **Install function-specific dependencies** (if `requirements.txt` exists):
   ```bash
   pip install -r src/{function_name}/requirements.txt -t build/lambda/{function_name}
   ```

   **Note**: Only `invoice_proxy` has function-specific dependencies (`boto3`, `requests`). The others rely entirely on the common layer.

**Output**: `build/lambda/{function_name}/` ready for Terraform to zip and deploy

### Why Some Functions Have No Dependencies

Most functions have **empty or missing `requirements.txt`** files because:
- They get everything they need from the **common layer**
- The layer provides `boto3`, `sqlalchemy`, `rvlib`, etc.
- This reduces deployment package size
- Faster deployments (no need to repackage common dependencies)

### Package Size Limits

- **Deployment package limit** (zipped): 50 MB
- **Deployment package limit** (unzipped): 250 MB
- **With layers** (unzipped): 250 MB total

Current sizes (approximate):
- `action_group_handler`: ~10 KB (just Python code)
- `twilio_webhook_handler`: ~8 KB
- `invoice_proxy`: ~6 KB
- `url_shortener`: ~6 KB

---

## App Runner Service Build Process

### Invoice Service Architecture

**Technology Stack**:
- **Framework**: FastAPI (Python web framework)
- **PDF Generation**: WeasyPrint (HTML to PDF)
- **Templating**: Jinja2 (HTML templates)
- **Web Server**: Uvicorn (ASGI server)

**Dockerfile Analysis** (`src/invoice_service/Dockerfile`):

```dockerfile
FROM python:3.11-slim

# Install system dependencies for WeasyPrint
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-cffi \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-xlib-2.0-0 \
    libffi-dev \
    shared-mime-info \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py .
COPY templates/ ./templates/

# Expose port
EXPOSE 8080

# Run the application
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
```

**Why Not Lambda?**

WeasyPrint requires:
- System libraries (Cairo, Pango, GDK-Pixbuf) - ~100 MB
- Font files - ~20 MB
- Total size: ~150+ MB

This exceeds Lambda's practical limits, especially when including Python dependencies. App Runner is more suitable for:
- Larger Docker images
- Long-running processes
- HTTP-based microservices

### Build and Deploy Script Analysis

**Location**: `deploy_apprunner.sh`

**Steps**:

1. **Fetch AWS configuration**:
   ```bash
   ACCOUNT_ID=$(aws sts get-caller-identity --query "Account" --output text)
   ECR_REPOSITORY_URL=$(aws ecr describe-repositories \
     --repository-names "dev-tala-invoice" \
     --query "repositories[0].repositoryUri" \
     --output text \
     --region eu-west-1)
   ```

2. **Build Docker image**:
   ```bash
   cd src/invoice_service
   docker build -t invoice-service .
   cd ../..
   ```

   **Build time**: ~2-5 minutes (depending on network speed for apt-get)

3. **Authenticate with ECR**:
   ```bash
   aws ecr get-login-password --region eu-west-1 | \
     docker login --username AWS --password-stdin \
     {ACCOUNT_ID}.dkr.ecr.eu-west-1.amazonaws.com
   ```

4. **Tag and push image**:
   ```bash
   docker tag invoice-service:latest {ECR_REPOSITORY_URL}:latest
   docker push {ECR_REPOSITORY_URL}:latest
   ```

   **Upload time**: ~1-3 minutes (image size: ~500 MB)

5. **Deploy with Terraform**:
   ```bash
   terraform apply
   ```

   App Runner automatically pulls the latest image and deploys it.

### Image Optimization Tips

**Current image size**: ~500 MB

**Potential optimizations**:
1. Use `python:3.11-alpine` instead of `python:3.11-slim` (saves ~100 MB)
   - Requires installing build tools for WeasyPrint
2. Multi-stage build to reduce final image size
3. Cache pip dependencies in a separate layer

---

## Deployment Order

### Critical Dependencies

The deployment must follow this order:

```
1. Common Layer (must exist first)
   ↓
2. Lambda Functions (depend on layer)
   ↓
3. Terraform Apply (creates Lambda resources)
   ↓
4. App Runner Service (can be parallel with step 3)
```

### Why This Order?

1. **Common layer first**: Lambda functions reference the layer ARN in Terraform. If the layer doesn't exist, Terraform will create it first, but the Lambda functions need the built artifacts.

2. **Lambda functions after layer**: Functions depend on the layer for imports. If you deploy a function before the layer is available, runtime imports will fail.

3. **Terraform apply**: Reads the build artifacts and creates/updates AWS resources.

4. **App Runner can be parallel**: The invoice service is independent of Lambda functions. You can build and deploy it while Terraform is applying Lambda changes.

### Dependency Graph

```
┌─────────────┐
│ Common Layer│
│   (built)   │
└──────┬──────┘
       │
       ├─────────────┬─────────────┬─────────────┐
       ▼             ▼             ▼             ▼
┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│ Action   │  │ Twilio   │  │ Invoice  │  │   URL    │
│  Group   │  │ Webhook  │  │  Proxy   │  │Shortener │
│ Handler  │  │ Handler  │  │          │  │          │
└─────┬────┘  └─────┬────┘  └─────┬────┘  └─────┬────┘
      │             │             │             │
      └─────────────┴──────┬──────┴─────────────┘
                           ▼
                    ┌──────────────┐
                    │  Terraform   │
                    │    Apply     │
                    └──────────────┘
```

---

## Complete Deployment Workflow

### First-Time Deployment (Full Setup)

**Prerequisites completed**:
- AWS credentials configured
- Terraform initialized
- All prerequisites installed

**Step-by-step**:

#### Step 1: Build Lambda Artifacts

```bash
# From project root
./build.sh
```

**Expected output**:
```
Starting build process...
--- Building shared layer: common ---
Installing dependencies from layers/common/requirements.txt...
Copying local library 'rvlib'...
✅ Layer 'common' is ready in build/layers/common

--- Building package for Lambda function: invoice_proxy ---
Copying source code from src/invoice_proxy...
Installing dependencies from src/invoice_proxy/requirements.txt...
✅ Package for invoice_proxy is ready in build/lambda/invoice_proxy

--- Building package for Lambda function: twilio_webhook_handler ---
Copying source code from src/twilio_webhook_handler...
No requirements.txt found for twilio_webhook_handler, skipping dependency installation.
✅ Package for twilio_webhook_handler is ready in build/lambda/twilio_webhook_handler

--- Building package for Lambda function: action_group_handler ---
Copying source code from src/action_group_handler...
No requirements.txt found for action_group_handler, skipping dependency installation.
✅ Package for action_group_handler is ready in build/lambda/action_group_handler

--- Building package for Lambda function: url_shortener ---
Copying source code from src/url_shortener...
No requirements.txt found for url_shortener, skipping dependency installation.
✅ Package for url_shortener is ready in build/lambda/url_shortener

🎉 Build process complete. All artifacts are in the 'build' directory.
```

**Verification**:
```bash
# Check build artifacts
ls -lh build/layers/common/python/
ls -lh build/lambda/*/
```

**Time**: ~2-5 minutes (depending on pip download speeds)

#### Step 2: Build and Push App Runner Service

```bash
# From project root
./deploy_apprunner.sh
```

**Expected output**:
```
🔍 Fetching infrastructure details from AWS...
✅ Infrastructure details fetched successfully:
   -> AWS Account ID: 203010226071
   -> ECR Repo URL:   203010226071.dkr.ecr.eu-west-1.amazonaws.com/dev-tala-invoice

🚀 Step 1: Building the Docker image 'invoice-service'...
[+] Building 156.3s (12/12) FINISHED
 => [internal] load build definition from Dockerfile
 => => transferring dockerfile: 737B
 => [internal] load .dockerignore
 => => transferring context: 2B
 => [internal] load metadata for docker.io/library/python:3.11-slim
 => [1/7] FROM docker.io/library/python:3.11-slim
 => [2/7] RUN apt-get update && apt-get install -y ...
 => [3/7] WORKDIR /app
 => [4/7] COPY requirements.txt .
 => [5/7] RUN pip install --no-cache-dir -r requirements.txt
 => [6/7] COPY app.py .
 => [7/7] COPY templates/ ./templates/
 => exporting to image
 => => exporting layers
 => => writing image sha256:abc123...
 => => naming to docker.io/library/invoice-service
✅ Docker image built successfully.

🚀 Step 2: Authenticating and pushing image to ECR...
Login Succeeded
Tagging image: invoice-service:latest -> 203010226071.dkr.ecr.eu-west-1.amazonaws.com/dev-tala-invoice:latest
Pushing image...
The push refers to repository [203010226071.dkr.ecr.eu-west-1.amazonaws.com/dev-tala-invoice]
latest: digest: sha256:def456... size: 2837
✅ Image pushed successfully to ECR.

🎉 Deployment of 'invoice-service' to ECR is complete!
You can now run 'terraform apply' to deploy the service on App Runner.
```

**Verification**:
```bash
# Verify image in ECR
aws ecr describe-images --repository-name dev-tala-invoice --region eu-west-1
```

**Time**: ~5-10 minutes (build: 2-5 min, push: 1-3 min)

#### Step 3: Deploy Infrastructure with Terraform

```bash
cd terraform
terraform plan -out=tfplan
terraform apply tfplan
```

**What happens**:
1. Terraform zips `build/layers/common/` and creates Lambda layer
2. Terraform zips each `build/lambda/{function}/` and creates/updates Lambda functions
3. Lambda functions are linked to the common layer
4. App Runner service pulls the latest Docker image from ECR
5. All other infrastructure (API Gateway, Bedrock, etc.) is created/updated

**Time**: ~10-15 minutes (first deployment)

**Expected output** (excerpt):
```
aws_lambda_layer_version.common_layer: Creating...
aws_lambda_layer_version.common_layer: Creation complete after 15s [id=arn:aws:lambda:eu-west-1:203010226071:layer:dev-tala-financial-common-layer:1]

module.action_group_handler.aws_lambda_function.action_group_handler: Creating...
module.twilio_handler.aws_lambda_function.twilio_webhook_handler: Creating...
module.invoice_proxy.aws_lambda_function.invoice_proxy: Creating...
module.url_shortener.aws_lambda_function.url_shortener: Creating...

module.invoice_service.aws_apprunner_service.invoice_service: Creating...
module.invoice_service.aws_apprunner_service.invoice_service: Still creating... [1m0s elapsed]
module.invoice_service.aws_apprunner_service.invoice_service: Still creating... [2m0s elapsed]
module.invoice_service.aws_apprunner_service.invoice_service: Creation complete after 2m45s

Apply complete! Resources: 67 added, 0 changed, 0 destroyed.
```

#### Step 4: Verify Deployment

```bash
# Get outputs
terraform output

# Test Lambda function
aws lambda invoke --function-name dev-tala-financial-url-shortener \
  --payload '{"shortCode":"test123"}' \
  --region eu-west-1 \
  response.json

# Test App Runner service
INVOICE_URL=$(terraform output -raw invoice_service_url)
curl -X POST $INVOICE_URL/generate-invoice \
  -H "Content-Type: application/json" \
  -d '{"invoice_number":"INV-001","amount":1000}'
```

---

### Updating Existing Deployment

#### Scenario 1: Lambda Code Changes Only

**When to use**: You modified Lambda function code but not dependencies.

**Steps**:
```bash
# 1. Rebuild Lambda packages
./build.sh

# 2. Apply Terraform (will detect code changes via hash)
cd terraform
terraform apply
```

**Time**: ~3-5 minutes

**What gets updated**:
- Only the Lambda functions whose code changed
- Lambda layer if `rvlib` was modified

#### Scenario 2: Lambda Dependencies Changed

**When to use**: You added/removed packages in `requirements.txt`.

**Steps**:
```bash
# 1. Rebuild (pip will install new dependencies)
./build.sh

# 2. Apply Terraform
cd terraform
terraform apply
```

**Time**: ~5-10 minutes (longer if new dependencies are large)

**What gets updated**:
- Lambda layer (new version created)
- All Lambda functions (to use new layer version)

#### Scenario 3: App Runner Service Changes

**When to use**: You modified `src/invoice_service/` files.

**Steps**:
```bash
# 1. Rebuild and push Docker image
./deploy_apprunner.sh

# 2. Trigger App Runner redeployment
# Option A: Use Terraform
cd terraform
terraform apply

# Option B: Use AWS CLI directly (faster)
aws apprunner start-deployment \
  --service-arn $(terraform output -raw invoice_service_arn) \
  --region eu-west-1
```

**Time**: ~5-8 minutes (App Runner pulls and deploys new image)

#### Scenario 4: Infrastructure Changes

**When to use**: You modified Terraform configuration (security groups, IAM roles, etc.).

**Steps**:
```bash
cd terraform
terraform plan
terraform apply
```

**Time**: Varies (1-10 minutes depending on resources)

#### Scenario 5: Everything Changed

**When to use**: Major updates, version upgrades, or full rebuild needed.

**Steps**:
```bash
# 1. Rebuild everything
./build.sh
./deploy_apprunner.sh

# 2. Apply infrastructure
cd terraform
terraform apply
```

**Time**: ~15-20 minutes

---

## Build Scripts Reference

### build.sh

**Location**: `/build.sh`

**Purpose**: Builds Lambda layer and functions

**Functions**:

#### `build_common_layer()`

**Parameters**: None (uses hardcoded values)

**Environment Variables**:
- `PYTHON_VERSION`: Python version for Lambda runtime (default: `3.10`)
- `BUILD_ROOT`: Base directory for build artifacts (default: `build`)

**Input**:
- `layers/common/requirements.txt`: Dependencies
- `layers/common/python/rvlib/`: Custom library

**Output**:
- `build/layers/common/python/`: Lambda layer structure

**Customization**:
```bash
# Change Python version
PYTHON_VERSION="3.11" ./build.sh

# Change build directory
BUILD_ROOT="dist" ./build.sh
```

#### `build_lambda_package(function_name)`

**Parameters**:
- `function_name`: Name of the function directory in `src/`

**Input**:
- `src/{function_name}/*.py`: Python source files
- `src/{function_name}/requirements.txt`: Function dependencies (optional)

**Output**:
- `build/lambda/{function_name}/`: Lambda deployment package

**Adding a New Lambda Function**:
```bash
# 1. Create function directory
mkdir src/my_new_function
echo "def handler(event, context): pass" > src/my_new_function/app.py

# 2. Add to build.sh (line 94)
build_lambda_package "my_new_function"

# 3. Run build
./build.sh
```

### deploy_apprunner.sh

**Location**: `/deploy_apprunner.sh`

**Purpose**: Builds and pushes invoice service Docker image to ECR

**Configuration Variables** (lines 7-11):
```bash
REGION="eu-west-1"          # AWS region
ENV="dev"                   # Environment
PROJECT="tala-financial"    # Project name
LOCAL_IMAGE_NAME="invoice-service"  # Docker image name
ECR_REPO_NAME="${ENV}-tala-invoice" # ECR repository name
```

**Dynamic Variables** (fetched from AWS):
- `ACCOUNT_ID`: AWS account ID
- `ECR_REPOSITORY_URL`: Full ECR repository URL

**Steps**:
1. Fetch AWS configuration
2. Build Docker image
3. Authenticate with ECR
4. Tag and push image

**Customization**:
```bash
# Use different environment
ENV="staging" ./deploy_apprunner.sh

# Use different region
REGION="us-east-1" ./deploy_apprunner.sh
```

**Error Handling**:
- Script exits on any command failure (`set -e`)
- Validates fetched variables before proceeding
- Clear error messages for debugging

---

## Troubleshooting

### Common Build Issues

#### 1. **pip install fails for Lambda layer**

**Problem**:
```
ERROR: Could not find a version that satisfies the requirement psycopg2-binary
```

**Cause**: Trying to install package not available as binary wheel for Linux

**Solution**:
```bash
# Option 1: Use --only-binary flag (already in script)
pip install --only-binary=:all: -r requirements.txt

# Option 2: Remove problematic package and use alternative
# Edit layers/common/requirements.txt
# Replace: psycopg2-binary
# With: psycopg2  (requires compilation)
```

#### 2. **Docker build fails for App Runner**

**Problem**:
```
ERROR [2/7] RUN apt-get update && apt-get install -y ...
E: Unable to locate package libgdk-pixbuf-xlib-2.0-0
```

**Cause**: Package name changed in newer Debian versions

**Solution**:
```dockerfile
# Update Dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgdk-pixbuf2.0-0 \  # Changed from libgdk-pixbuf-xlib-2.0-0
    # ... other packages
```

#### 3. **ECR push fails**

**Problem**:
```
denied: Your authorization token has expired. Reauthenticate and try again.
```

**Cause**: ECR login token expired (valid for 12 hours)

**Solution**:
```bash
# Re-authenticate
aws ecr get-login-password --region eu-west-1 | \
  docker login --username AWS --password-stdin \
  $(aws sts get-caller-identity --query Account --output text).dkr.ecr.eu-west-1.amazonaws.com

# Then retry push
./deploy_apprunner.sh
```

#### 4. **Lambda layer too large**

**Problem**:
```
Error: Lambda layer exceeds the maximum size of 250 MB (uncompressed)
```

**Cause**: Too many or too large dependencies

**Solution**:
```bash
# 1. Check layer size
du -sh build/layers/common/

# 2. Remove unnecessary packages
# Edit layers/common/requirements.txt
# Remove packages not used by all functions

# 3. Use slim versions
# boto3 → use AWS SDK bundled with Lambda (remove from requirements)
```

#### 5. **Terraform apply fails after build**

**Problem**:
```
Error: error creating Lambda function: InvalidParameterValueException:
Unzipped size must be smaller than 262144000 bytes
```

**Cause**: Lambda deployment package too large (even with layer)

**Solution**:
```bash
# 1. Check package sizes
du -sh build/lambda/*/

# 2. Move dependencies to layer
# Remove from function requirements.txt
# Add to layer requirements.txt

# 3. Rebuild
./build.sh
terraform apply
```

### Runtime Issues

#### 1. **Lambda import error**

**Problem** (CloudWatch Logs):
```
[ERROR] Runtime.ImportModuleError: Unable to import module 'app': No module named 'rvlib'
```

**Cause**: Lambda layer not attached or incorrectly structured

**Solution**:
```bash
# 1. Verify layer structure
unzip -l build/layers/common.zip | grep rvlib
# Should show: python/rvlib/__init__.py

# 2. Verify layer is attached to function
aws lambda get-function --function-name dev-tala-financial-action-group-handler \
  --query 'Configuration.Layers[*].Arn'

# 3. Rebuild and redeploy
./build.sh
cd terraform && terraform apply
```

#### 2. **App Runner service unhealthy**

**Problem**: App Runner service shows "Unhealthy" status

**Cause**: Container failing health checks or crashing

**Solution**:
```bash
# 1. Check App Runner logs
aws logs tail /aws/apprunner/dev-tala-invoice-svc --follow

# 2. Test Docker image locally
docker run -p 8080:8080 invoice-service:latest
curl http://localhost:8080/health

# 3. Check Dockerfile CMD
# Ensure it starts the server correctly
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
```

#### 3. **Lambda timeout**

**Problem**: Lambda function times out (CloudWatch Logs)

**Cause**: VPC Lambda needs NAT Gateway for external API calls

**Solution**: See **INFRASTRUCTURE_GUIDE.md** → Troubleshooting → Lambda VPC Timeout

---

## CI/CD Integration (*NOT IMPLEMENTED*)

### GitHub Actions Example

**.github/workflows/deploy.yml**:

```yaml
name: Deploy Tala Financial Assistant

on:
  push:
    branches: [main, dev]
  workflow_dispatch:

env:
  AWS_REGION: eu-west-1
  PYTHON_VERSION: '3.10'

jobs:
  build-and-deploy:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout code
        uses: actions/checkout@v3

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: ${{ env.PYTHON_VERSION }}

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: ${{ env.AWS_REGION }}

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v2

      - name: Build Lambda artifacts
        run: |
          chmod +x build.sh
          ./build.sh

      - name: Build and push App Runner image
        run: |
          chmod +x deploy_apprunner.sh
          ./deploy_apprunner.sh

      - name: Set up Terraform
        uses: hashicorp/setup-terraform@v2
        with:
          terraform_version: 1.5.0

      - name: Terraform Init
        run: |
          cd terraform
          terraform init

      - name: Terraform Plan
        run: |
          cd terraform
          terraform plan -out=tfplan

      - name: Terraform Apply
        if: github.ref == 'refs/heads/main'
        run: |
          cd terraform
          terraform apply -auto-approve tfplan

      - name: Check Bedrock Agent and apply again if needed
        if: github.ref == 'refs/heads/main'
        run: |
          cd terraform
          # Handle Bedrock agent alias update (two-apply workaround)
          if terraform state show null_resource.prepare_agent | grep -q "tainted"; then
            echo "Agent prepared, applying again to update alias..."
            terraform apply -auto-approve
          fi
```

### GitLab CI Example

**.gitlab-ci.yml**:

```yaml
stages:
  - build
  - deploy

variables:
  AWS_REGION: eu-west-1
  PYTHON_VERSION: "3.10"

build-lambda:
  stage: build
  image: python:3.10
  script:
    - ./build.sh
  artifacts:
    paths:
      - build/
    expire_in: 1 hour

build-apprunner:
  stage: build
  image: docker:latest
  services:
    - docker:dind
  before_script:
    - apk add --no-cache python3 py3-pip
    - pip3 install awscli
  script:
    - ./deploy_apprunner.sh
  only:
    - main
    - dev

deploy-terraform:
  stage: deploy
  image: hashicorp/terraform:1.5
  dependencies:
    - build-lambda
  before_script:
    - cd terraform
    - terraform init
  script:
    - terraform plan -out=tfplan
    - terraform apply -auto-approve tfplan
  only:
    - main
```

---

## Best Practices

### Development Workflow

1. **Local testing before building**:
   ```bash
   # Test Lambda function locally
   cd src/action_group_handler
   python3 app.py

   # Test with SAM CLI
   sam local invoke ActionGroupHandler -e event.json
   ```

2. **Incremental builds**:
   ```bash
   # Only rebuild what changed
   # If only Lambda code changed:
   ./build.sh

   # If only App Runner changed:
   ./deploy_apprunner.sh
   ```

3. **Use virtual environments**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r layers/common/requirements.txt
   ```

### Deployment Checklist

Before deploying:
- [ ] Code changes tested locally
- [ ] Unit tests pass
- [ ] `build.sh` completes successfully
- [ ] `terraform plan` reviewed
- [ ] No sensitive data in code
- [ ] Environment variables configured
- [ ] Database migrations prepared (if needed)

After deploying:
- [ ] Lambda functions invokable
- [ ] App Runner service healthy
- [ ] API Gateway endpoints responding
- [ ] CloudWatch logs show no errors
- [ ] Integration tests pass

---

## Summary

### Quick Reference Commands

```bash
# Full deployment (first time)
./build.sh
./deploy_apprunner.sh
cd terraform && terraform apply

# Update Lambda functions only
./build.sh
cd terraform && terraform apply

# Update App Runner only
./deploy_apprunner.sh
cd terraform && terraform apply

# Clean build artifacts
rm -rf build/

# View build artifacts
tree build/
```

### Build Times Summary

| Component | Build Time | Notes |
|-----------|------------|-------|
| Lambda Layer | 2-3 min | Depends on pip download speed |
| Lambda Functions | 1-2 min | Minimal dependencies |
| App Runner Image | 3-5 min | Docker build time |
| ECR Push | 1-3 min | Network speed dependent |
| Terraform Apply | 10-15 min | First deployment |
| Terraform Apply (update) | 2-5 min | Incremental changes |

### Key Takeaways

1. **Build order matters**: Layer → Functions → Terraform
2. **App Runner is independent**: Can build/deploy in parallel
3. **Use build scripts**: Don't manually create artifacts
4. **Layer reduces function size**: Most functions have no dependencies
5. **Docker image is large**: Plan for longer push times

For infrastructure details, see **INFRASTRUCTURE_GUIDE.md**.
For database operations, see **DATABASE_DEV_GUIDE.md**.
