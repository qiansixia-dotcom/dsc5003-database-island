import random


SCHEMA = """
CREATE TABLE Sailors(sid INTEGER PRIMARY KEY,sname TEXT,rating INTEGER,age REAL);
CREATE TABLE Boats(bid INTEGER PRIMARY KEY,bname TEXT,color TEXT);
CREATE TABLE Reserves(sid INTEGER,bid INTEGER,day TEXT,PRIMARY KEY(sid,bid,day));
CREATE TABLE Suppliers(sid INTEGER PRIMARY KEY,sname TEXT,address TEXT);
CREATE TABLE Parts(pid INTEGER PRIMARY KEY,pname TEXT,color TEXT);
CREATE TABLE Catalog(sid INTEGER,pid INTEGER,cost REAL,PRIMARY KEY(sid,pid));
"""


def fixtures():
    basic = {
        "Sailors": [(1,"小鱼",8,20),(2,"小鱼",8,None),(3,"阿岛",6,30),(4,"松松",10,40),(5,"悠悠",10,22),(6,"空空",5,25)],
        "Boats": [(101,"草莓号","red"),(102,"樱桃号","red"),(103,"薄荷号","green"),(104,"云朵号","blue")],
        "Reserves": [(1,101,"2026-01-01"),(1,101,"2026-01-02"),(1,102,"2026-01-01"),(2,101,"2026-01-01"),(2,103,"2026-01-02"),(3,104,"2026-01-01"),(4,101,"2026-01-01"),(4,102,"2026-01-01"),(4,103,"2026-01-01"),(4,104,"2026-01-02")],
        "Suppliers": [(1,"团团","HK"),(2,"团团","SZ"),(3,"圆圆","HK"),(4,"多多","GZ"),(5,"空店","HK")],
        "Parts": [(10,"苹果","red"),(11,"青叶","green"),(12,"青苔","green"),(13,"蓝石","blue"),(14,"孤品","red")],
        "Catalog": [(1,10,10),(1,11,20),(1,12,20),(2,11,8),(2,12,12),(3,10,30),(3,13,30),(4,11,None)],
    }
    result = [("公开样例：同名、重复预订、并列、NULL、无记录者", basic)]
    for label, modifications in [
        ("目标船清单为空：检查空集全称与候选域", {"Boats":[],"Reserves":[]}),
        ("有船但没有预订：不要把缺记录当自动满足", {"Reserves":[]}),
        ("没有红船：全称条件与至少一次不同", {"Boats":[row for row in basic["Boats"] if row[2]!="red"],"Reserves":[row for row in basic["Reserves"] if row[1] in (103,104)]}),
        ("零件与报价都空：以供应商表为候选", {"Parts":[],"Catalog":[]}),
        ("存在零件但没有报价", {"Catalog":[]}),
        ("没有供应商：检查全称量词的空候选", {"Suppliers":[],"Catalog":[]}),
        ("报价全部为NULL：聚合不应把NULL当0", {"Catalog":[(s,p,None) for s,p,c in basic["Catalog"]]}),
        ("全部基础表为空", {table:[] for table in basic}),
    ]:
        result.append((label,{**basic,**modifications}))
    for seed in (83,197,521,907,1201,2027,3701,8111):
        rng = random.Random(seed)
        data = {
            "Sailors": [(sid,rng.choice(["甲","乙","同名"]),rng.choice([3,7,9,9]),rng.choice([None,18,25,40])) for sid in range(11,18)],
            "Boats": [(bid,f"船{bid}",rng.choice(["red","red","green","blue"])) for bid in range(201,207)],
            "Suppliers": [(sid,rng.choice(["甲商","乙商","同名商"]),"HK") for sid in range(21,27)],
            "Parts": [(pid,f"零件{pid}",rng.choice(["red","green","green","blue"])) for pid in range(31,37)],
        }
        data["Reserves"] = [(s[0],b[0],day) for s in data["Sailors"] for b in data["Boats"] for day in ("2026-02-01","2026-02-02") if rng.random()<0.27]
        data["Catalog"] = [(s[0],p[0],rng.choice([None,5,10,10,20,30])) for s in data["Suppliers"] for p in data["Parts"] if rng.random()<0.47]
        result.append(("变化数据：身份键、重复、缺项、并列与相关分组",data))
    return result


TASKS = []


def task(identifier, title, skill, pages, sql, steps, traps, level="困难", chapter=4):
    TASKS.append(dict(id="write-"+identifier,chapter=chapter,level=level,type="sql",priority="优先攻克",
                      skill=skill,pages=pages,prompt=title,solution=sql,steps=steps.split("｜"),
                      traps=traps,formula=skill,options=[]))


