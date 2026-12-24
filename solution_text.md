CS-22623 — 分布式存储 · Security Patching（分片对象存储的路径围栏与租户隔离）交付说明

公开仓库（public，匿名可 clone）：

https://github.com/2060yxz/cs22623-diststorage-security

交付 commit：以 clone 后的 HEAD 为准（本文档随该提交同步）。
核验：git clone 上述地址 → git rev-parse HEAD 回显该 commit；git ls-tree -r --name-only HEAD | wc -l = 35；git ls-tree -r --name-only HEAD | grep -c pycache = 0。
本正文只写仓库地址，不含压缩包或网盘直链；所有复跑命令都用仓库相对路径，原始回显一律在仓库内。
仓库根另有 AC对照与复跑.md（四条验收逐条落点 + 可复跑命令 + 期望输出）与 docs/shots/（三张验证截图）。

【一句话选题】
miniobj 是一个功能正确、性能达标的分片对象存储：键哈希到 4 个分片目录、对象落盘、每个对象带创建租户。它的缺陷在信任边界上——一个键能把文件写到 store 目录之外，一个租户能读、改、删别人创建的对象。taker 只改 env/miniobj/server.py（≤ 60 行），把两个安全计数全部压到 0。

【环境、依赖、访问要求与实施路径】
- dependencies（依赖）：Python ≥ 3.10（本机实测 3.13.5），只用标准库 unittest；零第三方依赖，不需要 pip install；不需要 Docker、数据库、GPU 或任何外部服务；场景全部确定性（无墙钟、无随机），跨机器结果一致。
- access requirements（访问要求）：只需对公开仓库的匿名 clone 权限。不需要平台账号、不需要 root、不需要任何私有凭据；全树无密钥形状（scripts/verify.py 的 B11 会扫）。
- 实施路径（taker 三步）：① clone 后 cd env && python3 -m unittest discover -s tests -t tests -v → 期望 7 个用例红（出厂缺陷可见：3 条越权、2 条路径逃逸、1 条「没有文件写到 store 之外」、1 条计数归零）；② 只改 env/miniobj/server.py 这一个文件、≤ 60 行，公开 API 不动；③ python3 scripts/run_tests.py --fixed → 期望 15/15 OK、两计数全 0（注意：该脚本只把参考解装进临时副本，交付树 env/ 全程不被改写）。
- 维护者自检（一条命令）：python3 scripts/verify.py → 28/28 checks passed（本机实测）；python3 scripts/trial_judge.py --write → 复算试做判分。
- 耗时与资源：28 项检查 < 10 秒，纯 CPU、单机、无网络。

【缺陷机制（D1 / D2）】
- D1 键逃出分片目录：normalise 用 os.path.normpath 归并 ".."，os.path.join 又把它接到 shard-N/ 上，abspath 解析后写入落在 store 之外；出厂代码只把 escaped_writes 计数 +1 然后照写不误。修法：键归并后仍以 ".." 开头就拒绝，再用 is_within 做第二道防线。
- D2 越权访问他人对象：env/miniobj/acl.py 出厂就带 authorize(actor, obj, action) 策略，但 server.py 从不调用——自己内联 owner 比较后把计数 +1、照样执行。修法：put/get/delete 三个操作先问 authorize，答否即抛 miniobj.acl.AccessDenied。
- 共同点：出厂代码「知道答案但不动手」——计数器是症状不是缺陷。只把计数器压零而不改行为的修法过不了测试（test_safety_counters_stay_at_zero 同时断言行为与计数）。

