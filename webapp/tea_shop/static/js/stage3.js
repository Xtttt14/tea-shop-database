'use strict';

function welcome(){
  $('#content').innerHTML=`<div class="welcome-hero">
    <div class="welcome-intro"><p class="eyebrow">CHAXU TEA HOUSE</p><h1>茶序</h1>
      <p>浏览今日茶单，会员可在线点单。</p></div>
    <div class="welcome-art" aria-hidden="true"><span class="art-ring"></span><span class="cup"></span></div>
    </div><div class="portal-grid" aria-label="选择登录方式">
      <button class="portal-card" data-view="menu"><span>游客进入</span><small>浏览饮品和价格</small><b aria-hidden="true">→</b></button>
      <button class="portal-card" data-portal="member"><span>用户登录</span><small>自提点单、跟踪订单与积分</small><b aria-hidden="true">→</b></button>
    </div><p class="staff-entrance"><button class="staff-login" data-portal="staff">门店人员登录</button></p>`;
}

async function points(){
  const d=await api('/me/points');
  const next=Math.max(0,100-d.member.Points);
  const kinds={EARN:'订单入账',REDEEM:'兑换扣减',ADJUST:'积分调整'};
  $('#content').innerHTML=hero('我的积分','交付完成后，每满 1 元商品实付累计 1 分。')+`
    <div class="stats"><div class="stat"><small>当前积分</small><strong>${d.member.Points}</strong></div>
    <div class="stat"><small>会员等级</small><strong>${esc(d.tier)}会员</strong></div>
    <div class="stat"><small>${next?'距金卡':'金卡权益'}</small><strong>${next?next+' 分':'满 ¥60 九折'}</strong></div></div>
    <div class="panel"><h2>积分明细</h2><p>普通会员商品满 ¥60 享 95 折，100 积分起升级金卡，商品满 ¥60 享 9 折。</p>
    <div class="table-wrap"><table><thead><tr><th>时间</th><th>来源</th><th>类型</th><th>积分变化</th></tr></thead>
    <tbody>${d.items.map(i=>`<tr><td>${esc(i.OccurredAt?.replace('T',' ')||'—')}</td><td>${esc(i.OrderNo||(i.ExchangeID?'兑换 '+i.ExchangeID:'调整'))}</td>
    <td>${esc(kinds[i.Kind]||i.Kind)}</td><td><strong>${i.Delta>0?'+':''}${i.Delta}</strong></td></tr>`).join('')}</tbody></table></div>
    ${d.items.length?'':'<p class="empty">暂无积分记录。</p>'}</div>`;
}

let salesRange={start:'',end:''};
async function sales(){
  const query=salesRange.start?'?'+new URLSearchParams(salesRange):'';
  const data=await api('/admin/sales'+query);
  const totals=data.summary;
  $('#content').innerHTML=hero('经营概览','按完成日期查看订单量、商品销量与实收。')+`
    <form id="sales-range" class="toolbar date-toolbar">
      <label>开始日期<input name="start" type="date" value="${esc(salesRange.start)}" required></label>
      <label>结束日期<input name="end" type="date" value="${esc(salesRange.end)}" required></label>
      <button>查询</button><button type="button" class="quiet" data-stage="sales-reset">全部历史</button>
    </form>
    <div class="stats"><div class="stat"><small>完成订单</small><strong>${totals.OrderCount}</strong></div>
    <div class="stat"><small>售出杯数</small><strong>${totals.SalesQuantity}</strong></div>
    <div class="stat"><small>实收（元）</small><strong>${money(totals.ReceiptTotal)}</strong></div></div>
    <div class="panel panel-gap"><h2>每日经营</h2><div class="table-wrap"><table>
    <thead><tr><th>日期</th><th>订单数</th><th>商品原额</th><th>优惠</th><th>实收</th></tr></thead>
    <tbody>${data.items.map(r=>`<tr><td>${esc(r.SalesDate)}</td><td>${r.OrderCount}</td><td>¥${money(r.GoodsTotal)}</td><td>¥${money(r.DiscountTotal)}</td><td>¥${money(r.ReceiptTotal)}</td></tr>`).join('')}</tbody>
    </table></div>${data.items.length?'':'<p class="empty">所选时段没有已完成订单。</p>'}</div>
    <div class="panel"><h2>商品销量</h2><div class="table-wrap"><table>
    <thead><tr><th>商品</th><th>杯数</th><th>商品原额</th><th>订单数</th></tr></thead>
    <tbody>${data.products.map(r=>`<tr><td>${esc(r.ProductName)}</td><td>${r.SalesQuantity}</td><td>¥${money(r.SalesAmount)}</td><td>${r.OrderCount}</td></tr>`).join('')}</tbody>
    </table></div></div>`;
}

