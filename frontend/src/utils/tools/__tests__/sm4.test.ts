// SM4 工具智能解密单元测试（sm4-tool-smart-paste）
// 夹具取自 2026-12-15 上海局真实抓包（8111 上游发布）：
// - GLUED_REQ：请求体密文，行首粘 1 个 pcap 记录头字节 'q'（153 字符）
// - RESP_URLSAFE：Edge 回执，URL-safe base64（427 字符，无 '+'/'/'，含 '-'/'_'）
import { describe, it, expect } from 'vitest'
import { decrypt, decryptSmart, extractCandidates } from '../sm4'

const KEY = 'a16bc20453da220f'
const GLUED_REQ =
  'qqgZ3t1ktY2jayk7g/IiN6DbYkguesmF3pXnqsxdcSIpT8bM2AQrSEno/BrYUzM/68ar41huIlgSIEqkqYABzEZmlnGo+s3GWeYeEceIZTdqtjqdPijjZUTYqnplOt9MChrevklfQ9w2aW4/6+RcmzQ=='
const CLEAN_REQ = GLUED_REQ.slice(1)
const RESP_URLSAFE =
  'MLR50rXhPCkXOvJtSPI2bMtX38XipjwobrVdm2u0Cpk9f1DHUYRmuRlsJmcJxfID4pdvIox9LOT12I9ijA1LR55Eo4uoqzjKY0iJ3esPC9sbPM3dVRfptT_UbrU4T8ieRi_6_SFxDNjOsWvp0POisQLrKvQQtQDYxjpgU3p5nvYSAyqQBGgg82cT27OJ_1oPej2HAqVjcxB9wiuCezw5qnlsN0RWz0bIfoNGrA4M40Me-LNCPiSPmLcBJkLLjU0NWiuYjYwY1Ia1cyD8Kg2Ak2fYeh01UDZgyT9UfmwscByTxbrEScdPGZDjZGX-4Mx0UdduV4_Pw4Mn9uYUasoHGkizTFhfoTxJ9j0xT-b-WppagbJhHUTeBYZB48ozFoxZSLObOsu6_bRgzUdvyt3Hom-dCY5HTsjsTIh7Q4ch3aw'
const TCPDUMP_TEXT = [
  '08:50:33.763990 eth0  Out IP bogon.50344 > bogon.16620: Flags [P.], seq 1:304, ack 1, length 303',
  'E..ci.@.@.....f...?...@...b... \t....?.......',
  '..i...h.PUT /edge/admin/upstreams/42f1e660-658a-4d42-8ac3-73699de2da03 HTTP/1.1',
  'Host: 192.168.63.213:16620',
  'X-API-KEY: f9357106bff442f89d4de7169c37c61e',
  'Content-Type: application/json',
  'Content-Length: 172',
  '',
  'E...i\t@.@.....f...?...@...c...\t....?.C.....',
  '..i...h.' + GLUED_REQ,
  '08:50:33.807856 eth0  In  IP bogon.16620 > bogon.50344: Flags [P.], seq 1:428, ack 304, length 427',
  'HTTP/1.1 201 Created',
  'Transfer-Encoding: chunked',
  '',
  RESP_URLSAFE,
].join('\n')

describe('decryptSmart：干净输入回归', () => {
  it('干净单行密文解密成功（不剥前缀）', () => {
    const r = decryptSmart(CLEAN_REQ, KEY)
    expect(r.results).toHaveLength(1)
    expect(r.results[0].strip).toBe(0)
    expect(r.results[0].text).toContain('"name": "8111"')
    expect(r.fails).toHaveLength(0)
  })

  it('现有 decrypt 单串行为不变（对齐串可解）', () => {
    expect(decrypt(CLEAN_REQ, KEY)).toContain('"name": "8111"')
  })
})

describe('decryptSmart：tcpdump 原始输出', () => {
  it('整段粘贴自动提取并解出 2 条候选（请求体剥前缀 1）', () => {
    const r = decryptSmart(TCPDUMP_TEXT, KEY)
    expect(r.results).toHaveLength(2)
    expect(r.results[0].strip).toBe(1)
    expect(r.results[0].text).toContain('"name": "8111"')
    expect(r.results[1].text).toContain('"action":"set"')
    // X-API-KEY（32 位 hex）也会被字符集捞成候选，解密失败归入「数据不完整」——诊断行如实列出
    expect(r.fails).toHaveLength(1)
    expect(r.fails[0].reason).toContain('数据不完整')
  })

  it('URL-safe base64（含 - _，无 padding）可解', () => {
    const r = decryptSmart(RESP_URLSAFE, KEY)
    expect(r.results).toHaveLength(1)
    expect(r.results[0].text).toContain('"action":"set"')
  })

  it('extractCandidates 剔除 URL 路径令牌并去重', () => {
    const cands = extractCandidates(TCPDUMP_TEXT)
    expect(cands.every((c) => !c.startsWith('/'))).toBe(true)
    expect(cands).toHaveLength(3)
  })
})

describe('decryptSmart：行首粘字节', () => {
  it('行首粘 1 个可打印字节自动剥离并解密', () => {
    const r = decryptSmart(GLUED_REQ, KEY)
    expect(r.results).toHaveLength(1)
    expect(r.results[0].strip).toBe(1)
    expect(r.results[0].text).toContain('"name": "8111"')
  })
})

describe('decryptSmart：失败根因分级', () => {
  it('钥不对报「密钥不匹配」（不误报 Base64 无效）', () => {
    const r = decryptSmart(CLEAN_REQ, '0123456789abcdef')
    expect(r.results).toHaveLength(0)
    expect(r.fails).toHaveLength(1)
    expect(r.fails[0].reason).toContain('密钥不匹配')
    expect(r.fails[0].reason).toContain('EDGE_SM4_KEY')
  })

  it('截断密文报「数据不完整」（含解码字节数）', () => {
    const r = decryptSmart(CLEAN_REQ.slice(0, 90), KEY)
    expect(r.results).toHaveLength(0)
    expect(r.fails).toHaveLength(1)
    expect(r.fails[0].reason).toContain('数据不完整')
    expect(r.fails[0].reason).toContain('不是 SM4 块（16 字节）的整数倍')
  })

  it('纯垃圾文本无候选无失败（由界面报「未找到有效密文」）', () => {
    const r = decryptSmart('随便一点文字 hello world 这不是密文', KEY)
    expect(r.results).toHaveLength(0)
    expect(r.fails).toHaveLength(0)
  })

  it('多候选部分成功部分失败时各自归类', () => {
    const r = decryptSmart(CLEAN_REQ + '\n' + CLEAN_REQ.slice(0, 90), KEY)
    expect(r.results).toHaveLength(1)
    expect(r.fails).toHaveLength(1)
  })
})
