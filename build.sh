#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

# --- Configuration ---
# Python version for the Lambda runtime you are using in Terraform
PYTHON_VERSION="3.10"
# Base directory for all build artifacts
BUILD_ROOT="build"

# Define a reusable function to build a Lambda function package.
# This function takes one argument: the name of the function directory in `src`.
build_lambda_package() {
    local function_name=$1
    echo "--- Building package for Lambda function: ${function_name} ---"

    local source_dir="src/${function_name}"
    local build_dir="${BUILD_ROOT}/lambda/${function_name}"
    local requirements_file="${source_dir}/requirements.txt"

    # 1. Clean and create the build directory
    rm -rf "${build_dir}"
    mkdir -p "${build_dir}"

    # 2. Copy the function's source code
    echo "Copying source code from ${source_dir}..."
    cp -r ${source_dir}/*.py "${build_dir}/"

    # 3. Install dependencies if a requirements.txt file exists
    if [ -f "$requirements_file" ]; then
        echo "Installing dependencies from ${requirements_file}..."
        pip install -r "$requirements_file" -t "${build_dir}"
    else
        echo "No requirements.txt found for ${function_name}, skipping dependency installation."
    fi

    echo "✅ Package for ${function_name} is ready in ${build_dir}"
    echo
}


# Define a function to build the common layer
build_common_layer() {
    local layer_name="common"
    echo "--- Building shared layer: ${layer_name} ---"

    local source_dir="layers/${layer_name}"
    local build_dir="${BUILD_ROOT}/layers/${layer_name}"
    local requirements_file="${source_dir}/requirements.txt"

    # 1. Clean and create the layer's build directory structure
    rm -rf "${build_dir}"
    mkdir -p "${build_dir}/python"

    # 2. Install production dependencies from requirements.txt
    # Using these flags ensures compatibility with the AWS Lambda environment
    if [ -f "$requirements_file" ]; then
        echo "Installing dependencies from ${requirements_file}..."
        pip install \
            --platform manylinux2014_x86_64 \
            --implementation cp \
            --python-version ${PYTHON_VERSION} \
            --only-binary=:all: \
            -r "${requirements_file}" \
            -t "${build_dir}/python"
    fi

    # 3. Copy any custom shared library code
    if [ -d "${source_dir}/python/rvlib" ]; then
        echo "Copying local library 'rvlib'..."
        cp -r "${source_dir}/python/rvlib" "${build_dir}/python/"
    fi
    
    echo "✅ Layer '${layer_name}' is ready in ${build_dir}"
    echo
}


# --- Main Execution ---
echo "Starting build process..."

# Clean the main build root directory first
rm -rf ${BUILD_ROOT}

# Build the common layer
build_common_layer

# Build the individual Lambda function packages
# Add every Lambda function you have here.
build_lambda_package "invoice_proxy"
build_lambda_package "whatsapp_response_handler"
build_lambda_package "whatsapp_webhook_handler"
build_lambda_package "action_group_handler"
build_lambda_package "url_shortener"

echo "🎉 Build process complete. All artifacts are in the '${BUILD_ROOT}' directory."