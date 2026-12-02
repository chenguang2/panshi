"""静态资源存储根（单一事实源）。

背景（fullstack-refactor-round2 批 B / BE-14）：该常量原定义在
``api/v1/cluster_static_resources.py``，被 ``services/batch_delete.py`` 以函数级
import 反向依赖路由层。现上移到服务层，路由与服务共用一处。

层级注意（AGENTS #39）：本文件位于 ``app/services/``，``dirname × 3`` = backend 根；
写 ``× 4`` 会退到仓库根（历史事故）。
"""

import os

BASE_STORAGE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "data",
    "static",
)
