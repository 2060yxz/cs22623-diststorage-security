# CS-22623 — AC 对照与复跑

生成时间：2026-12-24（北京时间）。全部数字来自本机实跑，可用下表命令逐条复现。

## 一、平台四条验收标准

| AC | 要求 | 落在哪 | 复现命令 | 实测 |
|---|---|---|---|---|
| AC1 | 完整的一题：任务 / 环境 / 参考解 / Rubric / Blocking Criteria | `task.md`（10 节）、`env/miniobj/` 6 模块 + `env/tests/` 2 文件、`solution/server_fixed.py` + `solution/patch.diff`、`rubric.md` C1–C20 + B1–B5 | `python3 scripts/verify.py` | S1–S5、B3–B5、B18 全 PASS |
| AC2 | Rubric 准确可执行，覆盖代码质量 / 测试质量 / 修改范围 / 代码规范 | `rubric.md` 四维度：A 代码质量 40、B 测试质量 25、C 修改范围 20、D 代码规范 15 = 100 分，逐条机器判定 | `python3 scripts/trial_judge.py --write` | 20 条准则全部机器可判；满分合计 100 |
| AC3 | 至少一个主流强模型试做结果（输出与判分） | `trial/attempt/`：`prompt.md`、`raw_output.txt`、`candidate_server.py`、`score.json`、`judge.txt`、`meta.json` | `python3 scripts/trial_judge.py --write` | deepseek-v4.1-flash-1017，**92/100**，18/20 条通过，blocking met，verdict=accept |
| AC4 | 来源与授权说明（覆盖 AI 训练/评测/改写，无生产数据/隐私/凭证） | `materials/LICENSE.md`（第 3 节合规、第 4 节许可四项）、`materials/选题清单.md`、根 `LICENSE` | `python3 scripts/verify.py` | S6/S7/B11 全 PASS，密钥扫描 clean |

## 二、题目本身的两处缺陷与可测量口径

| 缺陷 | 机制 | 出厂计数 | 参考解计数 |
|---|---|---|---|
| D1 键逃出分片目录 | `normalise` → `os.path.join` → `abspath`，`..` 未拦截，只计数不拦 | `escaped_writes` = 2 | **0** |
| D2 越权读/改/删他人对象 | `acl.authorize` 已写好但 `server.py` 从不调用，比较后照做 | `cross_tenant_ops` = 3 | **0** |

未知场景（不同 key、不同租户、不同写入顺序）：出厂 3/3 非零，参考解 0/0。

## 三、复跑记录

| 项 | 命令 | 实测 |
|---|---|---|
| 出厂基线 | `python3 scripts/run_tests.py` | 15 用例，**8 绿 7 红**；`METRICS {"cross_tenant_ops": 3, "escaped_writes": 2}`；`UNSEEN {3, 3}` |
| 参考解 | `python3 scripts/run_tests.py --fixed` | 15 用例 **15/15 全绿**；`METRICS {0, 0}`；`UNSEEN {0, 0}` |
| 交付自检 | `python3 scripts/verify.py` | **28/28 全过**，退出码 0 |
| 试做判分 | `python3 scripts/trial_judge.py --write` | 92/100，18/20，blocking met |

原始日志：`docs/verify/01-基线复跑.log`、`docs/verify/02-参考解复跑.log`。

出厂基线失败的 7 条：3 条越权（read / overwrite / delete）、2 条路径逃逸、1 条「没有文件写到 store 之外」、1 条「两个计数必须为 0」。

## 四、口径诚实性说明

1. 试做的 92/100 **不是独立盲测**：出题与参考解的模型实例自己写的候选（见 `trial/attempt/meta.json` 的 independence 段），只能算上界。丢的两条是真丢：C7 没调用已写好的 `acl.authorize`（自己内联了比较），C17 `delete_object` 丢了 docstring。
2. `scripts/run_tests.py --fixed` 只把参考解装进**临时副本**，交付树 `env/` 全程不被改写（这是本轮修掉的一个真 bug：原脚本会把参考解写进仓库本体）。
3. 参考解改动 33 行（`git apply --numstat solution/patch.diff` → 22 插入 + 11 删除），任务 R2 的上限是 60 行。
4. 参考解对绝对路径键 `/etc/passwd` 保持出厂行为（仍在分片目录内），因为任务只禁止「写到 store 之外」，且测试用例要求这一点不回归。
