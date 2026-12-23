"""Check current document wording only; this is not a storyboard lint rule."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
grammar = (root / 'skills/cinematic-storyboard-prompt/references/shot-grammar.md').read_text(encoding='utf-8')
checklist = (root / 'skills/cinematic-storyboard-prompt/references/cinematic-checklist.md').read_text(encoding='utf-8')
a7 = next(line for line in checklist.splitlines() if line.startswith('| A7 |'))
checks = {
    'summary_uses_ge30': '机位角度变化须 ≥30°' in grammar,
    'no_strict_gt30_current_rule': '须 >30°' not in grammar,
    'a7_exact30_meets_angle_threshold': '恰好 30°满足角度阈值' in a7,
    'a7_missing_evidence_unproven': '未证成' in a7,
    'a7_distinguishes_known_failure': '不通过' in a7,
    'a7_no_pending_threshold_decision': '待裁决' not in a7 and '口径冲突' not in a7,
    'compensation_rule_preserved': '机位角差 ≥30°；不够时用**焦段显著变化**或**景别差 ≥2 级**补偿' in grammar,
}
print(json.dumps({'scope': 'current rule documents only; no production quality claim', 'checks': checks}, ensure_ascii=False, indent=2))
raise SystemExit(0 if all(checks.values()) else 1)
