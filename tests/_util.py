"""测试公共工具：调用 lint、动态造单元稿。

零依赖（只用 stdlib）。lint 通过子进程调用，不 import——避免 sys.path 污染，
也保证测的是「命令行真实行为」而不是内部函数。
"""
import itertools
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- 临时目录
# 为什么不用 tempfile.mkdtemp：
# 它在 Windows 上建出来的是 mode 0o700 的目录，父目录继承来的 ACL 到这一层就断了，
# 在本机 DSH 沙箱下**子进程连自己的文件都写不进去**（PermissionError: 剧本.txt）。
# 实测：mkdtemp 里写失败 / chmod 也失败（改权限本身就被拒）；而 os.mkdir 用默认
# 权限建出来的目录能正常写。这不是被测代码的问题，是环境限制，所以只在测试侧绕。
# 放在这里而不是各测试里各写一遍：13 个测试文件里有 9 个自己调了 mkdtemp。
_mkdtemp_seq = itertools.count()


def mkdtemp(suffix=None, prefix=None, dir=None):
    """os.mkdir 版 mkdtemp：默认权限，本机沙箱下可写。语义对齐 tempfile.mkdtemp。"""
    base = Path(dir) if dir else Path(tempfile.gettempdir())
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    while True:
        p = base / f"{(prefix or 'tmp')}{next(_mkdtemp_seq)}{suffix or ''}"
        if not p.exists():
            os.mkdir(p)
            return str(p)


# 让直接调 tempfile.mkdtemp 的测试也能跑：在 import _util 的进程里替换掉。
# 不 import _util 的测试（如 test_silent_fail）由 conftest 式的 sitecustomize 管不了，
# 所以那类测试走 tests/conftest_mkdtemp.py 的显式 import。
tempfile.mkdtemp = mkdtemp
LINT = ROOT / "skills/cinematic-storyboard-prompt/scripts/storyboard_lint.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

# ---------------------------------------------------------------- 生产样本根
# 照雪行 40 集分镜样本（库外生产语料，测试用只读输入，不是判据源）。
# 2026-12 目录从库根移至 ai漫剧学习资料/剧本写作/ 下，按候选顺序探测：
ZHAO_CANDIDATES = [
    ROOT / "照雪行40集分镜",                       # 历史位置（符号链接或回归旧布局时命中）
    ROOT / "ai漫剧学习资料/剧本写作/照雪行40集分镜",  # 2026-12 起实际位置
]

def zhao_board():
    """返回照雪行样本目录 Path；都找不到时返回第一个候选（让测试走既有 FileNotFoundError 路径）。"""
    for c in ZHAO_CANDIDATES:
        if c.is_dir():
            return c
    return ZHAO_CANDIDATES[0]

ZHAO = zhao_board()
GOLDEN = Path(__file__).resolve().parent / "golden"


def run_lint(path, *args):
    """跑 lint，返回 (合并后的输出, 退出码)。"""
    p = subprocess.run(
        [sys.executable, str(LINT), str(path), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return (p.stdout or "") + (p.stderr or ""), p.returncode


def make_unit(n_shots, per_shot, scene="1-1 测试场", decl=None, tmpdir=None):
    """造一份带「生成单元」头的稿子，返回路径。

    n_shots 个镜头、每镜 per_shot 秒。decl 是单元头声明时长（默认 = n*per_shot）。
    """
    total = n_shots * per_shot
    decl = total if decl is None else decl
    lines = [f"### 生成单元 01 ｜ {decl:.1f} 秒 ｜ 覆盖 镜头 1-{n_shots} ｜ 场 {scene}", ""]
    t = 0.0
    for i in range(1, n_shots + 1):
        lines.append(f"[{t:.1f}-{t + per_shot:.1f}] 镜头{i}｜固定机位 中景：人物站在门口")
        t += per_shot
    lines += ["", "全局约束：不换脸 / 不换衣 / 不跳场景 / 不丢道具", ""]
    d = Path(tmpdir) if tmpdir else Path(tempfile.mkdtemp())
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"unit_{n_shots}x{per_shot}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
