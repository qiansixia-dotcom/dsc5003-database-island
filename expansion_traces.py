import re
import sqlite3
from collections import Counter

from algebra import evaluate


TABLES = {
    "Customers": (("cid", "name", "region"), [(1,"Ann","HK"),(2,"Ann","SZ"),(3,"Bo","HK"),(4,"Cy","GZ"),(5,"Di","HK"),(6,"Em","HK")]),
    "Orders": (("oid", "cid", "amount"), [(101,1,10),(102,1,30),(103,2,None),(104,3,10),(105,3,50),(106,4,None),(107,4,0)]),
    "Items": (("oid", "pid", "qty"), [(101,10,1),(101,11,2),(102,10,3),(103,11,1),(104,10,1),(104,12,1),(105,12,2),(107,13,4)]),
    "Products": (("pid", "color"), [(10,"red"),(11,"green"),(12,"red"),(13,"blue"),(14,"red")]),
    "Targets": (("pid",), [(10,),(12,)]),
}
RELATIONS = {
    "R": (("A","B"), [(1,"p"),(1,"q"),(2,"p"),(3,"q"),(3,"r")]),
    "S": (("B",), [("p",),("q",)]),
    "X": (("A","C"), [(1,10),(2,20),(4,40)]),
    "P": (("A",), [(1,),(2,),(3,),(4,)]),
    "Empty": (("B",), []),
}
SQL_ROWS = []
RA_ROWS = []
CASES = []


def parse_rows(spec):
    if spec == "∅":
        return []

    def value(token):
        if token == "NULL":
            return None
        try:
            return float(token) if "." in token else int(token)
        except ValueError:
            return token

    return [tuple(value(token) for token in row.split(",")) for row in spec.split(";")]


def display(rows):
    if not rows:
        return "∅（0行）"
    return "{" + "; ".join("(" + ", ".join("NULL" if value is None else str(value) for value in row) + ")" for row in sorted(rows, key=repr)) + "}"


def run_sql(program, tables):
    connection = sqlite3.connect(":memory:")
    try:
        for name, (columns, rows) in tables.items():
            connection.execute(f"CREATE TABLE {name}({','.join(columns)})")
            connection.executemany(f"INSERT INTO {name} VALUES({','.join('?' for column in columns)})", rows)
        return connection.execute(program).fetchall()
    finally:
        connection.close()


def rows(text, target):
    for line in text.strip().splitlines():
        if line.strip():
            target.append(line.strip().split(" | "))


def extend(add):
    CASES.clear()
    for kind, definitions, base, chapter in (("sql", SQL_ROWS, TABLES, 4), ("ra", RA_ROWS, RELATIONS, 3)):
        for index, definition in enumerate(definitions, 1):
            skill, pages, level, program, choices, explanation = definition
            tables = {name: value for name, value in base.items() if re.search(r"\b" + name + r"\b", program)}
            parsed = [parse_rows(spec) for spec in choices.split(" / ")]
            assert len(parsed) == 4
            expected = parsed[0]
            actual = run_sql(program, tables) if kind == "sql" else list(evaluate(program, tables).rows)
            assert Counter(actual) == Counter(expected), (kind, index, skill, expected, actual)
            assert len({display(option) for option in parsed}) == 4, (kind, index, "重复选项")
            reasons = []
            for option in parsed:
                extra = list((Counter(option) - Counter(expected)).elements())
                missing = list((Counter(expected) - Counter(option)).elements())
                if not extra and not missing:
                    reasons.append(f"逐行推演吻合：{explanation}。完整结果为{display(expected)}。")
                else:
                    details = []
                    if extra:
                        details.append("多算了" + display(extra))
                    if missing:
                        details.append("漏掉了" + display(missing))
                    reasons.append("；".join(details) + f"。为什么不能这样算：{explanation}。注意按整行比较，SQL重复份数也计入，不能只看出现过哪些值。" if kind == "sql" else "；".join(details) + f"。原因：{explanation}。经典RA按集合去重，不能丢失列之间的配对。")
            identifier = f"trace-{kind}-{index:02}"
            item = add(identifier, chapter, "困难" if level == "H" else "中级", skill,
                [int(page) for page in pages.split(",")],
                f"{skill}：根据下方独立小表，推演这段{'SQL' if kind == 'sql' else '关系代数'}的完整结果。忽略行顺序，{'重复份数必须保留' if kind == 'sql' else '采用经典集合语义'}。",
                [display(option) for option in parsed], 0, reasons,
                f"先检查参与运算的行、连接条件及候选域｜{explanation}｜按输出列顺序整理：{display(expected)}",
                "SQL默认多重集；NULL用三值逻辑" if kind == "sql" else "选择→配对/集合运算→投影去重；逐层核对模式",
                "优先攻克" if level == "H" else "重点")
            item["stimulus"] = dict(kind=kind, program=program,
                                    tables=[dict(name=name, columns=columns, rows=data) for name, (columns, data) in tables.items()])
            CASES.append(dict(id=identifier, kind=kind, program=program, tables=tables, expected=expected))


