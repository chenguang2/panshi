<template>
  <!-- [classic-layout] 原版实现（login-layout-variants：appearance.login_layout = classic，默认） -->
  <div v-if="!isSplit" class="login-body login-classic">
    <div class="login-card">
      <!-- 品牌区域：保留原生 HTML，不是表单行为，不需要 Ant Design -->
      <div class="login-brand">
        <img :src="logoIcon" class="login-brand-icon" />
        <span class="login-brand-name">{{ featuresStore.branding.brand_name }}</span>
        <span class="login-brand-sub">统一接入平台</span>
        <div class="login-divider"></div>
      </div>

      <!-- 错误提示：保留原生 HTML，轻量展示与 Ant Design 无关 -->
      <div v-if="errorMsg" class="login-error">
        <span class="login-error-icon">&#x26A0;</span>
        <span>{{ errorMsg }}</span>
      </div>

      <!-- ↓↓↓ 改这里：裸 <form> + <input> → Ant Design ↓↓↓ -->
      <form @submit.prevent="handleLogin" class="login-form">
        <div class="login-field-wrap">
          <label class="login-field-label" for="username">用户名</label>
          <a-input
            id="username"
            autofocus
            v-model:value="formState.username"
            placeholder="请输入管理员账号"
            autocomplete="username"
            size="large"
            :status="fieldErrors.username ? 'error' : undefined"
          >
            <template #prefix>
              <span class="ant-input-icon">&#x1F464;</span>
            </template>
          </a-input>
          <div v-if="fieldErrors.username" class="login-field-error">{{ fieldErrors.username }}</div>
        </div>

        <div class="login-field-wrap">
          <label class="login-field-label" for="password">密码</label>
          <a-input-password
            id="password"
            v-model:value="formState.password"
            placeholder="请输入密码"
            autocomplete="current-password"
            size="large"
            :status="fieldErrors.password ? 'error' : undefined"
          >
            <template #prefix>
              <span class="ant-input-icon">&#x1F512;</span>
            </template>
          </a-input-password>
          <div v-if="fieldErrors.password" class="login-field-error">{{ fieldErrors.password }}</div>
        </div>

        <div class="login-options">
          <a-checkbox v-model:checked="formState.remember">记住我</a-checkbox>
          <a href="#" class="forgot-link" tabindex="-1" @click.prevent="handleForgotPassword">忘记密码？</a>
        </div>

        <a-button type="primary" html-type="submit" :loading="submitting" block size="large" class="login-btn">
          登 录
        </a-button>
      </form>
      <!-- ↑↑↑ 改这里 ↑↑↑ -->

      <div class="login-token-hint">
        <span>&#x1F511;</span>
        <span>Bearer</span>
        <span class="token-dot"></span>
        <span class="token-dot"></span>
        <span class="token-dot"></span>
        <span class="token-dot"></span>
        <span class="token-dot"></span>
      </div>

      <div class="login-footer">
        <div class="login-footer-version">
          {{ featuresStore.branding.product_name }} {{ featuresStore.branding.version }}
        </div>
        <div class="login-footer-copy">&copy; 2011~2026 EmbraceSource</div>
      </div>
    </div>
  </div>

  <!-- [split-layout] C 分屏叙事（appearance.login_layout = split；窄屏退化单卡） -->
  <div v-else class="login-body login-split">
    <div class="split-wrap">
      <div class="split-left">
        <div class="split-inner">
          <div class="split-logo">
            <img :src="logoIcon" alt="磐" />
            <span>{{ featuresStore.branding.brand_name }}</span>
          </div>
          <div class="split-feat">
            <div v-for="feat in loginFeatures" :key="feat.title" class="f">
              <div class="ic">{{ feat.icon || '◈' }}</div>
              <div>
                <div class="ft">{{ feat.title }}</div>
                <div class="fd">{{ feat.desc }}</div>
              </div>
            </div>
          </div>
          <div class="split-foot">&copy; 2011~2026 EmbraceSource</div>
        </div>
      </div>
      <div class="split-right">
        <h3>欢迎回来</h3>
        <div class="split-sub">登录以继续使用统一接入平台</div>

        <div v-if="errorMsg" class="sp-error">
          <span class="login-error-icon">&#x26A0;</span>
          <span>{{ errorMsg }}</span>
        </div>

        <form @submit.prevent="handleLogin" class="sp-form">
          <div class="sp-field">
            <label class="sp-field-label" for="username">用户名</label>
            <div class="sp-input-wrap" :class="{ 'has-error': fieldErrors.username }">
              <input
                id="username"
                v-model="formState.username"
                type="text"
                class="sp-input"
                placeholder="请输入管理员账号"
                autocomplete="username"
                autofocus
              />
            </div>
            <div v-if="fieldErrors.username" class="sp-field-error">{{ fieldErrors.username }}</div>
          </div>
          <div class="sp-field">
            <label class="sp-field-label" for="password">密码</label>
            <div class="sp-input-wrap" :class="{ 'has-error': fieldErrors.password }">
              <input
                id="password"
                v-model="formState.password"
                :type="showPassword ? 'text' : 'password'"
                class="sp-input"
                placeholder="请输入密码"
                autocomplete="current-password"
              />
              <button type="button" class="sp-pw-toggle" tabindex="-1" @click="showPassword = !showPassword">
                {{ showPassword ? '隐藏' : '显示' }}
              </button>
            </div>
            <div v-if="fieldErrors.password" class="sp-field-error">{{ fieldErrors.password }}</div>
          </div>
          <div class="sp-options">
            <label class="sp-remember"><input v-model="formState.remember" type="checkbox" /> 记住我</label>
            <a href="#" class="forgot-link" tabindex="-1" @click.prevent="handleForgotPassword">忘记密码？</a>
          </div>
          <button type="submit" class="sp-btn" :disabled="submitting">
            {{ submitting ? '登录中…' : '登 录' }}
          </button>
        </form>
      </div>
    </div>
  </div>

  <!-- 默认口令守卫：强制改密弹窗（不可关闭，改密成功换发 token 后进入系统） -->
  <ForceChangePasswordDialog v-model:open="forcePwdOpen" :tip="FORCE_PWD_TIP" @success="handleForcePwdSuccess" />
