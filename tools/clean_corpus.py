#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""语料清洗器 / G7 体检闸：把外部资料盘变成可机读、去噪、去重、带 provenance 的语料底座。

r27（2026-11-18）：主理人指出「D:/文件/视频/资料 里的资料全都忘记清洗了」。
现场实测 368 文件 / 27G，其中 109 个是 macOS AppleDouble `._*` 资源叉、1 个
UTF-8 BOM、1 组重复、22G 是单个剧本压缩包。历史 r2/r16 只做过「读→抽判据」，
从没产出过资料层的可机读语料，本脚本补的就是这一层。

**边界（第一性，不要越界）**
  - 源盘是项目外的个人资料盘：全程**只读**，不删 / 不移 / 不改名 / 不写回原件。
  - 「清洗」= 编码归一（去 BOM、CRLF→LF）+ 去 AppleDouble 噪声 + 去重标注 +
    每文件一条 provenance 清单 + 二进制与大包明确登记去向。**不改正文语义**。
  - 「全部清洗」= 磁盘文件全覆盖、每个都有判定、无静默跳过；不是「27G 全解压入库」。
    22G 剧本包、工具发行包按历史裁定（rejection-register.md）只登记、按需抽取。
  - `corpus/` 是**只读语料快照**，不是判据源：判据仍只认 `skills/*/references/`。

**退出码三态（与本库其他脚本一致）**
    0 通过 / 1 查出问题（产物对拍不一致、陈旧残留文件、严格解码失败、覆盖数不符）
    / 2 没查成（源盘缺失或读失败——此时绝不能退化成 0）

**依赖前置（r28 接手实测踩过）**：PDF 抽取需要 `pypdf`（`python -m pip install pypdf`）。
依赖缺失属「没查成」exit 2，**不报 DRIFT**——源盘与产物都没变，是环境问题不是语料漂移；
清洗模式同样在落盘前拦下（缺依赖写出的产物会把 PDF 段悄悄变少）。

**stdout 必须显式列出「没洗成 / 没覆盖」的项**，避免「0 项」假绿（tests/test_silent_fail.py 一族）。

用法：
    python tools/clean_corpus.py                 # 清洗并把产物写入 corpus/
    python tools/clean_corpus.py --check        # 重算并逐字节对拍已落盘产物（幂等）
    python tools/clean_corpus.py --source DIR --out DIR   # 测试/临时盘
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout  # noqa: E402

force_utf8_stdout()

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = Path("D:/文件/视频/资料")
DEFAULT_OUT = ROOT / "corpus"

# 严格解码顺序：gb18030 覆盖 GBK/GB18030。BOM 单独剥离后判定，
# 避免「utf-8-sig 能解任何 UTF-8」把无 BOM 文件也标成 utf-8-sig（r27 实测修）。
# 与 skills/cinematic-storyboard-prompt/scripts/_shared.py::read_text_any 同口径，
# 但实现独立——语料清洗属元技能域，不依赖分镜技能的脚本。
ENCODINGS = ("utf-8", "gb18030")
UTF8_BOM = b"\xef\xbb\xbf"

TEXT_EXT = {
    ".md", ".txt", ".py", ".yaml", ".yml", ".json", ".jsonl", ".toml",
    ".csv", ".tsv", ".html", ".htm", ".xml", ".srt", ".ass", ".vtt",
    ".gitignore", ".gitattributes", ".url", ".ini", ".cfg", ".log",
}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".psd"}
MEDIA_EXT = {".mp4", ".mov", ".mkv", ".avi", ".flv", ".webm", ".mp3", ".wav", ".m4a", ".flac"}
DOC_EXT = {".doc", ".wps"}          # 老二进制格式，无可靠抽取器 → 登记
PDF_EXT = {".pdf"}
DOCX_EXT = {".docx"}
ZIP_EXT = {".zip", ".7z", ".rar"}

