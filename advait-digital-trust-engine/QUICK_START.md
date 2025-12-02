# 🚀 Quick Start Guide - ADVAIT Digital Trust Engine

## Current Status

### ✅ Running Services:
1. **Signaling Server** - Port 3001 ✅ RUNNING
   - Health: http://localhost:3001/health

### 🔄 Starting Services:
2. **FastAPI Backend** - Port 8000 🔄 STARTING
   - Health: http://localhost:8000/health
   - API Docs: http://localhost:8000/docs

### ⚠️ Frontend Issues:
3. **React Frontend** - Port 3000 ⚠️ DISK SPACE FULL
   - **Issue**: Disk is 100% full - need to free space first
   - Location: `frontend/` directory

---

## 🎯 To Start Everything:

### Option 1: Quick Start (After Freeing Disk Space)

```bash
# Terminal 1 - Signaling Server (if not running)
cd backend/nodejs
node signaling-server.js

# Terminal 2 - FastAPI Backend
cd backend/fastapi
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 main.py

# Terminal 3 - Frontend (after freeing disk space)
cd frontend
npm install --legacy-peer-deps
npm run dev
```

### Option 2: Using the Startup Script

```bash
chmod +x start.sh
./start.sh
```

---

## 🔍 Check What's Running:

```bash
# Check all ports
lsof -i :8000 -i :3001 -i :3000

# Or check individually
curl http://localhost:8000/health   # FastAPI
curl http://localhost:3001/health   # Signaling
curl http://localhost:3000          # Frontend
```

---

## 🛑 Stop All Services:

```bash
# Method 1: Kill by port
lsof -ti:8000 | xargs kill  # FastAPI
lsof -ti:3001 | xargs kill  # Signaling
lsof -ti:3000 | xargs kill  # Frontend

# Method 2: Kill by process name
pkill -f "python3 main.py"
pkill -f "signaling-server.js"
pkill -f "vite"
```

---

## 🌐 Access Points:

Once all services are running:
- **Frontend UI**: http://localhost:3000
- **API Documentation**: http://localhost:8000/docs
- **API Health**: http://localhost:8000/health
- **Signaling Health**: http://localhost:3001/health

---

## ⚠️ Important Notes:

1. **Disk Space**: Your disk is 100% full. You need to free up space before installing frontend dependencies.

2. **FastAPI Dependencies**: The backend may need all Python dependencies installed. If you see errors, run:
   ```bash
   cd backend/fastapi
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Port Conflicts**: If ports are already in use, you'll need to stop existing services or change ports in config files.

---

## 📝 Next Steps:

1. **Free disk space** (delete unused files, clear caches)
2. **Install frontend dependencies**: `cd frontend && npm install --legacy-peer-deps`
3. **Start frontend**: `npm run dev`
4. **Access the website**: Open http://localhost:3000 in your browser

---

## 🆘 Troubleshooting:

- **Frontend won't install**: Disk space issue - free up space first
- **Backend won't start**: Check Python version (need 3.9+), install dependencies
- **Port already in use**: Stop the service using that port or change the port in config

---

For detailed logs, check:
- FastAPI: `/tmp/advait-fastapi.log`
- Signaling: `/tmp/advait-signaling.log`
- Frontend: Console output in terminal

