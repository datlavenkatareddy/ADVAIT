# 🚀 How to Run ADVAIT Website - Complete Instructions

## Current Status:

✅ **Signaling Server**: RUNNING on port 3001
❌ **FastAPI Backend**: Needs Python dependencies installed
❌ **Frontend**: Needs disk space freed (100% full)

---

## Step-by-Step Startup:

### ✅ Step 1: Signaling Server (Already Running!)
```
Status: ✅ RUNNING
Port: 3001
Health: http://localhost:3001/health
```

### 🔧 Step 2: Install & Start FastAPI Backend

```bash
cd backend/fastapi

# Create virtual environment (if not exists)
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Install dependencies (this will take time - downloads ML libraries)
pip install -r requirements.txt

# Start the server
python3 main.py

# OR using uvicorn directly:
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```

**Note**: Installing PyTorch and other ML libraries may take 5-10 minutes.

Once running, access:
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

### 🎨 Step 3: Start Frontend (After Freeing Disk Space)

**IMPORTANT**: Your disk is 100% full. You need to:
1. Delete unused files
2. Clear caches: `npm cache clean --force`
3. Free at least 2-3 GB of space

Then:

```bash
cd frontend

# Install dependencies
npm install --legacy-peer-deps

# Start development server
npm run dev
```

Once running, access: http://localhost:3000

---

## Quick Start Commands (3 Separate Terminals):

### Terminal 1 - Signaling Server (Already Running)
```bash
cd backend/nodejs
node signaling-server.js
```

### Terminal 2 - FastAPI Backend
```bash
cd backend/fastapi
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

### Terminal 3 - Frontend
```bash
cd frontend
npm install --legacy-peer-deps  # After freeing disk space
npm run dev
```

---

## Verify Everything is Running:

```bash
# Check all ports
curl http://localhost:3001/health  # Signaling ✅
curl http://localhost:8000/health  # FastAPI
curl http://localhost:3000         # Frontend

# Or check processes
ps aux | grep -E "(node signaling|python.*main|vite)"
```

---

## Access Points:

Once all services are running:
- 🌐 **Frontend UI**: http://localhost:3000
- 📚 **API Documentation**: http://localhost:8000/docs
- ❤️ **API Health**: http://localhost:8000/health
- 🔌 **Signaling Health**: http://localhost:3001/health

---

## Stop All Services:

```bash
# Kill by process
pkill -f "python3.*main.py"
pkill -f "signaling-server"
pkill -f "vite"

# Or kill by port
lsof -ti:8000 | xargs kill
lsof -ti:3001 | xargs kill
lsof -ti:3000 | xargs kill
```

---

## Troubleshooting:

### FastAPI won't start:
- Install dependencies: `pip install -r requirements.txt`
- Check Python version: `python3 --version` (need 3.9+)
- Check imports work: `python3 -c "from main import app"`

### Frontend won't install:
- **Disk space full** - free up space first
- Use `npm install --legacy-peer-deps` for dependency conflicts
- Clear npm cache: `npm cache clean --force`

### Port already in use:
- Find process: `lsof -i :PORT_NUMBER`
- Kill it: `kill -9 PID`
- Or change port in config files

---

## Summary:

**Currently Running:**
- ✅ Signaling Server (port 3001)

**Needs Action:**
- 🔧 FastAPI: Install Python dependencies (`pip install -r requirements.txt`)
- 💾 Frontend: Free disk space, then install dependencies

**Estimated Time:**
- FastAPI setup: 5-10 minutes (ML library downloads)
- Frontend setup: 2-3 minutes (after freeing disk space)

---

## Next Steps:

1. ✅ Signaling server is already running!
2. Install FastAPI dependencies and start backend
3. Free disk space and start frontend
4. Open http://localhost:3000 in your browser

Good luck! 🚀

