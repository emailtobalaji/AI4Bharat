"""
Amazon S3 Client for scheme data and output storage
"""

import json
import logging
from typing import Optional

import boto3
from botocore.exceptions import ClientError

from config.settings import settings

logger = logging.getLogger(__name__)

# Initialize S3 client
s3_client = boto3.client("s3", region_name=settings.aws.region)

# Cache for scheme data
_schemes_cache: Optional[list[dict]] = None
_stacking_map_cache: Optional[dict] = None
_document_registry_cache: Optional[dict] = None


def load_all_schemes() -> list[dict]:
    """
    Load all scheme JSON files from S3 or bundled fallback.

    First tries to load from consolidated schemes.json (new format).
    Falls back to individual scheme files (old format).
    Falls back to bundled files for development.

    Returns:
        List of scheme dictionaries

    Raises:
        Exception: If all loading methods fail
    """
    global _schemes_cache

    if _schemes_cache is not None:
        return _schemes_cache

    schemes = []
    bucket = settings.aws.data_bucket

    # Try 1: Load consolidated schemes.json (new format)
    try:
        response = s3_client.get_object(Bucket=bucket, Key="scheme-config/schemes.json")
        data = json.loads(response["Body"].read().decode("utf-8"))
        schemes = data.get("schemes", [])
        if schemes:
            _schemes_cache = schemes
            logger.info(f"Loaded {len(schemes)} schemes from S3 (consolidated)")
            return schemes
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        if error_code != "NoSuchKey":
            logger.warning(f"Failed to load consolidated schemes: {e}")

    # Try 2: Load individual scheme files (old format)
    try:
        prefix = "schemes/"
        paginator = s3_client.get_paginator("list_objects_v2")
        pages = paginator.paginate(Bucket=bucket, Prefix=prefix)

        for page in pages:
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if key.endswith(".json"):
                    response = s3_client.get_object(Bucket=bucket, Key=key)
                    scheme_data = json.loads(response["Body"].read().decode("utf-8"))
                    # Convert to new format if needed
                    scheme_data = _normalize_scheme_format(scheme_data)
                    schemes.append(scheme_data)
                    logger.debug(f"Loaded scheme: {key}")

        if schemes:
            _schemes_cache = schemes
            logger.info(f"Loaded {len(schemes)} schemes from S3 (individual files)")
            return schemes

    except ClientError as e:
        logger.warning(f"Failed to load individual schemes from S3: {e}")

    # Try 3: Load from bundled files (development fallback)
    schemes = _load_bundled_schemes()
    if schemes:
        _schemes_cache = schemes
        logger.info(f"Loaded {len(schemes)} schemes from bundled files")
        return schemes

    logger.error("Failed to load schemes from any source")
    raise Exception("Failed to load schemes from S3 or bundled files")


