<template>
  <div class="edge-client">
    <PageHeader title="Edge 直连" description="直接连接边缘节点进行调试和数据查询">
      <template #stats>
        <PageStatBadges :items="[{ value: 8, label: '类资源' }]" />
      </template>
    </PageHeader>
    <div v-if="!bannerDismissed" class="ec-warn">
      <svg
        width="15"
        height="15"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <path d="M12 3L2 20h20L12 3z" />
        <path d="M12 10v4M12 17h.01" />
      </svg>
      <div><b>调试模式</b>&nbsp;&nbsp;<span>此处操作绕过正常同步流程，直接修改边缘节点数据</span></div>
      <button class="ec-close" title="关闭提醒" @click="bannerDismissed = true">&times;</button>
    </div>

    <div class="l5-card" style="margin-bottom: 16px">
      <div class="l5-toolbar nowrap">
        <select
          v-model="inputMode"
          class="l5-select"
          style="width: 130px"
          title="按集群选择：从集群节点清单中选；手动输入：直填 IP:管理端口"
        >
          <option value="cluster">按集群选择</option>
          <option value="manual">手动输入</option>
        </select>

        <template v-if="inputMode === 'cluster'">
          <div style="width: 120px; flex-shrink: 0">
            <ClusterSelect
              v-model="selectedClusterId"
              :clusters="clusters"
              placeholder="选择集群"
              style="width: 100%"
              @change="onClusterChange"
            />
          </div>
          <select
            v-model="selectedNode"
            class="l5-select"
            style="width: 220px"
            :disabled="!selectedClusterId"
            @change="onNodeChange"
          >
            <option value="">选择边缘节点</option>
            <option
              v-for="node in clusterNodes"
              :key="node.ip + ':' + node.management_port"
              :value="node.ip + ':' + node.management_port"
            >
              {{ node.ip }}:{{ node.management_port }}
            </option>
          </select>
        </template>

        <template v-else>
          <input
            v-model="manualNode"
            class="form-input"
            placeholder="192.168.0.14:16620"
            style="width: 220px"
            @keyup.enter="startQuery"
          />
        </template>

        <button class="btn btn-primary" @click="startQuery" :disabled="loading">
          <svg
            width="13"
            height="13"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <circle cx="11" cy="11" r="7" />
            <path d="M21 21l-4.3-4.3" />
          </svg>
          查询
        </button>
        <button class="tool-btn" @click="cancelQuery" :disabled="!loading">取消查询</button>
        <span class="t-spacer"></span>
        <span v-if="loadedNode" class="ec-conn">
          <span class="pill pill-run"><span class="dot"></span>已连接</span>
          <span class="c-mono c-strong">{{ loadedNode }}{{ loadedNodeRouteText }}</span>
        </span>
        <span v-if="ipHint" class="ec-hint" :title="ipHint.title" data-test="ip-hint">{{ ipHint.text }}</span>
        <button class="tool-btn" title="恢复当前 Tab 表格的默认列宽与列序" @click="resetActiveTableWidths">
          重置列宽
        </button>
      </div>
    </div>

    <!-- 查询失败聚合反馈（edge-client-ux-review-fixes 1.4） -->
    <a-alert
      v-if="queryError"
      :message="queryError"
      type="error"
      show-icon
      closable
      style="margin-bottom: 16px"
      @close="queryError = ''"
    />
    <a-alert
      v-if="queryPartial"
      :message="queryPartial"
      type="warning"
      show-icon
      closable
      style="margin-bottom: 16px"
      @close="queryPartial = ''"
    />

    <div class="table-container l5-card" style="margin-top: 16px">
      <div class="ec-tabs">
        <button
          v-for="t in workbenchTabs"
          :key="t.key"
          class="ec-tab"
          :class="{ active: activeTab === t.key }"
          @click="activeTab = t.key"
        >
          {{ t.label }}<span class="ec-tabn">{{ t.count }}</span>
        </button>
      </div>
      <div v-show="activeTab === 'upstreams'" class="ec-pane">
        <div class="ec-tabbar">
          <button class="btn btn-primary btn-sm" @click="showUpstreamModal('create')">添加上游</button>
          <SearchInput v-model="upstreamSearch" placeholder="搜索上游..." :width="150" />
        </div>
        <a-table
          :columns="columnWiring.upstreams.columns"
          class="ec-upstreams-table grid-table"
          :scroll="{ x: columnWiring.upstreams.scrollX }"
          :table-layout="'fixed'"
          :data-source="
            upstreamSearch
              ? upstreams.filter(
                  (u) => (u.value?.name || '').includes(upstreamSearch) || (u.value?.id || '').includes(upstreamSearch),
                )
              : upstreams
          "
          :loading="loading"
          :pagination="false"
          rowKey="key"
        >
          <template #headerCell="{ column, title }">
            <span
              class="th-resize-wrap"
              :class="columnWiring.upstreams.wrapClass(column)"
              @mousedown="columnWiring.upstreams.startColumnMove($event, column)"
            >
              <span>{{ title }}</span>
              <span
                v-if="String(column.key) !== 'index'"
                class="col-resize-handle"
                @mousedown="columnWiring.upstreams.startColumnResize($event, column)"
              />
            </span>
          </template>
          <template #emptyText>
            <div class="ec-empty-guide">{{ emptyGuideText }}</div>
          </template>
          <template #bodyCell="{ column, record, index }">
            <template v-if="column.key === 'index'">
              <span class="text-muted">{{ index + 1 }}</span>
            </template>
            <template v-if="column.key === 'id'">
              <span class="c-mono c-dim" :title="record.value?.id">{{ record.value?.id }}</span>
            </template>
            <template v-if="column.key === 'name'">
              {{ record.value?.name || '-' }}
            </template>
            <template v-if="column.key === 'type'">
              {{ record.value?.type || '-' }}
            </template>
            <template v-if="column.key === 'nodes'">
              <span v-if="record.value?.nodes"> {{ getNodeCount(record.value.nodes) }} 个节点 </span>
              <span v-else>-</span>
            </template>
            <template v-if="column.key === 'actions'">
              <div class="ops">
                <button class="op-btn" title="查看原始 JSON" @click="showUpstreamJson(record)">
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
                    <path d="M8 4l-5 8 5 8M16 4l5 8-5 8" /></svg
                  >JSON
                </button>
                <button class="op-btn" title="编辑上游" @click="showUpstreamModal('edit', record)">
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
                    <rect x="3" y="4" width="4" height="16" rx="1" />
                    <rect x="10" y="4" width="4" height="16" rx="1" />
                    <rect x="17" y="4" width="4" height="16" rx="1" /></svg
                  >编辑
                </button>
                <button class="op-btn op-danger" title="删除上游" @click="deleteUpstream(record)">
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
            </template>
          </template>
        </a-table>
      </div>

      <div v-show="activeTab === 'routes'" class="ec-pane">
        <div class="ec-tabbar">
          <button class="btn btn-primary btn-sm" @click="showRouteModal('create')">添加路由</button>
          <SearchInput v-model="routeSearch" placeholder="搜索路由..." :width="150" />
        </div>
        <a-table
          :columns="columnWiring.routes.columns"
          class="ec-routes-table grid-table"
          :scroll="{ x: columnWiring.routes.scrollX }"
          :table-layout="'fixed'"
          :data-source="
            routeSearch
              ? routes.filter(
                  (r) => (r.value?.name || '').includes(routeSearch) || (r.value?.uri || '').includes(routeSearch),
                )
              : routes
          "
          :loading="loading"
          :pagination="false"
          rowKey="key"
        >
          <template #headerCell="{ column, title }">
            <span
              class="th-resize-wrap"
              :class="columnWiring.routes.wrapClass(column)"
              @mousedown="columnWiring.routes.startColumnMove($event, column)"
            >
              <span>{{ title }}</span>
              <span
                v-if="String(column.key) !== 'index'"
                class="col-resize-handle"
                @mousedown="columnWiring.routes.startColumnResize($event, column)"
              />
            </span>
          </template>
          <template #emptyText>
            <div class="ec-empty-guide">{{ emptyGuideText }}</div>
          </template>
          <template #bodyCell="{ column, record, index }">
            <template v-if="column.key === 'index'">
              <span class="text-muted">{{ index + 1 }}</span>
            </template>
            <template v-if="column.key === 'id'">
              <span class="c-mono c-dim" :title="record.value?.id">{{ record.value?.id }}</span>
            </template>
            <template v-if="column.key === 'name'">
              {{ record.value?.name || '-' }}
            </template>
            <template v-if="column.key === 'uri'">
              {{ record.value?.uri || record.value?.uris?.[0] || '-' }}
            </template>
            <template v-if="column.key === 'methods'">
              <div class="methods-tags">
                <a-tag v-for="m in record.value?.methods || []" :key="m" color="blue">{{ m }}</a-tag>
              </div>
            </template>
            <template v-if="column.key === 'upstream'">
              {{ record.value?.upstream_id || '-' }}
            </template>
            <template v-if="column.key === 'actions'">
              <div class="ops">
                <button class="op-btn" title="查看原始 JSON" @click="showRouteJson(record)">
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
                    <path d="M8 4l-5 8 5 8M16 4l5 8-5 8" /></svg
                  >JSON
                </button>
                <button class="op-btn" title="编辑路由" @click="showRouteModal('edit', record)">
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
                    <rect x="3" y="4" width="4" height="16" rx="1" />
                    <rect x="10" y="4" width="4" height="16" rx="1" />
                    <rect x="17" y="4" width="4" height="16" rx="1" /></svg
                  >编辑
                </button>
                <button class="op-btn op-danger" title="删除路由" @click="deleteRoute(record)">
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
            </template>
          </template>
        </a-table>
      </div>

      <div v-show="activeTab === 'globalRules'" class="ec-pane">
        <div class="ec-tabbar">
          <button class="btn btn-primary btn-sm" @click="showGlobalRuleModal('create')">添加规则</button>
          <SearchInput v-model="globalRuleSearch" placeholder="搜索规则..." :width="150" />
        </div>
        <a-table
          :columns="columnWiring.globalRules.columns"
          class="ec-globalRules-table grid-table"
          :scroll="{ x: columnWiring.globalRules.scrollX }"
          :table-layout="'fixed'"
          :data-source="
            globalRuleSearch
              ? globalRules.filter(
                  (r) =>
                    (r.value?.desc || '').includes(globalRuleSearch) || (r.value?.id || '').includes(globalRuleSearch),
                )
              : globalRules
          "
          :loading="loading"
          :pagination="false"
          rowKey="key"
        >
          <template #headerCell="{ column, title }">
            <span
              class="th-resize-wrap"
              :class="columnWiring.globalRules.wrapClass(column)"
              @mousedown="columnWiring.globalRules.startColumnMove($event, column)"
            >
              <span>{{ title }}</span>
              <span
                v-if="String(column.key) !== 'index'"
                class="col-resize-handle"
                @mousedown="columnWiring.globalRules.startColumnResize($event, column)"
              />
            </span>
          </template>
          <template #emptyText>
            <div class="ec-empty-guide">{{ emptyGuideText }}</div>
          </template>
          <template #bodyCell="{ column, record, index }">
            <template v-if="column.key === 'index'">
              <span class="text-muted">{{ index + 1 }}</span>
            </template>
            <template v-if="column.key === 'id'">
              <span class="c-mono c-dim" :title="record.value?.id">{{ record.value?.id }}</span>
            </template>
            <template v-if="column.key === 'desc'">
              {{ record.value?.desc || '-' }}
            </template>
            <template v-if="column.key === 'plugins'">
              <a-tag v-if="record.value?.plugins">{{ Object.keys(record.value.plugins).length }} 个插件</a-tag>
              <span v-else>-</span>
            </template>
            <template v-if="column.key === 'actions'">
              <div class="ops">
                <button class="op-btn" title="查看原始 JSON" @click="showGlobalRuleJson(record)">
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
                    <path d="M8 4l-5 8 5 8M16 4l5 8-5 8" /></svg
                  >JSON
                </button>
                <button class="op-btn" title="编辑全局规则" @click="showGlobalRuleModal('edit', record)">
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
                    <rect x="3" y="4" width="4" height="16" rx="1" />
                    <rect x="10" y="4" width="4" height="16" rx="1" />
                    <rect x="17" y="4" width="4" height="16" rx="1" /></svg
                  >编辑
                </button>
                <button class="op-btn op-danger" title="删除全局规则" @click="deleteGlobalRule(record)">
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
            </template>
          </template>
        </a-table>
      </div>

      <div v-show="activeTab === 'pluginConfigs'" class="ec-pane">
        <div class="ec-tabbar">
          <button class="btn btn-primary btn-sm" @click="showPluginConfigModal('create')">添加插件组</button>
          <SearchInput v-model="pluginConfigSearch" placeholder="搜索插件组..." :width="150" />
        </div>
        <a-table
          :columns="columnWiring.pluginConfigs.columns"
          class="ec-pluginConfigs-table grid-table"
          :scroll="{ x: columnWiring.pluginConfigs.scrollX }"
          :table-layout="'fixed'"
          :data-source="
            pluginConfigSearch
              ? pluginConfigs.filter(
                  (p) =>
                    (p.value?.desc || '').includes(pluginConfigSearch) ||
                    (p.value?.id || '').includes(pluginConfigSearch),
                )
              : pluginConfigs
          "
          :loading="loading"
          :pagination="false"
          rowKey="key"
        >
          <template #headerCell="{ column, title }">
            <span
              class="th-resize-wrap"
              :class="columnWiring.pluginConfigs.wrapClass(column)"
              @mousedown="columnWiring.pluginConfigs.startColumnMove($event, column)"
            >
              <span>{{ title }}</span>
              <span
                v-if="String(column.key) !== 'index'"
                class="col-resize-handle"
                @mousedown="columnWiring.pluginConfigs.startColumnResize($event, column)"
              />
            </span>
          </template>
          <template #emptyText>
            <div class="ec-empty-guide">{{ emptyGuideText }}</div>
          </template>
          <template #bodyCell="{ column, record, index }">
            <template v-if="column.key === 'index'">
              <span class="text-muted">{{ index + 1 }}</span>
            </template>
            <template v-if="column.key === 'id'">
              <span class="c-mono c-dim" :title="record.value?.id">{{ record.value?.id }}</span>
            </template>
            <template v-if="column.key === 'desc'">
              {{ record.value?.desc || '-' }}
            </template>
            <template v-if="column.key === 'plugins'">
              <a-tag v-if="record.value?.plugins">{{ Object.keys(record.value.plugins).length }} 个插件</a-tag>
              <span v-else>-</span>
            </template>
            <template v-if="column.key === 'labels'">
              <span v-if="record.value?.labels">{{ Object.keys(record.value.labels).length }}</span>
              <span v-else>-</span>
            </template>
            <template v-if="column.key === 'hosts'">
              <span v-if="record.value?.hosts">{{ record.value.hosts.length }}</span>
              <span v-else>-</span>
            </template>
            <template v-if="column.key === 'actions'">
              <div class="ops">
                <button class="op-btn" title="查看原始 JSON" @click="showPluginConfigJson(record)">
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
                    <path d="M8 4l-5 8 5 8M16 4l5 8-5 8" /></svg
                  >JSON
                </button>
                <button class="op-btn" title="编辑插件组" @click="showPluginConfigModal('edit', record)">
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
                    <rect x="3" y="4" width="4" height="16" rx="1" />
                    <rect x="10" y="4" width="4" height="16" rx="1" />
                    <rect x="17" y="4" width="4" height="16" rx="1" /></svg
                  >编辑
                </button>
                <button class="op-btn op-danger" title="删除插件组" @click="deletePluginConfig(record)">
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
            </template>
          </template>
        </a-table>
      </div>

      <div v-show="activeTab === 'pluginMetadata'" class="ec-pane">
        <div class="ec-tabbar">
          <button class="btn btn-primary btn-sm" @click="showPluginMetadataModal('create')">添加插件元数据</button>
          <button class="tool-btn" @click="reloadPlugins" :disabled="reloadingPlugins">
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
              <path d="M21 12a9 9 0 11-2.64-6.36" />
              <path d="M21 3v6h-6" />
            </svg>
            重新加载
          </button>
          <SearchInput v-model="pluginMetadataSearch" placeholder="搜索..." :width="150" />
        </div>
        <a-table
          :columns="columnWiring.pluginMetadata.columns"
          class="ec-pluginMetadata-table grid-table"
          :scroll="{ x: columnWiring.pluginMetadata.scrollX }"
          :table-layout="'fixed'"
          :data-source="
            pluginMetadataSearch
              ? pluginMetadataList.filter((m) => (m.key || '').includes(pluginMetadataSearch))
              : pluginMetadataList
          "
          :loading="loading"
          :pagination="false"
          rowKey="key"
        >
          <template #headerCell="{ column, title }">
            <span
              class="th-resize-wrap"
              :class="columnWiring.pluginMetadata.wrapClass(column)"
              @mousedown="columnWiring.pluginMetadata.startColumnMove($event, column)"
            >
              <span>{{ title }}</span>
              <span
                v-if="String(column.key) !== 'index'"
                class="col-resize-handle"
                @mousedown="columnWiring.pluginMetadata.startColumnResize($event, column)"
              />
            </span>
          </template>
          <template #emptyText>
            <div class="ec-empty-guide">{{ emptyGuideText }}</div>
          </template>
          <template #bodyCell="{ column, record, index }">
            <template v-if="column.key === 'index'">
              <span class="text-muted">{{ index + 1 }}</span>
            </template>
            <template v-if="column.key === 'name'">
              <span style="font-size: 12px">{{ record.key?.split('/').pop() || '-' }}</span>
            </template>
            <template v-if="column.key === 'config'">
              <pre class="json-viewer-inline">{{ JSON.stringify(record.value, null, 2) }}</pre>
            </template>
            <template v-if="column.key === 'actions'">
              <div class="ops">
                <button class="op-btn" title="查看原始 JSON" @click="showPluginMetadataJson(record)">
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
                    <path d="M8 4l-5 8 5 8M16 4l5 8-5 8" /></svg
                  >JSON
                </button>
                <button class="op-btn" title="编辑插件元数据" @click="showPluginMetadataModal('edit', record)">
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
                    <rect x="3" y="4" width="4" height="16" rx="1" />
                    <rect x="10" y="4" width="4" height="16" rx="1" />
                    <rect x="17" y="4" width="4" height="16" rx="1" /></svg
                  >编辑
                </button>
                <button class="op-btn op-danger" title="删除插件元数据" @click="deletePluginMetadata(record)">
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
            </template>
          </template>
        </a-table>
      </div>

      <div v-show="activeTab === 'pluginList'" class="ec-pane">
        <a-table
          :columns="columnWiring.pluginList.columns"
          class="ec-pluginList-table grid-table"
          :scroll="{ x: columnWiring.pluginList.scrollX }"
          :table-layout="'fixed'"
          :data-source="pluginList"
          :loading="loading"
          :pagination="false"
          :row-key="(_record: any, index: number) => index"
        >
          <template #headerCell="{ column, title }">
            <span
              class="th-resize-wrap"
              :class="columnWiring.pluginList.wrapClass(column)"
              @mousedown="columnWiring.pluginList.startColumnMove($event, column)"
            >
              <span>{{ title }}</span>
              <span
                v-if="String(column.key) !== 'index'"
                class="col-resize-handle"
                @mousedown="columnWiring.pluginList.startColumnResize($event, column)"
              />
            </span>
          </template>
          <template #emptyText>
            <div class="ec-empty-guide">{{ emptyGuideText }}</div>
          </template>
          <template #bodyCell="{ column, record, index }">
            <template v-if="column.key === 'index'">
              <span class="text-muted">{{ index + 1 }}</span>
            </template>
            <template v-if="column.key === 'name'">
              <span style="font-size: 12px">{{ record }}</span>
            </template>
          </template>
        </a-table>
      </div>

      <div v-show="activeTab === 'streamRoutes'" class="ec-pane">
        <div class="ec-tabbar">
          <button class="btn btn-primary btn-sm stream-route-add-btn" @click="showStreamRouteModal('create')">
            添加四层代理
          </button>
          <SearchInput v-model="streamRouteSearch" placeholder="搜索四层代理..." :width="150" />
        </div>
        <a-table
          :columns="columnWiring.streamRoutes.columns"
          class="ec-streamRoutes-table grid-table"
          :scroll="{ x: columnWiring.streamRoutes.scrollX }"
          :table-layout="'fixed'"
          :data-source="
            streamRouteSearch
              ? streamRoutes.filter(
                  (r) =>
                    (r.value?.name || '').includes(streamRouteSearch) ||
                    (r.value?.id || '').includes(streamRouteSearch),
                )
              : streamRoutes
          "
          :loading="loading"
          :pagination="false"
          rowKey="key"
        >
          <template #headerCell="{ column, title }">
            <span
              class="th-resize-wrap"
              :class="columnWiring.streamRoutes.wrapClass(column)"
              @mousedown="columnWiring.streamRoutes.startColumnMove($event, column)"
            >
              <span>{{ title }}</span>
              <span
                v-if="String(column.key) !== 'index'"
                class="col-resize-handle"
                @mousedown="columnWiring.streamRoutes.startColumnResize($event, column)"
              />
            </span>
          </template>
          <template #emptyText>
            <div class="ec-empty-guide">{{ emptyGuideText }}</div>
          </template>
          <template #bodyCell="{ column, record, index }">
            <template v-if="column.key === 'index'">
              <span class="text-muted">{{ index + 1 }}</span>
            </template>
            <template v-if="column.key === 'id'">
              <span class="c-mono c-dim" :title="record.value?.id">{{ record.value?.id }}</span>
            </template>
            <template v-if="column.key === 'name'">
              {{ record.value?.name || '-' }}
            </template>
            <template v-if="column.key === 'server_port'">
              <span class="text-mono">{{ record.value?.server_port }}</span>
            </template>
            <template v-if="column.key === 'scheme'">
              {{ record.value?.upstream?.scheme || 'tcp' }}
            </template>
            <template v-if="column.key === 'server_addr'">
              {{ record.value?.server_addr || '-' }}
            </template>
            <template v-if="column.key === 'remote_addr'">
              {{ record.value?.remote_addr || '-' }}
            </template>
            <template v-if="column.key === 'sni'">
              {{ record.value?.sni || '-' }}
            </template>
            <template v-if="column.key === 'upstream_nodes'">
              <span v-if="record.value?.upstream?.nodes"
                >{{ Object.keys(record.value.upstream.nodes).length }} 个节点</span
              >
              <span v-else>-</span>
            </template>
            <template v-if="column.key === 'actions'">
              <div class="ops">
                <button class="op-btn" title="查看原始 JSON" @click="showStreamRouteJson(record)">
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
                    <path d="M8 4l-5 8 5 8M16 4l5 8-5 8" /></svg
                  >JSON
                </button>
                <button
                  class="op-btn stream-route-edit-btn"
                  title="编辑四层代理"
                  @click="showStreamRouteModal('edit', record)"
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
                    <rect x="3" y="4" width="4" height="16" rx="1" />
                    <rect x="10" y="4" width="4" height="16" rx="1" />
                    <rect x="17" y="4" width="4" height="16" rx="1" /></svg
                  >编辑
                </button>
                <button class="op-btn op-danger" title="删除四层代理" @click="deleteStreamRoute(record)">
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
            </template>
          </template>
        </a-table>
      </div>

      <div v-show="activeTab === 'ssl'" class="ec-pane">
        <div class="ec-tabbar">
          <SearchInput v-model="sslSearch" placeholder="搜索 SSL 证书..." :width="150" />
        </div>
        <a-table
          :columns="columnWiring.ssl.columns"
          class="ec-ssl-table grid-table"
          :scroll="{ x: columnWiring.ssl.scrollX }"
          :table-layout="'fixed'"
          :data-source="sslDisplay"
          :loading="loading"
          :pagination="sslPagination"
          @change="handleSslTableChange"
          size="small"
          rowKey="key"
        >
          <template #headerCell="{ column, title }">
            <span
              class="th-resize-wrap"
              :class="columnWiring.ssl.wrapClass(column)"
              @mousedown="columnWiring.ssl.startColumnMove($event, column)"
            >
              <span>{{ title }}</span>
              <span
                v-if="String(column.key) !== 'index'"
                class="col-resize-handle"
                @mousedown="columnWiring.ssl.startColumnResize($event, column)"
              />
            </span>
          </template>
          <template #emptyText>
            <div class="ec-empty-guide">{{ emptyGuideText }}</div>
          </template>
          <template #bodyCell="{ column, record, index }">
            <template v-if="column.key === 'index'">{{ index + 1 }}</template>
            <template v-if="column.key === 'name'">{{ record.value?.id || record.key?.split('/').pop() }}</template>
            <template v-if="column.key === 'snis'">{{ (record.value?.snis || []).join(', ') }}</template>
            <template v-if="column.key === 'type'">{{ record.value?.type || '-' }}</template>
            <template v-if="column.key === 'status'">{{ record.value?.status === 1 ? '启用' : '禁用' }}</template>
            <template v-if="column.key === 'actions'">
              <div class="ops">
                <button class="op-btn" title="查看原始 JSON" @click="showSslJson(record)">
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
                    <path d="M8 4l-5 8 5 8M16 4l5 8-5 8" /></svg
                  >JSON
                </button>
                <button class="op-btn op-danger" title="删除 SSL 证书" @click="deleteSslCert(record)">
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
            </template>
          </template>
        </a-table>
      </div>
    </div>

    <!-- 上游 Modal -->
    <div class="modal-overlay" :style="{ display: upstreamModalVisible ? 'flex' : 'none' }">
      <div ref="upstreamModalEl" tabindex="-1" role="dialog" aria-modal="true" class="modal">
        <div class="modal-header">
          <h2>{{ upstreamModalMode === 'create' ? '添加上游' : '编辑上游' }}</h2>
          <button class="modal-close" @click="upstreamModalVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div class="debug-note">
            <svg
              width="13"
              height="13"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8h.01M12 11v5" /></svg
            >调试模式：修改将直接写入边缘节点，绕过平台同步流程
          </div>
          <div class="form-group">
            <label class="form-label">名称</label>
            <input v-model="upstreamForm.name" class="form-input" placeholder="上游名称" />
          </div>
          <div class="form-group">
            <label class="form-label">类型</label>
            <select v-model="upstreamForm.type" class="form-input">
              <option value="roundrobin">roundrobin</option>
              <option value="chash">chash</option>
              <option value="ewma">ewma</option>
              <option value="least_conn">least_conn</option>
            </select>
          </div>
          <template v-if="upstreamForm.type === 'chash'">
            <div class="form-group">
              <label class="form-label">哈希位置</label>
              <select v-model="upstreamForm.hash_on" class="form-input">
                <option value="header">HTTP请求头</option>
                <option value="cookie">Cookie</option>
                <option value="vars">内置变量</option>
                <option value="vars_combinations">自定义变量</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Key</label>
              <input v-model="upstreamForm.key" class="form-input" placeholder="remote_addr" />
              <div class="form-hint">
                hash_on=内置变量时: remote_addr / uri / host / server_name / query_string / arg_xxx
              </div>
            </div>
          </template>
          <div class="form-group">
            <label class="form-label">节点</label>
            <div
              v-for="(node, index) in upstreamForm.nodes"
              :key="index"
              style="display: flex; gap: 8px; margin-bottom: 8px"
            >
              <input v-model="node.host" class="form-input" placeholder="127.0.0.1:1980" style="width: 200px" />
              <input
                v-model.number="node.weight"
                type="number"
                class="form-input"
                placeholder="权重"
                style="width: 100px"
              />
              <button class="btn btn-sm" style="color: var(--danger)" @click="removeNode(index)">删除</button>
            </div>
            <button class="btn btn-ghost" @click="addNode">+ 添加节点</button>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="upstreamModalVisible = false">取消</button>
          <button class="btn btn-primary" @click="handleUpstreamSubmit">
            {{ upstreamModalMode === 'create' ? '创建' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 路由 Modal -->
    <div class="modal-overlay" :style="{ display: routeModalVisible ? 'flex' : 'none' }">
      <div ref="routeModalEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>{{ routeModalMode === 'create' ? '添加路由' : '编辑路由' }}</h2>
          <button class="modal-close" @click="routeModalVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div class="debug-note">
            <svg
              width="13"
              height="13"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8h.01M12 11v5" /></svg
            >调试模式：修改将直接写入边缘节点，绕过平台同步流程
          </div>
          <div class="form-group">
            <label class="form-label">名称</label>
            <input v-model="routeForm.name" class="form-input" placeholder="路由名称" />
          </div>
          <div class="form-group">
            <label class="form-label">URI</label>
            <input v-model="routeForm.uri" class="form-input" placeholder="/api/*" />
          </div>
          <div class="form-group">
            <label class="form-label">请求方法</label>
            <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center">
              <label
                v-for="m in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS', 'CONNECT', 'TRACE']"
                :key="m"
                class="checkbox-label"
                style="font-size: 12px"
              >
                <input type="checkbox" :value="m" v-model="routeForm.methods" />
                {{ m }}
              </label>
              <a
                style="margin-left: 4px; font-size: 12px; cursor: pointer; white-space: nowrap"
                @click="toggleAllMethods"
              >
                {{ allMethodsSelected ? '取消全选' : '全选' }}
              </a>
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">域名</label>
            <input v-model="routeForm.hosts" class="form-input" placeholder="example.com,*.example.com" />
          </div>
          <div class="form-group">
            <label class="form-label">优先级</label>
            <input v-model.number="routeForm.priority" type="number" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">上游</label>
            <select v-model="routeForm.upstream_id" class="form-input">
              <option value="">请选择上游</option>
              <option v-for="u in upstreams" :key="u.value?.id || u.key" :value="u.value?.id || u.key">
                {{ u.value?.name || u.value?.id || u.key }}
              </option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">插件配置 (JSON)</label>
            <textarea
              v-model="routeForm.pluginsJson"
              class="form-input"
              :rows="4"
              placeholder='{"proxy_rewrite": {...}}'
              style="resize: vertical"
            ></textarea>
          </div>
          <div class="form-group">
            <label class="form-label">高级匹配</label>
            <label class="toggle"
              ><input
                type="checkbox"
                :checked="routeForm.advancedMatchEnabled"
                @change="routeForm.advancedMatchEnabled = !routeForm.advancedMatchEnabled" /><span
                class="toggle-slider"
              ></span
            ></label>
            <span style="margin-left: 12px; color: var(--muted); font-size: 12px">开启后配置请求匹配条件</span>
          </div>
          <div v-if="routeForm.advancedMatchEnabled" class="advanced-tab" style="margin-bottom: 12px">
            <RouteAdvancedMatch
              :enabled="routeForm.advancedMatchEnabled"
              :model-value="{ vars: routeForm.advancedMatch.vars }"
              @update:model-value="
                (val: any) => {
                  routeForm.advancedMatch.vars = val.vars || []
                }
              "
            />
          </div>
          <div
            v-else-if="routeForm.advancedMatchEnabled === false && routeForm.advancedMatch.vars.length > 0"
            style="margin-bottom: 12px"
          >
            <WarningOutlined style="color: var(--warning); margin-right: 8px" />
            <span style="color: var(--muted); font-size: 12px">高级匹配已配置，但未启用</span>
          </div>

          <div style="border-top: 1px solid var(--border); margin: 8px 0"></div>
          <div style="font-weight: 600; margin-bottom: 8px; font-size: 13px">关联插件组</div>
          <div
            v-if="pluginConfigs.length === 0"
            style="padding: 16px 0; text-align: center; color: var(--muted); font-size: 12px"
          >
            暂无插件组
          </div>
          <div v-else style="display: flex; flex-wrap: wrap; gap: 8px; max-height: 240px; overflow-y: auto">
            <div
              v-for="pg in pluginConfigs"
              :key="pg.value?.id || pg.key"
              class="plugin-config-card"
              :class="{ selected: isPluginGroupSelected(pg.value?.id || pg.key) }"
              @click="togglePluginGroup(pg)"
              style="
                width: 100%;
                border: 1px solid var(--border);
                border-radius: 6px;
                padding: 10px;
                cursor: pointer;
                transition: all 0.2s;
                background: var(--bg);
              "
            >
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px">
                <input
                  type="checkbox"
                  :checked="isPluginGroupSelected(pg.value?.id || pg.key)"
                  @click.stop="togglePluginGroup(pg)"
                  style="width: 16px; height: 16px; accent-color: var(--accent)"
                />
                <strong style="font-size: 13px; flex: 1; margin-left: 8px">{{ pg.value?.id || pg.key }}</strong>
                <span style="font-size: 11px; color: var(--muted)">v{{ pg.value?.current_version || 0 }}</span>
              </div>
              <div style="display: flex; flex-wrap: wrap; gap: 4px; margin-left: 24px">
                <a-tag
                  v-for="(_pcfg, pname) in typeof pg.value?.plugins === 'string'
                    ? JSON.parse(pg.value.plugins)
                    : pg.value?.plugins || {}"
                  :key="pname"
                  color="blue"
                  style="font-size: 11px"
                >
                  {{ pname }}
                </a-tag>
              </div>
              <div
                v-if="pg.value?.desc"
                style="font-size: 11px; color: var(--muted); margin-left: 24px; margin-top: 4px"
              >
                {{ pg.value?.desc }}
              </div>
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="routeModalVisible = false">取消</button>
          <button class="btn btn-primary" @click="handleRouteSubmit">
            {{ routeModalMode === 'create' ? '创建' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- JSON 数据 Modal -->
    <div class="modal-overlay" :style="{ display: jsonModalVisible ? 'flex' : 'none' }">
      <div ref="jsonModalEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>JSON 数据</h2>
          <button class="modal-close" @click="jsonModalVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <pre class="json-viewer">{{ jsonContent }}</pre>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="jsonModalVisible = false">关闭</button>
        </div>
      </div>
    </div>

    <!-- 四层代理 添加/编辑 Modal（直连写节点：PUT 为全量替换，故编辑以原对象为基底合并） -->
    <div class="modal-overlay" :style="{ display: streamRouteModalVisible ? 'flex' : 'none' }">
      <div ref="streamRouteModalEl" tabindex="-1" role="dialog" aria-modal="true" class="modal">
        <div class="modal-header">
          <h2>{{ streamRouteTitle }}</h2>
          <button class="modal-close" @click="streamRouteModalVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div class="debug-note">
            <svg
              width="13"
              height="13"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8h.01M12 11v5" /></svg
            >调试模式：修改将直接写入边缘节点，绕过平台同步流程
          </div>
          <div class="stream-route-hint">
            直连写入 Edge 节点，绕过平台同步流程；如需纳入平台管理，请在集群侧创建后发布。
          </div>
          <div class="form-group">
            <label class="form-label">监听端口 *</label>
            <input
              v-model.number="streamRouteForm.server_port"
              type="number"
              class="form-input"
              placeholder="如 8880"
              style="width: 200px"
            />
          </div>
          <div class="form-group">
            <label class="form-label">名称</label>
            <input v-model="streamRouteForm.name" class="form-input" placeholder="四层代理名称（可留空）" />
          </div>
          <div class="form-group">
            <label class="form-label">协议</label>
            <select v-model="streamRouteForm.protocol" class="form-input" style="width: 200px">
              <option value="TCP">TCP</option>
              <option value="UDP">UDP</option>
            </select>
            <div class="form-hint">TLS 由上游协议 tls 表达，不在此处选择</div>
          </div>
          <div class="form-group">
            <label class="form-label">上游类型</label>
            <select v-model="streamRouteForm.upstream.type" class="form-input" style="width: 200px">
              <option value="roundrobin">roundrobin</option>
              <option value="chash">chash</option>
              <option value="ewma">ewma</option>
              <option value="least_conn">least_conn</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">上游协议</label>
            <select v-model="streamRouteForm.upstream.scheme" class="form-input" style="width: 200px">
              <option value="tcp">tcp</option>
              <option value="tls">tls</option>
              <option value="udp">udp</option>
            </select>
          </div>
          <template v-if="streamRouteIsChash">
            <div class="form-group">
              <label class="form-label">哈希位置</label>
              <select v-model="streamRouteForm.upstream.hash_on" class="form-input" style="width: 200px">
                <option value="vars">内置变量</option>
                <option value="header">HTTP 请求头</option>
                <option value="cookie">Cookie</option>
                <option value="vars_combinations">自定义变量</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Key</label>
              <input v-model="streamRouteForm.upstream.key" class="form-input" placeholder="remote_addr" />
            </div>
          </template>
          <div class="form-group">
            <label class="form-label">上游节点 *</label>
            <div
              v-for="(nodeItem, index) in streamRouteForm.upstream.nodes"
              :key="index"
              style="display: flex; gap: 8px; margin-bottom: 8px"
            >
              <input v-model="nodeItem.host" class="form-input" placeholder="127.0.0.1:8111" style="width: 220px" />
              <input
                v-model.number="nodeItem.weight"
                type="number"
                class="form-input"
                placeholder="权重"
                style="width: 100px"
              />
              <button class="btn btn-sm" style="color: var(--danger)" @click="removeStreamRouteNode(index)">
                删除
              </button>
            </div>
            <button class="btn btn-ghost" @click="addStreamRouteNode">+ 添加节点</button>
          </div>
          <div class="form-group">
            <label class="form-label">SNI</label>
            <input v-model="streamRouteForm.sni" class="form-input" placeholder="TLS SNI（可留空）" />
          </div>
          <div class="form-group">
            <label class="form-label">remote_addr</label>
            <input
              v-model="streamRouteForm.remote_addr"
              class="form-input"
              placeholder="CIDR，如 10.0.0.0/8（可留空）"
            />
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" :disabled="streamRouteSubmitting" @click="streamRouteModalVisible = false">
            取消
          </button>
          <button
            class="btn btn-primary stream-route-submit-btn"
            :disabled="streamRouteSubmitting"
            @click="handleStreamRouteSubmit"
          >
            {{ streamRouteSubmitting ? '保存中…' : streamRouteModalMode === 'create' ? '创建' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 全局规则 Modal -->
    <div class="modal-overlay" :style="{ display: globalRuleModalVisible ? 'flex' : 'none' }">
      <div ref="globalRuleModalEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>{{ globalRuleModalMode === 'create' ? '添加全局规则' : '编辑全局规则' }}</h2>
          <button class="modal-close" @click="globalRuleModalVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div class="debug-note">
            <svg
              width="13"
              height="13"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8h.01M12 11v5" /></svg
            >调试模式：修改将直接写入边缘节点，绕过平台同步流程
          </div>
          <div class="form-group">
            <label class="form-label">规则ID</label>
            <input
              v-model="globalRuleForm.id"
              class="form-input"
              placeholder="如: 6001"
              :disabled="globalRuleModalMode === 'edit'"
            />
          </div>
          <div class="form-group">
            <label class="form-label">描述</label>
            <input v-model="globalRuleForm.desc" class="form-input" placeholder="规则描述" />
          </div>
          <div class="form-group">
            <label class="form-label">插件配置 (JSON)</label>
            <textarea
              v-model="globalRuleForm.pluginsJson"
              class="form-input"
              :rows="6"
              placeholder='{"plugin_name": {"option": "value"}}'
              style="resize: vertical"
            ></textarea>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="globalRuleModalVisible = false">取消</button>
          <button class="btn btn-primary" @click="handleGlobalRuleSubmit">
            {{ globalRuleModalMode === 'create' ? '创建' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 插件组 Modal -->
    <div class="modal-overlay" :style="{ display: pluginConfigModalVisible ? 'flex' : 'none' }">
      <div ref="pluginConfigModalEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>{{ pluginConfigModalMode === 'create' ? '添加插件组' : '编辑插件组' }}</h2>
          <button class="modal-close" @click="pluginConfigModalVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div class="debug-note">
            <svg
              width="13"
              height="13"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8h.01M12 11v5" /></svg
            >调试模式：修改将直接写入边缘节点，绕过平台同步流程
          </div>
          <div class="form-group">
            <label class="form-label">配置ID</label>
            <input
              v-model="pluginConfigForm.id"
              class="form-input"
              placeholder="如: 5001"
              :disabled="pluginConfigModalMode === 'edit'"
            />
          </div>
          <div class="form-group">
            <label class="form-label">描述</label>
            <input v-model="pluginConfigForm.desc" class="form-input" placeholder="配置描述" />
          </div>
          <div class="form-group">
            <label class="form-label">插件配置 (JSON)</label>
            <textarea
              v-model="pluginConfigForm.pluginsJson"
              class="form-input"
              :rows="6"
              placeholder='{"plugin_name": {"option": "value"}}'
              style="resize: vertical"
            ></textarea>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="pluginConfigModalVisible = false">取消</button>
          <button class="btn btn-primary" @click="handlePluginConfigSubmit">
            {{ pluginConfigModalMode === 'create' ? '创建' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 插件元数据 Modal -->
    <div class="modal-overlay" :style="{ display: pluginMetadataModalVisible ? 'flex' : 'none' }">
      <div ref="pluginMetadataModalEl" tabindex="-1" role="dialog" aria-modal="true" class="modal modal-wide">
        <div class="modal-header">
          <h2>{{ pluginMetadataModalMode === 'create' ? '添加插件元数据' : '编辑插件元数据' }}</h2>
          <button class="modal-close" @click="pluginMetadataModalVisible = false">&times;</button>
        </div>
        <div class="modal-body">
          <div class="debug-note">
            <svg
              width="13"
              height="13"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8h.01M12 11v5" /></svg
            >调试模式：修改将直接写入边缘节点，绕过平台同步流程
          </div>
          <div class="form-group">
            <label class="form-label">插件名称</label>
            <input
              v-model="pluginMetadataForm.name"
              class="form-input"
              placeholder="如: log_process"
              :disabled="pluginMetadataModalMode === 'edit'"
            />
          </div>
          <div class="form-group">
            <label class="form-label">配置数据 (JSON)</label>
            <textarea
              v-model="pluginMetadataForm.configJson"
              class="form-input"
              :rows="8"
              placeholder='{"option": "value"}'
              style="resize: vertical"
            ></textarea>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="pluginMetadataModalVisible = false">取消</button>
          <button class="btn btn-primary" @click="handlePluginMetadataSubmit">
            {{ pluginMetadataModalMode === 'create' ? '创建' : '保存' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, watch, onUnmounted, computed } from 'vue'
import PageStatBadges from '@/components/PageStatBadges.vue'
import {
  useColumnConfig,
  resolveOrderedColumns,
  applyColumnWidths,
  type OrderedColumnLike,
} from '@/composables/useColumnConfig'
import { useColumnDragColumns } from '@/composables/useColumnDragColumns'
import ClusterSelect from '@/components/ClusterSelect.vue'
import { message } from 'ant-design-vue'
import type { TablePaginationConfig } from 'ant-design-vue'
import { showOverlayModal } from '@/composables/useOverlayModal'
import { paginationProps } from '@/composables/usePagination'
import { PAGE_SIZE_TABLE } from '@/constants'
import { WarningOutlined } from '@ant-design/icons-vue'
import api from '@/api'
import { fetchAllApiPages } from '@/api/fullList'
import PageHeader from '@/components/PageHeader.vue'
import RouteAdvancedMatch from '@/components/RouteAdvancedMatch.vue'
import { useProgressModal } from '@/composables/useProgressModal'
import { fetchAllClusterNodes, routeLabel } from '@/composables/useClusterUtils'
import type { RelayRouteMeta } from '@/types/relay'
import {
  buildStreamRoutePayload,
  emptyStreamRouteForm,
  formFromStreamRoute,
  validateStreamRouteForm,
  type StreamRouteForm,
} from '@/utils/edgeStreamRoute'
import {
  upstreamColumns,
  routeColumns,
  pluginMetadataColumns,
  pluginListColumns,
  globalRuleColumns,
  pluginConfigColumns,
  streamRouteColumns,
  sslColumns,
} from '@/utils/edgeColumns'
import SearchInput from '@/components/SearchInput.vue'
import { useModalA11y } from '@/composables/useModalA11y'

const bannerDismissed = ref(false)

/** 资源卡 tab 定义：计数 = 各资源当前已加载数据集（edge-client-page-restyle 角标契约） */
const workbenchTabs = computed(() => [
  { key: 'upstreams', label: '上游', count: upstreams.value.length },
  { key: 'routes', label: '路由', count: routes.value.length },
  { key: 'globalRules', label: '全局规则', count: globalRules.value.length },
  { key: 'pluginConfigs', label: '插件组', count: pluginConfigs.value.length },
  { key: 'pluginMetadata', label: '插件元数据', count: pluginMetadataList.value.length },
  { key: 'pluginList', label: '插件列表', count: pluginList.value.length },
  { key: 'streamRoutes', label: '四层代理', count: streamRoutes.value.length },
  { key: 'ssl', label: 'SSL 证书', count: sslList.value.length },
])

const inputMode = ref<'cluster' | 'manual'>('cluster')

// ── 每表列拖拽接线（edge-client-page-restyle 设计页 th resizable 承诺）：
//    宽度/顺序经 useColumnConfig 按表分键持久化（与三列表页 <res>_standalone 同约定），
//    表格固定布局 + scroll.x（列宽严格生效、拖拽可靠），长内容裁剪/换行消除侵占。 ──
const EC_TABLE_DEFS: { key: string; cols: OrderedColumnLike[] }[] = [
  { key: 'upstreams', cols: upstreamColumns },
  { key: 'routes', cols: routeColumns },
  { key: 'globalRules', cols: globalRuleColumns },
  { key: 'pluginConfigs', cols: pluginConfigColumns },
  { key: 'pluginMetadata', cols: pluginMetadataColumns },
  { key: 'pluginList', cols: pluginListColumns },
  { key: 'streamRoutes', cols: streamRouteColumns },
  { key: 'ssl', cols: sslColumns },
]
const columnWiring: Record<string, any> = reactive({})
for (const def of EC_TABLE_DEFS) {
  const keys = def.cols.map((c) => String(c.key))
  const cfg = useColumnConfig({
    key: `edge_client_${def.key}`,
    defaultColumns: [...keys],
    allColumns: [...keys],
    defaultSearchVisible: true,
  })
  const ordered = computed(() => resolveOrderedColumns(def.cols, cfg.columnOrder.value))
  const wired = computed(() => applyColumnWidths(ordered.value, cfg.columnWidths.value))
  const drag = useColumnDragColumns({
    columns: () => def.cols,
    orderedKeys: () => ordered.value.map((c) => String(c.key)),
    getWidth: (k) => cfg.columnWidths.value[k],
    setColumnWidth: cfg.setColumnWidth,
    setColumnOrder: cfg.setColumnOrder,
    tableSelector: `.ec-${def.key}-table`,
    fixedKeys: ['index', 'actions'],
  })
  columnWiring[def.key] = {
    columns: wired,
    wrapClass: drag.wrapClass,
    startColumnResize: drag.startColumnResize,
    startColumnMove: drag.startColumnMove,
    resetWidths: cfg.resetWidths,
    scrollX: def.cols.reduce((a, c) => a + Number(c.width || 0), 0),
  }
}
/** 重置当前活动 Tab 表格的列宽/列序（连接条右簇入口；本页无列配置弹窗） */
function resetActiveTableWidths() {
  const def = EC_TABLE_DEFS.find((d) => d.key === activeTab.value)
  if (def) columnWiring[def.key]?.resetWidths()
}

const clusters = ref<any[]>([])
const selectedClusterId = ref<number | string>('')
const clusterNodes = ref<any[]>([])
const selectedNode = ref<string>('')
/** 集群模式查询携带的集群上下文（edge-direct-relay：集群上下文优先消解 IP 歧义）；手动模式不携带 */
const activeClusterId = computed(() =>
  inputMode.value === 'cluster' && selectedClusterId.value ? Number(selectedClusterId.value) : null,
)
const manualNode = ref('')
const activeTab = ref('upstreams')
const loading = ref(false)
const loadedNode = ref('')
const routeInfo = ref<RelayRouteMeta>({})
const currentSignal = ref<AbortSignal | undefined>(undefined)

/** 与 loadedNode 同行的路径标注，如「（经中继）」；无 route 字段时为空串（不渲染） */
const loadedNodeRouteText = computed(() => {
  const label = routeLabel(routeInfo.value.route, routeInfo.value)
  return label ? `（${label}）` : ''
})

// AbortController for cancel query
let abortController: AbortController | null = null

function cancelQuery() {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  loading.value = false
  loadedNode.value = ''
  routeInfo.value = {}
}

onUnmounted(() => {
  cancelQuery()
})

const upstreams = ref<any[]>([])
const routes = ref<any[]>([])
const globalRules = ref<any[]>([])
const pluginConfigs = ref<any[]>([])
const pluginMetadataList = ref<any[]>([])
const pluginList = ref<any[]>([])
const streamRoutes = ref<any[]>([])
const reloadingPlugins = ref(false)

/** 四层代理添加/编辑弹窗。Edge 的写入是全量替换，故编辑态保留原对象作为合并基底。 */
const streamRouteModalVisible = ref(false)
const streamRouteModalMode = ref<'create' | 'edit'>('create')
const streamRouteEditingId = ref('')
const streamRouteEditingBase = ref<unknown>(null)
const streamRouteForm = reactive<StreamRouteForm>(emptyStreamRouteForm())
const streamRouteSubmitting = ref(false)
const streamRouteIsChash = computed(() => streamRouteForm.upstream.type === 'chash')
const streamRouteTitle = computed(() => (streamRouteModalMode.value === 'create' ? '添加四层代理' : '编辑四层代理'))

const upstreamSearch = ref('')
const routeSearch = ref('')
const globalRuleSearch = ref('')
const pluginConfigSearch = ref('')
const pluginMetadataSearch = ref('')
const streamRouteSearch = ref('')
const sslList = ref<any[]>([])
const sslSearch = ref('')
// SSL 证书表分页（客户端全量数组本地切片，参照 UserList 的 page/pageSize refs + change 写回模式；
// 分页配置统一走 paginationProps 工厂，默认每页 PAGE_SIZE_TABLE）
const sslPage = ref(1)
const sslPageSize = ref(PAGE_SIZE_TABLE)
const sslFiltered = computed(() =>
  sslSearch.value
    ? sslList.value.filter(
        (s) =>
          (s.value?.id || '').includes(sslSearch.value) || (s.value?.snis || []).join(' ').includes(sslSearch.value),
      )
    : sslList.value,
)
const sslDisplay = computed(() =>
  sslFiltered.value.slice((sslPage.value - 1) * sslPageSize.value, sslPage.value * sslPageSize.value),
)
const sslPagination = computed(() =>
  paginationProps({ page: sslPage.value, pageSize: sslPageSize.value, total: sslFiltered.value.length }, '张证书'),
)

function handleSslTableChange(pagination: TablePaginationConfig): void {
  sslPage.value = pagination.current || 1
  if (pagination.pageSize) sslPageSize.value = pagination.pageSize
}

// 搜索条件变化后回到第 1 页（避免命中结果落在前几页时停在超出范围的页码）
watch(sslSearch, () => {
  sslPage.value = 1
})

const upstreamModalVisible = ref(false)
const upstreamModalMode = ref<'create' | 'edit'>('create')
const upstreamEditRecord = ref<any>(null)
const upstreamForm = reactive({
  name: '',
  type: 'roundrobin',
  nodes: [] as { host: string; weight: number }[],
  hash_on: 'vars',
  key: '',
})

watch(
  () => upstreamForm.type,
  (newType) => {
    if (newType !== 'chash') {
      upstreamForm.hash_on = 'vars'
      upstreamForm.key = ''
    }
  },
)

const routeModalVisible = ref(false)
const routeModalMode = ref<'create' | 'edit'>('create')
const routeEditRecord = ref<any>(null)
const routeForm = reactive({
  name: '',
  uri: '',
  methods: [] as string[],
  hosts: '',
  priority: 0,
  upstream_id: '',
  pluginsJson: '',
  plugin_config_ids: [] as string[],
  advancedMatchEnabled: false,
  advancedMatch: { vars: [] as [string, string, string][] },
})

const ALL_METHODS = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS', 'CONNECT', 'TRACE']
const allMethodsSelected = computed(() => ALL_METHODS.every((m) => routeForm.methods.includes(m)))
const toggleAllMethods = () => {
  routeForm.methods = allMethodsSelected.value ? [] : [...ALL_METHODS]
}

const jsonModalVisible = ref(false)
const jsonContent = ref('')

const globalRuleModalVisible = ref(false)
const globalRuleModalMode = ref<'create' | 'edit'>('create')
const globalRuleForm = reactive({
  id: '',
  desc: '',
  pluginsJson: '',
})

const pluginConfigModalVisible = ref(false)
const pluginConfigModalMode = ref<'create' | 'edit'>('create')
const pluginConfigForm = reactive({
  id: '',
  desc: '',
  pluginsJson: '',
})

const pluginMetadataModalVisible = ref(false)
const pluginMetadataModalMode = ref<'create' | 'edit'>('create')
const pluginMetadataForm = reactive({
  name: '',
  configJson: '',
})

const loadClusters = async () => {
  try {
    const res = { data: { items: await fetchAllApiPages('/clusters', {}, { label: '集群清单' }) } }
    clusters.value = res.data?.items || []
  } catch (error: any) {
    message.error('加载集群列表失败: ' + (error.response?.data?.detail || error.message))
  }
}

const onClusterChange = async () => {
  selectedNode.value = ''
  clusterNodes.value = []

  if (!selectedClusterId.value) return

  try {
    clusterNodes.value = await fetchAllClusterNodes(Number(selectedClusterId.value))
  } catch (error: any) {
    message.error('加载节点列表失败: ' + (error.response?.data?.detail || error.message))
  }
}

const onNodeChange = async () => {
  await loadAllData()
}

// 手动输入直读后不再需要 blur 中间态（保留函数空实现避免残留引用报错；模板已移除 @blur）

// 单独加载各标签页数据（edge-client-ux-review-fixes：返回成败供聚合反馈，失败不再纯静默）
const failedLabels: string[] = []

const loadUpstreams = async (ip: string, port: string): Promise<boolean> => {
  try {
    const res = await api.get(`/edge-client/nodes/${ip}/${port}/upstreams`, {
      signal: currentSignal.value,
      params: activeClusterId.value ? { cluster_id: activeClusterId.value } : undefined,
    })
    upstreams.value = res.data.upstreams || []
    routeInfo.value = { route: res.data.route, relay_via: res.data.relay_via }
    return true
  } catch (error: any) {
    if (error.name === 'CanceledError' || error.code === 'ERR_CANCELED') return false
    console.error('[DEBUG] loadUpstreams error:', error)
    failedLabels.push('上游')
    return false
  }
}

const loadRoutes = async (ip: string, port: string): Promise<boolean> => {
  try {
    const res = await api.get(`/edge-client/nodes/${ip}/${port}/routes`, {
      signal: currentSignal.value,
      params: activeClusterId.value ? { cluster_id: activeClusterId.value } : undefined,
    })
    routes.value = res.data.routes || []
    routeInfo.value = { route: res.data.route, relay_via: res.data.relay_via }
    return true
  } catch (error: any) {
    if (error.name === 'CanceledError' || error.code === 'ERR_CANCELED') return false
    console.error('[DEBUG] loadRoutes error:', error)
    failedLabels.push('路由')
    return false
  }
}

const loadGlobalRules = async (ip: string, port: string): Promise<boolean> => {
  try {
    const res = await api.get(`/edge-client/nodes/${ip}/${port}/global_rules`, {
      signal: currentSignal.value,
      params: activeClusterId.value ? { cluster_id: activeClusterId.value } : undefined,
    })
    globalRules.value = res.data.global_rules || []
    routeInfo.value = { route: res.data.route, relay_via: res.data.relay_via }
    return true
  } catch (error: any) {
    if (error.name === 'CanceledError' || error.code === 'ERR_CANCELED') return false
    console.error('[DEBUG] loadGlobalRules error:', error)
    failedLabels.push('全局规则')
    return false
  }
}

const loadPluginConfigs = async (ip: string, port: string): Promise<boolean> => {
  try {
    const res = await api.get(`/edge-client/nodes/${ip}/${port}/plugin_configs`, {
      signal: currentSignal.value,
      params: activeClusterId.value ? { cluster_id: activeClusterId.value } : undefined,
    })
    pluginConfigs.value = res.data.plugin_configs || []
    routeInfo.value = { route: res.data.route, relay_via: res.data.relay_via }
    return true
  } catch (error: any) {
    if (error.name === 'CanceledError' || error.code === 'ERR_CANCELED') return false
    console.error('[DEBUG] loadPluginConfigs error:', error)
    failedLabels.push('插件组')
    return false
  }
}

const loadPluginMetadata = async (ip: string, port: string): Promise<boolean> => {
  try {
    const res = await api.get(`/edge-client/nodes/${ip}/${port}/plugin_metadata`, {
      signal: currentSignal.value,
      params: activeClusterId.value ? { cluster_id: activeClusterId.value } : undefined,
    })
    pluginMetadataList.value = res.data.plugin_metadata || []
    routeInfo.value = { route: res.data.route, relay_via: res.data.relay_via }
    return true
  } catch (error: any) {
    if (error.name === 'CanceledError' || error.code === 'ERR_CANCELED') return false
    console.error('[DEBUG] loadPluginMetadata error:', error)
    failedLabels.push('插件元数据')
    return false
  }
}

const loadPluginList = async (ip: string, port: string): Promise<boolean> => {
  try {
    const res = await api.get(`/edge-client/nodes/${ip}/${port}/plugins/list`, {
      signal: currentSignal.value,
      params: activeClusterId.value ? { cluster_id: activeClusterId.value } : undefined,
    })
    pluginList.value = res.data.plugins || []
    routeInfo.value = { route: res.data.route, relay_via: res.data.relay_via }
    return true
  } catch (error: any) {
    console.error('[DEBUG] loadPluginList error:', error)
    failedLabels.push('插件列表')
    return false
  }
}

const loadStreamRoutes = async (ip: string, port: string): Promise<boolean> => {
  try {
    const res = await api.get(`/edge-client/nodes/${ip}/${port}/stream-routes`, {
      signal: currentSignal.value,
      params: activeClusterId.value ? { cluster_id: activeClusterId.value } : undefined,
    })
    streamRoutes.value = res.data.stream_routes || []
    routeInfo.value = { route: res.data.route, relay_via: res.data.relay_via }
    return true
  } catch (error: any) {
    if (error.name === 'CanceledError' || error.code === 'ERR_CANCELED') return false
    console.error('[DEBUG] loadStreamRoutes error:', error)
    failedLabels.push('四层代理')
    return false
  }
}

const loadSslCertificates = async (ip: string, port: string): Promise<boolean> => {
  try {
    const res = await api.get(`/edge-client/nodes/${ip}/${port}/ssl`, {
      signal: currentSignal.value,
      params: activeClusterId.value ? { cluster_id: activeClusterId.value } : undefined,
    })
    sslList.value = res.data.ssl_certificates || []
    routeInfo.value = { route: res.data.route, relay_via: res.data.relay_via }
    return true
  } catch (error: any) {
    if (error.name === 'CanceledError' || error.code === 'ERR_CANCELED') return false
    console.error('[DEBUG] loadSslCertificates error:', error)
    failedLabels.push('SSL 证书')
    return false
  }
}

const showSslJson = (record: any) => {
  jsonContent.value = JSON.stringify(record.value || record, null, 2)
  jsonModalVisible.value = true
}

const deleteSslCert = (record: any) => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) return
  const [ip, port] = node.split(':')
  const id = record.key?.split('/').pop() || record.value?.id
  showOverlayModal({
    title: '确认删除',
    content: `确定删除 SSL 证书 ${id}？此操作绕过同步流程。`,
    okText: '删除',
    okDanger: true,
    onOk: async () => {
      try {
        await api.delete(`/edge-client/nodes/${ip}/${port}/ssl/${id}`)
        message.success('已删除')
        sslList.value = sslList.value.filter((s: any) => s.key !== record.key)
      } catch (error: any) {
        message.error('删除失败: ' + (error.response?.data?.detail || error.message))
      }
    },
  })
}

// 预加载所有标签页数据（并行）
// ── IP 归属提示（edge-direct-relay 批 2：手动模式查询时反查，中性说明不阻塞）──
const ipHint = ref<{ text: string; title: string } | null>(null)
const loadIpHint = async (ip: string) => {
  try {
    const res = await api.get('/edge-client/ip-info', { params: { ip }, signal: currentSignal.value })
    const d = res.data || {}
    if (!d.clusters?.length) {
      ipHint.value = null
      return
    }
    if (d.relay_state === 'ambiguous' && d.conflict_detail) {
      ipHint.value = {
        text: `IP 歧义：${d.conflict_detail}——默认直连，可从集群下拉选择以经中继`,
        title: `该 IP 属于多个挂区域集群（${d.conflict_detail}）`,
      }
    } else {
      const c = d.clusters[0]
      const regions = d.clusters
        .map((x: any) => x.region_code)
        .filter(Boolean)
        .join('/')
      ipHint.value = {
        text: `IP 归属：集群 ${d.clusters.map((x: any) => x.cluster_name).join('、')}${regions ? `（区域 ${regions}）` : ''}`,
        title:
          d.relay_state === 'active'
            ? `该 IP 区域中继活跃（${d.relay_via || ''}）`
            : `该 IP 区域状态：${d.relay_state}`,
      }
    }
  } catch {
    ipHint.value = null
  }
}

// 节点解析（edge-client-ux-review-fixes 1.3：manual 直读输入框当前值，移除 blur 依赖）
function resolveNode(): string {
  const raw = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  return raw
}

const queryError = ref('')
const queryPartial = ref('')

// 空态三态（edge-client-ux-review-fixes 2.3）：未连接 / 连接失败 / 节点无数据
const emptyGuideText = computed(() => {
  if (queryError.value) return '节点不可达，请检查地址与端口'
  if (!loadedNode.value) return '请先选择节点后查询'
  return '该节点上无此类配置'
})

const loadAllData = async () => {
  const node = resolveNode()
  if (!node) {
    message.warning('请先选择节点')
    return
  }
  if (inputMode.value === 'manual' && !/^\d{1,3}(\.\d{1,3}){3}:\d+$/.test(node)) {
    message.warning('请输入 ip:port 格式的节点地址')
    return
  }

  const [ip, port] = node.split(':')

  // Create abort signal for this query
  abortController = new AbortController()
  currentSignal.value = abortController.signal

  loading.value = true
  queryError.value = ''
  queryPartial.value = ''
  failedLabels.length = 0

  if (inputMode.value === 'manual') void loadIpHint(ip)
  else ipHint.value = null

  try {
    const results = await Promise.all([
      loadUpstreams(ip, port),
      loadRoutes(ip, port),
      loadGlobalRules(ip, port),
      loadPluginConfigs(ip, port),
      loadPluginMetadata(ip, port),
      loadPluginList(ip, port),
      loadStreamRoutes(ip, port),
      loadSslCertificates(ip, port),
    ])
    const failedCount = failedLabels.length
    if (failedCount === 8 || results.every((r) => !r)) {
      // 全失败：不设「已连接」，清数据 + 错误横幅（edge-client-ux-review-fixes 1.1）；
      // 同时清掉上一节点残留的连接标注——旧「已连接」描述的是已被 clearAllData 清空的连接，
      // 保留它会让指示器在查询失败后继续声称「已连接」（edge-client-page-restyle bugfix）
      clearAllData()
      loadedNode.value = ''
      routeInfo.value = {}
      queryError.value = `节点不可达或端口错误（${ip}:${port}），请检查后重试`
    } else {
      loadedNode.value = `${ip}:${port}`
      if (failedCount > 0) {
        queryPartial.value = `${failedCount} 类配置获取失败：${failedLabels.join('、')}（其余已正常加载）`
      }
    }
  } finally {
    loading.value = false
  }
}

function clearAllData(): void {
  upstreams.value = []
  routes.value = []
  globalRules.value = []
  pluginConfigs.value = []
  pluginMetadataList.value = []
  pluginList.value = []
  streamRoutes.value = []
  sslList.value = []
}

// 单个标签页加载（保留用于切换标签时快速刷新）
const loadData = async () => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) return

  const [ip, port] = node.split(':')

  switch (activeTab.value) {
    case 'upstreams':
      await loadUpstreams(ip, port)
      break
    case 'routes':
      await loadRoutes(ip, port)
      break
    case 'globalRules':
      await loadGlobalRules(ip, port)
      break
    case 'pluginConfigs':
      await loadPluginConfigs(ip, port)
      break
    case 'pluginMetadata':
      await loadPluginMetadata(ip, port)
      break
    case 'pluginList':
      await loadPluginList(ip, port)
      break
    case 'streamRoutes':
      await loadStreamRoutes(ip, port)
      break
  }
}

const startQuery = async () => {
  await loadAllData()
}

const getNodeCount = (nodes: any) => {
  if (Array.isArray(nodes)) return nodes.length
  if (typeof nodes === 'object') return Object.keys(nodes).length
  return 0
}

const showUpstreamModal = (mode: 'create' | 'edit', record?: any) => {
  upstreamModalMode.value = mode
  upstreamEditRecord.value = mode === 'edit' ? record : null
  if (mode === 'edit' && record?.value) {
    upstreamForm.name = record.value.name || ''
    upstreamForm.type = record.value.type || 'roundrobin'
    upstreamForm.hash_on = record.value.hash_on || 'vars'
    upstreamForm.key = record.value.key || ''
    upstreamForm.nodes = []
    if (record.value.nodes) {
      if (Array.isArray(record.value.nodes)) {
        record.value.nodes.forEach((n: any) => {
          upstreamForm.nodes.push({ host: `${n.host}:${n.port}`, weight: n.weight || 1 })
        })
      } else {
        Object.entries(record.value.nodes).forEach(([host, weight]: [string, any]) => {
          upstreamForm.nodes.push({ host, weight })
        })
      }
    }
  } else {
    upstreamForm.name = ''
    upstreamForm.type = 'roundrobin'
    upstreamForm.hash_on = 'vars'
    upstreamForm.key = ''
    upstreamForm.nodes = [{ host: '', weight: 1 }]
  }
  upstreamModalVisible.value = true
}

const addNode = () => {
  upstreamForm.nodes.push({ host: '', weight: 1 })
}

const removeNode = (index: number) => {
  upstreamForm.nodes.splice(index, 1)
}

const handleUpstreamSubmit = async () => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) {
    message.warning('请先选择或输入节点')
    return
  }

  const [ip, port] = node.split(':')
  const nodesObj: Record<string, number> = {}
  upstreamForm.nodes.forEach((n) => {
    if (n.host) nodesObj[n.host] = n.weight
  })

  const payload: Record<string, any> = {
    type: upstreamForm.type,
    name: upstreamForm.name || undefined,
    nodes: nodesObj,
  }

  if (upstreamForm.type === 'chash') {
    payload.hash_on = upstreamForm.hash_on
    if (upstreamForm.hash_on === 'vars' && upstreamForm.key) {
      const VARS_KEY_PATTERN =
        /^((uri|server_name|server_addr|request_uri|remote_port|remote_addr|query_string|host|hostname)|arg_[0-9a-zA-Z_-]+)$/
      if (!VARS_KEY_PATTERN.test(upstreamForm.key)) {
        message.error('Key 格式无效，内置变量模式请输入 remote_addr、uri、arg_xxx 等有效变量')
        return
      }
    }
    payload.key = upstreamForm.key || undefined
  }

  const action = upstreamModalMode.value === 'create' ? '创建' : '更新'
  const progress = { percent: 0, status: 'active' as 'active' | 'success' | 'exception' }
  const { addLog, updateContent, done } = useProgressModal(
    `${action}上游: ${payload.name || upstreamForm.name}`,
    progress,
  )

  upstreamModalVisible.value = false
  addLog(`开始${action}上游: ${payload.name || upstreamForm.name}`)
  addLog(`节点数: ${upstreamForm.nodes.length}, 节点数据: ${JSON.stringify(upstreamForm.nodes)}`)
  addLog(`payload.nodes: ${JSON.stringify(nodesObj)}`)
  progress.percent = 10
  updateContent()

  await new Promise((r) => setTimeout(r, 300))

  try {
    addLog('正在构建配置...')
    progress.percent = 30
    updateContent()

    let res
    if (upstreamModalMode.value === 'create') {
      res = await api.post(`/edge-client/nodes/${ip}/${port}/upstreams`, payload)
      addLog('上游已创建')
    } else {
      const upstreamId = upstreamEditRecord.value?.value?.id
      if (!upstreamId) {
        addLog('错误: 无法获取上游 ID')
        progress.percent = 100
        progress.status = 'exception'
        updateContent()
        done()
        return
      }
      res = await api.put(`/edge-client/nodes/${ip}/${port}/upstreams/${upstreamId}`, payload)
      addLog('上游已更新')
    }

    progress.percent = 70
    addLog(`节点: ${ip}:${port}`)
    if (res?.data) {
      addLog(`响应: ${JSON.stringify(res.data).substring(0, 800)}`)
    }
    progress.percent = 100
    progress.status = 'success'
    addLog('')
    addLog(`✅ ${action}成功`)
    updateContent()
    done()
    await loadData()
  } catch (error: any) {
    const errMsg = error.response?.data?.detail || error.message || '未知错误'
    progress.percent = 100
    progress.status = 'exception'
    addLog('')
    addLog(`❌ ${action}失败: ${errMsg}`)
    updateContent()
    done()
  }
}

const showUpstreamJson = (record: any) => {
  jsonContent.value = JSON.stringify(record, null, 2)
  jsonModalVisible.value = true
}

const deleteUpstream = (record: any) => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) return

  const [ip, port] = node.split(':')
  const upstreamId = record.value?.id

  showOverlayModal({
    title: '确认删除',
    content: `确定删除上游 ${record.value?.name || upstreamId}？此操作绕过同步流程。`,
    okText: '删除',
    okDanger: true,
    onOk: async () => {
      try {
        await api.delete(`/edge-client/nodes/${ip}/${port}/upstreams/${upstreamId}`)
        message.success('删除成功')
        await loadData()
      } catch (error: any) {
        message.error('删除失败: ' + (error.response?.data?.detail || error.message))
      }
    },
  })
}

const showRouteModal = (mode: 'create' | 'edit', record?: any) => {
  routeModalMode.value = mode
  routeEditRecord.value = mode === 'edit' ? record : null
  if (mode === 'edit' && record?.value) {
    routeForm.name = record.value.name || ''
    routeForm.uri = record.value.uri || record.value.uris?.[0] || ''
    routeForm.methods = record.value.methods || []
    routeForm.hosts = record.value.hosts?.join(', ') || ''
    routeForm.priority = record.value.priority || 0
    routeForm.upstream_id = record.value.upstream_id || ''
    routeForm.pluginsJson = record.value.plugins ? JSON.stringify(record.value.plugins, null, 2) : ''
    routeForm.plugin_config_ids = record.value.plugin_config_ids ? [...record.value.plugin_config_ids] : []
    const existingVars = record.value.vars || []
    routeForm.advancedMatchEnabled = record.value.advanced_match_enabled || existingVars.length > 0
    routeForm.advancedMatch = { vars: [...existingVars] }
  } else {
    routeForm.name = ''
    routeForm.uri = ''
    routeForm.methods = []
    routeForm.hosts = ''
    routeForm.priority = 0
    routeForm.upstream_id = ''
    routeForm.pluginsJson = ''
    routeForm.plugin_config_ids = []
    routeForm.advancedMatchEnabled = false
    routeForm.advancedMatch = { vars: [] }
  }
  routeModalVisible.value = true
}

const getPluginGroupId = (pg: any) => {
  return pg.value?.id || pg.key?.split('/').pop() || pg.id
}

const isPluginGroupSelected = (edgeUuid: string) => {
  return routeForm.plugin_config_ids.indexOf(edgeUuid) !== -1
}

const togglePluginGroup = (pg: any) => {
  const edgeUuid = getPluginGroupId(pg)
  const idx = routeForm.plugin_config_ids.indexOf(edgeUuid)
  if (idx !== -1) {
    routeForm.plugin_config_ids.splice(idx, 1)
  } else {
    routeForm.plugin_config_ids.push(edgeUuid)
  }
}

const handleRouteSubmit = async () => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) {
    message.warning('请先选择或输入节点')
    return
  }

  const [ip, port] = node.split(':')

  let plugins: any = undefined
  if (routeForm.pluginsJson) {
    try {
      plugins = JSON.parse(routeForm.pluginsJson)
    } catch {
      message.error('插件配置JSON格式无效')
      return
    }
  }

  const payload: Record<string, any> = {
    name: routeForm.name || undefined,
    uri: routeForm.uri || undefined,
    methods: routeForm.methods.length ? routeForm.methods : undefined,
    hosts: routeForm.hosts ? routeForm.hosts.split(',').map((h) => h.trim()) : undefined,
    priority: routeForm.priority || 0,
    upstream_id: routeForm.upstream_id || undefined,
    plugins,
  }

  if (routeForm.plugin_config_ids.length > 0) {
    payload.plugin_config_ids = routeForm.plugin_config_ids
  }

  if (routeForm.advancedMatchEnabled) {
    payload.advanced_match_enabled = true
    if (routeForm.advancedMatch.vars.length > 0) {
      payload.vars = routeForm.advancedMatch.vars
    }
  }

  const action = routeModalMode.value === 'create' ? '创建' : '更新'
  const progress = { percent: 0, status: 'active' as 'active' | 'success' | 'exception' }
  const { addLog, updateContent, done } = useProgressModal(`${action}路由: ${payload.name || routeForm.name}`, progress)

  routeModalVisible.value = false
  addLog(`开始${action}路由: ${payload.name || routeForm.name}`)
  progress.percent = 10
  updateContent()

  await new Promise((r) => setTimeout(r, 300))

  try {
    addLog('正在构建配置...')
    progress.percent = 30
    updateContent()

    if (routeModalMode.value === 'create') {
      await api.post(`/edge-client/nodes/${ip}/${port}/routes`, payload)
      addLog('路由已创建')
    } else {
      const routeId = routeEditRecord.value?.value?.id
      if (!routeId) {
        addLog('错误: 无法获取路由 ID')
        progress.percent = 100
        progress.status = 'exception'
        updateContent()
        done()
        return
      }
      await api.put(`/edge-client/nodes/${ip}/${port}/routes/${routeId}`, payload)
      addLog('路由已更新')
    }

    progress.percent = 100
    progress.status = 'success'
    addLog('')
    addLog(`✅ ${action}成功`)
    updateContent()
    done()
    await loadData()
  } catch (error: any) {
    const errMsg = error.response?.data?.detail || error.message || '未知错误'
    progress.percent = 100
    progress.status = 'exception'
    addLog('')
    addLog(`❌ ${action}失败: ${errMsg}`)
    updateContent()
    done()
  }
}

const deleteRoute = (record: any) => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) return

  const [ip, port] = node.split(':')
  const routeId = record.value?.id

  showOverlayModal({
    title: '确认删除',
    content: `确定删除路由 ${record.value?.name || routeId}？此操作绕过同步流程。`,
    okText: '删除',
    okDanger: true,
    onOk: async () => {
      try {
        await api.delete(`/edge-client/nodes/${ip}/${port}/routes/${routeId}`)
        message.success('删除成功')
        await loadData()
      } catch (error: any) {
        message.error('删除失败: ' + (error.response?.data?.detail || error.message))
      }
    },
  })
}

