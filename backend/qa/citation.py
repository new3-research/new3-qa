import re


def collect(docs, hits):
    evidence = {}
    seen = set()

    def add(label, text, url):
        if (text, url) in seen or not text or not url.startswith("https://"):
            return
        seen.add((text, url))
        evidence[f"E{len(evidence)+1}"] = dict(label=label, text=text[:350], url=url)

    for d in docs[:6]:
        title = d["title"]
        if "scope" in d:
            add("模型范围 · "+title, d["scope"], d["lean"])
        if "example" in d:
            stamp, text, url = d["example"]
            add(title+" · "+stamp,text,url)
        if "original" in d:
            ep, stamp, text, url = d["original"]
            add(f"原片 · {ep} {stamp}",text,url)
        for ep, stamp, text, url in d.get("quotes", [])[:10]:
            add(f"折棒 · {ep} {stamp}",text,url)
        for ep, stamp, text, url, track in d.get("reuses", [])[:6]:
            add(f"复用线索（字面匹配） · {track} · {ep} {stamp}",text,url)
        for scene in d.get("scenes", [])[:6]:
            add("观测 · "+scene["ep"]+" "+scene["stamp"],scene["note"],scene["source"])
            for text, url in scene["white"][:2]:
                add("原片 · "+scene["ep"],text,url)
    for ep, stamp, text, url, track in hits[:16]:
        add(f"{track} · {ep} {stamp}",text,url)
    return evidence


def validate(response, evidence):
    claims = response["claims"]
    if not isinstance(claims, list) or len(claims)>10:
        raise ValueError()
    output = []
    for claim in claims:
        text, refs = claim["text"], claim["refs"]
        if (not isinstance(text,str) or not text.strip() or len(text)>600 or
                re.search(r'https?://|www\.|\[E\d+\]',text,re.I) or
                not isinstance(refs,list) or not 1<=len(refs)<=8 or
                any(not isinstance(r,str) or r not in evidence for r in refs)):
            raise ValueError()
        output.append(dict(text=text, citations=[dict(id=r, **evidence[r]) for r in dict.fromkeys(refs)]))
    return output
