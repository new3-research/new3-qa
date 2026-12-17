"""Deterministic local retrieval. No generated text is presented as a quotation."""
import json
import re
import sqlite3
from contextlib import closing
from indexer import DB


def clean(text):
    return re.sub(r'[\W_]', '', text.lower()).replace('500里', '五百里').replace('16字', '十六字')


def lookup(con, word, track="", second="", limit=12):
    sql = """select ep,stamp,body,url,track from cues where instr(body,?)
             and instr(body,?) and (?='' or track=?) order by ep,line limit ?"""
    return con.execute(sql, (word, second, track, track, limit)).fetchall()


def portal(con, q):
    road = '国道' in q
    first = lookup(con, '传送门', '折棒', '国道' if road else '', 1)
    if not first:
        return None, []
    ep, stamp, *_ = first[0]
    key = '“国道”和“传送门”同句' if road else '“传送门”'
    return (f'按已收录的蓝字逐行检索，{key}最早命中第 {ep} 期 {stamp[:8]}。'
            '这是关键词首见，无法据此断定理论首次成形的时间。'), first


def listeners(con):
    hits = lookup(con, '窃听角色', '折棒', limit=500)
    examples = {}
    for row in hits:
        m = re.search(r'(吴国太|曹丕|孙尚香|庞统|卞夫人|曹洪、曹休)刷新成了?(?:本次的)?窃听角色', row[2])
        if m:
            examples.setdefault(m[1], row)
    if not examples:
        return None, []
    return ('折棒明确点过名的窃听角色有'+'、'.join(examples)+'等。第 155 期还提到诸葛亮自己来听。'
            '这些是具体场景中的角色，不代表永久能力。'), list(examples.values())


# Explanations are editorial summaries, separate from original quotes and model scope.
ROUTES = [
    ('东海龙王|袁术.*龙宫|虾兵蟹将', '东海龙王袁术', '第 029 期陶谦说“东面的袁术”，折棒反问徐州东边不就是海吗，于是把袁术称作东海龙王。第 031 期说他驻扎在东海龙宫，第 033 期又说他有可能派虾兵蟹将接管徐州。'),
    ('文关羽|武关羽', '文关羽孙乾、武关羽周仓', '文关羽指孙乾，武关羽指周仓。折棒把关羽替身镜头里的两张熟面孔叫作关羽的两大化身。'),
    ('唐小虎', '唐小虎转正与兼职', '第 153 期，折棒认出这次唐小虎演的是被点名的蒋钦，所以说他“转正”了。之后他还在其他镜头里兼职。'),
    ('十六字兵法|曹氏兵法|曹操.*兵法|elo', '曹氏十六字兵法（ELO机制）', '胜兵必骄，骄兵必败，败兵必哀，哀兵必胜。折棒在第 66 期用这十六个字概括曹操的兵法。'),
    ('孙乾.*(打工|兼职|戏份|工作|饰演|演过)', '孙乾跨阵营打工', '折棒在曹、孙、刘三方的镜头里都认出了“孙乾”。这里说的打工包括替演黄忠、魏延和客串东吴伏兵，不能据此给剧情中的孙乾算任职次数。'),
    ('小沛', '小沛环徐州运动', '第 43 期说起徐州北大门，却又有打开南城门的台词。折棒在第 44 期猜小沛是绕徐州转的卫星。现有记录不能预测今天的方位。'),
    ('荀彧.*(忠|反|横跳|身份)', '荀彧忠臣反贼横跳', '折棒用身份牌变色形容荀彧的立场变化。第 37 期既有谋划迎天子，也有察觉曹操失言，第 209 期又说他定格为汉室忠臣。'),
    ('五百里|行军速度|行军记录', '曹操普通部队日行五百里', '第 37 期原片报一天一夜走了五百多里；第 108 期折棒回顾曹操普通部队能日行五百里。前者是一次行程，后者是解说给出的速度。'),
    ('无尽资源|荆益连携', '荆益连携与无尽资源', '折棒在第 231 期修订说法，必须同时持有荆州和益州。只剩益州时无法触发。模型仅把两州齐备列为必要条件。'),
    ('三人会谈|规避窃听|避免.*窃听', '三人会谈规避窃听', '司马懿让静姝不必回避，二人密谈变为三人会谈。折棒说这样就不会另刷窃听者，仍不能排除其他泄密途径。'),
    ('窃听|偷听', '二人密谋触发窃听', '折棒把两个人密谈时总有人凑巧在旁边听见的情节，归纳成了窃听机制。'),
    ('传送门|新三国道', '新三国道与传送门', '折棒把反复出现的道路镜头和异常迅速的跨地移动联系起来，称国道上有传送门，有些还是单向的。'),
]