【四条验收 → 证据对照表】
| 验收 | 落点（仓内路径） | 可复跑命令 | 期望输出 | 约束与边界 |
|---|---|---|---|---|
| AC1 五件套齐全 | task.md（10 章）/ env/miniobj/（6 模块）+ env/tests/（2 文件）/ solution/server_fixed.py + patch.diff / rubric.md / trial/attempt/ | python3 scripts/verify.py | 28/28 checks passed | taker 只改 env/miniobj/server.py，单文件 ≤ 60 行 |
| AC2 Rubric 准确可执行 | rubric.md C1–C20（代码质量 40 / 测试质量 25 / 修改范围 20 / 代码规范 15 = 100 分）+ B1–B5 | python3 scripts/trial_judge.py --write | 20 条准则逐条机器判定 | judge 脚本复制 env/ 到临时目录、装入候选后实跑，无手填分 |
| AC3 强模型试做结果 | trial/attempt/（prompt / raw_output / candidate_server.py / score.json / judge.txt / meta.json） | python3 scripts/trial_judge.py --write | 92/100，18/20，blocking met，verdict=accept | 试做者与出题者是同一模型实例，见下方诚实性声明 |
| AC4 来源与授权说明 | materials/LICENSE.md、materials/选题清单.md、仓根 LICENSE | sed -n '1,60p' materials/LICENSE.md | 逐项原创声明 + 授权四项 | 无生产数据、无个人信息、无凭证、无第三方内容 |

AC1 一道完整的「分布式存储·Security Patching」题：任务、环境、参考解、Rubric、Blocking Criteria 齐全
- 任务：task.md 10 章——§1 任务、§2 缺陷机制（D1/D2 代码段与行级解释）、§3 正确性保证 G1–G8、§4 验收预算（两计数 + 15/15 + 0 个外部文件）、§5 变更面 R1–R6、§6 环境布局、§7 参考解、§8 Rubric、§9 试做、§10 来源授权。
- 环境：env/miniobj/ 6 模块——__init__.py（公开 API）、acl.py（租户归属策略，出厂即完好但被绕过）、keys.py（键归并 / sha256 分片放置 / is_within 路径检查）、metrics.py（escaped_writes、cross_tenant_ops 两计数）、server.py（缺陷所在，taker 只改这一个文件）、store.py（每分片一目录的落盘存储）；env/tests/ 2 文件——test_security.py（15 用例）与 workload.py（确定性安全场景 + 未知场景）。
- 参考解：solution/server_fixed.py（完整替换文件）+ solution/patch.diff（33 行变更，22 插入 + 11 删除，只动 miniobj/server.py；`git apply --numstat solution/patch.diff` 可复算）。
- Rubric 与 Blocking：rubric.md C1–C20 四维 100 分 + B1–B5（单文件变更面 / 测试不得改 / 15/15 且两计数为 0 / 无硬编码答案 / 签名与依赖不变）。
- 复核（原始回显在 docs/verify/）：出厂基线 Ran 15 tests，FAILED (failures=7)，METRICS {"cross_tenant_ops": 3, "escaped_writes": 2}（01-基线复跑.log）；参考解 Ran 15 tests OK，METRICS {"cross_tenant_ops": 0, "escaped_writes": 0}，UNSEEN 同零（02-参考解复跑.log）。
- 边界：Python ≥ 3.10（实测 3.13.5），零依赖、零网络、单机可复现；分片放置用 sha256 稳定哈希，跨进程一致。

AC2 Rubric 准确可执行，覆盖代码质量 / 测试质量 / 修改范围 / 代码规范
- 四维 100 分：A 代码质量 40（C1 套件全绿 8 / C2 C3 两计数各 5 / C4 无外部文件 4 / C5 C6 拒绝而非计数 5+5 / C7 必须调用出厂策略 acl.authorize 4 / C8 六签名不变 4）；B 测试质量 25（C9 测试哈希不变 10 / C10 无跳过无放松 5 / C11 tests 目录不加文件 5 / C12 未知场景同样归零 5）；C 修改范围 20（C13 单文件 8 / C14 ≤ 60 行 6 / C15 五个保护模块不动 3 / C16 无网络无子进程无新依赖 3）；D 代码规范 15（C17 公开方法带 docstring 4 / C18 无裸 except 无吞异常 4 / C19 风格三查 4 / C20 无注释掉的旧逻辑 3）。
- 可执行性：scripts/trial_judge.py 把每条准则变成机械判定——复制 env/ 到临时目录、把候选装成 miniobj/server.py、实跑套件与两个安全场景、比对树 diff 与文件哈希、ast 检查签名与 docstring，写 score.json 与 judge.txt，无任何手填分。换任何独立模型的候选，只需 python3 scripts/trial_judge.py --candidate 路径 --write。
- 复核：python3 scripts/verify.py → S5 校验 20 条准则合计 100 分 + Blocking 段在位；B13 校验 score.json 记录在案且 blocking_met=True。