const showRouteJson = (record: any) => {
  jsonContent.value = JSON.stringify(record, null, 2)
  jsonModalVisible.value = true
}

const showGlobalRuleModal = (mode: 'create' | 'edit', record?: any) => {
  globalRuleModalMode.value = mode
  if (mode === 'edit' && record?.value) {
    globalRuleForm.id = record.value.id || ''
    globalRuleForm.desc = record.value.desc || ''
    globalRuleForm.pluginsJson = record.value.plugins ? JSON.stringify(record.value.plugins, null, 2) : ''
  } else {
    globalRuleForm.id = ''
    globalRuleForm.desc = ''
    globalRuleForm.pluginsJson = ''
  }
  globalRuleModalVisible.value = true
}

const handleGlobalRuleSubmit = async () => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) {
    message.warning('请先选择或输入节点')
    return
  }

  const [ip, port] = node.split(':')
  let plugins: any = undefined
  if (globalRuleForm.pluginsJson) {
    try {
      plugins = JSON.parse(globalRuleForm.pluginsJson)
    } catch {
      message.error('插件配置JSON格式无效')
      return
    }
  }

  const payload = {
    desc: globalRuleForm.desc || undefined,
    plugins,
  }

  const action = globalRuleModalMode.value === 'create' ? '创建' : '更新'
  const progress = { percent: 0, status: 'active' as 'active' | 'success' | 'exception' }
  const { addLog, updateContent, done } = useProgressModal(`${action}全局规则: ${globalRuleForm.id}`, progress)

  globalRuleModalVisible.value = false
  addLog(`开始${action}全局规则: ${globalRuleForm.id}`)
  progress.percent = 10
  updateContent()

  await new Promise((r) => setTimeout(r, 300))

  try {
    addLog('正在构建配置...')
    progress.percent = 30
    updateContent()

    if (globalRuleModalMode.value === 'create') {
      await api.put(`/edge-client/nodes/${ip}/${port}/global_rules/${globalRuleForm.id}`, payload)
      addLog('全局规则已创建')
    } else {
      await api.patch(`/edge-client/nodes/${ip}/${port}/global_rules/${globalRuleForm.id}`, payload)
      addLog('全局规则已更新')
    }

    progress.percent = 100
    progress.status = 'success'
    addLog('')
    addLog(`✅ ${action}成功`)
    updateContent()
    done()
    await loadData()
  } catch (error: any) {
    const errMsg = error.response?.data?.detail || error.message || '未知错误'
    progress.percent = 100
    progress.status = 'exception'
    addLog('')
    addLog(`❌ ${action}失败: ${errMsg}`)
    updateContent()
    done()
  }
}

