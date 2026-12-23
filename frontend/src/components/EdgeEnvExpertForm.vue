<template>
  <div class="ee-expert">
    <template v-if="parsed && structure">
      <div class="expert-tools">
        <div class="expert-search">
          <input
            v-model="searchQuery"
            type="text"
            placeholder="搜索配置项（路径 / 标签 / 说明），如 http2、resolver、worker"
            aria-label="搜索配置项"
          />
          <span class="ico">⌕</span>
        </div>
        <span class="expert-count">专家模式 · 全部已知字段</span>
        <button type="button" class="btn btn-secondary btn-sm" data-test="expert-expand-all" @click="expandAll">
          展开全部
        </button>
        <button type="button" class="btn btn-secondary btn-sm" data-test="expert-collapse-all" @click="collapseAll">
          收起全部
        </button>
      </div>

      <div class="expert-module-card" data-test="expert-module-toggles">
        <div class="expert-module-head">
          <span class="expert-module-title">模块开关</span>
          <span class="expert-module-desc">通过键名加 NO 前缀禁用模块（块内容与注释保留）</span>
        </div>
        <div class="expert-module-grid">
          <div
            v-for="m in EDGE_ENV_MODULES"
            :key="m.id"
            class="expert-module-row"
            :class="{ disabled: !moduleStates[m.id]?.parentAvailable }"
            :data-module-row="m.id"
          >
            <div class="expert-module-info">
              <span class="expert-module-label">{{ m.label }}</span>
              <code>{{ modulePathLabel(m) }}</code>
            </div>
            <span
              class="ee-pill"
              :class="
                moduleStates[m.id]?.state === 'enabled' ? 'ok' : moduleStates[m.id]?.parentAvailable ? 'muted' : 'warn'
              "
            >
              {{ moduleStateLabel(m) }}
            </span>
            <label class="ee-toggle" :class="{ on: moduleStates[m.id]?.state === 'enabled' }">
              <input
                type="checkbox"
                class="ee-switch expert-module-switch"
                :data-module="m.id"
                :checked="moduleStates[m.id]?.state === 'enabled'"
                :disabled="!moduleStates[m.id]?.parentAvailable"
                :aria-label="m.label"
                @change="onModuleToggle(m, $event)"
              />
            </label>
          </div>
        </div>
      </div>

      <div v-if="!visibleGroups.length" class="ee-field-hint ee-expert-empty">
        没有匹配「{{ searchQuery }}」的配置项
      </div>

      <section
        v-for="group in EDGE_ENV_GROUPS"
        v-show="groupVisible(group)"
        :key="group.id"
        class="expert-group"
        :data-group="group.id"
        :class="{ collapsed: isCollapsed(group), 'expert-group-flash': highlightedGroup === group.id }"
      >
        <button type="button" class="expert-group-head" @click="toggleGroup(group)">
          <span class="expert-group-headrow">
            <span class="expert-group-chev">{{ isCollapsed(group) ? '▸' : '▾' }}</span>
            <span class="expert-group-title"
              >{{ group.title }} <code>{{ group.code }}</code></span
            >
            <span class="expert-group-count">{{ group.fields.length }} 项</span>
          </span>
          <span class="expert-group-desc" :title="group.description">{{ group.description }}</span>
        </button>
        <div class="expert-group-body">
          <div v-if="group.id === 'edge-top'" class="expert-risk-banner" data-test="expert-risk-banner">
            <span class="ico">⚠</span>
            <span>
              <b>高风险：</b>修改 <code>edge.admin_key</code> 或 <code>admin_encrypt_salt</code> /
              <code>admin_decrypt_salt</code> 会影响平台与 Edge 管理面的鉴权及 SM4
              通信；确认修改前请先核对集群配置与节点实际值，发布后平台可能失去对该节点的管理连接。
            </span>
          </div>

          <div v-if="fieldsForGroup(group).length" class="expert-fields-card">
            <template v-for="field in fieldsForGroup(group)" :key="fieldKey(field)">
              <div
                class="expert-field"
                :class="{ wide: field.type === 'custom' || field.type === 'string-list', sensitive: field.sensitive }"
                :data-path="fieldKey(field)"
              >
                <div class="expert-field-label" :title="field.description || field.label">
                  <span class="expert-field-label-text">{{ field.label }}</span>
                  <span v-if="field.sensitive" class="ee-pill danger expert-risk-badge">高风险</span>
                </div>

                <div class="expert-field-control">
                  <template v-if="!fieldBlocked(field)">
                    <!-- 标量 / 下拉 / 开关 / 密码 -->
                    <template v-if="field.type === 'select'">
                      <select
                        class="expert-select"
                        :value="fieldValue(field)"
                        :data-field-path="fieldKey(field)"
                        :aria-label="field.label"
                        @change="onFieldChange(field, $event)"
                      >
                        <option value="">默认：{{ field.default || '未配置' }}</option>
                        <option v-for="opt in field.options || []" :key="opt" :value="opt">{{ opt }}</option>
                      </select>
                    </template>
                    <template v-else-if="field.type === 'boolean'">
                      <label class="ee-toggle" :class="{ on: fieldBool(field) }">
                        <span>{{ fieldBool(field) ? '开启' : '关闭' }}</span>
                        <input
                          type="checkbox"
                          class="ee-switch"
                          :checked="fieldBool(field)"
                          :data-field-path="fieldKey(field)"
                          :aria-label="field.label"
                          @change="onFieldChange(field, $event)"
                        />
                      </label>
                    </template>
                    <template v-else-if="field.type === 'password'">
                      <div class="expert-secret">
                        <input
                          class="ee-input"
                          :type="revealedSecrets[fieldKey(field)] ? 'text' : 'password'"
                          :value="passwordFieldValue(field)"
                          :placeholder="`默认：${field.default || '未配置'}`"
                          :data-field-path="fieldKey(field)"
                          :aria-label="field.label"
                          @change="onFieldChange(field, $event)"
                        />
                        <button
                          type="button"
                          class="ee-reveal-btn"
                          :aria-label="revealedSecrets[fieldKey(field)] ? '隐藏值' : '显示值'"
                          @click="toggleReveal(fieldKey(field))"
                        >
                          {{ revealedSecrets[fieldKey(field)] ? '隐藏' : '显示' }}
                        </button>
                      </div>
                    </template>
                    <template v-else-if="field.type === 'string-list'">
                      <div class="expert-list">
                        <div v-for="(val, i) in stringListValues(field)" :key="i" class="ee-listen-row">
                          <span class="ee-row-no">{{ i + 1 }}</span>
                          <input
                            class="ee-input expert-list-input"
                            :value="val"
                            :data-field-key="fieldKey(field)"
                            :data-index="i"
                            :aria-label="field.label"
                            @change="onStringListItemChange"
                          />
                          <span class="ee-row-spacer"></span>
                          <button
                            type="button"
                            class="ee-icon-btn danger"
                            title="移除"
                            aria-label="移除项"
                            @click="onStringListRemove(field, i)"
                          >
                            <StrokeIcon name="trash" :size="12" />
                          </button>
                        </div>
                        <div v-if="!stringListValues(field).length" class="ee-field-hint expert-list-empty">未配置</div>
                        <button type="button" class="ee-add-btn" @click="onStringListAdd(field)">＋ 添加项</button>
                      </div>
                    </template>
                    <template v-else-if="field.type === 'custom'">
                      <!-- HTTP 对外监听 -->
                      <template v-if="field.customKey === 'httpEdgeListen'">
                        <div class="ee-listen-list">
                          <div v-for="(item, i) in structure.httpEdge" :key="'e-http-' + i" class="ee-listen-row">
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input ee-addr-input"
                              data-target="httpEdge"
                              :data-index="i"
                              :value="item.addr"
                              placeholder="0.0.0.0:16610"
                              aria-label="HTTP 对外监听地址"
                              @change="onListenAddrChange"
                            />
                            <span class="ee-proto-badge" :class="{ https: item.ssl }">{{
                              item.ssl ? 'HTTPS' : 'HTTP'
                            }}</span>
                            <span class="ee-row-spacer"></span>
                            <label class="ee-toggle" :class="{ on: item.ssl }">
                              <span>SSL</span>
                              <input
                                type="checkbox"
                                class="ee-switch ee-flag-input"
                                data-target="httpEdge"
                                data-flag="ssl"
                                :data-index="i"
                                :checked="item.ssl"
                                aria-label="SSL"
                                @change="onListenFlagChange"
                              />
                            </label>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-remove-listen"
                              data-target="httpEdge"
                              :data-index="i"
                              :disabled="structure.httpEdge.length <= 1"
                              title="移除"
                              aria-label="移除监听"
                              @click="onRemoveListen('httpEdge', i)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                        </div>
                        <button
                          type="button"
                          class="ee-add-btn"
                          data-add-listen="httpEdge"
                          @click="onAddListen('httpEdge')"
                        >
                          ＋ 添加对外监听
                        </button>
                      </template>

                      <!-- HTTP 管理面监听 -->
                      <template v-else-if="field.customKey === 'httpAdminListen'">
                        <div class="ee-listen-list">
                          <div v-for="(item, i) in structure.httpAdmin" :key="'e-admin-' + i" class="ee-listen-row">
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input ee-addr-input"
                              data-target="httpAdmin"
                              :data-index="i"
                              :value="item.addr"
                              placeholder="0.0.0.0:16620"
                              aria-label="管理面监听地址"
                              @change="onListenAddrChange"
                            />
                            <span class="ee-proto-badge">HTTP</span>
                            <span class="ee-row-spacer"></span>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-remove-listen"
                              data-target="httpAdmin"
                              :data-index="i"
                              :disabled="structure.httpAdmin.length <= 1"
                              title="移除"
                              aria-label="移除监听"
                              @click="onRemoveListen('httpAdmin', i)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                        </div>
                        <button
                          type="button"
                          class="ee-add-btn"
                          data-add-listen="httpAdmin"
                          @click="onAddListen('httpAdmin')"
                        >
                          ＋ 添加管理面监听
                        </button>
                      </template>

                      <!-- 四层监听 -->
                      <template v-else-if="field.customKey === 'streamEdgeListen'">
                        <div class="ee-listen-list">
                          <div v-for="(item, i) in structure.streamEdge" :key="'e-stream-' + i" class="ee-listen-row">
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input ee-addr-input"
                              data-target="streamEdge"
                              :data-index="i"
                              :value="item.addr"
                              placeholder="0.0.0.0:53"
                              aria-label="四层监听地址"
                              @change="onListenAddrChange"
                            />
                            <span class="ee-proto-badge" :class="{ udp: item.udp }">{{
                              item.udp ? 'UDP' : 'TCP'
                            }}</span>
                            <span class="ee-row-spacer"></span>
                            <label class="ee-toggle" :class="{ on: item.udp }">
                              <span>UDP</span>
                              <input
                                type="checkbox"
                                class="ee-switch ee-flag-input"
                                data-target="streamEdge"
                                data-flag="udp"
                                :data-index="i"
                                :checked="item.udp"
                                aria-label="UDP"
                                @change="onListenFlagChange"
                              />
                            </label>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-remove-listen"
                              data-target="streamEdge"
                              :data-index="i"
                              :disabled="structure.streamEdge.length <= 1"
                              title="移除"
                              aria-label="移除监听"
                              @click="onRemoveListen('streamEdge', i)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                        </div>
                        <button
                          type="button"
                          class="ee-add-btn"
                          data-add-listen="streamEdge"
                          @click="onAddListen('streamEdge')"
                        >
                          ＋ 添加四层监听
                        </button>
                      </template>

                      <!-- 四层管理面监听（deploy.stream.admin.listen：监控 unix socket） -->
                      <template v-else-if="field.customKey === 'streamAdminListen'">
                        <div class="ee-listen-list">
                          <div v-for="(item, i) in structure.streamAdmin" :key="'s-admin-' + i" class="ee-listen-row">
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input ee-addr-input"
                              data-target="streamAdmin"
                              :data-index="i"
                              :value="item.addr"
                              placeholder="unix:logs/edge_stream_monitor.sock"
                              aria-label="四层管理面监听地址"
                              @change="onListenAddrChange"
                            />
                            <span class="ee-proto-badge">UNIX</span>
                            <span class="ee-row-spacer"></span>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-remove-listen"
                              data-target="streamAdmin"
                              :data-index="i"
                              title="移除"
                              aria-label="移除监听"
                              @click="onRemoveListen('streamAdmin', i)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                          <div v-if="!structure.streamAdmin.length" class="ee-field-hint ee-listen-empty">未配置</div>
                        </div>
                        <button
                          type="button"
                          class="ee-add-btn"
                          data-add-listen="streamAdmin"
                          @click="onAddListen('streamAdmin')"
                        >
                          ＋ 添加管理面监听
                        </button>
                      </template>

                      <!-- 插件开关（专家：布尔/数字优先级/对象提示，支持增删改名） -->
                      <template v-else-if="field.customKey === 'exPlugins' || field.customKey === 'exStreamPlugins'">
                        <div class="ee-listen-list">
                          <div
                            v-for="(p, i) in pluginItemsFor(field)"
                            :key="pluginGroupKey(field) + '-' + p.name"
                            class="ee-listen-row expert-plugin-row"
                            :class="{ 'expert-plugin-row-advanced': p.rawKind !== 'boolean' && p.rawKind !== 'number' }"
                          >
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input expert-plugin-name-input"
                              :value="p.name"
                              :data-plugin-group="pluginGroupKey(field)"
                              :data-plugin-old-name="p.name"
                              :aria-label="`${pluginGroupLabel(field)}插件名`"
                              @change="onExpertPluginRename(field, p.name, $event)"
                            />
                            <template v-if="p.rawKind === 'boolean'">
                              <span class="ee-plugin-desc">{{ p.enabled ? '启用' : '停用' }}</span>
                              <span class="ee-row-spacer"></span>
                              <input
                                type="checkbox"
                                class="ee-switch ee-plugin-switch"
                                :data-plugin-group="pluginGroupKey(field)"
                                :data-plugin-name="p.name"
                                :checked="p.enabled"
                                :aria-label="p.name"
                                @change="onExpertPluginBoolChange(field, p.name, $event)"
                              />
                            </template>
                            <template v-else-if="p.rawKind === 'number'">
                              <span class="ee-mini-label">优先级</span>
                              <input
                                class="ee-input ee-brief-input expert-plugin-priority"
                                :value="p.priority"
                                :data-plugin-group="pluginGroupKey(field)"
                                :data-plugin-name="p.name"
                                :aria-label="`${p.name} 优先级`"
                                @change="onExpertPluginNumberChange(field, p.name, $event)"
                              />
                              <span class="ee-row-spacer"></span>
                            </template>
                            <template v-else>
                              <div class="expert-plugin-advanced-meta">
                                <span class="ee-pill warn ee-plugin-advanced" :title="String(p.rawDisplay || '')"
                                  >高级写法：{{ p.rawDisplay }}</span
                                >
                                <span class="ee-plugin-desc">对象形态请在 YAML 原文编辑</span>
                              </div>
                            </template>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-remove-plugin expert-plugin-remove"
                              :data-plugin-group="pluginGroupKey(field)"
                              :data-plugin-name="p.name"
                              title="移除"
                              :aria-label="`移除插件 ${p.name}`"
                              @click="onExpertPluginRemove(field, p.name)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                          <div
                            v-if="!pluginItemsFor(field).length && pendingPluginGroup !== pluginGroupKey(field)"
                            class="ee-field-hint ee-listen-empty"
                          >
                            未配置
                          </div>
                          <div
                            v-if="pendingPluginGroup === pluginGroupKey(field)"
                            class="ee-listen-row expert-plugin-row expert-plugin-pending-row"
                          >
                            <span class="ee-row-no">{{ pluginItemsFor(field).length + 1 }}</span>
                            <input
                              :ref="setPendingPluginInputRef"
                              v-model="pendingPluginName"
                              class="ee-input expert-plugin-name-input ee-plugin-pending-input"
                              :data-plugin-group="pluginGroupKey(field)"
                              placeholder="插件名，如 log_process"
                              aria-label="新插件名"
                              @keydown.enter.prevent="onExpertConfirmPendingPlugin"
                              @keydown.esc.prevent="onExpertCancelPendingPlugin"
                              @blur="onExpertPendingPluginBlur"
                            />
                            <span class="ee-plugin-desc">启用</span>
                            <span class="ee-row-spacer"></span>
                            <button
                              type="button"
                              class="ee-icon-btn expert-plugin-confirm"
                              title="确认"
                              aria-label="确认添加插件"
                              @mousedown.prevent
                              @click="onExpertConfirmPendingPlugin"
                            >
                              <StrokeIcon name="check" :size="12" />
                            </button>
                            <button
                              type="button"
                              class="ee-icon-btn danger expert-plugin-cancel"
                              title="取消"
                              aria-label="取消添加插件"
                              @mousedown.prevent
                              @click="onExpertCancelPendingPlugin"
                            >
                              ×
                            </button>
                            <div v-if="pendingPluginError" class="expert-plugin-pending-error">
                              {{ pendingPluginError }}
                            </div>
                          </div>
                        </div>
                        <button
                          type="button"
                          class="ee-add-btn ee-add-plugin"
                          :data-plugin-group="pluginGroupKey(field)"
                          @click="onExpertBeginAddPlugin(field)"
                        >
                          ＋ 添加{{ pluginGroupLabel(field) }}插件
                        </button>
                      </template>

                      <!-- 日志轮转按日志覆盖 -->
                      <template v-else-if="field.customKey === 'logRotateLogs'">
                        <template v-if="structure.logRotate">
                          <div class="ee-listen-list">
                            <div
                              v-for="(lg, i) in structure.logRotate.logs"
                              :key="'e-logrotate-' + lg.path"
                              class="ee-listen-row"
                            >
                              <span class="ee-row-no">{{ i + 1 }}</span>
                              <input
                                class="ee-input ee-log-path-input"
                                :value="lg.path"
                                :data-path="lg.path"
                                aria-label="日志路径"
                                @change="onRenameLogRotateLog"
                              />
                              <span class="ee-mini-label">interval</span>
                              <input
                                class="ee-input ee-brief-input ee-log-interval-input"
                                :data-path="lg.path"
                                data-logrotate-log-field="interval"
                                :value="lg.interval"
                                placeholder="1d"
                                aria-label="日志轮转周期"
                                @change="onLogRotateLogFieldChange"
                              />
                              <span class="ee-mini-label">rotate</span>
                              <input
                                class="ee-input ee-brief-input ee-log-rotate-input"
                                :data-path="lg.path"
                                data-logrotate-log-field="rotate"
                                :value="lg.rotate"
                                placeholder="30"
                                aria-label="日志保留份数"
                                @change="onLogRotateLogFieldChange"
                              />
                              <label class="ee-toggle" :class="{ on: lg.enable }">
                                <span>启用</span>
                                <input
                                  type="checkbox"
                                  class="ee-switch ee-log-enable"
                                  :data-path="lg.path"
                                  data-logrotate-log-field="enable"
                                  :checked="lg.enable"
                                  aria-label="启用日志覆盖"
                                  @change="onLogRotateLogFieldChange"
                                />
                              </label>
                              <label class="ee-toggle" :class="{ on: lg.compress }">
                                <span>压缩</span>
                                <input
                                  type="checkbox"
                                  class="ee-switch ee-log-compress"
                                  :data-path="lg.path"
                                  data-logrotate-log-field="compress"
                                  :checked="lg.compress"
                                  aria-label="日志压缩"
                                  @change="onLogRotateLogFieldChange"
                                />
                              </label>
                              <label class="ee-toggle" :class="{ on: lg.compressDelay }">
                                <span>延迟压缩</span>
                                <input
                                  type="checkbox"
                                  class="ee-switch ee-log-compress-delay"
                                  :data-path="lg.path"
                                  data-logrotate-log-field="compressDelay"
                                  :checked="lg.compressDelay"
                                  aria-label="日志延迟压缩"
                                  @change="onLogRotateLogFieldChange"
                                />
                              </label>
                              <span class="ee-row-spacer"></span>
                              <button
                                type="button"
                                class="ee-icon-btn danger ee-remove-logrotate-log"
                                :data-path="lg.path"
                                title="移除"
                                aria-label="移除日志覆盖"
                                @click="onRemoveLogRotateLog(lg.path)"
                              >
                                <StrokeIcon name="trash" :size="12" />
                              </button>
                            </div>
                            <div v-if="!structure.logRotate.logs.length" class="ee-field-hint ee-listen-empty">
                              未配置按日志覆盖
                            </div>
                          </div>
                          <button type="button" class="ee-add-btn ee-add-logrotate-log" @click="onAddLogRotateLog">
                            ＋ 添加单日志覆盖
                          </button>
                        </template>
                        <div v-else class="ee-inline-empty">
                          <span class="ee-field-hint">未配置日志轮转；修改上方任一 log_rotate 字段或点击启用</span>
                          <button type="button" class="ee-add-btn ee-enable-logrotate" @click="onEnableLogRotate">
                            ＋ 启用日志轮转配置
                          </button>
                        </div>
                      </template>

                      <!-- proxy_cache.zones -->
                      <template v-else-if="field.customKey === 'proxyCacheZones'">
                        <div class="ee-listen-list">
                          <div
                            v-for="(z, i) in proxyCacheZones"
                            :key="'e-zone-' + i"
                            class="ee-listen-row expert-zone-row"
                          >
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input expert-zone-name"
                              :value="objStr(z, 'name')"
                              placeholder="name"
                              :data-index="i"
                              data-zone-field="name"
                              aria-label="缓存区域名称"
                              @change="onZoneFieldChange"
                            />
                            <input
                              class="ee-input expert-zone-size"
                              :value="objStr(z, 'memory_size')"
                              placeholder="memory_size"
                              :data-index="i"
                              data-zone-field="memory_size"
                              aria-label="内存大小"
                              @change="onZoneFieldChange"
                            />
                            <input
                              class="ee-input expert-zone-disk"
                              :value="objStr(z, 'disk_path')"
                              placeholder="disk_path"
                              :data-index="i"
                              data-zone-field="disk_path"
                              aria-label="磁盘路径"
                              @change="onZoneFieldChange"
                            />
                            <input
                              class="ee-input expert-zone-size"
                              :value="objStr(z, 'disk_size')"
                              placeholder="disk_size"
                              :data-index="i"
                              data-zone-field="disk_size"
                              aria-label="磁盘容量"
                              @change="onZoneFieldChange"
                            />
                            <input
                              class="ee-input expert-zone-size"
                              :value="objStr(z, 'disk_levels')"
                              placeholder="disk_levels"
                              :data-index="i"
                              data-zone-field="disk_levels"
                              aria-label="目录层级"
                              @change="onZoneFieldChange"
                            />
                            <button
                              type="button"
                              class="ee-icon-btn danger"
                              title="移除"
                              aria-label="移除缓存区域"
                              @click="onRemoveZone(i)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                          <div v-if="!proxyCacheZones.length" class="ee-field-hint ee-listen-empty">未配置缓存区域</div>
                        </div>
                        <button type="button" class="ee-add-btn ee-add-zone" @click="onAddZone">＋ 添加缓存区域</button>
                      </template>

                      <!-- trusted.addrs -->
                      <template v-else-if="field.customKey === 'trustedAddrs'">
                        <div v-if="structure.trustedAddrs.length" class="ee-listen-list">
                          <div
                            v-for="(addr, i) in structure.trustedAddrs"
                            :key="'e-trusted-' + i"
                            class="ee-listen-row"
                          >
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input ee-trusted-input"
                              :data-index="i"
                              :value="addr"
                              placeholder="0.0.0.0/0"
                              aria-label="受信地址"
                              @change="onTrustedAddrChange"
                            />
                            <span class="ee-proto-badge">CIDR</span>
                            <span class="ee-row-spacer"></span>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-remove-trusted"
                              :data-index="i"
                              title="移除"
                              aria-label="移除受信地址"
                              @click="onRemoveTrustedAddr(i)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                        </div>
                        <div v-else class="ee-field-hint ee-listen-empty">未配置受信地址</div>
                        <button type="button" class="ee-add-btn ee-add-trusted" @click="onAddTrustedAddr">
                          ＋ 添加受信地址
                        </button>
                      </template>

                      <!-- edge.admin_key -->
                      <template v-else-if="field.customKey === 'adminKey'">
                        <div v-if="adminKeyRows.length" class="ee-listen-list">
                          <div
                            v-for="(row, i) in adminKeyRows"
                            :key="'e-akey-' + i"
                            class="ee-listen-row expert-akey-row"
                          >
                            <span class="ee-row-no">{{ i + 1 }}</span>
                            <input
                              class="ee-input expert-akey-role"
                              :value="row.role"
                              placeholder="role"
                              :data-index="i"
                              data-akey-field="role"
                              aria-label="API-Key 角色"
                              @change="onAdminKeyFieldChange"
                            />
                            <input
                              class="ee-input expert-akey-name"
                              :value="row.name"
                              placeholder="name"
                              :data-index="i"
                              data-akey-field="name"
                              aria-label="API-Key 名称"
                              @change="onAdminKeyFieldChange"
                            />
                            <input
                              class="ee-input expert-akey-key"
                              :type="revealedSecrets['adminKey:' + i] ? 'text' : 'password'"
                              :value="row.key"
                              placeholder="key"
                              :data-index="i"
                              data-akey-field="key"
                              aria-label="API-Key"
                              @change="onAdminKeyFieldChange"
                            />
                            <button
                              type="button"
                              class="ee-reveal-btn expert-akey-reveal"
                              :aria-label="revealedSecrets['adminKey:' + i] ? '隐藏值' : '显示值'"
                              @click="toggleReveal('adminKey:' + i)"
                            >
                              {{ revealedSecrets['adminKey:' + i] ? '隐藏' : '显示' }}
                            </button>
                            <button
                              type="button"
                              class="ee-icon-btn danger ee-admin-key-remove"
                              :data-index="i"
                              title="移除"
                              aria-label="移除 API-Key"
                              @click="onRemoveAdminKeyRow(i)"
                            >
                              <StrokeIcon name="trash" :size="12" />
                            </button>
                          </div>
                        </div>
                        <div v-else class="ee-field-hint ee-listen-empty">未配置 admin_key</div>
                        <button type="button" class="ee-add-btn ee-admin-key-add" @click="onAddAdminKeyRow">
                          ＋ 添加 API-Key
                        </button>
                      </template>
                    </template>
                    <template v-else>
                      <input
                        class="ee-input"
                        :type="field.type === 'number' ? 'number' : 'text'"
                        :value="fieldValue(field)"
                        :placeholder="`默认：${field.default || '未配置'}`"
                        :data-field-path="fieldKey(field)"
                        :aria-label="field.label"
                        @change="onFieldChange(field, $event)"
                      />
                    </template>

                    <div v-if="fieldError(field)" class="ee-field-error" :data-field-error="fieldKey(field)">
                      {{ fieldError(field) }}
                    </div>
                  </template>
                  <div v-else class="ee-field-blocked">{{ fieldBlocked(field) }}</div>
                </div>
                <div class="expert-field-path" :title="fieldKey(field)">{{ fieldKey(field) }}</div>
              </div>
            </template>
          </div>
        </div>
      </section>

      <div v-if="unknownPaths.length" class="expert-unknown-card" data-test="expert-unknown-card">
        <div class="expert-unknown-head">
          <span>⚑</span>
          <span>未识别配置（{{ unknownPaths.length }} 项）</span>
          <span class="ee-pill muted">{{ unknownPaths.length }} 项</span>
        </div>
        <p>以下配置未收录到字段目录，保留在原文中不被结构化编辑覆盖；请在 YAML 原文中查看或修改：</p>
        <div class="expert-unknown-paths">
          <code v-for="p in unknownPaths" :key="p">{{ p }}</code>
        </div>
        <button type="button" class="ee-link" @click="emit('go-yaml')">前往 YAML 原文 →</button>
      </div>
    </template>
    <div v-else class="ee-struct-fallback">
      <div class="ee-struct-fallback-title">无法结构化解析当前配置</div>
      <div class="ee-struct-fallback-desc">
        YAML 语法错误或缺少 deploy.http.edge / deploy.http.admin 的 listen 必需结构，请前往 YAML 原文编辑。
      </div>
      <button type="button" class="btn btn-secondary btn-sm ee-goto-yaml" @click="emit('go-yaml')">
        前往 YAML 原文
      </button>
    </div>

    <!-- 敏感项修改确认 -->
    <div class="modal-overlay" :style="{ display: riskVisible ? 'flex' : 'none' }">
      <div ref="riskEl" tabindex="-1" role="dialog" aria-modal="true" class="modal">
        <div class="modal-header">
          <span class="modal-title">确认修改高风险安全配置？</span>
          <button type="button" class="modal-close" aria-label="关闭" @click="cancelRisk">×</button>
        </div>
        <div class="modal-body">
          正在修改 <code>{{ riskLabel }}</code
          >。管理面 API-Key 与加解密密钥用于平台与 Edge
          管理面通信；修改后发布会导致平台与该节点管理面鉴权/加密失联，需同步平台集群配置与节点。<br />
          确认继续把该修改写入编辑内容吗？
        </div>
        <div class="modal-footer">
          <button type="button" class="btn btn-secondary ee-risk-cancel" @click="cancelRisk">取消</button>
          <button type="button" class="btn btn-primary ee-risk-confirm" @click="confirmRisk">确认修改</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import { parse } from 'yaml'