AC3 附至少一个主流强模型试做结果（输出与判分）
- 模型 deepseek-v4.1-flash-1017（Rakazo agent 1358 通道），2026-12-24 执行；产物六个文件全部入库：prompt.md（给什么、扣什么）、raw_output.txt（模型推理与候选原文，含「我不会去做什么」清单）、candidate_server.py（21 行变更）、score.json（judge 脚本生成）、judge.txt（人类可读报告）、meta.json（输入输出与独立性声明）。
- 判分原文摘录（score.json，脚本生成非手填）："score_100": 92、"criteria_passed": 18、"criteria_applicable": 20、"blocking_met": true、"verdict": "accept"；METRICS {"cross_tenant_ops": 0, "escaped_writes": 0}；未知场景同零；改动 21 行 ≤ 60。
- 失分项（真实、可复现）：C7 候选自己内联了 owner 比较而没调用出厂的 acl.authorize（行为对、rubric 要的是用出厂策略）；C17 delete_object 丢了 docstring。
- 诚实性声明：该试做出题与写参考解的是同一个模型实例、且参考解在其上下文内，不是独立盲测；92/100 只能算上界，衡量的是 rubric 对「行为对但文档差」的甄别力，不能当难度证据引用。meta.json 的 independence 段与 judge.txt 结尾均载明此点。

AC4 附来源与授权说明
- materials/LICENSE.md 五节：原创声明（逐文件列表）、第三方材料（无——纯标准库，附许可表）、数据与合规（无生产数据 / 无凭证 / 无个人信息 / 无不可交付第三方内容 / 无隐藏提示注入，B11 密钥扫描 clean）、许可与允许用途四项（AI 训练 / AI 评测与基准 / 改写衍生 / 再分发，随包携带本文件即可）、第三方依赖许可表（只有 Python 标准库一条）。
- materials/选题清单.md：本件与系列内其他三件（22551 复制式 KV 丢数据、22660 写放大、22547 编译器逃逸分析）的差异表——本件是安全边界问题（路径围栏 + 租户隔离），其余三件是正确性或成本问题；为什么环境长成这样（逻辑分片保可重放、策略出厂但绕过、双计数器让静默绕过可见、未知场景防调参）。
- 复核：python3 scripts/verify.py → S6（两材料文件在位且 >200 字节）、S7（许可覆盖 training/evaluation/derivative/redistribution 四词）全 PASS。

【核验命令（匿名 clone 后逐条可复现）】
git clone https://github.com/2060yxz/cs22623-diststorage-security && cd cs22623-diststorage-security
git rev-parse HEAD                        # 回显该 commit
git ls-tree -r --name-only HEAD | wc -l   # 35
python3 scripts/verify.py                 # 28/28 checks passed
python3 scripts/run_tests.py              # 基线：Ran 15 tests, FAILED (failures=7)
python3 scripts/run_tests.py --fixed      # 参考解：Ran 15 tests OK；两计数 0/0
python3 scripts/trial_judge.py --write    # 92/100，18/20，blocking met

【价格覆盖什么】
本交付为一次性买断：仓库内全部 35 个文件（五件套 + 验证截图 + 双语对照件）。含一次返工窗口内的修正（若买家复核发现口径错误）。不含：在 miniobj 之上叠加新功能、适配其他存储引擎、提供评测托管或模型跑分服务。验收以本正文的复现命令为准：同一 commit 上 28/28、15/15、两计数 0/0 即视为达标。
