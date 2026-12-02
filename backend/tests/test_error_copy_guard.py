"""error-detail-zh D5 守卫：后端英文裸 detail 模式清零。

四类已消除的英文直出模式（2026-12-02 XL-06）逐字面禁令化。注意：
`detail=str(e)` **不在禁令内**——19 处既有用点包装的项目内 ValueError
本身是中文（合规），模式级静态判定不可行，其合规性由源头 raise 文案
保证（见变更 design 分类表 B 组）。
"""

from pathlib import Path

import pytest

APP_ROOT = Path(__file__).resolve().parents[1] / "app"

# 已消除的英文模板字面量（新增英文直出文案时此处必须同步禁令）
BANNED_MARKERS = [
    "Connection failed",  # 503 前缀（→「连接失败」）
    'detail="Not Found"',  # 404 兜底（→「接口不存在：…」）
    "Invalid type. Valid",  # metrics 参数校验（→「{参数名} 无效，可选：…」）
    "Request to {url} timed out",  # EdgeClient 超时模板
    "Failed to connect to {url}",  # EdgeClient 连接模板
    "key generation failed",  # cert_generator 私钥生成
    "CSR generation failed",  # cert_generator CSR
    "self-sign failed",  # cert_generator 自签
    "CA signing failed",  # cert_generator CA 签发
    "No openssl binary available",  # cert_generator 环境
    "does not support SM2 curve",  # cert_generator SM2 能力
]


@pytest.mark.parametrize("marker", BANNED_MARKERS)
def test_banned_english_marker_absent(marker: str):
    offenders = [
        str(p.relative_to(APP_ROOT.parent))
        for p in APP_ROOT.rglob("*.py")
        if marker in p.read_text(encoding="utf-8", errors="replace")
    ]
    assert offenders == [], f"英文模板「{marker}」仍存在于：{offenders}"