import StrokeIcon from '@/components/StrokeIcon.vue'
import { useModalA11y } from '@/composables/useModalA11y'
import { message } from 'ant-design-vue'
import {
  ALL_EDGE_ENV_FIELDS,
  EDGE_ENV_GROUPS,
  EDGE_ENV_MODULES,
  fieldPathString,
  validateEdgeEnvField,
  type EdgeEnvFieldDef,
  type EdgeEnvGroupDef,
  type EdgeEnvModuleDef,
} from '@/config/edgeEnvSchema'
import {
  addListenEntry,
  addLogRotateLog,
  addObjectListItem,
  addPluginEntry,
  addStringListItem,
  addTrustedAddr,
  collectUnknownEdgeEnvPaths,
  getEdgeEnvModuleState,
  ensureLogRotate,
  parseEdgeEnvStructure,
  removeListenEntry,
  removeLogRotateLog,
  removeObjectListItem,
  removePluginEntry,
  removeStringListItem,
  removeTrustedAddr,
  renameLogRotateLog,
  renamePluginEntry,
  setEdgeEnvModuleEnabled,
  setEdgeEnvValue,
  setListenAddr,
  setListenFlag,
  setLogRotateLogField,
  setObjectListItemField,
  setStringListItem,
  setTrustedAddr,
  validatePluginName as validatePluginNameBase,
  type EdgeEnvPluginSwitch,
  type EdgeEnvStructure,
  type ListenTarget,
} from '@/utils/edgeEnvStructure'

