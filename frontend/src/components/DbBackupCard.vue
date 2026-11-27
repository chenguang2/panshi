<template>
  <div class="l5-card db-backup-card">
    <!-- ═══ 工作台卡头：页面私有 bk-tabs 条带（D1：替换 a-tabs；Tab 状态不进 URL） ═══ -->
    <div class="bk-tabs">
      <button class="bk-tab" :class="{ active: activeTab === 'targets' }" @click="activeTab = 'targets'">
        备份位置<span class="bk-tabn">{{ targets.length }}</span>
      </button>
      <button class="bk-tab" :class="{ active: activeTab === 'policy' }" @click="activeTab = 'policy'">
        策略与保留
      </button>
      <button class="bk-tab" :class="{ active: activeTab === 'history' }" @click="activeTab = 'history'">
        备份历史<span
          v-if="historyDotVisible"
          class="bk-dot dbb-history-dot"
          title="最近一次备份失败，点击查看原因"
        ></span
        ><span class="bk-tabn">{{ historyTabCount }}</span>
      </button>
    </div>

    <!-- ═══ 常驻层（sticky）：全局动作区 bk-tabbar + 四格统计 / 提示行 / 运行 hint / 错误横幅（跨 pane 常驻） ═══ -->
    <div class="dbb-persistent">
      <div class="bk-tabbar">
        <span class="bk-zone-hint">每轮备份将同一备份包推送至所有启用位置；单个位置失败不影响其余位置</span>
        <button
          v-if="isDirty"
          class="bk-dirty dbb-dirty-badge"
          title="有未保存修改，点击返回「策略与保留」"
          @click="goToPolicyTab"
        >
          有未保存修改
        </button>
        <span class="t-spacer"></span>
        <button class="tool-btn" :disabled="configLoading" @click="requestRefresh">
          <StrokeIcon name="rotate" :size="13" />{{ configLoading ? '刷新中…' : '刷新' }}
        </button>
        <!-- 危险流入口：红色描边（向导内最终「执行恢复」为 btn-danger 实心，形成入口→确认的递进） -->
        <button class="bk-danger-outline" :disabled="running" @click="openWizard">
          <svg
            width="12"
            height="12"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M12 3v12M7 10l5 5 5-5" />
            <path d="M4 21h16" /></svg
          >恢复数据…
        </button>
        <button
          class="btn btn-primary btn-sm"
          :disabled="runDisabled"
          :title="runBlockedReason"
          :aria-label="runBlockedReason || undefined"
          @click="requestRunNow"
        >
          <StrokeIcon name="rotate" :size="12" />{{ running ? '备份中…' : '立即备份' }}
        </button>
        <span v-if="loaded && enabledTargetCount === 0" class="dbb-run-blocked-hint">{{ runBlockedReason }}</span>
      </div>
      <div class="bk-persist-body">
        <div class="bk-stats dbb-stats">
          <div class="bk-stat dbb-stat">
            <span class="bk-slabel dbb-stat-label">最近成功备份</span>
            <span class="bk-svalue dbb-stat-value" :class="{ 'dbb-muted': !lastSuccessAt }">
              {{ lastSuccessAt ? formatDateTime(lastSuccessAt) : '从未备份' }}
            </span>
          </div>
          <div class="bk-stat dbb-stat">
            <span class="bk-slabel dbb-stat-label">下一轮预计</span>
            <span class="bk-svalue dbb-stat-value" :class="{ 'dbb-muted': !nextRunText }">{{ nextRunText }}</span>
          </div>
          <div class="bk-stat dbb-stat">
            <span class="bk-slabel dbb-stat-label">最近状态</span>
            <span class="bk-svalue dbb-stat-value">
              <span v-if="inProgress" class="badge badge-warning"><span class="dbb-spin"></span>备份进行中</span>
              <span v-else-if="lastStatus" class="pill" :class="statusPillClass(lastStatus)">
                <span class="dot"></span>{{ statusBadgeText(lastStatus) }}
              </span>
              <span v-else class="dbb-muted">尚未运行</span>
            </span>
          </div>
          <div class="bk-stat dbb-stat dbb-stat-schedule">
            <span class="bk-slabel dbb-stat-label">定时调度</span>
            <span class="bk-svalue dbb-stat-value">
              <span v-if="suspendedReason" class="badge badge-warning">{{ suspendedReason }}</span>
              <span v-else :class="enabled ? 'badge badge-success' : 'badge badge-neutral'">{{
                enabled ? '已启用' : '未启用'
              }}</span>
            </span>
          </div>
        </div>
        <div v-if="statusHint || pollHint" class="bk-hints">
          <span v-if="statusHint" class="dbb-status-hint bk-hint-warn">{{ statusHint }}</span>
          <span v-if="pollHint" class="dbb-poll-hint bk-hint-muted">{{ pollHint }}</span>
        </div>
        <div v-if="running" class="bk-run-hint dbb-run-expectation">
          <StrokeIcon name="rotate" :size="13" />正在打包并推送到 {{ enabledTargetCount }} 个启用位置，约需 1–2
          分钟，请勿离开页面
        </div>
        <div v-if="config?.last_error" class="bk-errbar dbb-error" :class="{ expanded: errorExpanded }">
          <div
            class="bk-errhead dbb-error-head"
            role="button"
            tabindex="0"
            @click="toggleError"
            @keydown.enter.prevent="toggleError"
            @keydown.space.prevent="toggleError"
          >
            <span class="bk-errflag dbb-error-flag">&#9888;</span>
            <span class="bk-errline dbb-error-line">{{ errorHead }}</span>
            <span class="bk-errtoggle dbb-error-toggle">{{ errorExpanded ? '收起' : '展开' }}</span>
          </div>
          <pre v-if="errorExpanded" class="dbb-error-detail">{{ config.last_error }}</pre>
        </div>
      </div>
    </div>

    <!-- 适用性空态：注册表中无 SQLite 连接时整卡不适用 -->
    <div v-if="loaded && !applicable" class="bk-pane">
      <div class="empty-state">
        <div class="empty-state-icon">&#128190;</div>
        <p>
          不适用（无已注册的 SQLite 数据库）<template v-if="statusReason">——{{ statusReason }}</template>
        </p>
      </div>
    </div>

    <template v-else>
      <!-- ═══ pane：备份位置（v-show 保活，等价原 a-tabs pane 不销毁语义） ═══ -->
      <div v-show="activeTab === 'targets'" class="bk-pane dbb-pane-targets">
        <div class="bk-sec-title dbb-section-title dbb-title-row">
          <h4>备份位置</h4>
          <span class="t-spacer"></span>
          <button class="btn btn-primary btn-sm" @click="openCreateTarget">新增位置</button>
        </div>
        <div v-if="targets.length === 0" class="dbb-target-empty">
          尚未配置备份位置——点击「新增位置」添加第一个远端目标
        </div>
        <template v-else>
          <a-table
            class="dbb-target-table grid-table"
            :data-source="targets"
            :columns="targetColumns"
            row-key="id"
            :pagination="false"
            :scroll="{ x: 1193 }"
            :table-layout="'fixed'"
            :row-class-name="targetRowClass"
          >
            <template #bodyCell="{ column, record, index }">
              <template v-if="column.key === 'index'">
                <span class="c-idx">{{ index + 1 }}</span>
              </template>
              <template v-else-if="column.key === 'enable'">
                <label
                  class="toggle dbb-row-toggle"
                  :title="record.enabled ? '停用后该位置不再接收新备份' : '启用后参与每轮备份推送'"
                >
                  <input
                    type="checkbox"
                    :checked="record.enabled"
                    :disabled="togglingId === record.id"
                    @change="onTargetToggleChange(record, $event)"
                  />
                  <span class="toggle-slider"></span>
                </label>
              </template>
              <template v-else-if="column.key === 'name'">
                <span class="c-strong dbb-tgt-name">{{ record.name }}</span>
              </template>
              <template v-else-if="column.key === 'addr'">
                <span class="c-mono dbb-tgt-addr">{{ record.host }} : {{ record.port }}</span>
              </template>
              <template v-else-if="column.key === 'dir'">
                <span class="c-mono c-dim dbb-tgt-dir" :title="record.remote_dir">{{ record.remote_dir }}</span>
              </template>
              <template v-else-if="column.key === 'health'">
                <span class="bk-health dbb-tgt-health">
                  <span
                    class="bk-hdot dbb-health-dot"
                    :class="healthDotClass(record.name)"
                    :title="healthTooltip(record.name)"
                  ></span>
                  <span v-if="healthRelative(record.name)" class="bk-hwhen dbb-tgt-pushat">{{
                    healthRelative(record.name)
                  }}</span>
                  <span v-else class="bk-hwhen c-dim">—</span>
                </span>
              </template>
              <template v-else-if="column.key === 'retain'">
                <span class="c-mono dbb-tgt-retain">{{ record.retain_count }}</span>
              </template>
              <template v-else-if="column.key === 'actions'">
                <div class="ops">
                  <button class="op-btn" title="编辑位置（抽屉内保存）" @click="openEditTarget(record)">
                    <svg
                      width="12"
                      height="12"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path d="M12 20h9" />
                      <path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4z" /></svg
                    >编辑
                  </button>
                  <button
                    class="op-btn"
                    :disabled="rowTestingId === record.id"
                    title="仅校验 SSH 连通与凭据，不含目录可写与磁盘空间"
                    @click="testTargetRow(record)"
                  >
                    <svg
                      width="12"
                      height="12"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path d="M22 11.08V12a10 10 0 11-5.93-9.14" />
                      <path d="M22 4L12 14.01l-3-3" /></svg
                    >{{ rowTestingId === record.id ? '测试中…' : '测试' }}
                  </button>
                  <button class="op-btn danger" title="删除位置" @click="confirmDeleteTarget(record)">
                    <svg
                      width="12"
                      height="12"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path d="M4 7h16M9 7V5h6v2M6 7l1 13h10l1-13" /></svg
                    >删除
                  </button>
                </div>
                <!-- L2：行级测试结果与触发行视觉关联（沿用既有类名供测试断言） -->
                <div
                  v-if="rowTestResult && rowTestResult.name === record.name"
                  class="bk-target-testbar dbb-target-testbar"
                  :class="rowTestResult.ok ? 'ok' : 'fail'"
                >
                  「{{ record.name }}」{{ rowTestResult.ok ? '✓' : '✗' }} {{ rowTestResult.message }}
                </div>
              </template>
            </template>
          </a-table>
        </template>
        <div class="bk-table-hint dbb-actions-hint">
          位置的新增 / 编辑在抽屉内完成并独立保存；「测试」仅校验 SSH 连通与凭据，不含目录可写与磁盘空间
        </div>
      </div>

      <!-- ═══ pane：策略与保留（dirty 跟踪/保存/校验零改动） ═══ -->
      <div v-show="activeTab === 'policy'" class="bk-pane dbb-pane-policy">
        <div class="bk-sec-title dbb-section-title dbb-title-row">
          <h4>备份配置（全局）</h4>
          <span class="t-spacer"></span>
          <button
            class="btn btn-sm"
            :class="isDirty ? 'btn-primary' : 'btn-secondary'"
            :disabled="saving || configLoading"
            @click="handleSave"
          >
            {{ saving ? '保存中…' : '保存全局配置' }}
          </button>
        </div>
        <div class="bk-form-grid">
          <div class="bk-field">
            <span class="bk-flabel">定时备份</span>
            <div class="bk-inline dbb-inline-fields">
              <label class="toggle dbb-toggle">
                <input type="checkbox" v-model="form.enabled" />
                <span class="toggle-slider"></span>
              </label>
              <span class="dbb-enabled-text">{{ form.enabled ? '定时备份已启用' : '定时备份未启用' }}</span>
              <span class="bk-fhint dbb-inline-hint">「立即备份」不依赖此开关</span>
            </div>
          </div>
          <div class="bk-field">
            <span class="bk-flabel">备份间隔（分钟）</span>
            <div>
              <input
                v-model.number="form.interval_minutes"
                type="number"
                class="bk-input num dbb-interval-input"
                min="1"
                max="10080"
                placeholder="60"
              />
            </div>
            <span class="bk-fhint">建议 5–1440 分钟；上限 10080 分钟（7 天）</span>
          </div>
          <div class="bk-field">
            <span class="bk-flabel">来源标识</span>
            <div>
              <a-input
                v-model:value="form.source_name"
                class="dbb-source-input"
                :maxlength="64"
                placeholder="留空自动解析（保存后回显）"
              />
            </div>
            <span class="bk-fhint">
              多机共享同一备份目录时，各机必须配置唯一标识；首字符须为字母或数字，可用 . _ -，最长 64 字符
            </span>
          </div>
          <div class="bk-field">
            <span class="bk-flabel">附加数据段</span>
            <div class="bk-checks dbb-segments-fields">
              <label class="bk-check checkbox-label dbb-segment-check">
                <input type="checkbox" v-model="form.include_static" />
                <span>静态资源</span>
              </label>
              <label class="bk-check checkbox-label dbb-segment-check">
                <input type="checkbox" v-model="form.include_task_scripts" />
                <span>任务脚本</span>
              </label>
              <label class="bk-check checkbox-label dbb-segment-check">
                <input type="checkbox" v-model="form.include_task_logs" />
                <span>任务日志</span>
              </label>
            </div>
            <span class="bk-fhint">勾选后一并打包，恢复时将覆盖本机对应目录</span>
          </div>
        </div>
        <div class="bk-policy-note dbb-policy-note">
          保留策略<b>按位置生效</b>：每个位置保留最近 N 份备份包，整体可回溯时间跨度 ≈ 份数 × 备份间隔。
          停用位置不参与新推送，但其远端已存在的备份包不受影响。
        </div>
      </div>

      <!-- ═══ pane：备份历史（状态 chips + 触发下拉 + grid-table + 受控 chevron 展开 + 外置 ListPager） ═══ -->
      <div v-show="activeTab === 'history'" class="bk-pane dbb-pane-history">
        <div class="dbb-history">
          <div class="bk-chipbar l5-chiprow">
            <span class="chiprow-label">状态</span>
            <div class="f-chips status-chips">
              <button
                v-for="c in statusChips"
                :key="c.value"
                type="button"
                class="f-chip chip-status"
                :class="{ active: historyFilter.status === c.value, empty: c.count === 0 }"
                :aria-pressed="historyFilter.status === c.value ? 'true' : 'false'"
                @click="selectStatusFilter(c.value)"
              >
                {{ c.label }}<span v-if="c.count !== null" class="f-count">{{ c.count }}</span>
              </button>
            </div>
            <span class="dbb-hist-limit">仅筛选最近 {{ FILTER_FETCH_LIMIT }} 条</span>
            <span class="t-spacer"></span>
            <select v-model="historyFilter.trigger" class="bk-select dbb-hist-filter">
              <option value="all">全部触发</option>
              <option value="scheduled">定时</option>
              <option value="manual">手动</option>
            </select>
            <button class="btn btn-secondary btn-sm dbb-cleanup-btn" @click="openCleanupConfirm">清理历史</button>
          </div>
          <div v-if="historyLoading" class="dbb-hist-loading">加载中…</div>
          <div v-else-if="displayedHistory.length === 0" class="dbb-target-empty">
            {{ filterActive ? '没有匹配的备份记录，请调整筛选条件' : '暂无备份历史' }}
          </div>
          <template v-else>
            <a-table
              class="dbb-hist-table grid-table"
              size="middle"
              :data-source="displayedHistory"
              :columns="histColumns"
              row-key="id"
              :pagination="false"
              :scroll="{ x: 1007 }"
              :table-layout="'fixed'"
              :column-width="52"
              :row-expandable="histExpandable"
              :expanded-row-keys="expandedKeys"
              :custom-row="onRowClick"
              :expand-icon="renderExpandIcon"
              @expand="onHistoryExpand"
            >
              <template #bodyCell="{ column, record, index }">
                <template v-if="column.key === 'index'">
                  <span class="c-idx">{{ histIndexBase + index + 1 }}</span>
                </template>
                <template v-else-if="column.key === 'started_at'">
                  <span class="c-mono c-dim">{{ formatDateTime(record.started_at) }}</span>
                </template>
                <template v-else-if="column.key === 'trigger'">
                  <span class="c-dim dbb-trigger">{{ record.trigger === 'scheduled' ? '定时' : '手动' }}</span>
                </template>
                <template v-else-if="column.key === 'status'">
                  <span class="dbb-hist-status">
                    <span class="pill" :class="statusPillClass(record.status)">
                      <span class="dot"></span>{{ statusBadgeText(record.status) }}
                    </span>
                    <span v-if="histSubCount(record) > 0" class="c-mono c-dim dbb-hist-counts"
                      >{{ histOkCount(record) }}/{{ histSubCount(record) }} 目标</span
                    >
                  </span>
                </template>
                <template v-else-if="column.key === 'package_name'">
                  <span class="bk-pkg">
                    <span class="bk-pkgname dbb-pkgname">{{ record.package_name || '-' }}</span>
                    <button
                      v-if="canRestoreFromRecord(record)"
                      class="op-pub dbb-restore-pkg-btn"
                      @click.stop="openWizardForPackage(record)"
                    >
                      恢复此包
                    </button>
                    <span v-else-if="record.package_name" class="bk-blocked dbb-restore-blocked">
                      该备份包未成功推送到任何备份位置，无法在线恢复
                    </span>
                    <span v-else class="bk-blocked dbb-restore-blocked">本次备份构建失败，未生成备份包</span>
                  </span>
                </template>
                <template v-else-if="column.key === 'file_size'">
                  <span class="c-mono c-dim">
                    {{ record.file_size != null ? formatFileSize(record.file_size) : '-' }}
                  </span>
                </template>
                <template v-else-if="column.key === 'duration_ms'">
                  <span class="c-mono c-dim">{{ formatDurationMs(record.duration_ms) }}</span>
                </template>
              </template>
              <template #expandedRowRender="{ record }">
                <div class="hist-expand bk-exp">
                  <template v-if="record.error">
                    <div class="hist-expand-title bk-elabel">失败原因</div>
                    <pre class="hist-error-detail">{{ record.error }}</pre>
                  </template>
                  <template v-if="histSubCount(record) > 0">
                    <div class="hist-expand-title bk-elabel">分目标结果</div>
                    <ul class="target-results">
                      <li
                        v-for="sub in record.targets || []"
                        :key="sub.target_id ?? sub.target_name"
                        :class="sub.status === 'success' ? 'tr-ok' : 'tr-fail'"
                      >
                        <span class="tr-ico">{{ sub.status === 'success' ? '✓' : '✗' }}</span>
                        <span class="tr-name">{{ sub.target_name }}</span>
                        <span class="tr-meta">{{ histSubMeta(sub) }}</span>
                      </li>
                    </ul>
                  </template>
                </div>
              </template>
            </a-table>
            <ListPager
              :page="historyPagerPage"
              :page-size="historyPageSize"
              :total="historyPagerTotal"
              unit="条"
              @change="onHistoryPagerChange"
            />
          </template>
        </div>
      </div>
    </template>
  </div>

  <DbBackupRestoreWizard
    v-model:visible="wizardOpen"
    :preselect-package-name="preselectPkgName"
    :preselect-target-id="preselectTargetId"
    @restored="handleRestored"
  />

  <!-- ═══ 新增 / 编辑位置抽屉（480px 右侧；认证方式/密钥路径为既有表单字段） ═══ -->
  <Teleport to="body">
    <div v-if="drawerOpen" class="dbb-drawer-overlay">
      <div class="dbb-drawer-overlay-dim" @click="closeDrawer"></div>
      <aside class="dbb-drawer">
        <div class="dbb-drawer-header">
          <h2>{{ editingTarget ? '编辑备份位置' : '新增备份位置' }}</h2>
          <button class="dbb-drawer-close" @click="closeDrawer">&times;</button>
        </div>
        <div class="dbb-drawer-body">
          <div class="bk-field">
            <span class="bk-flabel">名称 <span class="required">*</span></span>
            <input
              v-model="drawerForm.name"
              type="text"
              class="bk-input dbb-tf-name"
              maxlength="64"
              placeholder="如 局内DR（允许中文）"
            />
            <span class="bk-fhint">显示在备份位置列表与历史记录的分目标结果中</span>
          </div>
          <div class="bk-form-grid drawer-grid">
            <div class="bk-field">
              <span class="bk-flabel">地址 <span class="required">*</span></span>
              <input v-model="drawerForm.host" type="text" class="bk-input dbb-tf-host" placeholder="如 192.168.1.20" />
            </div>
            <div class="bk-field">
              <span class="bk-flabel">端口</span>
              <input
                v-model.number="drawerForm.port"
                type="number"
                class="bk-input num dbb-tf-port"
                min="1"
                max="65535"
                placeholder="22"
              />
            </div>
          </div>
          <div class="bk-field">
            <span class="bk-flabel">用户名 <span class="required">*</span></span>
            <input v-model="drawerForm.username" type="text" class="bk-input dbb-tf-username" placeholder="root" />
          </div>
          <div class="bk-field">
            <span class="bk-flabel">认证方式</span>
            <select v-model="drawerForm.auth_type" class="bk-select dbb-tf-auth">
              <option value="password">密码认证</option>
              <option value="key">密钥认证</option>
            </select>
          </div>
          <div v-if="drawerForm.auth_type === 'password'" class="bk-field">
            <span class="bk-flabel">密码</span>
            <a-input-password
              v-model:value="drawerForm.password"
              class="dbb-tf-password"
              :placeholder="editingTarget?.has_password ? '已设置，留空表示不修改' : '请输入 SSH 密码'"
              autocomplete="new-password"
            />
          </div>
          <div v-else class="bk-field">
            <span class="bk-flabel">密钥路径</span>
            <input
              v-model="drawerForm.key_path"
              type="text"
              class="bk-input dbb-tf-keypath"
              placeholder="/root/.ssh/id_ed25519"
            />
          </div>
          <div class="bk-field">
            <span class="bk-flabel">远端目录 <span class="required">*</span></span>
            <input
              v-model="drawerForm.remote_dir"
              type="text"
              class="bk-input dbb-tf-dir"
              placeholder="/srv/panshi-dr"
            />
            <span class="bk-fhint">备份包推送到该目录并按保留份数滚动清理</span>
          </div>
          <div class="bk-field">
            <span class="bk-flabel">保留份数</span>
            <input
              v-model.number="drawerForm.retain_count"
              type="number"
              class="bk-input num dbb-tf-retain"
              min="1"
              placeholder="7"
            />
            <span class="bk-fhint">
              时间跨度 ≈ 份数 × 间隔（当前间隔 {{ form.interval_minutes || '?' }} 分钟）；仅清理本来源标识的备份包
            </span>
          </div>
          <div class="bk-inline">
            <label class="toggle">
              <input v-model="drawerForm.enabled" type="checkbox" />
              <span class="toggle-slider"></span>
            </label>
            <span class="dbb-enabled-text">启用该位置</span>
          </div>
          <div v-if="drawerError" class="dbb-drawer-error">{{ drawerError }}</div>
          <div class="bk-fhint dbb-drawer-test-hint">
            「测试连接」仅校验 SSH 连通与凭据正确性，不校验远端目录可写性与磁盘空间
          </div>
          <div v-if="drawerTestResult" class="dbb-drawer-testbar" :class="drawerTestResult.ok ? 'ok' : 'fail'">
            {{ drawerTestResult.ok ? '✓ ' : '✗ ' }}{{ drawerTestResult.message }}
          </div>
        </div>
        <div class="dbb-drawer-footer">
          <button class="btn btn-secondary" @click="closeDrawer">取消</button>
          <button class="btn btn-secondary" :disabled="drawerTesting" @click="testTargetDrawer">
            {{ drawerTesting ? '测试中…' : '测试连接' }}
          </button>
          <button class="btn btn-primary" :disabled="drawerSaving" @click="saveTarget">
            {{ drawerSaving ? '保存中…' : '保存' }}
          </button>
        </div>
      </aside>
    </div>
  </Teleport>

  <!-- ═══ 立即备份三选确认（脏状态守卫 H2，视图级内联弹窗） ═══ -->
  <Teleport to="body">
    <div v-if="runConfirmOpen" class="modal-overlay dbb-runconfirm-overlay">
      <div class="modal dbb-run-confirm">
        <div class="modal-header">
          <h2>有未保存的修改</h2>
          <button class="modal-close" @click="cancelRunConfirm">&times;</button>
        </div>
        <div class="modal-body">
          <p class="dbb-run-confirm-desc">当前全局配置有未保存修改，「立即备份」按服务端已保存配置执行。请选择：</p>
          <ul class="dbb-run-confirm-list">
            <li>保存并备份——先保存当前修改，再按新配置执行</li>
            <li>按已保存配置备份——忽略屏幕上的未保存修改</li>
          </ul>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="cancelRunConfirm">取消</button>
          <button class="btn btn-secondary" :disabled="saving" @click="runWithSavedConfig">按已保存配置备份</button>
          <button class="btn btn-primary" :disabled="saving" @click="saveThenRun">保存并备份</button>
        </div>
      </div>
    </div>
  </Teleport>

  <!-- ═══ 立即备份结果弹窗（每目标子结果） ═══ -->
  <Teleport to="body">
    <div v-if="runResult" class="modal-overlay dbb-runmodal-overlay">
      <div class="modal dbb-runmodal">
        <div class="modal-header">
          <h2>备份结果</h2>
          <button class="modal-close" @click="closeRunResult">&times;</button>
        </div>
        <div class="modal-body">
          <div class="dbb-runmodal-summary">
            <span class="pill" :class="statusPillClass(runResult.status)">
              <span class="dot"></span>{{ statusBadgeText(runResult.status) }}
            </span>
            <span v-if="runSubCount(runResult) > 0" class="c-mono c-dim dbb-hist-counts"
              >{{ runOkCount(runResult) }}/{{ runSubCount(runResult) }} 目标</span
            >
            <span v-if="runResult.duration_ms != null" class="cell-meta"
              >耗时 {{ formatDurationMs(runResult.duration_ms) }}</span
            >
            <span v-if="runResult.file_size != null" class="cell-meta">{{ formatFileSize(runResult.file_size) }}</span>
          </div>
          <div v-if="runResult.package_name" class="dbb-runmodal-pkg c-mono">{{ runResult.package_name }}</div>
          <div v-if="runSubCount(runResult) > 0" class="hist-expand">
            <div class="hist-expand-title">分目标结果</div>
            <ul class="target-results">
              <li
                v-for="sub in runResult.targets || []"
                :key="sub.target_id ?? sub.target_name"
                :class="sub.status === 'success' ? 'tr-ok' : 'tr-fail'"
              >
                <span class="tr-ico">{{ sub.status === 'success' ? '✓' : '✗' }}</span>
                <span class="tr-name">{{ sub.target_name }}</span>
                <span class="tr-meta">{{ runSubMeta(sub) }}</span>
                <pre v-if="sub.status === 'failed' && sub.error" class="dbb-tr-error">{{ sub.error }}</pre>
              </li>
            </ul>
          </div>
          <div v-else-if="runResult.error" class="dbb-runmodal-error">{{ runResult.error }}</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-primary" @click="closeRunResult">关闭</button>
        </div>
      </div>
    </div>
  </Teleport>

  <!-- ═══ 历史清理确认弹窗（视图级内联弹窗，#25 例外；物理删除不可恢复必须过确认） ═══ -->
  <Teleport to="body">
    <div v-if="cleanupOpen" class="modal-overlay dbb-cleanup-overlay">
      <div class="modal dbb-cleanup-modal">
        <div class="modal-header">
          <h2>清理备份历史</h2>
          <button class="modal-close" @click="closeCleanupConfirm">&times;</button>
        </div>
        <div class="modal-body">
          <p class="dbb-cleanup-desc">
            当前共 {{ cleanupTotal }} 条备份记录。删除不可恢复，仅影响操作历史，不影响远端备份包。
          </p>
          <div class="dbb-cleanup-options">
            <label class="dbb-cleanup-opt">
              <input v-model="cleanupMode" type="radio" value="keep_last" name="dbb-cleanup-mode" />
              <span>保留最近</span>
              <input
                v-model.number="cleanupKeepLast"
                type="number"
                class="bk-input num dbb-cleanup-keep"
                min="1"
                :disabled="cleanupMode !== 'keep_last'"
              />
              <span>条</span>
            </label>
            <label class="dbb-cleanup-opt">
              <input v-model="cleanupMode" type="radio" value="purge_all" name="dbb-cleanup-mode" />
              <span>清空全部（{{ cleanupTotal }} 条）</span>
            </label>
          </div>
          <div class="bk-fhint dbb-cleanup-estimate">本次将删除 {{ cleanupEstimate }} 条记录</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="closeCleanupConfirm">取消</button>
          <button class="btn btn-danger" :disabled="cleanupBusy" @click="performCleanup">
            {{ cleanupBusy ? '清理中…' : '确认清理' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onUnmounted, watch, h } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { message } from 'ant-design-vue'
import DbBackupRestoreWizard from '@/components/DbBackupRestoreWizard.vue'
import ListPager from '@/components/ListPager.vue'
import StrokeIcon from '@/components/StrokeIcon.vue'
import { showOverlayModal } from '@/composables/useOverlayModal'
import { PAGE_SIZE_TABLE } from '@/constants'
import { formatDateTime, formatFileSize, formatRelativeTime } from '@/utils/format'
import {
  getDbBackupConfig,
  updateDbBackupConfig,
  runDbBackupNow,
  getDbBackupHistory,
  cleanupDbBackupHistory,
  createDbBackupTarget,
  updateDbBackupTarget,
  deleteDbBackupTarget,
  testDbBackupTarget,
} from '@/api/dbBackup'
import type {
  DbBackupConfig,
  DbBackupHistoryItem,
  DbBackupHistoryPage,
  DbBackupHistoryTargetItem,
  DbBackupRunResult,
  DbBackupStatusInfo,
  DbBackupTarget,
  DbBackupTargetCreate,
} from '@/types/dbBackup'

const props = defineProps<{
  /** 深链入口：路由 query wizard=1 时挂载即打开恢复向导（「灾难恢复」入口直达） */
  initialWizard?: boolean
}>()

/** 页头统计徽标数据上提（backup-dr-page-restyle D7）：位置数 + 推送异常的启用位置数 */
const emit = defineEmits<{
  metrics: [payload: { targetCount: number; unhealthyCount: number }]
}>()

// ── 配置与状态 ──
const config = ref<DbBackupConfig | null>(null)
const configLoading = ref(false)
const loaded = ref(false)
const errorExpanded = ref(false)
// ── Tab 化（D1）：页内三内容页，默认「备份位置」；Tab 状态不进 URL；pane v-show 保活 ──
const activeTab = ref<'targets' | 'policy' | 'history'>('targets')

/** D2：常驻层 dirty 徽标点击跳回「策略与保留」Tab（pane 不销毁，表单态保留，无拦截弹窗） */
function goToPolicyTab(): void {
  activeTab.value = 'policy'
}

const wizardOpen = ref(false)

/** 全局表单（目标连接字段已迁移至位置表，此处仅全局策略） */
const form = reactive({
  enabled: false,
  interval_minutes: 60 as number | '',
  source_name: '',
  include_static: false,
  include_task_scripts: false,
  include_task_logs: false,
})

/** 已保存快照（H1：状态区展示与 dirty 判定的唯一基准；applyConfigToForm 同步刷新） */
const saved = reactive({
  enabled: false,
  interval_minutes: 60,
  source_name: '',
  include_static: false,
  include_task_scripts: false,
  include_task_logs: false,
})

/** H1/M12：dirty = 表单与已保存快照的归一化差异（来源标识 trim 后比较） */
const isDirty = computed(() => {
  return (
    form.enabled !== saved.enabled ||
    toInt(form.interval_minutes, -1) !== saved.interval_minutes ||
    form.source_name.trim() !== saved.source_name ||
    form.include_static !== saved.include_static ||
    form.include_task_scripts !== saved.include_task_scripts ||
    form.include_task_logs !== saved.include_task_logs
  )
})

const targets = computed<DbBackupTarget[]>(() => config.value?.targets ?? [])
const enabledTargetCount = computed(() => targets.value.filter((t) => t.enabled).length)

const applicable = computed(() => status.value?.applicable ?? true)
/** 状态区展示的是已保存的启用状态（表单开关是未保存的编辑值，两者分离） */
const enabled = computed(() => !!config.value?.enabled)
const statusReason = computed(() => status.value?.reason || '')
const inProgress = computed(() => status.value?.in_progress || false)
const lastSuccessAt = computed(() => config.value?.last_success_at || null)
const lastStatus = computed(() => config.value?.last_status || null)
const running = computed(() => runLoading.value || inProgress.value)
const runDisabled = computed(() => running.value || configLoading.value || enabledTargetCount.value === 0)
/** D3：0 启用位置时按钮禁用原因（title / aria-label / 旁注共用单一文案） */
const RUN_BLOCKED_REASON = '请先添加并启用备份位置'
const runBlockedReason = computed(() => (enabledTargetCount.value === 0 ? RUN_BLOCKED_REASON : ''))

/** status.reason 同时承载「不适用原因」与「启用但配置不完整」两种语义，均作为提示展示；
 *  D4：从未有成功备份时行动建议并入本行（统计格只留「从未备份」状态），共存以「；」连接 */
const statusHint = computed(() => {
  if (!status.value || !applicable.value) return ''
  const parts: string[] = []
  if (status.value.reason) parts.push(status.value.reason)
  if (!lastSuccessAt.value) parts.push('尚未成功备份过，建议在「策略与保留」中开启定时备份')
  return parts.join('；')
})

/** D8 前端半：调度因维护窗口（数据库迁移进行中）暂停的显式原因；非空时「定时调度」格染黄覆盖绿标 */
const suspendedReason = computed(() => status.value?.suspended_reason || '')

const nextRunText = computed(() => {
  // H1：状态区单一数据源——只读已保存配置与 status，不受未保存表单修改影响
  if (!enabled.value) return '—'
  const next = status.value?.next_run_at
  if (next) return formatDateTime(next)
  return '启用后 30 秒内首备'
})

const errorHead = computed(() => {
  const err = config.value?.last_error || ''
  return err.length > 120 ? err.slice(0, 120) + '…' : err
})

// ── 备份历史（a-table + 外置 ListPager；无筛选=后端分页，筛选=池化本地切片） ──
const history = ref<DbBackupHistoryPage>({ total: 0, page: 1, page_size: PAGE_SIZE_TABLE, items: [] })
const historyLoading = ref(false)
const historyPage = ref(1)
const historyPageSize = ref(PAGE_SIZE_TABLE)

/** 卡头「备份历史」Tab 的记录数角标 */
const historyTabCount = computed(() => history.value.total)

/**
 * 备份位置表列定义（backup-dr-page-restyle D4）：a-table + grid-table 解剖，
 * 设计列宽 45/64/190/176/230/172/92/224 = 1193（:scroll x 1193 + fixed layout + 全量渲染）。
 */
const targetColumns = [
  { title: '#', key: 'index', width: 45 },
  { title: '启用', key: 'enable', width: 64 },
  { title: '名称', key: 'name', width: 190 },
  { title: '地址 : 端口', key: 'addr', width: 176 },
  { title: '远端目录', key: 'dir', width: 230 },
  { title: '最近推送', key: 'health', width: 172 },
  { title: '保留份数', key: 'retain', width: 92 },
  { title: '操作', key: 'actions', width: 224 },
]

/** 停用位置整行淡化（设计 bk-row-disabled；经 a-table rowClassName 派发到行） */
function targetRowClass(record: DbBackupTarget): string {
  return record.enabled ? '' : 'bk-row-disabled'
}

/**
 * 历史表列定义（backup-dr-page-restyle D3）：chevron 展开列（:column-width 52）+
 * # 45 + 设计列宽 150/76/170/316/104/88 = 1007（:scroll x 1007 + fixed layout）。
 */
const histColumns = [
  { title: '#', key: 'index', width: 45 },
  { title: '开始时间', key: 'started_at', width: 150 },
  { title: '触发', key: 'trigger', width: 76 },
  { title: '状态', key: 'status', width: 170 },
  { title: '备份包', key: 'package_name', width: 316 },
  { title: '文件大小', key: 'file_size', width: 104 },
  { title: '耗时', key: 'duration_ms', width: 88 },
]

/** 展开行受控键（迁移历史表同款形态）：整行可点切换，chevron 为纯指示器 */
const expandedKeys = ref<Array<string | number>>([])

function onRowClick(record: DbBackupHistoryItem): { onClick: () => void } {
  return {
    onClick: () => {
      const isExpanded = expandedKeys.value.includes(record.id)
      expandedKeys.value = isExpanded
        ? expandedKeys.value.filter((k) => k !== record.id)
        : [...expandedKeys.value, record.id]
      if (!isExpanded) markFailedHistoryRead(record)
    },
  }
}

/** 展开触发器：chevron 纯指示形态（自身不绑 click，避免与行点击双重切换；样式见 :deep 段） */
function renderExpandIcon({ expanded }: { expanded: boolean }): ReturnType<typeof h> {
  return h('span', { class: ['v-chevron', { open: expanded }] }, [h(StrokeIcon, { name: 'chevronDown', size: 14 })])
}

/** 已读键：展开任一 failed 历史行时记下当时的 config.last_run_at */
const historyReadAt = ref<string | null | undefined>(undefined)

const historyDotVisible = computed(
  () => lastStatus.value === 'failed' && historyReadAt.value !== (config.value?.last_run_at ?? null),
)

/** M8/D8：failed 行展开 = 已读该失败证据（记下当前 last_run_at；下次失败时间变化红点重现） */
function markFailedHistoryRead(record: DbBackupHistoryItem): void {
  if (record?.status === 'failed' && config.value?.last_run_at) {
    historyReadAt.value = config.value.last_run_at
  }
}

/** a-table @expand：真实表格 chevron 点击时仅做红点已读（键切换由 customRow 行点击负责） */
function onHistoryExpand(expanded: boolean, record: DbBackupHistoryItem): void {
  if (expanded) markFailedHistoryRead(record)
}

// ── 操作进行中标记 ──
const saving = ref(false)
const runLoading = ref(false)
const runConfirmOpen = ref(false)
const status = ref<DbBackupStatusInfo | null>(null)

// ── 位置抽屉 ──
const drawerOpen = ref(false)
const editingTarget = ref<DbBackupTarget | null>(null)
const drawerError = ref('')
const drawerSaving = ref(false)
const drawerTesting = ref(false)
const drawerTestResult = ref<{ ok: boolean; message: string } | null>(null)

const drawerForm = reactive({
  name: '',
  host: '',
  port: 22 as number | '',
  username: '',
  auth_type: 'password' as 'password' | 'key',
  password: '',
  key_path: '',
  remote_dir: '',
  retain_count: 7 as number | '',
  enabled: true,
})

// ── 位置行级操作 ──
const togglingId = ref<number | null>(null)
const rowTestingId = ref<number | null>(null)
const rowTestResult = ref<{ name: string; ok: boolean; message: string } | null>(null)

// ── 立即备份结果弹窗 ──
const runResult = ref<DbBackupRunResult | null>(null)

/** 取后端 detail（422 校验/409 冲突），取不到时用 fallback */
function errDetail(err: unknown, fallback: string): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  return typeof detail === 'string' && detail.trim() ? detail : fallback
}