# 只有这 3 个小体系包抽文本（实测文件名无乱码、条目数 <300、属本域真体系）。
# 其余包的处置理由见 corpus/README.md，均为「有证据的明确登记」，不是静默跳过。
EXTRACT_ZIPS = {
    "AI STUDIO洋子-本地知识库从剧本到成片-V3.1-热修版.zip",
    "deepwhite-screenwriting-v1.0.1.zip",
    "03gaven-qinglu-allegory.zip",
}

HASH_LIMIT = 8 * 1048576           # >8MB 不算全量 hash（22G 包读不动），标 skipped-large
ZIP_TEXT_CAP = 400                 # 单包最多抽 400 个文本条目，确定性截断

SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}


def is_junk(name: str) -> bool:
    return name.startswith("._") or name in SKIP_NAMES


def classify(p: Path) -> str:
    n, e = p.name, p.suffix.lower()
    if is_junk(n):
        return "JUNK"
    if e in TEXT_EXT:
        return "TEXT"
    if e in DOCX_EXT:
        return "DOCX"
    if e in PDF_EXT:
        return "PDF"
    if e in DOC_EXT:
        return "DOC"
    if e in ZIP_EXT:
        return "ZIP"
    if e in IMAGE_EXT:
        return "IMAGE"
    if e in MEDIA_EXT:
        return "MEDIA"
    return "OTHER"


def clean_text(raw: bytes) -> tuple[str, str, str]:
    """归一文本 → (text, encoding, status)；status ∈ ok / unreadable。

    严格解码，失败就报 unreadable，绝不使用 errors=ignore/replace（会静默丢汉字，
    症状与病因对不上，本库 _shared.read_text_any 踩过这个坑）。
    """
    had_bom = raw.startswith(UTF8_BOM)
    payload = raw[len(UTF8_BOM):] if had_bom else raw
    for enc in ENCODINGS:
        try:
            t = payload.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        return "", "binary", "unreadable"
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    if not t.endswith("\n"):
        t += "\n"
    return t, ("utf-8-sig" if had_bom else enc), "ok"


def docx_text(p: Path) -> tuple[str, str]:
    """抽 docx 正文，只取 word/document.xml 的 <w:p>/<w:t>；失败返回 unreadable。"""
    import html
    try:
        with zipfile.ZipFile(p) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        out = []
        for para in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
            pieces = re.findall(r"<w:t[^>]*>(.*?)</w:t>", para, re.S)
            out.append(html.unescape("".join(pieces)))
        t = "\n".join(out).replace("\r\n", "\n")
        return (t + "\n" if not t.endswith("\n") else t), "ok"
    except (KeyError, UnicodeDecodeError, zipfile.BadZipFile, OSError):
        return "", "unreadable"


def pdf_text(p: Path) -> tuple[str, str]:
    """抽 pdf 正文 → (text, status)；status ∈ ok / unreadable / dep-missing。

    dep-missing 单列（r28 接手实测踩过）：环境缺 pypdf 时 ImportError 若被下面的
    except Exception 吞成 unreadable，G7 会把「依赖缺失」误报成「语料漂移」——
    实测源盘与产物指纹完全没变。依赖缺失 ≠ 文件不可读，调用方必须区别处理。
    """
    try:
        from pypdf import PdfReader
    except ImportError:
        return "", "dep-missing"
    try:
        r = PdfReader(str(p))
        t = "\n".join((pg.extract_text() or "") for pg in r.pages)
        t = t.replace("\r\n", "\n")
        return (t + "\n" if not t.endswith("\n") else t), "ok"
    except Exception:
        return "", "unreadable"


def zip_name(info: zipfile.ZipInfo) -> str:
    """修正无 UTF-8 flag 的中文条目名（zipfile 默认按 cp437 解，GBK 字节会乱码）。"""
    n = info.filename
    if info.flag_bits & 0x800:
        return n
    try:
        return n.encode("cp437").decode("gb18030")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return n


