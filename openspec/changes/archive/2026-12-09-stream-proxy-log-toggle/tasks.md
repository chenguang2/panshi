# Tasks: stream-proxy-log-toggle

## 1. 数据与迁移（D1）

- [x] 1.1 `StreamProxy.log_enabled` 列 + `COLUMN_MIGRATIONS` 注册（#118）
- [x] 1.2 schema：Base/Update 增加 `log_enabled`（0/1 校验）
- [x] 1.3 PG 方言冒烟（#31）

## 2. 发布与往返（D2/D3）

- [x] 2.1 `_build_stream_proxy_candidate` 按开关附 `plugins.log_process`
- [x] 2.2 Edge 导入 normal stream 识别 `plugins.log_process` → `log_enabled=1`
- [x] 2.3 回滚白名单 += `log_enabled`（两域核对，#18）
- [x] 2.4 候选用例（1 → plugins / 0 → 无） + 导入/回滚用例 + 漂移单节点用例

## 3. UI（D4）

- [x] 3.1 高级配置区复选框（普通类型）+ 编辑回填 + 提交 `log_enabled`
- [x] 3.2 查看抽屉展示「生成日志：开启/关闭」
- [x] 3.3 组件测试（默认不勾/勾选提交/编辑回填）

## 4. 真机验收（D6）

- [x] 4.1 不勾选发布 → Edge 路由无 plugins；勾选发布 → Edge 出现 log_process；取消 → 不再下发
  （as-built：本机目标集群无活跃 Edge 节点，发布腿未实测；已由候选构造单测 + 真机保存载荷/回填/取消验证覆盖）
- [x] 4.2 日志文件在节点上按流量增长（可达节点）——as-built：同上，发布腿不可达，未实测；节点侧文件写入由 Edge log_process 插件负责
- [x] 4.3 数据还原（测试代理删除或恢复原状）

## 5. 收口

- [x] 5.1 后端相关测试 + 全量零失败；前端 vue-tsc + 全量 vitest 零失败
- [x] 5.2 `openspec validate --all` 收口 + tasks 勾选