</template>

<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useFeaturesStore } from '@/stores/features'
import { showOverlayModal } from '@/composables/useOverlayModal'
import ForceChangePasswordDialog from '@/components/ForceChangePasswordDialog.vue'
import { normalizeLoginFeatures } from '@/utils/loginFeatures'
import type { ChangePasswordResponse } from '@/types'
import logoIcon from '@/assets/icon.png'

const router = useRouter()
const authStore = useAuthStore()
// branding-configuration：主品牌/页脚文案由 features.yaml branding 命名空间驱动
const featuresStore = useFeaturesStore()

// login-layout-variants：classic（原版，默认）/ split（分屏叙事），appearance.login_layout 驱动
const isSplit = computed(() => featuresStore.appearance.login_layout === 'split')
const loginFeatures = computed(() => normalizeLoginFeatures(featuresStore.appearance.login_features))

const submitting = ref(false)
const errorMsg = ref('')
const forcePwdOpen = ref(false)
const FORCE_PWD_TIP = '检测到当前仍在使用默认口令，为保障系统安全，请修改密码后继续使用。'
// 表现层（split 分支原生输入）：密码可见性切换
const showPassword = ref(false)

/** 改密成功：store.login 已写入旧 token，这里用端点返回的新 token 整体换发后进入系统 */
function handleForcePwdSuccess(data: ChangePasswordResponse) {
  authStore.applySession(data)
  forcePwdOpen.value = false
  router.push('/')
}

interface LoginForm {
  username: string
  password: string
  remember: boolean
}

const formState = reactive<LoginForm>({
  username: '',
  password: '',
  remember: true,
})

const fieldErrors = reactive({ username: '', password: '' })

