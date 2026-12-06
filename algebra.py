import ast
import re
from dataclasses import dataclass


@dataclass
class Relation:
    columns: tuple
    rows: set


class AlgebraError(ValueError):
    pass


def predicate(text, columns):
    placeholders = {}

    def literal(match):
        key = f"literal_{len(placeholders)}"
        placeholders[key] = ast.Constant(match.group()[1:-1].replace("''", "'"))
        return key

    text = re.sub(r"'(?:[^']|'')*'", literal, text)
    text = text.replace("≠", "!=").replace("≤", "<=").replace("≥", ">=").replace("∧", " and ").replace("∨", " or ")
    text = re.sub(r"\bAND\b", " and ", text, flags=re.I)
    text = re.sub(r"\bOR\b", " or ", text, flags=re.I)
    text = re.sub(r"\bNOT\b", " not ", text, flags=re.I)
    text = text.replace("<>", "!=")
    text = re.sub(r"(?<![<>=!])=(?!=)", "==", text)
    aliases = {name: f"column_{index}" for index, name in enumerate(columns)}
    text = re.sub(r"\b[A-Za-z_][\w.]*\b", lambda match: aliases.get(match.group(), match.group()), text)
    try:
        tree = ast.parse(text.strip(), mode="eval").body
    except SyntaxError as error:
        raise AlgebraError("选择条件语法错误；字符串用单引号，使用=、!=、AND、OR比较。") from error

    def evaluate(node, row):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, str, bool)):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in placeholders:
                return placeholders[node.id].value
            if node.id.startswith("column_") and node.id[7:].isdigit():
                index = int(node.id[7:])
                if index < len(columns):
                    return row[index]
            raise AlgebraError(f"未知属性或常量：{node.id}；现有列：{', '.join(columns)}")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return not evaluate(node.operand, row)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -evaluate(node.operand, row)
        if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
            values = [bool(evaluate(item,row)) for item in node.values]
            return all(values) if isinstance(node.op,ast.And) else any(values)
        if isinstance(node, ast.Compare):
            left = evaluate(node.left,row)
            for operator, operand in zip(node.ops,node.comparators):
                right = evaluate(operand,row)
                if left is None or right is None:
                    raise AlgebraError("经典RA不定义SQL的NULL比较；请先投影到本题所需的非空字段，或改用SQL实验室。")
                operations = {ast.Eq:lambda:left==right,ast.NotEq:lambda:left!=right,ast.Lt:lambda:left<right,
                              ast.LtE:lambda:left<=right,ast.Gt:lambda:left>right,ast.GtE:lambda:left>=right}
                if type(operator) not in operations:
                    raise AlgebraError("这里只支持六种基本比较。")
                if not operations[type(operator)]():
                    return False
                left = right
            return True
        raise AlgebraError("条件只允许属性、常量、比较、AND、OR、NOT，不能调用函数或执行代码。")

    evaluate(tree, tuple(0 for column in columns)) if not columns else None
    return lambda row: evaluate(tree,row)