def ask(question, mode="全部"):
    with closing(sqlite3.connect(DB)) as con:
        return retrieve(con, question.strip(), mode)


def retrieve(con, question, mode):
    q = clean(question)
    if not q:
        return dict(results=[], hits=[])
    term = re.sub('折棒|什么时候|第一次|首次|最早|提出|分别|是什么意思|是什么|什么意思|有哪些|多少次|出现过|为什么|怎么回事|是谁|理论|这个梗', '', q) or q
    if mode in ('原片','折棒'):
        literal = question.strip('“”「」？?')
        return dict(results=[], hits=lookup(con, literal, mode, limit=60),
                    count=con.execute("select count(*) from cues where track=? and instr(body,?)", (mode,literal)).fetchone()[0])
    target, answer, hits = '', None, []
    if mode in ('全部','理论'):
        for pattern, title, intro in ROUTES:
            if re.search(pattern, q):
                target, answer = title, intro
                break
        if '传送门' in q and re.search('第一次|首次|最早|什么时候|哪一?期', q):
            answer, hits = portal(con,q)
        elif target == '二人密谋触发窃听' and re.search('谁|哪些|人物|角色',q):
            answer, hits = listeners(con)
        elif '行军速度' in q:
            answer = '第 37 期报一天一夜五百多里，第 131 期报马腾所部日行三百里。第 108 期刘备一行昨日二十八里，今日十余里。部队和情境不同，不能套用一个固定速度。'
            hits = lookup(con, '马腾所部', '原片', '三百里', 1)
    cast = re.search(r"^(.{2,4}?)(?:是不是|是否|有没有|还|也)*(?:兼职|演|扮演|饰演|客串|替演)过(.{2,6}?)(?:吗|呢)?$",q)
    if cast and mode == '全部' and not re.search("哪些|什么|多少|谁", q):
        actor, role = cast.groups()
        for title, raw in con.execute("select title,payload from docs where kind='理论'"):
            doc = json.loads(raw)
            found = [s for s in doc["scenes"] if any(
                d.get("主体")==actor and role in d.get("内容","") and
                d.get("行为") in ("折棒辨认替演","折棒辨认出镜") and "未确认" not in d["内容"]
                for d in s["details"])]
            if found:
                doc.update(kind="理论", title=title, scenes=found,
                           answer="以下是折棒辨认演员的相关记录，不能当作角色本人的任职经历。")
                return dict(results=[doc], hits=[])
        return dict(results=[], hits=[])

    matches = []
    for kind, title, keys, raw in con.execute("select * from docs"):
        if mode not in ('全部', kind):
            continue
        name = clean(title)
        score = 0
        if name == q:
            score = 130
        elif name == term:
            score = 100
        elif len(term)>=2 and (term in name or (name in term and kind!="人物")):
            score = 70
        elif len(term)>=2 and term in clean(keys):
            score = 45
        if kind == "梗" and score < 70:
            if any(clean(alias) in q for alias in json.loads(raw).get("aliases", [])):
                score = 65
        if title == target:
            score = max(score,110)
        if score:
            matches.append((score,dict(kind=kind,title=title,**json.loads(raw))))
    matches.sort(key=lambda p:-p[0])
    results = [m for _,m in matches[:8]]
    if results and results[0]['title']==target and answer:
        results[0]['answer']=answer
    if not results and not hits and mode=='全部':
        hits=lookup(con,question.strip('“”「」？?')) or lookup(con,term)
    return dict(results=results, hits=hits)
