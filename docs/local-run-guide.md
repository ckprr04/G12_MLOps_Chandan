# Local run guide

This guide covers the recommended Docker workflow and a lightweight non-Docker development workflow.

## Important when upgrading from fixed-v2

The final package corrects seeded lifecycle data. Start once with a clean PostgreSQL volume:

```powershell
docker compose down -v --remove-orphans
docker compose up --build
```

This removes only the local Docker demonstration database. It does not delete repository files.

## Recommended: Docker Desktop

### Prerequisites

- Docker Desktop with Docker Compose v2
- At least 4 GB of memory available to Docker
- Free host ports: 4200, 8000 and 5432

Verify installation:

```powershell
docker --version
docker compose version
```

### Windows PowerShell

1. Extract the repository to a simple path, for example:

```text
C:\projects\mlops-platform-g12-solution
```

2. Open PowerShell in that folder:

```powershell
cd C:\projects\mlops-platform-g12-solution
Copy-Item .env.example .env
docker compose up --build
```

3. Open:

- UI: http://localhost:4200
- Swagger API: http://localhost:8000/docs
- Readiness: http://localhost:8000/api/v1/health/ready
- Prometheus metrics: http://localhost:8000/metrics

4. Run the Windows demo workflow in another PowerShell window:

```powershell
cd C:\projects\mlops-platform-g12-solution
powershell -ExecutionPolicy Bypass -File .\scripts\demo_workflow.ps1
```

### macOS or Linux

```bash
cd mlops-platform-g12-solution
cp .env.example .env
docker compose up --build
```

In another terminal:

```bash
chmod +x scripts/demo_workflow.sh
./scripts/demo_workflow.sh
```

### Useful Docker commands

Show status:

```bash
docker compose ps
```

Follow service logs:

```bash
docker compose logs -f backend worker frontend
```

Stop while retaining PostgreSQL data:

```bash
docker compose down
```

Reset all local data and rebuild from the seed files:

```bash
docker compose down -v --remove-orphans
docker compose up --build
```

Rebuild one service after code changes:

```bash
docker compose up --build backend worker
docker compose up --build frontend
```

## Non-Docker backend development

Python 3.11 or 3.12 is recommended.

### Windows PowerShell

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
$env:DATABASE_URL = "sqlite:///./mlops.db"
$env:SEED_DATA_DIR = "../data"
$env:AUTO_CREATE_SCHEMA = "false"
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

Start the worker in a second activated PowerShell window:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
$env:DATABASE_URL = "sqlite:///./mlops.db"
$env:SEED_DATA_DIR = "../data"
python -m app.workers.deployment_worker
```

### macOS or Linux

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[dev]'
export DATABASE_URL=sqlite:///./mlops.db
export SEED_DATA_DIR=../data
export AUTO_CREATE_SCHEMA=false
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

Start the worker in another activated terminal with the same environment variables:

```bash
python -m app.workers.deployment_worker
```

## Non-Docker Angular development

Node.js 20 or 22 is recommended. Keep the backend running on port 8000.

```bash
cd frontend
npm install
npm start
```

The Angular development server uses `proxy.conf.json` to forward `/api` requests to `http://localhost:8000`.

## Troubleshooting

### Port 5432 is already in use

A local PostgreSQL installation may already occupy the port. Either stop it or change only the host mapping in `docker-compose.yml`:

```yaml
ports:
  - "5433:5432"
```

The application containers must continue using `db:5432` internally.

### Port 4200 or 8000 is already in use

Find the process in Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 4200,8000,5432 -ErrorAction SilentlyContinue |
  Select-Object LocalPort, State, OwningProcess
```

Then stop the conflicting application or change the host-side Compose port.

### Database or migration state is inconsistent

Reset the local database volume:

```bash
docker compose down -v --remove-orphans
docker compose up --build
```

### Frontend waits for backend indefinitely

Inspect startup state and logs:

```bash
docker compose ps
docker compose logs migrate seed backend
```

The expected order is database health, migration completion, seed completion, backend readiness, then frontend startup.

### Docker build cannot download dependencies

Confirm that Docker Desktop has internet access and that a corporate proxy or VPN is not blocking Docker Hub, PyPI or npm. Configure Docker Desktop proxy settings where required.

### PowerShell blocks virtual-environment activation

Run this for the current PowerShell process only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### View health without a browser

PowerShell:

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health/ready
```

macOS/Linux:

```bash
curl -fsS http://localhost:8000/api/v1/health/ready
```

## Troubleshooting: `Multiple top-level packages discovered`

If an older package fails during the backend Docker build with:

```text
Multiple top-level packages discovered in a flat-layout: ['app', 'alembic']
```

ensure `backend/pyproject.toml` contains:

```toml
[tool.setuptools.packages.find]
where = ["."]
include = ["app*"]
exclude = ["alembic*", "tests*"]
```

Then clear the failed build cache and rebuild:

```powershell
docker compose down --remove-orphans
docker compose build --no-cache backend migrate seed worker
docker compose up --build
```