function toInt(v: number | string | null | undefined, fallback: number): number {
  if (v === null || v === undefined || v === '') return fallback
  const n = Number(v)
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : fallback
}

/** 状态语义胶囊（backup-dr-page-restyle D3：成功 pill-run / 部分成功 pill-warn / 失败 pill-stop） */
function statusPillClass(s: string): string {
  if (s === 'success') return 'pill-run'
  if (s === 'partial') return 'pill-warn'
  if (s === 'failed') return 'pill-stop'
  return 'pill-unknown'
}

function statusBadgeText(s: string): string {
  const labels: Record<string, string> = { success: '成功', partial: '部分成功', failed: '失败', running: '进行中' }
  return labels[s] || s
}

/** 耗时（毫秒）人类可读：<1s 显示 ms，<60s 显示秒，否则分秒 */
function formatDurationMs(ms: number | null | undefined): string {
  if (ms == null) return '-'
  if (ms < 1000) return `${ms} ms`
  const seconds = ms / 1000
  if (seconds < 60) return `${seconds.toFixed(1)} 秒`
  const m = Math.floor(seconds / 60)
  const s = Math.round(seconds % 60)
  return s > 0 ? `${m} 分 ${String(s).padStart(2, '0')} 秒` : `${m} 分`
}

/** 子结果 meta：成功显示耗时，失败显示原因 + 耗时 */
function histSubMeta(sub: DbBackupHistoryTargetItem): string {
  const parts: string[] = []
  if (sub.status === 'failed') parts.push(sub.error || '未知错误')
  if (sub.duration_ms != null) parts.push(formatDurationMs(sub.duration_ms))
  return parts.join(' · ')
}