def evaluate(expression, data, trace=None):
    if not isinstance(expression, str) or len(expression)>12000:
        raise AlgebraError("表达式应为不超过12000字符的文本。")
    if expression.count("(")>100:
        raise AlgebraError("表达式嵌套过多，请分步检查。")
    tokens = re.findall(r"\s*(pi|sigma|rho)\s*\[([^\]]*)\]|\s*([A-Za-z_]\w*)|\s*([(),])|\s*(\S)", expression)
    position = 0
    trace = trace if trace is not None else []

    def token():
        return tokens[position] if position<len(tokens) else None

    def take_punctuation(value):
        nonlocal position
        if not token() or token()[3]!=value:
            raise AlgebraError(f"这里应有 {value}，请检查括号与逗号。")
        position += 1

    def parse():
        nonlocal position
        current = token()
        if not current:
            raise AlgebraError("表达式意外结束。")
        position += 1
        unary, argument, name, punctuation, invalid = current
        if unary:
            take_punctuation("(")
            relation = parse()
            take_punctuation(")")
            if unary=="pi":
                columns = tuple(item.strip() for item in argument.split(","))
                if not columns or len(set(columns))!=len(columns):
                    raise AlgebraError("投影列不能为空或重复。")
                try:
                    indexes = [relation.columns.index(column) for column in columns]
                except ValueError as error:
                    raise AlgebraError(f"投影列不存在；当前列为{relation.columns}。连接键可能被过早剪掉。") from error
                result = Relation(columns,{tuple(row[index] for index in indexes) for row in relation.rows})
            elif unary=="rho":
                if not re.fullmatch(r"[A-Za-z_]\w*", argument.strip()):
                    raise AlgebraError("rho中的别名用英文字母开头，例如rho[A](Reserves)。")
                result = Relation(tuple(argument.strip()+"."+column.split(".")[-1] for column in relation.columns),set(relation.rows))
            else:
                condition = predicate(argument,relation.columns)
                result = Relation(relation.columns,{row for row in relation.rows if condition(row)})
            label = f"{unary}[{argument}]"
        elif name in data:
            columns, rows = data[name]
            result = Relation(tuple(columns),set(map(tuple,rows)))
            label = name
        elif name in ("join","times","union","intersect","minus","divide"):
            take_punctuation("(")
            left = parse()
            take_punctuation(",")
            right = parse()
            take_punctuation(")")
            if name in ("union","intersect","minus"):
                if len(left.columns)!=len(right.columns):
                    raise AlgebraError("集合运算两侧列数必须相同；先投影到相同的身份键或模式。")
                for index in range(len(left.columns)):
                    ltypes = {type(row[index]) for row in left.rows if row[index] is not None}
                    rtypes = {type(row[index]) for row in right.rows if row[index] is not None}
                    if ltypes and rtypes and not (ltypes|rtypes)<={int,float} and ltypes!=rtypes:
                        raise AlgebraError("集合运算对应列类型不相容，请检查列顺序。")
                result = Relation(left.columns,{"union":set.union,"intersect":set.intersection,"minus":set.difference}[name](left.rows,right.rows))
            elif name=="divide":
                if not set(right.columns)<=set(left.columns):
                    raise AlgebraError("除数属性必须是被除关系属性的子集；请先π到正确模式。")
                columns = tuple(column for column in left.columns if column not in right.columns)
                output_indexes = [left.columns.index(column) for column in columns]
                divisor_indexes = [left.columns.index(column) for column in right.columns]
                candidates = {tuple(row[index] for index in output_indexes) for row in left.rows}
                owned = {candidate:set() for candidate in candidates}
                for row in left.rows:
                    owned[tuple(row[index] for index in output_indexes)].add(tuple(row[index] for index in divisor_indexes))
                result = Relation(columns,{candidate for candidate in candidates if right.rows<=owned[candidate]})
            else:
                shared = tuple(column for column in left.columns if column in right.columns)
                if name=="times" and shared:
                    raise AlgebraError("笛卡尔积列名重叠，请先rho[A]与rho[B]重命名。")
                if len(left.rows)*len(right.rows)>150000:
                    raise AlgebraError("中间积过大，请先做安全的选择/投影下推。")
                extra = [index for index,column in enumerate(right.columns) if column not in shared]
                match = [(left.columns.index(column),right.columns.index(column)) for column in shared]
                rows = set()
                for lrow in left.rows:
                    for rrow in right.rows:
                        if all(lrow[lindex]==rrow[rindex] for lindex,rindex in match):
                            rows.add(lrow+tuple(rrow[index] for index in extra))
                result = Relation(left.columns+tuple(right.columns[index] for index in extra),rows)
            label = name
        else:
            raise AlgebraError(f"未知名称 {name or invalid or punctuation}。支持pi、sigma、rho、join、times、union、intersect、minus、divide。")
        if len(result.rows)>5000:
            raise AlgebraError("中间关系超过5000行。请先做安全的选择/投影下推；本练习引擎不是无限制数据库。")
        if len(trace)<100:
            trace.append(dict(label=label,columns=result.columns,rows=sorted(result.rows,key=repr)[:60],count=len(result.rows)))
        return result

    result = parse()
    if position!=len(tokens):
        raise AlgebraError("表达式后还有未解析的内容；支持函数式RA，不接受直接输入LaTeX。")
    return result