def _load_bundled_schemes() -> list[dict]:
    """
    Load schemes from bundled data directory (development fallback).

    Returns:
        List of scheme dictionaries
    """
    import os

    schemes = []
    base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Try consolidated file first
    consolidated_path = os.path.join(base_path, "data", "schemes.json")
    if os.path.exists(consolidated_path):
        try:
            with open(consolidated_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                schemes = data.get("schemes", [])
                if schemes:
                    logger.info(f"Loaded {len(schemes)} schemes from bundled consolidated file")
                    return schemes
        except Exception as e:
            logger.warning(f"Failed to load bundled consolidated schemes: {e}")

    # Try individual scheme files
    schemes_dir = os.path.join(base_path, "data", "schemes")
    if os.path.exists(schemes_dir):
        try:
            for filename in os.listdir(schemes_dir):
                if filename.endswith(".json"):
                    filepath = os.path.join(schemes_dir, filename)
                    with open(filepath, "r", encoding="utf-8") as f:
                        scheme_data = json.load(f)
                        scheme_data = _normalize_scheme_format(scheme_data)
                        schemes.append(scheme_data)
        except Exception as e:
            logger.warning(f"Failed to load bundled individual schemes: {e}")

    return schemes


def _normalize_scheme_format(scheme: dict) -> dict:
    """
    Normalize scheme from old format to new format.

    Converts eligibility.hard_rules to eligibility_conditions.
    """
    # If already has eligibility_conditions, return as-is
    if "eligibility_conditions" in scheme:
        return scheme

    # Convert old format
    eligibility = scheme.get("eligibility", {})
    hard_rules = eligibility.get("hard_rules", [])

    conditions = []
    for rule in hard_rules:
        condition = {
            "field": rule.get("field", "").replace("member.", "family_members[].").replace("household.", "household."),
            "operator": rule.get("operator", "=="),
            "value": rule.get("value")
        }
        # Add scope for member fields
        if condition["field"].startswith("family_members[]."):
            condition["scope"] = "any_member"
        conditions.append(condition)

    # Extract benefit info
    benefit = scheme.get("benefit", {})

    # Build normalized scheme
    normalized = {
        "scheme_id": scheme.get("scheme_id"),
        "name": scheme.get("name"),
        "name_hi": scheme.get("name_hi"),
        "full_name": scheme.get("full_name"),
        "state": scheme.get("state", "ALL"),
        "category": scheme.get("category"),
        "ministry": scheme.get("ministry"),
        "level": scheme.get("level", "CENTRAL").upper(),
        "version": "1.0",
        "effective_date": "2024-01-01",
        "eligibility_conditions": conditions,
        "benefit_amount": benefit.get("amount", 0),
        "benefit_type": benefit.get("type", "RECURRING").upper().replace("_CASH", ""),
        "benefit_frequency": benefit.get("frequency", "YEARLY").upper(),
        "benefit_description": benefit.get("description"),
        "required_documents": [
            d.get("description", d.get("doc_type", str(d))) if isinstance(d, dict) else str(d)
            for d in scheme.get("documents_required", [])
        ],
        "blocking_schemes": scheme.get("conflicts_with", []),
        "exclusive_category": None,
        "max_combined_benefit": None,
        "priority_rank": 50,
        "application": scheme.get("application", {})
    }

    return normalized


def load_stacking_map() -> dict:
    """
    Load stacking map from S3.

    Returns:
        Stacking map with compatible groups and conflicts

    Raises:
        Exception: If S3 read fails
    """
    global _stacking_map_cache

    if _stacking_map_cache is not None:
        return _stacking_map_cache

    bucket = settings.aws.data_bucket
    key = "stacking/stacking_map.json"

    try:
        response = s3_client.get_object(Bucket=bucket, Key=key)
        stacking_map = json.loads(response["Body"].read().decode("utf-8"))
        _stacking_map_cache = stacking_map
        logger.info("Loaded stacking map from S3")
        return stacking_map

    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        if error_code == "NoSuchKey":
            logger.warning("Stacking map not found, returning empty map")
            return {"stacks": [], "conflicts": []}

        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to load stacking map: {error_message}")
        raise Exception(f"Failed to load stacking map: {error_message}")


def load_document_registry() -> dict:
    """
    Load document registry from S3.

    Returns:
        Document registry with metadata for all document types

    Raises:
        Exception: If S3 read fails
    """
    global _document_registry_cache

    if _document_registry_cache is not None:
        return _document_registry_cache

    bucket = settings.aws.data_bucket
    key = "documents/document_registry.json"

    try:
        response = s3_client.get_object(Bucket=bucket, Key=key)
        registry = json.loads(response["Body"].read().decode("utf-8"))
        _document_registry_cache = registry
        logger.info("Loaded document registry from S3")
        return registry

    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        if error_code == "NoSuchKey":
            logger.warning("Document registry not found, returning empty registry")
            return {"documents": []}

        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to load document registry: {error_message}")
        raise Exception(f"Failed to load document registry: {error_message}")


def upload_output(session_id: str, filename: str, content: bytes) -> str:
    """
    Upload generated output (PDF, etc.) to S3.

    Args:
        session_id: Session identifier
        filename: Name of file (e.g., "benefit_card.pdf")
        content: File content as bytes

    Returns:
        S3 key of uploaded file

    Raises:
        Exception: If upload fails
    """
    bucket = settings.aws.output_bucket
    key = f"outputs/{session_id}/{filename}"

    # Determine content type
    content_type = "application/octet-stream"
    if filename.endswith(".pdf"):
        content_type = "application/pdf"
    elif filename.endswith(".json"):
        content_type = "application/json"
    elif filename.endswith(".txt"):
        content_type = "text/plain"

    try:
        s3_client.put_object(
            Bucket=bucket,
            Key=key,
            Body=content,
            ContentType=content_type
        )
        logger.info(f"Uploaded output: s3://{bucket}/{key}")
        return key

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to upload output: {error_message}")
        raise Exception(f"Failed to upload output: {error_message}")


def get_presigned_url(session_id: str, filename: str, expiry: int = 3600) -> str:
    """
    Generate presigned URL for downloading output file.

    Args:
        session_id: Session identifier
        filename: Name of file
        expiry: URL expiry time in seconds (default: 1 hour)

    Returns:
        Presigned URL string

    Raises:
        Exception: If URL generation fails
    """
    bucket = settings.aws.output_bucket
    key = f"outputs/{session_id}/{filename}"

    try:
        url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expiry
        )
        logger.debug(f"Generated presigned URL for {key}")
        return url

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to generate presigned URL: {error_message}")
        raise Exception(f"Failed to generate presigned URL: {error_message}")


