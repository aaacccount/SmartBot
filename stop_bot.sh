#!/bin/bash
if [ -f .bot_pid ]; then
    PID=$(cat .bot_pid)
    kill $PID 2>/dev/null
    echo "✅ Bot stopped (PID: $PID)"
    rm .bot_pid
else
    echo "❌ No bot running"
    # Force kill
    pkill -f "python3 main.py" 2>/dev/null
fi
