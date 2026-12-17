"""Rebuild the local search database from the pinned zhebang checkout."""
import csv
import json
import sqlite3
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
K = ROOT / "knowledge"
DB = ROOT / "new3.sqlite"


def rows(name):
    with (K / name).open(encoding="utf-8") as f:
        src = csv.reader(f, delimiter="\t")
        next(src)
        yield from src


def revision():
    return subprocess.check_output(["git", "-C", str(K), "rev-parse", "HEAD"], text=True).strip()


def build():
    rev = revision()
    tmp = DB.with_suffix(".sqlite.build")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript("""
        create table cues(ep text, line integer, stamp text, track text, body text, url text,
                          primary key(ep, line)) without rowid;
        create table docs(kind text, title text, keywords text, payload text);
        create table meta(value text);
    """)
    eps = sorted((K / "data").glob("*/context.tsv"))
    if not eps:
        raise RuntimeError("请先运行 git submodule update --init --recursive")
    for path in eps:
        con.executemany("insert into cues values (?,?,?,?,?,?)", (
            (ep, n, stamp, track, body, url)
            for n, (ep, stamp, _, track, _, body, url) in enumerate(rows(path), 2)))
    con.execute("create index times on cues(ep,stamp,track)")

    def doc(kind, title, keywords, **payload):
        con.execute("insert into docs values (?,?,?,?)",
                    (kind, title, keywords, json.dumps(payload, ensure_ascii=False)))

    base = "https://github.com/new3-research/zhebang/blob/" + rev + "/"
    quotes, scenes, aliases = defaultdict(list), defaultdict(list), defaultdict(list)
    for group, title, ep, stamp, body in rows("theories/originals.tsv"):
        url, = con.execute("select url from cues where ep=? and stamp=? and track='折棒' and body=?",
                           (ep, stamp, body)).fetchone()
        quotes[title].append([ep, stamp, body, url])
    details = defaultdict(list)
    with (K / "observations/details.tsv").open() as f:
        for row in csv.DictReader(f, delimiter="\t"):
            oid = row.pop("观测编号")
            details[oid].append({k:v for k,v in row.items() if v != "-"})
    for ref, titles, basis, note in rows("observations/events.tsv"):
        ep, span = ref.split(":")
        a, b = map(int, span.split("-"))
        stamp, url = con.execute("select stamp,url from cues where ep=? and line=?", (ep,a)).fetchone()
        white = con.execute("select body,url from cues where ep=? and line between ? and ? and track='原片' order by line",
                            (ep,a,b)).fetchall()
        source = base + f"observations/scenes.md#obs-{ep}-{a}"
        for title in titles.split("|"):
            scenes[title].append(dict(ep=ep, stamp=stamp, basis=basis, note=note, video=url,
                                      source=source, white=white, details=details[f"obs-{ep}-{a}"]))
    for title, decl, proof, scope in rows("theories/models.tsv"):
        if not quotes[title] or not scenes[title]:
            raise ValueError(title)
        doc("理论", title, "".join(q[2] for q in quotes[title]), quotes=quotes[title],
            scenes=scenes[title], scope=scope, model=decl, proof=proof,
            lean=base+"Zhebang/"+decl.split(".")[0]+".lean",
            registry=base+"Zhebang/Observations/Registry.lean")
    reuses = defaultdict(list)
    for title, ep, stamp, track, text, url in rows("memes/reuses.tsv"):
        reuses[title].append([ep, stamp, text, url, track])
    for title, keys in rows("memes/aliases.tsv"):
        aliases[title].extend(keys.split("|"))
    for title, keys, ep, wt, white, bt, blue, note, wu, bu in rows("memes/index.tsv"):
        doc("梗", title, keys+" "+" ".join(aliases[title]), answer=note,
            aliases=aliases[title], reuses=reuses[title],
            quotes=[[ep,bt,blue,bu]], original=[ep,wt,white,wu])
    for title, keys, blue, white, count, first, last, stamp, text, url, line, note in rows("people/index.tsv"):
        doc("人物", title, keys, answer=f"称呼命中 {count} 期，蓝字 {blue} 行，白字 {white} 行。"+note,
            example=[stamp,text,url], lean=base+"Zhebang/People.lean#L"+line)
    counts = dict(con.execute("select kind,count(*) from docs group by kind"))
    counts.update(scenes=len(details), episodes=len(eps), cues=con.execute("select count(*) from cues").fetchone()[0], rev=rev)
    con.execute("insert into meta values (?)", (json.dumps(counts),))
    con.commit()
    con.close()
    tmp.replace(DB)
    return counts


if __name__ == "__main__":
    print(build())