def clear_cache():
    """Clear all cached data. Useful for testing or forcing fresh data load."""
    global _schemes_cache, _stacking_map_cache, _document_registry_cache
    _schemes_cache = None
    _stacking_map_cache = None
    _document_registry_cache = None
    logger.info("Cleared S3 data cache")


def upload_document(session_id: str, doc_type: str, file_content: bytes, filename: str) -> str:
    """
    Upload a user document to S3.

    Documents are stored in the output bucket under documents/{session_id}/{doc_type}/

    Args:
        session_id: Session identifier
        doc_type: Document type (e.g., "aadhaar", "ration_card")
        file_content: File content as bytes
        filename: Name of the file

    Returns:
        S3 key of uploaded file

    Raises:
        Exception: If upload fails
    """
    bucket = settings.aws.output_bucket
    key = f"documents/{session_id}/{doc_type}/{filename}"

    # Determine content type
    content_type = "application/octet-stream"
    lower_filename = filename.lower()
    if lower_filename.endswith(".pdf"):
        content_type = "application/pdf"
    elif lower_filename.endswith(".jpg") or lower_filename.endswith(".jpeg"):
        content_type = "image/jpeg"
    elif lower_filename.endswith(".png"):
        content_type = "image/png"

    try:
        s3_client.put_object(
            Bucket=bucket,
            Key=key,
            Body=file_content,
            ContentType=content_type
        )
        logger.info(f"Uploaded document: s3://{bucket}/{key}")
        return key

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to upload document: {error_message}")
        raise Exception(f"Failed to upload document: {error_message}")


def get_document_presigned_url(session_id: str, doc_type: str, filename: str, expiry: int = 3600) -> str:
    """
    Generate presigned URL for downloading an uploaded document.

    Args:
        session_id: Session identifier
        doc_type: Document type (e.g., "aadhaar", "ration_card")
        filename: Name of the file
        expiry: URL expiry time in seconds (default: 1 hour)

    Returns:
        Presigned URL string

    Raises:
        Exception: If URL generation fails
    """
    bucket = settings.aws.output_bucket
    key = f"documents/{session_id}/{doc_type}/{filename}"

    try:
        url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expiry
        )
        logger.debug(f"Generated presigned URL for document {key}")
        return url

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to generate presigned URL: {error_message}")
        raise Exception(f"Failed to generate presigned URL: {error_message}")