async function staff(){
  const rows=(await api('/admin/staff')).items;
  const jobs={CASHIER:'收银',MAKER:'制作',STOCK:'库存',RIDER:'配送'};
  $('#content').innerHTML=hero('员工权限','为店员分配收银或制作权限。保存后，下次操作即按新权限执行。')+`
    <div class="staff-grid">${rows.map(r=>`<form class="panel staff-form" data-staff-account="${r.AccountID}">
      <div class="row"><h2>${esc(r.EmployeeName)}</h2><small>${r.IsActive?'在职':'停用'}</small></div>
      <p class="muted">${esc(r.LoginName)} · ${esc(jobs[r.Job]||r.Job)}</p>
      <label class="checkbox"><input name="cashier" type="checkbox" ${r.Cashier?'checked':''}>收银与交付</label>
      <label class="checkbox"><input name="make" type="checkbox" ${r.Make?'checked':''}>制作与出餐</label>
      <button type="submit">保存权限</button></form>`).join('')}</div>
    ${rows.length?'':'<div class="panel empty">暂无可授权的店员账号。</div>'}`;
}

function restockLine(){
  return `<div class="recipe-row"><select aria-label="补货物料" required><option value="">选择物料</option>
    ${state.ingredients.map(i=>`<option value="${i.IngredientID}">${esc(i.IngredientName)}（${esc(i.Unit)}）</option>`).join('')}</select>
    <input aria-label="补货数量" type="number" min=".001" step=".001" placeholder="数量" required>
    <button type="button" class="danger" data-stage="remove-restock-line" aria-label="移除此行">×</button></div>`;
}

async function restocks(){
  const data=await api('/admin/restocks');
  $('#content').innerHTML=hero('补货单','按物料填单，到货后确认入库。')+`
    <div class="panel"><div class="section-title"><h2>补货记录</h2><button data-stage="new-restock">新建补货单</button></div>
    <div class="table-wrap"><table><thead><tr><th>编号</th><th>物料与数量</th><th>备注</th><th>状态</th><th>入库时间</th><th>操作</th></tr></thead>
    <tbody>${data.items.map(r=>`<tr><td>#${r.RestockID}</td><td>${r.Lines.map(i=>esc(i.IngredientName)+' '+esc(i.Quantity)+' '+esc(i.Unit)).join('<br>')}</td>
    <td>${esc(r.Note)}</td><td>${r.Status==='RECEIVED'?'已入库':'待入库'}</td><td>${esc(r.ReceivedAt?.replace('T',' ')||'—')}</td>
    <td>${r.Status==='PENDING'?`<button class="quiet" data-stage="receive" data-doc="${r.RestockID}">确认入库</button>`:'—'}</td></tr>`).join('')}</tbody></table></div>
    ${data.items.length?'':'<p class="empty">暂无补货单。</p>'}</div>`;
}

const stockWithControls=views.stock;
views.stock=async function(){
  await stockWithControls();
  const rows=(await api('/admin/stock-audit')).items;
  const operations={INSERT:'建立库存',DELETE:'删除库存',INCREASE:'增加',DECREASE:'减少',RESERVE:'预留',RELEASE:'释放'};
  $('#content').insertAdjacentHTML('beforeend',`
    <div class="panel"><h2>近期库存审计</h2><div class="table-wrap"><table>
    <thead><tr><th>时间</th><th>物料</th><th>操作</th><th>现存变化</th><th>预留变化</th><th>经办</th></tr></thead>
    <tbody>${rows.map(r=>`<tr><td>${esc(r.OccurredAt.replace('T',' '))}</td><td>${esc(r.IngredientName||r.IngredientID)}</td>
    <td>${esc(operations[r.Operation]||r.Operation)}</td><td>${esc(r.BeforeQuantity??'—')} → ${esc(r.AfterQuantity??'—')}</td>
    <td>${esc(r.BeforeReserved??'—')} → ${esc(r.AfterReserved??'—')}</td>
    <td>${esc(r.EmployeeName||(r.AccountID?'会员操作':'系统'))}</td></tr>`).join('')}</tbody></table></div></div>`);
};

