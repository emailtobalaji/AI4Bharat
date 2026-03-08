"""
Amazon DynamoDB Client for session state management

Modern API (recommended):
    - DynamoDBSessionStore class for use with Orchestrator
    - UserStore class for user authentication

Legacy API (deprecated):
    - create_session(), get_session(), update_session() functions
    - save_family_graph(), save_eligibility_result(), save_roadmap()
    - These are maintained for backward compatibility with legacy agents
"""

import hashlib
import json
import logging
import secrets
import uuid
import warnings
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

import boto3
from botocore.exceptions import ClientError

from config.settings import settings

logger = logging.getLogger(__name__)

# Initialize DynamoDB client
dynamodb = boto3.resource("dynamodb", region_name=settings.aws.region)
table = dynamodb.Table(settings.aws.sessions_table)


class DecimalEncoder(json.JSONEncoder):
    """JSON encoder that handles Decimal types from DynamoDB."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            # Convert to int if it's a whole number, otherwise float
            if obj % 1 == 0:
                return int(obj)
            return float(obj)
        return super().default(obj)


def _convert_floats_to_decimal(obj: Any) -> Any:
    """Convert floats to Decimal for DynamoDB storage."""
    if isinstance(obj, float):
        return Decimal(str(obj))
    elif isinstance(obj, dict):
        return {k: _convert_floats_to_decimal(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_convert_floats_to_decimal(item) for item in obj]
    return obj


def _convert_decimal_to_float(obj: Any) -> Any:
    """Convert Decimal back to int or float when reading from DynamoDB."""
    if isinstance(obj, Decimal):
        # Convert to int if it's a whole number, otherwise float
        if obj % 1 == 0:
            return int(obj)
        return float(obj)
    elif isinstance(obj, dict):
        return {k: _convert_decimal_to_float(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_convert_decimal_to_float(item) for item in obj]
    return obj


def create_session(language: str = "hi") -> str:
    """
    DEPRECATED: Create a new session and return session ID.

    Use DynamoDBSessionStore with Orchestrator instead.

    Args:
        language: Session language (hi, mr, en)

    Returns:
        Unique session ID

    Raises:
        Exception: If session creation fails
    """
    warnings.warn(
        "create_session() is deprecated. Use DynamoDBSessionStore with Orchestrator instead.",
        DeprecationWarning,
        stacklevel=2
    )
    session_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat()
    ttl = int((datetime.utcnow() + timedelta(hours=settings.app.session_ttl_hours)).timestamp())

    item = {
        "session_id": session_id,
        "timestamp": timestamp,
        "agent": "supervisor",
        "status": "active",
        "language": language,
        "data": {
            "conversation_history": [],
            "current_stage": "intake"
        },
        "ttl": ttl
    }

    try:
        table.put_item(Item=item)
        logger.info(f"Created session: {session_id}")
        return session_id

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to create session: {error_message}")
        raise Exception(f"Failed to create session: {error_message}")


def get_session(session_id: str) -> Optional[dict]:
    """
    Get session data by ID.

    Args:
        session_id: Session identifier

    Returns:
        Session data dict or None if not found

    Raises:
        Exception: If read fails
    """
    try:
        # Get session by ID (table has session_id as HASH key only)
        response = table.get_item(Key={"session_id": session_id})

        if "Item" not in response:
            logger.warning(f"Session not found: {session_id}")
            return None

        return _convert_decimal_to_float(response["Item"])

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to get session: {error_message}")
        raise Exception(f"Failed to get session: {error_message}")


def update_session(session_id: str, agent: str, data: dict) -> None:
    """
    DEPRECATED: Update session with agent results.

    Use DynamoDBSessionStore.update_session() instead.

    Args:
        session_id: Session identifier
        agent: Agent name (intake, logic, strategist, doc_optimizer, output)
        data: Agent output data

    Raises:
        Exception: If update fails
    """
    warnings.warn(
        "update_session() is deprecated. Use DynamoDBSessionStore.update_session() instead.",
        DeprecationWarning,
        stacklevel=2
    )
    timestamp = datetime.utcnow().isoformat()
    ttl = int((datetime.utcnow() + timedelta(hours=settings.app.session_ttl_hours)).timestamp())

    # Get existing session to preserve conversation history
    existing = get_session(session_id)
    if not existing:
        raise Exception(f"Session not found: {session_id}")

    # Merge data
    existing_data = existing.get("data", {})
    merged_data = {**existing_data, **data}

    item = {
        "session_id": session_id,
        "timestamp": timestamp,
        "agent": agent,
        "status": existing.get("status", "active"),
        "language": existing.get("language", "hi"),
        "data": _convert_floats_to_decimal(merged_data),
        "ttl": ttl
    }

    try:
        table.put_item(Item=item)
        logger.info(f"Updated session {session_id} for agent {agent}")

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to update session: {error_message}")
        raise Exception(f"Failed to update session: {error_message}")


def save_family_graph(session_id: str, family_graph: Any) -> None:
    """
    Save family graph to session.

    Args:
        session_id: Session identifier
        family_graph: FamilyGraph model instance or dict

    Raises:
        Exception: If save fails
    """
    # Convert Pydantic model to dict if needed
    if hasattr(family_graph, "model_dump"):
        graph_dict = family_graph.model_dump()
    else:
        graph_dict = family_graph

    update_session(session_id, "intake", {
        "family_graph": graph_dict,
        "family_graph_complete": True,
        "current_stage": "logic"
    })
    logger.info(f"Saved family graph for session {session_id}")


def save_eligibility_result(session_id: str, result: Any) -> None:
    """
    Save eligibility result to session.

    Args:
        session_id: Session identifier
        result: EligibilityResult model instance or dict

    Raises:
        Exception: If save fails
    """
    # Convert Pydantic model to dict if needed
    if hasattr(result, "model_dump"):
        result_dict = result.model_dump()
    else:
        result_dict = result

    update_session(session_id, "logic", {
        "eligibility_result": result_dict,
        "current_stage": "strategist"
    })
    logger.info(f"Saved eligibility result for session {session_id}")


def save_roadmap(session_id: str, roadmap: Any) -> None:
    """
    Save roadmap to session.

    Args:
        session_id: Session identifier
        roadmap: Roadmap model instance or dict

    Raises:
        Exception: If save fails
    """
    # Convert Pydantic model to dict if needed
    if hasattr(roadmap, "model_dump"):
        roadmap_dict = roadmap.model_dump()
    else:
        roadmap_dict = roadmap

    update_session(session_id, "strategist", {
        "roadmap": roadmap_dict,
        "current_stage": "doc_optimizer"
    })
    logger.info(f"Saved roadmap for session {session_id}")


def get_session_history(session_id: str, limit: int = 50) -> list[dict]:
    """
    Get all session records (audit trail).

    Args:
        session_id: Session identifier
        limit: Maximum records to return

    Returns:
        List of session records sorted by timestamp

    Raises:
        Exception: If query fails
    """
    try:
        response = table.query(
            KeyConditionExpression="session_id = :sid",
            ExpressionAttributeValues={":sid": session_id},
            ScanIndexForward=True,  # Sort ascending by timestamp
            Limit=limit
        )

        items = response.get("Items", [])
        return [_convert_decimal_to_float(item) for item in items]

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to get session history: {error_message}")
        raise Exception(f"Failed to get session history: {error_message}")


def update_session_status(session_id: str, status: str, error_message: Optional[str] = None) -> None:
    """
    Update session status.

    Args:
        session_id: Session identifier
        status: New status (active, processing, complete, failed)
        error_message: Optional error message if status is failed

    Raises:
        Exception: If update fails
    """
    existing = get_session(session_id)
    if not existing:
        raise Exception(f"Session not found: {session_id}")

    timestamp = datetime.utcnow().isoformat()
    ttl = int((datetime.utcnow() + timedelta(hours=settings.app.session_ttl_hours)).timestamp())

    item = {
        "session_id": session_id,
        "timestamp": timestamp,
        "agent": existing.get("agent", "supervisor"),
        "status": status,
        "language": existing.get("language", "hi"),
        "data": _convert_floats_to_decimal(existing.get("data", {})),
        "ttl": ttl
    }

    if error_message:
        item["error_message"] = error_message

    try:
        table.put_item(Item=item)
        logger.info(f"Updated session {session_id} status to {status}")

    except ClientError as e:
        error_msg = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to update session status: {error_msg}")
        raise Exception(f"Failed to update session status: {error_msg}")


class DynamoDBSessionStore:
    """
    Modern session store implementation for the orchestrator (RECOMMENDED).

    Provides get_session and update_session methods that the orchestrator expects.
    Automatically handles legacy session format conversion for backward compatibility.

    Usage:
        session_store = DynamoDBSessionStore()
        orchestrator = create_orchestrator(session_store)
    """

    def __init__(self, table_name: str = None):
        """
        Initialize DynamoDB session store.

        Args:
            table_name: Optional table name override
        """
        self.table_name = table_name or settings.aws.sessions_table
        self._table = None

    @property
    def table(self):
        if self._table is None:
            dynamodb = boto3.resource("dynamodb", region_name=settings.aws.region)
            self._table = dynamodb.Table(self.table_name)
        return self._table

    def get_session(self, session_id: str) -> Optional[dict]:
        """
        Get session data by ID.

        Args:
            session_id: Session identifier

        Returns:
            Session data dict or None if not found
        """
        try:
            response = self.table.get_item(Key={"session_id": session_id})

            if "Item" not in response:
                logger.debug(f"Session not found: {session_id}")
                return None

            item = _convert_decimal_to_float(response["Item"])

            # Convert legacy format to new orchestrator format
            return self._normalize_session(item)

        except ClientError as e:
            error_message = e.response.get("Error", {}).get("Message", str(e))
            logger.error(f"Failed to get session: {error_message}")
            return None

    def update_session(self, session_id: str, session_data: dict) -> None:
        """
        Update session with new data.

        Args:
            session_id: Session identifier
            session_data: Full session data dict
        """
        timestamp = datetime.utcnow().isoformat()
        ttl = int((datetime.utcnow() + timedelta(hours=24)).timestamp())

        # Prepare item for DynamoDB
        item = {
            "session_id": session_id,
            "updated_at": timestamp,
            "ttl": ttl,
            **_convert_floats_to_decimal(session_data)
        }

        # Ensure session_id is set correctly
        item["session_id"] = session_id

        try:
            self.table.put_item(Item=item)
            logger.debug(f"Updated orchestrator session: {session_id}")

        except ClientError as e:
            error_message = e.response.get("Error", {}).get("Message", str(e))
            logger.error(f"Failed to update session: {error_message}")
            raise Exception(f"Failed to update session: {error_message}")

    def _normalize_session(self, item: dict) -> dict:
        """
        Normalize session data from legacy format to orchestrator format.

        Args:
            item: Raw DynamoDB item

        Returns:
            Normalized session data
        """
        # Check if already in new format
        if "profile" in item and "stage" in item:
            return item

        # Convert from legacy format
        data = item.get("data", {})

        normalized = {
            "session_id": item.get("session_id"),
            "stage": self._map_legacy_stage(data.get("intake_stage") or data.get("current_stage", "INTAKE")),
            "profile": {
                "location": {},
                "household": {},
                "family_members": [],
                "preferred_language": item.get("language", "hi")
            },
            "pending_fields": [],
            "asked_fields": [],
            "candidate_schemes": [],
            "eligible_schemes": [],
            "final_schemes": [],
            "total_benefit": 0,
            "documents_required": [],
            "explanation": None,
            "conversation_history": data.get("conversation_history", []),
            "created_at": item.get("created_at") or item.get("timestamp"),
            "updated_at": item.get("updated_at") or item.get("timestamp")
        }

        # Copy over any existing data
        if "partial_graph" in data:
            pg = data["partial_graph"]
            if "location" in pg:
                normalized["profile"]["location"] = pg["location"]
            if "household" in pg:
                normalized["profile"]["household"] = pg["household"]
            if "members" in pg:
                normalized["profile"]["family_members"] = pg["members"]

        if "family_graph" in data:
            fg = data["family_graph"]
            if isinstance(fg, dict):
                normalized["profile"]["location"] = fg.get("location", {})
                normalized["profile"]["household"] = fg.get("household", {})
                normalized["profile"]["family_members"] = fg.get("members", [])

        return normalized

    def _map_legacy_stage(self, stage: str) -> str:
        """Map legacy stage names to new orchestrator stages."""
        stage = (stage or "INTAKE").upper()
        mapping = {
            "GREETING": "INTAKE",
            "LOCATION": "INTAKE",
            "FAMILY_MEMBERS": "INTAKE",
            "MEMBER_DETAILS": "INTAKE",
            "HOUSEHOLD_INCOME": "INTAKE",
            "ASSETS": "INTAKE",
            "DOCUMENTS": "INTAKE",
            "CONFIRMATION": "INTAKE",
            "LOGIC": "ELIGIBILITY",
            "STRATEGIST": "STACKING",
            "DOC_OPTIMIZER": "DOCUMENT",
            "OUTPUT": "EXPLANATION",
        }
        return mapping.get(stage, stage)


class UserStore:
    """
    User store for authentication.

    Handles user registration, login, and token management using DynamoDB.
    Uses SHA-256 for password hashing (no external dependencies).
    """

    def __init__(self, table_name: str = None):
        """
        Initialize User store.

        Args:
            table_name: Optional table name override
        """
        self.table_name = table_name or settings.aws.users_table
        self._table = None

    @property
    def table(self):
        if self._table is None:
            dynamodb = boto3.resource("dynamodb", region_name=settings.aws.region)
            self._table = dynamodb.Table(self.table_name)
        return self._table

    def _hash_password(self, password: str, salt: str = None) -> tuple[str, str]:
        """
        Hash a password with salt using SHA-256.

        Args:
            password: Plain text password
            salt: Optional salt (generated if not provided)

        Returns:
            Tuple of (hashed_password, salt)
        """
        if salt is None:
            salt = secrets.token_hex(16)
        salted = f"{salt}{password}"
        hashed = hashlib.sha256(salted.encode()).hexdigest()
        return hashed, salt

    def _verify_password(self, password: str, hashed: str, salt: str) -> bool:
        """
        Verify a password against its hash.

        Args:
            password: Plain text password to verify
            hashed: Stored hash
            salt: Stored salt

        Returns:
            True if password matches
        """
        computed_hash, _ = self._hash_password(password, salt)
        return secrets.compare_digest(computed_hash, hashed)

    def _generate_token(self) -> str:
        """Generate a secure random token."""
        return secrets.token_urlsafe(32)

    def create_user(self, email: str, password: str, name: str, phone: str = None) -> Optional[dict]:
        """
        Create a new user.

        Args:
            email: User email (unique identifier)
            password: Plain text password (will be hashed)
            name: User's display name
            phone: Optional phone number

        Returns:
            User dict (without password) or None if user already exists
        """
        # Check if user already exists
        existing = self.get_user_by_email(email)
        if existing:
            logger.warning(f"User already exists: {email}")
            return None

        # Hash password
        password_hash, salt = self._hash_password(password)

        # Create user record
        user_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat()

        user = {
            "user_id": user_id,
            "email": email.lower().strip(),
            "name": name.strip(),
            "phone": phone,
            "password_hash": password_hash,
            "salt": salt,
            "created_at": timestamp,
            "updated_at": timestamp,
            "is_active": True,
        }

        try:
            self.table.put_item(
                Item=user,
                ConditionExpression="attribute_not_exists(email)"
            )
            logger.info(f"Created user: {email}")

            # Return user without sensitive fields
            return {
                "user_id": user_id,
                "email": user["email"],
                "name": user["name"],
                "phone": user["phone"],
                "created_at": timestamp,
            }

        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                logger.warning(f"User already exists: {email}")
                return None
            error_message = e.response.get("Error", {}).get("Message", str(e))
            logger.error(f"Failed to create user: {error_message}")
            raise Exception(f"Failed to create user: {error_message}")

    def get_user_by_email(self, email: str) -> Optional[dict]:
        """
        Get user by email.

        Args:
            email: User email

        Returns:
            User dict or None if not found
        """
        try:
            # Query using GSI on email
            response = self.table.query(
                IndexName="email-index",
                KeyConditionExpression="email = :email",
                ExpressionAttributeValues={":email": email.lower().strip()}
            )

            items = response.get("Items", [])
            if not items:
                return None

            return _convert_decimal_to_float(items[0])

        except ClientError as e:
            # If GSI doesn't exist, fall back to scan (less efficient)
            if "ResourceNotFoundException" in str(e) or "ValidationException" in str(e):
                return self._get_user_by_email_scan(email)
            error_message = e.response.get("Error", {}).get("Message", str(e))
            logger.error(f"Failed to get user: {error_message}")
            return None

    def _get_user_by_email_scan(self, email: str) -> Optional[dict]:
        """Fallback method to get user by email using scan."""
        try:
            response = self.table.scan(
                FilterExpression="email = :email",
                ExpressionAttributeValues={":email": email.lower().strip()}
            )
            items = response.get("Items", [])
            if not items:
                return None
            return _convert_decimal_to_float(items[0])
        except ClientError as e:
            logger.error(f"Failed to scan for user: {e}")
            return None

    def authenticate(self, email: str, password: str) -> Optional[dict]:
        """
        Authenticate user and return token.

        Args:
            email: User email
            password: Plain text password

        Returns:
            Dict with user info and token, or None if authentication fails
        """
        user = self.get_user_by_email(email)
        if not user:
            logger.warning(f"User not found: {email}")
            return None

        if not user.get("is_active", True):
            logger.warning(f"User is inactive: {email}")
            return None

        # Verify password
        if not self._verify_password(password, user["password_hash"], user["salt"]):
            logger.warning(f"Invalid password for: {email}")
            return None

        # Generate token
        token = self._generate_token()
        token_expiry = (datetime.utcnow() + timedelta(days=7)).isoformat()

        # Store token in user record
        try:
            self.table.update_item(
                Key={"user_id": user["user_id"]},
                UpdateExpression="SET auth_token = :token, token_expiry = :expiry, last_login = :login",
                ExpressionAttributeValues={
                    ":token": token,
                    ":expiry": token_expiry,
                    ":login": datetime.utcnow().isoformat()
                }
            )
        except ClientError as e:
            logger.error(f"Failed to update token: {e}")
            # Continue anyway - user is authenticated

        logger.info(f"User authenticated: {email}")

        return {
            "user_id": user["user_id"],
            "email": user["email"],
            "name": user["name"],
            "phone": user.get("phone"),
            "token": token,
            "token_expiry": token_expiry,
        }

    def get_user_by_token(self, token: str) -> Optional[dict]:
        """
        Get user by auth token.

        Args:
            token: Authentication token

        Returns:
            User dict or None if invalid/expired
        """
        try:
            response = self.table.scan(
                FilterExpression="auth_token = :token",
                ExpressionAttributeValues={":token": token}
            )

            items = response.get("Items", [])
            if not items:
                return None

            user = _convert_decimal_to_float(items[0])

            # Check token expiry
            expiry = user.get("token_expiry")
            if expiry:
                expiry_dt = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
                if datetime.utcnow() > expiry_dt.replace(tzinfo=None):
                    logger.warning("Token expired")
                    return None

            # Return user without sensitive fields
            return {
                "user_id": user["user_id"],
                "email": user["email"],
                "name": user["name"],
                "phone": user.get("phone"),
            }

        except ClientError as e:
            logger.error(f"Failed to get user by token: {e}")
            return None

    def logout(self, token: str) -> bool:
        """
        Invalidate a user's token.

        Args:
            token: Token to invalidate

        Returns:
            True if successful
        """
        user = self.get_user_by_token(token)
        if not user:
            return False

        try:
            self.table.update_item(
                Key={"user_id": user["user_id"]},
                UpdateExpression="REMOVE auth_token, token_expiry"
            )
            logger.info(f"User logged out: {user.get('email') or user.get('user_id')}")
            return True

        except ClientError as e:
            logger.error(f"Failed to logout: {e}")
            return False

    def get_or_create_by_aadhaar(self, aadhaar: str) -> Optional[dict]:
        """
        Get user by Aadhaar or create new one.

        This is used for Aadhaar-based OTP authentication.

        Args:
            aadhaar: 12-digit Aadhaar number

        Returns:
            Dict with user info and token, or None on failure
        """
        # First, try to find existing user by Aadhaar
        existing_user = self._get_user_by_aadhaar(aadhaar)

        if existing_user:
            # User exists, generate new token
            return self._generate_auth_for_user(existing_user)

        # Create new user with Aadhaar
        user_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat()
        masked_aadhaar = f"XXXX-XXXX-{aadhaar[-4:]}"

        user = {
            "user_id": user_id,
            "aadhaar_hash": self._hash_aadhaar(aadhaar),
            "aadhaar_masked": masked_aadhaar,
            "name": f"User {aadhaar[-4:]}",  # Default name from last 4 digits
            "created_at": timestamp,
            "updated_at": timestamp,
            "is_active": True,
            "auth_method": "aadhaar",
        }

        try:
            self.table.put_item(Item=user)
            logger.info(f"Created user via Aadhaar: {masked_aadhaar}")

            # Generate token for new user
            return self._generate_auth_for_user(user)

        except ClientError as e:
            error_message = e.response.get("Error", {}).get("Message", str(e))
            logger.error(f"Failed to create user by Aadhaar: {error_message}")
            return None

    def _hash_aadhaar(self, aadhaar: str) -> str:
        """Hash Aadhaar number for secure storage."""
        # Use SHA-256 with a fixed salt for Aadhaar lookup
        salted = f"aadhaar_salt_{aadhaar}"
        return hashlib.sha256(salted.encode()).hexdigest()

    def _get_user_by_aadhaar(self, aadhaar: str) -> Optional[dict]:
        """Get user by Aadhaar hash."""
        aadhaar_hash = self._hash_aadhaar(aadhaar)

        try:
            response = self.table.scan(
                FilterExpression="aadhaar_hash = :hash",
                ExpressionAttributeValues={":hash": aadhaar_hash}
            )
            items = response.get("Items", [])
            if not items:
                return None
            return _convert_decimal_to_float(items[0])
        except ClientError as e:
            logger.error(f"Failed to get user by Aadhaar: {e}")
            return None

    def _generate_auth_for_user(self, user: dict) -> Optional[dict]:
        """Generate auth token for user and return auth response."""
        token = self._generate_token()
        token_expiry = (datetime.utcnow() + timedelta(days=7)).isoformat()

        try:
            self.table.update_item(
                Key={"user_id": user["user_id"]},
                UpdateExpression="SET auth_token = :token, token_expiry = :expiry, last_login = :login",
                ExpressionAttributeValues={
                    ":token": token,
                    ":expiry": token_expiry,
                    ":login": datetime.utcnow().isoformat()
                }
            )
        except ClientError as e:
            logger.error(f"Failed to update token: {e}")
            # Continue anyway

        return {
            "user_id": user["user_id"],
            "email": user.get("email"),
            "aadhaar_masked": user.get("aadhaar_masked"),
            "name": user["name"],
            "phone": user.get("phone"),
            "token": token,
            "token_expiry": token_expiry,
        }


def save_document_upload(
    session_id: str,
    doc_type: str,
    s3_keys: list[str],
    file_details: list[dict]
) -> dict:
    """
    Store document upload metadata in the session.

    Args:
        session_id: Session identifier
        doc_type: Document type (e.g., "aadhaar", "ration_card")
        s3_keys: List of S3 keys where files were uploaded
        file_details: List of file detail dicts with original_name, size, etc.

    Returns:
        Updated document metadata

    Raises:
        Exception: If update fails
    """
    timestamp = datetime.utcnow().isoformat()

    # Get existing session
    existing = get_session(session_id)
    if not existing:
        raise Exception(f"Session not found: {session_id}")

    # Get existing uploaded_documents or create new
    uploaded_docs = existing.get("data", {}).get("uploaded_documents", {})
    if not uploaded_docs:
        uploaded_docs = existing.get("uploaded_documents", {})

    # Add or update document type
    uploaded_docs[doc_type] = {
        "s3_keys": s3_keys,
        "files": file_details,
        "uploaded_at": timestamp,
        "status": "uploaded"
    }

    # Update session with document metadata
    try:
        table.update_item(
            Key={"session_id": session_id},
            UpdateExpression="SET uploaded_documents = :docs, updated_at = :updated",
            ExpressionAttributeValues={
                ":docs": _convert_floats_to_decimal(uploaded_docs),
                ":updated": timestamp
            }
        )
        logger.info(f"Saved document upload for {doc_type} in session {session_id}")

        return uploaded_docs[doc_type]

    except ClientError as e:
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(f"Failed to save document upload: {error_message}")
        raise Exception(f"Failed to save document upload: {error_message}")


def get_uploaded_documents(session_id: str) -> dict:
    """
    Get all uploaded documents for a session.

    Args:
        session_id: Session identifier

    Returns:
        Dict of document type to upload metadata
    """
    existing = get_session(session_id)
    if not existing:
        return {}

    # Check both possible locations for backward compatibility
    uploaded_docs = existing.get("uploaded_documents", {})
    if not uploaded_docs:
        uploaded_docs = existing.get("data", {}).get("uploaded_documents", {})

    return _convert_decimal_to_float(uploaded_docs)
