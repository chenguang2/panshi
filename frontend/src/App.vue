<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ConfigProvider } from 'ant-design-vue'
import zhCN from 'ant-design-vue/es/locale/zh_CN'
import MigrationLockBanner from '@/components/MigrationLockBanner.vue'
import ForceChangePasswordDialog from '@/components/ForceChangePasswordDialog.vue'
import { FORCE_CHANGE_PASSWORD_EVENT } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useFeaturesStore } from '@/stores/features'
import { resolveAccentPreset } from '@/config/appearance'
import type { ChangePasswordResponse } from '@/types'

// antd 主题：主色跟随品牌色相预设（accent-preset-theme，单一事实源 config/appearance.ts）。
// 基础 token 与产品设计 token 同一条声明链；colorPrimary 为预设 oklch 的
// gamut-mapped 精确 hex（canvas 取样），自绘组件（CSS 变量）与 antd 原生组件同源同色。
const featuresStore = useFeaturesStore()
const themeConfig = computed(() => ({
  token: {
    colorPrimary: resolveAccentPreset(featuresStore.appearance.accent).antdHex,
    colorBgLayout: '#f5f5f7',
    colorBgContainer: '#fff',
    colorBorder: '#e0e0e0',
    colorText: '#1a1a2e',
    colorTextSecondary: '#666',
    borderRadius: 6,
    borderRadiusLG: 8,
    borderRadiusSM: 4,
    // 字体族统一到应用 --font-body（= 设计 token 同一条声明链，含 SF Pro Text / Inter）：
    // antd 默认把 token.fontFamily 注入到所有 [class^="ant-"] 元素，表格/弹层因此一直用
    // 它自己的栈（缺 SF Pro Text/Inter），在装有这些字体的机器上同一 px 会比设计页小一档（r6-①）
    fontFamily: 'var(--font-body)',
  },
}))

// ── 默认口令守卫全局兜底（default-password-guard-switch D5）──
// api 拦截器识别 403+code 后派发事件（覆盖「刷新页面后仍持带标记 token」的
// 存量会话）；Login 场景由 Login.vue 自行挂同一组件，v-if 标记天然去重。
const authStore = useAuthStore()
const forcePwdOpen = ref(false)

const onForcePwdEvent = () => {
  forcePwdOpen.value = true
}

onMounted(() => window.addEventListener(FORCE_CHANGE_PASSWORD_EVENT, onForcePwdEvent))
onUnmounted(() => window.removeEventListener(FORCE_CHANGE_PASSWORD_EVENT, onForcePwdEvent))

function handleForcePwdSuccess(data: ChangePasswordResponse) {
  authStore.applySession(data)
  forcePwdOpen.value = false
}
</script>

<template>
  <ConfigProvider :theme="themeConfig" :locale="zhCN">
    <!-- 全局迁移锁横幅：fixed 顶条，不占布局流（D5 事件驱动零轮询） -->
    <MigrationLockBanner />
    <!-- 默认口令守卫全局兜底弹窗：不可关闭，改密成功换发 token 后消失 -->
    <ForceChangePasswordDialog
      v-model:open="forcePwdOpen"
      tip="检测到当前仍在使用默认口令，为保障系统安全，请修改密码后继续使用。"
      @success="handleForcePwdSuccess"
    />
    <router-view />
  </ConfigProvider>
</template>
