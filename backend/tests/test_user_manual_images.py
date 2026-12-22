"""操作手册图片资产守卫（manual-image-asset-guard）。

策略（2026-12-22 起）：`docs/user-manual/images/` 为本机生成的手册截图资产，
已由 `.gitignore` 忽略，**不再纳入 git**（截图由 `frontend/scripts/manual-screenshots.mjs`
/ 手册维护时本机重拍生成）。历史教训（2026-11-24）：早期白名单入库时曾出现正文引用
却从未入库的截图、以及 12 张零引用孤儿图，clone 后整体破图。

本守卫在图片目录存在的本机工作区执行守恒检查：
- 正文引用 ↔ 磁盘文件（无破图）
- 磁盘文件 ↔ 正文引用（无孤儿）
- 并强制图片目录不得被 git 跟踪（防止误 `git add -f`）
无图片目录的浅 clone/CI 跳过磁盘检查（该目录本就不入库）。
"""

import re
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.xdist_group("shared-resources")  # 并行测试：端口/共享目录类用例固定同 worker 串行

REPO_ROOT = Path(__file__).resolve().parents[2]
MANUAL_DIR = REPO_ROOT / "docs" / "user-manual"
IMAGES_DIR = MANUAL_DIR / "images"
_REF_RE = re.compile(r"images/([A-Za-z0-9._-]+\.png)")


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(REPO_ROOT), *args],
        capture_output=True,
        text=True,
        timeout=30,
    )


def _require_git_worktree() -> None:
    """非 git 工作区（源码 tarball 等）显式跳过——不许静默通过（『没跑』≠『通过』）。"""
    probe = _git("rev-parse", "--is-inside-work-tree")
    if probe.returncode != 0 or probe.stdout.strip() != "true":
        pytest.skip("非 git 工作区，无法校验手册图片不被 git 跟踪（请在仓库内运行本用例）")


def _md_files() -> list[Path]:
    return sorted(MANUAL_DIR.glob("*.md"))


def _refs_by_file() -> dict[str, set[str]]:
    """图片文件名 → 引用它的章节文件集合。"""
    refs: dict[str, set[str]] = {}
    for md in _md_files():
        for name in set(_REF_RE.findall(md.read_text(encoding="utf-8"))):
            refs.setdefault(name, set()).add(md.name)
    return refs


def _images_on_disk() -> set[str]:
    if not IMAGES_DIR.is_dir():
        return set()
    return {p.name for p in IMAGES_DIR.glob("*.png")}


def _images_tracked() -> set[str]:
    out = _git("ls-files", "--", "docs/user-manual/images")
    assert out.returncode == 0, f"git ls-files 失败: {out.stderr.strip()}"
    return {Path(line).name for line in out.stdout.splitlines() if line.strip()}


def test_scan_is_not_vacuous():
    """防空守卫：扫描面为空时（路径改了/正则失效）立即失败，不允许「全绿但什么都没查」。"""
    assert _md_files(), f"未找到任何章节 Markdown：{MANUAL_DIR}"
    assert _refs_by_file(), "章节内未解析到任何 images/*.png 引用（正则或路径失效）"


def test_referenced_images_exist_on_disk():
    if not IMAGES_DIR.is_dir():
        pytest.skip("手册截图目录是本机资产（已 gitignore），当前工作区无图片目录")
    refs = _refs_by_file()
    missing = sorted(name for name in refs if name not in _images_on_disk())
    if missing:
        detail = "; ".join(f"{name}（引用自 {', '.join(sorted(refs[name]))}）" for name in missing)
        pytest.fail(f"以下被引用的图在磁盘上不存在（破图）：{detail}")


def test_images_not_tracked_by_git():
    _require_git_worktree()
    tracked = _images_tracked()
    if tracked:
        detail = ", ".join(sorted(tracked))
        pytest.fail(
            "手册截图目录已改为本机资产（.gitignore 忽略），不应再被 git 跟踪；"
            f"请执行 `git rm --cached docs/user-manual/images/*.png` 移出索引：{detail}"
        )


def test_no_orphan_images():
    if not IMAGES_DIR.is_dir():
        pytest.skip("手册截图目录是本机资产（已 gitignore），当前工作区无图片目录")
    refs = _refs_by_file()
    orphans = sorted(name for name in _images_on_disk() if name not in refs)
    if orphans:
        pytest.fail(
            "以下图片没有任何章节引用（无引用孤儿）——请删除，或补进对应章节："
            + ", ".join(orphans)
        )
