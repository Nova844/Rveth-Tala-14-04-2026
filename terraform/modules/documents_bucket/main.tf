resource "aws_s3_bucket" "documents" {
  bucket = "${var.environment}-${var.project_name}-documents"

  tags = {
    Name = "${var.environment}-${var.project_name}-documents"
  }
}

resource "aws_s3_bucket_versioning" "documents" {
  bucket = aws_s3_bucket.documents.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_public_access_block" "documents" {
  bucket = aws_s3_bucket.documents.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = false
  restrict_public_buckets = false
}

# Explicitly allow public read access ONLY for the 'logos/' folder
resource "aws_s3_bucket_policy" "allow_public_logos" {
  bucket = aws_s3_bucket.documents.id

  depends_on = [aws_s3_bucket_public_access_block.documents]

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "PublicReadGetObjectForLogos"
        Effect    = "Allow"
        Principal = "*"
        Action    = "s3:GetObject"
        Resource = [
          "${aws_s3_bucket.documents.arn}/logos/*",
          "${aws_s3_bucket.documents.arn}/invoices/*",
          "${aws_s3_bucket.documents.arn}/receipts/*"
        ]
      }
    ]
  })
}