const props = defineProps<{
  modelValue: string
  structure: EdgeEnvStructure | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
  'go-yaml': []
}>()

const content = computed(() => props.modelValue)
const structure = computed(() => props.structure ?? parseEdgeEnvStructure(props.modelValue, { tolerantModules: true }))

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}

const parsed = computed<Record<string, unknown> | null>(() => {
  if (!content.value.trim()) return null
  try {
    const root = parse(content.value)
    return isRecord(root) ? root : null
  } catch {
    return null
  }
})

function pathExists(root: unknown, path: string[]): boolean {
  let cur: unknown = root
  for (const key of path) {
    if (!isRecord(cur) || !(key in cur)) return false
    cur = cur[key]
  }
  return true
}

interface ModuleStateView {
  state: 'enabled' | 'disabled' | 'absent'
  parentAvailable: boolean
}

const moduleStates = computed<Record<string, ModuleStateView>>(() => {
  const out: Record<string, ModuleStateView> = {}
  for (const m of EDGE_ENV_MODULES) {
    const parentAvailable = pathExists(parsed.value, m.parentPath)
    out[m.id] = {
      state: parentAvailable ? getEdgeEnvModuleState(content.value, m.parentPath, m.key) : 'absent',
      parentAvailable,
    }
  }
  return out
})

