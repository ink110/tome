"""Build a local, fictional WeChat reading project. No account or model required."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from samples import SAMPLES

ROOT = Path(__file__).resolve().parents[2]
WECHAT = ROOT / "tome-wechat"
BOOK = ROOT / "tome-book" / "scripts" / "study_book.py"


def build(project):
    project = project.resolve()
    project.mkdir(parents=True, exist_ok=False)
    notes = project / "00-收集"
    notes.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, HOME=tmp, TOME_CONFIG=str(Path(tmp) / "config.json"),
                   TOME_STORAGE="folder", TOME_PROVIDER="claude", TOME_WORKSPACE=tmp)

        def run(script, *args):
            subprocess.run([sys.executable, "-B", str(script), *args], env=env, check=True)

        def distill(*args):
            run(WECHAT / "wechat_distill.py", "--dir", notes, *args)

        # Include one matching reprint and a deliberately unprocessed image placeholder.
        samples = SAMPLES + [dict(SAMPLES[0], title="周报转载 · 新客找路"),
                             dict(title="门店平面图（待补原件）", body="![[示例待补.png]]")]
        for i, sample in enumerate(samples, 1):
            title = sample["title"]
            note = (f'---\ntitle: "{title}"\nauthor: "青禾书店 · 虚构示例"\n'
                    f'published: "2026-12-26"\ntags:\n  - "clippings"\n---\n\n'
                    f'> 青禾书店 · 虚构示例 {i:02d}\n\n{sample["body"]}\n')
            (notes / (title + ".md")).write_text(note, encoding="utf8")
        distill("--plan")
        plan = notes / "_distill-plan.json"
        payload = json.loads(plan.read_text(encoding="utf8"))
        answers = {row["title"]: row["data"] for row in samples if "data" in row}
        payload["results"] = [{"path": row["path"], "data": answers[row["title"]]}
                              for row in payload["tasks"]]
        plan.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf8")
        distill("--apply", plan)
        study = project / "study.json"
        distill("--guide", "--study-out", study)
        run(BOOK, "--config", study, "--check")
        run(BOOK, "--config", study, "--html-out", project / "试读.html",
            "--md-out", project / "read.md", "--cover", Path(__file__).with_name("cover.png"),
            "--out", project / "取书之前.epub")
    print("打开", project / "试读.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="在新目录中生成青禾书店试读样本")
    parser.add_argument("output", type=Path, help="尚不存在的演示目录")
    build(parser.parse_args().output)