rows("""
同键订单与人头 | 4,5,66 | M | SELECT cid FROM Orders WHERE cid=1 | 1;1 / 1 / 101;102 / 2 | 两张订单都属于cid=1，未写DISTINCT就保留两个1；不能改成订单编号或人数
按金额去重的单位 | 5,64,66 | M | SELECT DISTINCT amount FROM Orders WHERE amount IS NOT NULL | 0;10;30;50 / 0;10;10;30;50 / 10;30;50 / NULL;0;10;30;50 | 排除NULL后金额10出现两次但DISTINCT只留一份，0仍是合法金额而非缺失
COUNT三种口径 | 19,64,66 | H | SELECT COUNT(*),COUNT(amount),COUNT(DISTINCT amount) FROM Orders | 7,5,4 / 7,7,4 / 7,5,5 / 5,5,4 | 共有7订单，2个NULL使COUNT(amount)=5，非空金额0、10、30、50共4种
SUM与DISTINCT的损失 | 64,65 | H | SELECT SUM(amount),SUM(DISTINCT amount) FROM Orders | 100,90 / 100,100 / 90,90 / 100,80 | 普通SUM算两次10得100；DISTINCT先把10去重后只得90，NULL被忽略但0参与
AVG的分母 | 19,64,65 | H | SELECT AVG(amount) FROM Orders | 20 / 14.28571429 / 25 / 100 | 非空5个金额总计100，AVG分母是5而不是7，也不能排除合法的0
NULL等号陷阱 | 19,20 | M | SELECT oid FROM Orders WHERE amount=NULL | ∅ / 103;106 / 107 / 101;102;104;105 | 和NULL做普通等号得到UNKNOWN，WHERE不保留；缺失检查应使用IS NULL
IS NULL不是零 | 19,20 | M | SELECT oid FROM Orders WHERE amount IS NULL | 103;106 / 107 / 103;106;107 / ∅ | 103与106缺金额，107金额明确为0，不能把未知与已知的零混为一谈
否定与UNKNOWN | 19,20 | H | SELECT oid FROM Orders WHERE NOT(amount>10) | 101;104;107 / 101;103;104;106;107 / 102;105 / 103;106 | 10和0使比较FALSE再取反TRUE；NULL比较UNKNOWN，NOT UNKNOWN仍UNKNOWN，不能通过WHERE
OR显式纳入缺失 | 19,20 | H | SELECT oid FROM Orders WHERE amount<10 OR amount IS NULL | 103;106;107 / 107 / 101;103;104;106;107 / 103;106 | amount<10只接受0，两个缺失值靠IS NULL分支明确被纳入，不包含等于10
AND下的NULL | 19,20 | H | SELECT oid FROM Orders WHERE amount>10 AND amount IS NULL | ∅ / 103;106 / 102;105 / 107 | 非空金额不满足IS NULL，缺失金额的前半为UNKNOWN，UNKNOWN AND TRUE仍非TRUE
COUNT空输入 | 64,72 | H | SELECT COUNT(*),SUM(amount),AVG(amount) FROM Orders WHERE cid=999 | 0,NULL,NULL / 0,0,0 / ∅ / NULL,NULL,NULL | 无GROUP BY的整体聚合仍返回一行；COUNT为空为0，SUM与AVG无可聚合值为NULL
GROUP BY空输入 | 64,72 | H | SELECT cid,COUNT(*) FROM Orders WHERE cid=999 GROUP BY cid | ∅ / 999,0 / NULL,0 / 0,0 | GROUP BY找不到任何组就没有输出行，不是整体聚合强制返回一行的情形
只含NULL的组 | 64,72 | H | SELECT cid,COUNT(*),COUNT(amount),SUM(amount) FROM Orders WHERE cid=2 GROUP BY cid | 2,1,0,NULL / 2,1,1,0 / 2,0,0,0 / ∅ | cid=2确有一张订单，所以COUNT(*)是1；该金额NULL不被COUNT和SUM当作有效数值
姓名分组误认身份 | 66,72 | H | SELECT name,COUNT(*) FROM Customers WHERE name='Ann' GROUP BY name | Ann,2 / Ann,1 / 1,1;2,1 / ∅ | 两个不同cid都叫Ann，按name分组会合并成同一组；不能把同名误当一个客户
内连接扩张 | 37,38,39 | H | SELECT C.cid FROM Customers C JOIN Orders O ON O.cid=C.cid WHERE C.region='HK' | 1;1;3;3 / 1;3 / 1;2;3;4 / 1;3;5;6 | HK客户中1与3各有两张订单，5与6无订单，内连接不保留无匹配行也不默认去重
连接后总额重复 | 37,64 | H | SELECT SUM(O.amount) FROM Orders O JOIN Items I ON I.oid=O.oid | 120 / 100 / 90 / 130 | 订单101与104各有两条明细，各自金额10被计两遍，比所有订单非空金额100多20
左连接零记录计数 | 39,64,72 | H | SELECT C.cid,COUNT(O.oid) FROM Customers C LEFT JOIN Orders O ON O.cid=C.cid GROUP BY C.cid | 1,2;2,1;3,2;4,2;5,0;6,0 / 1,2;2,1;3,2;4,2;5,1;6,1 / 1,2;2,1;3,2;4,2 / 1,2;3,2;4,2;5,0;6,0 | 左连接保留5和6但它们的O.oid为补空，COUNT该列为0；真实NULL金额订单仍有非空oid
COUNT星号的补空 | 39,64,72 | H | SELECT C.cid,COUNT(*) FROM Customers C LEFT JOIN Orders O ON O.cid=C.cid GROUP BY C.cid HAVING COUNT(*)=1 | 2,1;5,1;6,1 / 2,1 / 5,0;6,0 / 2,1;4,1 | 2有一条真实订单，5和6各有一条左连接补空行，COUNT(*)均数成1
ON过滤保留候选 | 39,43 | H | SELECT C.cid,COUNT(O.oid) FROM Customers C LEFT JOIN Orders O ON O.cid=C.cid AND O.amount>20 GROUP BY C.cid | 1,1;2,0;3,1;4,0;5,0;6,0 / 1,1;3,1 / 1,2;2,1;3,2;4,2;5,0;6,0 / 1,1;2,1;3,1;4,1;5,1;6,1 | ON中只让30与50匹配，但每位客户仍被左连接保留；不匹配者COUNT(oid)=0
WHERE过滤移除补空 | 39,43 | H | SELECT C.cid,COUNT(O.oid) FROM Customers C LEFT JOIN Orders O ON O.cid=C.cid WHERE O.amount>20 GROUP BY C.cid | 1,1;3,1 / 1,1;2,0;3,1;4,0;5,0;6,0 / 1,2;3,2 / ∅ | WHERE在补空后检查金额，NULL>20非TRUE，因此没有大额订单的客户整组都消失
反连接的检查列 | 39,53 | H | SELECT C.cid FROM Customers C LEFT JOIN Orders O ON O.cid=C.cid WHERE O.oid IS NULL | 5;6 / 2;4;5;6 / 1;3 / ∅ | oid作为订单标识不会在真实订单中NULL，所以它为空才表示没有匹配；检查amount会混淆已有缺价订单
有NULL金额不等于无订单 | 19,39 | H | SELECT DISTINCT C.cid FROM Customers C LEFT JOIN Orders O ON O.cid=C.cid WHERE O.amount IS NULL | 2;4;5;6 / 5;6 / 2;4 / 1;3 | 2和4有真实NULL金额订单，5和6是补空，两种来源都会使amount IS NULL为TRUE
IN与输出去重 | 5,51,53 | H | SELECT cid FROM Customers WHERE cid IN(SELECT cid FROM Orders) | 1;2;3;4 / 1;1;2;3;3;4;4 / 1;3 / 1;2;3;4;5;6 | 外层每个客户一行，IN只做成员判断；子查询重复cid不会复制外层客户行
NOT IN的NULL污染 | 19,20,60 | H | SELECT cid FROM Customers WHERE cid NOT IN(SELECT amount FROM Orders) | ∅ / 1;2;3;4;5;6 / 5;6 / 1;2;3;4 | 所有cid与非空金额都不相等，但列表含NULL，最终NOT IN为UNKNOWN而非TRUE
NOT EXISTS与NULL价 | 19,53 | H | SELECT C.cid FROM Customers C WHERE NOT EXISTS(SELECT 1 FROM Orders O WHERE O.amount=C.cid) | 1;2;3;4;5;6 / ∅ / 5;6 / 1;3 | 没有任何金额等于客户号1到6；NULL比较不满足子查询WHERE，所以不存在匹配对每人均成立
EXISTS不读SELECT值 | 51,53 | H | SELECT cid FROM Customers C WHERE EXISTS(SELECT NULL FROM Orders O WHERE O.cid=C.cid) | 1;2;3;4 / ∅ / 5;6 / 1;3 | EXISTS只看子查询是否有行，SELECT NULL不会让已有的订单行变成不存在
不相关子查询 | 51,53 | H | SELECT cid FROM Customers WHERE EXISTS(SELECT 1 FROM Orders WHERE amount>40) | 1;2;3;4;5;6 / 3 / 1;3 / ∅ | 内查询没有引用外层客户，有50元订单即对每位客户都为真，而不只是订单拥有者3
相关平均 | 64,69,70 | H | SELECT oid FROM Orders O WHERE amount>(SELECT AVG(amount) FROM Orders X WHERE X.cid=O.cid) | 102;105 / 102;105;107 / 101;104 / ∅ | 客户1平均20、客户3平均30，30与50超均值；客户4只有非空0，0不严格大于0；客户2均值NULL
分组过滤金额存在 | 64,72,73 | H | SELECT cid FROM Orders GROUP BY cid HAVING COUNT(amount)=0 | 2 / 2;4 / 5;6 / ∅ | 只有客户2的已有订单全部金额NULL；客户4还有0，5和6根本没有Orders组
分组后的至少两单 | 72,73 | M | SELECT cid FROM Orders GROUP BY cid HAVING COUNT(*)>=2 | 1;3;4 / 1;3 / 1;2;3;4 / 5;6 | 客户1、3、4分别有两张订单，不应因客户4一张缺金额而少数真实订单
WHERE先筛再分组 | 64,72,73 | H | SELECT cid,COUNT(*) FROM Orders WHERE amount>0 GROUP BY cid HAVING COUNT(*)>=2 | 1,2;3,2 / 1,2;3,2;4,2 / 1,1;3,1 / ∅ | WHERE先删两个NULL与金额0，只剩客户1和3各两张正金额订单，然后HAVING检查组计数
组内求和阈值 | 64,72,73 | H | SELECT cid,SUM(amount) FROM Orders GROUP BY cid HAVING SUM(amount)>=40 | 1,40;3,60 / 3,60 / 1,40;2,0;3,60;4,0 / 1,40;3,60;4,NULL | 客户1总40、客户3总60满足含等号阈值；全NULL组SUM为NULL，客户4为0
HAVING与空值组 | 19,64,73 | H | SELECT cid FROM Orders GROUP BY cid HAVING SUM(amount)=0 | 4 / 2;4 / ∅ / 5;6 | 客户4只有一个非空金额0，因此SUM为0；客户2全NULL的SUM为NULL，不等于0
UNION的整体去重 | 26,27 | M | SELECT cid FROM Orders WHERE amount>=30 UNION SELECT cid FROM Orders WHERE amount<=10 | 1;3;4 / 1;1;3;3;4 / 1;3 / 4 | 左边1、3，右边1、3、4，UNION在整个单列结果上去重，只留1、3、4
UNION ALL的份数 | 26,32,34 | H | SELECT cid FROM Orders WHERE amount>=30 UNION ALL SELECT cid FROM Orders WHERE amount<=10 | 1;1;3;3;4 / 1;3;4 / 1;3 / 1;1;3;3;4;4 | 两边各自贡献一份1和3，右边另有4，UNION ALL不消除两边或单边重复
INTERSECT的身份 | 28,32,34 | H | SELECT cid FROM Orders WHERE amount>=30 INTERSECT SELECT cid FROM Orders WHERE amount<=10 | 1;3 / 1;1;3;3 / 1;3;4 / ∅ | 客户1和3各有一张大额、一张小额，条件可由不同订单满足；交集去重保留客户ID
EXCEPT的方向 | 29,30,31 | H | SELECT cid FROM Customers EXCEPT SELECT cid FROM Orders WHERE amount>20 | 2;4;5;6 / 1;3 / 5;6 / 1;2;3;4 | 从完整客户域删掉有大于20订单的1、3，剩下有缺金额、小额或无订单的客户
按姓名做差的损失 | 29,31 | H | SELECT name FROM Customers EXCEPT SELECT C.name FROM Customers C JOIN Orders O ON O.cid=C.cid WHERE O.amount>20 | Cy;Di;Em / Ann;Cy;Di;Em / Ann;Bo / Di;Em | cid1叫Ann且有大额，按姓名删除会连同cid2的Ann值一起消掉；Bo也被删，剩Cy、Di、Em
全局最大并列 | 67,68 | H | SELECT oid FROM Orders WHERE amount=(SELECT MAX(amount) FROM Orders) | 105 / 102;105 / 104;105 / ∅ | 所有非空金额最大为50，只有订单105；不是逐客户最大，也不把NULL当作最大
每客户最高含零 | 68,69,70 | H | SELECT oid FROM Orders O WHERE amount=(SELECT MAX(amount) FROM Orders X WHERE X.cid=O.cid) | 102;105;107 / 102;103;105;106;107 / 105 / 101;102;104;105;107 | 客户1取30、3取50、4取0；客户2最大为NULL，NULL=NULL不是TRUE，故103不入选
反存在求最高的NULL边界 | 19,53,68 | H | SELECT oid FROM Orders O WHERE NOT EXISTS(SELECT 1 FROM Orders X WHERE X.amount>O.amount) | 103;105;106 / 105 / 103;106 / 101;102;103;104;105;106;107 | O.amount为NULL时任何X.amount>NULL都非TRUE，所以不存在更大者也成立；需排除NULL才能等价普通MAX筛选
最低值不是缺失 | 19,64,68 | M | SELECT oid FROM Orders WHERE amount=(SELECT MIN(amount) FROM Orders) | 107 / 103;106 / 101;104 / ∅ | MIN忽略NULL后最小金额为0，对应107，不是挑缺金额或最小正数10
自连接无序同名对 | 37,38 | H | SELECT A.cid,B.cid FROM Customers A JOIN Customers B ON A.name=B.name AND A.cid<B.cid | 1,2 / 1,2;2,1 / 1,1;1,2;2,1;2,2 / ∅ | 只有cid1和2同名，严格小于同时排除自身和反向重复，只保留(1,2)
自连接多重见证 | 37,38,64 | H | SELECT COUNT(*) FROM Orders A JOIN Orders B ON A.cid=B.cid AND A.oid<>B.oid | 6 / 3 / 14 / 7 | 客户1、3、4各两单，每组产生两个有向不同订单配对，3组共6，不是3个无序配对
集合除法用双重否定 | 51,52,53,62 | H | SELECT C.cid FROM Customers C WHERE NOT EXISTS(SELECT 1 FROM Targets T WHERE NOT EXISTS(SELECT 1 FROM Orders O JOIN Items I ON I.oid=O.oid WHERE O.cid=C.cid AND I.pid=T.pid)) | 3 / 1;3 / 3;4 / ∅ | 必需商品为10和12，客户3跨订单买齐两种，客户1缺12，其他客户缺至少一种
全部红色不是全部目标 | 51,52,53 | H | SELECT C.cid FROM Customers C WHERE NOT EXISTS(SELECT 1 FROM Products P WHERE P.color='red' AND NOT EXISTS(SELECT 1 FROM Orders O JOIN Items I ON I.oid=O.oid WHERE O.cid=C.cid AND I.pid=P.pid)) | ∅ / 3 / 1;3 / 1;2;3;4;5;6 | 红色商品有10、12、14，14从未出现在明细中，故无人订齐全部红色；不能偷换为只覆盖Targets
从未买红色 | 29,31,53 | H | SELECT C.cid FROM Customers C WHERE NOT EXISTS(SELECT 1 FROM Orders O JOIN Items I ON I.oid=O.oid JOIN Products P ON P.pid=I.pid WHERE O.cid=C.cid AND P.color='red') | 2;4;5;6 / 2;4 / 5;6 / 1;3 | 1和3买过红色应排除；2只绿、4只有蓝明细，5和6完全没订单也满足从未买红
只买红色且买过 | 29,31,53 | H | SELECT C.cid FROM Customers C WHERE EXISTS(SELECT 1 FROM Orders O JOIN Items I ON I.oid=O.oid WHERE O.cid=C.cid) AND NOT EXISTS(SELECT 1 FROM Orders O JOIN Items I ON I.oid=O.oid JOIN Products P ON P.pid=I.pid WHERE O.cid=C.cid AND P.color<>'red') | 3 / 1;3 / 3;5;6 / 1;2;3;4 | 客户3明细只有红色10与12；客户1还买了绿，客户2买绿、4买蓝，无明细者被至少一次条件排除
未买商品反连接 | 39,53 | M | SELECT pid FROM Products P WHERE NOT EXISTS(SELECT 1 FROM Items I WHERE I.pid=P.pid) | 14 / 10;12;14 / ∅ / 13;14 | 10、11、12、13均在明细出现，只有14从未出现；红色并不意味着一定被购买
有订单但无明细 | 39,53 | H | SELECT oid FROM Orders O WHERE NOT EXISTS(SELECT 1 FROM Items I WHERE I.oid=O.oid) | 106 / 103;106 / 103;106;107 / ∅ | 106没有任何明细，103有商品11、107有13；不能拿金额NULL来判断订单有没有明细
不同订单同商品次数 | 64,66,72 | H | SELECT pid,COUNT(DISTINCT oid),SUM(qty) FROM Items GROUP BY pid HAVING COUNT(DISTINCT oid)>=2 | 10,3,5;11,2,3;12,2,3 / 10,5,5;11,3,3;12,3,3 / 10,3,3;11,2,2;12,2,2 / 10,3,5;11,2,3;12,2,3;13,1,4 | 商品10在3单共5件，11和12各在2单共3件；数量总和与订单数不是一回事，13只在一单
HAVING比较组最大与最小 | 64,72,73 | H | SELECT cid FROM Orders GROUP BY cid HAVING MAX(amount)>MIN(amount) | 1;3 / 1;3;4 / 2;4 / 1;2;3;4 | 客户1与3各有不同非空金额；4的非空集合仅{0}，最大等于最小，2的比较为UNKNOWN
COUNT DISTINCT不是SUM数量 | 64,66 | M | SELECT COUNT(DISTINCT pid),SUM(qty) FROM Items WHERE oid=101 | 2,3 / 3,3 / 2,2 / 1,3 | 订单101含商品10一件和11两件，种类2但总件数3；不能把行数、种类和数量混用
客户分组的左连SUM | 39,64,72 | H | SELECT C.cid,COALESCE(SUM(O.amount),0) FROM Customers C LEFT JOIN Orders O ON O.cid=C.cid GROUP BY C.cid | 1,40;2,0;3,60;4,0;5,0;6,0 / 1,40;2,NULL;3,60;4,0;5,NULL;6,NULL / 1,40;3,60;4,0 / 1,40;2,1;3,60;4,0;5,1;6,1 | SUM忽略NULL，客户2全NULL、5和6无记录均为NULL，再由COALESCE转0；客户4真实和就是0
IN空子查询 | 51,60 | H | SELECT cid FROM Customers WHERE cid IN(SELECT cid FROM Orders WHERE oid<0) | ∅ / 1;2;3;4;5;6 / 5;6 / NULL | 子查询没有任何行，任何客户都不属于空集；空集不是含一行NULL的集合
NOT IN空子查询 | 51,60,62 | H | SELECT cid FROM Customers WHERE cid NOT IN(SELECT cid FROM Orders WHERE oid<0) | 1;2;3;4;5;6 / ∅ / 5;6 / NULL | 子查询为空且外层cid非空，每个cid都不在空集中，和含NULL的非空列表情况不同
空目标的全称 | 52,53,62 | H | SELECT C.cid FROM Customers C WHERE NOT EXISTS(SELECT 1 FROM Targets T WHERE T.pid<0 AND NOT EXISTS(SELECT 1 FROM Orders O JOIN Items I ON I.oid=O.oid WHERE O.cid=C.cid AND I.pid=T.pid)) | 1;2;3;4;5;6 / ∅ / 1;2;3;4 / 3 | T.pid<0没有目标，因此无人有漏项，所有独立Customers候选都满足，包括无订单的5、6
全称另加至少一次 | 52,53,62 | H | SELECT C.cid FROM Customers C WHERE EXISTS(SELECT 1 FROM Orders O WHERE O.cid=C.cid) AND NOT EXISTS(SELECT 1 FROM Targets T WHERE T.pid<0 AND NOT EXISTS(SELECT 1 FROM Items I JOIN Orders O ON O.oid=I.oid WHERE O.cid=C.cid AND I.pid=T.pid)) | 1;2;3;4 / 1;2;3;4;5;6 / ∅ / 3 | 空目标的全称对所有人真，但额外EXISTS订单排除了5、6；全称不能代替至少一次
同一订单覆盖 | 52,53 | H | SELECT O.oid FROM Orders O WHERE NOT EXISTS(SELECT 1 FROM Targets T WHERE NOT EXISTS(SELECT 1 FROM Items I WHERE I.oid=O.oid AND I.pid=T.pid)) | 104 / 104;105 / 101;102;104;105 / ∅ | 只有104单同时包含目标10与12；客户3跨订单买齐不意味着105这一单也单独买齐
恰好目标商品 | 31,52,53 | H | SELECT O.oid FROM Orders O WHERE NOT EXISTS(SELECT 1 FROM Targets T WHERE NOT EXISTS(SELECT 1 FROM Items I WHERE I.oid=O.oid AND I.pid=T.pid)) AND NOT EXISTS(SELECT 1 FROM Items I WHERE I.oid=O.oid AND NOT EXISTS(SELECT 1 FROM Targets T WHERE T.pid=I.pid)) | 104 / 101;104 / ∅ / 101;102;104;105 | 第一半不缺10、12，第二半不多任何目标外商品，104恰是两种；数量多少不改变商品集合
superset与subset方向 | 31,52,53 | H | SELECT O.oid FROM Orders O WHERE NOT EXISTS(SELECT 1 FROM Items I WHERE I.oid=O.oid AND NOT EXISTS(SELECT 1 FROM Targets T WHERE T.pid=I.pid)) | 102;104;105;106 / 104 / 102;104;105 / 101;102;104;105;106 | 只检查订单没有目标以外商品，允许仅买10或仅买12，也允许无明细106；并未保证覆盖全部目标
至少两种不同商品 | 64,66,72,73 | H | SELECT O.cid FROM Orders O JOIN Items I ON I.oid=O.oid GROUP BY O.cid HAVING COUNT(DISTINCT I.pid)>=2 | 1;3 / 1;2;3;4 / 1 / 3 | 客户1买10和11，客户3买10和12；客户2只有11、4只有13，不能把数量或订单数当商品种类
相关EXISTS查同名他人 | 37,51,53 | H | SELECT C.cid FROM Customers C WHERE EXISTS(SELECT 1 FROM Customers D WHERE D.name=C.name AND D.cid<>C.cid) | 1;2 / 1 / 1;2;3;4;5;6 / ∅ | 1和2都能找到另一位同名Ann；必须排除自身，否则所有客户都能拿自己当见证
组内计数排除缺失 | 19,64,72,73 | H | SELECT cid FROM Orders GROUP BY cid HAVING COUNT(*)>COUNT(amount) | 2;4 / 2 / 5;6 / 1;3 | 有至少一张金额NULL订单时总行数大于非空金额数；2和4满足，5和6没有Orders组
订单明细乘数量 | 37,64 | H | SELECT SUM(O.amount*I.qty) FROM Orders O JOIN Items I ON I.oid=O.oid WHERE O.cid=1 | 120 / 40 / 100 / 90 | 101金额10分别乘数量1和2，贡献30；102金额30乘3贡献90，共120，不是订单金额合计40
同额订单的DISTINCT陷阱 | 5,64,65 | H | SELECT COUNT(*),COUNT(DISTINCT amount) FROM Orders WHERE amount=10 | 2,1 / 1,1 / 2,2 / 0,0 | oid101与104是两张不同订单，即使金额相同仍有两行；DISTINCT amount只数不同金额值
聚合后再求平均 | 64,65,72 | H | SELECT ROUND(AVG(total),2) FROM(SELECT cid,SUM(amount) AS total FROM Orders GROUP BY cid) | 33.33 / 25 / 20 / 100 | 客户组总额是40、NULL、60、0，外层AVG忽略NULL，所以100除3再按题意保留两位小数；这不是全部订单的均值
输出去重与分组去重 | 5,66,72 | H | SELECT DISTINCT COUNT(*) FROM Orders GROUP BY cid | 1;2 / 1;2;2;2 / 4 / 7 | 四组订单数为2、1、2、2，再对SELECT输出应用DISTINCT，结果只剩计数值1与2
交集整行比较 | 26,28,32 | H | SELECT cid,amount FROM Orders WHERE amount<=10 INTERSECT SELECT cid,amount FROM Orders WHERE amount>=10 | 1,10;3,10 / 1;3 / 1,10;3,10;4,0 / ∅ | 两条件同时满足的完整配对金额只能是10，cid1与3保留；INTERSECT比较整行，不能丢掉金额列
差集消重边界 | 26,31,32 | H | SELECT cid FROM Orders EXCEPT SELECT cid FROM Orders WHERE amount>40 | 1;2;4 / 1;1;2;4;4 / 1;2;3;4 / 3 | 右边含cid3，把它全部排除；EXCEPT结果是集合，左边重复cid1和4也各只保留一次
""", SQL_ROWS)


