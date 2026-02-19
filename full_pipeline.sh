#!/bin/bash
# ============================================
#  🚀 Full Pipeline - از صفر تا نتیجه
#  یه بار اجرا کن، بشین نگاه کن!
# ============================================

cd "$(dirname "$0")"

# venv
if [ -d "venv" ]; then source venv/bin/activate
elif [ -d "../botenv" ]; then source ../botenv/bin/activate; fi

START_TIME=$(date +%s)

echo "╔═══════════════════════════════════════════╗"
echo "║  🚀 FULL PIPELINE STARTED                 ║"
echo "║  $(date '+%Y-%m-%d %H:%M:%S')                       ║"
echo "╚═══════════════════════════════════════════╝"

# ━━━ Step 1 ━━━
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  📥 Step 1/4: Downloading Data"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 main.py --mode download
S1_STATUS=$?

# ━━━ Step 2 ━━━
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  🧠 Step 2/4: Training ML Model"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 train_model.py saved
S2_STATUS=$?

# ━━━ Step 3 ━━━
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  📊 Step 3/4: Running Backtest"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 run_backtest.py saved
S3_STATUS=$?

# ━━━ Step 4 ━━━
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  📝 Step 4/4: Paper Trading (Saved Data)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
python3 run_paper.py saved
S4_STATUS=$?

# ━━━ Summary ━━━
END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))
MINUTES=$((DURATION / 60))
SECONDS=$((DURATION % 60))

echo ""
echo "╔═══════════════════════════════════════════╗"
echo "║  🏁 PIPELINE COMPLETE                     ║"
echo "╠═══════════════════════════════════════════╣"
echo "║                                           ║"
echo "║  Download:  $([ $S1_STATUS -eq 0 ] && echo '✅' || echo '❌')                              ║"
echo "║  Training:  $([ $S2_STATUS -eq 0 ] && echo '✅' || echo '❌')                              ║"
echo "║  Backtest:  $([ $S3_STATUS -eq 0 ] && echo '✅' || echo '❌')                              ║"
echo "║  Paper:     $([ $S4_STATUS -eq 0 ] && echo '✅' || echo '❌')                              ║"
echo "║                                           ║"
echo "║  ⏱️  Total time: ${MINUTES}m ${SECONDS}s               ║"
echo "║                                           ║"
echo "║  📁 Results: backtest_results/             ║"
echo "║  🧠 Model:   saved_models/                 ║"
echo "║  📋 Logs:    logs/                          ║"
echo "║                                           ║"
echo "╚═══════════════════════════════════════════╝"
