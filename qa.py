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
    ('(曹操|袁术).*打.*小沛|攻.*徐州.*小沛|小沛.*(必经|先打)', '袁术与曹操攻徐州的不同前置条件', '第 048 期折棒总结，袁术攻徐州必须先打小沛，曹操攻徐州却可以绕过小沛，打袁术也可以不管徐州。'),
    ('双重罗生门|小沛.*屏障|屏障.*小沛', '徐州小沛双重罗生门', '先是小沛一失，徐州失去屏障。后来又说徐州一失，沛城也不保。折棒把两城互为屏障叫作双重罗生门。'),
    ('小沛.*(归属|属于|属不属|算不算|归谁|算徐州)', '小沛归属随位置变化', '折棒猜小沛算不算徐州的一部分，取决于它当时转到哪里。第 044 期吕布把两地分开算时，他猜小沛转回了历史上的位置。'),
    ('(黄河渡|渡口).*汝南|汝南.*(渡口|黄河渡)', '黄河渡向北八十里到汝南', '第 080 期的指路顺序是过黄河渡，向北八十里到汝南，再往前到冀州首府。'),
    ('汝南.*(哪|冀州|豫州|归属)', '汝南郡在冀州境内', '折棒第 081 期说编剧把汝南从豫州搬到了冀州，第 090 期再次明确新三的汝南在冀州境内。'),
    ('许昌.*空城', '许昌的空城技能', '第 091 期折棒猜，许昌没有守兵时，反倒不能被选作攻击目标。'),
    ('许[昌都].*(哪[个一座]?州|在哪|兖州|豫州|归属)', '许昌在兖州', '第 047、053、084、129 期都确认了这项设定。折棒区分了用作对照的豫州和剧中采用的兖州。'),
    ('徐州.*(结合体|兖州和豫州)', '徐州是兖州和豫州的结合体', '折棒第 029 期另猜陶谦的徐州可能是兖州与豫州的结合体。这与东海龙王说是不同的解释。'),
    ('西川.*(郡|首播版)', '西川十二郡与首播版五十四郡', '第 101 期画面说十二郡。第 102 期折棒回看首播版，说那版是五十四郡。五十四州是他用来比较的原著说法。'),
    ('当阳.*(三郡|冀州|归|属于)', '当阳三郡从陶谦手中归入冀州', '陶谦质问韩馥霸占当阳三郡。折棒回看首播版，猜测当阳可能从那时起归了冀州。'),
    ('同名城|一城.*(全州|一州)|一座城.*州', '每州都有同名城，攻下一城全州投降', '第 032 期折棒说每州有一座同名城，打下这座城，其他城池和兵马就一起转换阵营。'),
    ('街亭.*(忽近忽远|多远|里路|三百里|300里)', '街亭忽近忽远', '第 263 期台词说此处离街亭至少三百多里。折棒说街亭忽近忽远，未给出同一起点的另一组里程。'),
    ('潼关.*(在哪|方位|渭水|长安)|左冯翊.*高陵', '潼关在长安西北、渭水北岸', '按第 186 期折棒对剧中地图的描述，潼关在长安西北、渭水北岸。'),
    ('马超.*渭水.*岸', '马超在渭水北岸等曹操', '折棒按曹操北进迎敌的台词，判断马超在渭水北岸等他渡河。'),
    ('关羽.*(天下无敌|荆襄.*无敌)|天上人间.*无敌', '荆襄天上人间克制天下无敌', '刘备说关羽天下无敌，也把荆襄叫作天上人间。折棒拿这两句话开玩笑，关羽到了天上人间就不再无敌了。'),
    ('苟安.*(成都|国道|粮道)', '苟安返成都的粮道必经新三国道', '折棒猜这条粮道经过国道，因此能在传送点遇到魏使。'),
    ('西凉.*许昌.*(几天|多久|时间|速度)', '西凉到许昌的三种耗时', '折棒对照了首播版的二十天和后来版本的好几天，又说开传送门一天都不用。'),
    ('许昌.*荆襄.*(多久|天|速度)', '许昌至荆襄五天', '第 096 期曹军预计从许昌进军荆襄需要五天。'),
    ('搬山|芒砀山.*(挪|移|跑到|徐州|三十多里)', '曹操搬山秘术', '第 072 期折棒先问是刘备、张飞瞬移，还是曹操把芒砀山搬来了。第 073 期回顾时采用后一种解释，说曹操把原在长安和洛阳之间的山搬到了徐州。'),
    ('芒砀山|长安到洛阳.*经过', '芒砀山在长安与洛阳之间', '第 036 期荀彧说从长安到洛阳必须经过芒砀山。第 037 期折棒按剧中说法把山放在长安与洛阳之间、洛阳以西。第 073 期又用曹操搬山解释它后来为何出现在徐州。'),
    ('袁绍.*忽近忽远|袁绍.*沿途邀集', '袁绍忽近忽远', '第 067 期评价袁绍时出现了“忽近忽远”。折棒后来把它当成位置变化的能力，重看第七期又用它解释袁绍怎么能沿途邀集各地诸侯。'),
    ('武都.*中立|中立城池', '武都是中立城池', '蜀军还在攻城，司马懿又命孙礼攻下武都。折棒据此猜武都可能中立，两道军情本身不能确定归属。'),
    ('汉中.*(多大|十二郡|12郡|雍凉|接壤|关中|范围)', '汉中十二郡囊括雍凉关中', '军报说汉中有十二郡。折棒用扩大的汉中解释渭河边的战斗，猜测其范围涵盖雍凉、关中，甚至与中原接壤。'),
    ('中原.*(多大|在哪|范围)|天下.*中原', '全天下都在中原', '徐州被称为中原第一雄关，襄阳被称为中原重镇，东吴又说夷陵是我中原最后一道屏障。折棒重看时干脆把全天下都算进了中原。'),
    ('张飞.*(无敌|方圆|三百里|300里)|古城.*(三百里|300里)', '张飞古城三百里无敌领域', '折棒把方圆三百里理解成以古城为圆心、三百里为半径，圈内无人敢惹张飞。'),
    ('夷陵.*投影|关隘投影', '夷陵关隘投影拼接', '折棒猜陆逊借来各地关隘的投影，拼出夷陵的山脉。'),
    ('夷陵.*结界|陆逊.*空间结界', '夷陵两千里空间结界', '折棒认为蜀军看似走了很远，实际没离开原地，要先打穿结界才能到建业。'),
    ('郿坞|堳坞|巴陵.*传送|新野.*襄阳|洞庭湖.*鄱阳湖', '各地传送门与巴陵往返', '折棒用传送门调侃多段行程。鲁肃去巴陵明确提到往返，其他片段不能一律当成双向通行。'),
    ('樊城.*(传送门|迁)|传送门.*樊城', '荆州核心传送门迁到樊城', '第 233 期折棒反问荆州的门是否迁到了樊城，调侃屯兵一处就能伺机取江东或汉中。'),
    ('马腾.*(落点|传送门)|传送门.*落点', '马腾传送门落点偏离许昌', '折棒猜马腾的传送门落在许昌城外，所以还得行军。'),
    ('长安.*传送门|解锁.*长安|传送门.*长安', '推进到固定地点解锁长安传送门', '第 259 期折棒猜测推进到某个地点就能解锁通往长安的传送门，这里没有指明触发地点。'),
    ('国道.*窃听|传送点.*窃听', '国道传送点批量刷新窃听角色', '第 191 期折棒把庞统等人的出现解释成借国道传送点一次刷新多个窃听角色。'),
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
        if target == '新三国道与传送门' and '传送门' in q and re.search('第一次|首次|最早|什么时候|哪一?期', q):
            answer, hits = portal(con,q)
        elif target == '二人密谋触发窃听' and re.search('谁|哪些|人物|角色',q):
            answer, hits = listeners(con)
        elif '行军速度' in q and target == '曹操普通部队日行五百里':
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
        if "芒砀山" in q and title in ("曹操搬山秘术", "芒砀山在长安与洛阳之间"):
            score = max(score, 60)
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