rows("""
双属性投影集合 | 12,17 | M | pi[A](R) | 1;2;3 / 1;1;2;3;3 / 1;2;3;4 / p;q;r | R有5条配对，但A的不同值仅1、2、3，集合投影会去重，不能把配对次数当候选数
条件后投影 | 12,14,17 | M | pi[A](sigma[B='q'](R)) | 1;3 / 1 / 2 / 1;2;3 | B为q的配对是(1,q)与(3,q)，投影后保留两个人，不包含只有p的2
连接不要求全集覆盖 | 38,54 | H | pi[A](join(R,S)) | 1;2;3 / 1 / 1;3 / ∅ | S包含p与q，任何候选只需匹配其一就进入连接投影，3的额外r不影响它通过q匹配
除法真正覆盖 | 54,55,57 | H | divide(R,S) | 1 / 1;2;3 / 1;3 / ∅ | 只有1同时拥有p和q，2缺q，3缺p；额外r不能顶替缺失p
标准除法空目标 | 54,57 | H | divide(R,Empty) | 1;2;3 / 1;2;3;4 / ∅ / NULL | 目标为空时返回R投影A的活跃域1、2、3，不凭空加入独立候选P的4
独立候选缺项公式 | 27,28,54,57 | H | minus(P,pi[A](minus(times(P,S),R))) | 1 / 1;2;3 / 4 / ∅ | P的每个候选都要拥有p、q，缺项者2、3、4被排除，仅1无缺项
空目标独立域 | 27,28,54,57 | H | minus(P,pi[A](minus(times(P,Empty),R))) | 1;2;3;4 / 1;2;3 / ∅ / 4 | P乘空目标为空，没有失败者，因此保留P的全部1、2、3、4；与活跃域除法候选不同
缺项配对的完整表 | 27,28,57 | H | minus(times(P,S),R) | 2,q;3,p;4,p;4,q / 2,q;3,p / 1,p;1,q;2,p;3,q / 1,r;3,r | P×S列出每人应有的p、q，减去已有配对后剩2缺q、3缺p、4两项都缺，r不是必需项
实际多出的配对 | 27,28,57 | H | minus(R,times(P,S)) | 3,r / 2,q;3,p;4,p;4,q / ∅ / 1,p;1,q | 方向反转后找的是R里不在必需清单中的额外记录，只有(3,r)，不是缺项名单
同A连接扩展 | 38,39 | H | pi[A,C](join(R,X)) | 1,10;2,20 / 1,10;1,10;2,20 / 1,10;2,20;4,40 / ∅ | X可匹配R的A为1和2，A=4无匹配；A=1虽然有两条R配对，投影AC后集合去重只一行
先交完整行 | 17,25,38 | H | pi[A](intersect(R,join(R,S))) | 1;2;3 / 1 / 1;3 / ∅ | R与R中匹配S的那部分取交仍是B为p或q的记录，三位候选都至少匹配一种
两类目标分别交集 | 14,25,52,53 | H | intersect(pi[A](sigma[B='p'](R)),pi[A](sigma[B='q'](R))) | 1 / 1;2;3 / 2;3 / ∅ | p名单是1、2，q名单是1、3，按候选A交集只留1，允许不同记录提供两个见证
只有关联p的候选 | 14,27,53 | H | minus(pi[A](R),pi[A](sigma[B!='p'](R))) | 2 / 1;2 / 2;4 / 1;2;3 | 活跃候选1与3各有非p配对而被排除，2只关联p；4不在R活跃域中，不能自动加入
从未关联p完整域 | 14,27,53 | H | minus(P,pi[A](sigma[B='p'](R))) | 3;4 / 3 / 2;3;4 / 1;2 | p名单为1、2，从完整P删掉它们，保留只有q、r的3以及从未关联任何项的4
所有目标与额外项排除 | 27,54,57 | H | minus(divide(R,S),pi[A](minus(R,times(P,S)))) | 1 / 1;3 / 3 / ∅ | 除法先留下覆盖p、q的1，再排除有目标外r的3；本例3本来就没过除法，因此仍只有1
失败者并集 | 24,27,54 | H | union(minus(P,pi[A](R)),pi[A](minus(times(P,S),R))) | 2;3;4 / 4 / 2;3 / 1;2;3;4 | 完全没关联者是4，有缺项者为2、3、4，集合并不会把4重复输出
重命名自连接至少两项 | 28,31,36 | H | pi[L.A](sigma[L.A=V.A AND L.B!=V.B](times(rho[L](R),rho[V](R)))) | 1;3 / 1;2;3 / 1 / 2;4 | 1有p与q、3有q与r，2只有p；条件要求同候选的不同B，不能让同一条记录作两次见证
同关联目标不同候选 | 28,31,36 | H | pi[L.A,V.A](sigma[L.B=V.B AND L.A<V.A](times(rho[L](R),rho[V](R)))) | 1,2;1,3 / 1,2;2,1;1,3;3,1 / 1,3 / 1,2;1,3;2,3 | 1与2共享p，1与3共享q，2与3没有共同B；严格小于排除自对和反向对
最大A反证排除 | 27,31,32 | H | minus(P,pi[L.A](sigma[L.A<V.A](times(rho[L](P),rho[V](P))))) | 4 / 1 / 1;2;3 / ∅ | 比别人小的1、2、3进入坏名单，P减坏名单保留4；比较方向决定找最大还是最小
交集的差集重写执行 | 25,27,59 | H | minus(pi[A](R),minus(pi[A](R),pi[A](X))) | 1;2 / 1;2;3;4 / 3 / 4 | R的A域为1、2、3，X的A域为1、2、4；从R域删掉其独有的3，得到共同候选1、2
""", RA_ROWS)