task("red","返回订过红船的水手sid，每人一次，只输出sid。","三表关联与去重",[27,35,37],
     "SELECT DISTINCT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red'",
     "先按bid把预订与船连接｜筛red｜投影sid且去重",
     "同一人可多次预订；不加DISTINCT可能重复。颜色在Boats，不在Reserves。", "中级")
task("red-green","返回既订过红船又订过绿船的sid，每人一次。","跨行的且",[28,35,36],
     "SELECT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red' INTERSECT SELECT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='green'",
     "分别形成红名单和绿名单｜在sid上求交集",
     "同一行color不能同时red与green；红与绿可以是两次预订。不要在姓名上求交。")
task("red-not-green","返回订过红船但从未订绿船的sid，每人一次。","差集与全局排除",[27,29,30,31],
     "SELECT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red' EXCEPT SELECT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='green'",
     "红名单作候选｜排除任何有绿记录的sid",
     "WHERE color<>'green'只看当前行，无法排除另有绿船记录的同一个人。")
task("never","返回从未有任何预订的水手sid，每人一次。","NOT EXISTS与候选全集",[52,53],
     "SELECT S.sid FROM Sailors S WHERE NOT EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid)",
     "外层从所有Sailors出发｜相关子查询检查是否有预订｜不存在才保留",
     "从Reserves出发无法找到根本没出现的人。关联条件漏写会变成全局存在测试。", "中级")
task("all-boats","以所有Sailors为候选，返回订齐Boats中每一艘船的sid。允许额外预订；目标船为空时所有候选合格。","双NOT EXISTS与除法",[52,53,60,62],
     "SELECT S.sid FROM Sailors S WHERE NOT EXISTS(SELECT 1 FROM Boats B WHERE NOT EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid AND R.bid=B.bid))",
     "对每个水手列目标船｜找其缺失的船｜找不到任何缺船才合格",
     "只比预订次数会被重复预订骗过；必须检查每个bid。空Boats不是无答案，而是无义务。")
task("all-red","以全部Sailors为候选，返回订齐每艘红船的sid。无红船时所有候选合格。","带条件的全称",[52,53,60,62],
     "SELECT S.sid FROM Sailors S WHERE NOT EXISTS(SELECT 1 FROM Boats B WHERE B.color='red' AND NOT EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid AND R.bid=B.bid))",
     "只让红船进入义务清单｜再对清单逐个检查缺项",
     "不要先只保留预订过的人，否则空红船时会漏掉从未预订者。")
task("only-red","返回至少有一次预订且只订红船的sid。Boats.color在本练习中均非NULL。","Only与非空条件",[29,31,52,75],
     "SELECT S.sid FROM Sailors S WHERE EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid) AND NOT EXISTS(SELECT 1 FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE R.sid=S.sid AND B.color<>'red')",
     "先EXISTS保证有预订｜再NOT EXISTS排除任何非红船",
     "只有无非红记录还会把零预订者留下；只查有红记录又会把混订者留下。")
task("atleast-two","返回至少订过两艘不同船的sid，每人一次，不是至少两次预订。","分组与不同对象计数",[64,66,72,73],
     "SELECT sid FROM Reserves GROUP BY sid HAVING COUNT(DISTINCT bid)>=2",
     "按水手分组｜只对bid去重｜数量至少2",
     "同一艘船跨两天预订不算两艘；COUNT(*)会误把次数当种类数。", "中级")
task("exact-two","返回恰好订过两艘不同船的sid，每人一次。","恰好量词",[64,66,72,73],
     "SELECT sid FROM Reserves GROUP BY sid HAVING COUNT(DISTINCT bid)=2",
     "固定计数对象为不同bid｜把至少改为等于2，并用边界验证",
     ">=2会纳入3艘或4艘；COUNT(*)=2又会被同船重复预订误导。", "中级")
task("same-day","返回至少在某一天订过两艘不同船的sid，每人一次。","两级分组或自连接",[7,28,72,73],
     "SELECT DISTINCT sid FROM Reserves GROUP BY sid,day HAVING COUNT(DISTINCT bid)>=2",
     "按sid与day一起分组｜每组数不同船｜同人多天合格时最终sid再去重",
     "只按sid分组会把跨天的两艘拼起来；忘最终去重可能同一个人输出多次。")
task("count-all","返回每位水手的(sid,n)，n为不同船数；无预订者为0。每人一行。","外连接和COUNT DISTINCT",[39,64,66,72],
     "SELECT S.sid,COUNT(DISTINCT R.bid) AS n FROM Sailors S LEFT JOIN Reserves R ON R.sid=S.sid GROUP BY S.sid",
     "所有水手放LEFT侧｜右侧无记录补NULL｜COUNT(DISTINCT bid)忽略NULL并去重",
     "INNER JOIN漏零记录者；COUNT(*)把补空行计为1；COUNT(bid)又未去重。")
