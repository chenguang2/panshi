// ── 分页常量 ───────────────────────────────────────────
/** 表格分页默认每页条数 */
export const PAGE_SIZE_TABLE = 20

/** 全量取数循环的单次请求批量（卡片页；**不等于数据全集**，由 fetchAllPages 逐页拉取） */
export const PAGE_SIZE_CARD_GRID = 500

/** 全量取数循环的单次请求批量（下拉/选择器；同样不等于数据全集） */
export const PAGE_SIZE_DROPDOWN = 500

/** 渲染收窄提示阈值：全量加载后条数达到该值即提示用搜索/分组收窄（与分页上限解耦）。
 *  历史上「截断提示」复用了 PAGE_SIZE_CARD_GRID，导致取全量后仍出现「仅显示前 500 个」的假文案。 */
export const RENDER_HINT_THRESHOLD = 800