function modulePathLabel(m: EdgeEnvModuleDef): string {
  const st = moduleStates.value[m.id]
  const key = st?.state === 'disabled' ? `NO${m.key}` : m.key
  return [...m.parentPath, key].join('.')
}

function moduleStateLabel(m: EdgeEnvModuleDef): string {
  const st = moduleStates.value[m.id]
  if (!st?.parentAvailable) return '父模块关闭'
  if (st.state === 'enabled') return '启用'
  if (st.state === 'disabled') return '已禁用'
  return '未配置'
}

function onModuleToggle(m: EdgeEnvModuleDef, e: Event) {
  const el = e.target as HTMLInputElement
  const st = moduleStates.value[m.id]
  if (!st?.parentAvailable) {
    el.checked = st?.state === 'enabled'
    return
  }
  apply(setEdgeEnvModuleEnabled(content.value, m.parentPath, m.key, el.checked))
}

function pathStartsWith(path: string[], prefix: string[]): boolean {
  if (path.length < prefix.length) return false
  return prefix.every((seg, i) => path[i] === seg)
}

/** 字段所属模块未启用时返回提示文案（专家页不渲染可编辑控件，避免对 NO 模块写入） */
function fieldBlocked(field: EdgeEnvFieldDef): string {
  for (const m of EDGE_ENV_MODULES) {
    const prefix = [...m.parentPath, m.key]
    if (!pathStartsWith(field.path, prefix)) continue
    const st = moduleStates.value[m.id]
    if (st && st.state === 'enabled') continue
    if (st?.state === 'disabled') return `模块已禁用（${[...m.parentPath, 'NO' + m.key].join('.')}）`
    if (!st?.parentAvailable) return `父模块未启用（${m.parentPath.join('.')}）`
    return `模块未配置（${m.parentPath.join('.')}.${m.key}），请先打开模块开关`
  }
  return ''
}

function apply(next: string) {
  if (next !== content.value) emit('update:modelValue', next)
}

function getByPath(root: unknown, path: string[]): unknown {
  let cur: unknown = root
  for (const key of path) {
    if (!isRecord(cur)) return undefined
    cur = cur[key]
  }
  return cur
}

function fieldKey(field: EdgeEnvFieldDef): string {
  return fieldPathString(field.path)
}