/** D2：结果弹窗内失败项的错误另起 dbb-tr-error 独立块（pre-wrap 可读），meta 行仅保留耗时 */
function runSubMeta(sub: DbBackupHistoryTargetItem): string {
  return sub.duration_ms != null ? formatDurationMs(sub.duration_ms) : ''
}

function histSubCount(item: { targets?: DbBackupHistoryTargetItem[] | null }): number {
  return item.targets?.length ?? 0
}

/** M5：有子结果或带失败原因的行均可展开（构建阶段失败不再只靠 hover title） */
function histExpandable(item: DbBackupHistoryItem): boolean {
  return histSubCount(item) > 0 || !!item.error
}

function histOkCount(item: { targets?: DbBackupHistoryTargetItem[] | null }): number {
  return (item.targets || []).filter((s) => s.status === 'success').length
}

function runSubCount(r: DbBackupRunResult): number {
  return r.targets?.length ?? 0
}

function runOkCount(r: DbBackupRunResult): number {
  return (r.targets || []).filter((s) => s.status === 'success').length
}

function toggleError(): void {
  errorExpanded.value = !errorExpanded.value
}

async function loadConfig(opts: { silent?: boolean } = {}): Promise<boolean> {
  if (!opts.silent) configLoading.value = true
  try {
    const res = await getDbBackupConfig()
    config.value = res.data.config
    status.value = res.data.status
    applyConfigToForm(res.data.config)
    return true
  } catch (err: unknown) {
    // 静默模式（轮询）不弹 toast，由 pollHint 内联降级提示（M9）
    if (!opts.silent) message.error(errDetail(err, '读取备份配置失败'))
    return false
  } finally {
    if (!opts.silent) configLoading.value = false
    loaded.value = true
  }
}