TASKS = []


def task(identifier, prompt, skill, pages, expression, reference, steps, traps):
    TASKS.append(dict(id="ra-write-"+identifier,chapter=3,type="ra",level="困难",priority="优先攻克",
                      prompt=prompt,skill=skill,pages=pages,solution=expression,reference=reference,
                      steps=steps.split("｜"),traps=traps,formula=expression,options=[]))


task("redblue","用关系代数返回订过红船和蓝船的sid，必须两种都订过。","不同见证的交集",[50,52,53],
     "intersect(pi[sid](join(Reserves,sigma[color='red'](Boats))),pi[sid](join(Reserves,sigma[color='blue'](Boats))))",
     "SELECT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red' INTERSECT SELECT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='blue'",
     "两类颜色分别生成sid名单｜按身份键相交｜不是同一船同时两色",
     "把条件写color='red' AND color='blue'会得到空；按sname交集会误认同名人。")
task("no-red-pairs","返回所有从未订红船的水手(sid,sname)，包括完全没有预订的人。","候选域差集再查属性",[27,44,53],
     "pi[sid,sname](join(minus(pi[sid](Sailors),pi[sid](join(Reserves,sigma[color='red'](Boats)))),Sailors))",
     "SELECT S.sid,S.sname FROM Sailors S WHERE NOT EXISTS(SELECT 1 FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE R.sid=S.sid AND B.color='red')",
     "从全部水手sid出发｜删去任何红船预订者｜最后连接取姓名",
     "从预订名单出发会漏零预订者；按姓名差集会误删同名水手。")
task("missing","返回所有缺失的水手—船配对(sid,bid)：该水手没有预订过该船。","除法的缺项中间表",[28,54,57],
     "minus(times(pi[sid](Sailors),pi[bid](Boats)),pi[sid,bid](Reserves))",
     "SELECT S.sid,B.bid FROM Sailors S CROSS JOIN Boats B EXCEPT SELECT sid,bid FROM Reserves",
     "完整sid与bid做积得到应配对全集｜减去实际出现的配对",
     "差集方向倒了会取实际里不可能在全集之外的东西；投影sid太早会失去缺哪条船。")
task("two-unreserved","返回至少有两艘不同船从未预订的水手sid。","缺项表再自连接",[28,39,54,57],
     "pi[A.sid](sigma[A.sid=B.sid AND A.bid!=B.bid](times(rho[A](minus(times(pi[sid](Sailors),pi[bid](Boats)),pi[sid,bid](Reserves))),rho[B](minus(times(pi[sid](Sailors),pi[bid](Boats)),pi[sid,bid](Reserves))))))",
     "SELECT S.sid FROM Sailors S WHERE (SELECT COUNT(*) FROM Boats B WHERE NOT EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid AND R.bid=B.bid))>=2",
     "先得缺项(sid,bid)表｜复制两份并重命名｜同sid、不同bid配对｜投影sid",
     "只找缺一艘不够；两个缺项必须属于同一sid，而且bid要不同。")
task("maximum","不使用聚合，返回全部并列最高rating水手sid。","反支配与自连接",[27,28,39,59],
     "minus(pi[sid](Sailors),pi[A.sid](sigma[A.rating<B.rating](times(rho[A](Sailors),rho[B](Sailors)))))",
     "SELECT sid FROM Sailors WHERE rating=(SELECT MAX(rating) FROM Sailors)",
     "自连接找存在别人更高的水手｜得到被击败名单｜从全体sid删掉｜所有并列最高都留下",
     "用<=会让每人输给自己或同分者；方向>会改成找最低。")
