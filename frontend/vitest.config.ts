import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'
import path from 'path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    include: ['src/**/*.{test,spec}.{js,ts}'],
    exclude: ['e2e/**/*'],
    // 并发钉死 4：vitest 4 默认 worker 数 = 核数−1（本机 16 核 = 15），与常驻后台负载争抢时
    // 挂载链真实耗时撞 5s testTimeout 成批假红；A/B 实测（15 worker 28 文件红 vs 4 worker 4 文件红、
    // 超时类 29→0）见 docs/refactoring/vitest-flakiness-investigation-2026-12-07.md
    maxWorkers: 4,
    // Vue #9862 事件 invoker 时间戳守卫免疫（全局）：同 tick 挂载+点击会静默丢 handler，
    // 见 src/__tests__/setup/eventVtsGuard.ts 头注释与 vitest-test-hygiene tasks 批 1.1
    setupFiles: ['./src/__tests__/setup/eventVtsGuard.ts'],
  },
})