function validateForm(): boolean {
  fieldErrors.username = ''
  fieldErrors.password = ''

  if (!formState.username.trim() && !formState.password.trim()) {
    errorMsg.value = '请输入用户名和密码'
    return false
  }
  if (!formState.username.trim()) {
    fieldErrors.username = '请输入用户名'
    return false
  }
  if (!formState.password.trim()) {
    fieldErrors.password = '请输入密码'
    return false
  }
  return true
}

async function handleLogin() {
  fieldErrors.username = ''
  fieldErrors.password = ''
  errorMsg.value = ''

  if (!validateForm()) return

  submitting.value = true
  try {
    const result = await authStore.login(formState.username.trim(), formState.password.trim())
    if (result.must_change_password) {
      // 默认口令守卫：登录态已写入（store.login），拦截跳转，强制改密成功后再进入
      forcePwdOpen.value = true
    } else {
      router.push('/')
    }
  } catch (error: any) {
    errorMsg.value = error.response?.data?.detail || '用户名或密码错误，请重试'
  } finally {
    submitting.value = false
  }
}

// 忘记密码：本平台无自助改密流程（用户由管理员维护），提示联系管理员重置
function handleForgotPassword() {
  showOverlayModal({
    title: '忘记密码',
    content: '请联系系统管理员重置密码，管理员可在「系统管理 → 用户管理」中重置。',
    showCancel: false,
    okText: '知道了',
  })
}
</script>

<style scoped>
/* ── 以下是视觉样式，与当前设计稿完全一致 ── */

.login-body {
  background: var(--sidebar-bg);
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 20px;
  position: relative;
}

.login-body::before {
  content: '';
  position: fixed;
  inset: 0;
  background: radial-gradient(
    ellipse 600px 400px at 50% 40%,
    color-mix(in srgb, var(--accent) 6%, transparent),
    transparent
  );
  pointer-events: none;
}

.login-card {
  position: relative;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.3);
  width: 100%;
  max-width: 400px;
  padding: 44px 36px 32px;
  animation: cardFadeIn 0.4s ease;
}

@keyframes cardFadeIn {
  from {
    opacity: 0;
    transform: translateY(12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.login-brand {
  text-align: center;
  margin-bottom: 36px;
}

.login-brand-icon {
  width: 52px;
  height: 52px;
  border-radius: var(--radius-md);
  object-fit: contain;
  margin-bottom: 14px;
  box-shadow: 0 4px 12px color-mix(in srgb, var(--accent) 25%, transparent);
}

.login-brand-name {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--fg);
  display: block;
  line-height: 1.3;
}

.login-brand-sub {
  font-size: 12px;
  color: var(--muted);
  margin-top: 4px;
  font-weight: 400;
}

.login-divider {
  width: 32px;
  height: 2px;
  background: var(--accent);
  border-radius: 2px;
  margin: 16px auto 20px;
  opacity: 0.5;
}

.login-error {
  display: flex;
  align-items: center;
  gap: 8px;
  background: color-mix(in srgb, var(--danger) 8%, transparent);
  border: 1px solid color-mix(in srgb, var(--danger) 18%, transparent);
  border-radius: var(--radius-md);
  padding: 10px 12px;
  margin-bottom: 16px;
  font-size: 12px;
  color: var(--danger);
}

.login-error-icon {
  flex-shrink: 0;
  font-size: 14px;
}

/* ── 表单样式 ── */

.login-field-wrap {
  margin-bottom: 18px;
}

.login-field-label {
  display: block;
  margin-bottom: 6px;
  font-size: 13px;
  color: var(--muted);
  font-weight: 500;
}

/* a-input / a-input-password 高度和圆角 */
.login-form :deep(.ant-input-affix-wrapper),
.login-form :deep(.ant-input) {
  border-radius: var(--radius-md) !important;
}

.login-form :deep(.ant-input-affix-wrapper-lg),
.login-form :deep(.ant-input-lg) {
  padding: 6px 12px;
}

.login-form :deep(.ant-input-prefix) {
  margin-right: 8px;
}

/* 输入框前缀图标 */
.ant-input-icon {
  font-size: 14px;
  opacity: 0.5;
}

/* 字段级错误提示 */
.login-field-error {
  font-size: 12px;
  color: var(--danger);
  margin-top: 4px;
}

/* 选项行 */
.login-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 22px;
}

.forgot-link {
  font-size: 12px;
  color: var(--accent) !important;
  font-weight: 500;
}
.forgot-link:hover {
  text-decoration: underline;
}

/* 登录按钮 —— a-button 的视觉完全匹配设计稿 */
.login-btn {
  height: 42px !important;
  font-size: 14px !important;
  font-weight: 600 !important;
  letter-spacing: 0.02em !important;
  border: none !important;
  border-radius: var(--radius-md) !important;
  background: linear-gradient(135deg, var(--accent), var(--info)) !important;
  box-shadow: 0 4px 16px color-mix(in srgb, var(--accent) 30%, transparent) !important;
}
.login-btn:hover {
  opacity: 0.92 !important;
  box-shadow: 0 6px 24px color-mix(in srgb, var(--accent) 40%, transparent) !important;
  background: linear-gradient(135deg, var(--accent), var(--info)) !important;
}
.login-btn:active {
  opacity: 0.85 !important;
}

/* 底部装饰 */
.login-token-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: 18px;
  font-size: 11px;
  color: color-mix(in srgb, var(--muted) 50%, transparent);
}

