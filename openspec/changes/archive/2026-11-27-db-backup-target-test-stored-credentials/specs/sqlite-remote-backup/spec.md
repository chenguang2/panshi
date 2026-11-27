# sqlite-remote-backup 变更 Delta

## ADDED Requirements

### Requirement: 位置测连已存凭据回退

已保存备份位置的测试入口（位置行「测试」按钮、编辑抽屉「测试连接」）SHALL 在明文密码缺席时回退该位置已存凭据（按 `target_id` 回读位置行并解密存储密码；key 认证位置回退行内私钥路径），使「测试」对位置可达性与凭据的判定与备份推送一致：已存凭据能推送成功的位置，测试 SHALL 报成功。

- 显式传入载荷的连接字段（host/port/username/auth_type/password/key_path）SHALL 优先于回退值——编辑抽屉中用户新输入的密码测试的是新密码（保存前验证语义保留）。
- `target_id` 指向的位置不存在 SHALL 返回 422。
- 已存密码解密失败 SHALL 按密码未配置处理，走诚实失败与既有中文归因，MUST NOT 报成功。
- 已存凭据（加密密文/解密结果）MUST NOT 出现在审计 detail、日志或 API 响应中（与既有密码不回显语义一致）。

#### Scenario: 行级测试回退已存密码

- **WHEN** 用户对密码认证的已存位置点击「测试」，载荷不含明文密码但含 `target_id`
- **THEN** 后端解密该位置已存密码并经 SSHPASS 环境变量执行 SSH 测连，位置可达且凭据有效 → `ok=true`

#### Scenario: 编辑抽屉留空密码测试既有位置

- **WHEN** 用户编辑既有位置未重新输入密码，点击「测试连接」且载荷带 `target_id`
- **THEN** 后端回退已存密码测连成功 → `ok=true`；若用户输入了新密码，则以新密码测连

#### Scenario: 纯载荷测连不变

- **WHEN** 新增位置（未保存）在抽屉内测试，载荷带 host/username/明文密码、无 `target_id`
- **THEN** 行为与现状一致：按载荷直测，不读任何已存配置

#### Scenario: target_id 不存在

- **WHEN** 载荷携带的 `target_id` 在位置表中不存在
- **THEN** 返回 422「备份位置不存在」，不执行 SSH
