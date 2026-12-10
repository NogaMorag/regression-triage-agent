from __future__ import annotations

import argparse
import os
from pathlib import Path

from triage import synth
from triage.graph import run
from triage.llm import GeminiLLM, RuleBasedLLM
from triage.report import to_markdown


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="triage", description="Triage nightly network-validation regressions.")
    sub = p.add_subparsers(dest="cmd", required=True)
    gen = sub.add_parser("gen-data", help="write synthetic nightly results")
    gen.add_argument("--out", type=Path, default=Path("data/runs.jsonl"))
    gen.add_argument("--seed", type=int, default=7)
    r = sub.add_parser("run", help="triage a results file")
    r.add_argument("--input", type=Path, default=Path("data/runs.jsonl"))
    r.add_argument("--out", type=Path, default=Path("reports/triage.md"))
    r.add_argument("--live", action="store_true", help="use Gemini (needs GEMINI_API_KEY); default is offline")
    args = p.parse_args(argv)

    if args.cmd == "gen-data":
        results = synth.generate(args.seed)
        synth.write_jsonl(args.out, results)
        print(f"wrote {len(results)} results to {args.out}")
        return

    if args.live and not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        raise SystemExit("--live needs GEMINI_API_KEY (or GOOGLE_API_KEY) in the environment")
    llm = GeminiLLM() if args.live else RuleBasedLLM()
    md = to_markdown(run(llm, synth.read_jsonl(args.input)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8")
    print(md)
