#!/usr/bin/env python3
"""
🧠 Model Evaluator - ارزیابی کامل سطح مدل
"""
import sys
import os
import json
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from configs.config_loader import get_config
from utils.logger import setup_logger, get_logger
from colorama import Fore, Back, Style, init

init(autoreset=True)


class ModelEvaluator:
    def __init__(self):
        self.config = get_config()
        self.logger = setup_logger("Evaluator", "INFO")
        self.scores = {}
        self.details = {}

    def _bar(self, value, max_val=100, width=25):
        filled = int((value / max_val) * width)
        filled = max(0, min(filled, width))
        if value >= 80:
            color = Fore.GREEN
        elif value >= 60:
            color = Fore.YELLOW
        elif value >= 40:
            color = Fore.RED
        else:
            color = Fore.RED + Style.DIM
        return f"{color}{'█' * filled}{'░' * (width - filled)}{Style.RESET_ALL} {value:.1f}%"

    def _grade(self, score):
        if score >= 90:
            return f"{Fore.GREEN}{Style.BRIGHT}A+{Style.RESET_ALL}"
        elif score >= 80:
            return f"{Fore.GREEN}A{Style.RESET_ALL}"
        elif score >= 70:
            return f"{Fore.GREEN}B+{Style.RESET_ALL}"
        elif score >= 60:
            return f"{Fore.YELLOW}B{Style.RESET_ALL}"
        elif score >= 50:
            return f"{Fore.YELLOW}C{Style.RESET_ALL}"
        elif score >= 40:
            return f"{Fore.RED}D{Style.RESET_ALL}"
        else:
            return f"{Fore.RED}{Style.BRIGHT}F{Style.RESET_ALL}"

    def _level(self, score):
        if score >= 85:
            return f"{Fore.GREEN}{Style.BRIGHT}🏆 PROFESSIONAL{Style.RESET_ALL}"
        elif score >= 70:
            return f"{Fore.GREEN}🥇 ADVANCED{Style.RESET_ALL}"
        elif score >= 55:
            return f"{Fore.YELLOW}🥈 INTERMEDIATE{Style.RESET_ALL}"
        elif score >= 40:
            return f"{Fore.RED}🥉 BEGINNER{Style.RESET_ALL}"
        else:
            return f"{Fore.RED}{Style.DIM}⚠️ NOT READY{Style.RESET_ALL}"

    def check_model_exists(self):
        """بررسی وجود مدل ذخیره شده"""
        model_dir = os.path.join(os.path.dirname(__file__), "saved_models")
        files = {
            'ensemble': os.path.exists(os.path.join(model_dir, "ensemble_model.joblib")),
            'ensemble_scaler': os.path.exists(os.path.join(model_dir, "ensemble_model_scaler.joblib")),
            'basic': os.path.exists(os.path.join(model_dir, "smc_model.joblib")),
            'basic_scaler': os.path.exists(os.path.join(model_dir, "smc_model_scaler.joblib")),
        }
        return files

    def check_data_exists(self):
        """بررسی وجود داده"""
        data_dir = os.path.join(os.path.dirname(__file__), "data", "stored")
        if not os.path.exists(data_dir):
            return {'exists': False, 'files': 0, 'symbols': [], 'total_size_mb': 0}

        files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
        symbols = list(set([f.split('_')[0].replace('_', '/') for f in files]))
        total_size = sum(os.path.getsize(os.path.join(data_dir, f)) for f in files)

        return {
            'exists': len(files) > 0,
            'files': len(files),
            'symbols': symbols,
            'total_size_mb': total_size / (1024 * 1024)
        }

    def check_backtest_results(self):
        """بررسی نتایج بکتست"""
        bt_dir = os.path.join(os.path.dirname(__file__), "backtest_results")
        if not os.path.exists(bt_dir):
            return {'exists': False}

        files = os.listdir(bt_dir)
        reports = [f for f in files if f.endswith('.txt')]
        charts = [f for f in files if f.endswith('.png')]

        return {
            'exists': len(files) > 0,
            'reports': len(reports),
            'charts': len(charts),
            'total_files': len(files)
        }

    def evaluate_ml_model(self):
        """ارزیابی عمیق مدل ML"""
        score = 0
        details = []

        model_files = self.check_model_exists()

        # 1. آیا مدل وجود داره؟
        if model_files['ensemble']:
            score += 20
            details.append(("✅ Ensemble model exists", 20))

            try:
                import joblib
                model_dir = os.path.join(os.path.dirname(__file__), "saved_models")
                model = joblib.load(os.path.join(model_dir, "ensemble_model.joblib"))
                scaler = joblib.load(os.path.join(model_dir, "ensemble_model_scaler.joblib"))

                # 2. نوع مدل
                model_type = type(model).__name__
                details.append((f"  Model type: {model_type}", 0))

                if hasattr(model, 'estimators_'):
                    n_estimators = len(model.estimators_)
                    score += min(n_estimators * 3, 15)
                    details.append((f"  ✅ {n_estimators} sub-models in ensemble", min(n_estimators * 3, 15)))

                # 3. Scaler
                if hasattr(scaler, 'n_features_in_'):
                    n_features = scaler.n_features_in_
                    if n_features >= 10:
                        score += 15
                        details.append((f"  ✅ {n_features} features (good)", 15))
                    elif n_features >= 5:
                        score += 8
                        details.append((f"  ⚠️ {n_features} features (ok)", 8))
                    else:
                        score += 3
                        details.append((f"  ❌ {n_features} features (too few)", 3))

                # 4. Scores
                scores_path = os.path.join(model_dir, "ensemble_model_scores.joblib")
                if os.path.exists(scores_path):
                    model_scores = joblib.load(scores_path)
                    best_score = max(s['mean'] for s in model_scores.values()) if model_scores else 0

                    if best_score >= 0.75:
                        score += 25
                        details.append((f"  ✅ Best accuracy: {best_score:.1%} (excellent)", 25))
                    elif best_score >= 0.65:
                        score += 18
                        details.append((f"  ✅ Best accuracy: {best_score:.1%} (good)", 18))
                    elif best_score >= 0.55:
                        score += 10
                        details.append((f"  ⚠️ Best accuracy: {best_score:.1%} (fair)", 10))
                    else:
                        score += 3
                        details.append((f"  ❌ Best accuracy: {best_score:.1%} (poor)", 3))

                    for name, s in model_scores.items():
                        details.append((f"    {name}: {s['mean']:.4f} (±{s['std']:.4f})", 0))
                else:
                    score += 5
                    details.append(("  ⚠️ No score history found", 5))

                # 5. Model age
                model_path = os.path.join(model_dir, "ensemble_model.joblib")
                mod_time = os.path.getmtime(model_path)
                age_hours = (time.time() - mod_time) / 3600
                if age_hours < 24:
                    score += 10
                    details.append((f"  ✅ Model is fresh ({age_hours:.0f}h old)", 10))
                elif age_hours < 168:
                    score += 7
                    details.append((f"  ✅ Model is recent ({age_hours:.0f}h old)", 7))
                else:
                    score += 3
                    details.append((f"  ⚠️ Model is old ({age_hours / 24:.0f} days)", 3))

            except Exception as e:
                score += 5
                details.append((f"  ⚠️ Could not inspect model: {e}", 5))

        elif model_files['basic']:
            score += 10
            details.append(("⚠️ Only basic model (no ensemble)", 10))
        else:
            details.append(("❌ No trained model found!", 0))
            details.append(("   Run: python3 train_model.py saved", 0))

        # 6. Walk-forward
        wf_exists = os.path.exists(os.path.join(os.path.dirname(__file__), "saved_models", "walk_forward_results.json"))
        if wf_exists:
            score += 15
            details.append(("✅ Walk-forward validation done", 15))
        else:
            details.append(("⚠️ No walk-forward validation", 0))

        self.scores['ml_model'] = min(score, 100)
        self.details['ml_model'] = details
        return min(score, 100)

    def evaluate_data_quality(self):
        """ارزیابی کیفیت داده"""
        score = 0
        details = []

        data_info = self.check_data_exists()

        if not data_info['exists']:
            details.append(("❌ No data downloaded!", 0))
            details.append(("   Run: python3 main.py --mode download", 0))
            self.scores['data'] = 0
            self.details['data'] = details
            return 0

        # 1. تعداد فایل
        n_files = data_info['files']
        expected = len(self.config['symbols']) * 4  # 4 timeframes
        coverage = (n_files / expected) * 100 if expected > 0 else 0

        if coverage >= 100:
            score += 30
            details.append((f"✅ Full data coverage: {n_files}/{expected} files", 30))
        elif coverage >= 75:
            score += 20
            details.append((f"⚠️ Partial coverage: {n_files}/{expected} files", 20))
        else:
            score += 10
            details.append((f"❌ Low coverage: {n_files}/{expected} files", 10))

        # 2. سایز داده
        size_mb = data_info['total_size_mb']
        if size_mb >= 100:
            score += 25
            details.append((f"✅ Data size: {size_mb:.1f} MB (excellent)", 25))
        elif size_mb >= 30:
            score += 18
            details.append((f"✅ Data size: {size_mb:.1f} MB (good)", 18))
        elif size_mb >= 5:
            score += 10
            details.append((f"⚠️ Data size: {size_mb:.1f} MB (limited)", 10))
        else:
            score += 3
            details.append((f"❌ Data size: {size_mb:.1f} MB (too small)", 3))

        # 3. نمادها
        n_symbols = len(data_info['symbols'])
        if n_symbols >= 5:
            score += 20
            details.append((f"✅ {n_symbols} symbols covered", 20))
        elif n_symbols >= 3:
            score += 12
            details.append((f"⚠️ {n_symbols} symbols (need 5)", 12))
        else:
            score += 5
            details.append((f"❌ Only {n_symbols} symbols", 5))

        # 4. فرشنس
        data_dir = os.path.join(os.path.dirname(__file__), "data", "stored")
        csv_files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
        if csv_files:
            newest = max(os.path.getmtime(os.path.join(data_dir, f)) for f in csv_files)
            age_hours = (time.time() - newest) / 3600
            if age_hours < 24:
                score += 15
                details.append((f"✅ Data is fresh ({age_hours:.0f}h old)", 15))
            elif age_hours < 168:
                score += 10
                details.append((f"⚠️ Data is {age_hours / 24:.0f} days old", 10))
            else:
                score += 3
                details.append((f"❌ Data is {age_hours / 24:.0f} days old (stale!)", 3))

        # 5. بررسی کیفیت یه فایل
        try:
            import pandas as pd
            sample_file = os.path.join(data_dir, csv_files[0])
            df = pd.read_csv(sample_file, index_col=0, parse_dates=True, nrows=100)
            has_ohlcv = all(c in df.columns for c in ['open', 'high', 'low', 'close', 'volume'])
            null_pct = df.isnull().sum().sum() / (len(df) * len(df.columns)) * 100

            if has_ohlcv and null_pct < 1:
                score += 10
                details.append((f"✅ Data quality: clean ({null_pct:.1f}% nulls)", 10))
            elif has_ohlcv:
                score += 5
                details.append((f"⚠️ Data has {null_pct:.1f}% null values", 5))
            else:
                details.append((f"❌ Missing OHLCV columns!", 0))
        except:
            pass

        self.scores['data'] = min(score, 100)
        self.details['data'] = details
        return min(score, 100)

    def evaluate_strategy(self):
        """ارزیابی استراتژی"""
        score = 0
        details = []

        smc = self.config.get('smc', {})

        components = {
            'Market Structure (BOS/CHoCH)': True,
            'Order Blocks': True,
            'Fair Value Gaps': True,
            'Liquidity Zones': True,
            'Premium/Discount': smc.get('use_premium_discount', False),
            'Kill Zones': smc.get('use_kill_zones', False),
            'Wyckoff Analysis': smc.get('use_wyckoff', False),
            'Liquidity Sweep': smc.get('use_liquidity_sweep', False),
            'Breaker Blocks': smc.get('use_breaker_blocks', False),
            'Displacement': smc.get('use_displacement', False),
            'Inducement': smc.get('use_inducement', False),
            'Optimal Entry': smc.get('use_optimal_entry', False),
            'Volume Profile': self.config.get('volume_profile', {}).get('enabled', False),
        }

        active = sum(1 for v in components.values() if v)
        total = len(components)

        for name, enabled in components.items():
            emoji = "✅" if enabled else "❌"
            details.append((f"  {emoji} {name}", 0))

        score = int((active / total) * 60)
        details.insert(0, (f"Active modules: {active}/{total}", score))

        # Multi-timeframe
        tfs = self.config.get('timeframes', {})
        n_tf = len([v for v in tfs.values() if v])
        if n_tf >= 4:
            score += 15
            details.append((f"✅ {n_tf} timeframes configured", 15))
        elif n_tf >= 2:
            score += 8
            details.append((f"⚠️ Only {n_tf} timeframes", 8))

        # Risk management
        risk = self.config.get('risk', {})
        risk_features = [
            ('max_risk_per_trade', risk.get('max_risk_per_trade', 0) > 0),
            ('max_drawdown', risk.get('max_drawdown', 0) > 0),
            ('max_daily_loss', risk.get('max_daily_loss', 0) > 0),
            ('kelly_sizing', risk.get('position_size_method') == 'kelly'),
            ('correlation_filter', risk.get('max_correlation', 0) > 0),
        ]
        risk_score = sum(1 for _, v in risk_features if v)
        score += risk_score * 3
        details.append((f"✅ Risk features: {risk_score}/{len(risk_features)}", risk_score * 3))

        # Trailing & partial TP
        if self.config.get('trailing_stop', {}).get('enabled'):
            score += 5
            details.append(("✅ Trailing stop enabled", 5))
        if self.config.get('partial_tp', {}).get('enabled'):
            score += 5
            details.append(("✅ Partial take profit enabled", 5))

        self.scores['strategy'] = min(score, 100)
        self.details['strategy'] = details
        return min(score, 100)

    def evaluate_backtest(self):
        """ارزیابی نتایج بکتست"""
        score = 0
        details = []

        bt_info = self.check_backtest_results()
        if not bt_info['exists']:
            details.append(("❌ No backtest results!", 0))
            details.append(("   Run: python3 run_backtest.py saved", 0))
            self.scores['backtest'] = 0
            self.details['backtest'] = details
            return 0

        score += 20
        details.append((f"✅ Backtest results found ({bt_info['total_files']} files)", 20))

        # بررسی trades
        trades_path = os.path.join(os.path.dirname(__file__), "data", "stored", "trades.json")
        paper_path = os.path.join(os.path.dirname(__file__), "data", "stored", "paper_trades.json")

        for path, name in [(trades_path, "Backtest"), (paper_path, "Paper")]:
            if os.path.exists(path):
                try:
                    with open(path) as f:
                        trades = json.load(f)

                    if trades:
                        n_trades = len(trades)
                        wins = len([t for t in trades if float(t.get('pnl', 0)) > 0])
                        total_pnl = sum(float(t.get('pnl', 0)) for t in trades)
                        win_rate = (wins / n_trades) * 100 if n_trades > 0 else 0

                        details.append((f"\n  📊 {name} Results:", 0))
                        details.append((f"    Trades: {n_trades}", 0))

                        if win_rate >= 55:
                            score += 20
                            details.append((f"    ✅ Win Rate: {win_rate:.1f}%", 20))
                        elif win_rate >= 45:
                            score += 10
                            details.append((f"    ⚠️ Win Rate: {win_rate:.1f}%", 10))
                        else:
                            score += 3
                            details.append((f"    ❌ Win Rate: {win_rate:.1f}%", 3))

                        if total_pnl > 0:
                            score += 20
                            details.append((f"    ✅ Total PnL: ${total_pnl:.2f}", 20))
                        else:
                            score += 3
                            details.append((f"    ❌ Total PnL: ${total_pnl:.2f}", 3))

                        pnls = [float(t.get('pnl', 0)) for t in trades]
                        if len(pnls) > 1:
                            win_pnls = [p for p in pnls if p > 0]
                            loss_pnls = [p for p in pnls if p <= 0]
                            if loss_pnls and sum(p for p in loss_pnls) != 0:
                                pf = abs(sum(win_pnls)) / abs(sum(loss_pnls))
                                if pf >= 1.5:
                                    score += 15
                                    details.append((f"    ✅ Profit Factor: {pf:.2f}", 15))
                                elif pf >= 1.0:
                                    score += 8
                                    details.append((f"    ⚠️ Profit Factor: {pf:.2f}", 8))
                                else:
                                    details.append((f"    ❌ Profit Factor: {pf:.2f}", 0))

                        break  # فقط یکی رو بررسی کن
                except:
                    pass

        if score <= 20:
            score += 10
            details.append(("  ⚠️ Run backtest for detailed evaluation", 0))

        self.scores['backtest'] = min(score, 100)
        self.details['backtest'] = details
        return min(score, 100)

    def evaluate_infrastructure(self):
        """ارزیابی زیرساخت"""
        score = 0
        details = []

        # Python version
        import platform
        py_ver = platform.python_version()
        py_major = int(py_ver.split('.')[0])
        py_minor = int(py_ver.split('.')[1])
        if py_major >= 3 and py_minor >= 10:
            score += 15
            details.append((f"✅ Python {py_ver}", 15))
        elif py_major >= 3 and py_minor >= 8:
            score += 12
            details.append((f"✅ Python {py_ver}", 12))
        else:
            score += 5
            details.append((f"⚠️ Python {py_ver} (upgrade recommended)", 5))

        # Required packages
        packages = {
            'ccxt': 'ccxt', 'pandas': 'pandas', 'numpy': 'numpy',
            'sklearn': 'scikit-learn', 'yaml': 'pyyaml', 'joblib': 'joblib',
            'requests': 'requests', 'tabulate': 'tabulate', 'colorama': 'colorama'
        }
        installed = 0
        for pkg, name in packages.items():
            try:
                __import__(pkg)
                installed += 1
            except:
                details.append((f"  ❌ Missing: {name}", 0))

        pkg_pct = (installed / len(packages)) * 100
        score += int(pkg_pct * 0.3)
        details.append((f"✅ Packages: {installed}/{len(packages)} installed", int(pkg_pct * 0.3)))

        # Optional packages
        optional = {'matplotlib': False, 'seaborn': False}
        for pkg in optional:
            try:
                __import__(pkg)
                optional[pkg] = True
                score += 5
            except:
                pass
        opt_count = sum(1 for v in optional.values() if v)
        details.append((f"{'✅' if opt_count == 2 else '⚠️'} Optional: {opt_count}/{len(optional)} (matplotlib, seaborn)", 0))

        # Exchange connection
        exchange_name = self.config['exchange']['name']
        details.append((f"  Exchange: {exchange_name}", 0))

        has_api = (self.config['exchange'].get('api_key', 'YOUR') not in ('YOUR_API_KEY', 'YOUR_TOOBIT_API_KEY_HERE', ''))
        if has_api:
            score += 15
            details.append(("✅ API key configured", 15))
        else:
            details.append(("⚠️ No API key (paper/backtest only)", 0))

        # Notifications
        notif = self.config.get('notifications', {})
        has_telegram = bool(notif.get('telegram_token'))
        has_discord = bool(notif.get('discord_webhook'))
        if has_telegram or has_discord:
            score += 10
            details.append(("✅ Notifications configured", 10))
        else:
            details.append(("⚠️ No notifications set up", 0))

        # Directories
        dirs = ['logs', 'backtest_results', 'saved_models', 'data/stored']
        for d in dirs:
            path = os.path.join(os.path.dirname(__file__), d)
            if not os.path.exists(path):
                os.makedirs(path, exist_ok=True)
        score += 5
        details.append(("✅ Directory structure OK", 5))

        self.scores['infrastructure'] = min(score, 100)
        self.details['infrastructure'] = details
        return min(score, 100)

    def run_full_evaluation(self):
        """اجرای ارزیابی کامل"""
        print(f"\n{Fore.CYAN}{'═' * 70}")
        print(f"  🧠 SMART MONEY BOT - MODEL & SYSTEM EVALUATION")
        print(f"  ⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'═' * 70}{Style.RESET_ALL}\n")

        # Run evaluations
        ml_score = self.evaluate_ml_model()
        data_score = self.evaluate_data_quality()
        strat_score = self.evaluate_strategy()
        bt_score = self.evaluate_backtest()
        infra_score = self.evaluate_infrastructure()

        # Weighted overall
        weights = {
            'ml_model': 0.25,
            'data': 0.15,
            'strategy': 0.25,
            'backtest': 0.25,
            'infrastructure': 0.10
        }

        overall = sum(self.scores.get(k, 0) * w for k, w in weights.items())

        # Print results
        categories = [
            ('🧠 ML Model', 'ml_model', ml_score),
            ('📊 Data Quality', 'data', data_score),
            ('🎯 Strategy', 'strategy', strat_score),
            ('📈 Backtest Results', 'backtest', bt_score),
            ('🔧 Infrastructure', 'infrastructure', infra_score),
        ]

        for name, key, score in categories:
            print(f"{Fore.CYAN}┌{'─' * 68}┐{Style.RESET_ALL}")
            print(f"{Fore.CYAN}│{Style.RESET_ALL} {name:20s} {self._bar(score)} {self._grade(score)}")
            print(f"{Fore.CYAN}├{'─' * 68}┤{Style.RESET_ALL}")
            for detail, pts in self.details.get(key, []):
                pts_str = f"(+{pts})" if pts > 0 else ""
                print(f"{Fore.CYAN}│{Style.RESET_ALL}   {detail:50s} {pts_str}")
            print(f"{Fore.CYAN}└{'─' * 68}┘{Style.RESET_ALL}")
            print()

        # Overall
        print(f"{Fore.CYAN}{'═' * 70}{Style.RESET_ALL}")
        print(f"\n  {'OVERALL SCORE':20s} {self._bar(overall)}")
        print(f"\n  {'LEVEL':20s} {self._level(overall)}")
        print(f"  {'GRADE':20s} {self._grade(overall)}")
        print()

        # Recommendations
        print(f"{Fore.YELLOW}  📋 RECOMMENDATIONS:{Style.RESET_ALL}")

        if ml_score < 30:
            print(f"  {Fore.RED}→ Train ML model: python3 train_model.py saved{Style.RESET_ALL}")
        if data_score < 30:
            print(f"  {Fore.RED}→ Download data: python3 main.py --mode download{Style.RESET_ALL}")
        if bt_score < 30:
            print(f"  {Fore.RED}→ Run backtest: python3 run_backtest.py saved{Style.RESET_ALL}")
        if ml_score >= 30 and data_score >= 30 and bt_score < 30:
            print(f"  {Fore.YELLOW}→ Run backtest to see real performance{Style.RESET_ALL}")
        if overall >= 60 and bt_score >= 40:
            print(f"  {Fore.GREEN}→ Ready for paper trading: python3 run_paper.py online{Style.RESET_ALL}")
        if overall >= 75 and bt_score >= 60:
            print(f"  {Fore.GREEN}→ Consider live trading (dry run first!){Style.RESET_ALL}")

        if overall >= 70:
            print(f"\n  {Fore.GREEN}🎉 Your bot is in good shape!{Style.RESET_ALL}")
        elif overall >= 50:
            print(f"\n  {Fore.YELLOW}⚠️ Bot needs some improvements{Style.RESET_ALL}")
        else:
            print(f"\n  {Fore.RED}❌ Bot is not ready yet - follow recommendations above{Style.RESET_ALL}")

        print(f"\n{Fore.CYAN}{'═' * 70}{Style.RESET_ALL}\n")

        return overall


import time

if __name__ == '__main__':
    evaluator = ModelEvaluator()
    evaluator.run_full_evaluation()