const showGlobalRuleJson = (record: any) => {
  jsonContent.value = JSON.stringify(record, null, 2)
  jsonModalVisible.value = true
}

const showPluginConfigModal = (mode: 'create' | 'edit', record?: any) => {
  pluginConfigModalMode.value = mode
  if (mode === 'edit' && record?.value) {
    pluginConfigForm.id = record.value.id || ''
    pluginConfigForm.desc = record.value.desc || ''
    pluginConfigForm.pluginsJson = record.value.plugins ? JSON.stringify(record.value.plugins, null, 2) : ''
  } else {
    pluginConfigForm.id = ''
    pluginConfigForm.desc = ''
    pluginConfigForm.pluginsJson = ''
  }
  pluginConfigModalVisible.value = true
}

const handlePluginConfigSubmit = async () => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) {
    message.warning('请先选择或输入节点')
    return
  }

  const [ip, port] = node.split(':')
  let plugins: any = undefined
  if (pluginConfigForm.pluginsJson) {
    try {
      plugins = JSON.parse(pluginConfigForm.pluginsJson)
    } catch {
      message.error('插件配置JSON格式无效')
      return
    }
  }

  const payload: any = {
    desc: pluginConfigForm.desc || undefined,
    plugins,
  }

  const action = pluginConfigModalMode.value === 'create' ? '创建' : '更新'
  const progress = { percent: 0, status: 'active' as 'active' | 'success' | 'exception' }
  const { addLog, updateContent, done } = useProgressModal(`${action}插件组: ${pluginConfigForm.id}`, progress)

  pluginConfigModalVisible.value = false
  addLog(`开始${action}插件组: ${pluginConfigForm.id}`)
  progress.percent = 10
  updateContent()

  await new Promise((r) => setTimeout(r, 300))

  try {
    addLog('正在构建配置...')
    progress.percent = 30
    updateContent()

    if (pluginConfigModalMode.value === 'create') {
      await api.put(`/edge-client/nodes/${ip}/${port}/plugin_configs/${pluginConfigForm.id}`, payload)
      addLog('插件组已创建')
    } else {
      await api.patch(`/edge-client/nodes/${ip}/${port}/plugin_configs/${pluginConfigForm.id}`, payload)
      addLog('插件组已更新')
    }

    progress.percent = 100
    progress.status = 'success'
    addLog('')
    addLog(`✅ ${action}成功`)
    updateContent()
    done()
    await loadData()
  } catch (error: any) {
    const errMsg = error.response?.data?.detail || error.message || '未知错误'
    progress.percent = 100
    progress.status = 'exception'
    addLog('')
    addLog(`❌ ${action}失败: ${errMsg}`)
    updateContent()
    done()
  }
}

