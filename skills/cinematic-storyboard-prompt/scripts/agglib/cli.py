# -*- coding: utf-8 -*-
"""命令行入口。参数契约与拆分前完全一致。"""
import argparse
import sys
from pathlib import Path

from _shared import force_utf8_stdout

from .audit import audit_coverage, audit_emitted
from .packer import build_units
from .parser import parse_episode
from .refs import build_ep_refmap, load_refs
from .render import render_episode
from .verify import check_file, iter_files, scenes_arg

def main(argv=None) -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(description="镜头 → 生成单元聚合器")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", metavar="PATH", help="只检查，不出稿")
    g.add_argument("--emit", metavar="PATH", help="出九字段单元稿")
    g.add_argument("--audit", metavar="DIR", help="审计已出稿的结构完整性（清单/编号/闲置/重复映射）")
    ap.add_argument("--out", metavar="DIR", help="--emit 的输出目录")
    ap.add_argument("--refs", metavar="INDEX",
                    help="资产索引 md（由 asset_index.py 生成）。给了就出集内 @图N 编号与上传清单")
    ap.add_argument("--assets", metavar="DIR", help="--audit 时验证清单里的文件是否真实存在")
    ap.add_argument("--src", metavar="DIR",
                    help="--audit 时对照原稿查漏挂/多挂（需同时给 --refs）")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.audit:
        d = Path(args.audit)
        if not d.is_dir():
            print(f"❌ 找不到目录：{d}", file=sys.stderr)
            return 2
        asset_root = Path(args.assets) if args.assets else None
        probs, st = audit_emitted(d, asset_root)
        # 0 集时此前照样印「✅ 结构审计通过」——空目录、或者文件名不叫 `第N集_单元稿.md`
        # 都会走到这里，「什么都没查」被显示成「全部合格」。
        if not st["集"]:
            print(f"❌ {d} 下没有 `第N集_单元稿.md`，结构审计无对象", file=sys.stderr)
            return 2
        print(f"{st['集']} 集｜清单项 {st['清单项']}｜参考行 {st['参考行']}"
              f"{'｜文件已逐项验证' if asset_root else '｜未验证文件存在性（没给 --assets）'}")
        if probs:
            print(f"\n❌ 结构问题 {len(probs)} 项：")
            for p in probs[:30]:
                print("  •", p)
            if len(probs) > 30:
                print(f"  …另有 {len(probs) - 30} 项")

        cov_probs: list[str] = []
        if args.src:
            if not args.refs:
                print("\n⚠️  给了 --src 但没给 --refs，无法知道资产库有哪些角色名，跳过覆盖检查")
            else:
                dec, al = load_refs(Path(args.refs))
                cov_probs, notes, cs = audit_coverage(Path(args.src), d, dec, al)
                print(f"\n覆盖检查｜{cs['集']} 集 {cs['单元']} 单元"
                      f"（漏挂 {cs['漏挂']}｜多挂 {cs['多挂']}｜跳过 {cs['跳过']}）")
                # 覆盖检查「查了 0 集」不能算通过：原稿切不开或集号对不上时，
                # 漏挂/多挂必然是 0，而这个 0 恰恰是最危险的样子。
                if not cs["集"]:
                    print(f"  ❌ 覆盖检查一集都没对上：--src={args.src} 与 {d} 的集号/文件名对不上",
                          file=sys.stderr)
                    cov_probs.append("覆盖检查无对象（0 集）")
                for p in cov_probs[:30]:
                    print("  ❌", p)
                if len(cov_probs) > 30:
                    print(f"  …另有 {len(cov_probs) - 30} 处漏挂")
                for n in notes[:10]:
                    print("  ⚠️ ", n)
                if len(notes) > 10:
                    print(f"  …另有 {len(notes) - 10} 处多挂")
        else:
            print("\n（没给 --src，跳过覆盖检查——漏挂这一类只有对照原稿才查得出）")

        if probs or cov_probs:
            return 1
        print("\n✅ 结构审计通过（清单/编号/闲置/重复映射 四项均无问题）"
              + ("；覆盖检查无漏挂" if args.src and args.refs else ""))
        return 0

    decided, alias = load_refs(Path(args.refs)) if args.refs else ({}, {})
    if args.refs and not decided:
        print(f"⚠️  {args.refs} 里没有「已定」条目，参考行仍出占位符", file=sys.stderr)

    target = Path(args.check or args.emit)
    files = iter_files(target)
    if not files:
        print(f"❌ 在 {target} 下没找到「第N集_分镜.txt」", file=sys.stderr)
        return 2

    reports = [check_file(f) for f in files]
    tot_u = sum(r["units"] for r in reports)
    tot_s = sum(r["shots"] for r in reports)
    tot_d = round(sum(r["dur"] for r in reports), 1)
    n_bad = sum(len(r["bad"]) for r in reports)
    n_warn = sum(len(r["warn"]) for r in reports)

    if args.emit:
        if not args.out:
            print("❌ --emit 需要 --out 目录", file=sys.stderr)
            return 2
        outdir = Path(args.out)
        scene_lines = []
        for r in reports:
            ep_no, scenes = parse_episode(r["path"])
            units, _ = build_units(scenes)
            # 0 单元的集不许出稿：写出来的是一份没有镜头的空壳，
            # 下游 lint 会把它当「0 镜」报一遍，人却以为这一集处理过了。
            if not units or ep_no is None:
                print(f"❌ {r['path'].name} 解析出 {len(scenes)} 场 / {len(units)} 单元"
                      f"（集号 {ep_no}），拒绝出稿——先修格式", file=sys.stderr)
                return 2
            name = f"第{ep_no:02d}集_单元稿.md"
            refinfo = build_ep_refmap(scenes, units, decided, alias, ep_no) if decided else None
            render_episode(ep_no, scenes, units, outdir / name, r["path"], refinfo)
            scene_lines.append(f'{name}\t--scenes "{scenes_arg(scenes)}"')
        # 供 S4/S5 跑 lint 直接引用，避免手填漏场
        (outdir / "_lint_scenes.txt").write_text(
            "# 每集跑 storyboard_lint.py --require-units 时用的 --scenes 参数（工具生成，勿手改）\n"
            + "\n".join(scene_lines) + "\n", encoding="utf-8")
        print(f"✅ 已出 {len(reports)} 集单元稿 → {outdir}"
              f"（另附 _lint_scenes.txt）")

    if not args.quiet:
        # 0 单元会在这里除零。与其崩栈，不如此前就把「哪几集什么都没解析出来」摊开——
        # 除零崩掉的栈里看不到是哪个文件的问题。
        if not tot_u:
            print(f"{len(reports)} 集 / 0 镜 / 0 个单元——一篇都没解析出来", file=sys.stderr)
            for r in reports:
                for b in r["bad"]:
                    print(f"  ❌ {r['path'].name}  {b}", file=sys.stderr)
            print("  先修格式：场头应为 `8-1 破庙外 日外`，镜头行应为 `镜头编号：12` 或时间轴写法",
                  file=sys.stderr)
            return 2
        print(f"{len(reports)} 集 / {tot_s} 镜 / {tot_d}s → {tot_u} 个单元"
              f"（均值 {tot_d / tot_u:.2f}s/单元、{tot_s / tot_u:.2f} 镜/单元）")
        print(f"阻断 {n_bad} 项；提示 {n_warn} 项")
        for r in reports:
            for b in r["bad"]:
                print(f"  ❌ {r['path'].name}  {b}")
        for r in reports:
            for w in r["warn"]:
                print(f"  ⚠️  {r['path'].name}  {w}")
        err = [r["path"].name for r in reports if r["bad"]]
        if err:
            print(f"  有阻断的集：{'、'.join(err[:10])}" + ("…" if len(err) > 10 else ""))
    return 1 if n_bad else 0
