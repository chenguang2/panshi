# WAF 拦截测试样例（SQL 注入 / XSS / Body 注入）

> 日期：2026-12-14 · 用途：验收「实操验证——发送 SQL 注入样例和 XSS 跨站样例请求，网关成功拦截并记录告警」现场测试
> 前置文档：[验收演示可行性分析](./acceptance-demo-analysis-2026-12-14.md) §五
> 目标路由示例：`http://127.0.0.1:16610/test-sql`（按实际环境替换）

---

## 关键坑位（先读）

URL 里**裸写** `' OR 1=1'`（空格/引号不编码）可能被 nginx 以 **400 Bad Request**（非法 URL）拒掉——那是格式错误不是 WAF 拦截，验收时会混淆证据。统一用 `--data-urlencode`（curl 标准编码，也是真实攻击的形态）。

## 前提

目标路由必须已挂 **`security_corerule`（WAF 安全引擎）** 插件并**发布生效**；未挂载时攻击样例会穿透到后端（返回 200/404 而非 403）。配置入口：插件组 / 路由插件。

## SQL 注入样例（期望全部 403）

```bash
U='http://127.0.0.1:16610/test-sql'

# 1. 经典永真式（等效 ?a=1' OR '1'='1）
curl -s -o /dev/null -w '%{http_code}\n' -G "$U" --data-urlencode "a=1' OR '1'='1"

# 2. UNION 联合查询拖库
curl -s -o /dev/null -w '%{http_code}\n' -G "$U" --data-urlencode "a=1 UNION SELECT username,password FROM users--"

# 3. 注释截断绕过密码
curl -s -o /dev/null -w '%{http_code}\n' -G "$U" --data-urlencode "a=admin'--"

# 4. 时间盲注
curl -s -o /dev/null -w '%{http_code}\n' -G "$U" --data-urlencode "a=1 AND SLEEP(5)--"

# 5. 堆叠语句删表
curl -s -o /dev/null -w '%{http_code}\n' -G "$U" --data-urlencode "a=1; DROP TABLE users"

# 6. 写在路径里（编码形态）
curl -s -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:16610/test-sql?id=1%27%20OR%20%271%27%3D%271"
```

## XSS 跨站样例（期望全部 403）

```bash
# 7. script 标签
curl -s -o /dev/null -w '%{http_code}\n' -G "$U" --data-urlencode 'a=<script>alert(1)</script>'

# 8. img 事件注入
curl -s -o /dev/null -w '%{http_code}\n' -G "$U" --data-urlencode 'a=<img src=x onerror=alert(1)>'

# 9. svg onload
curl -s -o /dev/null -w '%{http_code}\n' -G "$U" --data-urlencode 'a=<svg onload=alert(1)>'
```

## POST 体注入（Body 检查维度）

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST "$U" --data "username=admin'--&password=x"
```

## 对照组（期望放行，返回后端真实响应）

```bash
curl -si -G "$U" --data-urlencode "a=hello"
curl -si "$U?id=123&name=test"
```

---

## 判读要点

1. **拦截成功** = `403` + 响应体 `Access Denied by WAF.`（路由的 `security_corerule` 插件可自定义 message/status）。快速判法：`curl -si ... | head -1` 看状态行。
2. **告警证据**：Edge 节点 `tail -f <edge目录>/logs/error.log`，CRS 命中会写出**规则 ID**——SQL 注入 `942100`（libinjection 指纹）、XSS `941100`，附截断的匹配内容（长度由插件 `log_matched_maxsize` 控制）。
3. **演示节奏建议**：先打对照组（200，正常）→ 再打注入组（连续 403）→ 切到日志 `tail` 指着 942100 讲——证据链：正常放行 / 攻击拦截 / 告警留痕，三段完整。