const showPluginConfigJson = (record: any) => {
  jsonContent.value = JSON.stringify(record, null, 2)
  jsonModalVisible.value = true
}

const deletePluginConfig = (record: any) => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) return

  const [ip, port] = node.split(':')
  const configId = record.value?.id

  showOverlayModal({
    title: '确认删除',
    content: `确定删除插件组 ${record.value?.desc || configId}？此操作绕过同步流程。`,
    okText: '删除',
    okDanger: true,
    onOk: async () => {
      try {
        await api.delete(`/edge-client/nodes/${ip}/${port}/plugin_configs/${configId}`)
        message.success('删除成功')
        await loadData()
      } catch (error: any) {
        message.error('删除失败: ' + (error.response?.data?.detail || error.message))
      }
    },
  })
}

const showPluginMetadataModal = (mode: 'create' | 'edit', record?: any) => {
  pluginMetadataModalMode.value = mode
  if (mode === 'edit' && record?.key) {
    const pluginName = record.key?.split('/').pop() || ''
    pluginMetadataForm.name = pluginName
    pluginMetadataForm.configJson = record.value ? JSON.stringify(record.value, null, 2) : ''
  } else {
    pluginMetadataForm.name = ''
    pluginMetadataForm.configJson = ''
  }
  pluginMetadataModalVisible.value = true
}

