# Triage Labels

The skills speak in terms of five canonical triage roles. This file maps those roles to the actual label strings used in this repo's issue tracker.

| Label in mattpocock/skills | Label in our tracker | Meaning                                  |
| -------------------------- | -------------------- | ---------------------------------------- |
| `needs-triage`             | `needs-triage`       | Maintainer needs to evaluate this issue  |
| `needs-info`               | `needs-info`         | Waiting on reporter for more information |
| `ready-for-agent`          | `ready-for-agent`    | Fully specified, ready for an AFK agent  |
| `ready-for-human`          | `ready-for-human`    | Requires human implementation            |
| `wontfix`                  | `wontfix`            | Will not be actioned                     |

When a skill mentions a role (e.g. "apply the AFK-ready triage label"), use the corresponding label string from this table.

Edit the right-hand column to match whatever vocabulary you actually use.

## Wayfinder 标签

`/wayfinder` 使用的标签（本仓库初始化时已建齐）：

| Label                  | Meaning                                |
| ---------------------- | -------------------------------------- |
| `wayfinder:map`        | 地图票（一张主票，子票挂在它下面）     |
| `wayfinder:research`   | 子票类型：调研                          |
| `wayfinder:prototype`  | 子票类型：原型                          |
| `wayfinder:grilling`   | 子票类型：拷问 / 压力测试方案           |
| `wayfinder:task`       | 子票类型：普通任务                      |

以上标签名与各技能规则中的写法一致，不要改名、不要另造同义标签；除技能规则要求的标签外不额外强制任何标签。