function applyConfigToForm(cfg: DbBackupConfig): void {
  form.enabled = !!cfg.enabled
  form.interval_minutes = cfg.interval_minutes ?? 60
  form.source_name = cfg.source_name || ''
  form.include_static = !!cfg.include_static
  form.include_task_scripts = !!cfg.include_task_scripts
  form.include_task_logs = !!cfg.include_task_logs
  // H1：同步已保存快照（状态区与 dirty 基准）
  saved.enabled = !!cfg.enabled
  saved.interval_minutes = cfg.interval_minutes ?? 60
  saved.source_name = cfg.source_name || ''
  saved.include_static = !!cfg.include_static
  saved.include_task_scripts = !!cfg.include_task_scripts
  saved.include_task_logs = !!cfg.include_task_logs
}

async function loadHistory(): Promise<void> {
  historyLoading.value = true
  try {
    const res = await getDbBackupHistory(historyPage.value, historyPageSize.value)
    history.value = res.data
  } catch (err: unknown) {
    message.error(errDetail(err, '读取备份历史失败'))
  } finally {
    historyLoading.value = false
  }
}

// ── M5：历史筛选（后端无筛选参数；后端 page_size 上限 100，必要时翻页补齐至 200 上限） ──
const FILTER_FETCH_LIMIT = 200
const FILTER_PAGE_REQUEST = 100
const historyFilter = reactive<{ status: string; trigger: string }>({ status: 'all', trigger: 'all' })
const filteredPool = ref<DbBackupHistoryItem[] | null>(null)
const filteredPage = ref(1)