const handlePluginMetadataSubmit = async () => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) {
    message.warning('请先选择或输入节点')
    return
  }

  const [ip, port] = node.split(':')
  let config: any = undefined
  if (pluginMetadataForm.configJson) {
    try {
      config = JSON.parse(pluginMetadataForm.configJson)
    } catch {
      message.error('配置数据JSON格式无效')
      return
    }
  }

  const action = pluginMetadataModalMode.value === 'create' ? '创建' : '更新'
  const progress = { percent: 0, status: 'active' as 'active' | 'success' | 'exception' }
  const { addLog, updateContent, done } = useProgressModal(`${action}插件元数据: ${pluginMetadataForm.name}`, progress)

  pluginMetadataModalVisible.value = false
  addLog(`开始${action}插件元数据: ${pluginMetadataForm.name}`)
  progress.percent = 10
  updateContent()

  await new Promise((r) => setTimeout(r, 300))

  try {
    addLog('正在构建配置...')
    progress.percent = 30
    updateContent()

    await api.put(`/edge-client/nodes/${ip}/${port}/plugin_metadata/${pluginMetadataForm.name}`, config || {})
    addLog(`插件元数据已${action === '创建' ? '创建' : '更新'}`)

    progress.percent = 100
    progress.status = 'success'
    addLog('')
    addLog(`✅ ${action}成功`)
    updateContent()
    done()
    await loadData()
  } catch (error: any) {
    const errMsg = error.response?.data?.detail || error.message || '未知错误'
    progress.percent = 100
    progress.status = 'exception'
    addLog('')
    addLog(`❌ ${action}失败: ${errMsg}`)
    updateContent()
    done()
  }
}