task("not-minimum","返回存在其他水手rating更低的水手(sid,sname)。","θ自连接与非极小",[28,39,41],
     "pi[A.sid,A.sname](sigma[A.rating>B.rating](times(rho[A](Sailors),rho[B](Sailors))))",
     "SELECT S.sid,S.sname FROM Sailors S WHERE EXISTS(SELECT 1 FROM Sailors T WHERE T.rating<S.rating)",
     "重命名成A和B｜要求A分数高于某个B｜输出A身份和姓名",
     "不用A.sid!=B.sid也可，因为严格大于已经排除自己；不要把存在更低误写为高于所有人。")
task("all-green-active","返回预订过的水手中，订齐所有绿船者的sid。候选严格取π_sid(Reserves)。","活跃域除法",[54,57,58],
     "divide(pi[sid,bid](Reserves),pi[bid](sigma[color='green'](Boats)))",
     "SELECT DISTINCT R.sid FROM Reserves R WHERE NOT EXISTS(SELECT 1 FROM Boats B WHERE B.color='green' AND NOT EXISTS(SELECT 1 FROM Reserves T WHERE T.sid=R.sid AND T.bid=B.bid))",
     "被除关系只保留sid,bid｜除数只保留绿船bid｜注意候选来自预订活跃域",
     "空绿船时仍只返回有预订sid，不会凭空生成Sailors里从未出现的sid。")
task("all-red-expanded","不用divide，返回全部Sailors候选中订齐红船的sid，空红船时全部合格。","用基本运算展开全称",[54,57,58,59],
     "minus(pi[sid](Sailors),pi[sid](minus(times(pi[sid](Sailors),pi[bid](sigma[color='red'](Boats))),pi[sid,bid](Reserves))))",
     "SELECT S.sid FROM Sailors S WHERE NOT EXISTS(SELECT 1 FROM Boats B WHERE B.color='red' AND NOT EXISTS(SELECT 1 FROM Reserves R WHERE R.sid=S.sid AND R.bid=B.bid))",
     "全集×目标清单生成应有配对｜减实际得缺项｜投影sid成失败者｜全集减失败者",
     "题目禁止divide，请真正展开四步；候选要从Sailors取，不能偷换成Reserves。")
task("same-boat-pairs","返回共享过某艘船的不同水手配对(sid1,sid2)，用sid1<sid2去掉对称重复；日期不限。","重命名避免自然自连接",[28,29,39],
     "pi[A.sid,B.sid](sigma[A.sid<B.sid AND A.bid=B.bid](times(rho[A](pi[sid,bid](Reserves)),rho[B](pi[sid,bid](Reserves)))))",
     "SELECT DISTINCT A.sid,B.sid FROM Reserves A JOIN Reserves B ON A.bid=B.bid WHERE A.sid<B.sid",
     "先投影去日期｜自连接同bid｜sid1<sid2排除自己和镜像对",
     "直接自然连接自己只会把所有共有列都要求相同；sid!=只去自己仍会保留镜像两份。")
task("boat-no-high","返回没有被rating>=8水手预订过的船bid，包括从未被订过的船。","全局否定与全集",[27,39,44],
     "minus(pi[bid](Boats),pi[bid](join(Reserves,sigma[rating>=8](Sailors))))",
     "SELECT B.bid FROM Boats B WHERE NOT EXISTS(SELECT 1 FROM Reserves R JOIN Sailors S ON S.sid=R.sid WHERE R.bid=B.bid AND S.rating>=8)",
     "先找高等级水手｜连接预订取得被他们订过的bid｜从全船减掉",
     "找被低等级订过的船不等于没被高等级订；船可能同时被两类人订。")
