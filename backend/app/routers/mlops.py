import csv
import io
import json
import os
import tempfile
import uuid
from datetime import datetime
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ModelVersion, User
from app.db.session import get_session
from app.routers.auth import get_current_user, require_role

load_dotenv()

MODEL_STORAGE_PATH = os.getenv("MODEL_STORAGE_PATH", "./model_artifacts")
os.makedirs(MODEL_STORAGE_PATH, exist_ok=True)

router = APIRouter(prefix="/mlops", tags=["mlops"])


@router.post("/datasets/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    user: User = Depends(require_role("editor")),
):
    content = await file.read()
    dataset_id = str(uuid.uuid4())
    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename else "csv"
    filename = f"{dataset_id}.{ext}"
    filepath = os.path.join(MODEL_STORAGE_PATH, filename)
    with open(filepath, "wb") as f:
        f.write(content)
    if ext == "csv":
        try:
            df = pd.read_csv(io.BytesIO(content))
        except Exception:
            df = pd.DataFrame()
    else:
        df = pd.DataFrame()
    return {
        "dataset_id": dataset_id,
        "filename": filename,
        "rows": len(df),
        "columns": list(df.columns) if not df.empty else [],
        "file_size_bytes": len(content),
    }


@router.post("/train")
async def trigger_training(
    dataset_id: str,
    model_name: str,
    target_column: Optional[str] = None,
    hyperparameters: Optional[dict] = None,
    user: User = Depends(require_role("editor")),
    session: AsyncSession = Depends(get_session),
):
    from sklearn.metrics import accuracy_score, mean_squared_error
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import Pipeline

    filename = None
    for f in os.listdir(MODEL_STORAGE_PATH):
        if f.startswith(dataset_id):
            filename = f
            break
    if not filename:
        raise HTTPException(status_code=404, detail="Dataset not found")
    filepath = os.path.join(MODEL_STORAGE_PATH, filename)
    df = pd.read_csv(filepath)
    if target_column and target_column in df.columns:
        X = df.drop(columns=[target_column])
        y = df[target_column]
        X = X.select_dtypes(include=["number"])
    else:
        X = df.select_dtypes(include=["number"])
        y = None
    if X.empty:
        raise HTTPException(status_code=400, detail="No numeric features found in dataset")
    rows_before = len(df)
    X = X.dropna()
    rows_after = len(X)
    if rows_after == 0:
        raise HTTPException(status_code=400, detail="All rows dropped after cleaning")
    last_version = await session.execute(
        select(ModelVersion)
        .where(ModelVersion.name == model_name)
        .order_by(ModelVersion.created_at.desc())
        .limit(1)
    )
    prev = last_version.scalar_one_or_none()
    version_num = 1
    if prev:
        parts = prev.version.split(".")
        base = int(parts[0]) if parts else 0
        version_num = base + 1
    version_str = f"{version_num}.0.0"
    version = ModelVersion(
        name=model_name,
        version=version_str,
        status="training",
        artifact_path=filepath,
        created_by=user.id,
    )
    session.add(version)
    await session.flush()
    metrics = {
        "dataset_rows_original": rows_before,
        "dataset_rows_cleaned": rows_after,
        "features": list(X.columns),
        "hyperparameters": hyperparameters or {},
        "status": "completed",
        "accuracy": None,
    }
    if y is not None:
        try:
            from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
            from sklearn.preprocessing import StandardScaler

            if y.dtype in ("object", "bool", "category") or y.nunique() < 20:
                clf = Pipeline([
                    ("scaler", StandardScaler()),
                    ("model", RandomForestClassifier(n_estimators=100, random_state=42)),
                ])
                X_train, X_test, y_train, y_test = train_test_split(
                    X, y, test_size=0.2, random_state=42
                )
                clf.fit(X_train, y_train)
                y_pred = clf.predict(X_test)
                metrics["accuracy"] = round(accuracy_score(y_test, y_pred), 4)
                metrics["task"] = "classification"
            else:
                reg = Pipeline([
                    ("scaler", StandardScaler()),
                    ("model", RandomForestRegressor(n_estimators=100, random_state=42)),
                ])
                X_train, X_test, y_train, y_test = train_test_split(
                    X, y, test_size=0.2, random_state=42
                )
                reg.fit(X_train, y_train)
                y_pred = reg.predict(X_test)
                metrics["mse"] = round(mean_squared_error(y_test, y_pred), 4)
                metrics["task"] = "regression"
        except Exception as e:
            metrics["status"] = "failed"
            metrics["error"] = str(e)
    version.metrics = metrics
    version.status = metrics["status"]
    await session.flush()
    return {
        "version_id": str(version.id),
        "model_name": model_name,
        "version": version_str,
        "metrics": metrics,
    }


@router.get("/models")
async def list_model_versions(
    name: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    query = select(ModelVersion).order_by(ModelVersion.created_at.desc())
    if name:
        query = query.where(ModelVersion.name == name)
    if status:
        query = query.where(ModelVersion.status == status)
    result = await session.execute(query)
    versions = result.scalars().all()
    return [
        {
            "id": str(v.id),
            "name": v.name,
            "version": v.version,
            "description": v.description,
            "status": v.status,
            "metrics": v.metrics,
            "artifact_path": v.artifact_path,
            "created_at": v.created_at.isoformat() if v.created_at else None,
            "promoted_at": v.promoted_at.isoformat() if v.promoted_at else None,
        }
        for v in versions
    ]


@router.post("/models/{version_id}/promote")
async def promote_model(
    version_id: str,
    user: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(select(ModelVersion).where(ModelVersion.id == version_id))
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Model version not found")
    prev_promoted = await session.execute(
        select(ModelVersion).where(
            ModelVersion.name == version.name,
            ModelVersion.status == "production",
        )
    )
    for p in prev_promoted.scalars().all():
        p.status = "archived"
    version.status = "production"
    version.promoted_at = datetime.utcnow()
    await session.flush()
    return {
        "message": f"Model {version.name} v{version.version} promoted to production",
        "version_id": str(version.id),
    }


@router.post("/models/{version_id}/rollback")
async def rollback_model(
    version_id: str,
    user: User = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(select(ModelVersion).where(ModelVersion.id == version_id))
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Model version not found")
    current_prod = await session.execute(
        select(ModelVersion).where(
            ModelVersion.name == version.name,
            ModelVersion.status == "production",
        )
    )
    current = current_prod.scalar_one_or_none()
    if current:
        current.status = "archived"
    version.status = "production"
    version.promoted_at = datetime.utcnow()
    await session.flush()
    return {
        "message": f"Rolled back to {version.name} v{version.version}",
        "version_id": str(version.id),
    }


@router.get("/models/{version_id}/metrics")
async def get_model_metrics(
    version_id: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(select(ModelVersion).where(ModelVersion.id == version_id))
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Model version not found")
    return {
        "id": str(version.id),
        "name": version.name,
        "version": version.version,
        "metrics": version.metrics,
    }