const showPluginMetadataJson = (record: any) => {
  jsonContent.value = JSON.stringify(record, null, 2)
  jsonModalVisible.value = true
}

const deletePluginMetadata = (record: any) => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) return

  const [ip, port] = node.split(':')
  const pluginName = record.key?.split('/').pop()

  showOverlayModal({
    title: '确认删除',
    content: `确定删除插件数据 ${pluginName}？此操作绕过同步流程。`,
    okText: '删除',
    okDanger: true,
    onOk: async () => {
      try {
        await api.delete(`/edge-client/nodes/${ip}/${port}/plugin_metadata/${pluginName}`)
        message.success('删除成功')
        await loadData()
      } catch (error: any) {
        message.error('删除失败: ' + (error.response?.data?.detail || error.message))
      }
    },
  })
}

const showStreamRouteJson = (record: any) => {
  jsonContent.value = JSON.stringify(record.value || record, null, 2)
  jsonModalVisible.value = true
}

/** 后端 detail 可能是字符串或 FastAPI 校验错误数组 */
function edgeErrText(error: unknown): string {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => (item as { msg?: string })?.msg || JSON.stringify(item)).join('；')
  }
  return (error as { message?: string })?.message || '未知错误'
}

const showStreamRouteModal = (mode: 'create' | 'edit', record?: any) => {
  streamRouteModalMode.value = mode
  if (mode === 'edit' && record?.value) {
    streamRouteEditingId.value = record.value.id || record.key || ''
    streamRouteEditingBase.value = record.value
    Object.assign(streamRouteForm, formFromStreamRoute(record.value))
  } else {
    streamRouteEditingId.value = ''
    streamRouteEditingBase.value = null
    Object.assign(streamRouteForm, emptyStreamRouteForm())
  }
  streamRouteModalVisible.value = true
}

