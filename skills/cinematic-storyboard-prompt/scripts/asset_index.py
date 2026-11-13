#!/usr/bin/env python3
"""资产索引：把生成单元稿参考行里的实体，映射到具体的资产图文件。

## 为什么需要它

生成单元稿的参考行原来是：

    参考：沈照 黑衣人 雨巷（@图 编号需与资产表核对）

括号里是占位符。**投喂模型前必须回答「@图1 是哪个文件」**——这一步不做，
上传的参考图全靠人记，40 集 × 600 多个单元必然错配，角色一致性直接崩。

## 它怎么判

1. 扫描资产根下所有图片，按文件名（stem）建索引。
2. 从生成稿收集实体与引用次数。
3. 三分类：

   | 分类 | 判据 | 状态 |
   |:--|:--|:--|
   | 唯一命中 | 只有一个文件叫这个名字 | `已定`（自动认定） |
   | 多版本 | 同名多个文件且**尺寸不同** | `待确认`（可能是换了造型） |
   | 多版本·同尺寸 | 同名多个文件但尺寸相同 | `待确认`（多半是同图多格式） |
   | 无图 | 资产库里没有这个名字 | `无图` |

4. 产出 `资产索引.md`：人可读可改。**要改哪个版本，就把那一行状态改成 `已定`，
   其余候选改成 `弃用`。** 聚合器只认 `已定`。

## 用法

    python asset_index.py --assets "<资产根>" --scan "<生成稿目录>" --out "<索引.md>"
    python asset_index.py --check "<索引.md>" --scan "<生成稿目录>"

`--check` 只报告不写盘：索引里没定的、生成稿要但索引里没有的、索引里多余的行。

退出码：0 全部就绪；1 有待确认或无图；2 参数/路径错误。
"""

import argparse
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))   # 脚本可能被任意 cwd 调用
from _shared import force_utf8_stdout, read_text_any  # noqa: E402

# 资产根下的子目录 → 资产类型
SUBDIRS = {
    "人物": "角色",
    "人物/角色": "角色",
    "角色场景道具/角色": "角色",
    "场景": "场景",
    "角色场景道具/场景": "场景",
    "物品": "道具",
    "角色场景道具/道具": "道具",
}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}

REF_RE = re.compile(r"^参考[：:]\s*(.+?)\s*$")
# 原稿里「/」是并列分隔符（如「闪回·听雪楼 / 街道」），不是名字的一部分
SPLIT_RE = re.compile(r"[，,、/\s]+")
# 「闪回·X」是同一场景的闪回版本，与正片场景不是同一张图
FLASHBACK_RE = re.compile(r"^闪回[·・.]")

STATUS_OK = "已定"
STATUS_TBD = "待确认"
STATUS_NONE = "无图"
STATUS_DROP = "弃用"
STATUS_ACCEPT = "接受无图"   # 已知没有对应图，且**决定不挂**（挂错日夜比不挂更糟）


# ---------------------------------------------------------------- 图片尺寸

def image_size(p: Path):
    """读 PNG/JPEG 头拿像素尺寸。读不出返回 None。

    不引第三方库：本库脚本的约定是零依赖（见 tests/README.md）。
    """
    try:
        with open(p, "rb") as f:
            head = f.read(32)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return struct.unpack(">II", head[16:24])
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    b = f.read(1)
                    if not b:
                        return None
                    if b != b"\xff":
                        continue
                    m = f.read(1)
                    while m == b"\xff":
                        m = f.read(1)
                    if m in (b"\xc0", b"\xc1", b"\xc2", b"\xc3",
                             b"\xc5", b"\xc6", b"\xc7", b"\xc9",
                             b"\xca", b"\xcb", b"\xcd", b"\xce", b"\xcf"):
                        f.read(3)
                        h, w = struct.unpack(">HH", f.read(4))
                        return (w, h)
                    ln = struct.unpack(">H", f.read(2))[0]
                    f.seek(ln - 2, 1)
    except Exception:
        return None
    return None


# ---------------------------------------------------------------- 采集

