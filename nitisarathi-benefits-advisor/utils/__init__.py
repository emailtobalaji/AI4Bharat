"""
NitiSarathi Utility Clients
"""

from .bedrock_client import invoke_gpt_oss, invoke_with_json_output, get_embeddings
from .s3_client import (
    load_all_schemes,
    load_stacking_map,
    load_document_registry,
    upload_output,
    get_presigned_url,
)
from .dynamodb_client import (
    create_session,
    get_session,
    update_session,
    save_family_graph,
    save_eligibility_result,
    save_roadmap,
    DynamoDBSessionStore,
)
from .transcribe_client import transcribe_audio, synthesize_speech
from .scheme_store import SchemeStore

__all__ = [
    # Bedrock
    "invoke_gpt_oss",
    "invoke_with_json_output",
    "get_embeddings",
    # S3
    "load_all_schemes",
    "load_stacking_map",
    "load_document_registry",
    "upload_output",
    "get_presigned_url",
    # DynamoDB
    "create_session",
    "get_session",
    "update_session",
    "save_family_graph",
    "save_eligibility_result",
    "save_roadmap",
    "DynamoDBSessionStore",
    # Transcribe/Polly
    "transcribe_audio",
    "synthesize_speech",
    # Scheme Store
    "SchemeStore",
]