.token-dot {
  display: inline-block;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.4;
}

.login-footer {
  text-align: center;
  margin-top: 28px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
}

.login-footer-version {
  font-size: 11px;
  color: var(--muted);
  font-weight: 500;
  letter-spacing: 0.02em;
}

.login-footer-copy {
  font-size: 11px;
  color: color-mix(in srgb, var(--muted) 50%, transparent);
  margin-top: 4px;
}

/* 浏览器自动填充底色归一（login-layout-variants 用户反馈：Chrome -webkit-autofill
   的签名浅蓝底压在白卡上很突兀）——填充底色压回面板底色，文字/光标保持前景色；
   transition 长时锁阻止 Chrome 的底色渐显动画。两布局同修。 */
.login-classic :deep(input:-webkit-autofill),
.login-split .sp-input:-webkit-autofill {
  -webkit-text-fill-color: var(--fg);
  caret-color: var(--fg);
  -webkit-box-shadow: 0 0 0 1000px var(--surface) inset;
  transition: background-color 99999s ease-in-out 0s;
}

/* ═══ split：分屏叙事（sp- 前缀，与原版 .login-* 类零冲突） ═══ */

.login-split {
  background:
    radial-gradient(600px 400px at 20% 15%, oklch(45% 0.1 220 / 50%), transparent 65%),
    linear-gradient(160deg, oklch(26% 0.03 240), oklch(16% 0.015 250));
  padding: 40px 24px;
}
/* 居中悬浮双栏卡（2026-12-08 比例修正：原全高贴边分栏在宽屏下左面板过空、右列成「半截抽屉」） */
.login-split .split-wrap {
  display: flex;
  width: 100%;
  max-width: 1100px;
  min-height: 620px;
  margin: 0 auto;
  border-radius: 14px;
  overflow: hidden;
  box-shadow:
    0 24px 60px oklch(0% 0 0 / 45%),
    0 4px 16px oklch(0% 0 0 / 20%);
}
.login-split .split-left {
  flex: 1.15;
  padding: 40px 44px;
  display: flex;
}
/* 内容列：水平居中（单一左轴，消灭贴左+右侧空洞）；品牌陈述级字号（对标 Supabase/Stripe 分屏品牌面） */
.login-split .split-inner {
  width: 100%;
  max-width: 460px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
}
.login-split .split-logo {
  display: flex;
  align-items: center;
  gap: 12px;
}
.login-split .split-logo img {
  width: 42px;
  height: 42px;
  border-radius: 11px;
}
.login-split .split-logo span {
  font-size: 19px;
  font-weight: 700;
  color: #fff;
  letter-spacing: 0.01em;
}
.login-split .split-feat {
  display: flex;
  flex-direction: column;
  gap: 24px;
  margin: auto 0;
  padding: 26px 0;
}
.login-split .split-feat .f {
  display: flex;
  gap: 15px;
  align-items: flex-start;
}
.login-split .split-feat .ic {
  width: 42px;
  height: 42px;
  border-radius: 11px;
  background: var(--accent-bg);
  color: var(--accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 18px;
}
.login-split .split-feat .ft {
  font-size: 16px;
  font-weight: 600;
  color: oklch(93% 0.008 250);
}
.login-split .split-feat .fd {
  font-size: 13px;
  color: oklch(70% 0.012 250);
  margin-top: 4px;
  line-height: 1.6;
}
.login-split .split-foot {
  color: oklch(50% 0.012 250);
  font-size: 11px;
}
.login-split .split-right {
  width: 360px;
  background: oklch(99% 0.002 250);
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 44px 36px;
  color: oklch(20% 0.02 240);
}
.login-split .split-right h3 {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 4px;
}
.login-split .split-sub {
  font-size: 11.5px;
  color: var(--muted);
  margin-bottom: 22px;
}
.login-split .sp-form {
  display: block;
}
.login-split .sp-field {
  margin-bottom: 14px;
}
.login-split .sp-field-label {
  display: block;
  font-size: 12px;
  font-weight: 500;
  margin-bottom: 5px;
}
.login-split .sp-input-wrap {
  display: flex;
  align-items: center;
  height: 40px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  padding: 0 12px;
  transition:
    border-color var(--dur-fast),
    box-shadow var(--dur-fast);
}
.login-split .sp-input-wrap:focus-within {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-bg);
}
.login-split .sp-input-wrap.has-error {
  border-color: var(--danger, oklch(55% 0.18 28));
}
.login-split .sp-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  background: transparent;
  font-size: 13px;
  color: var(--fg);
  font-family: var(--font-body);
}
.login-split .sp-input::placeholder {
  color: var(--muted);
}
.login-split .sp-pw-toggle {
  border: none;
  background: none;
  color: var(--muted);
  font-size: 11px;
  cursor: pointer;
  padding: 2px 4px;
  flex-shrink: 0;
}
.login-split .sp-pw-toggle:hover {
  color: var(--accent);
}
.login-split .sp-field-error {
  font-size: 11px;
  color: var(--danger, oklch(55% 0.18 28));
  margin-top: 4px;
}
.login-split .sp-error {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  border: 1px solid color-mix(in oklch, var(--danger, oklch(55% 0.18 28)), transparent 70%);
  background: color-mix(in oklch, var(--danger, oklch(55% 0.18 28)), transparent 90%);
  color: var(--danger, oklch(55% 0.18 28));
  border-radius: var(--radius-sm);
  padding: 8px 10px;
  font-size: 12px;
  margin-bottom: 14px;
}
.login-split .sp-options {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 2px 0 16px;
  font-size: 12px;
  color: var(--fg);
}
.login-split .sp-remember {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
}
.login-split .sp-remember input {
  accent-color: var(--accent);
}
.login-split .forgot-link {
  color: var(--accent);
  text-decoration: none;
}
.login-split .forgot-link:hover {
  text-decoration: underline;
}
.login-split .sp-btn {
  width: 100%;
  height: 42px;
  border-radius: var(--radius-md);
  border: none;
  background: linear-gradient(180deg, var(--accent), var(--accent-hover, var(--accent)));
  color: #fff;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-body);
  transition: filter var(--dur-fast);
}
.login-split .sp-btn:hover {
  filter: brightness(1.06);
}
.login-split .sp-btn:disabled {
  opacity: 0.6;
  cursor: default;
}

/* 窄屏退化：隐藏左品牌面，右表单铺满 */
@media (max-width: 900px) {
  .login-split {
    padding: 20px;
  }
  .login-split .split-left {
    display: none;
  }
  .login-split .split-wrap {
    max-width: 400px;
    min-height: 0;
    margin: 0 auto;
  }
  .login-split .split-right {
    width: 100%;
    padding: 36px 30px;
  }
}
</style>