const fieldByKey = new Map(ALL_EDGE_ENV_FIELDS.map((f) => [fieldKey(f), f]))
const unknownPaths = computed(() => collectUnknownEdgeEnvPaths(content.value))

// ── 搜索与分组折叠 ──
const searchQuery = ref('')
const searchLower = computed(() => searchQuery.value.trim().toLowerCase())
const collapsedOverrides = ref<Record<string, boolean>>({})

function fieldMatchesSearch(field: EdgeEnvFieldDef, q: string): boolean {
  const hay = `${fieldKey(field)} ${field.label} ${field.description || ''} ${field.group}`.toLowerCase()
  return hay.includes(q)
}

function groupMetaMatches(group: EdgeEnvGroupDef, q: string): boolean {
  return `${group.title} ${group.code} ${group.description}`.toLowerCase().includes(q)
}

function fieldsForGroup(group: EdgeEnvGroupDef): EdgeEnvFieldDef[] {
  const q = searchLower.value
  if (!q) return group.fields
  if (groupMetaMatches(group, q)) return group.fields
  return group.fields.filter((f) => fieldMatchesSearch(f, q))
}

function groupVisible(group: EdgeEnvGroupDef): boolean {
  const q = searchLower.value
  if (!q) return true
  return groupMetaMatches(group, q) || group.fields.some((f) => fieldMatchesSearch(f, q))
}

const visibleGroups = computed(() => EDGE_ENV_GROUPS.filter((g) => groupVisible(g)))

function groupHasExplicit(group: EdgeEnvGroupDef): boolean {
  return group.fields.some((f) => fieldExplicit(f))
}

function isCollapsed(group: EdgeEnvGroupDef): boolean {
  if (searchLower.value) return false
  const ov = collapsedOverrides.value[group.id]
  if (ov !== undefined) return ov
  return !groupHasExplicit(group)
}

function toggleGroup(group: EdgeEnvGroupDef) {
  const next = !isCollapsed(group)
  collapsedOverrides.value = { ...collapsedOverrides.value, [group.id]: next }
}

function expandAll() {
  collapsedOverrides.value = Object.fromEntries(EDGE_ENV_GROUPS.map((g) => [g.id, false]))
}

const highlightedGroup = ref<string | null>(null)
let groupHighlightTimer: ReturnType<typeof setTimeout> | null = null
onBeforeUnmount(() => {
  if (groupHighlightTimer) clearTimeout(groupHighlightTimer)
})

/** 右侧高级配置摘要快速定位：清空搜索、展开目标分组并滚动/高亮。 */
async function locateGroup(groupId: string) {
  const group = EDGE_ENV_GROUPS.find((g) => g.id === groupId)
  if (!group) return
  searchQuery.value = ''
  collapsedOverrides.value = { ...collapsedOverrides.value, [group.id]: false }
  highlightedGroup.value = group.id
  if (groupHighlightTimer) clearTimeout(groupHighlightTimer)
  groupHighlightTimer = setTimeout(() => {
    highlightedGroup.value = null
    groupHighlightTimer = null
  }, 1600)
  await nextTick()
  const el = document.querySelector(`.expert-group[data-group="${group.id}"]`) as HTMLElement | null
  el?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
}

function collapseAll() {
  collapsedOverrides.value = Object.fromEntries(EDGE_ENV_GROUPS.map((g) => [g.id, true]))
}

// ── 字段值读取 / 编辑 / 校验 ──
function rawValue(field: EdgeEnvFieldDef): unknown {
  return getByPath(parsed.value, field.path)
}

function fieldValue(field: EdgeEnvFieldDef): string {
  const v = rawValue(field)
  if (v === undefined || v === null) return ''
  if (typeof v === 'boolean') return v ? 'true' : 'false'
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}

/** 密码字段：未显式配置时展示该字段默认值（含 Edge 默认密钥），点击显示可查看 */
function passwordFieldValue(field: EdgeEnvFieldDef): string {
  const v = rawValue(field)
  if (v !== undefined && v !== null && String(v) !== '') return String(v)
  return field.default && field.default !== '未配置' ? field.default : ''
}

function fieldBool(field: EdgeEnvFieldDef): boolean {
  const v = rawValue(field)
  if (typeof v === 'boolean') return v
  if (typeof v === 'string') return v === 'true'
  return field.default === 'true'
}

function fieldExplicit(field: EdgeEnvFieldDef): boolean {
  const v = rawValue(field)
  return v !== undefined && v !== null && !(typeof v === 'string' && v === '')
}

function fieldError(field: EdgeEnvFieldDef): string | null {
  if (!field.validate || !fieldExplicit(field)) return null
  return validateEdgeEnvField(field, fieldValue(field))
}

// ── 敏感配置确认 ──
interface PendingRisk {
  label: string
  apply: () => void
  restore: () => void
}
const riskVisible = ref(false)
const riskLabel = ref('')
const pendingRisk = ref<PendingRisk | null>(null)
const riskEl = ref<HTMLElement | null>(null)

function requestRisk(pending: PendingRisk) {
  riskLabel.value = pending.label
  pendingRisk.value = pending
  riskVisible.value = true
}
function confirmRisk() {
  const p = pendingRisk.value
  riskVisible.value = false
  pendingRisk.value = null
  p?.apply()
}
function cancelRisk() {
  const p = pendingRisk.value
  riskVisible.value = false
  pendingRisk.value = null
  p?.restore()
}
useModalA11y(() => riskVisible.value, cancelRisk, riskEl)

const revealedSecrets = ref<Record<string, boolean>>({})
function toggleReveal(key: string) {
  revealedSecrets.value = { ...revealedSecrets.value, [key]: !revealedSecrets.value[key] }
}

function onFieldChange(field: EdgeEnvFieldDef, e: Event) {
  if (fieldBlocked(field)) return
  const el = e.target as HTMLInputElement | HTMLSelectElement
  const isBool = field.type === 'boolean'
  const value = isBool ? ((el as HTMLInputElement).checked ? 'true' : 'false') : el.value
  if (field.sensitive) {
    const oldValue = fieldValue(field) || (isBool ? (fieldBool(field) ? 'true' : 'false') : '')
    requestRisk({
      label: fieldKey(field),
      apply: () => apply(setEdgeEnvValue(content.value, field.path, value)),
      restore: () => {
        if (isBool) (el as HTMLInputElement).checked = oldValue === 'true'
        else el.value = oldValue
      },
    })
    return
  }
  apply(setEdgeEnvValue(content.value, field.path, value))
}

function validateFields(): string | null {
  for (const group of EDGE_ENV_GROUPS) {
    for (const field of group.fields) {
      const err = fieldError(field)
      if (err) return `${fieldKey(field)}：${err}`
    }
  }
  return null
}
defineExpose({ validateFields, locateGroup })

// ── 通用字符串列表字段 ──
const LIST_ADD_DEFAULTS: Record<string, string> = {
  'deploy.http.edge.static.include': 'site/nginx_location_test.conf',
  'deploy.http.custom.include': 'site/nginx_server_81XX.conf',
  'deploy.stream.admin.listen': 'unix:conf/edge_stream_monitor.sock',
  'deploy.stream.custom.include': 'site/nginx_stream_server_test.conf',
  'deploy.dns.resolver': '8.8.8.8',
  'plugin_attr.monitor.metric_buckets': '100',
  'deploy.http.lua.package.lpath': 'site/lua',
  'deploy.http.lua.package.cpath': 'site/lualib',
  'deploy.http.lua.package.dpath': 'site/lualib/lib',
  'deploy.stream.lua.package.lpath': 'site/lua',
  'deploy.stream.lua.package.cpath': 'site/lualib',
  'deploy.stream.lua.package.dpath': 'site/lualib/lib',
}

function stringListValues(field: EdgeEnvFieldDef): string[] {
  const v = rawValue(field)
  if (!Array.isArray(v)) return []
  return v.map((x) => (typeof x === 'string' ? x : String(x)))
}

function onStringListAdd(field: EdgeEnvFieldDef) {
  const key = fieldKey(field)
  let value = LIST_ADD_DEFAULTS[key] || 'new-value'
  const existing = new Set(stringListValues(field))
  let n = 2
  while (existing.has(value)) {
    value = `${LIST_ADD_DEFAULTS[key] || 'new-value'}-${n}`
    n += 1
  }
  apply(addStringListItem(content.value, field.path, value))
}
function onStringListItemChange(e: Event) {
  const el = e.target as HTMLInputElement
  const field = fieldByKey.get(el.dataset.fieldKey || '')
  const index = Number(el.dataset.index)
  if (!field || Number.isNaN(index)) return
  apply(setStringListItem(content.value, field.path, index, el.value))
}
function onStringListRemove(field: EdgeEnvFieldDef, index: number) {
  apply(removeStringListItem(content.value, field.path, index))
}

