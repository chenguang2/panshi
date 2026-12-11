"""测试基础设施卫生守卫（test-dev-scripts-temp-isolation）。

背景（2026-12-11 实测）：`test_dev_scripts._run_script` 曾把子进程 stdout/stderr
写到**被执行的脚本旁边**（`develop/linux/.start.sh.out`）。两个后果：

1. 同机两个 pytest 进程并发跑本文件时互相删对方正在读的文件 →
   `FileNotFoundError: develop/linux/.start.sh.out`（排查并行测试时被这个假红
   带偏两次）；
2. `subprocess.run` 超时/抛异常时不会走到 `unlink`，`.out`/`.err` 永久留在真实
   仓库目录（且从未被 .gitignore 覆盖）。

本守卫：① 行为断言——经 `_run_script` 跑一个假脚本后，脚本所在目录零新增文件；
② 源码断言——禁止把输出路径写回 `script.parent` 这种形式。
"""

import ast
import re
import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
SELF_NAME = Path(__file__).name

pytestmark = [
    pytest.mark.skipif(sys.platform != "linux", reason="脚本执行依赖 bash/lsof/pgrep"),
    # 本文件经 test_dev_scripts._run_script 起 bash 子进程 → 按守卫要求进串行组
    pytest.mark.xdist_group("shared-resources"),
]

DEV_SCRIPTS = TESTS_DIR / "test_dev_scripts.py"


def _load_helper():
    """从 test_dev_scripts 借出 `_run_script`（同一进程内导入，避免重复实现）。"""
    import test_dev_scripts as mod

    return mod


class TestRunScriptTempIsolation:
    def test_run_script_leaves_script_directory_clean(self, tmp_path):
        """行为：执行假脚本后，脚本目录不得新增任何文件（输出进临时目录）。"""
        sys.path.insert(0, str(TESTS_DIR))
        mod = _load_helper()

        script_dir = tmp_path / "develop" / "linux"
        script_dir.mkdir(parents=True)
        script = script_dir / "fake.sh"
        script.write_text("#!/bin/bash\necho hello-stdout\necho hello-stderr >&2\nexit 0\n")
        before = set(script_dir.iterdir())

        result = mod._run_script(script, env={"PATH": "/usr/bin:/bin"})

        assert result.returncode == 0
        assert "hello-stdout" in result.stdout
        assert "hello-stderr" in result.stderr
        assert set(script_dir.iterdir()) == before, (
            f"脚本目录被写入临时文件：{sorted(p.name for p in set(script_dir.iterdir()) - before)}"
        )

    def test_run_script_cleans_output_on_timeout(self, tmp_path):
        """超时路径也必须清理（曾因异常跳过 unlink 残留在仓库目录）。"""
        mod = _load_helper()
        script = tmp_path / "slow.sh"
        script.write_text("#!/bin/bash\nsleep 5\n")
        with pytest.raises(Exception):
            mod._run_script(script, env={"PATH": "/usr/bin:/bin"}, timeout=0.3)
        assert list(tmp_path.iterdir()) == [script], "超时后仍有残留文件"


class TestNoScriptOutputNextToRealScripts:
    def test_output_files_not_written_into_script_parent(self):
        """源码：`_run_script` 不得把输出路径写成 `script.parent / ...`。"""
        text = DEV_SCRIPTS.read_text(encoding="utf-8")
        offenders = re.findall(r"script\.parent\s*/", text)
        assert not offenders, (
            "_run_script 的输出文件不得写在脚本所在目录（develop/linux/）；"
            "同机并发跑两套测试会互相删除，超时还会残留。请用 tempfile.mkdtemp"
        )

    def test_other_tests_do_not_persist_outputs_into_dev_linux(self):
        """源码（AST）：其他测试不得把写文件调用指向 develop/linux。

        只看**实际写调用**（`open(...)` / `write_text(...)` 的首参里出现
        `develop/linux`）——文档字符串里提到路径不算。
        """
        offenders = []
        for path in sorted(TESTS_DIR.glob("test_*.py")):
            if path.name == SELF_NAME:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                func = node.func
                name = (
                    func.id
                    if isinstance(func, ast.Name)
                    else (func.attr if isinstance(func, ast.Attribute) else "")
                )
                if name not in ("open", "write_text", "mkdir"):
                    continue
                first = ast.get_source_segment(path.read_text(encoding="utf-8"), node.args[0]) or ""
                if "develop/linux" in first or "dev_linux" in first:
                    offenders.append(f"{path.name}:{node.lineno}")
        assert not offenders, f"以下位置把测试输出写进 develop/linux：{offenders}"
