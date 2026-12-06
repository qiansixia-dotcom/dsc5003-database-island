"use strict";
(() => {
  function divisionModel(owned, required, activeOnly = false) {
    const candidates = owned.map((row,index) => ({row,index})).filter(({row}) => !activeOnly || row.some(Boolean));
    const needed = required.flatMap((checked,index) => checked ? [index] : []);
    const missing = candidates.flatMap(({row,index}) => needed.filter(project => !row[project]).map(project => [index,project]));
    const rejected = new Set(missing.map(pair => pair[0]));
    return {candidates:candidates.map(item => item.index),needed,missing,rejected:[...rejected],good:candidates.filter(item => !rejected.has(item.index)).map(item => item.index)};
  }
  function closure(start, dependencies) {
    const current = new Set(start); const rounds = [{attributes:[...current],rules:[]}];
    while (true) {
      const rules = [];
      for (const [left,right] of dependencies) if ([...left].every(attribute => current.has(attribute))) {
        const added = [...right].filter(attribute => !current.has(attribute));
        if(added.length) {added.forEach(attribute => current.add(attribute));rules.push(`${left} → ${right}（加入${added.join(",")}）`);}
      }
      if(!rules.length)break;
      rounds.push({attributes:[...current].sort(),rules});
    }
    return rounds;
  }
  function conflicts(schedule) {
    const tokens = schedule.trim().split(/[\s,，;；]+/).filter(Boolean);
    if(!tokens.length || tokens.length>60)throw Error("请输入1至60个R/W动作，例如 R1(A) W2(A)。");
    const actions = tokens.map(token => {
      const match = /^([RW])([1-6])\(([A-Z])\)$/i.exec(token);
      if(!match)throw Error(`无法识别${token}；只支持R1(A)、W2(B)等读写动作，事务编号1至6。`);
      return {kind:match[1].toUpperCase(),transaction:Number(match[2]),item:match[3].toUpperCase()};
    });
    const nodes = [...new Set(actions.map(action => action.transaction))].sort(); const edges = new Map();
    for(let left=0;left<actions.length;left++)for(let right=left+1;right<actions.length;right++){
      const first=actions[left],second=actions[right];
      if(first.transaction!==second.transaction && first.item===second.item && (first.kind==="W" || second.kind==="W")){
        const key=`${first.transaction}:${second.transaction}`;
        if(!edges.has(key))edges.set(key,{from:first.transaction,to:second.transaction,reasons:[]});
        edges.get(key).reasons.push(`${tokens[left]} 在 ${tokens[right]} 之前（位置${left+1}→${right+1}）`);
      }
    }
    const indegree=new Map(nodes.map(node=>[node,0]));for(const edge of edges.values())indegree.set(edge.to,indegree.get(edge.to)+1);
    const ready=nodes.filter(node=>indegree.get(node)===0),order=[];
    while(ready.length){const current=ready.shift();order.push(current);for(const edge of edges.values())if(edge.from===current){indegree.set(edge.to,indegree.get(edge.to)-1);if(indegree.get(edge.to)===0)ready.push(edge.to);}}
    return {nodes,edges:[...edges.values()],order,cyclic:order.length!==nodes.length};
  }
  function ioCost(outer,inner,tuples){return {page:outer+outer*inner,tuple:outer+tuples*inner,merge:5*(outer+inner)};}
  const model={divisionModel,closure,conflicts,ioCost};
  if(typeof module!=="undefined" && module.exports)module.exports=model;
  if(typeof window==="undefined")return;
  let root,tools,current="division",revision=0;
  let owned=[[true,true,false,false],[true,false,true,false],[true,true,true,true],[false,false,false,false]];
  let required=[true,true,false,false],activeOnly=false;
  let fdStart=["A","F"],fdDependencies=[["AB","C"],["AD","E"],["B","D"],["AF","B"]],fdStep=0;
  let schedule="R1(A) W2(A) R2(B) W1(B)";
  const tabs={division:"除法与缺项",sql:"SQL计数与NULL",fd:"闭包推导",transaction:"冲突图",io:"查询I/O成本",index:"B+树范围访问",parallel:"MapReduce工作流",er:"基数与转表"};
  function shell(){
    revision++;
    root.innerHTML=`<span class="eyebrow">SEE THE INTERMEDIATE RESULTS</span><h1>不是放大公式，是看见它怎么动。</h1><p class="muted">点名单、改配对、追踪中间表。核心工坊真实重算；SQL示例通过本机SQLite执行，其余是明确写出规则的教学模型，不冒充完整DBMS。</p><div class="visual-tabs">${Object.entries(tabs).map(([id,title])=>`<button data-workshop="${id}" class="${current===id ? "active" : ""}">${title}</button>`).join("")}</div><section class="card" id="workshop"></section>`;
    ({division,sql,fd,transaction,io,index,parallel,er})[current]();
  }
  function division(){
    const result=divisionModel(owned,required,activeOnly);
    const people=["小鱼①","小鱼②","阿岛③","空空④"],boats=["红船a","红船b","绿船c","蓝船d"];
    document.querySelector("#workshop").innerHTML=`<h2>“所有”就是：找不到一个没打上的卡。</h2><p class="muted">每个人是一行，每艘船是一列。点击格子改变是否预订；勾选船名改变必需清单。包括两位同名者，身份仍按①②区分。</p><div class="actions"><label><input id="active-domain" type="checkbox" ${activeOnly ? "checked" : ""}> 仅以实际有预订的人为候选（标准活跃域除法）</label><button class="small" id="empty-requirements">把必需清单清空</button><button class="small" id="reset-division">恢复示例</button></div><div class="matrix" style="grid-template-columns:1.15fr repeat(4,1fr)"><div class="heading">候选人 / 必需船</div>${boats.map((name,index)=>`<div class="heading"><label><input type="checkbox" data-required="${index}" ${required[index] ? "checked" : ""}> ${name}</label></div>`).join("")}${people.map((name,row)=>`<div class="heading">${name}</div>${boats.map((boat,column)=>`<button data-pair="${row}:${column}" class="${owned[row][column] ? "on" : required[column] ? "missing" : ""}" aria-pressed="${owned[row][column]}" aria-label="${name}与${boat}：${owned[row][column] ? "已预订" : "未预订"}">${owned[row][column] ? "✓ 已订" : required[column] ? "✕ 缺项" : "—"}</button>`).join("")}`).join("")}</div>
      <div class="pipeline"><div class="pipe"><b>① 候选全集 C</b><br>${result.candidates.map(index=>people[index]).join("、") || "空"}</div><span class="arrow">→</span><div class="pipe"><b>② 必须完成 C×B</b><br>${result.candidates.length}人 × ${result.needed.length}艘 = ${result.candidates.length*result.needed.length}个配对</div><span class="arrow">→</span><div class="pipe"><b>③ 实际未完成 (C×B)−A</b><br>${result.missing.length}个缺项<br>${result.missing.map(([person,boat])=>`${people[person]}缺${boats[boat]}`).join("；") || "没有缺项"}</div><span class="arrow">→</span><div class="pipe"><b>④ 删掉有缺项的人</b><br>${result.good.map(index=>people[index]).join("、") || "无人合格"}</div></div><div class="formula">Good = C − π_sid((C × B) − A)</div><div class="notice">${result.needed.length ? "除法只要求不缺项，允许额外预订。若题目说恰好这些，还要排除额外船。" : "必需清单为空！没有人能缺少清单中的项目，所以所有当前候选都合格。切换候选域，观察从未预订者是否被纳入。"}<br>本模型以课件除法为依据，缺项展开与空集边界为推导补充，不声称这些自编数据印在原页。</div>${tools.sourceButtons({chapter:3,pages:[54,55,57,58,59]})}`;
  }
  async function sql(){
    const target=document.querySelector("#workshop");
    target.innerHTML=`<h2>同样一行NULL，为什么COUNT会差这么多？</h2><p class="muted">切换真实SQL，直接查看公开供应商数据。注意空店⑤与有报价但cost为NULL的供应商④，不是同一种“没有”。</p><div class="filters"><label>计数对象<select id="count-kind"><option value="*">COUNT(*) 数行</option><option value="C.pid">COUNT(C.pid) 数报价记录</option><option value="C.cost">COUNT(C.cost) 数已知价格</option></select></label><button id="run-count" class="primary">执行并看差别</button></div><pre id="count-query" class="formula"></pre><div id="count-result"></div><div class="two-col"><div class="reason"><b>COUNT(*)为什么把空店也算成1？</b>LEFT JOIN为了保留左侧供应商，造了一条右侧全NULL的补空行。它仍然是“1行”，但不是“1条真实报价”。</div><div class="reason"><b>COUNT(C.cost)为什么可能少算报价？</b>Catalog里有真实的(sid,pid)记录，但价格未知。COUNT(列)忽略NULL，所以不能用价格列计供应关系。</div></div><h3>NOT IN的未知值：逐项拆开看</h3><div class="pipeline"><div class="pipe">3 NOT IN (1,NULL)<br>相当于两个条件都成立</div><span class="arrow">→</span><div class="pipe">3≠1：TRUE<br>3≠NULL：UNKNOWN</div><span class="arrow">→</span><div class="pipe">TRUE AND UNKNOWN<br>＝UNKNOWN<br>WHERE只保留TRUE，所以被过滤</div></div><p class="muted">上面NOT IN小模型解释三值逻辑；下方按钮也能用真实SQLite核对。不要把UNKNOWN说成“肯定等于1”。</p><button id="verify-null">真实执行NOT IN对照</button><div id="null-result"></div>${tools.sourceButtons({chapter:4,pages:[19,20,39,51,60,64,72]})}`;
    await countQuery();
  }
  async function countQuery(){
    const select=document.querySelector("#count-kind");if(!select)return;
    const expression=`SELECT S.sid,S.sname,COUNT(${select.value}) AS n\nFROM Suppliers S LEFT JOIN Catalog C ON C.sid=S.sid\nGROUP BY S.sid,S.sname ORDER BY S.sid`;
    document.querySelector("#count-query").textContent=expression;
    const version=revision;
    try{const result=await tools.api("/api/run",{expression,kind:"sql"});if(version===revision)document.querySelector("#count-result").innerHTML=tools.table(result);}
    catch(error){if(version===revision)document.querySelector("#count-result").textContent=error.message;}
  }
  function fd(){
    const rounds=closure(fdStart,fdDependencies);fdStep=Math.min(fdStep,rounds.length-1);
    const state=rounds[fdStep];
    document.querySelector("#workshop").innerHTML=`<h2>闭包像一串钥匙：拿到新钥匙，才能开下一扇门。</h2><p class="muted">点击属性选择起点；每步按规则列表顺序扫描，可在同轮继续使用刚拿到的属性。直到一整轮无新增才停止。默认依赖来自T6 p.34。</p><div class="attr-cloud">${[..."ABCDEF"].map(attribute=>`<button class="attribute ${fdStart.includes(attribute) ? "on" : ""}" data-fd-start="${attribute}" aria-pressed="${fdStart.includes(attribute)}">${attribute}</button>`).join("")}</div><label>自定义FD（本模型仅支持A–F属性）<input type="text" id="fd-input" style="width:100%" value="${tools.escape(fdDependencies.map(([left,right])=>`${left}->${right}`).join(", "))}"></label><button id="apply-fd" style="margin-top:12px">应用依赖并重新推导</button><div class="pipeline">${fdDependencies.map(([left,right])=>`<div class="pipe" style="background:${[...left].every(attribute=>state.attributes.includes(attribute)) ? "#deecd6" : "#f2ede7"}"><b>${left} → ${right}</b><br>${[...left].every(attribute=>state.attributes.includes(attribute)) ? "前提已齐，可以使用" : "前提未齐，先等钥匙"}</div>`).join("")}</div><div class="formula">起点 X={${fdStart.join(",")}}\n当前第${fdStep}轮：X⁺暂有 {${state.attributes.join(",")}}</div><div class="attr-cloud">${[..."ABCDEF"].map(attribute=>`<span class="attribute ${state.attributes.includes(attribute) ? "on" : ""}">${attribute}${state.attributes.includes(attribute) ? " ✓" : " ?"}</span>`).join("")}</div><ol class="steps">${rounds.slice(1,fdStep+1).flatMap(round=>round.rules).map(rule=>`<li>${rule}</li>`).join("")}</ol><div class="actions"><button id="fd-prev" ${fdStep===0 ? "disabled" : ""}>上一步</button><button id="fd-next" ${fdStep+1===rounds.length ? "disabled" : ""}>推下一轮 →</button><button id="fd-finish">推到不再变化</button></div><div class="notice">${fdStep===rounds.length-1 ? `已到不动点：{${rounds.at(-1).attributes.join(",")}}。${rounds.at(-1).attributes.length===6 ? "能决定全部A–F，是超键；是否为候选键还需检查最小性。" : "仍推不出全部A–F，不是本关系的超键。"}` : "现在只是中间状态，不能提前断言闭包已经算完。"}</div>${tools.sourceButtons({chapter:6,pages:[32,33,34,44]})}`;
  }
  function transaction(){
    const target=document.querySelector("#workshop");
    target.innerHTML=`<h2>冲突可串行化：箭头有没有绕回自己？</h2><p class="muted">输入按发生顺序排列的读写动作。只有不同事务、同一对象、至少一个写，才连有向边。支持1–6号事务，不模拟提交、回滚、锁或视图可串行化。</p><label>调度<input type="text" id="schedule-input" style="width:100%" value="${tools.escape(schedule)}"></label><div class="actions" style="margin-top:12px"><button id="apply-schedule" class="primary">画冲突图</button><button id="cycle-example">有环示例</button><button id="acyclic-example">无环示例</button></div><div id="conflict-view"></div>${tools.sourceButtons({chapter:12,pages:[41,48,51,57,58]})}`;
    drawConflicts();
  }
  function drawConflicts(){
    const target=document.querySelector("#conflict-view");
    try{
      const result=conflicts(schedule),nodes=result.nodes;
      const positions=new Map(nodes.map((node,index)=>[node,{x:300+200*Math.cos(2*Math.PI*index/nodes.length-Math.PI/2),y:175+110*Math.sin(2*Math.PI*index/nodes.length-Math.PI/2)}]));
      target.innerHTML=`<svg class="graph" viewBox="0 0 600 350" role="img" aria-label="${result.cyclic ? "冲突图有环" : "冲突图无环"}"><defs><marker id="conflict-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="#89719b"/></marker></defs>${result.edges.map(edge=>{const from=positions.get(edge.from),to=positions.get(edge.to),dx=to.x-from.x,dy=to.y-from.y,length=Math.hypot(dx,dy),offset=12;const sx=from.x+dx/length*31-dy/length*offset,sy=from.y+dy/length*31+dx/length*offset,ex=to.x-dx/length*35-dy/length*offset,ey=to.y-dy/length*35+dx/length*offset;return `<path d="M${sx} ${sy} L${ex} ${ey}" stroke="#89719b" stroke-width="3" marker-end="url(#conflict-arrow)"/>`;}).join("")}${nodes.map(node=>{const position=positions.get(node);return `<circle cx="${position.x}" cy="${position.y}" r="30" fill="#deead9" stroke="#79916b" stroke-width="2"/><text x="${position.x}" y="${position.y+6}" text-anchor="middle" font-size="18">T${node}</text>`;}).join("")}</svg><div class="notice">${result.cyclic ? "有环：不存在保持所有冲突先后关系的串行序，不冲突可串行化。注意这不等同于已经判定所有形式的可串行化。" : `无环：冲突可串行化。一个可行拓扑序是 ${result.order.map(node=>`T${node}`).join(" → ")}。有边也能无环，并不要求完全没有冲突。`}</div><div class="two-col">${result.edges.map(edge=>`<div class="reason"><b>T${edge.from} → T${edge.to} 的证据</b>${edge.reasons.map(reason=>tools.escape(reason)).join("<br>")}</div>`).join("") || '<p class="muted">没有跨事务冲突边。</p>'}</div>`;
    }catch(error){target.textContent=error.message;}
  }
  function io(){
    document.querySelector("#workshop").innerHTML=`<h2>别只记一个乘号，先看外循环单位。</h2><p class="muted">改页数与元组数，比较真实公式。这里固定每次内表扫描不复用缓存、忽略结果写回；排序成本按题设4B，最后再归并扫描。不是任意机器的精确耗时预测。</p><div class="visual-form"><label>外表页数 M<input id="io-outer" type="number" min="1" max="1000000" value="1000"></label><label>内表页数 N<input id="io-inner" type="number" min="1" max="1000000" value="200"></label><label>外表元组数 T<input id="io-tuples" type="number" min="1" max="100000000" value="10000"></label><button id="recompute-io">重算并比较</button></div><div id="io-result"></div>${tools.sourceButtons({chapter:10,pages:[20,22,24,25,30]})}`;costs();
  }
  function costs(){
    const values=["io-outer","io-inner","io-tuples"].map(id=>Number(document.getElementById(id).value));
    if(values.some(value=>!Number.isSafeInteger(value)||value<1) || values[0]>1e6 || values[1]>1e6 || values[2]>1e8){document.querySelector("#io-result").textContent="请输入范围内正整数。";return;}
    const [outer,inner,tuples]=values,result=ioCost(...values),maximum=Math.max(...Object.values(result));
    document.querySelector("#io-result").innerHTML=`<div class="pipeline"><div class="pipe"><b>按页嵌套</b><br>先扫M页 + M次扫N页<br>${outer}+${outer}×${inner}<br><strong>${result.page.toLocaleString()} I/O</strong></div><div class="pipe"><b>按元组嵌套</b><br>先扫M页 + T次扫N页<br>${outer}+${tuples}×${inner}<br><strong>${result.tuple.toLocaleString()} I/O</strong></div><div class="pipe"><b>排序归并</b><br>排序4(M+N) + 归并(M+N)<br>5×(${outer}+${inner})<br><strong>${result.merge.toLocaleString()} I/O</strong></div></div>${[["页循环",result.page],["元组循环",result.tuple],["排序归并",result.merge]].map(([label,value])=>`<p class="muted">${label} · ${value.toLocaleString()}<span style="display:block;height:22px;min-width:2px;width:${value/maximum*100}%;border-radius:5px;background:#a5bda0"></span></p>`).join("")}<div class="notice">图条是线性相对成本，不是对数坐标。若小条几乎看不见，说明相差很多；数值仍直接标出。现实中还需考虑缓冲区、聚簇、键与排序条件。</div>`;
  }
  function index(){
    document.querySelector("#workshop").innerHTML=`<h2>范围查找像沿着有序书架走。</h2><p class="muted">教学静态B+树：根保存叶页的分隔键，叶页每页4项，共32个键。调区间，看看先定位到哪页、再沿叶链读到哪页。只模拟静态访问，不冒充完整插入/删除算法或真实磁盘缓存。</p><div class="visual-form"><label>范围下界<input id="range-low" type="number" min="1" max="32" value="7"></label><label>范围上界<input id="range-high" type="number" min="1" max="32" value="13"></label><button id="range-run">追踪读页</button></div><div id="index-view"></div>${tools.sourceButtons({chapter:9,pages:[18,19,20,21,22,23,25,28]})}`;range();
  }
  function range(){
    const low=Number(document.querySelector("#range-low").value),high=Number(document.querySelector("#range-high").value),target=document.querySelector("#index-view");
    if(!Number.isInteger(low)||!Number.isInteger(high)||low<1||high>32||low>high){target.textContent="请输入1至32的闭区间，下界不大于上界。";return;}
    const first=Math.floor((low-1)/4),last=Math.floor((high-1)/4);
    target.innerHTML=`<div class="formula">根节点分隔键：[5 | 9 | 13 | 17 | 21 | 25 | 29]\n从根查找下界${low} → 叶页${first+1} → 沿右邻指针读到叶页${last+1}</div><div class="pipeline">${Array.from({length:8},(_,page)=>`<div class="pipe" style="min-width:100px;background:${page>=first && page<=last ? "#d4e5c9" : "#f1f0e8"}"><b>叶页${page+1}</b><br>${Array.from({length:4},(_,offset)=>{const key=page*4+offset+1;return `<span style="display:inline-block;padding:3px;color:${key>=low&&key<=high ? "#244f33" : "#999"};font-weight:${key>=low&&key<=high ? "700" : "400"}">${key}</span>`;}).join("")}<br>→ 右邻</div>`).join("")}</div><div class="notice">根未缓存、每个叶页读一次时：1个根页 + ${last-first+1}个叶页 = ${last-first+2}次索引页读取。命中${high-low+1}个键。若叶项是rid而非完整记录，还须另算回表数据页，不能把这个数字当全部查询代价。</div>`;
  }
  function parallel(){
    document.querySelector("#workshop").innerHTML=`<h2>一堆词怎么变成按词分组的票？</h2><p class="muted">本地模拟map→shuffle→reduce，不是真的启动Spark集群。输入空格分隔的英文词，按小写统一，最多100个词。输入变化会实际重算分组与计数。</p><label>原始输入<input type="text" id="word-input" style="width:100%" value="cat dog cat sql cat dog red sql"></label><button id="run-words" style="margin-top:12px">把票分堆</button><div id="word-view"></div>${tools.sourceButtons({chapter:11,pages:[26,27,28,29,30,31,32,59,60,65,66]})}`;words();
  }
  function words(){
    const text=document.querySelector("#word-input").value.trim().toLowerCase(),words=text ? text.split(/\s+/) : [];
    const target=document.querySelector("#word-view");
    if(words.length>100 || words.some(word=>!/^\w{1,25}$/.test(word))){target.textContent="请用最多100个英文字母/数字词，每词最多25字符。";return;}
    const groups=new Map();for(const word of words){if(!groups.has(word))groups.set(word,[]);groups.get(word).push(1);}
    target.innerHTML=`<div class="pipeline"><div class="pipe"><b>① map：每词一张票</b><br>${words.map(word=>`(${word},1)`).join(" ") || "空"}</div><span class="arrow">→</span><div class="pipe"><b>② shuffle：相同key归堆</b><br>${[...groups].map(([word,values])=>`${word} : [${values.join(",")}]`).join("<br>") || "无分组"}</div><span class="arrow">→</span><div class="pipe"><b>③ reduce：每堆求和</b><br>${[...groups].map(([word,values])=>`${word} → ${values.length}`).join("<br>") || "空结果"}</div></div><p class="muted">${words.length}张票最终仍贡献${[...groups.values()].reduce((total,values)=>total+values.length,0)}次计数。shuffle不是简单删除重复；直接删票会丢失频次。</p><div class="formula">RDD filter/map：先构造血缘计划 → action请求结果 → 才触发计算\n丢分区：根据血缘与仍可用输入重算，不是用0填空。</div>`;
  }
  function er(){
    document.querySelector("#workshop").innerHTML=`<h2>“必须”与“只能”，是两条不同的规矩。</h2><p class="muted">固定三位员工、两个部门。改变员工侧最小/最大参与数，点击格子连接员工与部门，立即检查。此矩阵是约束检查模型，不代替课程的正式ER绘图记法。</p><div class="actions"><label><input id="er-required" type="checkbox" checked> 必须（每员工至少一个部门）</label><label><input id="er-single" type="checkbox" checked> 只能（每员工至多一个部门）</label></div><div id="er-matrix"></div><div id="er-result"></div>${tools.sourceButtons({chapter:1,pages:[63,69,70,71,72]})}<p class="muted">转表提示：若员工侧恰好一个部门，可在员工表放部门外键并设NOT NULL；但不自动保证每个部门都有员工。应用层显示的关系，也不能代替数据库最终约束。</p>`;
    erMatrix();
  }
  let erPairs=[[true,false],[false,true],[false,false]];
  function erMatrix(){
    document.querySelector("#er-matrix").innerHTML=`<div class="matrix" style="grid-template-columns:1fr 1fr 1fr"><div class="heading">员工</div><div class="heading">部门D1</div><div class="heading">部门D2</div>${erPairs.map((row,index)=>`<div class="heading">员工${index+1}</div>${row.map((on,column)=>`<button data-er-pair="${index}:${column}" class="${on ? "on" : ""}" aria-pressed="${on}">${on ? "✓ 已连接" : "点击连接"}</button>`).join("")}`).join("")}</div>`;
    checkEr();
  }
  function checkEr(){
    const minimum=document.querySelector("#er-required").checked,maximum=document.querySelector("#er-single").checked;
    document.querySelector("#er-result").innerHTML=erPairs.map((row,index)=>{const count=row.filter(Boolean).length;const issues=[];if(minimum&&count<1)issues.push("缺少必须的参与");if(maximum&&count>1)issues.push("超过最多一个的限制");return `<div class="reason ${issues.length ? "wrong-reason" : ""}"><b>员工${index+1}：${count}个部门</b>${issues.join("；") || "满足当前员工侧规则"}</div>`;}).join("");
  }
  function bind(){
    root.onclick=async event=>{
      const button=event.target.closest("button");if(!button || button.disabled)return;
      if(button.dataset.workshop){current=button.dataset.workshop;shell();}
      if(button.dataset.pair){const [row,column]=button.dataset.pair.split(":").map(Number);owned[row][column]=!owned[row][column];division();}
      if(button.id==="empty-requirements"){required=required.map(()=>false);division();}
      if(button.id==="reset-division"){owned=[[true,true,false,false],[true,false,true,false],[true,true,true,true],[false,false,false,false]];required=[true,true,false,false];activeOnly=false;division();}
      if(button.id==="run-count")await countQuery();
      if(button.id==="verify-null"){
        const version=revision;try{const result=await tools.api("/api/run",{kind:"sql",expression:"SELECT 3 NOT IN (1,NULL) AS not_in_result, NOT EXISTS(SELECT 1 WHERE 3=1 OR 3=NULL) AS not_exists_result"});if(version===revision)document.querySelector("#null-result").innerHTML=tools.table(result);}catch(error){if(version===revision)document.querySelector("#null-result").textContent=error.message;}
      }
      if(button.dataset.fdStart){const attribute=button.dataset.fdStart;fdStart=fdStart.includes(attribute) ? fdStart.filter(item=>item!==attribute) : [...fdStart,attribute].sort();fdStep=0;fd();}
      if(button.id==="apply-fd"){
        const input=document.querySelector("#fd-input"),value=input.value.toUpperCase().replace(/→/g,"->");
        const parts=value.split(/[,，;；]/).map(item=>item.trim()).filter(Boolean);
        if(parts.length>20 || parts.some(item=>!/^([A-F]+)\s*->\s*([A-F]+)$/.test(item))){input.setCustomValidity("请输入A–F组成的FD，例如AB->C, B->D；最多20条。");input.reportValidity();return;}
        fdDependencies=parts.map(item=>item.split("->").map(side=>side.trim()));fdStep=0;fd();
      }
      if(button.id==="fd-prev"){fdStep--;fd();}if(button.id==="fd-next"){fdStep++;fd();}if(button.id==="fd-finish"){fdStep=closure(fdStart,fdDependencies).length-1;fd();}
      if(button.id==="apply-schedule"){schedule=document.querySelector("#schedule-input").value;drawConflicts();}
      if(button.id==="cycle-example"){schedule="R1(A) W2(A) R2(B) W1(B)";transaction();}
      if(button.id==="acyclic-example"){schedule="R1(A) W1(A) R2(A) W2(B) R3(B)";transaction();}
      if(button.id==="recompute-io")costs();if(button.id==="range-run")range();if(button.id==="run-words")words();
      if(button.dataset.erPair){const [row,column]=button.dataset.erPair.split(":").map(Number);erPairs[row][column]=!erPairs[row][column];erMatrix();}
    };
    root.onchange=event=>{
      if(event.target.dataset.required!==undefined){required[Number(event.target.dataset.required)]=event.target.checked;division();}
      if(event.target.id==="active-domain"){activeOnly=event.target.checked;division();}
      if(event.target.id==="count-kind")countQuery();
      if(["er-required","er-single"].includes(event.target.id))checkEr();
    };
  }
  window.IslandVisuals={...model,dispose(){revision++;if(root){root.onclick=null;root.onchange=null;}},render(element,helpers){root=element;tools=helpers;bind();shell();}};
})();