const filterActive = computed(() => historyFilter.status !== 'all' || historyFilter.trigger !== 'all')

watch(
  () => [historyFilter.status, historyFilter.trigger] as const,
  () => {
    historyPage.value = 1
    filteredPage.value = 1
    if (!filterActive.value) {
      filteredPool.value = null
      void loadHistory()
      return
    }
    // 窗口池已在挂载期建立（供 chips 计数）时直接复用为筛选数据源，不重复拉取
    if (filteredPool.value === null) void loadFilteredHistory()
  },
)

/** 拉取筛选窗口池（最近 200 条）：挂载期建池供状态 chips 计数，激活筛选时复用 */
async function loadFilteredHistory(): Promise<void> {
  historyLoading.value = true
  try {
    const first = await getDbBackupHistory(1, FILTER_PAGE_REQUEST)
    const items = [...first.data.items]
    const total = first.data.total
    // 后端 page_size ≤ 100：total 超过单页时翻页补齐，总上限 200（与筛选视图性能预算一致）
    const maxFetch = Math.min(total, FILTER_FETCH_LIMIT)
    let page = 2
    while (items.length < maxFetch) {
      const res = await getDbBackupHistory(page, FILTER_PAGE_REQUEST)
      if (!res.data.items.length) break
      items.push(...res.data.items)
      page += 1
    }
    filteredPool.value = items
  } catch (err: unknown) {
    message.error(errDetail(err, '读取备份历史失败'))
    filteredPool.value = []
  } finally {
    historyLoading.value = false
  }
}

/** 状态 chips（backup-dr-page-restyle D2/#85）：计数 = 筛选窗口（200）内真实分布，与列表展示同源；
 *  池未就绪时不渲染计数（不冒充库内全量，窗口语义由「仅筛选最近 200 条」披露兜底） */
interface StatusChip {
  value: string
  label: string
  count: number | null
}

const statusChips = computed<StatusChip[]>(() => {
  const pool = filteredPool.value
  const countOf = (v: string) => (pool ? pool.filter((it) => it.status === v).length : 0)
  return [
    { value: 'all', label: '全部', count: pool ? pool.length : null },
    { value: 'success', label: '成功', count: pool ? countOf('success') : null },
    { value: 'partial', label: '部分成功', count: pool ? countOf('partial') : null },
    { value: 'failed', label: '失败', count: pool ? countOf('failed') : null },
  ]
})

/** 状态 chip 点击：既有筛选语义不变（all = 清状态走服务端分页） */
function selectStatusFilter(value: string): void {
  historyFilter.status = value
}

const filteredMatches = computed<DbBackupHistoryItem[]>(() => {
  const items = filteredPool.value || []
  return items.filter((it) => {
    if (historyFilter.status !== 'all' && it.status !== historyFilter.status) return false
    if (historyFilter.trigger !== 'all' && it.trigger !== historyFilter.trigger) return false
    return true
  })
})

/**
 * 双模式数据源（:pagination="false" 后由本组件自行切页）：
 * 无筛选 = 当前页 items（后端分页）；筛选 = 池化匹配数组按受控页码本地切片。
 */
const displayedHistory = computed<DbBackupHistoryItem[]>(() => {
  if (!filterActive.value) return history.value.items
  const start = (filteredPage.value - 1) * historyPageSize.value
  return filteredMatches.value.slice(start, start + historyPageSize.value)
})

/** 外置 ListPager 的页码/总数：随模式取后端总数或池内匹配数 */
const historyPagerPage = computed(() => (filterActive.value ? filteredPage.value : historyPage.value))
const historyPagerTotal = computed(() => (filterActive.value ? filteredMatches.value.length : history.value.total))

/** # 序号列跨页连续公式基准（#59：后端分页表格 (page-1)*pageSize+index+1） */
const histIndexBase = computed(() => (historyPagerPage.value - 1) * historyPageSize.value)

/** 分页变化（ListPager）：筛选视图仅同步受控页码（数据已池化在本地）；否则写回页码/条数并重新请求后端 */
function onHistoryPagerChange(page: number, pageSize: number): void {
  historyPageSize.value = pageSize
  if (filterActive.value) {
    filteredPage.value = page
    return
  }
  historyPage.value = page
  void loadHistory()
}

// ── 位置行级操作 ──

/** H5：位置健康信号——从已加载 history 的位置子结果按名称快照聚合（items 最新在前，首个出现 = 最新） */
interface TargetHealth {
  pushOk: boolean
  pushAt: string | null
  pushError: string | null
}

const targetHealth = computed<Map<string, TargetHealth>>(() => {
  const map = new Map<string, TargetHealth>()
  for (const item of history.value.items) {
    for (const sub of item.targets || []) {
      if (!map.has(sub.target_name)) {
        map.set(sub.target_name, {
          pushOk: sub.status === 'success',
          pushAt: item.started_at,
          pushError: sub.error,
        })
      }
    }
  }
  return map
})

/** D7：启用位置中最近一次推送失败的个数（页头「K 个位置推送异常」与健康点同源） */
const unhealthyTargetCount = computed(
  () =>
    targets.value.filter((t) => {
      const hv = targetHealth.value.get(t.name)
      return t.enabled && !!hv && !hv.pushOk
    }).length,
)

// 页头徽标数据上提：targets / targetHealth 任一变化即上报（挂载期立即发一次初值）
watch(
  () => [targets.value, targetHealth.value] as const,
  () => {
    emit('metrics', { targetCount: targets.value.length, unhealthyCount: unhealthyTargetCount.value })
  },
  { immediate: true },
)

function healthDotClass(name: string): string {
  const hv = targetHealth.value.get(name)
  if (!hv) return 'none'
  return hv.pushOk ? 'ok' : 'fail'
}

function healthTooltip(name: string): string {
  const hv = targetHealth.value.get(name)
  if (!hv) return '最近推送：暂无记录（当前已加载历史内）'
  const outcome = hv.pushOk ? '成功' : `失败${hv.pushError ? `：${hv.pushError}` : ''}`
  return `最近推送：${hv.pushAt ? formatDateTime(hv.pushAt) : '—'} · ${outcome}`
}

/** D9：推送列相对时间（健康点旁）；无推送记录返回空串（模板以「—」占位） */
function healthRelative(name: string): string {
  const hv = targetHealth.value.get(name)
  return hv?.pushAt ? formatRelativeTime(hv.pushAt) : ''
}

function targetToPayload(t: DbBackupTarget): DbBackupTargetCreate {
  return {
    name: t.name,
    host: t.host,
    port: t.port,
    username: t.username,
    auth_type: t.auth_type,
    key_path: t.key_path,
    remote_dir: t.remote_dir,
    retain_count: t.retain_count,
    enabled: t.enabled,
  }
}

async function toggleTargetEnabled(t: DbBackupTarget, enabled: boolean): Promise<void> {
  togglingId.value = t.id
  try {
    await updateDbBackupTarget(t.id, { ...targetToPayload(t), enabled })
    await loadConfig()
  } catch (err: unknown) {
    message.error(errDetail(err, '切换启用状态失败'))
    await loadConfig()
  } finally {
    togglingId.value = null
  }
}

/** M10：停用位置 = 容灾能力降级，需确认；启用方向直通 */
function onTargetToggleChange(t: DbBackupTarget, e: Event): void {
  const checked = (e.target as HTMLInputElement).checked
  if (t.enabled && !checked) {
    showOverlayModal({
      title: '停用备份位置',
      content: `停用「${t.name}」后，该位置将不再接收新备份，容灾能力下降（远端已有的备份包不受影响）。确定停用？`,
      okText: '停用',
      okDanger: true,
      onOk: () => {
        void toggleTargetEnabled(t, false)
      },
    })
    return
  }
  void toggleTargetEnabled(t, true)
}

async function testTargetRow(t: DbBackupTarget): Promise<void> {
  rowTestingId.value = t.id
  rowTestResult.value = null
  try {
    const res = await testDbBackupTarget({
      host: t.host,
      port: t.port,
      username: t.username,
      auth_type: t.auth_type,
      key_path: t.key_path,
      remote_dir: t.remote_dir,
      // 行级测试不带明文密码（前端永不持有已存密码），按 target_id 回退已存凭据
      target_id: t.id,
    })
    rowTestResult.value = { name: t.name, ok: res.data.ok, message: res.data.message }
  } catch (err: unknown) {
    const msg = errDetail(err, '测试失败')
    rowTestResult.value = { name: t.name, ok: false, message: msg }
  } finally {
    rowTestingId.value = null
  }
}

function confirmDeleteTarget(t: DbBackupTarget): void {
  showOverlayModal({
    title: '删除备份位置',
    content: `确定删除「${t.name}」吗？该位置将不再接收备份；远端已推送的备份包将原样保留、不再自动滚动清理；如不再需要请登录备份机手工删除。`,
    okText: '删除',
    okDanger: true,
    onOk: async () => {
      try {
        await deleteDbBackupTarget(t.id)
        message.success('备份位置已删除')
        await loadConfig()
      } catch (err: unknown) {
        message.error(errDetail(err, '删除失败'))
      }
    },
  })
}