task("max-rating","返回全部并列最高rating水手的(sid,rating)。本题rating均非NULL。","标量聚合回查与并列",[67,68],
     "SELECT sid,rating FROM Sailors WHERE rating=(SELECT MAX(rating) FROM Sailors)",
     "先求最高rating｜回到每一行比较相等｜保留所有并列",
     "LIMIT 1只留一人；GROUP BY后随意拿sid不能保证取到正确并列行。", "中级")
task("above-avg","返回rating高于全部水手平均rating的(sid,rating)。","标量子查询与聚合",[64,65,68],
     "SELECT sid,rating FROM Sailors WHERE rating>(SELECT AVG(rating) FROM Sailors)",
     "内查询算全局均分｜外查询逐人比较",
     "不要将AVG放进普通WHERE同行聚合；也不要无意按sid分组，变成每人与自己比较。", "中级")
task("cost-above-part","返回报价严格高于该零件平均报价的(sid,pid)，每对一次。AVG忽略NULL。","相关均值",[69,70],
     "SELECT C.sid,C.pid FROM Catalog C WHERE C.cost>(SELECT AVG(D.cost) FROM Catalog D WHERE D.pid=C.pid)",
     "锁定当前报价的pid｜算相同pid的均值｜逐行cost比较",
     "漏D.pid=C.pid变全局均价；用sid关联变成供应商均价，分母都不对。")
task("supplier-max","返回每供应商所有并列最高价报价的(sid,pid,cost)。只含NULL报价的供应商不输出。","分组极值回查",[68,77],
     "SELECT C.sid,C.pid,C.cost FROM Catalog C WHERE C.cost=(SELECT MAX(D.cost) FROM Catalog D WHERE D.sid=C.sid)",
     "用当前sid限定均属同供应商｜取其MAX非空价格｜保留cost相等的所有报价",
     "MAX不是全局MAX；不能只取一个pid；NULL=MAX(NULL)不为TRUE。")
task("part-min","返回每种零件所有并列最低价报价的(pid,sid,cost)。NULL报价不参与，若全NULL则该零件无输出。","按项目求极值",[67,68,69],
     "SELECT C.pid,C.sid,C.cost FROM Catalog C WHERE C.cost=(SELECT MIN(D.cost) FROM Catalog D WHERE D.pid=C.pid)",
     "当前项目是pid不是sid｜求该pid最低非空cost｜保留全部并列",
     "照抄供应商最高价模板会混淆关联维度；注意输出列顺序必须pid,sid,cost。")
task("only-green","返回至少供一种且只供绿色零件的(sid,n)，n为其供应的不同零件数。Parts.color均非NULL。","集合排除与分组",[75,76],
     "SELECT C.sid,COUNT(DISTINCT C.pid) AS n FROM Catalog C JOIN Parts P ON P.pid=C.pid GROUP BY C.sid HAVING SUM(CASE WHEN P.color<>'green' THEN 1 ELSE 0 END)=0",
     "从实际报价出发，天然要求至少一种｜检查组内没有非绿｜数不同pid",
     "先WHERE color='green'会把非绿行藏起来，让混卖者伪装只卖绿。课件p76写red与p75题意不一致，本题按green。")
task("redgreen-max","返回既供红又供绿的供应商全部并列最贵零件(sid,pid,cost)。最贵在其所有零件中比较。","存在条件加相关极值",[75,77],
     "SELECT C.sid,C.pid,C.cost FROM Catalog C WHERE EXISTS(SELECT 1 FROM Catalog D JOIN Parts P ON P.pid=D.pid WHERE D.sid=C.sid AND P.color='red') AND EXISTS(SELECT 1 FROM Catalog D JOIN Parts P ON P.pid=D.pid WHERE D.sid=C.sid AND P.color='green') AND C.cost=(SELECT MAX(D.cost) FROM Catalog D WHERE D.sid=C.sid)",
     "分别确认红和绿存在｜最高价在该供应商全部报价中求｜保留并列最高行",
     "不应先把非红绿零件删掉再求最大；最高价可能是蓝零件。")
task("all-parts","以全部Suppliers为候选，返回供应Parts中所有零件的sid；空Parts时所有供应商合格。","全称的供应商版本",[52,53,60,62,75],
     "SELECT S.sid FROM Suppliers S WHERE NOT EXISTS(SELECT 1 FROM Parts P WHERE NOT EXISTS(SELECT 1 FROM Catalog C WHERE C.sid=S.sid AND C.pid=P.pid))",
     "外层固定供应商候选｜检查有无漏供零件｜没有缺项才合格",
     "COUNT(cost)会忽略NULL报价，NULL报价仍表示供应关系存在。空目标必须按明确题意保留候选。")
