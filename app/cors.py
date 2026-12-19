"""Explicit dashboard origins for the bearer-token API."""
import os
import re

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import AnyHttpUrl, ValidationError


def dashboard_origins(raw: str) -> list[str]:
    if not raw.strip():
        return []

    origins = []
    for item in raw.split(","):
        value = item.strip()
        # Only a scheme and authority. Do not silently discard paths or credentials.
        if not re.fullmatch(r"https?://[^/?#@*%\\\s]+/?", value, re.IGNORECASE):
            raise ValueError("DASHBOARD_ORIGINS requires exact HTTP or HTTPS origins")
        try:
            url = AnyHttpUrl(value)
        except ValidationError:
            raise ValueError("Invalid origin in DASHBOARD_ORIGINS") from None
        # Serialize hosts and default ports in the same form as a browser Origin.
        origin = str(url).removesuffix("/")
        if origin not in origins:
            origins.append(origin)
    return origins


def configure_dashboard_cors(app: FastAPI) -> None:
    origins = dashboard_origins(os.getenv("DASHBOARD_ORIGINS", ""))
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH"],
            allow_headers=["Authorization", "Content-Type"],
        )
