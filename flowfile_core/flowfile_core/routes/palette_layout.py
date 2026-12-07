"""The node palette's shared layout.

One arrangement for everyone on this install: the order of the palette's groups,
the order of the operators inside each group, and an operator moved out of the
group its node file declares. Every signed-in person reads it; only an admin
saves or clears it. A personal arrangement kept in the browser still wins over
this one, which is why the renderer calls the GET before it paints the palette.

Mounted under ``/system`` (no trailing slashes: the renderer matches these
byte-for-byte and a trailing slash would 307 and drop the PUT body in Docker).
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from flowfile_core.auth.jwt import get_current_active_user, get_current_admin_user
from flowfile_core.auth.models import User
from flowfile_core.database.connection import get_db
from flowfile_core.database.models import PaletteLayout

router = APIRouter()

ROW_ID = 1


class PaletteLayoutIn(BaseModel):
    """The arrangement as the renderer keeps it."""

    groupOrder: list[str] = Field(default_factory=list)
    nodeOrder: dict[str, list[str]] = Field(default_factory=dict)
    nodeGroup: dict[str, str] = Field(default_factory=dict)


class PaletteLayoutOut(BaseModel):
    layout: PaletteLayoutIn | None = None
    updated_at: str | None = None
    updated_by: str | None = None


def _row(db: Session) -> PaletteLayout | None:
    return db.query(PaletteLayout).filter(PaletteLayout.id == ROW_ID).first()


def _clean(payload: PaletteLayoutIn) -> PaletteLayoutIn:
    """Drop anything that is not a plain string, so a hand-written body cannot
    store a nested object the renderer would then misread."""
    return PaletteLayoutIn(
        groupOrder=[k for k in payload.groupOrder if isinstance(k, str)],
        nodeOrder={
            str(k): [v for v in vs if isinstance(v, str)]
            for k, vs in payload.nodeOrder.items()
            if isinstance(vs, list)
        },
        nodeGroup={str(k): v for k, v in payload.nodeGroup.items() if isinstance(v, str)},
    )


@router.get("/palette_layout", response_model=PaletteLayoutOut, summary="The shared palette layout")
def get_palette_layout(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> PaletteLayoutOut:
    """The saved arrangement, or nulls when nobody saved one."""
    row = _row(db)
    if row is None:
        return PaletteLayoutOut()
    try:
        parsed = json.loads(row.layout)
    except (TypeError, ValueError):
        return PaletteLayoutOut()
    return PaletteLayoutOut(
        layout=_clean(PaletteLayoutIn(**parsed)),
        updated_at=row.updated_at.isoformat() if row.updated_at else None,
        updated_by=str(row.updated_by) if row.updated_by is not None else None,
    )


@router.put("/palette_layout", response_model=PaletteLayoutOut, summary="Save the shared palette layout")
def put_palette_layout(
    payload: PaletteLayoutIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
) -> PaletteLayoutOut:
    """Save the arrangement for everyone (admin only)."""
    clean = _clean(payload)
    row = _row(db)
    if row is None:
        row = PaletteLayout(id=ROW_ID, layout="{}")
        db.add(row)
    row.layout = json.dumps(clean.model_dump(), ensure_ascii=False)
    row.updated_by = current_user.id
    db.commit()
    db.refresh(row)
    return PaletteLayoutOut(
        layout=clean,
        updated_at=row.updated_at.isoformat() if row.updated_at else None,
        updated_by=str(row.updated_by) if row.updated_by is not None else None,
    )


@router.delete("/palette_layout", status_code=204, summary="Forget the shared palette layout")
def delete_palette_layout(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
) -> None:
    """Back to the palette's built-in order for everyone (admin only)."""
    row = _row(db)
    if row is not None:
        db.delete(row)
        db.commit()
