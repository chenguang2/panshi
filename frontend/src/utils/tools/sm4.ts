/**
 * SM4 ECB 加解密 + PKCS7 填充
 *
 * 参照 backend/app/services/edge_client.py:86-103
 * 与 Edge 网关通信加密逻辑一致
 */

const BLOCK_SIZE = 16

// SM4 S-Box
const SBOX: number[] = [
  0xd6, 0x90, 0xe9, 0xfe, 0xcc, 0xe1, 0x3d, 0xb7, 0x16, 0xb6, 0x14, 0xc2, 0x28, 0xfb, 0x2c, 0x05, 0x2b, 0x67, 0x9a,
  0x76, 0x2a, 0xbe, 0x04, 0xc3, 0xaa, 0x44, 0x13, 0x26, 0x49, 0x86, 0x06, 0x99, 0x9c, 0x42, 0x50, 0xf4, 0x91, 0xef,
  0x98, 0x7a, 0x33, 0x54, 0x0b, 0x43, 0xed, 0xcf, 0xac, 0x62, 0xe4, 0xb3, 0x1c, 0xa9, 0xc9, 0x08, 0xe8, 0x95, 0x80,
  0xdf, 0x94, 0xfa, 0x75, 0x8f, 0x3f, 0xa6, 0x47, 0x07, 0xa7, 0xfc, 0xf3, 0x73, 0x17, 0xba, 0x83, 0x59, 0x3c, 0x19,
  0xe6, 0x85, 0x4f, 0xa8, 0x68, 0x6b, 0x81, 0xb2, 0x71, 0x64, 0xda, 0x8b, 0xf8, 0xeb, 0x0f, 0x4b, 0x70, 0x56, 0x9d,
  0x35, 0x1e, 0x24, 0x0e, 0x5e, 0x63, 0x58, 0xd1, 0xa2, 0x25, 0x22, 0x7c, 0x3b, 0x01, 0x21, 0x78, 0x87, 0xd4, 0x00,
  0x46, 0x57, 0x9f, 0xd3, 0x27, 0x52, 0x4c, 0x36, 0x02, 0xe7, 0xa0, 0xc4, 0xc8, 0x9e, 0xea, 0xbf, 0x8a, 0xd2, 0x40,
  0xc7, 0x38, 0xb5, 0xa3, 0xf7, 0xf2, 0xce, 0xf9, 0x61, 0x15, 0xa1, 0xe0, 0xae, 0x5d, 0xa4, 0x9b, 0x34, 0x1a, 0x55,
  0xad, 0x93, 0x32, 0x30, 0xf5, 0x8c, 0xb1, 0xe3, 0x1d, 0xf6, 0xe2, 0x2e, 0x82, 0x66, 0xca, 0x60, 0xc0, 0x29, 0x23,
  0xab, 0x0d, 0x53, 0x4e, 0x6f, 0xd5, 0xdb, 0x37, 0x45, 0xde, 0xfd, 0x8e, 0x2f, 0x03, 0xff, 0x6a, 0x72, 0x6d, 0x6c,
  0x5b, 0x51, 0x8d, 0x1b, 0xaf, 0x92, 0xbb, 0xdd, 0xbc, 0x7f, 0x11, 0xd9, 0x5c, 0x41, 0x1f, 0x10, 0x5a, 0xd8, 0x0a,
  0xc1, 0x31, 0x88, 0xa5, 0xcd, 0x7b, 0xbd, 0x2d, 0x74, 0xd0, 0x12, 0xb8, 0xe5, 0xb4, 0xb0, 0x89, 0x69, 0x97, 0x4a,
  0x0c, 0x96, 0x77, 0x7e, 0x65, 0xb9, 0xf1, 0x09, 0xc5, 0x6e, 0xc6, 0x84, 0x18, 0xf0, 0x7d, 0xec, 0x3a, 0xdc, 0x4d,
  0x20, 0x79, 0xee, 0x5f, 0x3e, 0xd7, 0xcb, 0x39, 0x48,
]

// System parameters
const FK: number[] = [0xa3b1bac6, 0x56aa3350, 0x677d9197, 0xb27022dc]
const CK: number[] = [
  0x00070e15, 0x1c232a31, 0x383f464d, 0x545b6269, 0x70777e85, 0x8c939aa1, 0xa8afb6bd, 0xc4cbd2d9, 0xe0e7eef5,
  0xfc030a11, 0x181f262d, 0x343b4249, 0x50575e65, 0x6c737a81, 0x888f969d, 0xa4abb2b9, 0xc0c7ced5, 0xdce3eaf1,
  0xf8ff060d, 0x141b2229, 0x30373e45, 0x4c535a61, 0x686f767d, 0x848b9299, 0xa0a7aeb5, 0xbcc3cad1, 0xd8dfe6ed,
  0xf4fb0209, 0x10171e25, 0x2c333a41, 0x484f565d, 0x646b7279,
]

