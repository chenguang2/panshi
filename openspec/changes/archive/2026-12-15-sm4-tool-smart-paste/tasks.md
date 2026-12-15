# Tasks

## 1. TDD 红灯

- [x] 1.1 `utils/tools/__tests__/sm4.test.ts` 新增（先验证失败）：干净单行回归 / 整段 tcpdump 粘贴提取 2 候选（含剥前缀 1）/ URL-safe 无 padding / 行首粘 1 字节剥离 / 钥不对报「密钥不匹配」/ 截断报「数据不完整」/ 纯垃圾报「未找到有效密文」/ 多候选全展示
- [x] 1.2 失败断言覆盖错误文案关键词（密钥不匹配 / 数据不完整 / 未找到有效密文）

## 2. 实现（绿灯）

- [x] 2.1 `sm4.ts` 新增 `normalizeInput` / `extractCandidates` / `decryptSmart`（含 strip-glue 0..8、k=0 定性短路、根因分类错误对象）
- [x] 2.2 `Tools.vue` 解密按钮换调 `decryptSmart`；诊断行展示过程（扫描行数/候选数/每候选元信息与失败原因），复用 tb-warn 样式族
- [x] 2.3 `config/toolHelp.ts` sm4 条目：what 加「支持直接粘贴 tcpdump 抓包输出」；how 改为五步（抓包/回放/粘贴/解密/复制，含命令）；cautions 按三种报错 + 短钥黄条重写
- [x] 2.4 SM4 工具描述行（tb-hint）改为「可直接粘贴 tcpdump -A 抓包输出，自动提取密文并解密」

## 3. 验证

- [x] 3.1 `sm4.test.ts` 全绿；`Tools.test.ts` 回归全绿
- [x] 3.2 `npx vue-tsc -b` 通过
- [x] 3.3 真机验收：localhost:12345 工具箱 SM4，粘真实 tcpdump 输出解出明文；钥不对/截断场景文案正确
