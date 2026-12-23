from pathlib import Path
import hashlib
import re

root = Path(__file__).resolve().parents[2]
source = root / "work" / "_v2" / "第10集_v2.md"
out = root / "work" / "r124-evidence" / "第10集_v2-B4隔离候选.md"
expected = "575b77b45cbe5842606654d57498083a0d5b8f8f38223e17c0e2652b5ad6e8aa"
raw = source.read_bytes()
actual = hashlib.sha256(raw).hexdigest()
if actual != expected:
    raise SystemExit(f"拒绝试验：基线哈希变化 {actual}")
text = raw.decode("utf-8")
lines = text.splitlines()

insert_rows = [
    "| 37 | 中近景／侧后平视／50mm | 短促跟进后停住，承接第9集末镜萧浪位于沈照侧后（动机：克制） | 日光自窗棂斜切入室，金砖地面反射冷光，空气中浮尘在光柱里缓慢翻滚。萧浪肩背骤紧，抬手欲拦；见吸功仍在继续便停住，收回手按在剑鞘上，保持侧后护位。 | 环境音空阔殿宇的回响、衣袍摩擦金砖的窸窣。 | 1.5 | 日光自窗棂斜切入室，金砖地面反射冷光，空气中浮尘在光柱里缓慢翻滚 | 萧浪起手欲拦后收、按剑护法 | 惊疑 / 快节奏 | 反应插入；不改变沈照与赵横的内力连接状态，接回沈照持续承受吸功。 |",
    "| 38 | 近景／平视（眼高）／85mm | 轻微横移后停住，按第9集末镜陆霜白在神像阴影边的站位取景（动机：探查） | 日光自窗棂斜切入室，金砖地面反射冷光，空气中浮尘在光柱里缓慢翻滚。陆霜白手压在腰间短刀刀柄上，向后退半步；目光在沈照与赵横之间来回移动。 | 环境音空阔殿宇的回响、衣袍摩擦金砖的窸窣。 | 1.5 | 日光自窗棂斜切入室，金砖地面反射冷光，空气中浮尘在光柱里缓慢翻滚 | 陆霜白压刀后退、视线在二人间往返 | 紧绷 / 快节奏 | 反应插入；保持交接单记录的腰间短刀状态，接回持续吸功。 |",
]

out_lines = []
in_seg06 = False
inserted = False
in_source = False
for line in lines:
    if line.startswith("### 段落 06"):
        in_seg06 = True
        line = line.replace("10.5 秒", "13.5 秒").replace("覆盖 镜头 36–40", "覆盖 镜头 36–42")
    elif line.startswith("### 段落 07"):
        in_seg06 = False
        line = line.replace("覆盖 镜头 41–47", "覆盖 镜头 43–49")
    elif line.startswith("### 段落 08"):
        line = line.replace("覆盖 镜头 48–54", "覆盖 镜头 50–56")
    elif line.startswith("### 段落 09"):
        line = line.replace("覆盖 镜头 55–62", "覆盖 镜头 57–64")
    elif line.startswith("### 段落 10"):
        line = line.replace("覆盖 镜头 63–64", "覆盖 镜头 65–66")

    if line.startswith("> 〔原文"):
        in_source = True
    if in_source and line.startswith("| 镜号"):
        in_source = False

    if line.startswith("| "):
        m = re.match(r"^\|\s*(\d+)\s*\|", line)
        if m:
            n = int(m.group(1))
            if in_seg06 and n == 36 and not inserted:
                out_lines.append(line)
                out_lines.extend(insert_rows)
                inserted = True
                continue
            if n >= 37:
                line = re.sub(r"^\|\s*\d+\s*\|", f"| {n + 2} |", line, count=1)

    if not in_source and not line.startswith("### 段落") and not line.startswith("| "):
        def shift_mirror_ref(match):
            first = int(match.group(2))
            second = match.group(4)
            shifted_first = first + 2 if first >= 37 else first
            if second is None:
                return f"{match.group(1)}{shifted_first}"
            second_value = int(second)
            shifted_second = second_value + 2 if second_value >= 37 else second_value
            return f"{match.group(1)}{shifted_first}{match.group(3)}{shifted_second}"
        line = re.sub(r"(镜\s*)(\d+)(?:(\s*(?:[–—-]|与)\s*)(\d+))?", shift_mirror_ref, line)

    line = line.replace("10 段 / 64 镜", "10 段 / 66 镜")
    line = line.replace("第 28/64 镜（44%）", "第 28/66 镜（42.4%）")
    out_lines.append(line)

if not inserted:
    raise SystemExit("未能定位镜36插入点，未写试验副本")
trial = "\n".join(out_lines) + "\n"
old_meta = (
    "▸ 人物：赵横（见画面）／沈照（见画面）\n"
    "▸ 关键物：沈照扣在肩井穴上的左手（自始至终没松）｜赵横的血色（逐镜褪去，不回）｜沈照破衣与长发（被气流吹起，方向固定朝身后）\n"
    "▸ 参考：@图1 = 赵横｜@图2 = 沈照｜@图3 = 破庙大殿"
)
new_meta = (
    "▸ 人物：赵横（见画面）／沈照（见画面）／萧浪（见画面）／陆霜白（见画面）\n"
    "▸ 关键物：沈照扣在肩井穴上的左手（自始至终没松）｜赵横的血色（逐镜褪去，不回）｜沈照破衣与长发（被气流吹起，方向固定朝身后）｜萧浪长剑（镜 37 按在剑鞘上）｜陆霜白短刀（镜 38 手压在腰间刀柄上）\n"
    "▸ 参考：@图1 = 赵横｜@图2 = 沈照｜@图7 = 陆霜白｜@图8 = 萧浪｜@图3 = 破庙大殿"
)
if trial.count(old_meta) != 1:
    raise SystemExit("段06元数据未唯一匹配，拒绝写候选")
trial = trial.replace(old_meta, new_meta, 1)
out.write_text(trial, encoding="utf-8", newline="\n")
print(f"baseline_sha256={actual}")
print(f"trial={out}")
print(f"trial_sha256={hashlib.sha256(out.read_bytes()).hexdigest()}")
print("inserted=2 shots; each 1.5s; segment06 10.5->13.5s; total 64->66 shots; parsed total 107->110s")
