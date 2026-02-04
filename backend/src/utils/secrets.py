"""
Secret management utilities for secure handling of sensitive credentials.

This module provides secure loading, validation, and access to secrets such as:
- API keys (HuggingFace, OpenAI, etc.)
- Database credentials
- Service tokens
- Encryption keys

Supports multiple backends:
- Environment variables (development)
- .env files (development)
- AWS Secrets Manager (production)
- Azure Key Vault (production)
- HashiCorp Vault (production)
"""

import os
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional

from ..utils.logging_config import get_logger, get_security_logger

logger = get_logger(__name__)
security_logger = get_security_logger()


class SecretType(Enum):
    """Types of secrets with validation rules."""

    API_KEY = "api_key"
    TOKEN = "token"
    PASSWORD = "password"
    DATABASE_URL = "database_url"
    ENCRYPTION_KEY = "encryption_key"
    PRIVATE_KEY = "private_key"
    CERTIFICATE = "certificate"


@dataclass
class SecretMetadata:
    """Metadata about a secret."""

    name: str
    secret_type: SecretType
    required: bool = False
    min_length: Optional[int] = None
    pattern: Optional[str] = None
    description: str = ""
    masked_value: Optional[str] = None


class SecretValidationError(Exception):
    """Raised when secret validation fails."""

    pass


