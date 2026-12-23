"""Runtime flags the renderer reads once at boot.

These decide what the shell *offers*, not what a user may do — the routes behind
each entry keep their own authorization. Public on purpose: the values carry no
secret, and a boot-time read that can answer 401 would trip the renderer's
"session expired" handling before a session exists.

Read per call so an operator can flip a value by restarting nothing but the
process the env var lands in. ``flowfile_core.configs.settings`` holds the
defaults; see ``docs`` for ``FLOWFILE_SHARE_LINKS`` and
``FLOWFILE_DEFAULT_EMAIL_DOMAIN``.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field
from pydantic import ConfigDict as _ConfigDict

from flowfile_core.configs import settings

router = APIRouter()


class UiConfig(BaseModel):
    """What the renderer needs before it can paint its shell."""

    model_config = _ConfigDict(protected_namespaces=())

    share_links: bool = Field(
        ..., description="Whether the designer offers 'share link' / 'copy link'."
    )
    default_email_domain: str = Field(
        ...,
        description="Domain appended to a username when an account is created without an email.",
    )


@router.get("/ui_config", response_model=UiConfig, tags=["system"])
def get_ui_config() -> UiConfig:
    """The flags this install runs with."""
    return UiConfig(
        share_links=bool(settings.FLOWFILE_SHARE_LINKS),
        default_email_domain=settings.default_email_domain(),
    )
