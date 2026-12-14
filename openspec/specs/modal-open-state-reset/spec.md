# modal-open-state-reset Specification

## Purpose

常驻挂载的弹窗/抽屉在多次打开、多次切换记录之间不残留上一次会话或上一次记录的局部 UI 状态（Tab 选中、折叠/展开态），用户每次打开看到的都是当前记录的初始视图。

## Requirements

### Requirement: 执行结果抽屉打开时回到概要 Tab

节点/自启动/中继共用的执行结果抽屉（含概要/标准输出/错误输出/命令四个 Tab）在每次打开（visible false→true）时，选中 Tab 必须复位为「概要」；「执行结果 rc≠0 且有 stderr 时自动跳转到错误输出 Tab」的既有行为保持不变。

#### Scenario: 失败任务后打开成功任务显示概要 Tab

- **WHEN** 用户查看过一次失败的任务（抽屉自动跳到「错误输出」Tab）后关闭抽屉，再打开一次成功的任务
- **THEN** 抽屉打开时选中 Tab 为「概要」，不残留上一次的「错误输出」Tab

#### Scenario: 失败任务自动跳转错误输出 Tab 保持不变

- **WHEN** 抽屉打开期间执行结果到达且 rc≠0、stderr 非空
- **THEN** 选中 Tab 自动切换为「错误输出」（既有行为不变）

### Requirement: SSL 查看抽屉换证书时复位 mTLS 折叠态

SSL 证书查看抽屉在切换查看的证书（cert prop 变化）时，mTLS 配置折叠块必须复位为收起态，与私钥/签名密钥显示态的防串钥复位同待遇。

#### Scenario: 查看证书 A 展开过 mTLS 后查看证书 B

- **WHEN** 用户查看证书 A 并展开 mTLS 折叠块，关闭后打开证书 B 的查看抽屉
- **THEN** 证书 B 的 mTLS 折叠块为收起态，不残留证书 A 会话的展开状态