async function doRunNow(): Promise<void> {
  runLoading.value = true
  try {
    const res = await runDbBackupNow()
    // D2 前端半：success / partial / failed 三态一律 200 + 结构化结果，统一走结果弹窗
    runResult.value = res.data
    await loadConfig()
    await loadHistory()
    // 状态 chips 计数窗口池同步刷新（保持与列表展示同源）
    void loadFilteredHistory()
  } catch (err: unknown) {
    // 仅 409 冲突（已有任务进行中）/ 422 / 网络异常走 toast 兜底，不静默
    message.error(errDetail(err, '备份触发失败，请稍后重试'))
    await loadConfig()
  } finally {
    runLoading.value = false
  }
}

/** H2：立即备份守卫——0 启用位置/进行中/加载中不触发；存在未保存修改时先弹三选确认 */
function requestRunNow(): void {
  if (runDisabled.value) return
  if (isDirty.value) {
    runConfirmOpen.value = true
    return
  }
  void doRunNow()
}

function cancelRunConfirm(): void {
  if (saving.value) return
  runConfirmOpen.value = false
}

async function runWithSavedConfig(): Promise<void> {
  if (saving.value) return
  runConfirmOpen.value = false
  message.info('将按服务端已保存配置执行备份，屏幕上的未保存修改不会生效')
  await doRunNow()
}

async function saveThenRun(): Promise<void> {
  if (saving.value) return
  const ok = await performSave()
  runConfirmOpen.value = false
  if (ok) await doRunNow()
}

function closeRunResult(): void {
  runResult.value = null
}

// ── D12：历史清理（组件内联确认弹窗；物理删除不可恢复，MUST NOT 有绕过确认的路径） ──
const CLEANUP_KEEP_DEFAULT = 50
const cleanupOpen = ref(false)
const cleanupMode = ref<'keep_last' | 'purge_all'>('keep_last')
const cleanupKeepLast = ref<number>(CLEANUP_KEEP_DEFAULT)
const cleanupBusy = ref(false)

const cleanupTotal = computed(() => history.value.total)

/** 将删除条数实时计算：保留 N → max(0, total - N)；清空 → total */
const cleanupEstimate = computed(() => {
  if (cleanupMode.value === 'purge_all') return cleanupTotal.value
  return Math.max(0, cleanupTotal.value - toInt(cleanupKeepLast.value, 0))
})

function openCleanupConfirm(): void {
  cleanupMode.value = 'keep_last'
  cleanupKeepLast.value = CLEANUP_KEEP_DEFAULT
  cleanupBusy.value = false
  cleanupOpen.value = true
}

function closeCleanupConfirm(): void {
  if (cleanupBusy.value) return
  cleanupOpen.value = false
}

async function performCleanup(): Promise<void> {
  if (cleanupBusy.value) return
  const keep = toInt(cleanupKeepLast.value, 0)
  if (cleanupMode.value === 'keep_last' && keep < 1) {
    message.error('保留条数必须不小于 1')
    return
  }
  cleanupBusy.value = true
  try {
    const payload = cleanupMode.value === 'purge_all' ? { purge_all: true } : { keep_last: keep }
    const res = await cleanupDbBackupHistory(payload)
    message.success(`已清理 ${res.data.deleted} 条备份记录`)
    cleanupOpen.value = false
    // 列表与状态（含位置健康聚合）随清理刷新；窗口池同步刷新保持 chips 计数同源
    historyPage.value = 1
    filteredPage.value = 1
    if (filterActive.value) await loadFilteredHistory()
    else {
      await loadHistory()
      void loadFilteredHistory()
    }
    await loadConfig()
  } catch (err: unknown) {
    message.error(errDetail(err, '清理失败，请稍后重试'))
  } finally {
    cleanupBusy.value = false
  }
}

/** M8：从历史行发起恢复——记录预选包名并打开向导 */
const preselectPkgName = ref<string | null>(null)
/** 历史直达：该包首个成功位置 id（向导开门即自动列包；null = 通用入口 */
const preselectTargetId = ref<number | null>(null)

function openWizardForPackage(item: DbBackupHistoryItem): void {
  if (!item.package_name) return
  preselectPkgName.value = item.package_name
  preselectTargetId.value = item.targets?.find((t) => t.status === 'success')?.target_id ?? null
  wizardOpen.value = true
}

/** D6：至少一个位置推送成功才可在线恢复（构建成功但推送全败、无子结果记录同样不可用） */
function canRestoreFromRecord(item: DbBackupHistoryItem): boolean {
  if (!item.package_name) return false
  return (item.targets || []).some((s) => s.status === 'success')
}

function refreshAll(): void {
  void loadConfig()
  void loadHistory()
  // 状态 chips 计数窗口池随刷新重建
  void loadFilteredHistory()
}

async function performSave(): Promise<boolean> {
  const interval = toInt(form.interval_minutes, 0)
  if (interval < 1) {
    message.error('备份间隔必须为不小于 1 的分钟数')
    return false
  }
  if (interval > 10080) {
    message.error('备份间隔不能超过 10080 分钟（7 天）')
    return false
  }
  saving.value = true
  try {
    const payload = {
      enabled: form.enabled,
      interval_minutes: interval,
      // 留空 = null：后端自动解析来源标识并随响应回显
      source_name: form.source_name.trim() || null,
      include_static: form.include_static,
      include_task_scripts: form.include_task_scripts,
      include_task_logs: form.include_task_logs,
    }
    const res = await updateDbBackupConfig(payload)
    config.value = res.data.config
    status.value = res.data.status
    applyConfigToForm(res.data.config)
    message.success('全局配置已保存')
    if (res.data.config.enabled && !res.data.config.last_success_at) {
      message.info('已启用，30 秒内将自动执行首次备份')
    }
    return true
  } catch (err: unknown) {
    message.error(errDetail(err, '保存失败，请检查配置'))
    return false
  } finally {
    saving.value = false
  }
}

async function handleSave(): Promise<void> {
  // M7：清空来源标识 = 后端强制重解析并变更身份，旧标识包脱离保留清理，需风险确认
  if (needsSourceClearConfirm()) {
    const ok = await new Promise<boolean>((resolve) => {
      showOverlayModal({
        title: '清空来源标识',
        content: `保存后将重新自动解析来源标识（当前「${saved.source_name}」）。来源标识变更后，旧标识的历史备份包将脱离本机的保留清理（不再自动滚动删除），需要时请手工处理。确定继续保存？`,
        okText: '继续保存',
        okDanger: true,
        onOk: () => resolve(true),
        onCancel: () => resolve(false),
      })
    })
    if (!ok) return
  }
  await performSave()
}

/** M7 触发条件：已保存过来源标识且表单被清空 */
function needsSourceClearConfirm(): boolean {
  return !!saved.source_name && form.source_name.trim() === ''
}

/** M6：存在未保存修改时刷新需确认丢弃 */
function requestRefresh(): void {
  if (isDirty.value) {
    showOverlayModal({
      title: '刷新将丢弃未保存修改',
      content: '当前有未保存的全局配置修改，刷新后表单将恢复为已保存配置。确定刷新？',
      okText: '丢弃并刷新',
      okDanger: true,
      onOk: () => {
        refreshAll()
      },
    })
    return
  }
  refreshAll()
}

/** D5：存在未保存修改时经侧边栏/路由离开本页，弹与刷新同语义的确认（确认放行、取消留下） */
onBeforeRouteLeave((_to, _from, next) => {
  if (!isDirty.value) {
    next()
    return
  }
  showOverlayModal({
    title: '离开将丢弃未保存修改',
    content: '当前有未保存的全局配置修改，离开本页后修改将被丢弃。确定离开？',
    okText: '丢弃并离开',
    okDanger: true,
    onOk: () => next(true),
    onCancel: () => next(false),
  })
})

// ── 位置抽屉逻辑 ──

