# Proposal: test-dev-scripts-temp-isolation

## Why

`backend/tests/test_dev_scripts.py` 的 `_run_script` 把子进程 stdout/stderr 落到
**被执行的脚本旁边**：

```python
out_file = script.parent / f".{script.name}.out"   # ← develop/linux/.start.sh.out
err_file = script.parent / f".{script.name}.err"
```

两个后果（2026-12-11 实测）：

1. **同机并发跑两套测试必撞**：两个 pytest 进程同时对同一路径 `open(..., "w")` 再
   `unlink()`，后完成者读到自己已删除的文件 → `FileNotFoundError:
   /home/qcg/panshi/develop/linux/.start.sh.out`。排查并行测试时这个假红把方向带偏过
   两次（先误判成组标记失效，再误判成并行不安全）。
2. **超时/异常时文件永久残留**在真实仓库目录（`subprocess.run` 抛 `TimeoutExpired`
   时 `unlink` 不执行），污染工作树，且这些文件从未被 `.gitignore` 声明（当前靠
   「跑完自动删」才没暴露）。

## What Changes

1. `_run_script` 的输出文件改到**每调用一个独立临时目录**（`tempfile.mkdtemp`），
   `finally` 内整目录清理（含超时/异常路径）。
2. 新增守卫测试：① 行为断言——经 `_run_script` 跑一个假脚本后，脚本所在目录不得
   新增任何文件；② 源码断言——`tests/` 内不得把 `.out`/`.err` 落回被执行的脚本目录。

## 范围与排除

- 只动 `backend/tests/test_dev_scripts.py` 的测试基础设施与新增守卫，**不改任何用例
  的断言与语义**，不动 `develop/linux/*.sh`。
- 不改变「不用 `capture_output`」的既有结论（脚本拉起的服务树会继承管道写端，管道
  永不 EOF，会导致永久阻塞）——仍用文件重定向，只是换位置。
