<template>
  <div class="login-body">
    <div class="login-card">
      <!-- 品牌区（frontend-page-skeleton-modernization D2）：token 化重建，认证契约不动 -->
      <div class="login-brand">
        <img :src="logoIcon" class="login-brand-icon" alt="磐" />
        <span class="login-brand-name">{{ featuresStore.branding.brand_name }}</span>
        <span class="login-brand-sub">统一接入平台</span>
      </div>

      <div v-if="errorMsg" class="login-error">
        <span class="login-error-icon">&#x26A0;</span>
        <span>{{ errorMsg }}</span>
      </div>

      <form @submit.prevent="handleLogin" class="login-form">
        <div class="login-field">
          <label class="login-field-label" for="username">用户名</label>
          <div class="login-input-wrap" :class="{ 'has-error': fieldErrors.username }">
            <input
              id="username"
              v-model="formState.username"
              type="text"
              class="login-input"
              placeholder="请输入管理员账号"
              autocomplete="username"
              autofocus
            />
          </div>
          <div v-if="fieldErrors.username" class="login-field-error">{{ fieldErrors.username }}</div>
        </div>

        <div class="login-field">
          <label class="login-field-label" for="password">密码</label>
          <div class="login-input-wrap" :class="{ 'has-error': fieldErrors.password }">
            <input
              id="password"
              v-model="formState.password"
              :type="showPassword ? 'text' : 'password'"
              class="login-input"
              placeholder="请输入密码"
              autocomplete="current-password"
            />
            <button
              type="button"
              class="login-pw-toggle"
              tabindex="-1"
              :aria-label="showPassword ? '隐藏密码' : '显示密码'"
              @click="showPassword = !showPassword"
            >
              {{ showPassword ? '隐藏' : '显示' }}
            </button>
          </div>
          <div v-if="fieldErrors.password" class="login-field-error">{{ fieldErrors.password }}</div>
        </div>

        <div class="login-options">
          <label class="login-remember"> <input v-model="formState.remember" type="checkbox" /> 记住我 </label>
          <a href="#" class="forgot-link" tabindex="-1" @click.prevent="handleForgotPassword">忘记密码？</a>
        </div>

        <button type="submit" class="login-btn" :disabled="submitting">
          {{ submitting ? '登录中…' : '登 录' }}
        </button>
      </form>

      <div class="login-footer">
        <div class="login-footer-version">
          {{ featuresStore.branding.product_name }} {{ featuresStore.branding.version }}
        </div>
        <div class="login-footer-copy">&copy; 2011~2026 EmbraceSource</div>
      </div>
    </div>

    <!-- 默认口令守卫：强制改密弹窗（不可关闭，改密成功换发 token 后进入系统） -->
    <ForceChangePasswordDialog v-model:open="forcePwdOpen" :tip="FORCE_PWD_TIP" @success="handleForcePwdSuccess" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useFeaturesStore } from '@/stores/features'
import { showOverlayModal } from '@/composables/useOverlayModal'
import ForceChangePasswordDialog from '@/components/ForceChangePasswordDialog.vue'
import type { ChangePasswordResponse } from '@/types'
import logoIcon from '@/assets/icon.png'

const router = useRouter()
const authStore = useAuthStore()
// branding-configuration：主品牌/页脚文案由 features.yaml branding 命名空间驱动
const featuresStore = useFeaturesStore()

const submitting = ref(false)
const errorMsg = ref('')
const forcePwdOpen = ref(false)
// 表现层：密码可见性切换（frontend-page-skeleton-modernization D2）
const showPassword = ref(false)
const FORCE_PWD_TIP = '检测到当前仍在使用默认口令，为保障系统安全，请修改密码后继续使用。'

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
/* ── Login 表现层（frontend-page-skeleton-modernization D2）：
   统一 token 重建——纯净深底 + accent 微光、border 化卡片、40px 输入 + accent 聚焦光晕；
   认证契约（#username/#password id、记住我、强制改密）零改动。 ── */

.login-body {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background:
    radial-gradient(900px 420px at 50% -8%, var(--accent-bg), transparent), var(--login-bg, oklch(24% 0.02 250));
}

.login-card {
  width: 380px;
  background: var(--surface);
  border: 1px solid color-mix(in oklch, var(--fg), transparent 92%);
  border-radius: var(--radius-lg);
  padding: 34px 32px 24px;
  box-shadow: var(--shadow-lg);
}

.login-brand {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  margin-bottom: 26px;
}
.login-brand-icon {
  width: 44px;
  height: 44px;
  border-radius: var(--radius-lg);
  margin-bottom: 3px;
}
.login-brand-name {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 0.01em;
}
.login-brand-sub {
  font-size: 11px;
  color: var(--muted);
}

.login-error {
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

.login-form {
  display: flex;
  flex-direction: column;
}
.login-field {
  margin-bottom: 14px;
}
.login-field-label {
  display: block;
  font-size: 12px;
  font-weight: 500;
  margin-bottom: 5px;
}
.login-input-wrap {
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
.login-input-wrap:focus-within {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-bg);
}
.login-input-wrap.has-error {
  border-color: var(--danger, oklch(55% 0.18 28));
}
.login-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  background: transparent;
  font-size: 13px;
  color: var(--fg);
  font-family: var(--font-body);
}
.login-input::placeholder {
  color: var(--muted);
}
.login-pw-toggle {
  border: none;
  background: none;
  color: var(--muted);
  font-size: 11px;
  cursor: pointer;
  padding: 2px 4px;
  flex-shrink: 0;
}
.login-pw-toggle:hover {
  color: var(--accent);
}
.login-field-error {
  font-size: 11px;
  color: var(--danger, oklch(55% 0.18 28));
  margin-top: 4px;
}

.login-options {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 2px 0 16px;
  font-size: 11.5px;
  color: var(--muted);
}
.login-remember {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
}
.forgot-link {
  color: var(--accent);
  text-decoration: none;
}
.forgot-link:hover {
  text-decoration: underline;
}

.login-btn {
  height: 40px;
  border-radius: var(--radius-md);
  border: none;
  background: var(--accent);
  color: #fff;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-body);
  transition: filter var(--dur-fast);
}
.login-btn:hover {
  filter: brightness(1.06);
}
.login-btn:disabled {
  opacity: 0.6;
  cursor: default;
}

.login-footer {
  margin-top: 22px;
  padding-top: 14px;
  border-top: 1px solid color-mix(in oklch, var(--fg), transparent 94%);
  text-align: center;
  font-size: 10.5px;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

/* 深色主题登录底色（批次① token 集跟随） */
[data-theme='dark'] .login-body {
  background: radial-gradient(900px 420px at 50% -8%, var(--accent-bg), transparent), oklch(13% 0.012 250);
}
</style>
