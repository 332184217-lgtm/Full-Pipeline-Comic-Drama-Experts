# -*- coding: utf-8 -*-
"""check_timing.py 回归测试：审计报告的 15 个缺陷逐条验证。"""
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(r"C:/Users/Administrator/.workbuddy/plugins/marketplaces/my-experts/plugins/script-writing-studio/skills/storyboard-compressor/scripts/check_timing.py")
TMP = Path(tempfile.mkdtemp(prefix="t_"))

CASES = []


def case(name, body, args=(), expect_in=(), expect_exit=None):
    CASES.append((name, body, list(args), expect_in, expect_exit))


# 1 正常卡：应通过
case("正常两镜", """### S01-SEG01 [推进信息] 5s
[0-3s]｜近景 平视 固定；她把杯子放下，抬眼看他；台词：她（压低）：「你早就知道了」
[3-5s]｜中景 平视 固定；他站着不动，手垂在身侧；无台词
""", expect_in=["通过"], expect_exit=0)

# 2 卡头带区间：必须仍是新卡，不能吞成镜头
case("卡头带区间", """S01-SEG01 [推进信息] 6s
[0-3s]｜近景 固定；她说话；无台词
[3-6s]｜中景 固定；他低头；无台词
S01-SEG02 [推进信息] 0-6s
[0-3s]｜近景 固定；她转身；无台词
[3-6s]｜中景 固定；门关上；无台词
""", expect_in=["卡 2 张"], expect_exit=0)

# 3 卡长对账：卡头 10s，镜头只有 5s
case("卡长对不上", """S01-SEG01 [推进信息] 10s
[0-3s]｜近景 固定；她说话；无台词
[3-5s]｜中景 固定；他低头；无台词
""", expect_in=["镜头合计 5s"], expect_exit=2)

# 4 正文里的 20–30 秒 不能被当镜头
case("正文误判", """这场戏要有节奏，每 20–30 秒一个情绪点，单镜 2–3 秒。

S01-SEG01 [推进信息] 5s
[0-3s]｜近景 固定；她说话；无台词
[3-5s]｜中景 固定；他低头；无台词
""", expect_in=["镜头 2 个"], expect_exit=0)

# 5 时间码写法
case("时间码", """S01-SEG01 [推进信息] 3s
[0:00-0:03]｜近景 固定；她说话；无台词
""", expect_in=["镜头 1 个"], expect_exit=0)

# 6 裸冒号台词超时：3 秒镜头 25 字
case("裸冒号台词", """S01-SEG01 [推进信息] 3s
[0-3s]｜近景 固定；她说话；她：这三年我一直在等你把这件事说清楚现在真的不必了
""", expect_in=["口型对不上"], expect_exit=2)

# 7 引号混用：两种都要计（2 秒塞 20 字，单镜就该爆）
case("引号混用", """S01-SEG01 [推进信息] 4s
[0-2s]｜近景 固定；她说话；台词：她「我昨天下午三点就到了车站」他"你为什么不提前打电话给我"
[2-4s]｜中景 固定；他低头；无台词
""", expect_in=["口型对不上"], expect_exit=2)

# 8 卡头约数
case("卡头约数", """S01-SEG01 [推进信息] 约5秒
[0-3s]｜近景 固定；她说话；无台词
[3-5s]｜中景 固定；他低头；无台词
""", expect_in=["改成纯数字"], expect_exit=None)

# 9 三个 1.8s 插入镜：不该算 1 秒档配额
case("1.8s不算1秒档", """S01-SEG01 [推进信息] 8s
[0-1.8s]｜特写 固定；指节扣紧桌面；无台词
[1.8-3.6s]｜特写 固定；杯底一圈水痕；无台词
[3.6-5.4s]｜特写 固定；信封边缘起毛；无台词
[5.4-8s]｜中景 固定；他站着；无台词
""", expect_in=[], expect_exit=None)

# 10 即梦 2.5 档：30 秒一卡直出，不许再被当成超长
case("即梦2.5的30秒卡", """S01-SEG01 [推进信息] 28s
[0-9s]｜全景 固定；他站在门口；无台词
[9-19s]｜中景 固定；他走进来坐下；无台词
[19-28s]｜近景 固定；她抬眼看他；无台词
""", args=["--platform", "seedance25"], expect_in=["通过"], expect_exit=0)

# 10b 即梦 2.0 档：16 秒必须被拦（超 15s 上限）
case("即梦2.0的16秒卡", """S01-SEG01 [推进信息] 16s
[0-8s]｜全景 固定；他站在门口；无台词
[8-16s]｜中景 固定；他走进来坐下；无台词
""", args=["--platform", "seedance20"], expect_in=["超过平台上限"], expect_exit=2)

# 10c 区间档不是定点档：8 秒在 2.0 上合法（旧版当定点档时曾被误判）
case("即梦2.0的8秒卡", """S01-SEG01 [推进信息] 8s
[0-8s]｜中景 固定；他站着；无台词
""", args=["--platform", "seedance20"], expect_in=["通过"], expect_exit=0)

# 11 「即梦」不能再当平台名：必须报参数错并指路，不许静默按 10 秒算
case("平台名jimeng须报参数错", """S01-SEG01 [推进信息] 7s
[0-7s]｜中景 固定；他站着；无台词
""", args=["--platform", "jimeng"], expect_in=["seedance25"], expect_exit=4)

# 12 空文件
case("空文件", "   \n", expect_in=["文件为空"], expect_exit=3)

# 13 卡头有长无镜头
case("有卡无镜头", """S01-SEG01 [推进信息] 5s
""", expect_in=["没有镜头行"], expect_exit=None)

# 14 修容词豁免：缓慢推镜 豁免，缓慢推门 不豁免
case("缓慢推门", """S01-SEG01 [推进信息] 5s
[0-5s]｜中景 固定；他缓慢推门走进来；无台词
""", expect_in=["修容词「缓慢」"], expect_exit=None)

case("缓慢推镜", """S01-SEG01 [推进信息] 5s
[0-5s]｜中景 缓慢推镜；他坐在那里；无台词
""", expect_in=[], expect_exit=None)

# 15 毒词报镜号
case("毒词定位", """S01-SEG01 [推进信息] 5s
[0-2s]｜中景 固定；他站着；无台词
[2-5s]｜近景 固定；她眼眶发红；无台词
""", expect_in=["第 2 镜", "眼眶发红"], expect_exit=2)

fails = 0
for name, body, args, expect_in, expect_exit in CASES:
    p = TMP / f"{abs(hash(name))}.md"
    p.write_text(body, encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(p)] + args,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    miss = [k for k in expect_in if k not in out]
    bad_exit = expect_exit is not None and r.returncode != expect_exit
    ok = not miss and not bad_exit
    if not ok:
        fails += 1
    print(f"{'OK  ' if ok else 'FAIL'} {name:<14} exit={r.returncode}"
          + (f"  缺:{miss}" if miss else "")
          + (f"  期望exit={expect_exit}" if bad_exit else ""))
    if not ok:
        for ln in out.strip().splitlines()[:6]:
            print("     |", ln)

print(f"\n{len(CASES) - fails}/{len(CASES)} 通过")
sys.exit(1 if fails else 0)
