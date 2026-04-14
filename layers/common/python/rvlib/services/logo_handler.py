"""
Logo Upload and Processing Handler
Handles image validation, optimization, and S3 upload for business logos
"""
import os
import io
import boto3
import requests
from PIL import Image
from typing import Dict, Tuple, Optional
from datetime import datetime

# Initialize S3 client
s3_client = boto3.client('s3')

# Constants
MAX_LOGO_SIZE_MB = 5
MAX_LOGO_SIZE_BYTES = MAX_LOGO_SIZE_MB * 1024 * 1024
SUPPORTED_FORMATS = ['JPG', 'JPEG', 'PNG']
LOGO_MAX_WIDTH = 300
LOGO_MAX_HEIGHT = 100


def validate_image(image_bytes: bytes, content_type: str = None) -> Tuple[bool, str]:
    """
    Validate uploaded image format and size.

    Args:
        image_bytes: Raw image bytes
        content_type: MIME type (e.g., 'image/JPG')

    Returns:
        tuple: (is_valid, error_message)

    Examples:
        (True, "") if valid
        (False, "Image must be JPG format") if invalid format
        (False, "Image too large (max 5MB)") if too large
    """
    # Check file size
    if len(image_bytes) > MAX_LOGO_SIZE_BYTES:
        size_mb = len(image_bytes) / (1024 * 1024)
        return (False, f"Image too large ({size_mb:.1f}MB). Maximum is {MAX_LOGO_SIZE_MB}MB")

    # Try to open image with Pillow
    try:
        img = Image.open(io.BytesIO(image_bytes))

        # Check format
        if img.format not in SUPPORTED_FORMATS:
            return (False, f"Request user to send logo as image instead of document. Wrong image format. FORMAT: {img.format}")

        # Check dimensions (reasonable limits)
        if img.width > 5000 or img.height > 5000:
            return (False, f"Image dimensions too large ({img.width}x{img.height}). Max 5000x5000")

        if img.width < 50 or img.height < 50:
            return (False, f"Image too small ({img.width}x{img.height}). Minimum 50x50 pixels")

        return (True, "")

    except Exception as e:
        return (False, f"Invalid image file: {str(e)}")


def optimize_logo(image_bytes: bytes) -> Tuple[bytes, Dict[str, any]]:
    """
    Resize and optimize logo image.

    Resizes to fit within LOGO_MAX_WIDTH x LOGO_MAX_HEIGHT while maintaining aspect ratio.
    Compresses JPG/PNG to reduce file size. Preserves transparency for PNG.

    Args:
        image_bytes: Raw image bytes

    Returns:
        tuple: (optimized_image_bytes, metadata_dict)

    metadata_dict contains:
        - original_size: Original file size in bytes
        - optimized_size: New file size in bytes
        - original_dimensions: (width, height)
        - new_dimensions: (width, height)
        - compression_ratio: Percentage reduction
    """
    # Open image
    img = Image.open(io.BytesIO(image_bytes))
    original_size = len(image_bytes)
    original_dimensions = (img.width, img.height)
    original_format = img.format

    # Calculate new dimensions (maintain aspect ratio)
    img.thumbnail((LOGO_MAX_WIDTH, LOGO_MAX_HEIGHT), Image.Resampling.LANCZOS)
    new_dimensions = (img.width, img.height)

    # Output buffer
    output = io.BytesIO()
    
    # Handle Format Logic (PNG vs JPEG)
    if original_format == 'PNG':
        # Ensure RGBA for transparency
        if img.mode != 'RGBA':
            img = img.convert('RGBA')
        # Save as PNG
        img.save(output, format='PNG', optimize=True)
    else:
        # For JPEGs or others, convert to RGB (remove alpha if present)
        if img.mode == 'RGBA':
            # Create white background for transparent JPEGs
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[3])
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Save as JPEG
        img.save(output, format='JPEG', optimize=True, quality=85)

    optimized_bytes = output.getvalue()
    optimized_size = len(optimized_bytes)

    # Calculate compression
    compression_ratio = ((original_size - optimized_size) / original_size) * 100 if original_size > 0 else 0

    metadata = {
        'original_size': original_size,
        'optimized_size': optimized_size,
        'original_dimensions': original_dimensions,
        'new_dimensions': new_dimensions,
        'compression_ratio': round(compression_ratio, 2)
    }

    print(f"Logo optimized ({original_format}): {original_dimensions} -> {new_dimensions}, "
          f"{original_size} bytes -> {optimized_size} bytes ({compression_ratio:.1f}% reduction)")

    return (optimized_bytes, metadata)


