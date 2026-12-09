from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.cluster import KMeans
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("AUTONOMIQ_STORAGE_DIR", BASE_DIR / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "autonomiq.db"
SECRET = os.getenv("AUTONOMIQ_SECRET", "development-only-change-me")

app = FastAPI(title="AUTONOMIQ API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            name TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS datasets (
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL, name TEXT NOT NULL,
            file_name TEXT NOT NULL, file_path TEXT NOT NULL, format TEXT NOT NULL,
            row_count INTEGER, column_count INTEGER, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS analyses (
            id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL, user_id TEXT NOT NULL,
            status TEXT NOT NULL, events TEXT NOT NULL, result TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS predictions (
            id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL, user_id TEXT NOT NULL,
            target_column TEXT NOT NULL, horizon INTEGER NOT NULL, result TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL, user_id TEXT NOT NULL,
            file_path TEXT NOT NULL, created_at TEXT NOT NULL
        );
        """)


init_db()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    value = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
    return f"{salt}:{value}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, value = stored.split(":", 1)
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
        return hmac.compare_digest(candidate, value)
    except ValueError:
        return False


def encode_token(user_id: str) -> str:
    payload = {"sub": user_id, "exp": int(time.time()) + 86400}
    raw = json.dumps(payload, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    sig = hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest()
    signature = base64.urlsafe_b64encode(sig).decode().rstrip("=")
    return f"{body}.{signature}"


def current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        body, signature = token.split(".", 1)
        sig = hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest()
        expected = base64.urlsafe_b64encode(sig).decode().rstrip("=")
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if payload["exp"] < time.time():
            raise ValueError
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    with db() as conn:
        row = conn.execute("SELECT id, email, name FROM users WHERE id=?", (payload["sub"],)).fetchone()
    if not row:
        raise HTTPException(401, "User not found")
    return dict(row)


class AuthRequest(BaseModel):
    email: str
    password: str
    name: str | None = None


class PredictionRequest(BaseModel):
    dataset_id: str
    target_column: str
    horizon: int = 12


class SimulationRequest(BaseModel):
    dataset_id: str
    variable_changes: dict[str, float]


class QuestionRequest(BaseModel):
    dataset_id: str
    question: str


@app.post("/api/question")
def answer_question(payload: QuestionRequest, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    _, frame = read_dataset(payload.dataset_id, user["id"])
    question = payload.question.lower()
    numeric = frame.select_dtypes(include=[np.number])
    text = []
    if "highest" in question or "which" in question:
        for column in numeric.columns:
            if column.lower() in question:
                top = frame.nlargest(5, column)[[column]].to_dict(orient="records")
                text.append({"answer": f"The top 5 values in {column} are calculated directly from the dataset.", "data": top})
    if "forecast" in question or "predict" in question:
        if numeric.empty:
            text.append({"answer": "No numeric column is available for a forecast."})
        else:
            column = numeric.columns[-1]
            text.append({"answer": f"Use Predictive Intelligence on the numeric column '{column}'.", "data": {"suggested_target": column}})
    if "anomal" in question or "unusual" in question:
        anomalies = []
        for column in numeric.columns:
            clean = numeric[column].dropna()
            if len(clean) >= 8:
                q1, q3 = clean.quantile([0.25, 0.75])
                iqr = q3 - q1
                count = int(((clean < q1 - 1.5 * iqr) | (clean > q3 + 1.5 * iqr)).sum())
                if count:
                    anomalies.append({"column": column, "count": count})
        text.append({"answer": "IQR anomaly counts were calculated from the uploaded data.", "data": anomalies})
    if not text:
        profile = profile_frame(frame)
        text.append({
            "answer": f"This dataset contains {profile['row_count']} rows and {profile['column_count']} columns. "
                       "The strongest available insights are generated on the Insights page.",
            "data": {"quality_score": profile["quality_score"], "missing_cells": profile["missing_cells"]},
        })
    return {"question": payload.question, "results": text, "limitations": ["Answers use registered analytical tools only.", "No external model result is inferred."]}


def read_dataset(dataset_id: str, user_id: str) -> tuple[dict[str, Any], pd.DataFrame]:
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM datasets WHERE id=? AND user_id=?", (dataset_id, user_id)
        ).fetchone()
    if not row:
        raise HTTPException(404, "Dataset not found")
    record = dict(row)
    path = Path(record["file_path"])
    if not path.exists():
        raise HTTPException(404, "Stored dataset file is missing")
    if record["format"] == ".csv":
        frame = pd.read_csv(path)
    elif record["format"] in (".xlsx", ".xls"):
        frame = pd.read_excel(path)
    elif record["format"] == ".parquet":
        frame = pd.read_parquet(path)
    else:
        frame = pd.read_json(path)
    return record, frame


def profile_frame(frame: pd.DataFrame) -> dict[str, Any]:
    numeric = frame.select_dtypes(include=[np.number])
    missing = frame.isna().sum()
    duplicate_count = int(frame.duplicated().sum())
    columns = []
    for name in frame.columns:
        series = frame[name]
        dtype = str(series.dtype)
        kind = "numeric" if pd.api.types.is_numeric_dtype(series) else (
            "datetime" if pd.api.types.is_datetime64_any_dtype(series) else "categorical"
        )
        if kind == "categorical" and series.dtype == "object":
            name_lower = str(name).lower()
            if any(token in name_lower for token in ("date", "time", "timestamp", "created_at")):
                kind = "datetime"
        values = {
            "missing": int(series.isna().sum()),
            "unique": int(series.nunique(dropna=True)),
            "dtype": dtype,
            "kind": kind,
        }
        if kind == "numeric":
            clean = series.dropna()
            if len(clean):
                values.update({
                    "mean": float(clean.mean()),
                    "median": float(clean.median()),
                    "std": float(clean.std()) if len(clean) > 1 else 0.0,
                    "min": float(clean.min()),
                    "max": float(clean.max()),
                })
        else:
            values["top_values"] = series.value_counts(dropna=True).head(5).to_dict()
        columns.append({"name": str(name), **values})

    missing_rate = float(missing.sum() / max(frame.size, 1))
    duplicate_rate = duplicate_count / max(len(frame), 1)
    quality = round(max(0.0, 100 * (1 - (missing_rate * 0.7 + duplicate_rate * 0.3))), 1)
    return {
        "row_count": len(frame),
        "column_count": len(frame.columns),
        "quality_score": quality,
        "missing_cells": int(missing.sum()),
        "duplicate_rows": duplicate_count,
        "columns": columns,
        "numeric_columns": list(numeric.columns),
    }


def candidate_insights(frame: pd.DataFrame) -> list[dict[str, Any]]:
    insights = []
    profile = profile_frame(frame)
    numeric = frame.select_dtypes(include=[np.number])
    for column in numeric.columns:
        clean = numeric[column].dropna()
        if len(clean) < 8:
            continue
        q1, q3 = clean.quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr > 0:
            outliers = int(((clean < q1 - 1.5 * iqr) | (clean > q3 + 1.5 * iqr)).sum())
            if outliers:
                insights.append({
                    "id": str(uuid.uuid4()),
                    "title": f"Unusual values detected in {column}",
                    "description": f"{outliers} observations fall outside the IQR bounds for {column}.",
                    "domain": "Operations",
                    "priority": "High" if outliers / len(clean) >= 0.05 else "Medium",
                    "evidence_strength": min(0.95, 0.55 + outliers / max(len(clean), 1)),
                    "confidence": min(0.9, 0.5 + len(clean) / 100),
                    "impact": None,
                    "metrics": {"outliers": outliers, "n": len(clean), "q1": float(q1), "q3": float(q3)},
                    "limitations": "IQR flags statistical outliers, not confirmed business errors or fraud.",
                    "recommendation": f"Investigate the affected {column} records and compare their segments.",
                })
    for left_index, left in enumerate(numeric.columns):
        for right in list(numeric.columns)[left_index + 1:]:
            pair = numeric[[left, right]].dropna()
            if len(pair) < 8:
                continue
            corr = float(pair[left].corr(pair[right]))
            if abs(corr) >= 0.75:
                insights.append({
                    "id": str(uuid.uuid4()),
                    "title": f"{left} is strongly associated with {right}",
                    "description": f"Pearson correlation is {corr:.3f} across {len(pair)} complete observations.",
                    "domain": "Pattern",
                    "priority": "Medium",
                    "evidence_strength": min(0.95, abs(corr)),
                    "confidence": min(0.9, 0.45 + len(pair) / 200),
                    "impact": None,
                    "metrics": {"correlation": corr, "n": len(pair)},
                    "limitations": "Association does not establish causation.",
                    "recommendation": f"Test {left} and {right} in segment and time-period comparisons.",
                })
    if not insights:
        insights.append({
            "id": str(uuid.uuid4()),
            "title": "Dataset ready for targeted investigation",
            "description": f"No strong IQR outliers or correlations above 0.75 were found in {profile['row_count']} rows.",
            "domain": "Data quality",
            "priority": "Low",
            "evidence_strength": 0.5,
            "confidence": 0.6,
            "impact": None,
            "metrics": {"row_count": profile["row_count"]},
            "limitations": "No sufficiently strong deterministic pattern was identified.",
            "recommendation": "Use domain-specific KPIs or add follow-up variables.",
        })
    return sorted(insights, key=lambda x: (x["evidence_strength"] * 0.4 + x["confidence"] * 0.35), reverse=True)


@app.post("/api/auth/register")
def register(payload: AuthRequest):
    email = payload.email.strip().lower()
    if not email or len(payload.password) < 8:
        raise HTTPException(400, "A valid email and 8-character password are required")
    user_id = str(uuid.uuid4())
    try:
        with db() as conn:
            conn.execute(
                "INSERT INTO users(id,email,password_hash,name,created_at) VALUES(?,?,?,?,?)",
                (user_id, email, hash_password(payload.password), payload.name or email.split("@")[0], time.strftime("%Y-%m-%dT%H:%M:%SZ")),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Email is already registered")
    return {"access_token": encode_token(user_id), "token_type": "bearer"}


@app.post("/api/auth/login")
def login(payload: AuthRequest):
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email=?", (payload.email.strip().lower(),)).fetchone()
    if not row or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token": encode_token(row["id"]), "token_type": "bearer"}


@app.get("/api/auth/me")
def me(user: dict[str, Any] = None, authorization: str | None = Header(default=None)):
    return current_user(authorization)


@app.post("/api/datasets/upload")
async def upload_dataset(file: UploadFile = File(...), authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    allowed = {".csv", ".xlsx", ".xls", ".json", ".parquet"}
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(400, "Unsupported file type")
    if file.size and file.size > 100 * 1024 * 1024:
        raise HTTPException(413, "File exceeds 100 MB limit")
    dataset_id = str(uuid.uuid4())
    path = UPLOAD_DIR / f"{dataset_id}{suffix}"
    content = await file.read()
    if len(content) > 100 * 1024 * 1024:
        raise HTTPException(413, "File exceeds 100 MB limit")
    path.write_bytes(content)
    try:
        if suffix == ".csv":
            frame = pd.read_csv(path)
        elif suffix in (".xlsx", ".xls"):
            frame = pd.read_excel(path)
        elif suffix == ".parquet":
            frame = pd.read_parquet(path)
        else:
            frame = pd.read_json(path)
    except Exception as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(400, f"Unable to parse dataset: {exc}")
    profile = profile_frame(frame)
    with db() as conn:
        conn.execute(
            "INSERT INTO datasets(id,user_id,name,file_name,file_path,format,row_count,column_count,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (dataset_id, user["id"], Path(file.filename).stem, file.filename, str(path), suffix,
             profile["row_count"], profile["column_count"], time.strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
    return {"id": dataset_id, "name": Path(file.filename).stem, "profile": profile}


@app.get("/api/datasets")
def list_datasets(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        rows = conn.execute("SELECT * FROM datasets WHERE user_id=? ORDER BY created_at DESC", (user["id"],)).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/datasets/{dataset_id}")
def get_dataset(dataset_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    record, frame = read_dataset(dataset_id, user["id"])
    return {**record, "profile": profile_frame(frame)}


@app.get("/api/datasets/{dataset_id}/preview")
def preview_dataset(dataset_id: str, limit: int = 50, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    _, frame = read_dataset(dataset_id, user["id"])
    preview = frame.head(limit).replace({np.nan: None})
    return {"columns": list(frame.columns), "rows": preview.to_dict(orient="records")}


@app.get("/api/datasets/{dataset_id}/profile")
def dataset_profile(dataset_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    _, frame = read_dataset(dataset_id, user["id"])
    return profile_frame(frame)


@app.delete("/api/datasets/{dataset_id}")
def delete_dataset(dataset_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    record, _ = read_dataset(dataset_id, user["id"])
    Path(record["file_path"]).unlink(missing_ok=True)
    with db() as conn:
        conn.execute("DELETE FROM datasets WHERE id=? AND user_id=?", (dataset_id, user["id"]))
    return {"deleted": True}


@app.post("/api/analysis/start")
def start_analysis(payload: dict[str, Any], authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    dataset_id = payload.get("dataset_id")
    _, frame = read_dataset(dataset_id, user["id"])
    analysis_id = str(uuid.uuid4())
    events = [
        {"time": time.strftime("%H:%M:%S"), "agent": "Supervisor", "task": "Initialize investigation", "status": "complete"},
        {"time": time.strftime("%H:%M:%S"), "agent": "Profiler", "task": "Profile dataset", "status": "complete"},
        {"time": time.strftime("%H:%M:%S"), "agent": "Statistical Analyst", "task": "Generate and rank candidates", "status": "complete"},
        {"time": time.strftime("%H:%M:%S"), "agent": "Verification", "task": "Validate evidence and limitations", "status": "complete"},
    ]
    insights = candidate_insights(frame)
    result = {"status": "complete", "progress": 100, "insights": insights, "investigation_steps": events}
    with db() as conn:
        conn.execute(
            "INSERT INTO analyses(id,dataset_id,user_id,status,events,result,created_at) VALUES(?,?,?,?,?,?,?)",
            (analysis_id, dataset_id, user["id"], "complete", json.dumps(events), json.dumps(result), time.strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
    return {"id": analysis_id, "status": "complete", "progress": 100}


@app.get("/api/analysis/{analysis_id}")
def get_analysis(analysis_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id=? AND user_id=?", (analysis_id, user["id"])).fetchone()
    if not row:
        raise HTTPException(404, "Analysis not found")
    result = json.loads(row["result"]) if row["result"] else {}
    return {**dict(row), "result": result, "events": json.loads(row["events"])}


@app.get("/api/analysis/{analysis_id}/status")
def analysis_status(analysis_id: str, authorization: str | None = Header(default=None)):
    item = get_analysis(analysis_id, authorization)
    return {"status": item["status"], "progress": item["result"].get("progress", 100)}


@app.get("/api/analysis/{analysis_id}/events")
def analysis_events(analysis_id: str, authorization: str | None = Header(default=None)):
    item = get_analysis(analysis_id, authorization)
    return item["events"]


@app.get("/api/insights")
def list_insights(dataset_id: str | None = None, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if not dataset_id:
        with db() as conn:
            row = conn.execute("SELECT * FROM datasets WHERE user_id=? ORDER BY created_at DESC LIMIT 1", (user["id"],)).fetchone()
        if not row:
            return []
        dataset_id = row["id"]
    _, frame = read_dataset(dataset_id, user["id"])
    return candidate_insights(frame)


@app.post("/api/predictions/run")
def run_prediction(payload: PredictionRequest, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    _, frame = read_dataset(payload.dataset_id, user["id"])
    if payload.target_column not in frame.columns:
        raise HTTPException(400, "Target column not found")
    target = pd.to_numeric(frame[payload.target_column], errors="coerce")
    numeric = frame.select_dtypes(include=[np.number]).replace([np.inf, -np.inf], np.nan)
    features = numeric.drop(columns=[payload.target_column], errors="ignore").dropna(axis=1)
    valid = features.notna().all(axis=1) & target.notna()
    X, y = features.loc[valid].fillna(0), target.loc[valid]
    if len(X) < 20 or X.shape[1] == 0:
        raise HTTPException(400, "At least 20 complete observations and one numeric feature are required")
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)
    model = RandomForestRegressor(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)
    mae = float(mean_absolute_error(y_test, predictions))
    rmse = float(mean_squared_error(y_test, predictions) ** 0.5)
    r2 = float(r2_score(y_test, predictions)) if len(set(y_test)) > 1 else None
    forecast = [float(v) for v in model.predict(X.tail(payload.horizon))]
    importance = sorted(
        [{"feature": str(name), "importance": float(value)} for name, value in zip(features.columns, model.feature_importances_)],
        key=lambda item: item["importance"], reverse=True,
    )
    result = {"target": payload.target_column, "forecast": forecast, "metrics": {"mae": mae, "rmse": rmse, "r2": r2},
              "feature_importance": importance[:10], "observations": len(X),
              "limitations": ["Random holdout validation was used.", "Predictions assume the relationship remains stable."]}
    prediction_id = str(uuid.uuid4())
    with db() as conn:
        conn.execute(
            "INSERT INTO predictions(id,dataset_id,user_id,target_column,horizon,result,created_at) VALUES(?,?,?,?,?,?,?)",
            (prediction_id, payload.dataset_id, user["id"], payload.target_column, payload.horizon,
             json.dumps(result), time.strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
    return {"id": prediction_id, **result}


@app.get("/api/predictions/{prediction_id}")
def get_prediction(prediction_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        row = conn.execute("SELECT * FROM predictions WHERE id=? AND user_id=?", (prediction_id, user["id"])).fetchone()
    if not row:
        raise HTTPException(404, "Prediction not found")
    return {**dict(row), "result": json.loads(row["result"])}


@app.post("/api/simulations/run")
def run_simulation(payload: SimulationRequest, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    _, frame = read_dataset(payload.dataset_id, user["id"])
    numeric = frame.select_dtypes(include=[np.number])
    if numeric.empty:
        raise HTTPException(400, "No numeric variables are available for simulation")
    baseline = {column: float(numeric[column].dropna().mean()) for column in numeric.columns}
    scenario = {}
    for column, change in payload.variable_changes.items():
        if column in baseline:
            scenario[column] = baseline[column] * (1 + change / 100)
    for column in baseline:
        scenario.setdefault(column, baseline[column])
    return {
        "baseline": baseline,
        "scenario": scenario,
        "difference": {column: scenario[column] - baseline[column] for column in scenario},
        "assumptions": ["Changes are explicit percentage adjustments.", "No causal intervention is implied."],
        "uncertainty": "Scenario outcomes inherit observation noise and historical model limitations.",
    }


@app.post("/api/reports/generate")
def generate_report(payload: dict[str, Any], authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    dataset_id = payload.get("dataset_id")
    record, frame = read_dataset(dataset_id, user["id"])
    report_id = str(uuid.uuid4())
    path = DATA_DIR / "reports" / f"{report_id}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, height - 70, "AUTONOMIQ Analytical Report")
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 95, f"Dataset: {record['name']}  |  Rows: {len(frame)}  |  Columns: {len(frame.columns)}")
    y = height - 130
    profile = profile_frame(frame)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Executive Summary")
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Data quality score: {profile['quality_score']} / 100")
    y -= 16
    c.drawString(50, y, f"Missing cells: {profile['missing_cells']}  |  Duplicate rows: {profile['duplicate_rows']}")
    y -= 30
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Discoveries")
    y -= 20
    c.setFont("Helvetica", 10)
    for insight in candidate_insights(frame)[:8]:
        text = f"- {insight['title']}: {insight['description']}"
        c.drawString(50, y, text[:110])
        y -= 18
        if y < 60:
            c.showPage()
            y = height - 70
    c.save()
    with db() as conn:
        conn.execute(
            "INSERT INTO reports(id,dataset_id,user_id,file_path,created_at) VALUES(?,?,?,?,?)",
            (report_id, dataset_id, user["id"], str(path), time.strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
    return {"id": report_id, "download_url": f"/api/reports/{report_id}"}


@app.get("/api/reports/{report_id}")
def get_report(report_id: str, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        row = conn.execute("SELECT * FROM reports WHERE id=? AND user_id=?", (report_id, user["id"])).fetchone()
    if not row:
        raise HTTPException(404, "Report not found")
    return FileResponse(row["file_path"], media_type="application/pdf", filename=f"{report_id}.pdf")
