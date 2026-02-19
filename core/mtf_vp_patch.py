"""
این پچ رو به multi_timeframe.py اضافه کن
یا از این اسکریپت استفاده کن
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Read current file
mtf_path = os.path.join(os.path.dirname(__file__), 'core', 'multi_timeframe.py')
with open(mtf_path, 'r') as f:
    content = f.read()

# Check if VP already added
if 'volume_profile' in content and 'VolumeProfile' in content:
    print("✅ Volume Profile already integrated in MTF!")
else:
    # Add import
    old_import = "from core.optimal_entry import OptimalEntry"
    new_import = """from core.optimal_entry import OptimalEntry
from core.volume_profile import VolumeProfile"""

    content = content.replace(old_import, new_import)

    # Add to __init__
    old_init = "self.ote = OptimalEntry(config) if smc_cfg.get('use_optimal_entry', True) else None"
    new_init = """self.ote = OptimalEntry(config) if smc_cfg.get('use_optimal_entry', True) else None
        self.vp = VolumeProfile(config) if config.get('volume_profile', {}).get('enabled', True) else None"""

    content = content.replace(old_init, new_init)

    # Add to analyze_single_tf
    old_sweep = """        if self.sweep:
            all_levels = liq_result.get('all_levels', [])
            result['liquidity_sweep'] = self.sweep.analyze(df, all_levels, swing_points)
        else:
            result['liquidity_sweep'] = None

        return result"""

    new_sweep = """        if self.sweep:
            all_levels = liq_result.get('all_levels', [])
            result['liquidity_sweep'] = self.sweep.analyze(df, all_levels, swing_points)
        else:
            result['liquidity_sweep'] = None

        # Volume Profile
        if self.vp:
            result['volume_profile'] = self.vp.analyze(df)
        else:
            result['volume_profile'] = None

        return result"""

    content = content.replace(old_sweep, new_sweep)

    # Add VP to empty analysis
    old_empty_end = "            'liquidity_sweep': None\n        }"
    new_empty_end = """            'liquidity_sweep': None,
            'volume_profile': None
        }"""

    content = content.replace(old_empty_end, new_empty_end)

    # Add VP to confluence scoring
    old_kz_check = "        # === 12. Kill Zone Check ==="
    new_vp_section = """        # === 12. Volume Profile (weight: 2) ===
        for tf_name, tf_data in [('higher', higher), ('mid', mid)]:
            vp_data = tf_data.get('volume_profile')
            if vp_data:
                vp_modifier = vp_data.get('score_modifier', 0)
                score += vp_modifier
                if vp_modifier != 0:
                    reasons.append(f"VP {vp_data['bias']} ({vp_modifier:+.1f})")

                # POC proximity
                poc = vp_data.get('poc', {})
                if poc:
                    poc_dist = abs(current_price - poc['price']) / (current_price + 1e-10)
                    if poc_dist < 0.005:
                        score += 1 if score > 0 else -1
                        reasons.append(f"At POC ({tf_name})")

                # Delta divergence
                delta = vp_data.get('delta')
                if delta and delta.get('divergence') != 'none':
                    div = delta['divergence']
                    if div == 'bullish':
                        score += 1.5
                        reasons.append("VP bullish divergence (+1.5)")
                    elif div == 'bearish':
                        score -= 1.5
                        reasons.append("VP bearish divergence (-1.5)")

                # Institutional activity
                inst = vp_data.get('institutional')
                if inst and inst.get('dominant_direction') != 'neutral':
                    dom = inst['dominant_direction']
                    if dom == 'bullish':
                        score += 1
                        reasons.append("Institutional buying (+1)")
                    elif dom == 'bearish':
                        score -= 1
                        reasons.append("Institutional selling (-1)")

                confluence['components']['volume_profile'] = vp_data
                break  # فقط یه تایم‌فریم کافیه

        # === 13. Kill Zone Check ==="""

    content = content.replace(old_kz_check, new_vp_section)

    with open(mtf_path, 'w') as f:
        f.write(content)

    print("✅ Volume Profile integrated into MultiTimeframeAnalyzer!")

print("\nDone! Volume Profile is now part of the analysis pipeline.")
