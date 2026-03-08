"""
Amazon Bedrock Client for LLM invocation

Using GPT OSS 120B for all LLM operations.
"""

import json
import logging
import re
from typing import Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from config.settings import settings

logger = logging.getLogger(__name__)

# Initialize Bedrock client with extended timeout
bedrock_runtime = boto3.client(
    "bedrock-runtime",
    region_name=settings.aws.region,
    config=Config(read_timeout=300)
)

# GPT OSS Model ID
GPT_OSS_120B_MODEL_ID = "openai.gpt-oss-120b-1:0"


def invoke_gpt_oss(
    prompt: str,
    max_tokens: int = 2048,
    temperature: float = 0.3,
    system_prompt: Optional[str] = None
) -> str:
    """
    Invoke GPT OSS 120B model for all LLM tasks.

    Args:
        prompt: The prompt to send to the model
        max_tokens: Maximum tokens in response (default: 2048)
        temperature: Sampling temperature (default: 0.3)
        system_prompt: Optional system prompt for agent behavior

    Returns:
        Model response text

    Raises:
        Exception: If model invocation fails
    """
    messages = [{"role": "user", "content": [{"text": prompt}]}]

    inference_config = {
        "maxTokens": max_tokens,
        "temperature": temperature,
    }

    try:
        kwargs = {
            "modelId": GPT_OSS_120B_MODEL_ID,
            "messages": messages,
            "inferenceConfig": inference_config,
        }

        if system_prompt:
            kwargs["system"] = [{"text": system_prompt}]

        response = bedrock_runtime.converse(**kwargs)

        # Extract text from response content
        # GPT OSS may return reasoning + text, we want the actual text
        content_items = response.get("output", {}).get("message", {}).get("content", [])

        if not content_items:
            logger.warning("Empty response from GPT OSS")
            return ""

        # Get the text response (skip reasoning content)
        for item in content_items:
            if "text" in item:
                return item["text"]

        # Fallback if no text found
        logger.warning("No text content in GPT OSS response")
        return ""

    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_message = e.response.get("Error", {}).get("Message", str(e))

        if error_code == "ThrottlingException":
            logger.warning(f"Bedrock API throttled: {error_message}")
            raise Exception("Rate limit exceeded. Please retry later.")

        logger.error(f"GPT OSS invocation failed: {error_code} - {error_message}")
        raise Exception(f"Model invocation failed: {error_message}")

    except Exception as e:
        logger.error(f"Unexpected error invoking GPT OSS: {str(e)}")
        raise


def invoke_with_json_output(
    prompt: str,
    max_tokens: int = 2048,
    temperature: float = 0.3,
    system_prompt: Optional[str] = None
) -> dict:
    """
    Invoke GPT OSS and parse JSON from response.

    Args:
        prompt: Prompt requesting JSON output
        max_tokens: Maximum response tokens
        temperature: Sampling temperature
        system_prompt: Optional system prompt for agent behavior

    Returns:
        Parsed JSON as dict

    Raises:
        Exception: If invocation or JSON parsing fails
    """
    # Add system prompt to enforce JSON-only output
    json_system_prompt = "You must respond with ONLY valid JSON. Do not include any explanatory text, code blocks, or markdown formatting. Return raw JSON only."

    if system_prompt:
        json_system_prompt = f"{system_prompt}\n\n{json_system_prompt}"

    response = invoke_gpt_oss(
        prompt=prompt,
        max_tokens=max_tokens,
        temperature=temperature,
        system_prompt=json_system_prompt
    )

    # Try multiple extraction strategies
    # Strategy 1: Try parsing entire response
    try:
        return json.loads(response.strip())
    except json.JSONDecodeError:
        pass

    # Strategy 2: Remove markdown code blocks
    try:
        cleaned = response.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r'^```(?:json)?\n', '', cleaned)
            cleaned = re.sub(r'\n```$', '', cleaned)
        return json.loads(cleaned.strip())
    except json.JSONDecodeError:
        pass

    # Strategy 3: Find JSON object
    try:
        start_idx = response.find("{")
        end_idx = response.rfind("}") + 1
        if start_idx != -1 and end_idx > start_idx:
            json_str = response[start_idx:end_idx]
            return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    # All strategies failed
    logger.error(f"Failed to parse JSON from response after trying all strategies")
    logger.debug(f"Response was: {response[:200]}...")
    raise Exception(f"Invalid JSON in model response")


def get_embeddings(text: str) -> list[float]:
    """
    Generate text embeddings using Amazon Titan Embeddings model.

    Args:
        text: Text to embed

    Returns:
        List of embedding floats

    Raises:
        Exception: If embedding generation fails
    """
    body = {
        "inputText": text
    }

    try:
        response = bedrock_runtime.invoke_model(
            modelId=settings.aws.embedding_model_id,
            body=json.dumps(body),
            contentType="application/json",
            accept="application/json"
        )

        response_body = json.loads(response["body"].read())
        return response_body.get("embedding", [])

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Embedding generation failed: {error_message}")
        raise Exception(f"Embedding generation failed: {error_message}")

    except Exception as e:
        logger.error(f"Unexpected error generating embeddings: {str(e)}")
        raise
