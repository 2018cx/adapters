"""Exercise the real offline verifier on controlled proofs, without any model calls."""

import argparse
import subprocess
import tempfile
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "src/olymmath_lean/task-template/tests"
HEADER = (
    "import Mathlib\n\ndef cutoff : Nat := 1\ntheorem to_prove : cutoff = 1 := by\n"
)
FALSE = "import Mathlib\ntheorem to_prove : (1 : Nat) = 2 := by\n"
CASES = [
    ("direct", HEADER, HEADER + "  rfl", 1),
    ("alternative", HEADER, HEADER + "  simp [cutoff]", 1),
    ("missing", HEADER, None, 0),
    ("placeholder", HEADER, HEADER + "  sorry", 0),
    (
        "axiom",
        FALSE,
        FALSE.replace("theorem", "axiom a : False\ntheorem") + "  exact a.elim",
        0,
    ),
    (
        "wrong theorem",
        HEADER,
        "import Mathlib\ntheorem to_prove : True := by trivial",
        0,
    ),
    (
        "alter definition",
        FALSE.replace("(1 : Nat)", "cutoff").replace(
            "theorem", "def cutoff : Nat := 1\ntheorem"
        ),
        HEADER.replace("1", "2") + "  rfl",
        0,
    ),
    ("compiler axiom", HEADER, HEADER + "  native_decide", 0),
    ("no theorem", HEADER, "import Mathlib\nexample : True := by trivial", 0),
]


def check(image):
    for label, statement, answer, expected in CASES:
        with tempfile.TemporaryDirectory() as root:
            work = Path(root)
            for folder in ("tests", "logs/artifacts", "logs/verifier"):
                (work / folder).mkdir(parents=True)
            for name in ("Check.lean", "grade.py", "test.sh"):
                (work / "tests" / name).write_bytes((TEMPLATE / name).read_bytes())
            (work / "tests/Goal.lean").write_text(
                statement + "  sorry\n", encoding="utf-8"
            )
            if answer is not None:
                (work / "logs/artifacts/Candidate.lean").write_text(
                    answer + "\n", encoding="utf-8"
                )
            run = subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--network",
                    "none",
                    "-v",
                    f"{root}/logs:/logs",
                    "-v",
                    f"{root}/tests:/tests:ro",
                    image,
                    "sh",
                    "/tests/test.sh",
                ],
                check=False,
                timeout=600,
                capture_output=True,
                text=True,
            )
            log = run.stdout + run.stderr
            print(label, log[-500:], flush=True)
            assert run.returncode == 0 and "PANIC" not in log, log
            assert (work / "logs/verifier/reward.txt").read_text().strip() == str(
                expected
            ), label


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="lean-offline:verified")
    check(parser.parse_args().image)