class SecretsManager:
    """
    Centralized secret management with validation and secure access.

    Features:
    - Automatic validation of secret formats
    - Masking of secrets in logs
    - Required secret enforcement
    - Multiple backend support
    - Rotation tracking

    Usage:
        secrets = SecretsManager()
        hf_token = secrets.get_secret("HF_TOKEN", required=True)
    """

    def __init__(self, backend: str = "env"):
        """
        Initialize secrets manager.

        Args:
            backend: Secret backend ('env', 'aws', 'azure', 'vault')
        """
        self.backend = backend
        self._secrets_cache: Dict[str, str] = {}
        self._metadata: Dict[str, SecretMetadata] = {}
        self._validation_errors: List[str] = []

        # Register known secrets
        self._register_secrets()

    def _register_secrets(self):
        """Register all secrets with their metadata."""

        # LLM Provider Tokens
        self.register_secret(
            name="HF_TOKEN",
            secret_type=SecretType.TOKEN,
            required=False,
            min_length=20,
            pattern=r"^hf_[A-Za-z0-9]{20,}$",
            description="HuggingFace API token for model inference",
        )

        self.register_secret(
            name="OPENAI_API_KEY",
            secret_type=SecretType.API_KEY,
            required=False,
            min_length=20,
            pattern=r"^sk-[A-Za-z0-9]{32,}$",
            description="OpenAI API key for GPT models",
        )

        self.register_secret(
            name="ANTHROPIC_API_KEY",
            secret_type=SecretType.API_KEY,
            required=False,
            min_length=20,
            pattern=r"^sk-ant-[A-Za-z0-9\-_]{20,}$",
            description="Anthropic API key for Claude models",
        )

        # API Authentication
        self.register_secret(
            name="API_KEYS",
            secret_type=SecretType.API_KEY,
            required=False,
            description="Comma-separated list of valid API keys for authentication",
        )

        # Database Credentials
        self.register_secret(
            name="DATABASE_URL",
            secret_type=SecretType.DATABASE_URL,
            required=False,
            pattern=r"^postgresql://.*",
            description="PostgreSQL database connection string",
        )

        self.register_secret(
            name="REDIS_URL",
            secret_type=SecretType.DATABASE_URL,
            required=False,
            pattern=r"^redis://.*",
            description="Redis connection string for caching",
        )

        # Encryption & Security
        self.register_secret(
            name="SECRET_KEY",
            secret_type=SecretType.ENCRYPTION_KEY,
            required=False,
            min_length=32,
            description="Application secret key for session encryption",
        )

        self.register_secret(
            name="JWT_SECRET",
            secret_type=SecretType.ENCRYPTION_KEY,
            required=False,
            min_length=32,
            description="JWT signing secret",
        )

    def register_secret(
        self,
        name: str,
        secret_type: SecretType,
        required: bool = False,
        min_length: Optional[int] = None,
        pattern: Optional[str] = None,
        description: str = "",
    ):
        """
        Register a secret with validation rules.

        Args:
            name: Environment variable name
            secret_type: Type of secret
            required: Whether secret is required
            min_length: Minimum length requirement
            pattern: Regex pattern for validation
            description: Human-readable description
        """
        self._metadata[name] = SecretMetadata(
            name=name,
            secret_type=secret_type,
            required=required,
            min_length=min_length,
            pattern=pattern,
            description=description,
        )

    def get_secret(
        self,
        name: str,
        default: Optional[str] = None,
        required: Optional[bool] = None,
    ) -> Optional[str]:
        """
        Get a secret value with validation.

        Args:
            name: Secret name (environment variable)
            default: Default value if not found
            required: Override registered required setting

        Returns:
            Secret value or default

        Raises:
            SecretValidationError: If required secret is missing or invalid
        """
        # Check cache first
        if name in self._secrets_cache:
            return self._secrets_cache[name]

        # Load from backend
        value = self._load_from_backend(name)

        # Use default if not found
        if value is None:
            value = default

        # Get metadata
        metadata = self._metadata.get(name)
        is_required = required if required is not None else (metadata.required if metadata else False)

        # Validate
        if metadata:
            try:
                self._validate_secret(name, value, metadata, is_required)
            except SecretValidationError as e:
                if is_required:
                    security_logger.error(f"Secret validation failed for {name}: {e}")
                    raise
                else:
                    logger.warning(f"Optional secret {name} validation failed: {e}")
                    return default

        # Cache if valid
        if value:
            self._secrets_cache[name] = value
            if metadata:
                metadata.masked_value = self._mask_secret(value)

        return value

    def _load_from_backend(self, name: str) -> Optional[str]:
        """
        Load secret from configured backend.

        Args:
            name: Secret name

        Returns:
            Secret value or None
        """
        if self.backend == "env":
            return os.getenv(name)

        elif self.backend == "aws":
            # AWS Secrets Manager integration
            try:
                import boto3
                from botocore.exceptions import ClientError

                session = boto3.session.Session()
                client = session.client(service_name="secretsmanager")

                try:
                    response = client.get_secret_value(SecretId=name)
                    return response.get("SecretString")
                except ClientError as e:
                    logger.warning(f"Failed to load secret {name} from AWS: {e}")
                    return None
            except ImportError:
                logger.error("boto3 not installed for AWS Secrets Manager")
                return None

        elif self.backend == "azure":
            # Azure Key Vault integration
            try:
                from azure.keyvault.secrets import SecretClient
                from azure.identity import DefaultAzureCredential

                vault_url = os.getenv("AZURE_KEYVAULT_URL")
                if not vault_url:
                    logger.error("AZURE_KEYVAULT_URL not set")
                    return None

                credential = DefaultAzureCredential()
                client = SecretClient(vault_url=vault_url, credential=credential)

                try:
                    secret = client.get_secret(name)
                    return secret.value
                except Exception as e:
                    logger.warning(f"Failed to load secret {name} from Azure: {e}")
                    return None
            except ImportError:
                logger.error("azure-keyvault-secrets not installed")
                return None

        elif self.backend == "vault":
            # HashiCorp Vault integration
            try:
                import hvac

                vault_url = os.getenv("VAULT_ADDR", "http://localhost:8200")
                vault_token = os.getenv("VAULT_TOKEN")

                if not vault_token:
                    logger.error("VAULT_TOKEN not set")
                    return None

                client = hvac.Client(url=vault_url, token=vault_token)

                try:
                    secret_path = os.getenv("VAULT_SECRET_PATH", "secret/data/wraith")
                    response = client.secrets.kv.v2.read_secret_version(path=secret_path)
                    return response["data"]["data"].get(name)
                except Exception as e:
                    logger.warning(f"Failed to load secret {name} from Vault: {e}")
                    return None
            except ImportError:
                logger.error("hvac not installed for HashiCorp Vault")
                return None

        else:
            logger.error(f"Unknown secret backend: {self.backend}")
            return None

    def _validate_secret(
        self,
        name: str,
        value: Optional[str],
        metadata: SecretMetadata,
        is_required: bool,
    ):
        """
        Validate a secret against its metadata.

        Args:
            name: Secret name
            value: Secret value
            metadata: Secret metadata
            is_required: Whether secret is required

        Raises:
            SecretValidationError: If validation fails
        """
        # Check required
        if is_required and not value:
            raise SecretValidationError(f"Required secret '{name}' is not set")

        # Skip validation if empty and not required
        if not value:
            return

        # Check minimum length
        if metadata.min_length and len(value) < metadata.min_length:
            raise SecretValidationError(
                f"Secret '{name}' is too short (minimum {metadata.min_length} characters)"
            )

        # Check pattern
        if metadata.pattern:
            if not re.match(metadata.pattern, value):
                raise SecretValidationError(
                    f"Secret '{name}' does not match expected format"
                )

        # Type-specific validations
        if metadata.secret_type == SecretType.DATABASE_URL:
            if "password" in value and "@" in value:
                # Check for weak passwords in connection strings
                password_match = re.search(r"://[^:]+:([^@]+)@", value)
                if password_match:
                    password = password_match.group(1)
                    if len(password) < 12:
                        logger.warning(
                            f"Database password in {name} is shorter than 12 characters"
                        )

    def _mask_secret(self, value: str) -> str:
        """
        Mask a secret for logging.

        Args:
            value: Secret value

        Returns:
            Masked value (e.g., "hf_abc...xyz")
        """
        if not value or len(value) < 8:
            return "***"

        return f"{value[:4]}...{value[-4:]}"

    def validate_all(self) -> bool:
        """
        Validate all registered secrets.

        Returns:
            True if all required secrets are valid

        Logs warnings for invalid optional secrets.
        """
        self._validation_errors.clear()
        all_valid = True

        for name, metadata in self._metadata.items():
            try:
                value = self.get_secret(name, required=metadata.required)
                if metadata.required and not value:
                    self._validation_errors.append(f"Required secret '{name}' is missing")
                    all_valid = False
            except SecretValidationError as e:
                self._validation_errors.append(str(e))
                if metadata.required:
                    all_valid = False

        if self._validation_errors:
            if all_valid:
                logger.warning(f"Secret validation warnings: {self._validation_errors}")
            else:
                security_logger.error(f"Secret validation errors: {self._validation_errors}")

        return all_valid

    def get_validation_errors(self) -> List[str]:
        """Get list of validation errors from last validate_all() call."""
        return self._validation_errors.copy()

    def get_secret_metadata(self) -> Dict[str, SecretMetadata]:
        """
        Get metadata for all registered secrets.

        Returns:
            Dictionary of secret name to metadata
        """
        return self._metadata.copy()

    def list_secrets(self, include_values: bool = False) -> Dict[str, Any]:
        """
        List all registered secrets and their status.

        Args:
            include_values: If True, include masked values (for debugging)

        Returns:
            Dictionary with secret information
        """
        result = {}

        for name, metadata in self._metadata.items():
            value = self.get_secret(name)
            result[name] = {
                "type": metadata.secret_type.value,
                "required": metadata.required,
                "description": metadata.description,
                "is_set": value is not None,
                "masked_value": metadata.masked_value if include_values and value else None,
            }

        return result

    def rotate_secret(self, name: str, new_value: str):
        """
        Rotate a secret (update to new value).

        Args:
            name: Secret name
            new_value: New secret value

        Note: Only updates cache. Backend rotation depends on backend type.
        """
        metadata = self._metadata.get(name)

        if metadata:
            # Validate new value
            self._validate_secret(name, new_value, metadata, metadata.required)

        # Update cache
        self._secrets_cache[name] = new_value

        if metadata:
            metadata.masked_value = self._mask_secret(new_value)

        security_logger.info(f"Secret '{name}' rotated successfully")

    def clear_cache(self):
        """Clear the secrets cache (force reload on next access)."""
        self._secrets_cache.clear()
        logger.debug("Secrets cache cleared")


# Global instance
_secrets_manager: Optional[SecretsManager] = None


def get_secrets_manager() -> SecretsManager:
    """
    Get the global secrets manager instance.

    Returns:
        SecretsManager instance
    """
    global _secrets_manager

    if _secrets_manager is None:
        backend = os.getenv("SECRETS_BACKEND", "env")
        _secrets_manager = SecretsManager(backend=backend)

        # Validate on first access
        if not _secrets_manager.validate_all():
            errors = _secrets_manager.get_validation_errors()
            logger.warning(f"Secret validation issues found: {errors}")

    return _secrets_manager


def get_secret(name: str, default: Optional[str] = None, required: bool = False) -> Optional[str]:
    """
    Convenience function to get a secret.

    Args:
        name: Secret name
        default: Default value
        required: Whether secret is required

    Returns:
        Secret value or default
    """
    manager = get_secrets_manager()
    return manager.get_secret(name, default=default, required=required)
