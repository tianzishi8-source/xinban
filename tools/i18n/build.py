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
for k,v in [("{0} 分钟","{0} min"),("{0}分钟","{0} min"),("{0} 分","{0} pts"),("{0}分","{0} pts"),("{0} 小时","{0} h"),("{0} 小时 {1} 分钟","{0} h {1} min"),("{0} 秒","{0} s"),("{0} 次","{0}×"),("{0} 天","{0} days"),("{0} 颗星","{0} stars"),("{0} 星","{0} stars"),("{0} 个","{0}")]:
    pats.append(["^"+re.sub(r"\\\{(\d+)\\\}","(.+?)",re.escape(k))+"$",v])
# 长的模式先试，免得短模式抢先
pats.sort(key=lambda p:-len(p[0]))
js=open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"i18n.tpl.js")).read().replace("__DICT__",json.dumps(exact,ensure_ascii=False)).replace("__PATS__",json.dumps(pats,ensure_ascii=False))
open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"../../i18n.js"),"w").write(js)
print("exact",len(exact),"patterns",len(pats),"skipped",len(L)-len(exact)-len(pats))