const addStreamRouteNode = () => {
  streamRouteForm.upstream.nodes.push({ host: '', weight: 100 })
}

const removeStreamRouteNode = (index: number) => {
  streamRouteForm.upstream.nodes.splice(index, 1)
}

const handleStreamRouteSubmit = async () => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) {
    message.warning('请先选择或输入节点')
    return
  }
  const [ip, port] = node.split(':')

  const errors = validateStreamRouteForm(
    streamRouteForm,
    streamRoutes.value,
    streamRouteModalMode.value === 'edit' ? streamRouteEditingId.value : undefined,
  )
  if (errors.length) {
    message.warning(errors.join('；'))
    return
  }

  streamRouteSubmitting.value = true
  try {
    const payload = buildStreamRoutePayload(streamRouteForm, streamRouteEditingBase.value ?? undefined)
    if (streamRouteModalMode.value === 'create') {
      await api.post(`/edge-client/nodes/${ip}/${port}/stream-routes`, payload)
      message.success('四层代理创建成功')
    } else {
      await api.put(`/edge-client/nodes/${ip}/${port}/stream-routes/${streamRouteEditingId.value}`, payload)
      message.success('四层代理已更新')
    }
    streamRouteModalVisible.value = false
    await loadData()
  } catch (error: any) {
    message.error('保存失败: ' + edgeErrText(error))
  } finally {
    streamRouteSubmitting.value = false
  }
}