// ── 监听列表（复用父级同一文本级编辑函数） ──
function currentEdgeEnv() {
  return content.value
}
function onListenAddrChange(e: Event) {
  const el = e.target as HTMLInputElement
  const target = el.dataset.target as ListenTarget
  const index = Number(el.dataset.index)
  if (!target || Number.isNaN(index)) return
  apply(setListenAddr(currentEdgeEnv(), target, index, el.value))
}
function onListenFlagChange(e: Event) {
  const el = e.target as HTMLInputElement
  const target = el.dataset.target as ListenTarget
  const flag = el.dataset.flag as 'ssl' | 'udp'
  const index = Number(el.dataset.index)
  if (!target || !flag || Number.isNaN(index)) return
  apply(setListenFlag(currentEdgeEnv(), target, index, flag, el.checked))
}
function onRemoveListen(target: ListenTarget, index: number) {
  const s = structure.value
  if (!s) return
  const list =
    target === 'httpEdge'
      ? s.httpEdge
      : target === 'httpAdmin'
        ? s.httpAdmin
        : target === 'streamEdge'
          ? s.streamEdge
          : s.streamAdmin
  // streamAdmin 为可选监控 socket，允许清空到未配置；其余监听至少保留一条
  if (target !== 'streamAdmin' && list.length <= 1) {
    message.warning('至少保留一条监听配置')
    return
  }
  apply(removeListenEntry(currentEdgeEnv(), target, index))
}
const DEFAULT_ADD_ADDR: Record<ListenTarget, string> = {
  httpEdge: '0.0.0.0:8080',
  httpAdmin: '0.0.0.0:16621',
  streamEdge: '0.0.0.0:8881',
  streamAdmin: 'unix:logs/edge_stream_monitor.sock',
}
function onAddListen(target: ListenTarget) {
  apply(addListenEntry(currentEdgeEnv(), target, DEFAULT_ADD_ADDR[target]))
}

// ── 插件开关高级形态与增删改名 ──
function pluginGroupKey(field: EdgeEnvFieldDef): 'ex_plugins' | 'ex_stream_plugins' {
  return field.customKey === 'exPlugins' ? 'ex_plugins' : 'ex_stream_plugins'
}
function pluginGroupLabel(field: EdgeEnvFieldDef): string {
  return pluginGroupKey(field) === 'ex_plugins' ? '七层' : '四层'
}
function pluginItemsFor(field: EdgeEnvFieldDef): EdgeEnvPluginSwitch[] {
  const s = structure.value
  if (!s) return []
  return field.customKey === 'exPlugins' ? s.httpPlugins : s.streamPlugins
}
const pendingPluginGroup = ref<'ex_plugins' | 'ex_stream_plugins' | null>(null)
const pendingPluginName = ref('')
const pendingPluginError = ref('')
const pendingPluginInput = ref<HTMLInputElement | null>(null)
function setPendingPluginInputRef(el: unknown) {
  pendingPluginInput.value = el instanceof HTMLInputElement ? el : null
}
function expertPluginItems(group: 'ex_plugins' | 'ex_stream_plugins'): EdgeEnvPluginSwitch[] {
  const s = structure.value
  if (!s) return []
  return group === 'ex_plugins' ? s.httpPlugins : s.streamPlugins
}
function validateExpertPluginName(group: 'ex_plugins' | 'ex_stream_plugins', raw: string, ignoreName?: string): string {
  return validatePluginNameBase(
    raw,
    expertPluginItems(group).map((p) => p.name),
    ignoreName,
  )
}
function onExpertPluginRename(field: EdgeEnvFieldDef, oldName: string, e: Event) {
  const el = e.target as HTMLInputElement
  const group = pluginGroupKey(field)
  if (!expertPluginItems(group).some((p) => p.name === oldName)) return
  const next = el.value.trim()
  if (next === oldName) {
    el.value = oldName
    return
  }
  const error = validateExpertPluginName(group, next, oldName)
  if (error) {
    message.warning(error)
    el.value = oldName
    return
  }
  const out = renamePluginEntry(content.value, group, oldName, next)
  if (out === content.value) {
    message.warning('插件改名失败，已恢复原名')
    el.value = oldName
    return
  }
  apply(out)
}
function onExpertPluginRemove(field: EdgeEnvFieldDef, name: string) {
  apply(removePluginEntry(content.value, pluginGroupKey(field), name))
}
function onExpertBeginAddPlugin(field: EdgeEnvFieldDef) {
  pendingPluginGroup.value = pluginGroupKey(field)
  pendingPluginName.value = ''
  pendingPluginError.value = ''
  nextTick(() => pendingPluginInput.value?.focus())
}
function onExpertCancelPendingPlugin() {
  pendingPluginGroup.value = null
  pendingPluginName.value = ''
  pendingPluginError.value = ''
}
function onExpertConfirmPendingPlugin() {
  const group = pendingPluginGroup.value
  if (!group) return
  const error = validateExpertPluginName(group, pendingPluginName.value)
  if (error) {
    pendingPluginError.value = error
    nextTick(() => pendingPluginInput.value?.focus())
    return
  }
  const name = pendingPluginName.value.trim()
  const out = addPluginEntry(content.value, group, name)
  if (out === content.value) {
    pendingPluginError.value = '添加失败：当前插件分组写法不支持文本级追加，请到 YAML 原文编辑'
    return
  }
  apply(out)
  onExpertCancelPendingPlugin()
}
function onExpertPendingPluginBlur() {
  if (!pendingPluginGroup.value) return
  if (!pendingPluginName.value.trim()) {
    onExpertCancelPendingPlugin()
    return
  }
  if (!pendingPluginError.value) onExpertConfirmPendingPlugin()
}
function onExpertPluginBoolChange(field: EdgeEnvFieldDef, name: string, e: Event) {
  const el = e.target as HTMLInputElement
  apply(setEdgeEnvValue(currentEdgeEnv(), [pluginGroupKey(field), name], el.checked ? 'true' : 'false'))
}
function onExpertPluginNumberChange(field: EdgeEnvFieldDef, name: string, e: Event) {
  const el = e.target as HTMLInputElement
  const raw = el.value.trim()
  if (!raw) return
  if (!/^-?\d+$/.test(raw)) {
    message.warning('插件优先级必须为整数')
    return
  }
  apply(setEdgeEnvValue(currentEdgeEnv(), [pluginGroupKey(field), name], raw))
}

// ── 日志轮转 ──
function onEnableLogRotate() {
  apply(ensureLogRotate(currentEdgeEnv()))
}
function onLogRotateLogFieldChange(e: Event) {
  const el = e.target as HTMLInputElement
  const path = el.dataset.path || ''
  const field = el.dataset.logrotateLogField as
    'interval' | 'rotate' | 'enable' | 'compress' | 'compressDelay' | undefined
  if (!path || !field) return
  const boolField = field === 'enable' || field === 'compress' || field === 'compressDelay'
  const value = boolField ? (el.checked ? 'true' : 'false') : el.value
  apply(setLogRotateLogField(currentEdgeEnv(), path, field, value))
}
function onAddLogRotateLog() {
  const existing = new Set((structure.value?.logRotate?.logs ?? []).map((x) => x.path))
  let path = 'logs/app.log'
  let n = 2
  while (existing.has(path)) {
    path = `logs/app-${n}.log`
    n += 1
  }
  apply(addLogRotateLog(currentEdgeEnv(), path, '1d', '30'))
}
function onRenameLogRotateLog(e: Event) {
  const el = e.target as HTMLInputElement
  const oldPath = el.dataset.path || ''
  const newPath = el.value.trim()
  if (!newPath || newPath === oldPath) {
    el.value = oldPath
    return
  }
  const next = renameLogRotateLog(currentEdgeEnv(), oldPath, newPath)
  if (next === currentEdgeEnv()) {
    message.warning('日志路径已存在或无效，已恢复原路径')
    el.value = oldPath
    return
  }
  apply(next)
}
function onRemoveLogRotateLog(path: string) {
  apply(removeLogRotateLog(currentEdgeEnv(), path))
}

// ── 受信地址 ──
function onTrustedAddrChange(e: Event) {
  const el = e.target as HTMLInputElement
  const index = Number(el.dataset.index)
  if (Number.isNaN(index)) return
  apply(setTrustedAddr(currentEdgeEnv(), index, el.value))
}
function onAddTrustedAddr() {
  const existing = new Set(structure.value?.trustedAddrs ?? [])
  const candidates = ['127.0.0.1/32', '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16']
  const addr = candidates.find((c) => !existing.has(c)) ?? '127.0.0.1/32'
  apply(addTrustedAddr(currentEdgeEnv(), addr))
}
function onRemoveTrustedAddr(index: number) {
  apply(removeTrustedAddr(currentEdgeEnv(), index))
}

