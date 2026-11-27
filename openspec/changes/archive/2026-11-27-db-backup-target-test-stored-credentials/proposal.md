# Proposal

## Why

备份与容灾 → 备份位置的行级「测试」按钮对密码认证的位置**恒失败**（实测：麒麟X86 192.168.61.13 实际可达、已存密码可用——同库凝思13 同认证方式的历史推送大量 success，点「测试」却报失败）。

根因：`POST /db-backup/targets/test` 是纯载荷测连——前端行级测试与编辑抽屉测试**都不传密码**（明文密码前端永不持有：库里只存 Fernet 加密密文、响应不回显），后端拿到 `password=None` 就走 `ssh -o BatchMode=yes`（禁止交互输密码）→ rc=255 Permission denied。已存密码真正被用的路径只有备份推送（`backup_target_to_service` 会解密库中密文），所以「能备份成功、测试却失败」。

`POST /db-backup/test`（旧单配置端点）已有正确先例：「表单未填时回退已保存配置（密码仅当表单未提供时读库）」。`/targets/test` 漏掉了同款回退，只回退语义从未覆盖 targets 表。

## What Changes

- **后端 `/targets/test` 支持 `target_id` 回退已存凭据**：载荷新增可选 `target_id`（进 `DbBackupTestRequest` schema）；提供且密码未显式传入时，读该位置行并解密 `password_encrypted`（只进内存，同 `/test` 先例；解密失败按 None 走诚实失败）；key 认证位置回退行内 `key_path`；显式传入的连接字段一律优先；`target_id` 不存在 → 422。端点补 `db: Depends(get_db)` 并在 SSH 外部 IO 前 `await db.commit()`（落审计骨架 + 释放 SQLite 写锁，约定 #29）。
- **前端两处测试入口带 `target_id`**：行级测试（`testTargetRow`）恒带 `target_id: t.id`；编辑抽屉「测试连接」（`testTargetDrawer`）编辑既有位置时带 `editingTarget.id`（抽屉密码留空 = 后端回退已存密码；用户新输入密码则测新密码——保存前验证语义不变）；类型 `DbBackupTargetTestPayload` 加 `target_id?: number` 并修正「回退语义不适用」的过时注释。
- **零改动**：新增/未保存位置的抽屉测试（无 target_id、载荷带明文密码）行为不变；key 认证位置行级测试行为不变；测试结果呈现（行下展开区）、文案、权限、审计 ROUTE_MAP 全部不动。

## Capabilities

### Modified Capabilities

- `sqlite-remote-backup`：ADDED requirement「位置测连已存凭据回退」——已保存位置的测试入口（行级 / 编辑抽屉）MUST 在明文密码缺席时回退该位置已存凭据，使「测试」与「备份推送」对同一位置的凭据判定一致。

## Impact

- `backend/app/schemas/db_backup.py`：`DbBackupTestRequest` 加 `target_id`。
- `backend/app/api/v1/db_backup.py`：`/targets/test` 回退逻辑 + db 参数 + IO 前 commit。
- `frontend/src/components/DbBackupCard.vue`：两处测试载荷加 `target_id`。
- `frontend/src/types/dbBackup.ts`：载荷类型 + 注释修正。
- 测试：`backend/tests/test_db_backup_api.py` 新增回退用例（先 RED 后 GREEN）；前端既有 mock 断言核对。
