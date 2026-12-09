# AUTONOMIQ

AUTONOMIQ is an enterprise autonomous data intelligence platform. It ingests business datasets and performs real profiling, IQR outlier detection, correlation analysis, candidate insight ranking, random-forest prediction, what-if simulation and PDF reporting.

## Quick start

### Backend

```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Docker

```powershell
docker compose up --build
```

## API

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `POST /api/datasets/upload`
- `GET /api/datasets/{dataset_id}/profile`
- `POST /api/analysis/start`
- `GET /api/insights`
- `POST /api/predictions/run`
- `POST /api/simulations/run`
- `POST /api/reports/generate`

## Demo data

Run `python datasets/generate_demo.py` to generate a reproducible e-commerce dataset.

## AIDIA

AIDIA generates candidates directly from numeric IQR bounds and strong Pearson associations, ranks candidates using normalized evidence and confidence criteria, investigates the best candidates, and validates limitations. Statistical associations are never presented as causal findings.