// ── proxy_cache zones ──
function objStr(v: unknown, key: string): string {
  if (!isRecord(v)) return ''
  const val = v[key]
  return val === undefined || val === null ? '' : String(val)
}
const proxyCacheZones = computed<Record<string, unknown>[]>(() => {
  const v = getByPath(parsed.value, ['plugin_attr', 'proxy_cache', 'zones'])
  if (!Array.isArray(v)) return []
  return v.filter((x): x is Record<string, unknown> => isRecord(x))
})
function onZoneFieldChange(e: Event) {
  const el = e.target as HTMLInputElement
  const index = Number(el.dataset.index)
  const field = el.dataset.zoneField || ''
  if (Number.isNaN(index) || !field) return
  apply(setObjectListItemField(currentEdgeEnv(), ['plugin_attr', 'proxy_cache', 'zones'], index, field, el.value))
}
function onAddZone() {
  const existing = new Set(proxyCacheZones.value.map((z) => String(z.name ?? '')))
  let n = 1
  while (existing.has(`cache${n}`)) n += 1
  apply(
    addObjectListItem(
      currentEdgeEnv(),
      ['plugin_attr', 'proxy_cache', 'zones'],
      [
        ['name', `cache${n}`],
        ['memory_size', '50m'],
      ],
    ),
  )
}
function onRemoveZone(index: number) {
  apply(removeObjectListItem(currentEdgeEnv(), ['plugin_attr', 'proxy_cache', 'zones'], index))
}

// ── edge.admin_key（敏感可编辑，修改前确认） ──
const adminKeyRows = computed(() => {
  const v = getByPath(parsed.value, ['edge', 'admin_key'])
  if (!Array.isArray(v)) return []
  return v
    .filter((x): x is Record<string, unknown> => isRecord(x))
    .map((x) => ({
      role: x.role == null ? '' : String(x.role),
      name: x.name == null ? '' : String(x.name),
      key: x.key == null ? '' : String(x.key),
    }))
})
function onAdminKeyFieldChange(e: Event) {
  const el = e.target as HTMLInputElement
  const index = Number(el.dataset.index)
  const field = el.dataset.akeyField || ''
  if (Number.isNaN(index) || !field) return
  const oldValue = adminKeyRows.value[index]?.[field as 'role' | 'name' | 'key'] ?? ''
  const nextValue = el.value
  requestRisk({
    label: `edge.admin_key[${index}].${field}`,
    apply: () => apply(setObjectListItemField(currentEdgeEnv(), ['edge', 'admin_key'], index, field, nextValue)),
    restore: () => {
      el.value = oldValue
    },
  })
}
function onAddAdminKeyRow() {
  const existing = new Set(adminKeyRows.value.map((r) => r.name))
  let n = 1
  while (existing.has(`user${n}`)) n += 1
  requestRisk({
    label: 'edge.admin_key（新增条目）',
    apply: () =>
      apply(
        addObjectListItem(
          currentEdgeEnv(),
          ['edge', 'admin_key'],
          [
            ['role', 'user'],
            ['name', `user${n}`],
            ['key', ''],
          ],
        ),
      ),
    restore: () => {},
  })
}
function onRemoveAdminKeyRow(index: number) {
  requestRisk({
    label: `edge.admin_key（删除第 ${index + 1} 项）`,
    apply: () => apply(removeObjectListItem(currentEdgeEnv(), ['edge', 'admin_key'], index)),
    restore: () => {},
  })
}
</script>

<style scoped>
.ee-expert {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 0 14px 10px;
  overflow-y: auto;
}
.expert-tools {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 0 9px;
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  background: var(--surface);
  z-index: 2;
}
.expert-search {
  position: relative;
  flex: 1 1 auto;
  max-width: 360px;
}
.expert-search input {
  width: 100%;
  height: 28px;
  padding: 0 28px 0 9px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--bg);
  color: var(--fg);
  font-size: 12px;
  outline: none;
}
.expert-search input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-bg);
}
.expert-search .ico {
  position: absolute;
  right: 8px;
  top: 6px;
  font-size: 12px;
  color: var(--muted);
}
.expert-count {
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
}
.expert-tools .btn {
  margin-left: auto;
}
.expert-tools .btn + .btn {
  margin-left: 0;
}
.expert-group-flash {
  animation: expertGroupFlash 1.2s ease;
}
@keyframes expertGroupFlash {
  0% {
    background: oklch(65% 0.15 85 / 16%);
  }
  100% {
    background: transparent;
  }
}
/* 大类卡（edge-env-expert-v3 定稿，与 edge.env 配置页 v3 同款）：
   .ee-expert 是高度受限的纵向 flex 容器，overflow:hidden 的 flex 子项会失去
   「内容最小高度」自动保护而被压缩裁切，flex-shrink:0 必须保留（设计页实测缩没教训） */
