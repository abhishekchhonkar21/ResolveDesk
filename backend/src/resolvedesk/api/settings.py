"""Validated settings for the local and same-origin HTTPS API."""

import os
import re
from typing import Annotated

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, SecretStr, field_validator

LOOPBACK_HOSTS = {"127.0.0.1", "[::1]", "localhost"}
ORIGIN = re.compile(
    r"https?://(?:[a-z0-9-]+(?:\.[a-z0-9-]+)*\.?|\[[0-9a-f:.]+\])(?::[0-9]{1,5})?",
    re.IGNORECASE | re.ASCII,
)


class Settings(BaseModel):
    """API origin, MongoDB connection, and timeout in milliseconds."""

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    origin: str = "http://127.0.0.1:8000"
    mongo_uri: SecretStr = SecretStr(
        "mongodb://127.0.0.1:27047/?replicaSet=rs0&directConnection=true"
    )
    mongo_database: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")] = "resolvedesk_demo"
    mongo_timeout_ms: Annotated[int, Field(ge=100, le=10_000)] = 1500

    @field_validator("origin")
    @classmethod
    def validate_origin(cls, value: str) -> str:
        """Canonicalise the browser origin with HTTP available only on loopback."""
        if ORIGIN.fullmatch(value) is None:
            raise ValueError("Use an exact HTTPS origin or a loopback HTTP origin")
        uri = AnyHttpUrl(value)
        if uri.port == 0 or (uri.scheme == "http" and uri.host not in LOOPBACK_HOSTS):
            raise ValueError("Use an exact HTTPS origin or a loopback HTTP origin")
        default_port = 443 if uri.scheme == "https" else 80
        port = "" if uri.port in (None, default_port) else f":{uri.port}"
        return f"{uri.scheme}://{uri.host}{port}"

    @field_validator("mongo_uri")
    @classmethod
    def validate_mongo_scheme(cls, value: SecretStr) -> SecretStr:
        """Require a MongoDB URI, with driver grammar validated at startup."""
        if not value.get_secret_value().startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("Invalid MongoDB URI scheme")
        return value

    @property
    def secure_cookie(self) -> bool:
        """Use Secure cookies on HTTPS."""
        return self.origin.startswith("https://")

    @classmethod
    def from_environment(cls) -> "Settings":
        """Load the supported RESOLVEDESK_ settings from the environment."""
        return cls.model_validate(
            {
                field: os.environ[f"RESOLVEDESK_{field.upper()}"]
                for field in cls.model_fields
                if f"RESOLVEDESK_{field.upper()}" in os.environ
            }
        )
