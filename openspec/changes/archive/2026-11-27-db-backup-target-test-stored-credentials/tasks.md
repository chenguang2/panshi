# Tasks

## 1. RED：失败测试先行

- [x] 1.1 `backend/tests/test_db_backup_api.py` 新增用例：已存密码认证位置 + `target_id` 载荷（无明文密码）→ 断言 `ok=true` 且 `calls[0][0] == "sshpass"`（走了密码路径 = 已存密码被解密使用）；当前实现下必红（实测 2 failed 确认 RED）
- [x] 1.2 新增边界用例：`target_id` 不存在 → 422；显式传入密码优先于已存密码（sshpass 路径 + 不读库亦可成功）
- [x] 附带发现并钉住：本文件 `async_authed_client` 的 get_db override 库与会话级 `AsyncSessionLocal` 库是**两个库**——API 用例播种必须走 `isolated_session`（新增 `_seed_target_in_api_db` 助手 + 注释说明）

## 2. 后端实现（GREEN）

- [x] 2.1 `DbBackupTestRequest` 增 `target_id: Optional[int]`
- [x] 2.2 `/targets/test`：`target_id` 提供时回读位置行（host/username/port/key_path/password_encrypted 解密，显式载荷字段优先；不存在 → 422）；端点补 `db: Depends(get_db)`，SSH 外部 IO 前 `await db.commit()`（约定 #29——附带修复：旧端点从不 commit，审计行全部随会话静默回滚，且 SQLite 写锁横跨 60s SSH）
- [x] 2.3 新用例转绿；`pytest -k db_backup` 173 passed 全域回归

## 3. 前端

- [x] 3.1 `types/dbBackup.ts`：`DbBackupTargetTestPayload` 加 `target_id?: number`，修正过时注释
- [x] 3.2 `DbBackupCard.vue`：`testTargetRow` 恒带 `target_id`；`testTargetDrawer` 编辑态带 `editingTarget.id`
- [x] 3.3 `npx vue-tsc -b` 0 错；DbBackupCard 4 文件 + BackupManagement 97+15 例全绿（含新增两断言：行级/编辑抽屉载荷带 `target_id` 且不带明文密码）

## 4. 验证与收口

- [x] 4.1 真实链路验证（dev 后端 12344，`--reload` 已热加载新代码）：`POST /api/v1/db-backup/targets/test` 带 `target_id=2`（麒麟X86 192.168.61.13，无明文密码）→ `{"ok":true,"message":"SSH 连接成功"}`（用户报告的原始场景）；对照不带 `target_id` 同样 ok（本机默认密钥对该机可达，属环境巧合而非凭据回退）；凝思13 target_id=1 报「No route to host」为该机网络瞬时不可达（历史同款，与本次改动无关）
- [x] 4.2 `openspec validate --all` 218 passed / 0 failed
