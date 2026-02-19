#!/bin/bash
# اجرای ربات در پس‌زمینه
# استفاده: bash run_background.sh [paper|live]

MODE=${1:-paper}
SOURCE=${2:-online}

cd ~/SmartMoneyBot
source ~/botenv/bin/activate

LOG_FILE="logs/bot_$(date +%Y%m%d_%H%M%S).log"

echo "🤖 Starting bot in background..."
echo "Mode: $MODE | Source: $SOURCE"
echo "Log: $LOG_FILE"

nohup python3 main.py --mode $MODE --source $SOURCE > $LOG_FILE 2>&1 &

BOT_PID=$!
echo $BOT_PID > .bot_pid

echo "✅ Bot started with PID: $BOT_PID"
echo ""
echo "📋 Commands:"
echo "  View logs:  tail -f $LOG_FILE"
echo "  Stop bot:   kill $BOT_PID"
echo "  Check:      ps aux | grep main.py"