def upload_logo_to_s3(
    logo_bytes: bytes,
    business_id: str,
    bucket_name: str
) -> Tuple[str, str]:
    """
    Upload logo to S3 and return URL and S3 key.

    Args:
        logo_bytes: Optimized logo image bytes
        business_id: Business UUID
        bucket_name: S3 bucket name

    Returns:
        tuple: (s3_key, presigned_url)

    Raises:
        Exception: If S3 upload fails
    """
    # Detect format from the bytes to determine extension and content type
    with Image.open(io.BytesIO(logo_bytes)) as img:
        img_format = img.format  # 'PNG' or 'JPEG'
    
    if img_format == 'PNG':
        file_ext = 'png'
        content_type = 'image/png'
    else:
        file_ext = 'jpg'
        content_type = 'image/jpeg'

    # Construct S3 key
    s3_key = f"logos/{business_id}.{file_ext}"

    # Upload to S3
    try:
        s3_client.put_object(
            Bucket=bucket_name,
            Key=s3_key,
            Body=logo_bytes,
            ContentType=content_type,
            Metadata={
                'business_id': str(business_id),
                'uploaded_at': datetime.utcnow().isoformat()
            }
        )
        print(f"Logo uploaded to S3: {s3_key}")

        # Determine base URL based on the client configuration (Handle MinIO vs AWS)
        endpoint = s3_client.meta.endpoint_url
        
        if 'amazonaws.com' in endpoint:
            # Standard AWS S3 Virtual-Hosted Style
            public_url = f"https://{bucket_name}.s3.amazonaws.com/{s3_key}"
        else:
            # MinIO / Local Path Style
            public_url = f"{endpoint}/{bucket_name}/{s3_key}"

        return (s3_key, public_url)

    except Exception as e:
        print(f"Error uploading logo to S3: {e}")
        raise


def download_image_from_url(url: str, auth: Tuple[str, str] = None, bearer_token: str = None) -> Tuple[bytes, str]:
    """
    Download image from URL (e.g., WhatsApp Cloud API or Twilio media URL).

    Args:
        url: Image URL
        auth: Optional (username, password) tuple for HTTP Basic Auth (legacy Twilio)
        bearer_token: Optional Bearer token for Authorization header (WhatsApp Cloud API)

    Returns:
        tuple: (image_bytes, content_type)

    Raises:
        Exception: If download fails or image is invalid
    """
    try:
        headers = {}
        
        # Add Bearer token if provided (WhatsApp Cloud API)
        if bearer_token:
            headers['Authorization'] = f'Bearer {bearer_token}'
        
        # Make request with appropriate auth
        if auth:
            response = requests.get(url, auth=auth, headers=headers, timeout=30)
        else:
            response = requests.get(url, headers=headers, timeout=30)

        response.raise_for_status()

        content_type = response.headers.get('Content-Type', 'unknown')
        image_bytes = response.content

        print(f"Downloaded image from {url}: {len(image_bytes)} bytes, type: {content_type}")

        return (image_bytes, content_type)

    except requests.exceptions.RequestException as e:
        print(f"Error downloading image from {url}: {e}")
        raise Exception(f"Failed to download image: {str(e)}")


def generate_logo_preview_url(s3_key: str, bucket_name: str) -> str:
    """
    Generate presigned URL for logo preview (for confirmation).

    Args:
        s3_key: S3 object key
        bucket_name: S3 bucket name

    Returns:
        str: Presigned URL (valid for 5 minutes)
    """
    return f"https://{bucket_name}.s3.amazonaws.com/{s3_key}"

def delete_logo_from_s3(s3_key: str, bucket_name: str) -> bool:
    """
    Delete logo from S3 (used when replacing).

    Args:
        s3_key: S3 object key
        bucket_name: S3 bucket name

    Returns:
        bool: True if deleted successfully, False otherwise
    """
    try:
        s3_client.delete_object(
            Bucket=bucket_name,
            Key=s3_key
        )
        print(f"Deleted old logo from S3: {s3_key}")
        return True
    except Exception as e:
        print(f"Error deleting logo from S3: {e}")
        return False
