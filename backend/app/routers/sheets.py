from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SheetData, User
from app.db.session import get_session
from app.routers.auth import get_current_user, require_role
from app.services.google_sheets import append_row as gs_append
from app.services.google_sheets import read_sheet as gs_read
from app.services.google_sheets import update_row as gs_update

router = APIRouter(prefix="/sheets", tags=["sheets"])


@router.get("/data")
async def list_sheet_data(
    sheet_id: Optional[str] = Query(None),
    sheet_name: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    query = select(SheetData).order_by(SheetData.updated_at.desc())
    if sheet_id:
        query = query.where(SheetData.sheet_id == sheet_id)
    if sheet_name:
        query = query.where(SheetData.sheet_name == sheet_name)
    if user.role != "admin":
        query = query.where(SheetData.synced_at.isnot(None))
    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    rows = result.scalars().all()
    count_result = await session.execute(select(SheetData))
    total = len(count_result.scalars().all())
    return {
        "items": [
            {
                "id": str(r.id),
                "sheet_id": r.sheet_id,
                "sheet_name": r.sheet_name,
                "row_index": r.row_index,
                "data": r.data,
                "synced_at": r.synced_at.isoformat() if r.synced_at else None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/data")
async def create_sheet_data(
    sheet_id: str,
    sheet_name: str,
    data: dict[str, Any],
    row_index: int = 0,
    user: User = Depends(require_role("editor")),
    session: AsyncSession = Depends(get_session),
):
    if not row_index:
        existing = await session.execute(
            select(SheetData).where(
                SheetData.sheet_id == sheet_id,
                SheetData.sheet_name == sheet_name,
            ).order_by(SheetData.row_index.desc()).limit(1)
        )
        last = existing.scalar_one_or_none()
        row_index = (last.row_index + 1) if last else 1
    sheet_row = SheetData(
        sheet_id=sheet_id,
        sheet_name=sheet_name,
        row_index=row_index,
        data=data,
    )
    session.add(sheet_row)
    await session.flush()
    values = []
    if isinstance(data, dict):
        values = list(data.values())
    else:
        values = [data]
    try:
        await gs_append(sheet_name, values, spreadsheet_id=sheet_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Google Sheets sync failed: {e}")
    return {"id": str(sheet_row.id), "row_index": row_index, "message": "Row created"}


@router.put("/data/{row_id}")
async def update_sheet_data(
    row_id: str,
    data: dict[str, Any],
    user: User = Depends(require_role("editor")),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(select(SheetData).where(SheetData.id == row_id))
    sheet_row = result.scalar_one_or_none()
    if not sheet_row:
        raise HTTPException(status_code=404, detail="Row not found")
    sheet_row.data = data
    await session.flush()
    values = list(data.values()) if isinstance(data, dict) else [data]
    try:
        await gs_update(
            sheet_row.sheet_name or "",
            sheet_row.row_index,
            values,
            spreadsheet_id=sheet_row.sheet_id,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Google Sheets sync failed: {e}")
    return {"id": str(sheet_row.id), "message": "Row updated"}


@router.delete("/data/{row_id}")
async def delete_sheet_data(
    row_id: str,
    user: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(select(SheetData).where(SheetData.id == row_id))
    sheet_row = result.scalar_one_or_none()
    if not sheet_row:
        raise HTTPException(status_code=404, detail="Row not found")
    await session.execute(delete(SheetData).where(SheetData.id == row_id))
    return {"message": "Row deleted"}


@router.get("/sync/{sheet_name}")
async def sync_from_google(
    sheet_name: str,
    user: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    try:
        rows = await gs_read(sheet_name)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to read sheet: {e}")
    synced = 0
    for i, row in enumerate(rows):
        if i == 0:
            continue
        row_data = {str(k): v for k, v in enumerate(row)} if isinstance(row, list) else row
        existing = await session.execute(
            select(SheetData).where(
                SheetData.sheet_id == sheet_name,
                SheetData.row_index == i + 1,
            )
        )
        if existing.scalar_one_or_none():
            continue
        sheet_row = SheetData(
            sheet_id=sheet_name,
            row_index=i + 1,
            data=row_data,
            raw_row=row,
        )
        session.add(sheet_row)
        synced += 1
    await session.flush()
    return {"message": f"Synced {synced} new rows from {sheet_name}"}
