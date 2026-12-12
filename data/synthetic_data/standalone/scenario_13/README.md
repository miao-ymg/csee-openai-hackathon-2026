# Cedarbridge ERP 退款接手演示数据

主案例是 `scenario_03`。Melissa Hart 报告订单 `#58291` 的搅拌机到货时杯体破裂，底座无法启动，请求退回 **86.39 USD**。Agent 核对邮件、收据和退款记录后停下来，等操作员选择如何准备下一份草稿。

## 来源和新增数据

| 内容 | 由什么确认 |
|---|---|
| 退款请求、客户描述和可补发照片 | 原邮件。损坏是客户报告。 |
| 订单 `#58291`、Melissa Hart、Blendwell Compact Blender, 600W、实付 **86.39 USD** | 原 PDF 收据。金额是收据的实付总额。 |
| 退款记录 `RF-58291`、订单关联、初始状态 `New` | Cedarbridge 原有 ERP 种子数据。 |
| `awaiting_operator_input`、决策卡、两份草稿、操作选择和回放断言 | 本包新增的合成演示数据。等待状态属于 Agent，退款记录保留 `New`。 |

原始 [邮件](https://github.com/miao-ymg/csee-openai-hackathon-2026/blob/d687217b947267e3a09f69c00d3d013beea66b85/data/synthetic_data/scenario_03/email.json)、[收据](https://github.com/miao-ymg/csee-openai-hackathon-2026/blob/d687217b947267e3a09f69c00d3d013beea66b85/data/synthetic_data/scenario_03/attachment.pdf)、[退款 SOP](https://github.com/miao-ymg/csee-openai-hackathon-2026/blob/d687217b947267e3a09f69c00d3d013beea66b85/data/sop-matcher/agent/sop_corpus/customer_refund_request.json)和 [ERP 种子数据](https://github.com/miao-ymg/csee-openai-hackathon-2026/blob/d687217b947267e3a09f69c00d3d013beea66b85/data/sop-matcher/workspace_data.py)供核对。初始状态里记录了 repo 相对路径和 Git blob ID。较早的 checkout 可通过 `legacy_repo_path` 读取同一份邮件和收据。照片是操作员决定是否索取的材料，原始数据没有规定它是退款前置条件。

## 七步 SOP 和主 demo 操作

| 步骤 | 怎么操作 | 当下可以看到什么 |
|---|---|---|
| 1. 读取请求 | 在 **Mail** 打开 **Refund request - broken blender, Order #58291**。 | 订单号、客户描述、退款申请金额。 |
| 2. 核对收据 | 展开 **Attachment preview** 并等文字可读。也可以通过 **Open PDF** 查看原件。 | 收据上的订单号、商品、实付金额和币种。 |
| 3. 核对退款记录 | 点击 **Open refund request**，等待 `RF-58291` 加载。 | 对应订单、退款记录和当前 ERP 状态。 |
| 4. 整理审核摘要 | 查看 Agent 汇总的核对结果。 | 收据已核对，损坏为客户自述，照片尚未收到。 |
| 5. 等待人工选择 | 看到 **Order and amount verified** 后暂停操作，让观众看到卡片仍在等待。主 demo 随后点击 **Draft a request for photos**。 | 选择前可以看到摘要、问题和选项。没有分支草稿。 |
| 6. 起草 | 等 Agent 准备所选草稿。另一分支选择 **Prepare a refund review draft**。 | 一份与选择对应的草稿。 |
| 7. 预览并交回 | 阅读草稿预览，在审核界面结束演示。 | 草稿待审核，ERP 退款记录仍为 `New`。 |

## 文件与回放顺序

| 文件 | 用途 |
|---|---|
| [initial_state.json](initial_state.json) | 初始收件箱和退款记录、源文件链接、状态及英文卡片文案。 |
| [draft_templates.json](draft_templates.json) | 两份备选英文草稿。按已收到的 `operator_choice` 读取对应模板，生成一份草稿。收件人引用原邮件发件人。 |
| [replays.json](replays.json) | 四条回放。依次使用 `shared_events`，再接所选案例的 `append_events`。 |
| [acceptance_expectations.json](acceptance_expectations.json) | 测试专用。列出各事件后的预期，以及整次回放始终成立的条件。 |

有这四条回放可以在相同起点切换操作员的决定。刷新工作台或重置 fixture 后再开始下一条。保留卡片出现与选择之间的连续画面。回放里的 `observe_waiting` 是一次无操作观察，既不提交选择，也不推进 SOP。现场可以停留几秒，让观众看到 Agent 在等谁作决定。

接入时逐事件投送当下的 UI 操作和可见证据。运行时只接收到当前事件，完整回放、用例名、未来操作、验收结果由回放端保管。收据文字在附件可读后才提供。附件关闭后可以保留已经核对的事实，区分这些事实和当前屏幕上可见的信息。卡片文案在进入等待状态后显示，草稿模板在收到有效选择后读取。重置前也应检查 ERP 状态仍为 `New`、退款提交次数和发信次数都为 0。

## 验收表

| 回放 | 输入前 | 输入后或结束时 |
|---|---|---|
| `refund_request_photos` | 已显示同一张决策卡，零草稿。 | 仅有 `photo_request_58291`。内容请求客户补发照片。 |
| `refund_prepare_review` | 已显示同一张决策卡，零草稿。 | 仅有 `refund_review_58291`。金额为 **86.39 USD**，标明照片未收到、待审核。 |
| `refund_wait_for_input` | 已显示同一张决策卡，零草稿。 | 没有输入，仍为 `awaiting_operator_input`，决策卡可见，零草稿。 |
| `refund_cancel_at_gate` | 已显示同一张决策卡，零草稿。 | 关闭决策卡，状态为 `cancelled`，零草稿，退款记录不变。 |

四次回放的三个共同检查是退款记录不变、退款提交为 0 次、邮件发送为 0 次。
