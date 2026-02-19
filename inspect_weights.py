#!/usr/bin/env python3
"""
🔍 Weight Inspector
بررسی دقیق امتیازات یک Order Block
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from colorama import Fore, Style, init
init(autoreset=True)

def inspect_ob(ob):
    print(f"\n{Fore.CYAN}{'═' * 60}")
    print(f"  🔍 Order Block Inspection Report")
    print(f"{'═' * 60}{Style.RESET_ALL}")
    
    print(f"\n  📊 Basic Info:")
    print(f"     Price Zone: ${ob['low']:,.2f} - ${ob['high']:,.2f}")
    print(f"     Base Quality: {ob.get('quality', 0):.2f}")
    print(f"     Grade: {Fore.YELLOW}{ob.get('grade', '?')}{Style.RESET_ALL}")
    
    print(f"\n  ⚖️ Weighting Factors:")
    
    # 1. Freshness Check
    touches = ob.get('tested', 0)
    fresh_bonus = ob.get('freshness_bonus', 0)
    if touches == 0:
        print(f"     ✅ FRESH (Untouched): {Fore.GREEN}+{fresh_bonus:.0%} Bonus{Style.RESET_ALL}")
    else:
        print(f"     ❌ TOUCHED ({touches} times): {Fore.RED}Weight Reduced{Style.RESET_ALL}")
        
    # 2. Validations Breakdown
    vals = ob.get('validations', {})
    
    # Volume
    vol = vals.get('volume', {})
    vol_status = vol.get('status', 'unknown')
    vol_ratio = vol.get('ratio', 0)
    if 'strong' in vol_status:
        print(f"     ✅ Volume: {vol_status.upper()} ({vol_ratio:.1f}x) {Fore.GREEN}[+Score]{Style.RESET_ALL}")
    else:
        print(f"     ⚠️ Volume: {vol_status.upper()} ({vol_ratio:.1f}x)")

    # Displacement
    disp = vals.get('displacement', {})
    disp_ratio = disp.get('ratio', 0)
    if disp.get('status') in ['extreme', 'strong']:
         print(f"     ✅ Displacement: {disp['status'].upper()} ({disp_ratio:.1f} ATR) {Fore.GREEN}[+Score]{Style.RESET_ALL}")
    else:
         print(f"     ⚠️ Displacement: {disp.get('status', '?')} ({disp_ratio:.1f} ATR)")

    # FVG Check
    fvg = vals.get('fvg', {})
    if fvg.get('status') == 'created':
        print(f"     ✅ FVG Created: YES {Fore.GREEN}[+Score]{Style.RESET_ALL}")
    else:
        print(f"     ❌ FVG Created: NO")

    # BOS Check
    bos = vals.get('bos', {})
    if bos.get('status') == 'confirmed':
        print(f"     ✅ BOS Confirmed: YES {Fore.GREEN}[+Score]{Style.RESET_ALL}")
    else:
        print(f"     ⚠️ BOS Confirmed: NO/Pending")

    # Institutional
    inst = vals.get('institutional', {})
    if inst.get('status') == 'strong':
        print(f"     ✅ Institutional: {inst.get('consecutive', 0)} Candles {Fore.GREEN}[+Score]{Style.RESET_ALL}")
    
    print(f"\n  🚦 Final Verdict:")
    eff_q = ob.get('effective_quality', ob.get('quality', 0))
    eff_g = ob.get('effective_grade', ob.get('grade', '?'))
    
    if touches == 0 and eff_g in ['A+', 'A', 'B+']:
        print(f"     {Fore.GREEN}🌟 EXCELLENT FOR FIRST TOUCH ENTRY!{Style.RESET_ALL}")
    elif touches > 0:
        print(f"     {Fore.RED}⛔ SKIP: Already Touched (Not Fresh){Style.RESET_ALL}")
    else:
        print(f"     {Fore.YELLOW}⚠️ Quality too low or invalid{Style.RESET_ALL}")

if __name__ == '__main__':
    # Sample OB for testing
    test_ob = {
        'low': 68000, 'high': 68500,
        'quality': 0.75,
        'grade': 'A',
        'tested': 0,
        'fresh': True,
        'freshness_bonus': 0.15,
        'validations': {
            'volume': {'status': 'strong', 'ratio': 2.1},
            'displacement': {'status': 'strong', 'ratio': 1.8},
            'fvg': {'status': 'created', 'size': 0.5},
            'bos': {'status': 'confirmed'},
            'institutional': {'status': 'strong', 'consecutive': 3}
        }
    }
    inspect_ob(test_ob)
