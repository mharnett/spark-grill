#!/bin/bash
# Start the Spark Grill Controller
cd "$(dirname "$0")"
source venv/bin/activate
echo ""
echo "  Spark Grill Controller"
echo "  ======================"
echo ""
echo "  Dashboard: http://localhost:8000"
echo "  API:       http://localhost:8000/api/status"
echo ""
echo "  Also accessible from your phone at:"
LOCAL_IP=$(ipconfig getifaddr en0 2>/dev/null || echo "unknown")
echo "  http://${LOCAL_IP}:8000"
echo ""
python -m uvicorn spark_grill.server:app --host 0.0.0.0 --port 8000
