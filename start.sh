#!/bin/bash

echo "=================================="
echo "Starting Agentic Hiring Ops"
echo "=================================="
echo ""

# Check if we're in the right directory
if [ ! -d "backend" ] || [ ! -d "streamlit" ]; then
    echo "❌ Error: Please run this script from the project root directory"
    echo "   Expected structure:"
    echo "   ├── backend/"
    echo "   ├── streamlit/"
    echo "   └── start.sh"
    exit 1
fi

# Check if .env exists
if [ ! -f "backend/.env" ]; then
    echo "⚠️  No .env file found in backend/"
    echo "   Please create one with your GOOGLE_API_KEY"
    echo ""
    read -p "Press Enter to continue anyway or Ctrl+C to exit..."
fi

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "=================================="
    echo "Shutting down servers..."
    echo "=================================="
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    exit 0
}

trap cleanup INT TERM

# Start backend
echo "Starting backend server..."
cd backend

# Activate virtual environment
if [ -d ".venv" ]; then
    source .venv/bin/activate 2>/dev/null || . .venv/Scripts/activate 2>/dev/null
else
    echo "⚠️  Virtual environment not found. Installing dependencies..."
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
fi

# Start backend in background
uvicorn app.main:app --reload --port 8000 > ../backend.log 2>&1 &
BACKEND_PID=$!

echo "✅ Backend started (PID: $BACKEND_PID)"
echo "   Logs: backend.log"
echo "   URL: http://localhost:8000"
echo "   API Docs: http://localhost:8000/docs"

# Wait for backend to be ready
echo ""
echo "Waiting for backend to be ready..."
MAX_ATTEMPTS=30
ATTEMPT=0

while [ $ATTEMPT -lt $MAX_ATTEMPTS ]; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Backend is ready!"
        break
    fi
    
    ATTEMPT=$((ATTEMPT + 1))
    echo -n "."
    sleep 1
done

if [ $ATTEMPT -eq $MAX_ATTEMPTS ]; then
    echo ""
    echo "❌ Backend failed to start. Check backend.log for errors."
    cleanup
fi

# Start frontend
echo ""
echo "Starting frontend..."
cd ../streamlit

streamlit run streamlit_app.py --server.port 8501 > ../frontend.log 2>&1 &
FRONTEND_PID=$!

echo "✅ Frontend started (PID: $FRONTEND_PID)"
echo "   Logs: frontend.log"
echo "   URL: http://localhost:8501"

echo ""
echo "=================================="
echo "✅ All servers running!"
echo "=================================="
echo ""
echo "Access points:"
echo "  📱 Frontend: http://localhost:8501"
echo "  🔧 Backend:  http://localhost:8000"
echo "  📚 API Docs: http://localhost:8000/docs"
echo ""
echo "Logs:"
echo "  Backend:  tail -f backend.log"
echo "  Frontend: tail -f frontend.log"
echo ""
echo "Press Ctrl+C to stop all servers"
echo ""

# Wait for user to press Ctrl+C
wait
