#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

# --- Configuration ---
# These variables should match your Terraform variables (e.g., terraform.tfvars)
export REGION="eu-west-1"
export ENV="dev"
export PROJECT="tala-financial"
export LOCAL_IMAGE_NAME="invoice-service" # The name you used in 'docker build -t'

echo "🔍 Fetching infrastructure details from AWS..."

# --- Dynamic Configuration ---
# Use the AWS CLI to get the AWS Account ID
export ACCOUNT_ID=$(aws sts get-caller-identity --query "Account" --output text)

# Dynamically find the ECR repository URL based on its name tag
# This avoids having to hardcode the URL.
export ECR_REPO_NAME="${ENV}-tala-invoice" # The shortened name of your ECR repo
export ECR_REPOSITORY_URL=$(aws ecr describe-repositories --repository-names "${ECR_REPO_NAME}" --query "repositories[0].repositoryUri" --output text --region ${REGION})


# --- Validate Fetched Variables ---
if [[ -z "$ACCOUNT_ID" || "$ACCOUNT_ID" == "None" ]]; then
    echo "❌ Error: Failed to fetch AWS Account ID. Check your AWS credentials and permissions."
    exit 1
elif [[ -z "$ECR_REPOSITORY_URL" || "$ECR_REPOSITORY_URL" == "None" ]]; then
    echo "❌ Error: Failed to fetch ECR Repository URL for '${ECR_REPO_NAME}'. Does the repository exist?"
    exit 1
else
    echo "✅ Infrastructure details fetched successfully:"
    echo "   -> AWS Account ID: $ACCOUNT_ID"
    echo "   -> ECR Repo URL:   $ECR_REPOSITORY_URL"
fi


# --- Step 1: Build the Docker Image ---
echo
echo "🚀 Step 1: Building the Docker image '${LOCAL_IMAGE_NAME}'..."
# cd src/invoice_service # Removed to run from root
docker build -t ${LOCAL_IMAGE_NAME} -f src/invoice_service/Dockerfile --platform linux/amd64 .
# cd ../.. # Removed
echo "✅ Docker image built successfully."


# --- Step 2: Authenticate and Push to ECR ---
echo
echo "🚀 Step 2: Authenticating and pushing image to ECR..."

# 2a. Login to Amazon ECR
aws ecr get-login-password --region ${REGION} | docker login --username AWS --password-stdin ${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com

# 2b. Tag the local image with the ECR repository URL
echo "Tagging image: ${LOCAL_IMAGE_NAME}:latest -> ${ECR_REPOSITORY_URL}:latest"
docker tag ${LOCAL_IMAGE_NAME}:latest ${ECR_REPOSITORY_URL}:latest

# 2c. Push the image to ECR
echo "Pushing image..."
docker push ${ECR_REPOSITORY_URL}:latest

echo "✅ Image pushed successfully to ECR."


# --- Final Confirmation ---
echo
echo "🎉 Deployment of '${LOCAL_IMAGE_NAME}' to ECR is complete!"
echo "You can now run 'terraform apply' to deploy the service on App Runner."