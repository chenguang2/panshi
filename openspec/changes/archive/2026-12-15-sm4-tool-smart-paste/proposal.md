# Proposal

## Why

验收现场需要把 tcpdump 抓包密文粘进工具箱 SM4 工具还原明文，但现有工具只认「干净的单行 base64」：整段 tcpdump 输出（多行、时间戳行、包头行、行首粘字节）直接失败，且失败只给一句笼统的「Base64 解码失败」，分不清串坏/钥错/截断（2026-12-14/15 实测三轮：行首粘 1 个 pcap 记录头字节即整串错位）。流程指引也只在验收文档里，工具界面无提示。

## What Changes

- `utils/tools/sm4.ts` 新增三个纯函数：`normalizeInput`（清空白）、`extractCandidates`（从多行原始粘贴中提取 ≥40 字符的 base64 候选令牌，去重、剔除 URL 路径）、`decryptSmart`（逐候选「剥前缀 0..8」重试解密，按 k=0 失败原因分级）。现有 `encrypt`/`decrypt` 行为不变（加密方向、单串路径回归保障）。
- `views/Tools.vue` SM4 解密按钮换调 `decryptSmart`：
  - 多候选全部展示（明文框逐条结果 + 诊断行显示「已扫描 N 行输入，提取 M 个候选」及每候选的长度/剥前缀/结果）
  - 失败按根因分级报错（文案定稿见 design）：密钥不匹配 / 数据不完整 / 未找到有效密文
- `config/toolHelp.ts` 的 `sm4` 条目升级：how 增加抓包→回放→粘贴完整五步（含可照抄命令），cautions 按新报错分类重写——指引在界面内，不依赖文档。
- 测试：`utils/tools/__tests__/sm4.test.ts` 新增（干净单行回归 / 整段 tcpdump 粘贴 / 行首粘字节 / URL-safe / 钥不对 / 截断 / 多候选 / 纯垃圾），Tools.test.ts 回归。

## Capabilities

### New Capabilities

- `sm4-tool-smart-paste`: 工具箱 SM4 解密支持粘贴 tcpdump 原始输出（自动提取/清洗/剥粘字节），失败按根因分级报错，界面内含抓包回放粘贴的完整指引。

### Modified Capabilities
