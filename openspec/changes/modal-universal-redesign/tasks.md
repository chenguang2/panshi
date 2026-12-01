# Tasks

- [x] 1. 后端：features.py appearance 命名空间（KNOWN_APPEARANCE_KEYS/APPEARANCE_DEFAULTS/_validate_appearance，枚举 solid|tint，默认 tint，未知键/非法值报错退出）+ features.yaml 示例注释
- [x] 2. 后端测试：test_features.py 增 appearance 用例（缺省回写/合法 tint/非法值/未知键）
- [x] 3. style.css 壳升级：遮罩 frosted、进场 keyframes、分层阴影、头部实底（默认）+ tint 变体（html.modal-header-tint）、footer 白底、chips 原语、尺寸四档 + .modal-wide 别名
- [x] 4. App.vue：colorPrimary → 产品 accent hex；features store 读取 appearance 挂根类
- [x] 5. 尺寸漂移清退：NodeList/ClusterList/UserList scoped 700、EdgePack 640 → 标准档
- [x] 6. AuditLog modal-card 旧结构归一为标准四件套
- [x] 7. chips 接入（共享出口单点）：UserList 删除确认（自绘壳）+ useClusterUtils 三确认出口（showDeleteConfirm 默认后果对/节点变体/showNameConfirm 透传）——全站删除确认即刻可见，其余表单类 chips 渐进
- [x] 8. mockupParity modal 守卫段（双头部规则/尺寸档/antd 主色/appearance 键）
- [x] 9. 定向 vitest + backend pytest（features）+ vue-tsc
- [x] 10. 后端全量重启（#325）+ 真机 Playwright 双态截图（solid/tint + 危险确认 + chips）
- [x] 11. `openspec validate --all` 收口