.expert-group {
  padding: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  overflow: hidden;
  flex-shrink: 0;
}
.expert-group:first-of-type {
  border-top: 1px solid var(--border);
}
.expert-group + .expert-group {
  margin-top: 10px;
}
.expert-group-head {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 1px;
  width: 100%;
  text-align: left;
  background: var(--bg);
  border: none;
  border-bottom: 1px solid var(--border);
  border-radius: 0;
  padding: 7px 12px 8px;
  cursor: pointer;
  font-family: var(--font-body);
  color: var(--fg);
}
.expert-group-head:hover {
  background: var(--bg);
}
.expert-group-head:hover .expert-group-title {
  color: var(--accent);
}
.expert-group-headrow {
  display: flex;
  align-items: center;
  gap: 8px;
}
.expert-group-chev {
  color: var(--muted);
  font-size: 10px;
  width: 10px;
}
.expert-group-title {
  font-size: 13px;
  font-weight: 600;
  line-height: 1.4;
}
.expert-group-title code {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  font-weight: 400;
  border: 1px solid var(--border);
  background: var(--bg);
  border-radius: 3px;
  padding: 0 4px;
  margin-left: 4px;
}
.expert-group-count {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
}
.expert-group-body {
  padding: 10px 12px 12px;
}
.expert-group.collapsed .expert-group-body {
  display: none;
}
.expert-group-desc {
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.expert-risk-banner {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 0 0 8px;
  padding: 7px 9px;
  border: 1px solid oklch(55% 0.18 28 / 30%);
  border-radius: var(--radius-md);
  background: oklch(55% 0.18 28 / 7%);
  color: oklch(45% 0.15 28);
  font-size: 11px;
  line-height: 1.5;
}
.expert-risk-banner code {
  font-family: var(--font-mono);
  font-size: 10px;
}
.expert-fields-card {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  overflow: hidden;
}
.expert-field {
  display: grid;
  grid-template-columns: 190px minmax(150px, 1fr) minmax(140px, 220px);
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  transition: background 0.15s;
}
.expert-field.wide {
  grid-template-columns: 190px minmax(0, 1fr);
}
.expert-field.wide .expert-field-path {
  display: none;
}
.expert-field + .expert-field {
  border-top: 1px solid var(--border);
}
.expert-field:hover {
  background: oklch(56% 0.16 210 / 2.5%);
}
.expert-field:focus-within {
  background: oklch(56% 0.16 210 / 4%);
}
.expert-fields-card .ee-listen-list {
  border-radius: var(--radius-sm);
}
.expert-field-label {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: nowrap;
  min-width: 0;
  font-size: 11.5px;
  color: var(--fg);
  white-space: nowrap;
}
.expert-field-label-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}
.expert-field-label .ee-pill {
  flex-shrink: 0;
}
.expert-field-control {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.expert-field-path {
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  padding-top: 0;
}
.expert-field-control > .ee-input,
.expert-field-control > .expert-select,
.expert-secret > .ee-input {
  width: 100%;
}
.expert-select {
  height: 26px;
  padding: 0 6px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--fg);
  font-size: 11.5px;
  font-family: var(--font-mono);
}
.ee-field-default {
  font-size: 10px;
  color: var(--muted);
}
.ee-field-error {
  font-size: 10.5px;
  color: var(--danger);
}
.expert-secret {
  display: flex;
  align-items: center;
  gap: 4px;
}
.ee-reveal-btn {
  height: 26px;
  padding: 0 7px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--bg);
  color: var(--muted);
  font-size: 10.5px;
  cursor: pointer;
  flex-shrink: 0;
}
/* string-list 字段表格盒（edge-env-expert-v3：与 admin.listen/四层监听的监听盒同构） */
.expert-list {
  display: flex;
  flex-direction: column;
  gap: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  overflow: hidden;
}
.expert-list-input {
  width: auto;
  flex: 1 1 auto;
  min-width: 0;
}
.expert-list-empty {
  padding: 6px 10px;
}
.ee-listen-list {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
  background: var(--surface);
}
.ee-listen-row {
  display: flex;
  align-items: center;
  gap: 7px;
  min-height: 32px;
  padding: 2px 8px 2px 10px;
  border-bottom: 1px solid var(--border);
  flex-wrap: nowrap;
}
.ee-listen-row:last-child {
  border-bottom: none;
}
.ee-row-no {
  width: 14px;
  text-align: right;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  flex-shrink: 0;
}
.ee-input {
  height: 26px;
  padding: 0 7px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--fg);
  font-family: var(--font-mono);
  font-size: 11.5px;
  outline: none;
  min-width: 0;
}
.ee-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-bg);
}
.ee-addr-input {
  width: 172px;
  flex-shrink: 0;
}
.ee-log-path-input {
  width: 170px;
  flex-shrink: 0;
}
.ee-trusted-input {
  width: 200px;
  flex-shrink: 0;
}
.ee-brief-input {
  width: 56px;
  text-align: center;
}
.ee-row-spacer {
  flex: 1 1 auto;
}
.ee-proto-badge {
  display: inline-flex;
  align-items: center;
  height: 18px;
  padding: 0 6px;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  background: var(--bg);
  border: 1px solid var(--border);
  white-space: nowrap;
  flex-shrink: 0;
}
.ee-proto-badge.https {
  color: oklch(48% 0.13 145);
  background: oklch(55% 0.15 145 / 8%);
  border-color: oklch(55% 0.15 145 / 22%);
}
.ee-proto-badge.udp {
  color: oklch(50% 0.12 75);
  background: oklch(65% 0.15 85 / 10%);
  border-color: oklch(65% 0.15 85 / 25%);
}
.ee-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
  cursor: pointer;
  flex-shrink: 0;
}
.ee-toggle.on {
  color: var(--accent);
  font-weight: 600;
}
.ee-switch {
  appearance: none;
  -webkit-appearance: none;
  position: relative;
  width: 30px;
  height: 17px;
  margin: 0;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--bg);
  cursor: pointer;
  flex-shrink: 0;
  vertical-align: middle;
}
.ee-switch::after {
  content: '';
  position: absolute;
  top: 1px;
  left: 1px;
  width: 13px;
  height: 13px;
  border-radius: 50%;
  background: var(--surface);
  box-shadow: 0 1px 2px oklch(0% 0 0 / 18%);
  transition: transform 0.15s;
}
.ee-switch:checked {
  background: var(--accent);
  border-color: var(--accent);
}
.ee-switch:checked::after {
  transform: translateX(13px);
}
.ee-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  padding: 0;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted);
  cursor: pointer;
}
.ee-icon-btn:hover {
  background: var(--bg);
  color: var(--fg);
}
.ee-icon-btn.danger:hover {
  color: var(--danger);
  background: oklch(55% 0.18 28 / 10%);
}
.ee-icon-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}
.ee-add-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 23px;
  padding: 0 8px;
  margin-top: 4px;
  border: 1px dashed oklch(56% 0.16 210 / 45%);
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--accent);
  font-size: 11.5px;
  cursor: pointer;
  font-family: var(--font-body);
}
.ee-add-btn:hover {
  background: var(--accent-bg);
  border-style: solid;
}
/* string-list 盒内添加行：收为盒底虚线行（须置于 .ee-add-btn 基座之后——同特异度靠源序取胜） */
.expert-list .ee-add-btn {
  border: none;
  border-top: 1px dashed var(--border);
  border-radius: 0;
  margin-top: 0;
  background: oklch(98.5% 0.004 250);
  padding-left: 10px;
}
.expert-list .ee-add-btn:hover {
  background: oklch(98.5% 0.004 250);
  border-style: dashed;
}
.ee-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  padding: 0;
  color: var(--accent);
  font-size: 11.5px;
  cursor: pointer;
  text-decoration: none;
  font-family: var(--font-body);
}
.ee-link:hover {
  text-decoration: underline;
}
.ee-mini-label {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 0 4px;
}
.ee-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 18px;
  padding: 0 6px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 500;
  line-height: 1;
  white-space: nowrap;
  border: 1px solid transparent;
}
.ee-pill.warn {
  color: var(--warning);
  background: oklch(65% 0.15 85 / 12%);
  border-color: oklch(65% 0.15 85 / 30%);
}
.ee-pill.muted {
  color: var(--muted);
  background: oklch(50% 0.018 240 / 7%);
  border-color: var(--border);
}
.ee-pill.danger {
  color: var(--danger);
  background: oklch(55% 0.18 28 / 10%);
  border-color: oklch(55% 0.18 28 / 30%);
}
.ee-field-hint {
  font-size: 11px;
  color: var(--muted);
}
.ee-listen-empty {
  padding: 8px 10px;
}
.ee-inline-empty {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 8px 10px;
  border: 1px dashed var(--border);
  border-radius: var(--radius-md);
  background: var(--bg);
}
.ee-inline-empty .ee-add-btn {
  margin-top: 0;
}
.expert-plugin-row .expert-plugin-name-input {
  width: 150px;
  flex: 0 0 150px;
  min-width: 0;
}
.expert-plugin-row .ee-plugin-desc {
  font-size: 10px;
  color: var(--muted);
}
.expert-plugin-row .ee-icon-btn {
  flex-shrink: 0;
}
.expert-plugin-row-advanced {
  flex-wrap: wrap;
  row-gap: 2px;
}
.expert-plugin-row-advanced .ee-row-no {
  order: 1;
}
.expert-plugin-row-advanced .expert-plugin-name-input {
  order: 2;
  flex: 1 1 auto;
  width: auto;
}
.expert-plugin-row-advanced .ee-remove-plugin {
  order: 3;
}
.expert-plugin-advanced-meta {
  flex: 1 1 100%;
  order: 4;
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.expert-plugin-advanced-meta .ee-pill {
  display: inline-block;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.expert-plugin-row .ee-plugin-advanced-meta .ee-plugin-desc {
  margin-left: 0;
}
.expert-plugin-pending-row {
  flex-wrap: wrap;
  row-gap: 2px;
}
.expert-plugin-pending-error {
  flex: 1 1 100%;
  font-size: 10px;
  color: var(--danger);
  line-height: 1.4;
}
.expert-zone-row .expert-zone-name {
  width: 120px;
}
.expert-zone-row .expert-zone-size {
  width: 82px;
}
.expert-zone-row .expert-zone-disk {
  width: 150px;
}
.expert-akey-row .expert-akey-role {
  width: 70px;
}
.expert-akey-row .expert-akey-name {
  width: 100px;
}
.expert-akey-row .expert-akey-key {
  width: 180px;
}
.expert-module-card {
  margin: 8px 0 4px;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--bg);
}
.expert-module-head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}
.expert-module-title {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--fg);
}
.expert-module-desc {
  font-size: 10px;
  color: var(--muted);
}
.expert-module-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px 12px;
}
.expert-module-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 26px;
  padding: 2px 0;
  font-size: 11px;
  color: var(--fg);
}
.expert-module-row.disabled {
  opacity: 0.62;
}
.expert-module-info {
  display: flex;
  align-items: baseline;
  gap: 5px;
  min-width: 0;
  flex: 1 1 auto;
}
.expert-module-label {
  flex-shrink: 0;
  font-size: 11px;
  line-height: 1.35;
  white-space: nowrap;
}
.expert-module-info code {
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 9.5px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.expert-module-row .ee-switch {
  flex-shrink: 0;
}
.ee-field-blocked {
  font-size: 10.5px;
  color: var(--muted);
  line-height: 1.45;
  padding: 4px 0;
}
@media (max-width: 1200px) {
  .expert-module-grid {
    grid-template-columns: 1fr;
  }
}
.expert-unknown-card {
  margin: 10px 0 2px;
  padding: 8px 10px;
  border: 1px dashed var(--border);
  border-radius: var(--radius-md);
  background: oklch(98.5% 0.004 250);
}
.expert-unknown-head {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--fg);
}
.expert-unknown-head .ee-pill {
  margin-left: auto;
}
.expert-unknown-card p {
  font-size: 10.5px;
  color: var(--muted);
  margin-top: 2px;
}
.expert-unknown-paths {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin: 6px 0;
}
.expert-unknown-paths code {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--muted);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 0 4px;
}
.ee-expert-empty {
  padding: 18px 0;
  text-align: center;
}
.ee-struct-fallback {
  border: 1px dashed var(--border);
  border-radius: var(--radius-md);
  padding: 20px;
  text-align: center;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.ee-struct-fallback-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--fg);
}
.ee-struct-fallback-desc {
  font-size: 12px;
  max-width: 420px;
}
.modal-overlay code {
  font-family: var(--font-mono);
  font-size: 11px;
}
</style>
