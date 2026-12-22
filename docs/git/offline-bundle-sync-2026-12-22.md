# 离线服务器通过 git bundle 同步最新代码记录（2026-12-22）

## 背景

目标机器：`192.168.61.22`  
仓库目录：`/root/panshi`

该机器上直接从 GitHub 执行 `git pull` / `git fetch` 会失败：

- `git ls-remote 'https://github.com/chenguang2/panshi.git'` 超时
- `git ls-remote 'git@github.com:chenguang2/panshi.git'` 超时
- `curl -I https://github.com` 能建立 TLS 连接，但请求无响应超时
- 本地旧提交为 `6010879b`，与远端历史重写后的 `main` 已分叉，无法直接快进

因此改为：从可访问最新代码的本地工作站生成完整 git bundle，通过 SSH/SCP 传到目标服务器，再在服务器上从 bundle 更新 `origin/main` 并重置工作树到最新提交。

## 操作步骤

### 1. 本地工作站生成 bundle

在本地最新仓库执行（以 `main` 分支为目标）：

```bash
cd /home/qcg/panshi
git bundle create /tmp/panshi-latest.bundle main
```

bundle 是完整历史快照（不是增量补丁），包含目标提交及其历史对象。

### 2. 传输 bundle 到目标服务器

```bash
scp /tmp/panshi-latest.bundle root@192.168.61.22:/tmp/panshi-latest.bundle
```

### 3. 目标服务器备份本地资料并验证 bundle

```bash
cd /root/panshi

# 备份旧版本仍跟踪、新版本已改为本机资产的手册截图
rm -rf /root/panshi-manual-images-backup-20261222
cp -a docs/user-manual/images /root/panshi-manual-images-backup-20261222 2>/dev/null || true

# 备份本地临时修改（本次改用整体重置，不保留工作区修改）
cp -a docs/other/prompt-2.txt /root/panshi-prompt-2.local-20261222.bak

# 验证 bundle 完整且记录完整历史
git bundle verify /tmp/panshi-latest.bundle
```

### 4. 从 bundle 更新远端跟踪引用

```bash
git fetch /tmp/panshi-latest.bundle \
  +refs/heads/main:refs/remotes/origin/main
```

这一步只是更新本地跟踪指针 `origin/main` 到 bundle 中的最新 `main` 提交，不访问 GitHub。

### 5. 对齐工作区到最新提交

```bash
git reset --hard refs/remotes/origin/main
```

本次重置到的提交：

```text
d853c118 docs(other): 记录 git 容量分析提问
```

### 6. 恢复本机手册截图资产

旧版本仓库跟踪了 `docs/user-manual/images/`，新版本已将该目录改为 `.gitignore` 本机资产；`git reset --hard` 删除相关跟踪文件后，需要把备份恢复回工作区（恢复后保持未跟踪/被忽略状态）：

```bash
if [ -d /root/panshi-manual-images-backup-20261222 ]; then
  mkdir -p docs/user-manual/images
  cp -a /root/panshi-manual-images-backup-20261222/. docs/user-manual/images/
fi
```

## 本次结果

- 最新提交：`d853c118`（`docs(other): 记录 git 容量分析提问`）
- 目标服务器 `/root/panshi` 当前代码与本地最新 `main` 一致
- 工作区仅保留原有未跟踪构建包：
  - `product/linux/panshi-kylin-arm-2026-12-16.tar.gz`
- 备份位置：
  - 手册截图：`/root/panshi-manual-images-backup-20261222`
  - 原 `prompt-2.txt`：`/root/panshi-prompt-2.local-20261222.bak`

## 验证命令

在目标服务器执行：

```bash
cd /root/panshi

git log --oneline -3
git status -sb
git rev-parse HEAD
git rev-parse refs/remotes/origin/main
```

预期：

- `HEAD` 与 `refs/remotes/origin/main` 都是同一个最新提交
- `git status` 显示 `## main...origin/main`，无已跟踪文件改动

## 注意事项

- 这是单次快照同步方案，**不解决目标机器到 GitHub 的网络连通性问题**；后续如有新提交，仍需重新生成并传输新的 bundle，或修复该机器的网络/代理。
- `git bundle create ... main` 生成的是完整历史包，文件体积较大；如果只关心最新代码且能接受历史截断，可另行评估浅包方案，但会破坏本地历史连续性。
- `git reset --hard` 会丢弃已跟踪文件的工作区修改；执行前必须备份需要保留的修改。
- bundle 中只包含 `main` 引用时，目标服务器的普通 tags 不会自动更新；本次构建只需要最新源码，未同步 tags。
- 若目标机器自身仍保留旧 `origin` URL，未来 `git pull` 仍可能因访问 GitHub 超时而失败；可继续采用本 bundle 流程，或再处理网络/远端地址问题。
