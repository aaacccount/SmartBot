#!/bin/bash
# ============================================
#  🤖 Smart Money Bot - Easy Launcher
# ============================================

cd "$(dirname "$0")"

# فعال‌سازی venv اگه وجود داره
if [ -d "venv" ]; then
    source venv/bin/activate
elif [ -d "../botenv" ]; then
    source ../botenv/bin/activate
fi

echo ""
echo "╔═══════════════════════════════════════════╗"
echo "║  🤖 Smart Money Bot                       ║"
echo "╠═══════════════════════════════════════════╣"
echo "║                                           ║"
echo "║  1) 📥 Download Data                      ║"
echo "║  2) 🧠 Train ML Model                     ║"
echo "║  3) 📊 Backtest                           ║"
echo "║  4) 📝 Paper Trading (Online)             ║"
echo "║  5) 📝 Paper Trading (Saved Data)         ║"
echo "║  6) 🔌 Test Exchange Connection           ║"
echo "║  7) 🚀 Full Pipeline (Download→Train→BT)  ║"
echo "║  8) ⚡ Live Trading (Dry Run)             ║"
echo "║  0) ❌ Exit                                ║"
echo "║                                           ║"
echo "╚═══════════════════════════════════════════╝"
echo ""
read -p "  Enter choice [0-8]: " choice

case $choice in
    1)
        echo ""
        echo "📥 Downloading data..."
        echo "⏱️  This takes 5-15 minutes"
        echo ""
        python3 main.py --mode download
        ;;
    2)
        echo ""
        echo "🧠 Training ML model..."
        echo "⏱️  This takes 2-10 minutes"
        echo ""
        python3 train_model.py saved
        ;;
    3)
        echo ""
        echo "📊 Running backtest..."
        echo "⏱️  This takes 5-30 minutes"
        echo "✅  Will stop automatically when done"
        echo ""
        python3 run_backtest.py saved
        ;;
    4)
        echo ""
        echo "📝 Starting Paper Trading (Online)..."
        echo "📡 Needs internet connection"
        echo "⏹️  Press Ctrl+C to stop"
        echo ""
        python3 run_paper.py online
        ;;
    5)
        echo ""
        echo "📝 Starting Paper Trading (Saved)..."
        echo "💾 Using saved data"
        echo "✅ Will stop when data ends"
        echo ""
        python3 run_paper.py saved
        ;;
    6)
        echo ""
        echo "🔌 Testing exchange connection..."
        echo ""
        python3 test_toobit.py
        ;;
    7)
        echo ""
        echo "🚀 Full Pipeline: Download → Train → Backtest"
        echo "⏱️  Total time: 15-60 minutes"
        echo ""
        echo "━━━ Step 1/3: Downloading Data ━━━"
        python3 main.py --mode download
        echo ""
        echo "━━━ Step 2/3: Training Model ━━━"
        python3 train_model.py saved
        echo ""
        echo "━━━ Step 3/3: Running Backtest ━━━"
        python3 run_backtest.py saved
        echo ""
        echo "🎉 Pipeline complete!"
        ;;
    8)
        echo ""
        echo "⚡ Starting Live Trading (Dry Run)..."
        echo "⚠️  Make sure dry_run: true in config!"
        echo "⏹️  Press Ctrl+C to stop"
        echo ""
        read -p "  Are you sure? (y/n): " confirm
        if [ "$confirm" = "y" ]; then
            python3 run_live.py
        fi
        ;;
    0)
        echo "Bye! 👋"
        exit 0
        ;;
    *)
        echo "❌ Invalid choice"
        ;;
esac