def hash_of(p: Path) -> str:
    try:
        if p.stat().st_size > HASH_LIMIT:
            return "skipped-large"
        return hashlib.sha256(p.read_bytes()).hexdigest()
    except OSError:
        return "unreadable"


def scan(source: Path) -> tuple[list[dict], dict[str, str], list[str]]:
    """返回 (manifest 记录, {虚拟来源: 清洗后文本}, 未洗成/需说明项)。

    虚拟来源形如：
        <相对路径>                    磁盘文本文件
        zip::<相对包路径>::<内部名>     压缩包内文本条目
    """
    files = sorted((p for p in source.rglob("*") if p.is_file()),
                   key=lambda q: q.relative_to(source).as_posix())
    records: list[dict] = []
    texts: dict[str, str] = {}
    notes: list[str] = []

    for p in files:
        rel = p.relative_to(source).as_posix()
        cat = classify(p)
        try:
            st = p.stat()
        except OSError as e:
            notes.append(f"STAT-FAIL {rel}: {e}")
            continue
        rec = {
            "src": rel, "bytes": st.st_size, "mtime": int(st.st_mtime),
            "sha256": hash_of(p), "cat": cat, "enc": "", "action": "", "note": "",
        }

        if cat == "JUNK":
            rec.update(enc="n/a", action="排除", note="AppleDouble/系统残渣，噪声")
            records.append(rec)
            continue

        if cat in ("IMAGE", "MEDIA", "OTHER"):
            rec.update(enc="binary", action="登记",
                       note=f"{cat.lower()} 原件不动；不复制进语料库")
            records.append(rec)
            continue

        if cat == "DOC":
            rec.update(enc="binary", action="登记",
                       note="老二进制 doc/wps，无可靠抽取器；需转换后才可入语料")
            notes.append(f"NEED-CONVERT {rel}")
            records.append(rec)
            continue

        if cat == "ZIP":
            if p.name in EXTRACT_ZIPS and p.suffix.lower() == ".zip":
                n, skipped = extract_zip(p, rel, texts, notes)
                rec.update(enc="zip", action="抽取文本",
                           note=f"抽出 {n} 个文本条目；排除 {skipped} 个包内 AppleDouble 噪声")
            else:
                try:
                    with zipfile.ZipFile(p) as z:
                        total = len(z.infolist())
                        decoded = sum(1 for i in z.infolist() if zip_name(i) != i.filename)
                    note = (f"共 {total} 条目；按历史裁定只登记、按需抽取"
                            + (f"（{decoded} 个 GBK 文件名已识别）" if decoded else ""))
                except Exception as e:
                    note = f"无法读取中央目录，仅登记：{type(e).__name__}"
                rec.update(enc="zip", action="登记", note=note)
                notes.append(f"ZIP-REGISTERED {rel}: {note}")
            records.append(rec)
            continue

        # TEXT / DOCX / PDF
        if cat == "TEXT":
            try:
                raw = p.read_bytes()
            except OSError as e:
                rec.update(enc="?", action="未洗成", note=f"读失败：{e}")
                notes.append(f"READ-FAIL {rel}")
                records.append(rec)
                continue
            t, enc, status = clean_text(raw)
            if status != "ok":
                rec.update(enc=enc, action="未洗成", note="严格解码失败（非 UTF-8/GB18030）")
                notes.append(f"UNREADABLE {rel}")
                records.append(rec)
                continue
            texts[rel] = t
            rec.update(enc=enc, action="纳入", note="清洗后入分册")
        elif cat == "DOCX":
            t, status = docx_text(p)
            enc, action, note = ("docx-xml", "纳入", "抽 word/document.xml 正文入分册")
            if status != "ok":
                enc, action, note = "?", "未洗成", "docx 抽取失败"
                notes.append(f"UNREADABLE {rel}")
            else:
                texts[rel] = t
            rec.update(enc=enc, action=action, note=note)
        elif cat == "PDF":
            t, status = pdf_text(p)
            if status == "dep-missing":
                rec.update(enc="?", action="未洗成", note="缺依赖 pypdf（环境缺包，非语料问题）")
                notes.append(f"DEP-MISSING {rel}")
            elif status != "ok":
                rec.update(enc="?", action="未洗成", note="pdf 抽取失败")
                notes.append(f"UNREADABLE {rel}")
            else:
                texts[rel] = t
                rec.update(enc="pdf", action="纳入", note="pypdf 抽正文入分册")
        records.append(rec)

    # 去重：只对算过全量 hash 的文件分组，第二及以后标 dup_of（原件仍登记，不删）
    groups: dict[str, list[str]] = defaultdict(list)
    for r in records:
        h = r["sha256"]
        if h not in ("skipped-large", "unreadable", "") and r["action"] != "排除":
            groups[h].append(r["src"])
    for h, paths in groups.items():
        if len(paths) > 1:
            for dup in sorted(paths)[1:]:
                for r in records:
                    if r["src"] == dup:
                        r["note"] = (r["note"] + "；" if r["note"] else "") + \
                                    f"重复（同 sha256，保留 {sorted(paths)[0]}）"
    return records, texts, notes


