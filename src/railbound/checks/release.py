"""Build both Harbor dataset manifests from the same Linux task tree."""
import tomllib
from pathlib import Path
from shutil import copytree

from harbor.publisher.packager import Packager
from harbor.models.dataset.manifest import DatasetManifest


def build(directory, version):
    tasks = sorted(directory.glob("eh-*"))
    count = len(tasks)
    lines = ['[dataset]', 'name = "railbound/railbound"', f'version = "{version}"',
             'description = "Railbound-Bench Hard200, first-attempt visual planning. '
             f'{count} puzzles. Adapter by Xiao Cui. Upstream: Li et al., arXiv:2611.28726."',
             'keywords = ["planning", "multimodal"]']
    for author in ["Siyuan Li", "Ethan Lin", "Xiang Li", "Tianming Liu"]:
        lines.extend(["[[dataset.authors]]", f'name = "{author}"'])
    for task in tasks:
        sha, _ = Packager.compute_content_hash(task)
        lines.extend(["[[tasks]]", f'name = "railbound/{task.name}"', f'digest = "sha256:{sha}"'])
    data = "\n".join(lines) + "\n"
    assert len(DatasetManifest.model_validate(tomllib.loads(data)).tasks) == count
    (directory / "dataset.toml").write_text(data)


full = Path("datasets/railbound")
subset = Path("datasets/railbound-parity")
assert len(list(full.glob("eh-*"))) == 200
for i in range(1,201,10):
    slug = f"eh-{i:04d}"
    copytree(full/slug, subset/slug)
build(full, "1.0.0")
build(subset, "1.0.0-parity")