/** 位置名称校验：非空、≤64、不含文件系统保留字符与控制字符、首尾无空白（允许中文） */
function targetNameError(name: string): string | null {
  if (!name.trim()) return '名称不能为空'
  if (name.length > 64) return '名称最长 64 字符'
  if (name !== name.trim()) return '名称首尾不能有空白'
  // eslint-disable-next-line no-control-regex -- 控制字符区间为有意的校验目标（对齐后端名称校验）
  if (/[/\\:*?"<>|\u0000-\u001f]/.test(name)) return '名称不能包含 / \\ : * ? " < > | 与控制字符'
  return null
}

function resetDrawerForm(): void {
  drawerForm.name = ''
  drawerForm.host = ''
  drawerForm.port = 22
  drawerForm.username = 'root'
  drawerForm.auth_type = 'password'
  drawerForm.password = ''
  drawerForm.key_path = ''
  drawerForm.remote_dir = ''
  drawerForm.retain_count = 7
  drawerForm.enabled = true
}

function openCreateTarget(): void {
  editingTarget.value = null
  resetDrawerForm()
  drawerError.value = ''
  drawerTestResult.value = null
  drawerOpen.value = true
}

function openEditTarget(t: DbBackupTarget): void {
  editingTarget.value = t
  drawerForm.name = t.name
  drawerForm.host = t.host
  drawerForm.port = t.port ?? 22
  drawerForm.username = t.username
  drawerForm.auth_type = t.auth_type === 'key' ? 'key' : 'password'
  drawerForm.password = ''
  drawerForm.key_path = t.key_path || ''
  drawerForm.remote_dir = t.remote_dir
  drawerForm.retain_count = t.retain_count ?? 7
  drawerForm.enabled = t.enabled
  drawerError.value = ''
  drawerTestResult.value = null
  drawerOpen.value = true
}

function closeDrawer(): void {
  if (drawerSaving.value || drawerTesting.value) return
  drawerOpen.value = false
}

function drawerPayload(): DbBackupTargetCreate {
  return {
    name: drawerForm.name.trim(),
    host: drawerForm.host.trim(),
    port: toInt(drawerForm.port, 22),
    username: drawerForm.username.trim(),
    auth_type: drawerForm.auth_type,
    ...(drawerForm.auth_type === 'password' && drawerForm.password ? { password: drawerForm.password } : {}),
    key_path: drawerForm.auth_type === 'key' ? drawerForm.key_path.trim() || null : null,
    remote_dir: drawerForm.remote_dir.trim(),
    retain_count: toInt(drawerForm.retain_count, 0),
    enabled: drawerForm.enabled,
  }
}

async function saveTarget(): Promise<void> {
  const nameErr = targetNameError(drawerForm.name)
  if (nameErr) {
    drawerError.value = nameErr
    return
  }
  if (!drawerForm.host.trim()) {
    drawerError.value = '地址不能为空'
    return
  }
  if (!drawerForm.username.trim()) {
    drawerError.value = '用户名不能为空'
    return
  }
  if (!drawerForm.remote_dir.trim()) {
    drawerError.value = '远端目录不能为空'
    return
  }
  if (toInt(drawerForm.retain_count, 0) < 1) {
    drawerError.value = '保留份数必须不小于 1'
    return
  }
  drawerError.value = ''
  drawerSaving.value = true
  try {
    const payload = drawerPayload()
    if (editingTarget.value) {
      await updateDbBackupTarget(editingTarget.value.id, payload)
      message.success('备份位置已更新')
    } else {
      await createDbBackupTarget(payload)
      message.success('备份位置已新增')
    }
    drawerOpen.value = false
    await loadConfig()
  } catch (err: unknown) {
    drawerError.value = errDetail(err, '保存失败，请检查配置')
  } finally {
    drawerSaving.value = false
  }
}

async function testTargetDrawer(): Promise<void> {
  if (!drawerForm.host.trim()) {
    drawerError.value = '请先填写地址再测试'
    return
  }
  drawerError.value = ''
  drawerTesting.value = true
  drawerTestResult.value = null
  try {
    const p = drawerPayload()
    const res = await testDbBackupTarget({
      host: p.host,
      port: p.port,
      username: p.username,
      auth_type: p.auth_type,
      ...(p.password ? { password: p.password } : {}),
      ...(p.key_path ? { key_path: p.key_path } : {}),
      remote_dir: p.remote_dir || null,
      // 编辑既有位置：密码留空 = 后端回退已存凭据；新输入密码 = 测新密码（保存前验证）
      ...(editingTarget.value ? { target_id: editingTarget.value.id } : {}),
    })
    drawerTestResult.value = { ok: res.data.ok, message: res.data.message }
  } catch (err: unknown) {
    drawerTestResult.value = { ok: false, message: errDetail(err, '测试失败') }
  } finally {
    drawerTesting.value = false
  }
}

/** 恢复成功后：本页数据已整体变化，刷新可见状态 */
function handleRestored(): void {
  void loadConfig()
  void loadHistory()
}

function openWizard(): void {
  preselectPkgName.value = null
  preselectTargetId.value = null
  wizardOpen.value = true
}

// ── 轮询策略（M9）：执行期 5s 静默降级轮询；空闲期 60s 兜底轻刷 status（两者互斥） ──
let pollTimer: ReturnType<typeof setInterval> | null = null
let idleTimer: ReturnType<typeof setInterval> | null = null
const pollFailCount = ref(0)
const pollFailedNow = ref(false)
const pollDegraded = ref(false)

const pollHint = computed(() => {
  if (pollDegraded.value) return '自动刷新已暂停（连续失败），请点击「刷新」手动更新'
  if (pollFailedNow.value) return '状态刷新失败，正在重试…'
  return ''
})

async function pollTick(): Promise<void> {
  const ok = await loadConfig({ silent: true })
  if (!ok) {
    pollFailCount.value += 1
    pollFailedNow.value = true
    if (pollFailCount.value >= 3) {
      stopPolling()
      pollDegraded.value = true
    }
    return
  }
  pollFailCount.value = 0
  pollFailedNow.value = false
  if (!inProgress.value) {
    await loadHistory()
  }
}

function startPolling(): void {
  if (pollTimer) return
  pollTimer = setInterval(() => {
    void pollTick()
  }, 5000)
}

function stopPolling(): void {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

/** 兜底轮询：仅页面可见且无执行中任务时轻刷 status，让定时备份完成自动反映 */
async function idleTick(): Promise<void> {
  if (document.visibilityState !== 'visible') return
  if (inProgress.value || running.value) return
  await loadConfig({ silent: true })
}

function startIdlePolling(): void {
  if (idleTimer) return
  idleTimer = setInterval(() => {
    void idleTick()
  }, 60000)
}

function stopIdlePolling(): void {
  if (idleTimer) {
    clearInterval(idleTimer)
    idleTimer = null
  }
}

watch(inProgress, (busy) => {
  if (busy) {
    startPolling()
  } else {
    stopPolling()
  }
})

onMounted(() => {
  refreshAll()
  startIdlePolling()
  if (props.initialWizard) wizardOpen.value = true
})

// 深链参数在挂载后才出现（同页 query 变化）时也打开向导
watch(
  () => props.initialWizard,
  (v) => {
    if (v) wizardOpen.value = true
  },
)

onUnmounted(() => {
  stopPolling()
  stopIdlePolling()
})

// 测试钩子：aTableStub 不透传 a-table 的 @expand 事件，用例经 wrapper.vm 直接调用行展开处理函数
defineExpose({ onHistoryExpand })
</script>

<style scoped>
/* ══ 工作台卡头：bk-tabs 条带（D1，备份与容灾页私有解剖） ══ */
.bk-tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 0 8px;
  border-bottom: 1px solid var(--border);
}
.bk-tab {
  position: relative;
  display: inline-flex;
  align-items: center;
  height: 42px;
  padding: 0 14px;
  border: none;
  background: transparent;
  color: var(--muted);
  font-size: 13px;
  cursor: pointer;
  transition:
    color 0.12s,
    background 0.12s;
}
.bk-tab:hover {
  color: var(--fg);
  background: var(--bg);
}
.bk-tab.active {
  color: var(--accent);
  font-weight: 600;
}
.bk-tab.active::after {
  content: '';
  position: absolute;
  left: 10px;
  right: 10px;
  bottom: -1px;
  height: 2px;
  background: var(--accent);
  border-radius: 2px 2px 0 0;
}
.bk-tab .bk-tabn {
  font-size: 10.5px;
  color: oklch(50% 0.018 240 / 60%);
  margin-left: 5px;
  font-family: var(--font-mono);
  line-height: 1;
}
/* D8：最近状态为 failed 时「备份历史」Tab 红点角标 */
.bk-tab .bk-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--danger);
  margin-left: 5px;
}

/* ══ 常驻层：全局动作区 bk-tabbar + 四格统计（sticky） ══ */
.dbb-persistent {
  position: sticky;
  top: 56px;
  z-index: 20;
  background: var(--surface);
}
.bk-tabbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}
.bk-tabbar .t-spacer {
  flex: 1 1 12px;
}
.bk-zone-hint {
  font-size: 12px;
  color: var(--muted);
}
.bk-danger-outline {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 30px;
  padding: 0 10px;
  border: 1px solid oklch(55% 0.18 28 / 35%);
  background: transparent;
  color: var(--danger);
  border-radius: var(--radius-md);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.12s;
  white-space: nowrap;
}
.bk-danger-outline:hover {
  background: oklch(55% 0.18 28 / 8%);
}
.bk-danger-outline:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
/* H1 dirty 徽标（bk-dirty 解剖 + 既有断言类名） */
.bk-dirty {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  border: 1px solid oklch(65% 0.15 85 / 32%);
  background: oklch(65% 0.15 85 / 10%);
  color: var(--warning);
  font-size: 11.5px;
  cursor: pointer;
}
.bk-persist-body {
  padding: 12px 16px;
}

/* ══ 四格统计格条（bk-stats，database-management .db-stats 同族） ══ */
.bk-stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--bg);
  overflow: hidden;
  margin-bottom: 12px;
}
.bk-stat {
  padding: 9px 14px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  border-right: 1px solid var(--border);
}
.bk-stat:last-child {
  border-right: none;
}
.bk-stat .bk-slabel {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--muted);
  letter-spacing: 0.05em;
}
.bk-stat .bk-svalue {
  font-size: 12.5px;
  color: var(--fg);
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 20px;
}
.dbb-muted {
  color: var(--muted);
}
/* D8：暂停原因徽标文案较长，统计格内允许换行保持可读（覆盖徽标默认单行形态） */
.dbb-stat-schedule .badge {
  white-space: normal;
  line-height: 1.6;
}
.dbb-spin {
  width: 10px;
  height: 10px;
  border: 2px solid var(--border);
  border-top-color: var(--warning);
  border-radius: 50%;
  animation: dbb-rotate 0.8s linear infinite;
  display: inline-block;
}
@keyframes dbb-rotate {
  to {
    transform: rotate(360deg);
  }
}

/* ══ 提示行 / 运行 hint / 错误横幅（样张态 token 化） ══ */
.bk-hints {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.dbb-status-hint {
  font-size: 12px;
  color: var(--warning);
}
.dbb-poll-hint {
  font-size: 12px;
  color: var(--muted);
}
/* D3：0 启用位置时「立即备份」旁注（title/aria-label 同文案） */
.dbb-run-blocked-hint {
  font-size: 12px;
  color: var(--warning);
}
.bk-run-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  padding: 9px 14px;
  border: 1px solid oklch(56% 0.16 210 / 25%);
  background: var(--accent-bg);
  border-radius: var(--radius-md);
  font-size: 12.5px;
  color: var(--accent);
}
.bk-errbar {
  margin-top: 10px;
  border: 1px solid oklch(65% 0.15 85 / 32%);
  background: oklch(65% 0.15 85 / 8%);
  border-radius: var(--radius-md);
  overflow: hidden;
}
.bk-errhead {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 14px;
  font-size: 12.5px;
  color: var(--warning);
  cursor: pointer;
}
.bk-errhead:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
  border-radius: 4px;
}
.bk-errflag {
  font-weight: 700;
  flex-shrink: 0;
}
.bk-errline {
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.bk-errtoggle {
  color: var(--muted);
  font-size: 11.5px;
  flex-shrink: 0;
}
.bk-errbar pre {
  margin: 0;
  padding: 10px 14px;
  border-top: 1px solid oklch(65% 0.15 85 / 25%);
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--warning);
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 160px;
  overflow: auto;
}

/* ══ pane 公共内距 ══ */
.bk-pane {
  padding: 14px 16px 16px;
}

/* ══ pane 段标题（bk-sec-title：标题 + spacer + 动作） ══ */
.bk-sec-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}
.bk-sec-title h4 {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--fg);
}
.bk-sec-title .t-spacer {
  flex: 1 1 12px;
}

