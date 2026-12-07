# 分页策略常量（page-size-policy P1）

# 发版级硬上限：即使是误配的 features.yaml 也不能让单页超过它（防滥用 / 防内存失控）。
# 用户可请求的最大值由部署配置 `features.yaml limits.page_size_max`（缺省 500，范围 100–5000）决定，
# 由 `app.core.deps.page_size_param` 在请求期校验——不要把本常量当「用户上限」对外表达。
PAGE_SIZE_HARD_MAX = 5000

# 历史别名：早期 22 个端点用 `le=MAX_PAGE_SIZE` 静态校验。现已统一走 page_size_param，
# 保留该名仅为向后兼容（值 = 配置缺省 500），新代码不要引用。
MAX_PAGE_SIZE = 500