def scan_assets(root: Path) -> dict:
    """{名称: [(类型, 相对路径, 尺寸, 字节数)]}"""
    idx: dict[str, list] = {}
    for sub, kind in SUBDIRS.items():
        d = root / sub
        if not d.is_dir():
            continue
        for p in d.glob("*"):
            if p.suffix.lower() not in IMG_EXT:
                continue
            idx.setdefault(p.stem, []).append(
                (kind, str(p.relative_to(root)).replace("\\", "/"),
                 image_size(p), p.stat().st_size)
            )
    return idx


def collect_entities(scan_dir: Path, alias: dict | None = None,
                     idx_all: dict | None = None) -> tuple[dict, int]:
    """{实体: 场次数}，扫**原稿**的「出场人物」与场头场景名。

    **必须从原稿扫，不能从生成稿扫。** 生成稿的参考行里已经写进了 `@图N = 名字`，
    再拿它当输入会把 `@图1`、`=`、`沈照｜@图3` 当成实体名——索引被自己的输出污染。
    （这不是理论风险，本轮真踩过：一跑就冒出 192 个「无图」实体。）

    原稿是唯一真源：镜头级八字段（`第NN集_分镜.txt`），聚合前后都不变。
    """
    try:
        from aggregate_units import (iter_files, parse_episode,
                                     CAST_STOPWORDS)
    except ImportError:
        sys.path.insert(0, str(Path(__file__).parent))
        from aggregate_units import (iter_files, parse_episode,
                                     CAST_STOPWORDS)

    files = iter_files(scan_dir)
    if not files:
        raise FileNotFoundError(
            f"{scan_dir} 下没找到「第N集_分镜.txt」。"
            "请指向原稿目录，不要指向生成稿目录（生成稿的 @图N 会污染索引）")

    ents: dict[str, int] = {}
    descs: list[str] = []
    for f in files:
        _ep, scenes = parse_episode(f)
        for sc in scenes:
            for t in re.sub(r"[，,、/]+", " ", sc.get("cast") or "").split():
                if t:
                    ents[t] = ents.get(t, 0) + 1
            # 场名里的「/」同样是并列：`5-2 闪回·听雪楼 / 街道 雨夜外` 是两个场景
            for nm in re.sub(r"[，,、/]+", " ", sc.get("name") or "").split():
                if nm:
                    ents[nm] = ents.get(nm, 0) + 1
            for sh in sc["shots"]:
                d = sh.get("desc") or ""
                if d:
                    descs.append(d)

    # 画面描述里出现、但不在 cast 里的资产角色名，也要有行。
    # 原稿「出场人物」只登记主要角色（全剧 19 个），刀疤脸、伙计、黑衣人甲乙丙、
    # 太医等 21 个配角在画面里出现却不在 cast 里。不补进来，他们永远拿不到参考图
    # ——实测 103 个镜头受影响，第01集就有「刀疤脸」（人工基线 `ep1_seedance_v40.md`
    # 明确给它挂了 @图2）。单字名（王/义/浪）与通用词（战斗/对手）排除，见 CAST_STOPWORDS。
    if idx_all and descs:
        blob = "\n".join(descs)
        for name, hits in idx_all.items():
            if name in ents or len(name) < 2 or name in CAST_STOPWORDS:
                continue
            if any(k == "角色" for k, *_ in hits) and name in blob:
                ents[name] = blob.count(name)
    # 别名指向的名称本身也要有一行，否则别名解析不到（它可能没在原稿里独立出现）
    if alias and idx_all:
        for target in set(alias.values()):
            if target in idx_all and target not in ents:
                ents[target] = 0
    return ents, len(files)


# ---------------------------------------------------------------- 分类

def classify(ents: dict, idx: dict) -> tuple[list, list, list]:
    """返回 (唯一命中, 多版本组, 无图)。每项都带引用次数，按次数降序。"""
    uniq, multi, none = [], [], []
    for name, n in sorted(ents.items(), key=lambda kv: -kv[1]):
        hits = idx.get(name)
        if not hits:
            none.append({"name": name, "n": n})
        elif len(hits) == 1:
            uniq.append({"name": name, "n": n, "hit": hits[0]})
        else:
            multi.append({"name": name, "n": n, "hits": hits})
    return uniq, multi, none