def extract_zip(p: Path, rel: str, texts: dict[str, str], notes: list[str]) -> tuple[int, int]:
    """把白名单小包内的文本条目清洗进 texts；条目名带 provenance。

    返回 (抽出条数, 排除的 AppleDouble 噪声条数)。包内 `__MACOSX/` 与 `._*`
    是 macOS 资源叉，与磁盘层 `is_junk` 同口径：**排除**，不是「未洗成」——
    逐条报 UNREADABLE 是闸门自己的误报（r27 实测 5 条）。
    """
    n = skipped = 0
    try:
        with zipfile.ZipFile(p) as z:
            infos = sorted((i for i in z.infolist() if not i.is_dir()),
                           key=lambda i: zip_name(i))
            for info in infos:
                inner = zip_name(info)
                base = Path(inner).name
                if inner.startswith("__MACOSX/") or is_junk(base):
                    skipped += 1
                    continue
                if Path(inner).suffix.lower() not in TEXT_EXT:
                    continue
                if n >= ZIP_TEXT_CAP:
                    notes.append(f"ZIP-CAP {rel}: 达 {ZIP_TEXT_CAP} 上限，其余文本条目未抽")
                    break
                try:
                    raw = z.read(info)
                except (RuntimeError, OSError, zipfile.BadZipFile) as e:
                    notes.append(f"ZIP-MEMBER-FAIL {rel}::{inner}: {type(e).__name__}")
                    continue
                t, _enc, status = clean_text(raw)
                if status != "ok":
                    notes.append(f"ZIP-MEMBER-UNREADABLE {rel}::{inner}")
                    continue
                texts[f"zip::{rel}::{inner}"] = t
                n += 1
    except (zipfile.BadZipFile, OSError) as e:
        notes.append(f"ZIP-OPEN-FAIL {rel}: {type(e).__name__}")
    if skipped:
        notes.append(f"ZIP-JUNK-EXCLUDED {rel}: 排除 {skipped} 个 macOS 资源叉条目")
    return n, skipped


def book_key(src: str) -> str:
    """分册键 = 顶层体系目录名（zip 内条目归到包所在的顶层目录）。"""
    rel = src.split("::", 2)[1] if src.startswith("zip::") else src
    parts = rel.split("/")
    return parts[0] if len(parts) > 1 else "_root"


def safe_name(key: str, idx: int) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|]', "_", key).strip() or "unnamed"
    return f"{idx:02d}-{cleaned}.md"