task("unprovided","返回没有任何供应商报价的零件pid。NULL报价也算有报价记录。","反连接与NULL区分",[39,52,53],
     "SELECT P.pid FROM Parts P WHERE NOT EXISTS(SELECT 1 FROM Catalog C WHERE C.pid=P.pid)",
     "从完整零件表出发｜检查报价行是否存在｜不看cost是否NULL",
     "WHERE cost IS NULL会混淆已有报价但价格缺失与真正没有报价行。")
task("branch-count","返回每位供应商的(sid,n,total)，n为报价记录数，total为非NULL报价之和；无记录或全NULL时total都输出0。","外连接、计数与COALESCE",[39,64,72],
     "SELECT S.sid,COUNT(C.pid),COALESCE(SUM(C.cost),0) FROM Suppliers S LEFT JOIN Catalog C ON C.sid=S.sid GROUP BY S.sid",
     "左连接保留零报价者｜用非空pid计记录数｜SUM的NULL按题意转0",
     "COUNT(cost)会漏价格NULL的真实记录；COUNT(*)会错数补空行；SUM无值返回NULL而非0。")
task("more-than-one-supplier","返回至少被两家不同供应商报价的(pid,n)，n是不同供应商数。","聚合阈值",[66,72,73],
     "SELECT pid,COUNT(DISTINCT sid) FROM Catalog GROUP BY pid HAVING COUNT(DISTINCT sid)>=2",
     "按零件分组｜数不同供应商sid｜筛至少两家",
     "COUNT(cost)忽略价格缺失；按sid分组会把计数对象反过来。", "中级")
task("same-redset","以全部Suppliers为候选，返回其所供红色零件集合恰好等于sid=1供应商的红色零件集合的sid。若1不存在，其红色集合按空集处理。","双向差集与集合相等",[31,52,53,75],
     "WITH Red AS (SELECT C.sid,C.pid FROM Catalog C JOIN Parts P ON P.pid=C.pid WHERE P.color='red') SELECT S.sid FROM Suppliers S WHERE NOT EXISTS(SELECT pid FROM Red WHERE sid=1 EXCEPT SELECT pid FROM Red WHERE sid=S.sid) AND NOT EXISTS(SELECT pid FROM Red WHERE sid=S.sid EXCEPT SELECT pid FROM Red WHERE sid=1)",
     "集合相等需要两方向都无差集｜参考没有而候选有的也要排除｜非红色供应不影响本题",
     "只检查候选覆盖参考集合会误纳红色超集；只数红零件数量会把不同项目误认为相等。")
task("all-red-no-green","以全部Sailors为候选，返回订齐每艘红船、从未订绿船且至少有一条预订的sid。","三条件综合量词",[29,31,52,53,62],
     "SELECT S.sid FROM Sailors S WHERE EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid) AND NOT EXISTS(SELECT 1 FROM Boats B WHERE B.color='red' AND NOT EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid AND R.bid=B.bid)) AND NOT EXISTS(SELECT 1 FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE R.sid=S.sid AND B.color='green')",
     "把至少一次、全部红、没有绿分别写出｜用AND连接｜专门测试没有红船时的零预订者",
     "全称在空红船时真，但至少一次仍需单列；没有绿是全局NOT EXISTS而非当前行不绿。")
task("rank-without-window","返回所有水手(sid,k)，k=1+严格高于他rating的水手人数（competition ranking，非dense rank）。rating均非NULL。","相关计数与并列排名",[53,64,68],
     "SELECT S.sid,1+(SELECT COUNT(*) FROM Sailors T WHERE T.rating>S.rating) FROM Sailors S",
     "同分者上方人数相同｜更高分的人逐个计数｜加1生成竞赛排名",
     "COUNT(DISTINCT rating)得到dense rank，与题意不同；把>改>=会把自己和同分者计入。", chapter=4)
task("exact-redset","返回至少预订一次、且所订不同bid集合恰好等于全部红船bid集合的sid。没有红船时答案应为空。","恰好集合与非空",[31,52,53,62],
     "SELECT S.sid FROM Sailors S WHERE EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid) AND NOT EXISTS(SELECT 1 FROM Boats B WHERE B.color='red' AND NOT EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid AND R.bid=B.bid)) AND NOT EXISTS(SELECT 1 FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE R.sid=S.sid AND B.color<>'red')",
     "不缺：订齐全部红船｜不多：没有非红船｜非空：至少一次预订",
     "除法只保证不缺，不会排除额外蓝船；同船多次不改变bid集合，但至少一次约束仍须保留。")