def suggest(hits: list) -> tuple[int | None, str]:
    """多版本里推荐哪一条，以及风险等级。返回 (下标, 理由)；下标 None = 不推荐。

    判据只有一条能站得住：**尺寸相同 = 同一张图的不同编码**，取无损/大的那份，
    这是纯工程选择（视觉无差别），可以自动定。

    **尺寸不同一律不推荐。** 实测踩过：`雨巷` 两个版本，2560×1440 那张是白天晴天，
    1672×941 那张才是「夜雨 + 灯笼暖光 + 湿滑反光」——项目《一致性锚点》要的是后者。
    **按尺寸选会选错。** 这类必须看画面或对照锚点，脚本不替人定。
    """
    sizes = {h[2] for h in hits}
    # `None`（读不出尺寸）绝不能当成「一个尺寸」：webp 走不了 PNG/JPEG 头解析，
    # 同名的多个 webp 版本会全部落成 None，`len(sizes)==1` 成立，
    # 于是被判定「同尺寸·低风险」自动取最大文件——实际是完全不同的两张画面。
    if len(sizes) == 1 and None not in sizes:
        best = max(range(len(hits)), key=lambda i: hits[i][3])
        return best, "同尺寸，自动取无损大文件·低风险"
    if sizes == {None}:
        return None, "尺寸读不出（webp/异常头），无法判断是否同图，需看画面定"
    return None, "尺寸不同＝不同画面，需看画面/对照锚点定（**不能按尺寸选**）"


# ---------------------------------------------------------------- 输出

def esc(s: str) -> str:
    return s.replace("|", "\\|")


def parse_status(path: Path) -> dict:
    """{(名称, 文件): 状态}，用于重跑时保留人工决策。

    **没有这层，重跑一次就把「哪张图是定稿」的手工判断全冲掉了**——
    而这个判断恰恰是最贵、最不该重复做的。
    """
    st: dict[tuple[str, str], str] = {}
    if not path.is_file():
        return st
    section = ""
    for line in read_text_any(path).splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if not line.startswith("|") or set(line) <= set("|:- "):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if section.startswith("四"):
            continue
        if section.startswith("二"):
            # 无图表 4 列：名称 | 引用 | 状态 | 处理建议。状态也要保住，
            # 否则重跑一次「接受无图」就被覆盖回「无图」，永远清不掉未就绪。
            if len(cells) >= 3:
                st[(cells[0], "—")] = cells[2]
            continue
        if len(cells) < 5:
            continue
        f = cells[2].strip("`")
        if f:
            st[(cells[0], f)] = cells[4]
    return st


def read_alias_block(path: Path) -> str | None:
    """原样取回旧索引的「四、别名」段。

    **别名是人工决策，重跑必须原样保住**——本轮踩过坑：重建时把它写死成示例行，
    手工加的 4 条别名连同依据全被覆盖，别名解析集体失效。
    """
    if not path.is_file():
        return None
    txt = read_text_any(path)
    i = txt.find("## 四、别名")
    return txt[i:].rstrip() + "\n" if i >= 0 else None