def build_products(records: list[dict], texts: dict[str, str], notes: list[str]) -> dict[str, bytes]:
    """确定性生成全部产物 → {相对路径: bytes}。"""
    out: dict[str, bytes] = {}

    # manifest.jsonl：每个磁盘文件恰好一行（json 键序固定、ensure_ascii=False）
    lines = [json.dumps(r, ensure_ascii=False, sort_keys=True) for r in records]
    out["manifest.jsonl"] = ("\n".join(lines) + "\n").encode("utf-8")

    # 分册：按键排序 → 编号稳定；每册内按来源排序，段前带 provenance 头
    by_book: dict[str, list[str]] = defaultdict(list)
    for src in texts:
        by_book[book_key(src)].append(src)
    for idx, key in enumerate(sorted(by_book), start=1):
        fname = safe_name(key, idx)
        chunks = [f"# 语料分册 · {key}\n\n"
                  "> 只读快照，来源见每段 `〔来源〕`；正文编码已归一为 UTF-8/LF。\n\n"]
        for src in sorted(by_book[key]):
            chunks.append(f"## 〔来源〕{src}\n\n")
            chunks.append(texts[src])
            chunks.append("\n---\n\n")
        out[f"text/{fname}"] = "".join(chunks).encode("utf-8")

    # stats.json：纯统计（机器产物，参与 --check 对拍）
    cat_count = Counter(r["cat"] for r in records)
    act_count = Counter(r["action"] for r in records)
    enc_count = Counter(r["enc"] for r in records if r["enc"])
    stats = {
        "source_files": len(records),
        "text_segments": len(texts),
        "books": len(by_book),
        "by_category": dict(sorted(cat_count.items())),
        "by_action": dict(sorted(act_count.items())),
        "by_encoding": dict(sorted(enc_count.items())),
        "excluded_junk": cat_count.get("JUNK", 0),
        "need_convert": sum(1 for r in records if r["note"].startswith("老二进制")),
        "unwashed": sum(1 for r in records if r["action"] == "未洗成"),
        "notes": sorted(notes),
    }
    out["stats.json"] = (json.dumps(stats, ensure_ascii=False, sort_keys=True,
                                    indent=2) + "\n").encode("utf-8")
    return out


def write_products(out_dir: Path, products: dict[str, bytes]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "text").mkdir(exist_ok=True)
    for rel, data in products.items():
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)  # bytes 写入，绕开 Windows write_text 的 CRLF 转换


