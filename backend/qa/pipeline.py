from http.client import HTTPException
from backend.llm import prompts
from backend.qa.citation import collect, validate
from qa import ask

SOURCES = ("理论", "人物", "梗", "折棒", "原片")


def retrieve(plan, question):
    sources = plan["sources"]
    entities, words = plan["entities"], plan["keywords"]
    if not all(isinstance(x, list) for x in (sources, entities, words)):
        raise ValueError()
    if not sources or any(s not in SOURCES for s in sources):
        raise ValueError()
    if any(not isinstance(w,str) or not 1<=len(w.strip())<=32 for w in entities+words):
        raise ValueError()
    docs, hits = {}, {}
    for term in dict.fromkeys([question]+(words+entities)[:6]):
        for source in dict.fromkeys(sources):
            if term == question and source in ("折棒", "原片") and len(term)>32:
                continue
            data = ask(term, source)
            for d in data["results"][:2]:
                docs.setdefault((d["kind"], d["title"]), d)
            for h in data["hits"][:4]:
                hits.setdefault(tuple(h), h)
    return list(docs.values())[:6], list(hits.values())[:16]


def answer(question, history, client):
    def fallback(reason):
        return dict(**ask(question), notice=reason, engine="local")
    if client is None:
        return fallback("AI 未配置，已使用本地检索。")
    context = dict(question=question, history=history[-3:])
    try:
        plan = client.complete("intent", prompts.INTENT, context)
        docs, hits = retrieve(plan,question)
        evidence = collect(docs,hits)
        if evidence:
            excerpts = {k:dict(label=v["label"],text=v["text"]) for k,v in evidence.items()}
            result = client.complete("answer", prompts.ANSWER, dict(**context,evidence=excerpts))
            claims = validate(result,evidence)
            if claims:
                return dict(engine="ai",claims=claims,results=docs,hits=hits)
        return fallback("没有足够的引用依据，以下为本地检索结果。")
    except (OSError, HTTPException, KeyError, IndexError, TypeError, ValueError, RecursionError):
        return fallback("模型请求失败或引用格式不合格，已切回本地检索。")