function rotl(x: number, n: number): number {
  return ((x << n) | (x >>> (32 - n))) >>> 0
}

function sboxSubst(x: number): number {
  const b3 = (x >>> 24) & 0xff
  const b2 = (x >>> 16) & 0xff
  const b1 = (x >>> 8) & 0xff
  const b0 = x & 0xff
  return ((SBOX[b3] << 24) | (SBOX[b2] << 16) | (SBOX[b1] << 8) | SBOX[b0]) >>> 0
}

function L(t: number): number {
  return (t ^ rotl(t, 2) ^ rotl(t, 10) ^ rotl(t, 18) ^ rotl(t, 24)) >>> 0
}

function LPrime(t: number): number {
  return (t ^ rotl(t, 13) ^ rotl(t, 23)) >>> 0
}

function T(x: number): number {
  return L(sboxSubst(x))
}

function TPrime(x: number): number {
  return LPrime(sboxSubst(x))
}

function bytesToU32Array(data: Uint8Array): Uint32Array {
  const len = Math.ceil(data.length / 4)
  const result = new Uint32Array(len)
  for (let i = 0; i < data.length; i++) {
    result[i >>> 2] |= data[i] << (24 - 8 * (i & 3))
  }
  return result
}

function u32ArrayToBytes(data: Uint32Array, byteLen: number): Uint8Array {
  const result = new Uint8Array(byteLen)
  for (let i = 0; i < byteLen; i++) {
    result[i] = (data[i >>> 2] >>> (24 - 8 * (i & 3))) & 0xff
  }
  return result
}

function generateRoundKeys(mk: Uint32Array): Uint32Array {
  const rk = new Uint32Array(32)
  const k = new Uint32Array(36)

  k[0] = (mk[0] ^ FK[0]) >>> 0
  k[1] = (mk[1] ^ FK[1]) >>> 0
  k[2] = (mk[2] ^ FK[2]) >>> 0
  k[3] = (mk[3] ^ FK[3]) >>> 0

  for (let i = 0; i < 32; i++) {
    k[i + 4] = (k[i] ^ TPrime(k[i + 1] ^ k[i + 2] ^ k[i + 3] ^ CK[i])) >>> 0
    rk[i] = k[i + 4]
  }
  return rk
}

function sm4BlockEncrypt(block: Uint32Array, rk: Uint32Array): Uint32Array {
  const x = new Uint32Array(36)
  x[0] = block[0]
  x[1] = block[1]
  x[2] = block[2]
  x[3] = block[3]

  for (let i = 0; i < 32; i++) {
    x[i + 4] = (x[i] ^ T(x[i + 1] ^ x[i + 2] ^ x[i + 3] ^ rk[i])) >>> 0
  }

  return new Uint32Array([x[35], x[34], x[33], x[32]])
}

function sm4BlockDecrypt(block: Uint32Array, rk: Uint32Array): Uint32Array {
  const x = new Uint32Array(36)
  x[0] = block[0]
  x[1] = block[1]
  x[2] = block[2]
  x[3] = block[3]

  for (let i = 0; i < 32; i++) {
    x[i + 4] = (x[i] ^ T(x[i + 1] ^ x[i + 2] ^ x[i + 3] ^ rk[31 - i])) >>> 0
  }

  return new Uint32Array([x[35], x[34], x[33], x[32]])
}

function pkcs7Pad(data: Uint8Array): Uint8Array {
  const paddingLength = BLOCK_SIZE - (data.length % BLOCK_SIZE)
  const result = new Uint8Array(data.length + paddingLength)
  result.set(data)
  result.fill(paddingLength, data.length)
  return result
}

function pkcs7Unpad(data: Uint8Array): Uint8Array {
  if (data.length === 0) {
    const err = new Error('Empty data for unpadding')
    ;(err as { code?: string }).code = 'PKCS7_INVALID'
    throw err
  }
  const paddingLength = data[data.length - 1]
  if (paddingLength > BLOCK_SIZE || paddingLength === 0) {
    const err = new Error(`Invalid PKCS7 padding length: ${paddingLength}`)
    ;(err as { code?: string }).code = 'PKCS7_INVALID'
    throw err
  }
  return data.slice(0, data.length - paddingLength)
}

function stringToUtf8Bytes(str: string): Uint8Array {
  const encoder = new TextEncoder()
  return encoder.encode(str)
}