def run_check(source: Path, out_dir: Path, verbose: bool) -> int:
    if not source.is_dir():
        print(f"[G7] 没查成：源盘不存在或不可读 → {source}", file=sys.stderr)
        print("[G7] 未跑：扫描 / 编码归一 / 去重 / 产物对拍（全部未执行）", file=sys.stderr)
        return 2
    records, texts, notes = scan(source)
    # 依赖缺失单独拦（r28 接手实测：pypdf 丢失时重算抽不出 PDF 段，会连带假报 DRIFT）
    dep = [n.split(" ", 1)[1] for n in notes if n.startswith("DEP-MISSING")]
    if dep:
        print(f"[G7] 没查成：Python 环境缺 pypdf（{len(dep)} 个 PDF 无法重算抽取，如 {dep[0]}）"
              "→ python -m pip install pypdf 后重跑", file=sys.stderr)
        print("[G7] 未跑：PDF 抽取 / 产物对拍——依赖缺失是环境问题，不是语料漂移", file=sys.stderr)
        return 2
    products = build_products(records, texts, notes)

    problems: list[str] = []
    # 产物目录里不许有重算不会生成的文件：源盘删了载体后，旧分册不会自己消失（r77 实测
    # 两个陈旧分册一直躺在 corpus/text/ 里，G7 却报通过——它只查「应有而缺失/不一致」，
    # 不查「多出来的」）。
    known = set(products) | {"README.md"}
    for p in sorted(out_dir.rglob("*")):
        if p.is_file():
            rel = p.relative_to(out_dir).as_posix()
            if rel not in known:
                problems.append(f"UNEXPECTED 陈旧文件（重算不会生成）：{rel}")
    # 逐字节对拍 manifest / stats / 分册
    for rel, data in sorted(products.items()):
        target = out_dir / rel
        if not target.is_file():
            problems.append(f"MISSING 产物不存在：{rel}")
            continue
        if target.read_bytes() != data:
            problems.append(f"DRIFT   产物与重算不一致：{rel}")
    # 覆盖数：manifest 行数必须等于磁盘文件数
    mf = out_dir / "manifest.jsonl"
    if mf.is_file():
        try:
            n = len([l for l in mf.read_text(encoding="utf-8").splitlines() if l.strip()])
            if n != len(records):
                problems.append(f"COVERAGE manifest {n} 行 ≠ 磁盘 {len(records)} 文件")
        except UnicodeDecodeError:
            problems.append("COVERAGE manifest.jsonl 不是 UTF-8")
    # 严格解码失败项 = 真没洗成，算问题
    unwashed = [r["src"] for r in records if r["action"] == "未洗成"]
    if unwashed:
        problems.append(f"UNWASHED {len(unwashed)} 项严格解码/抽取失败：" +
                        ", ".join(unwashed[:8]))

    stats = json.loads(products["stats.json"].decode("utf-8"))
    print(f"[G7] 源盘 {source}｜覆盖 {stats['source_files']} 文件｜"
          f"入册 {stats['text_segments']} 段 / {stats['books']} 分册｜"
          f"排除噪声 {stats['excluded_junk']}｜需转换 {stats['need_convert']}")
    # 「没跑 / 没洗成」显式列出，不许「0 项」假绿
    printed = [n for n in sorted(notes) if n.startswith(
        ("NEED-CONVERT", "ZIP-REGISTERED", "ZIP-CAP", "ZIP-MEMBER", "ZIP-JUNK",
         "ZIP-OPEN", "READ-FAIL", "STAT-FAIL"))]
    if printed:
        print(f"[G7] 按设计未入册的项（{len(printed)} 条，均有登记、未静默跳过）：")
        for n in printed[:12]:
            print("   - " + n[:150])
        if len(printed) > 12:
            print(f"   … 其余 {len(printed) - 12} 条见 corpus/README.md 与 stats.json")
    if verbose:
        print("[G7] 分类：" + json.dumps(stats["by_category"], ensure_ascii=False))
        print("[G7] 处置：" + json.dumps(stats["by_action"], ensure_ascii=False))
    if problems:
        for p in problems:
            print("[G7] " + p)
        print(f"[G7] 查出 {len(problems)} 项问题")
        return 1
    print("[G7] 通过：产物逐字节一致、覆盖完整、无未洗成项")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="语料清洗器 / G7 体检闸")
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--check", action="store_true", help="只校验已落盘产物，不写入")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    if args.check:
        return run_check(args.source, args.out, args.verbose)

    if not args.source.is_dir():
        print(f"[clean] 没查成：源盘不存在或不可读 → {args.source}", file=sys.stderr)
        print("[clean] 未跑：扫描 / 清洗 / 落盘（全部未执行）", file=sys.stderr)
        return 2
    records, texts, notes = scan(args.source)
    # 缺依赖时不得落盘：写出的产物会把 PDF 段悄悄变少，把环境问题固化成语料缺陷
    dep = [n for n in notes if n.startswith("DEP-MISSING")]
    if dep:
        print(f"[clean] 没查成：Python 环境缺 pypdf（{len(dep)} 个 PDF 无法抽取）"
              "→ python -m pip install pypdf 后重跑", file=sys.stderr)
        print("[clean] 未跑：落盘（缺依赖时写出的产物不完整）", file=sys.stderr)
        return 2
    products = build_products(records, texts, notes)
    write_products(args.out, products)
    return run_check(args.source, args.out, args.verbose)


if __name__ == "__main__":
    sys.exit(main())