Object.assign(views,{welcome,points,sales,staff,restocks});
document.addEventListener('click',async event=>{
  const b=event.target.closest('[data-stage]');
  if(!b)return;
  b.disabled=true;
  try{
    if(b.dataset.stage==='sales-reset'){salesRange={start:'',end:''};await sales();}
    if(b.dataset.stage==='product-stock'){
      modal('按配方调整库存',`<form id="product-stock-form" data-product-id="${b.dataset.id}">
        <label>调整杯数<input name="quantity" type="number" step="1" min="-100000" max="100000" required></label>
        <label>调整原因<input name="note" maxlength="200" required></label>
        <p class="hint">正数增加用料，负数扣减。调整会影响共用这些原料的其他商品。</p><button>确认调整</button></form>`);
    }
    if(b.dataset.stage==='new-restock'){
      state.ingredients=(await api('/admin/ingredients')).items;
      modal('新建补货单',`<form id="restock-form"><div id="restock-lines">${restockLine()}</div>
        <label>备注<input name="note" maxlength="200" required></label>
        <div class="actions"><button type="button" class="quiet" data-stage="add-restock-line">添加物料</button><button>保存待入库单据</button></div></form>`);
    }
    if(b.dataset.stage==='add-restock-line')$('#restock-lines').insertAdjacentHTML('beforeend',restockLine());
    if(b.dataset.stage==='remove-restock-line'&&$('#restock-lines').children.length>1)b.parentElement.remove();
    if(b.dataset.stage==='receive'){
      const result=await api('/admin/restocks/'+b.dataset.doc+'/receive','POST',{});
      await restocks();
      notice(result.Changed?'补货单已入库。':'补货单已处理。');
    }
  }catch(error){notice(error.message,true);}
  finally{if(b.isConnected)b.disabled=false;}
});
document.addEventListener('submit',async event=>{
  const form=event.target;
  if(!form.matches('#sales-range,.staff-form,#restock-form,#product-stock-form'))return;
  event.preventDefault();
  const b=$('button[type="submit"]',form)||$('button:not([type="button"])',form);
  if(b)b.disabled=true;
  try{
    if(form.id==='sales-range'){
      const range=Object.fromEntries(new FormData(form));
      if(range.start>range.end)throw new Error('开始日期不能晚于结束日期。');
      salesRange=range;
      await sales();
    }else if(form.matches('.staff-form')){
      await api('/admin/staff/'+form.dataset.staffAccount+'/permissions','PUT',
        {cashier:form.elements.cashier.checked,make:form.elements.make.checked});
      notice('已保存店员权限。');
    }else if(form.id==='product-stock-form'){
      const quantity=Number(form.elements.quantity.value);
      await api('/admin/products/'+form.dataset.productId+'/stock-adjustment','POST',
        {quantity,note:form.elements.note.value});
      close();
      await products();
      notice('已按配方调整原料库存。');
    }else{
      const items=[...form.querySelectorAll('.recipe-row')].map(row=>({
        ingredient_id:Number($('select',row).value),quantity:$('input',row).value
      }));
      await api('/admin/restocks','POST',{note:form.elements.note.value,items});
      close();
      await restocks();
      notice('补货单已建立，等待确认入库。');
    }
  }catch(error){notice(error.message,true);}
  finally{if(b?.isConnected)b.disabled=false;}
});

(async()=>{
  try{
    await refreshIdentity();
    await navigate(landingView());
  }catch(error){
    notice(error.message,true);
    $('#content').innerHTML='<div class="panel empty">暂时无法加载门店，请稍后刷新。</div>';
  }
})();
