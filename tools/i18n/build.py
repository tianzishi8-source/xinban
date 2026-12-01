import json,re
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"en1.py")).read());exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"en2.py")).read());exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"en3.py")).read());exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"en4.py")).read())
E.update(E2);E.update(E3);E.update(E4)
L=json.load(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"strings.json")))
exact={};pats=[]
for i,x in enumerate(L):
    if i not in E: continue
    k,v=x["k"],E[i]
    if x["pat"] and re.search(r"\{\d+\}",k):
        n=len(re.findall(r"\{\d+\}",k))
        rx="^"+re.sub(r"\\\{(\d+)\\\}","(.+?)",re.escape(k))+"$"
        pats.append([rx,v])
    else: exact[k]=v
for k,v in [("{0} 分钟","{0} min"),("{0}分钟","{0} min"),("{0} 分","{0} pts"),("{0}分","{0} pts"),("{0} 小时","{0} h"),("{0} 小时 {1} 分钟","{0} h {1} min"),("{0} 秒","{0} s"),("{0} 次","{0}×"),("{0} 天","{0} days"),("{0} 颗星","{0} stars"),("{0} 星","{0} stars"),("{0} 个","{0}"),("{0}第 {1}–{2} 关（{3}/{4}）","{0}: levels {1}–{2} ({3}/{4})"),("{0}第 {1}–{2} 关","{0}: levels {1}–{2}")]:
    pats.append(["^"+re.sub(r"\\\{(\d+)\\\}","(.+?)",re.escape(k))+"$",v])
for k,v in {"经文版本":"Bible version","心版 OnHeart":"OnHeart · Your Word on My Heart","CUV · 中文":"CUV · Chinese","界面语言":"Interface language","房间满了（每营最多 10 人）。":"Room is full (10 per team).","每次新过几关":"New levels each time","指定第几关到第几关":"Specific levels (from–to)","里，":", ","关 到 第":" to level","关（关卡编号就是闯关地图上的“第几关”）":" (numbers as shown on the level map)","指定关卡要选经文包，并填从第几关到第几关（最多 200 关）。":"For specific levels, choose a pack and fill in the range (up to 200 levels).","“每次新过几关”：从布置作业起新过的关卡才算，适合每天过几关。“指定第几关到第几关”：这几关过了就算完成，以前过的也算，适合固定范围的作业。没完成前，组员只能在这个经文包里闯关和测验。":"“New levels each time”: only levels passed after the homework is set count — good for a few levels a day. “Specific levels”: done once those levels are passed, including earlier passes — good for a fixed range. Until done, members can only play levels and tests in this pack.","要求组员在某个经文包里过关：可以每次新过几关，也可以指定第几关到第几关（以前过的也算）。经文包要从列表里选。":"Require levels in one pack: a number of new levels each time, or a specific range (earlier passes count). Choose the pack from the list.","只算新过的关卡":"New levels only","以前过的也算（累计）":"Earlier levels count too (total)","{0}一共过 {1} 关":"{0}: {1} levels in total","“只算新过的”：从布置作业起新过的关卡才算。“以前过的也算”：这个经文包里一共过了几关就算几关，适合检查以前布置过的内容做完没有。没完成前，组员只能在这个经文包里闯关和测验。":"“New levels only”: only levels passed after the homework is set count. “Earlier levels count too”: every level passed in this pack counts — good for checking earlier assignments. Until done, members can only play levels and tests in this pack.","要求组员在某个经文包里过几关。可以只算新过的，也可以把以前过的也算上（适合检查以前的作业）。经文包要从列表里选。":"Require a number of levels in one pack — new ones only, or earlier ones too (good for checking past homework). Choose the pack from the list.","关，":"levels, ","切换界面语言（中文或英文）。界面语言和经文版本分开设置。":"Switch the interface language (Chinese or English). It's separate from the Bible version.","选和合本或 ESV 英文经文。中文界面也可以背 ESV。":"Choose the CUV or the English ESV. You can use the ESV with a Chinese interface too.","切换和合本或 ESV，测验最高分按版本分开记。":"Switch CUV/ESV; best test scores are kept per version.","右上角切换界面语言，和经文版本互不影响。":"Switch the interface language at the top right; it doesn't change the Bible version."}.items(): exact[k]=v
# 长的模式先试，免得短模式抢先
pats.sort(key=lambda p:-len(p[0]))
js=open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"i18n.tpl.js")).read().replace("__DICT__",json.dumps(exact,ensure_ascii=False)).replace("__PATS__",json.dumps(pats,ensure_ascii=False))
open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"../../i18n.js"),"w").write(js)
print("exact",len(exact),"patterns",len(pats),"skipped",len(L)-len(exact)-len(pats))
