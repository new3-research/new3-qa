# 新三问道 · new3-qa

查折棒原话，读剧情观测，追溯每条理论。

> 文关羽和武关羽分别是谁？

文关羽指孙乾，武关羽指周仓。搜索结果能展开第 80、221 期的蓝字，回看替演镜头所对应的剧情观测，再查看 `ThreeGuan.Law` 的定义和建模范围。

## 本地启动

需要 Git 和 Python 3.9 或更高版本，仅使用标准库。

```sh
git clone --recurse-submodules https://github.com/new3-research/new3-qa.git
cd new3-qa
python3 server.py
```

打开 [本机首页](http://127.0.0.1:8765/)。可用 `--port 8766` 指定其他端口。已有工作副本先运行 `git submodule update --init --recursive`。首次启动自动建立本地 SQLite 文件，后续查询不需要联网。回看视频和打开 GitHub 需要网络连接。

## 怎样提问

| 入口 | 示例 | 结果 |
|---|---|---|
| 全部 | 唐小虎什么时候转正的？ | 常见问题摘要、蓝字和相关场景 |
| 理论 | 西凉的传送门技术 | 原话、视频、剧情依据、Lean 定义和代表定理名 |
| 人物 | 孙乾 | 称呼命中统计和人物档案 |
| 梗 | 是啊，吃什么？ | 原片台词、折棒吐槽和梗点 |
| 蓝字 | 传送门 | 解说字幕逐行匹配 |
| 白字 | 打开南城门 | 原片字幕逐行匹配 |

蓝字、白字按连续原文匹配，返回命中行数和最早 60 行。其他入口展示最多 8 个相关条目。“最早”按已收录期号和字幕行排序，二周目排在第一轮之后。关键词首见不能证明理论最初形成时间。字幕识别可能有误，请结合视频核对。

## 数据和边界

[knowledge](https://github.com/new3-research/zhebang) 锁定主知识库，递归引用字幕与梗库。当前包含 298 期、159,855 行字幕、189 条原理论、310 场观测、413 个人物和 227 条梗。[时间与行军](https://github.com/new3-research/zhebang/blob/main/observations/chronology.md)可查“陶商的行军速度是多少”“江东时间线后移几年”“诸葛亮北伐了几年”。地理问题可查“汝南在哪个州”“西川有多少郡”“小沛属不属于徐州”“武都是中立城池吗”“袁绍为什么忽近忽远”或[复核记录](https://github.com/new3-research/zhebang/blob/main/observations/geography.md)。搜“袁术为什么是东海龙王”可查看理论、剧情观测和 Lean 源码，也可在梗条目中展开跨期复用线索，按字幕命中跳回视频核对。复用线索仅表示字面匹配。白字选段包含邻近上下文。演员辨认来自折棒解说，不能用来认定剧中人物真的在不同阵营任职。

首版用 SQLite、关键词和有限的问法规则。常问摘要由项目整理，原话取自字幕。开放式提问可能只有相关材料，也可能无匹配。默认不调用外部模型。自然语言答案未执行在线 Lean 证明。可在知识库中用 Lean 4.36.0 独立复核模型与证据关联。

```sh
cd knowledge
lake build
lake env lean CheckModels.lean
lake env lean CheckObservations.lean
```

## 可选的 AI 问答

默认关闭。使用提供 OpenAI 兼容 Chat Completions 接口的服务。先从 [.env.example](.env.example) 复制一份本地 `.env`，填入自己的配置并重启 `python3 server.py`。例如使用本机已运行的兼容服务时，可以这样配置。

```dotenv
LLM_ENABLED=true
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=替换为已安装的模型名
```

远程服务使用 HTTPS，另填 `LLM_API_KEY`。服务地址需包含供应商要求的路径前缀，客户端会追加 `/chat/completions`。可单独指定 `LLM_INTENT_MODEL` 和 `LLM_ANSWER_MODEL`，均回退到 `LLM_MODEL`。环境变量优先于同名文件配置。密钥只留在后端，勿提交到仓库。

在 [本机首页](http://127.0.0.1:8765/) 勾选 AI 问答后提交问题。每次最多调用两次模型，可能产生费用。会发送本次提问、页面内最近三次成功的 AI 提问和命中的部分公开材料。清除上文、切换检索范围或刷新页面可清空追问上下文。普通检索不发送模型请求。

1. `backend/llm` 负责配置、提示词与 HTTP 调用，要求模型返回 JSON。
2. `backend/qa/pipeline.py` 用第一轮提取的实体、关键词和来源调用本地检索。没有证据就不请求第二轮。
3. 第二轮按材料写出带编号的陈述。`backend/qa/citation.py` 检查编号存在并从本地附上出处。空引用、错误编号、超时和不合规响应均回退到本地检索。
4. `POST /api/ask` 接收 JSON，例如 `{"question":"关二爷怎么老换人？","history":[]}`。返回的 `engine` 是 `ai` 或 `local`。服务只面向本机，网页请使用 127.0.0.1 地址。

引用检查仅验证出处在本次证据集中，无法证明模型对材料的解释正确。可展开引用核对原文。未配置时页面仅提供本地检索。

## 开发

- `indexer.py` 从子模块建立索引。数据变更后运行 `python3 indexer.py` 并重启服务。
- `qa.py` 处理问法、标题排序、字幕检索与替演证据筛选。
- `server.py` 提供本地网页、`GET /api/stats` 和 `GET /api/search?q=小沛&mode=全部`。仅监听本机回环地址。
- `web/` 使用原生 HTML、CSS 和 JavaScript。
- `python3 -m unittest -v` 重建索引并检查全部理论标题、示例问答、双轨隔离与缺少证据的情况。

后续拟增加更多问法评测、语义检索及受限的 Lean 规则查询。研究范围沿用原理论库，不新增世界设定。
