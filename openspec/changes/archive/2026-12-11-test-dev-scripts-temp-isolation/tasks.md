# Tasks: test-dev-scripts-temp-isolation

- [x] 1.1 `_run_script` 输出文件改到独立临时目录，`finally` 整目录清理（覆盖超时/异常）
- [x] 2.1 守卫测试：行为（跑假脚本后脚本目录无新增文件）+ 源码（禁止把输出写回脚本目录）
- [x] 3.1 验证：`tests/test_dev_scripts.py` 全绿；同机**并发**两套该文件跑不出现 FileNotFoundError
  as-built：并发两实例各 16 passed（51.8s / 42.4s），develop/linux 零残留（改造前必现 .start.sh.out FileNotFoundError）；守卫反向验证：改回 script.parent 后 3 例变红
