#!/bin/bash

# ADVAIT Digital Trust Engine - Startup Script
# This script starts all services (Frontend, Backend FastAPI, Signaling Server)

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$PROJECT_DIR/frontend"
BACKEND_FASTAPI_DIR="$PROJECT_DIR/backend/fastapi"
BACKEND_NODEJS_DIR="$PROJECT_DIR/backend/nodejs"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}ADVAIT Digital Trust Engine${NC}"
echo -e "${BLUE}Starting all services...${NC}"
echo -e "${BLUE}========================================${NC}"

# Function to check if port is in use
check_port() {
    lsof -Pi :$1 -sTCP:LISTEN -t >/dev/null 2>&1
}

# Check ports
if check_port 8000; then
    echo -e "${YELLOW}Warning: Port 8000 is already in use${NC}"
fi
if check_port 3001; then
    echo -e "${YELLOW}Warning: Port 3001 is already in use${NC}"
fi
if check_port 3000; then
    echo -e "${YELLOW}Warning: Port 3000 is already in use${NC}"
fi

# Start FastAPI Backend
echo -e "\n${GREEN}[1/3] Starting FastAPI Backend (Port 8000)...${NC}"
cd "$BACKEND_FASTAPI_DIR"
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv venv
fi
source venv/bin/activate
pip install -q -r requirements.txt 2>/dev/null || echo "Installing dependencies..."
python3 main.py > /tmp/advait-fastapi.log 2>&1 &
FASTAPI_PID=$!
echo -e "${GREEN}FastAPI Backend started (PID: $FASTAPI_PID)${NC}"
echo "Logs: tail -f /tmp/advait-fastapi.log"

# Start Node.js Signaling Server
echo -e "\n${GREEN}[2/3] Starting Node.js Signaling Server (Port 3001)...${NC}"
cd "$BACKEND_NODEJS_DIR"
node signaling-server.js > /tmp/advait-signaling.log 2>&1 &
SIGNALING_PID=$!
echo -e "${GREEN}Signaling Server started (PID: $SIGNALING_PID)${NC}"
echo "Logs: tail -f /tmp/advait-signaling.log"

# Start Frontend
echo -e "\n${GREEN}[3/3] Starting React Frontend (Port 3000)...${NC}"
cd "$FRONTEND_DIR"
npm run dev > /tmp/advait-frontend.log 2>&1 &
FRONTEND_PID=$!
echo -e "${GREEN}Frontend started (PID: $FRONTEND_PID)${NC}"
echo "Logs: tail -f /tmp/advait-frontend.log"

# Save PIDs to file for easy cleanup
echo "$FASTAPI_PID" > /tmp/advait-pids.txt
echo "$SIGNALING_PID" >> /tmp/advait-pids.txt
echo "$FRONTEND_PID" >> /tmp/advait-pids.txt

# Wait a moment for services to start
sleep 3

echo -e "\n${BLUE}========================================${NC}"
echo -e "${GREEN}All services started!${NC}"
echo -e "${BLUE}========================================${NC}"
echo -e "Frontend:     ${GREEN}http://localhost:3000${NC}"
echo -e "FastAPI API:  ${GREEN}http://localhost:8000${NC}"
echo -e "API Docs:     ${GREEN}http://localhost:8000/docs${NC}"
echo -e "Signaling:    ${GREEN}http://localhost:3001${NC}"
echo -e "${BLUE}========================================${NC}"
echo -e "\nTo stop all services, run: ${YELLOW}kill \$(cat /tmp/advait-pids.txt)${NC}"
echo -e "Or use: ${YELLOW}pkill -f 'python3 main.py|signaling-server.js|vite'${NC}"

# Keep script running (services run in background)
wait