def render(root: Path, uniq: list, multi: list, none: list, scan_dir: Path,
           prev: dict | None = None, n_ep: int = 0,
           alias_block: str | None = None,
           aliases: dict | None = None) -> str:
    prev = prev or {}
    n_ep = n_ep or len(list(scan_dir.glob("第*集_分镜.txt")))

    def status_of(name: str, rel: str, default: str) -> str:
        """有历史决策就用历史，否则用默认规则。"""
        return prev.get((name, rel), default)
    tot_ref = sum(x["n"] for x in uniq + multi + none)

    def _final_decided(g) -> bool:
        """这一组最终有已定行吗？同尺寸默认已定；尺寸不同看人有没有手工定过。"""
        if len({h[2] for h in g["hits"]}) == 1:
            return True
        return any(prev.get((g["name"], h[1])) == STATUS_OK for h in g["hits"])

    auto_g = [g for g in multi if _final_decided(g)]
    tbd_g = [g for g in multi if not _final_decided(g)]
    # 已用别名解析掉的不算「无图待处理」
    _none_real = [x for x in none if not (aliases and x["name"] in aliases)]
    L = [
        "# 《照雪行》资产索引（生成前必读）",
        "",
        f"> 资产根：`{root}`",
        f"> 由 `skills/cinematic-storyboard-prompt/scripts/asset_index.py` 生成，"
        f"统计自原稿 `{scan_dir.name}/` 的 {n_ep} 集（扫「出场人物」与场头，**不扫生成稿**）。",
        "",
        "**怎么用**：多版本组要选哪个，就把那一行状态改成 `已定`，其余改成 `弃用`。"
        "聚合器只认 `已定`；`待确认` 和 `无图` 会原样带进稿子，投喂前必须清零。",
        "",
        "| 状态 | 含义 |",
        "|:--|:--|",
        "| `已定` | 唯一可用，聚合器会写进参考行 |",
        "| `待确认` | 有多个候选，需人选一个 |",
        "| `弃用` | 明确不用（保留痕迹，避免下轮重新论证） |",
        "| `无图` | 资产库里没有，需补图或指定别名 |",
        "",
        f"## 总览：{len(uniq) + len(multi) + len(none)} 个实体 / {tot_ref} 次引用",
        "",
        "| 分类 | 实体数 | 引用次数 |",
        "|:--|--:|--:|",
        f"| 已定 | {len(uniq) + len(auto_g)} | {sum(x['n'] for x in uniq) + sum(g['n'] for g in auto_g)} |",
        f"| 待确认（尺寸不同） | {len(tbd_g)} | {sum(g['n'] for g in tbd_g)} |",
        f"| 无图 | {len(_none_real)} | {sum(x['n'] for x in _none_real)} |",
        "",
        f"其中 {len([g for g in multi if len({h[2] for h in g['hits']}) == 1])} 组同尺寸、"
        f"自动取无损（同一张图的两种编码）；"
        f"{len([g for g in multi if len({h[2] for h in g['hits']}) > 1])} 组尺寸不同，已逐张看画面定版。",
        "",
    ]

    if multi:
        L += ["## 一、多版本（同尺寸已自动定；尺寸不同的需你定）", "",
              "| 名称 | 类型 | 文件 | 尺寸 | 状态 | 引用 | 建议 |",
              "|:--|:--|:--|:--|:--|--:|:--|"]
        for g in multi:
            best, why = suggest(g["hits"])
            auto = len({h[2] for h in g["hits"]}) == 1
            for i, (kind, rel, size, nbytes) in enumerate(g["hits"]):
                dim = f"{size[0]}×{size[1]}" if size else "?"
                if auto:
                    default_st = STATUS_OK if i == best else STATUS_DROP
                else:
                    default_st = STATUS_TBD
                st = status_of(g["name"], rel, default_st)
                if best is None:
                    mark = f"⚠️ {why}" if i == 0 else ""
                else:
                    mark = why if i == best else ""
                L.append(f"| {esc(g['name'])} | {kind} | `{rel}` | {dim} | {st} "
                         f"| {g['n']} | {mark} |")
        L.append("")

    if none:
        L += ["## 二、无图（资产库没有，需补或指定别名）", "",
              "| 名称 | 引用 | 状态 | 处理建议 |",
              "|:--|--:|:--|:--|"]
        for x in none:
            name = x["name"]
            if aliases and name in aliases:
                st = "已用别名"
                tip = f"→ 指向「{aliases[name]}」，已解析，无需处理"
            elif FLASHBACK_RE.match(name):
                base = FLASHBACK_RE.sub("", name)
                st = status_of(name, "—", STATUS_NONE)
                tip = f"闪回版本。可复用正片「{base}」+ 画面描述写闪回偏色，或补一张闪回图"
            else:
                st = status_of(name, "—", STATUS_NONE)
                tip = "补图，或在「四、别名」里加一行指向已有资产"
            L.append(f"| {esc(name)} | {x['n']} | {st} | {tip} |")
        L += ["",
              "> 状态可填 `无图`（待处理）或 `接受无图`（已知没有图且决定不挂——"
              "**挂错日夜的场景图比不挂更糟**，会把错误光线混进画面描述）。",
              "> 别名写法：在「四、别名」表里加 `原写法 | 指向名称`，聚合器按指向名称解析。", ""]

    L += ["## 三、已定（唯一命中，聚合器直接用）", "",
          "| 名称 | 类型 | 文件 | 尺寸 | 状态 | 引用 |",
          "|:--|:--|:--|:--|:--|--:|"]
    for x in uniq:
        kind, rel, size, _ = x["hit"]
        dim = f"{size[0]}×{size[1]}" if size else "?"
        st = status_of(x["name"], rel, STATUS_OK)
        L.append(f"| {esc(x['name'])} | {kind} | `{rel}` | {dim} | {st} | {x['n']} |")
    L += ["", alias_block or
          "## 四、别名\n\n"
          "> 原稿写法与资产文件名对不上时在这里跳转。闪回版本不需要单独出图"
          "（锚点 §二：靠调色区分）。\n\n"
          "| 原写法 | 指向名称 | 依据 |\n|:--|:--|:--|\n"]
    return "\n".join(L)