const deleteStreamRoute = (record: any) => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) return
  const [ip, port] = node.split(':')
  const routeId = record.value?.id || record.key
  showOverlayModal({
    title: '确认删除',
    content: `确定删除四层代理 ${routeId}？此操作绕过同步流程。`,
    okText: '删除',
    okDanger: true,
    onOk: async () => {
      try {
        await api.delete(`/edge-client/nodes/${ip}/${port}/stream-routes/${routeId}`)
        message.success('删除成功')
        await loadData()
      } catch (error: any) {
        message.error('删除失败: ' + (error.response?.data?.detail || error.message))
      }
    },
  })
}

const reloadPlugins = async () => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) {
    message.warning('请先选择或输入节点')
    return
  }

  const [ip, port] = node.split(':')
  reloadingPlugins.value = true
  try {
    await api.put(`/edge-client/nodes/${ip}/${port}/plugins/reload`)
    message.success('插件重新加载成功')
  } catch (error: any) {
    message.error('重新加载失败: ' + (error.response?.data?.detail || error.message))
  } finally {
    reloadingPlugins.value = false
  }
}

const deleteGlobalRule = (record: any) => {
  const node = inputMode.value === 'manual' ? manualNode.value.trim() : selectedNode.value
  if (!node) return

  const [ip, port] = node.split(':')
  const ruleId = record.value?.id

  showOverlayModal({
    title: '确认删除',
    content: `确定删除全局规则 ${record.value?.desc || ruleId}？此操作绕过同步流程。`,
    okText: '删除',
    okDanger: true,
    onOk: async () => {
      try {
        await api.delete(`/edge-client/nodes/${ip}/${port}/global_rules/${ruleId}`)
        message.success('删除成功')
        await loadData()
      } catch (error: any) {
        message.error('删除失败: ' + (error.response?.data?.detail || error.message))
      }
    },
  })
}

onMounted(async () => {
  await loadClusters()
  // Auto-select first cluster and load node list for dropdown
  if (clusters.value.length > 0) {
    selectedClusterId.value = clusters.value[0].id
    try {
      clusterNodes.value = await fetchAllClusterNodes(clusters.value[0].id)
      if (clusterNodes.value.length > 0) {
        selectedNode.value = clusterNodes.value[0].ip + ':' + clusterNodes.value[0].management_port
      }
    } catch (error: any) {
      message.error('加载节点列表失败: ' + (error.response?.data?.detail || error.message))
    }
  }
})

// Watch for cluster changes to load nodes
watch(selectedClusterId, async (newClusterId, oldClusterId) => {
  if (!newClusterId) return
  // Skip if this is the initial load (oldClusterId is undefined)
  if (oldClusterId === undefined) return
  // This fires on user manual cluster change, not on initial auto-selection
  selectedNode.value = ''
  clusterNodes.value = []
  try {
    clusterNodes.value = await fetchAllClusterNodes(Number(newClusterId))
    // Auto-select first node on user cluster change
    if (clusterNodes.value.length > 0) {
      selectedNode.value = clusterNodes.value[0].ip + ':' + clusterNodes.value[0].management_port
    }
  } catch (error: any) {
    message.error('加载节点列表失败: ' + (error.response?.data?.detail || error.message))
  }
})

// Watch for node changes to load data
watch(selectedNode, async (_newNode) => {
  // 不再自动调用查询，用户点击「查询」按钮才加载
})

/** 弹窗可访问性（modal-a11y-shell 批次 2）：Esc 只关最上层 + 焦点进/出 */
const upstreamModalEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => upstreamModalVisible.value,
  () => {
    upstreamModalVisible.value = false
  },
  upstreamModalEl,
)
const routeModalEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => routeModalVisible.value,
  () => {
    routeModalVisible.value = false
  },
  routeModalEl,
)
const jsonModalEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => jsonModalVisible.value,
  () => {
    jsonModalVisible.value = false
  },
  jsonModalEl,
)
const streamRouteModalEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => streamRouteModalVisible.value,
  () => {
    streamRouteModalVisible.value = false
  },
  streamRouteModalEl,
)
const globalRuleModalEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => globalRuleModalVisible.value,
  () => {
    globalRuleModalVisible.value = false
  },
  globalRuleModalEl,
)
const pluginConfigModalEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => pluginConfigModalVisible.value,
  () => {
    pluginConfigModalVisible.value = false
  },
  pluginConfigModalEl,
)
const pluginMetadataModalEl = ref<HTMLElement | null>(null)
useModalA11y(
  () => pluginMetadataModalVisible.value,
  () => {
    pluginMetadataModalVisible.value = false
  },
  pluginMetadataModalEl,
)
</script>

<style scoped>
/* 编辑弹窗调试模式警示（edge-client-ux-review-fixes 2.2） */
.debug-note {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 0 0 12px;
  padding: 7px 10px;
  background: oklch(85% 0.12 85 / 20%);
  border: 1px dashed oklch(70% 0.14 80 / 50%);
  border-radius: var(--radius-md);
  color: oklch(45% 0.09 70);
  font-size: 12px;
}

/* ── 四层代理添加/编辑弹窗的作用域提示 ── */
.stream-route-hint {
  margin-bottom: 14px;
  padding: 8px 12px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--muted);
  background: var(--accent-faint);
  border-left: 3px solid var(--accent-strong);
  border-radius: var(--radius-sm);
}

/* ── Filter bar (节点选择器) ── */

.text-muted {
  color: var(--muted);
}
.text-sm {
  font-size: 12px;
}

/* ── Table toolbar per tab ── */

/* ── Action button group in table rows ── */

/* ── Plugin config cards in route modal ── */
.plugin-config-card:hover {
  border-color: var(--accent) !important;
}
.edge-client .plugin-card.selected {
  border-color: var(--accent) !important;
  background: var(--accent-bg) !important;
}

/* ── JSON viewer ── */
.json-viewer {
  max-height: 500px;
  overflow: auto;
  background: #1a1b1e;
  color: #e0e0e0;
  padding: 16px;
  border-radius: var(--radius-md);
  font-size: 12px;
  font-family: var(--font-mono, var(--font-mono));
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
}

.json-viewer-inline {
  max-width: 400px;
  overflow: auto;
  font-size: 11px;
  font-family: var(--font-mono, var(--font-mono));
  background: transparent;
  color: var(--muted);
}

/* ── JSON viewer ── */
:deep(.json-viewer) {
  max-height: 500px;
  overflow: auto;
  background: #1a1b1e;
  color: #e0e0e0;
  padding: 16px;
  border-radius: var(--radius-md);
  font-size: 12px;
  font-family: var(--font-mono, var(--font-mono));
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
}

/* ── edge-client-page-restyle：调试横幅 / 连接条右簇 / 资源卡 tab 条（基准 proposal-c/edge-client.html）── */
.ec-warn {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 11px 14px;
  margin-bottom: 16px;
  background: oklch(85% 0.12 85 / 25%);
  border: 1px solid oklch(70% 0.14 80 / 55%);
  border-radius: var(--radius-lg);
}
.ec-warn svg {
  flex-shrink: 0;
  margin-top: 1px;
  color: oklch(50% 0.12 70);
}
.ec-warn b {
  font-size: 13px;
  color: oklch(45% 0.11 70);
}
.ec-warn span {
  font-size: 12px;
  color: oklch(45% 0.09 70);
}
.ec-warn .ec-close {
  margin-left: auto;
  flex-shrink: 0;
  width: 22px;
  height: 22px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  background: transparent;
  cursor: pointer;
  color: oklch(50% 0.12 70);
  font-size: 16px;
  line-height: 1;
  border-radius: var(--radius-sm);
}
.ec-warn .ec-close:hover {
  background: oklch(70% 0.14 80 / 25%);
}
.ec-tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 0 8px;
  border-bottom: 1px solid var(--border);
  overflow-x: auto;
}
.ec-tab {
  position: relative;
  padding: 11px 12px;
  line-height: 1.4;
  border: none;
  background: transparent;
  cursor: pointer;
  font-size: 13px;
  color: var(--muted);
  white-space: nowrap;
  border-radius: var(--radius-sm) var(--radius-sm) 0 0;
}
.ec-tab:hover {
  color: var(--fg);
  background: var(--bg);
}
.ec-tab.active {
  color: var(--accent);
  font-weight: 600;
}
.ec-tab.active::after {
  content: '';
  position: absolute;
  left: 10px;
  right: 10px;
  bottom: -1px;
  height: 2px;
  background: var(--accent);
  border-radius: 2px 2px 0 0;
}
.ec-tabn {
  font-size: 10.5px;
  color: oklch(50% 0.018 240 / 60%);
  margin-left: 4px;
  font-family: var(--font-mono);
}
.ec-tab.active .ec-tabn {
  color: var(--accent);
  opacity: 0.7;
}
.ec-tabbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
}
.ec-pane {
  /* tab 内容区：v-show 切换，样式占位（结构语义） */
}
.ec-conn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  color: var(--muted);
}
.ec-hint {
  font-size: 11.5px;
  color: oklch(50% 0.018 240 / 70%);
  border-bottom: 1px dashed oklch(50% 0.018 240 / 35%);
  cursor: help;
}

/* ── 列拖拽接线配套（fixed 布局 + scroll.x）：长内容裁剪替代溢出侵占；方法标签换行 ── */
.table-container :deep(.ant-table-tbody > tr > td) {
  overflow: hidden;
  text-overflow: ellipsis;
}
.methods-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.methods-tags :deep(.ant-tag) {
  margin-inline-end: 0;
}
</style>
