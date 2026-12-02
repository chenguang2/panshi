# Tasks

- [ ] 1. 工具：`scripts/audit-unused-exports.py`（A/B/C 三分 + `--json`），跑出本次清单
- [ ] 2. A 类：删除 4 个零引用类型（destructiveFlow `BatchDeleteContract`、useCardClusterGrouping `CardRowsRef`、api/relay `RelaySshdSetupRequest`、useTopologyPopover `TopologyPopover`）
- [ ] 3. B 类：129 个类型去 `export` 关键字（逐文件正则，失败即报告不静默）
- [ ] 4. 清理副作用：删除类型后变成未用的 import（`useCardClusterGrouping` 的 `type Ref`）
- [ ] 5. 验证：`vue-tsc -b` 0 error → `eslint` 改动文件 0 error → `vitest` 全量 → `npm run build`
- [ ] 6. 复跑脚本确认 A/B 归零（C 类保持）；`openspec validate unused-export-types-cleanup` → 提交 → 归档 → push
