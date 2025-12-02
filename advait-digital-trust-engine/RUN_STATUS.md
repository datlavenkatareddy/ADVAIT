# ADVAIT Digital Trust Engine - Running Status

## Currently Running Services

### ✅ Signaling Server (Node.js)
- **Status**: Running
- **Port**: 3001
- **Health Check**: http://localhost:3001/health
- **PID**: Check with `lsof -i :3001`

### 🔄 FastAPI Backend
- **Status**: Starting
- **Port**: 8000
- **API Docs**: http://localhost:8000/docs (once running)
- **Health Check**: http://localhost:8000/health

### ⚠️ Frontend (React)
- **Status**: Disk space issue detected
- **Port**: 3000 (when running)
- **Issue**: Disk is 100% full - need to free up space

## To Start Services Manually:

### 1. Signaling Server (already running)
```bash
cd backend/nodejs
node signaling-server.js
```

### 2. FastAPI Backend
```bash
cd backend/fastapi
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

### 3. Frontend (after freeing disk space)
```bash
cd frontend
npm install --legacy-peer-deps
npm run dev
```

## To Stop All Services:
```bash
# Find and kill all processes
pkill -f "python3 main.py"
pkill -f "signaling-server.js"
pkill -f "vite"

# Or check specific ports
lsof -ti:8000 | xargs kill  # FastAPI
lsof -ti:3001 | xargs kill  # Signaling
lsof -ti:3000 | xargs kill  # Frontend
```

## Access Points:
- Frontend: http://localhost:3000 (when running)
- FastAPI API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Signaling Server: http://localhost:3001

## Logs:
- FastAPI: `/tmp/advait-fastapi.log`
- Signaling: `/tmp/advait-signaling.log`
- Frontend: Check console output

## Disk Space Issue:
Your disk is 100% full. To fix:
1. Clean up disk space
2. Remove old files/dependencies
3. Clear npm cache: `npm cache clean --force`
4. Then install frontend dependencies