def parse_index(path: Path) -> tuple[dict, dict]:
    """读索引 md。返回 ({名称: (类型, 文件)}, {别名: 指向})。只认状态=已定 的行。"""
    decided: dict[str, tuple[str, str]] = {}
    alias: dict[str, str] = {}
    section = ""
    for line in read_text_any(path).splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if not line.startswith("|") or set(line) <= set("|:- "):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if section.startswith("四"):
            if len(cells) >= 2 and cells[0] and cells[0] not in ("原写法", "名称", "别名") \
                    and not cells[0].startswith("（"):
                alias[cells[0]] = cells[1]
            continue
        if len(cells) < 5:
            continue
        name, kind, fpath, _dim, status = cells[0], cells[1], cells[2], cells[3], cells[4]
        if status != STATUS_OK:
            continue
        f = fpath.strip("`")
        if f and f != "—":
            decided[name] = (kind, f)
    return decided, alias


def parse_accepted(path: Path) -> set[str]:
    """「无图」表里状态为 `接受无图` 的名称——已知没有图且决定不挂，不算未就绪。"""
    ok: set[str] = set()
    if not path.is_file():
        return ok
    section = ""
    for line in read_text_any(path).splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if not section.startswith("二") or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 3 and cells[2] == STATUS_ACCEPT:
            ok.add(cells[0])
    return ok


def do_check(path: Path, scan_dir: Path, assets: Path | None = None) -> int:
    decided, alias = parse_index(path)
    accepted = parse_accepted(path)
    idx_all = scan_assets(assets) if assets and assets.is_dir() else None
    ents, n_ep = collect_entities(scan_dir, alias, idx_all)
    resolve = lambda e: alias.get(e, e)  # noqa: E731
    missing = [(e, n) for e, n in sorted(ents.items(), key=lambda kv: -kv[1])
               if resolve(e) not in decided and e not in accepted]
    unused = [k for k in decided if k not in {resolve(e) for e in ents}]
    acc_used = [e for e in accepted if e in ents]
    tot = sum(ents.values())
    got = sum(n for e, n in ents.items() if resolve(e) in decided)
    print(f"引用共 {tot} 次，已可解析 {got} 次（{got * 100 // max(1, tot)}%）")
    if acc_used:
        print(f"\n△ 接受无图 {len(acc_used)} 项（投喂时不挂场景图，靠光环境与空间描述）："
              + "、".join(acc_used))
    if missing:
        print(f"\n❌ 未就绪 {len(missing)} 项：")
        for e, n in missing:
            print(f"   {e}（{n} 次）" + (f" → 别名指向 {alias[e]}，但该名称也没定"
                                        if e in alias else ""))
    if unused:
        print(f"\n△ 索引里多余 {len(unused)} 项（生成稿没用到，可留可删）")
        print("   " + "、".join(unused[:10]) + ("…" if len(unused) > 10 else ""))
    if not missing:
        extra = f"（其中 {len(acc_used)} 项为「接受无图」，投喂时不挂场景图）" if acc_used else ""
        print(f"\n✅ 全部实体已处理{extra}")
    print(f"\n（其中 {len(decided)} 个名称已定，{len(alias)} 条别名）")
    return 0 if not missing else 1