function base64Encode(bytes: Uint8Array): string {
  let binary = ''
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i])
  }
  return btoa(binary)
}

function base64Decode(base64: string): Uint8Array {
  // 自带宽容解码（等价 WHATWG forgiving-base64 去掉尾部严格限制）：
  // 兼容标准/URL-safe 字母表、缺失 padding、多余 '='；跨环境行为一致（不依赖 atob 实现）
  const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
  const s = base64.trim().replace(/-/g, '+').replace(/_/g, '/').replace(/=/g, '')
  let acc = 0
  let bits = 0
  const out: number[] = []
  for (const ch of s) {
    const v = chars.indexOf(ch)
    if (v === -1) {
      const err = new Error('Base64 解码失败：输入不是有效的 Base64 字符串')
      ;(err as { code?: string }).code = 'INVALID_B64'
      throw err
    }
    acc = (acc << 6) | v
    bits += 6
    if (bits >= 8) {
      bits -= 8
      out.push((acc >>> bits) & 0xff)
    }
  }
  return new Uint8Array(out)
}

function initRoundKeys(keyBytes: Uint8Array): Uint32Array {
  if (keyBytes.length !== BLOCK_SIZE) {
    // Pad or truncate to 16 bytes
    const padded = new Uint8Array(BLOCK_SIZE)
    padded.set(keyBytes.slice(0, BLOCK_SIZE))
    return generateRoundKeys(bytesToU32Array(padded))
  }
  return generateRoundKeys(bytesToU32Array(keyBytes))
}

/**
 * SM4 ECB 加密
 * @param plaintext 明文字符串
 * @param key 密钥字符串（取前 16 字节作为 SM4 密钥）
 * @returns Base64 编码的密文
 */
export function encrypt(plaintext: string, key: string): string {
  try {
    const keyBytes = stringToUtf8Bytes(key)
    const rk = initRoundKeys(keyBytes)

    const data = stringToUtf8Bytes(plaintext)
    const padded = pkcs7Pad(data)

    const encrypted = new Uint8Array(padded.length)

    for (let i = 0; i < padded.length; i += BLOCK_SIZE) {
      const chunk = padded.slice(i, i + BLOCK_SIZE)
      const u32Chunk = bytesToU32Array(chunk)
      const encChunk = sm4BlockEncrypt(u32Chunk, rk)
      encrypted.set(u32ArrayToBytes(encChunk, BLOCK_SIZE), i)
    }

    return base64Encode(encrypted)
  } catch (e) {
    const msg = e instanceof Error ? e.message : String(e)
    return `加密失败: ${msg}`
  }
}

/**
 * SM4 ECB 解密
 * @param ciphertext Base64 编码的密文
 * @param key 密钥字符串（取前 16 字节作为 SM4 密钥）
 * @returns 明文字符串
 */
export function decrypt(ciphertext: string, key: string): string {
  try {
    return decryptStrict(ciphertext, key)
  } catch (e) {
    const code = (e as { code?: string })?.code
    if (code === 'LENGTH_NOT_BLOCK') {
      return '解密失败: 密文长度不是 16 的倍数，可能不是有效的 SM4 ECB 密文'
    }
    if (code === 'INVALID_B64') {
      return '解密失败: Base64 解码失败：输入不是有效的 Base64 字符串'
    }
    const msg = e instanceof Error ? e.message : String(e)
    return `解密失败: ${msg}`
  }
}

/** 严格解密：失败抛错并带 code（LENGTH_NOT_BLOCK / INVALID_B64 / PKCS7_INVALID / NOT_UTF8） */
function decryptStrict(ciphertext: string, key: string): string {
  const keyBytes = stringToUtf8Bytes(key)
  const rk = initRoundKeys(keyBytes)

  const encrypted = base64Decode(ciphertext)

  if (encrypted.length % BLOCK_SIZE !== 0) {
    const err = new Error('密文长度不是 16 的倍数，可能不是有效的 SM4 ECB 密文')
    ;(err as { code?: string }).code = 'LENGTH_NOT_BLOCK'
    throw err
  }

  const decrypted = new Uint8Array(encrypted.length)

  for (let i = 0; i < encrypted.length; i += BLOCK_SIZE) {
    const chunk = encrypted.slice(i, i + BLOCK_SIZE)
    const u32Chunk = bytesToU32Array(chunk)
    const decChunk = sm4BlockDecrypt(u32Chunk, rk)
    decrypted.set(u32ArrayToBytes(decChunk, BLOCK_SIZE), i)
  }

  const unpadded = pkcs7Unpad(decrypted)
  // 严格 UTF-8：错钥解出的随机字节在此抛错（错钥下 PKCS7 长度偶合法、内容必非法）
  const decoder = new TextDecoder('utf-8', { fatal: true })
  let text: string
  try {
    text = decoder.decode(unpadded)
  } catch {
    const err = new Error('解出内容不是 UTF-8 文本')
    ;(err as { code?: string }).code = 'NOT_UTF8'
    throw err
  }
  return text
}

