import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

TEMPLATE = Path(__file__).with_name("task-template")
CONFIG = (TEMPLATE / "task.toml").read_text(encoding="utf8")
REV = "fc24a7a51d4ca2647fd8df70bb7400988f44061c"


@dataclass
class RailboundAdapter:
    source: Path
    output_dir: Path
    task_ids: list[str]
    overwrite: bool = False

    def run(self):
        src = self.source.resolve()
        sys.path.insert(0, str(src))
        try:
            for slug in self.task_ids:
                if slug not in {f"eh-{n:04d}" for n in range(1, 201)}:
                    raise ValueError(f"Invalid Hard200 task ID: {slug}")
                out = self.output_dir / slug
                if out.exists():
                    if not self.overwrite:
                        raise FileExistsError(out)
                    expected = CONFIG.replace("{slug}", slug)
                    if out.is_symlink() or (out / "task.toml").read_text() != expected:
                        raise ValueError(f"Not a generated task: {out}")
                    shutil.rmtree(out)
                generate(src, out, slug)
        finally:
            sys.path.pop(0)


def write(path, text):
    path.write_text(text, encoding="utf8", newline="\n")
    if path.suffix == ".sh":
        path.chmod(0o755)


def generate(src, out, slug):
    from prompts import initial_prompt
    from make_images.render import render
    from validator import validate

    rel = Path("extended-hard/hard") / (slug.upper() + ".json")
    question = src / "levels" / rel
    answer = src / "solutions" / rel
    level = json.loads(question.read_bytes())
    if not validate(level, answer.read_text(encoding="utf8"))["success"]:
        raise ValueError(f"Invalid oracle: {slug}")
    env, tests, sol = [out / s for s in ("environment", "tests", "solution")]
    for path in (env, tests, sol):
        path.mkdir(parents=True)
    write(out / "task.toml", CONFIG.replace("{slug}", slug))
    prompt = (TEMPLATE / "instruction.md").read_text().strip()
    write(out / "instruction.md", prompt.format(prompt=initial_prompt(level, mode="image_rules")))
    render(level, env / "board.png")
    write(env / "Dockerfile", (TEMPLATE / "environment" / "Dockerfile").read_text())
    shutil.copyfile(answer, sol / "answer.json")
    write(sol / "solve.sh", (TEMPLATE / "solution" / "solve.sh").read_text())
    shutil.copyfile(question, tests / "level.json")
    shutil.copyfile(Path(__file__).with_name("grade.py"), tests / "grade.py")
    shutil.copyfile(src / "LICENSE", tests / "LICENSE")
    shutil.copytree(src / "validator", tests / "validator", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    write(tests / "test.sh", (TEMPLATE / "tests" / "test.sh").read_text())
    write(tests / "Dockerfile", (TEMPLATE / "tests" / "Dockerfile").read_text())