def main() -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(
        description="资产索引：生成稿实体 → 资产图文件映射",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：\n"
               "  python asset_index.py --assets \"D:/文件/视频/武侠/2\" "
               "--scan \"照雪行40集分镜/生成稿\" --out \"照雪行40集分镜/_规范/资产索引.md\"\n"
               "  python asset_index.py --check \"照雪行40集分镜/_规范/资产索引.md\" "
               "--scan \"照雪行40集分镜/生成稿\"")
    ap.add_argument("--assets", help="资产根目录（含 人物/ 场景/ 物品/ 角色场景道具/）")
    ap.add_argument("--scan", required=True,
                    help="**原稿**目录（含 第N集_分镜.txt）。不要指向生成稿，否则 @图N 会污染索引")
    ap.add_argument("--out", help="索引输出路径（不传则只打印统计）")
    ap.add_argument("--check", help="校验已有索引是否覆盖生成稿全部实体")
    args = ap.parse_args()

    scan_dir = Path(args.scan)
    if not scan_dir.is_dir():
        print(f"❌ 找不到目录：{scan_dir}", file=sys.stderr)
        return 2

    if args.check:
        p = Path(args.check)
        if not p.is_file():
            print(f"❌ 找不到索引：{p}", file=sys.stderr)
            return 2
        return do_check(p, scan_dir, Path(args.assets) if args.assets else None)

    if not args.assets:
        print("❌ 生成索引需要 --assets", file=sys.stderr)
        return 2
    root = Path(args.assets)
    if not root.is_dir():
        print(f"❌ 找不到资产根：{root}", file=sys.stderr)
        return 2

    idx = scan_assets(root)
    out = Path(args.out) if args.out else None
    prev = parse_status(out) if out else {}
    _old_decided, alias_old = parse_index(out) if out and out.is_file() else ({}, {})
    ents, n_ep = collect_entities(scan_dir, alias_old, idx)
    if not ents:
        print(f"❌ {scan_dir} 下没扫到实体", file=sys.stderr)
        return 2
    uniq, multi, none = classify(ents, idx)
    if prev:
        decided_cnt = sum(1 for v in prev.values() if v == STATUS_OK)
        print(f"沿用既有索引的 {decided_cnt} 条「已定」/ "
              f"{sum(1 for v in prev.values() if v == STATUS_DROP)} 条「弃用」")
    md = render(root, uniq, multi, none, scan_dir, prev, n_ep,
                read_alias_block(out) if out else None, alias_old)

    n_img = sum(len(v) for v in idx.values())

    def _final_decided(g) -> bool:
        if len({h[2] for h in g["hits"]}) == 1:
            return True
        return any(prev.get((g["name"], h[1])) == STATUS_OK for h in g["hits"])

    auto_g = [g for g in multi if _final_decided(g)]
    tbd_g = [g for g in multi if not _final_decided(g)]
    print(f"资产 {n_img} 张 / 去重名 {len(idx)} 个｜生成稿实体 {len(ents)} 个 / "
          f"{sum(ents.values())} 次引用")
    print(f"已定 {len(uniq)}｜多版本 {len(multi)} 组"
          f"（同尺寸自动 {len([g for g in multi if len({h[2] for h in g['hits']}) == 1])}、"
          f"尺寸不同待确认 {len(tbd_g)}）｜无图 {len([x for x in none if not (alias_old and x['name'] in alias_old)])}")

    if args.out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(f"✅ 索引已写入 {out}（{len(md.splitlines())} 行）")
        if tbd_g:
            print("\n需你定（尺寸不同，可能是两套造型）：")
            for g in tbd_g:
                print(f"  {g['name']}（{g['n']} 次）")
    return 0 if not (tbd_g or none) else 1


if __name__ == "__main__":
    sys.exit(main())