/* ══════════ 智能解密（sm4-tool-smart-paste）：支持粘贴 tcpdump 原始输出 ══════════ */

export interface SmartDecryptResult {
  /** 解出的明文 */
  text: string
  /** 剥离的行首粘连字符数（0 = 未粘连） */
  strip: number
  /** 候选令牌长度 */
  length: number
}

export interface SmartDecryptFail {
  /** 解密失败的候选令牌 */
  candidate: string
  /** 按根因分级的人读失败原因（密钥不匹配 / 数据不完整 / 解密失败） */
  reason: string
}

/** 候选令牌最短长度：SM4 最短 2 块密文 = 24 字符（支持工具箱手工短串），过滤零散杂质 */
const CANDIDATE_MIN = 24
/** 行首粘连字符实测 ≤3，扫描上限 8 留足余量 */
const GLUE_STRIP_LIMIT = 8
const CANDIDATE_RE = new RegExp(`[A-Za-z0-9+/=_-]{${CANDIDATE_MIN},}`, 'g')

/**
 * 从原始粘贴（整段 tcpdump -A 输出、多行、含杂质）中提取密文候选令牌：
 * 按出现顺序去重；剔除以 / 开头的令牌（PUT 路径含 - 的 UUID 会被字符集捞进来）。
 */
export function extractCandidates(input: string): string[] {
  const seen = new Set<string>()
  const out: string[] = []
  for (const m of input.matchAll(CANDIDATE_RE)) {
    const token = m[0]
    if (token.startsWith('/')) continue
    if (!seen.has(token)) {
      seen.add(token)
      out.push(token)
    }
  }
  return out
}

/** 失败根因分类：按第一道失败关卡给真因（密钥不匹配 / 数据不完整 / 通用） */
function classifyFail(e: unknown, candidate: string): string {
  const code = (e as { code?: string })?.code
  if (code === 'PKCS7_INVALID' || code === 'NOT_UTF8') {
    return '密钥不匹配：能解码但解出的不是明文——请核对密钥是否为该平台实例的 EDGE_SM4_KEY'
  }
  if (code === 'LENGTH_NOT_BLOCK') {
    const bytes = (() => {
      try {
        return base64Decode(candidate).length
      } catch {
        return 0
      }
    })()
    return `数据不完整：解码后 ${bytes} 字节，不是 SM4 块（16 字节）的整数倍——密文被截断或含粘入字符；请清洗后重试，若确认串完整仍失败则核对密钥`
  }
  return '解密失败：' + (e instanceof Error ? e.message : String(e))
}

/**
 * 智能解密：粘贴原始输出（整段 tcpdump、多行、行首粘字节）自动提取候选并逐个解密。
 * 定性规则：未剥离原串（k=0）若能对齐解码但解出乱文 = 密钥不对，立即定性不再扫描
 * （错钥下逐前缀暴力尝试存在随机假成功）；仅长度不对齐（粘连/截断特征）时做剥离扫描。
 */
export function decryptSmart(input: string, key: string): { results: SmartDecryptResult[]; fails: SmartDecryptFail[] } {
  const results: SmartDecryptResult[] = []
  const fails: SmartDecryptFail[] = []
  for (const cand of extractCandidates(input)) {
    let firstErr: unknown = null
    let done: SmartDecryptResult | null = null
    const limit = Math.min(Math.max(1, cand.length - 32), GLUE_STRIP_LIMIT)
    for (let k = 0; k <= limit; k++) {
      if (
        k > 0 &&
        firstErr &&
        ((firstErr as { code?: string }).code === 'PKCS7_INVALID' ||
          (firstErr as { code?: string }).code === 'NOT_UTF8')
      ) {
        break // 对齐但乱文 = 钥错：立即定性，避免假成功
      }
      try {
        const text = decryptStrict(cand.slice(k), key)
        done = { text, strip: k, length: cand.length }
        break
      } catch (e) {
        // 定性只看 k=0（未剥离原串）的真实失败原因——剥前缀只负责救援成功，不改变定性
        //（错钥/截断混用时，乱码偶过 PKCS7+UTF-8 校验会污染分类）
        if (k === 0) firstErr = e
      }
    }
    if (done) results.push(done)
    else fails.push({ candidate: cand, reason: classifyFail(firstErr ?? new Error('UNKNOWN'), cand) })
  }
  return { results, fails }
}