/* ══ 备份位置 pane ══ */
.bk-health {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}
.bk-health .bk-hdot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.bk-hdot.ok {
  background: oklch(55% 0.15 145);
}
.bk-hdot.bad,
.bk-hdot.fail {
  background: oklch(55% 0.18 28);
}
.bk-hdot.idle,
.bk-hdot.none {
  background: oklch(50% 0.018 240 / 30%);
}
.bk-health .bk-hwhen {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--muted);
}
/* 停用位置整行淡化（a-table rowClassName 派发 bk-row-disabled） */
.dbb-target-table :deep(tr.bk-row-disabled td) {
  color: oklch(50% 0.018 240 / 55%);
}
.dbb-target-testbar {
  margin-top: 6px;
  font-size: 12px;
  border-radius: var(--radius-sm);
  padding: 4px 10px;
}
.dbb-target-testbar.ok {
  color: var(--success);
  background: oklch(55% 0.15 145 / 8%);
  border: 1px solid oklch(55% 0.15 145 / 25%);
}
.dbb-target-testbar.fail {
  color: var(--danger);
  background: oklch(55% 0.18 28 / 8%);
  border: 1px solid oklch(55% 0.18 28 / 25%);
}
.bk-table-hint {
  margin-top: 10px;
  font-size: 12px;
  color: var(--muted);
}
/* ══ 表格密度对齐设计 .l5-table 解剖（th 9px 12px / td 10px 12px / 11px 表头） ══ */
.dbb-target-table :deep(.ant-table-thead > tr > th),
.dbb-hist-table :deep(.ant-table-thead > tr > th) {
  padding: 9px 12px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.05em;
  color: var(--muted);
  background: var(--bg);
  border-bottom: 1px solid var(--border);
}
.dbb-target-table :deep(.ant-table-tbody > tr > td),
.dbb-hist-table :deep(.ant-table-tbody > tr > td) {
  padding: 10px 12px;
  font-size: 13px;
  color: var(--fg);
}
.dbb-target-empty {
  padding: 18px 0;
  font-size: 13px;
  color: var(--muted);
}
.dbb-tgt-dir {
  display: block;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.dbb-tgt-health {
  white-space: nowrap;
}
.dbb-row-toggle {
  vertical-align: middle;
}

/* ══ 策略与保留 pane（bk-form-grid 两列栅格） ══ */
.bk-form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px 24px;
}
.bk-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}
.bk-field .bk-flabel {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
  letter-spacing: 0.04em;
}
.bk-inline {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.bk-input {
  height: 32px;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  font-size: 12.5px;
  color: var(--fg);
  outline: none;
  transition:
    border-color 0.15s,
    box-shadow 0.15s;
}
.bk-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-bg);
}
.bk-input.num {
  width: 120px;
  font-family: var(--font-mono);
}
.bk-fhint {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.6;
}
.bk-checks {
  display: flex;
  align-items: center;
  gap: 16px;
}
.bk-check {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--fg);
  cursor: pointer;
}
.bk-check input {
  width: 14px;
  height: 14px;
  accent-color: var(--accent);
}
.bk-policy-note {
  margin-top: 14px;
  padding: 9px 12px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--muted);
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
}
.bk-policy-note b {
  color: var(--fg);
}
/* 策略 pane 局部：来源标识输入宽度（a-input） */
.dbb-source-input {
  max-width: 240px;
}
.checkbox-label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--fg);
  cursor: pointer;
}
.checkbox-label input[type='checkbox'] {
  accent-color: var(--accent);
  margin: 0;
}
.dbb-enabled-text {
  font-size: 12.5px;
  font-weight: 500;
}

/* ══ 备份历史 pane（bk-chipbar + grid-table + ListPager） ══ */
.bk-chipbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 0 10px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 12px;
  background: transparent;
  white-space: nowrap;
  flex-wrap: wrap;
}
.bk-chipbar .t-spacer {
  flex: 1 1 12px;
}
/* 触发筛选下拉：设计宽 120 */
.dbb-hist-filter {
  width: 120px;
}
/* D10：筛选上限常驻披露（窗口语义） */
.dbb-hist-limit {
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
}
.bk-select {
  height: 32px;
  padding: 0 28px 0 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background:
    linear-gradient(45deg, transparent 50%, var(--muted) 50%),
    linear-gradient(135deg, var(--muted) 50%, transparent 50%), var(--surface);
  background-position:
    calc(100% - 15px) 13px,
    calc(100% - 10px) 13px;
  background-size:
    5px 5px,
    5px 5px;
  background-repeat: no-repeat;
  font-family: inherit;
  font-size: 12.5px;
  color: var(--fg);
  outline: none;
  appearance: none;
}
.dbb-history {
  min-height: 0;
}
.dbb-hist-loading {
  padding: 14px 0;
  font-size: 13px;
  color: var(--muted);
}
.dbb-trigger {
  font-size: 12px;
}
.dbb-hist-status {
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.dbb-hist-counts {
  white-space: nowrap;
}
.bk-pkg {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  max-width: 100%;
}
.bk-pkg .bk-pkgname {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--fg);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.bk-blocked {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
}
/* 历史展开 chevron 纯指示器（迁移历史表同款）：muted、行悬停转 accent、展开态旋转 180° */
.dbb-hist-table :deep(.v-chevron) {
  display: inline-flex;
  color: var(--muted);
  transition:
    transform 0.15s,
    color 0.12s;
}
.dbb-hist-table :deep(.ant-table-tbody > tr:hover .v-chevron) {
  color: var(--accent);
}
.dbb-hist-table :deep(.v-chevron.open) {
  transform: rotate(180deg);
}
/* a-table 展开行：内容区浅底 */
.dbb-hist-table :deep(.ant-table-expanded-row) {
  background: var(--bg);
}
.hist-expand {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 6px 2px;
  font-size: 12.5px;
}
.hist-expand-title {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
  letter-spacing: 0.04em;
  margin-bottom: 2px;
}
.hist-error-detail {
  margin: 0;
  padding: 8px 12px;
  background: oklch(55% 0.18 28 / 6%);
  border: 1px solid oklch(55% 0.18 28 / 20%);
  border-radius: var(--radius-md);
  font-size: 11.5px;
  font-family: var(--font-mono);
  color: var(--danger);
  white-space: pre-wrap;
  word-break: break-all;
}
.target-results {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.target-results li {
  display: flex;
  align-items: baseline;
  gap: 10px;
  font-size: 12.5px;
}
.tr-ico {
  font-family: var(--font-mono);
  font-weight: 700;
  width: 14px;
  flex-shrink: 0;
  text-align: center;
}
.tr-ok .tr-ico {
  color: var(--success);
}
.tr-fail .tr-ico {
  color: var(--danger);
}
.tr-name {
  font-weight: 500;
  min-width: 72px;
}
.tr-fail .tr-name {
  color: var(--muted);
  font-weight: 400;
}
.tr-meta {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--muted);
}
.tr-fail .tr-meta {
  color: var(--danger);
}

/* ══ 位置抽屉（480px 右滑，自管 inline drawer 既有形态） ══ */
.dbb-drawer-overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
}
.dbb-drawer-overlay-dim {
  position: absolute;
  inset: 0;
  background: oklch(0% 0 0 / 40%);
}
.dbb-drawer {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 480px;
  max-width: 100vw;
  background: var(--surface);
  border-left: 1px solid var(--border);
  box-shadow: var(--shadow-lg, 0 8px 24px oklch(0% 0 0 / 10%));
  display: flex;
  flex-direction: column;
  animation: dbb-drawer-in 0.3s cubic-bezier(0.2, 0.8, 0.3, 1);
}
@keyframes dbb-drawer-in {
  from {
    transform: translateX(60px);
    opacity: 0.4;
  }
  to {
    transform: none;
    opacity: 1;
  }
}
.dbb-drawer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  border-bottom: 1px solid var(--border);
}
.dbb-drawer-header h2 {
  font-size: 14px;
  font-weight: 600;
  color: var(--fg);
}
.dbb-drawer-close {
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  background: transparent;
  font-size: 20px;
  cursor: pointer;
  color: var(--muted);
  border-radius: var(--radius-sm, 4px);
  line-height: 1;
}
.dbb-drawer-close:hover {
  background: var(--bg);
  color: var(--fg);
}
.dbb-drawer-body {
  padding: 16px 20px 18px;
  overflow-y: auto;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.dbb-drawer-body .bk-input {
  width: 100%;
}
.dbb-drawer-body .bk-input.num {
  width: 120px;
}
.dbb-drawer-body .bk-form-grid.drawer-grid {
  grid-template-columns: 1fr 120px;
}
.dbb-drawer-body .bk-select {
  width: 100%;
}
.dbb-drawer-footer {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 8px;
  padding: 12px 20px;
  border-top: 1px solid var(--border);
  background: var(--surface);
}
.dbb-drawer-error {
  padding: 8px 12px;
  border: 1px solid oklch(55% 0.18 28 / 35%);
  border-radius: var(--radius-md, 6px);
  background: oklch(55% 0.18 28 / 6%);
  color: var(--danger);
  font-size: 12px;
}
.dbb-drawer-testbar {
  padding: 8px 12px;
  border-radius: var(--radius-md, 6px);
  font-size: 12px;
  font-family: var(--font-mono);
}
.dbb-drawer-testbar.ok {
  border: 1px solid oklch(55% 0.15 145 / 35%);
  background: oklch(55% 0.15 145 / 6%);
  color: var(--success);
}
.dbb-drawer-testbar.fail {
  border: 1px solid oklch(55% 0.18 28 / 35%);
  background: oklch(55% 0.18 28 / 6%);
  color: var(--danger);
}

/* ══ 立即备份三选确认 / 结果弹窗 ══ */
.dbb-run-confirm {
  max-width: 480px;
}
.dbb-run-confirm-desc {
  margin: 0 0 8px;
  font-size: 13px;
  color: var(--fg);
}
.dbb-run-confirm-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.dbb-runmodal {
  max-width: 640px;
}
/* D2：失败项错误独立块（pre-wrap 可读）；li 允许换行让错误块独占一行 */
.dbb-runmodal .target-results li {
  flex-wrap: wrap;
}
.dbb-tr-error {
  flex: 1 1 100%;
  margin: 2px 0 0;
  padding: 8px 12px;
  border: 1px solid oklch(55% 0.18 28 / 25%);
  border-radius: 6px;
  background: oklch(55% 0.18 28 / 5%);
  font-size: 12px;
  color: var(--danger);
  white-space: pre-wrap;
  word-break: break-word;
}
.dbb-runmodal-summary {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.dbb-runmodal-pkg {
  font-size: 12px;
  color: var(--muted);
  word-break: break-all;
  margin-bottom: 12px;
}
.dbb-runmodal-error {
  font-size: 13px;
  color: var(--danger);
  word-break: break-all;
}

/* ══ D12 历史清理确认弹窗（双模式形态） ══ */
.dbb-cleanup-modal {
  max-width: 440px;
}
.dbb-cleanup-desc {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--fg);
  line-height: 1.7;
}
.dbb-cleanup-options {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.dbb-cleanup-opt {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--fg);
  cursor: pointer;
}
.dbb-cleanup-opt input[type='radio'] {
  accent-color: var(--accent);
}
.dbb-cleanup-keep {
  width: 90px;
  padding: 4px 8px;
  height: 28px;
}
.dbb-cleanup-estimate {
  margin-top: 12px;
}

/* 窄屏时统计条退化为两列 */
@media (max-width: 900px) {
  .bk-stats {
    grid-template-columns: repeat(2, 1fr);
  }
  .bk-stat:nth-child(2) {
    border-right: none;
  }
  .bk-stat:nth-child(-n + 2) {
    border-bottom: 1px solid var(--border);
  }
}
</style>
