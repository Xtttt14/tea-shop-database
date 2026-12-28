'use strict';
const $ = (s, root=document) => root.querySelector(s);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = n => Number(n||0).toFixed(2);
const cartLineLimit = 99;
const cartLineLimitMessage = `同一商品规格、糖度和温度最多可选 ${cartLineLimit} 杯。`;
const state={actor:null,csrf:'',view:'welcome',portal:'member',category:'',catalog:[],cart:[],member:null,ingredients:[],edit:null};
const labels={PENDING:'待支付',PAID:'待制作',MAKING:'制作中',READY:'待取餐',COMPLETED:'已完成',CANCELLED:'已取消',REFUNDED:'已退款',DELIVERING:'配送中'};
const can=p=>state.actor?.permissions.includes(p);
const badge=s=>`<span class="badge ${esc(s)}">${esc(labels[s]||s)}</span>`;
function notice(message,error=false){const n=$('#notice');n.textContent=message;n.hidden=false;n.className=error?'error':'';n.scrollIntoView({block:'nearest'});}
async function api(path,method='GET',body,key){
  const headers={};if(method!=='GET'){headers['Content-Type']='application/json';headers['X-CSRF-Token']=state.csrf;headers['Idempotency-Key']=key||crypto.randomUUID();}
  const response=await fetch('/api'+path,{method,headers,body:method==='GET'?undefined:JSON.stringify(body||{})});
  const result=await response.json();if(!response.ok){const error=new Error(result.message+' · '+result.request_id.slice(0,8));error.code=result.code;throw error;}return result.data;
}
function header(){
  const a=state.actor;
  updateAssistant(a);
  $('#identity').innerHTML=a?`<strong>${esc(a.name)}</strong><span class="badge">${a.kind==='CUSTOMER'?'会员':can('MANAGE')?'店长':'店员'}</span><button class="quiet" data-action="logout">退出</button>`:'<small>欢迎，今天喝点什么？</small><button data-view="welcome">选择登录入口</button>';
  const links=[['menu',can('CASHIER')?'柜台点单':'今日菜单']];
  if(a&&(a.kind==='CUSTOMER'||can('CASHIER')))links.push(['orders',a.kind==='CUSTOMER'?'我的订单':'门店订单']);
  if(can('MAKE'))links.push(['queue','制作工作台']);
  if(a?.kind==='CUSTOMER')links.push(['points','我的积分']);
  if(can('MANAGE'))links.push(['products','商品与配方'],['stock','原料与库存'],['sales','经营概览'],['restocks','补货单'],['staff','员工权限']);
  $('#navigation').innerHTML=(state.view==='welcome'?[]:links).map(([id,label])=>`<button class="${state.view===id?'active':''}" data-view="${id}">${label}</button>`).join('');
  $('#breadcrumb').textContent=links.find(x=>x[0]===state.view)?.[1]||'欢迎';
  document.body.classList.toggle('is-welcome',state.view==='welcome');
}
function hero(title,description,english='CHAXU / EVERYDAY TEA'){return `<div class="hero"><div><p class="eyebrow">${english}</p><h1>${title}</h1><p>${description}</p></div><div class="hero-note"><b>鲜制一杯，慢享片刻</b><span>下单后到店自提。<br>开始制作前，可整单取消。</span></div></div>`;}
function modal(title,content){$('#dialog-content').innerHTML=`<div class="dialog-head"><h2>${title}</h2><button data-action="close" aria-label="关闭">×</button></div>${content}`;$('#dialog').showModal();}
function close(){if($('#dialog').open)$('#dialog').close();}
function auth(register=false,portal='member'){
  state.portal=portal;
  const title=register?'注册会员':portal==='staff'?'门店人员登录':'用户登录';
  modal(title,`
    ${portal==='member'?`<div class="auth-switch"><button type="button" class="${register?'secondary':''}" data-portal="member">登录</button><button type="button" class="${register?'':'secondary'}" data-action="register">新顾客建档</button></div>`:''}
    <form id="auth-form" data-register="${register}">
      <label>账号<input name="login" required maxlength="80" autocomplete="username"></label>
      ${register?'<label>称呼<input name="name" required maxlength="40"></label><label>联系方式<input name="phone" required maxlength="20" autocomplete="tel"></label>':''}
      <label>密码<input name="password" type="password" required ${register?'minlength="10"':''} maxlength="128" autocomplete="${register?'new-password':'current-password'}"></label>
      <button class="full">${register?'建立账号':'登录'}</button>
      <p id="form-error" class="form-error" role="alert"></p></form>`);
}
async function menu(){
  state.catalog=(await api('/catalog')).items;
  const categories=[...new Set(state.catalog.map(p=>p.CategoryName||'其他'))];
  const items=state.catalog.filter(p=>!state.category||(p.CategoryName||'其他')===state.category);
  const art={'纯茶系列':'green','鲜果茶':'fruit','奶茶系列':'milk'};
  const canBuildCart=!state.actor||state.actor.kind==='CUSTOMER'||can('CASHIER');
  $('#content').innerHTML=hero(can('CASHIER')?'柜台点单':'今日茶单','选择饮品、糖度和温度，到店取茶。')+`<div class="category-tabs" aria-label="饮品分类">${['',...categories].map(c=>`<button class="quiet" aria-pressed="${c===state.category}" data-category="${esc(c)}">${esc(c||'全部饮品')}</button>`).join('')}</div><div class="layout"><div class="products">${items.map(p=>`<article class="product"><div class="tea-art ${art[p.CategoryName]||'gold'}"><div class="cup" aria-hidden="true"></div></div><div class="product-body"><h3>${esc(p.ProductName)}</h3><p class="size">${esc(p.CupSize)} · ${esc(p.CategoryName||'现点现制')}${p.CanOrder?'':' · 暂时售罄'}</p><div class="product-bottom"><span class="price"><small>¥</small>${money(p.Price)}</span>${canBuildCart?`<button data-add="${p.ProductID}" ${p.CanOrder?'':'disabled'}>选这一杯 +</button>`:''}</div></div></article>`).join('')}</div><aside class="panel cart" id="cart"></aside></div>`;
  if(canBuildCart)renderCart();
  else $('#cart').innerHTML='<p class="empty">此账号可以浏览茶单，柜台点单由收银办理。</p>';
}
function options(values,selected){return values.map(v=>`<option ${v===selected?'selected':''}>${esc(v)}</option>`).join('');}
function renderCartItems(){
  const cart = $('#cart');
  const quantity = state.cart.reduce((total, item) => total + item.quantity, 0);
  const subtotal = state.cart.reduce((total, item) => total + Number(item.Price) * item.quantity, 0);
  $('.cart-items', cart).innerHTML = state.cart.length ? state.cart.map((item, index) => `
    <div class="cart-row">
      <div class="row"><strong>${esc(item.ProductName)} <small>${esc(item.CupSize)}</small></strong>
        <span>¥${money(Number(item.Price) * item.quantity)}</span></div>
      <div class="row">
        <select aria-label="糖度" data-cart="${index}" data-field="sugar">${options(['无糖','三分糖','半糖','全糖'],item.sugar)}</select>
        <select aria-label="温度" data-cart="${index}" data-field="temperature">${options(['热','常温','少冰','正常冰'],item.temperature)}</select>
      </div>
      <div class="quantity">
        <button data-quantity="${index}" data-delta="-1" aria-label="减少一杯">−</button><span>${item.quantity}</span>
        <button data-quantity="${index}" data-delta="1" aria-label="增加一杯" ${item.quantity === cartLineLimit ? 'disabled' : ''}>+</button>
        <button class="quiet" data-remove="${index}">移除</button>
      </div>
    </div>`).join('') : '<p class="empty">还没有选茶<br>从左边挑一杯吧。</p>';
  $('.count', cart).textContent = `${quantity} 杯`;
  $('.cart-subtotal', cart).textContent = money(subtotal);
  $('[data-action="submit-order"]', cart).disabled = !state.cart.length;
}
function renderCart(){
  const cashier = can('CASHIER');
  $('#cart').innerHTML = `
    <div class="section-title"><h2>${cashier?'柜台点单':'这一单'}</h2><span class="count"></span></div>
    <div class="cart-items"></div>
    ${cashier?`<div class="divider"></div><label>本单会员身份<select id="customer-mode"><option value="guest" ${!state.member?'selected':''}>非会员 / 不关联会员</option><option value="member" ${state.member?'selected':''}>关联会员</option></select></label><div id="member-controls" ${state.member?'':'hidden'}><button class="quiet" data-action="lookup">识别会员</button><button class="quiet" data-action="new-member">注册会员</button><p class="hint">${state.member?esc(state.member.DisplayName)+' · '+esc(state.member.MemberCode||state.member.MemberID):'请核验身份并取得本次关联确认'}</p><label>本单累计积分<select id="opt-in"><option value="">请选择顾客本次意愿</option><option value="yes">顾客同意累计</option><option value="no">顾客不累计</option></select></label></div>`:''}
    <div class="cart-total"><span>商品小计</span><span class="price"><small>¥</small><span class="cart-subtotal"></span></span></div>
    <button class="full" data-action="submit-order">${cashier?'确认柜台订单':state.actor?'提交自提订单':'登录后下单'}</button>
    <p class="hint">${cashier?'提交后预留原料，确认收款后安排制作。':state.actor?'会员满60元享等级折扣，实付以订单为准。交付后按实付每满1元积1分。':'非会员可查看菜单并到店柜台购买。'}<br>本期为模拟交易，不发生真实扣款。</p>`;
  renderCartItems();
}
function sameCartItem(left, right){
  return left.ProductID === right.ProductID && left.sugar === right.sugar && left.temperature === right.temperature;
}
function addCartProduct(product){
  const item = {...product, quantity:1, sugar:'半糖', temperature:'少冰'};
  const existing = state.cart.find(line => sameCartItem(line, item));
  if(existing?.quantity === cartLineLimit) throw new Error(cartLineLimitMessage);
  if(existing) existing.quantity += item.quantity;
  else state.cart.push(item);
  renderCartItems();
}
function changeCartOption(select){
  const index = Number(select.dataset.cart);
  const field = select.dataset.field;
  const current = state.cart[index];
  const updated = {...current, [field]:select.value};
  const existing = state.cart.find(line => line !== current && sameCartItem(line, updated));
  if(!existing){
    current[field] = select.value;
    return;
  }
  if(existing.quantity + current.quantity > cartLineLimit){
    select.value = current[field];
    notice(cartLineLimitMessage, true);
    return;
  }
  existing.quantity += current.quantity;
  state.cart.splice(index, 1);
  renderCartItems();
  $(`[data-cart="${state.cart.indexOf(existing)}"][data-field="${field}"]`)?.focus({preventScroll:true});
}
function cancelButton(order){
  return order.CanCancel?`<button class="quiet cancel-order" data-cancel="${order.OrderID}">取消订单</button>`:'';
}

async function cancellationDialog(oid){
  const {order}=await api('/orders/'+oid);
  if(!order.CanCancel)throw new Error('订单状态已更新，当前无法取消。');
  const paid=order.Status==='PAID';
  modal('取消订单 '+esc(order.OrderNo),`
    <p class="hint">${paid?'按原支付方式模拟全额退款。退款成功后订单关闭，预留原料释放。':'订单尚未付款，确认后关闭订单并释放预留原料。'}</p>
    <form id="cancel-order-form" data-id="${oid}">
      <label>取消原因<textarea name="reason" maxlength="200" rows="3" required></textarea></label>
      <div class="actions"><button type="button" class="quiet" data-order="${oid}">返回订单</button>
      <button type="submit" class="danger">${paid?'确认取消并退款':'确认取消'}</button></div>
      <p id="form-error" class="form-error" role="alert"></p>
    </form>`);
}

function paymentFeedback(result, operation){
  if(result.status==='CANCELLED')return result.payment_status==='SUCCESS'?'订单已取消，模拟退款已完成，预留已释放。':'订单已取消，预留已释放。';
  if(result.payment_status==='VERIFYING'||result.payment_status==='PENDING')return '结果待核对。请在订单详情核对后再操作。';
  if(result.payment_status==='FAILED')return operation==='cancel'?'退款未成功，订单和预留仍保留。可重新办理取消。':'支付处理未成功，请查看订单详情。';
  return '订单已更新。';
}

async function orders(){
  const data=await api('/orders');
  $('#content').innerHTML=hero(state.actor.kind==='CUSTOMER'?'每一杯，都有着落。':'门店订单','付款、制作、交付，各有次序。','CHAXU / ORDERS')+`<div class="panel"><div class="section-title"><h2>订单记录</h2><button class="quiet" data-view="orders">刷新</button></div><div class="table-wrap"><table><thead><tr><th>订单</th><th>渠道</th><th>状态</th><th>应付</th><th>时间</th><th></th></tr></thead><tbody>${data.items.map(o=>`<tr><td class="mono">${esc(o.OrderNo)}</td><td>${o.Channel==='COUNTER'?'柜台':'线上'} · ${o.Fulfillment==='PICKUP'?'自提':'配送'}</td><td>${badge(o.Status)}</td><td>¥${money(o.Payable)}</td><td>${esc(o.CreatedAt).replace('T',' ')}</td><td><button class="quiet" data-order="${o.OrderID}">查看</button> ${cancelButton(o)}</td></tr>`).join('')}</tbody></table>${!data.items.length?'<p class="empty">还没有订单，先选一杯好茶吧。</p>':''}</div></div>`;
}
async function detail(oid){
  const d=await api('/orders/'+oid),o=d.order;
  const supported=o.Revision!==null&&o.Fulfillment==='PICKUP'&&o.MemberCouponID===null;
  const customer=state.actor.kind==='CUSTOMER',canPay=!customer||o.Channel==='ONLINE';
  const pending=d.payments.find(p=>['PENDING','VERIFYING'].includes(p.Status));
  const refunded=d.payments.find(p=>p.Kind==='REFUND'&&p.Status==='SUCCESS');
  const resultLabels={SUCCESS:'成功',FAILED:'失败',PENDING:'处理中',VERIFYING:'待核对'};
  const progress=['PENDING','PAID','MAKING','READY','COMPLETED'];
  const paymentRows=d.payments.map(p=>`<p class="hint">${p.Kind==='PAY'?'付款':'退款'} · ${p.Channel==='CASH'?'现金':'模拟支付'} · ${esc(resultLabels[p.Status]||p.Status)} · ¥${money(p.Amount)}</p>`).join('');
  modal('订单 '+esc(o.OrderNo),`<div class="row">${badge(o.Status)}<span class="price"><small>¥</small>${money(o.Payable)}</span></div>
    ${o.Status==='CANCELLED'?`<div class="cancellation-summary"><strong>${refunded?'已取消 · 退款成功':'订单已取消'}</strong><p>${o.CancelReason?'原因 '+esc(o.CancelReason):''}${o.CancelledAt?' · '+esc(o.CancelledAt.replace('T',' ')):''}</p></div>`:''}
    ${o.Status==='CANCELLED'?'':`<div class="progress">${progress.map((s,i)=>`<span class="${progress.indexOf(o.Status)>=i?'done':''}">${labels[s]}</span>`).join('')}</div>`}
    <div class="order-lines">${d.items.map(i=>`<p>${esc(i.ProductName)} · ${esc(i.CupSize)} × ${i.Quantity}<br><small>${esc(i.Sugar)} / ${esc(i.Temperature)}　¥${money(i.UnitPrice)} / 杯</small></p>`).join('')}</div>
    <p class="hint">${Number(o.DiscountAmount)>0?'会员优惠 ¥'+money(o.DiscountAmount)+'。':''} ${o.Status==='CANCELLED'?'取消订单不会增加积分。':o.PointsOptIn?(o.Status==='COMPLETED'?'本单已累计 ':'交付后预计累计 ')+o.PointsAwardSnapshot+' 积分。':o.Revision?'本单不累计积分。':'历史订单，仅供查看。'}</p>
    ${paymentRows?'<div class="divider"></div>'+paymentRows:''}<div class="divider"></div><div class="actions">
    ${supported&&!pending&&o.Status==='PENDING'&&canPay?`<button data-pay="${oid}">${o.Channel==='COUNTER'?'确认收到现金':'模拟付款'}</button><button class="secondary" data-edit-order="${oid}">编辑明细</button>`:''}
    ${cancelButton(o)}
    ${pending&&canPay?`<button data-reconcile="${oid}">${pending.Kind==='REFUND'?'核对退款结果':'核对支付结果'}</button>`:''}
    ${supported&&o.Status==='READY'&&can('CASHIER')?`<button data-order-action="handover" data-id="${oid}">确认顾客已取餐</button>`:''}</div>
    ${o.Status==='CANCELLED'?'':`<p class="hint">${pending?'付款或退款待核对，暂不能编辑或开始制作。':customer&&o.Channel==='COUNTER'?'柜台订单请联系门店人员办理。':'制作开始后不能取消。付款与退款均为课程模拟。'}</p>`}`);
}
async function queue(){
  const rows=(await api('/staff/making-queue')).items;
  const groups=new Map();rows.forEach(r=>{if(!groups.has(r.OrderID))groups.set(r.OrderID,[]);groups.get(r.OrderID).push(r);});
  $('#content').innerHTML=hero('一杯一杯，认真做好。','开始制作时耗用原料；出餐后等待顾客领取。','CHAXU / PREPARATION')+[...groups.values()].map(items=>{const o=items[0];return `<article class="panel order-card"><div class="row"><h3>${esc(o.OrderNo)}</h3>${badge(o.Status)}</div><div class="order-lines">${items.map(i=>`<p>${esc(i.ProductName)} · ${esc(i.CupSize)} × ${i.Quantity} <small>${esc(i.Sugar)} / ${esc(i.Temperature)}</small></p>`).join('')}</div>${o.Status==='PAID'?`<button data-order-action="start" data-id="${o.OrderID}">开始制作</button>`:o.Status==='MAKING'?`<button data-order-action="ready" data-id="${o.OrderID}">制作完成，等待取餐</button>`:'<small>已出餐，等待收银确认交付</small>'}</article>`;}).join('')+(!groups.size?'<div class="panel empty">暂时没有待制作订单。</div>':'');
}
async function products(){const data=await api('/admin/products');$('#content').innerHTML=hero('好配方，好味道。','每个饮品规格是一件商品，上架前请配置原料配方。','CHAXU / CATALOG')+`<div class="panel"><div class="section-title"><h2>商品管理</h2><button data-action="new-product">新增商品</button></div><div class="table-wrap"><table><thead><tr><th>编码</th><th>商品</th><th>分类</th><th>规格</th><th>价格</th><th>达到20杯的缺口</th><th>状态</th><th></th></tr></thead><tbody>${data.items.map(p=>`<tr><td>${esc(p.ProductCode)}</td><td>${esc(p.ProductName)}</td><td>${esc(p.CategoryName||'未分类')}</td><td>${esc(p.CupSize)}</td><td>¥${money(p.Price)}</td><td>${esc(p.ShortOfTwenty??'—')}</td><td>${p.IsActive?'上架':'下架'}</td><td><button class="quiet" data-product="${p.ProductID}">编辑 / 配方</button> ${p.ShortOfTwenty!=null?`<button class="quiet" data-stage="product-stock" data-id="${p.ProductID}">调整库存</button>`:''}</td></tr>`).join('')}</tbody></table></div></div>`;}
async function productEditor(pid){
  const products=(await api('/admin/products')).items;
  const categories=(await api('/admin/categories')).items;
  const p=products.find(p=>p.ProductID===pid)||{};
  const recipe=pid?(await api(`/admin/products/${pid}/recipe`)).items:[];
  state.ingredients=(await api('/admin/ingredients')).items;
  modal(pid?'商品与配方':'新增商品',`<form id="product-form" data-id="${pid||''}"><div class="form-grid"><label>商品编码<input name="code" required maxlength="20" value="${esc(p.ProductCode)}"></label><label>商品名称<input name="name" required maxlength="60" value="${esc(p.ProductName)}"></label><label>规格<input name="size" required maxlength="10" value="${esc(p.CupSize||'中杯')}"></label><label>售价（元）<input name="price" type="number" step=".01" min=".01" required value="${esc(p.Price)}"></label><label>分类<select name="category_id"><option value="">未分类</option>${categories.map(c=>`<option value="${c.CategoryID}" ${c.CategoryID===p.CategoryID?'selected':''}>${esc(c.CategoryName)}</option>`).join('')}</select></label></div>${pid?`<label class="checkbox"><input name="active" type="checkbox" ${p.IsActive?'checked':''}>上架销售</label>`:'<p class="hint">新商品先下架保存，再配置配方并上架。</p>'}<button>保存商品</button></form>${pid?`<div class="divider"></div><form id="recipe-form" data-id="${pid}"><h3>每杯标准配方</h3><div id="recipe-rows">${recipe.map(r=>recipeRow(r.IngredientID,r.Quantity)).join('')}</div><div class="actions"><button type="button" class="secondary" data-action="add-recipe">+ 添加物料</button><button>保存配方</button></div><p class="hint">预留订单正在使用本商品时，暂不能修改配方。</p></form>`:''}`);
}
function recipeRow(id,quantity=''){return `<div class="recipe-row"><select aria-label="物料">${state.ingredients.map(i=>`<option value="${i.IngredientID}" ${i.IngredientID===id?'selected':''}>${esc(i.IngredientName)}（${esc(i.Unit)}）</option>`).join('')}</select><input aria-label="每杯耗用量" type="number" min=".001" step=".001" required value="${esc(quantity)}"><button type="button" class="danger" data-action="remove-recipe" aria-label="移除物料">×</button></div>`;}
async function stock(){
  const data=await api('/admin/stock');state.ingredients=(await api('/admin/ingredients')).items;
  const movements=(await api('/admin/stock-movements')).items;
  $('#content').innerHTML=hero('仓里有数，杯中有底。','可用量 = 现存量 − 已预留。每笔入库与耗用都有记录。','CHAXU / INVENTORY')+`<div class="panel"><div class="section-title"><h2>原料库存</h2><div class="actions"><button class="secondary" data-action="new-ingredient">新增物料</button><button data-action="receipt">登记入库</button></div></div><div class="table-wrap"><table><thead><tr><th>物料</th><th>品类</th><th>单位</th><th>现存</th><th>预留</th><th>可用</th><th>建议补货</th></tr></thead><tbody>${data.items.map(r=>`<tr><td>${esc(r.IngredientName)}</td><td>${esc(r.IngredientGroup||'其他')}</td><td>${esc(r.Unit)}</td><td>${esc(r.OnHand)}</td><td>${esc(r.Reserved)}</td><td><strong>${esc(r.Available)}</strong></td><td>${esc(r.Suggested??'—')}</td></tr>`).join('')}</tbody></table></div></div><div class="panel order-card"><h2>最近库存流水</h2><div class="table-wrap"><table><thead><tr><th>时间</th><th>物料</th><th>类型</th><th>数量</th><th>原因</th></tr></thead><tbody>${movements.slice(0,30).map(r=>`<tr><td>${esc(r.CreatedAt).replace('T',' ')}</td><td>${esc(state.ingredients.find(i=>i.IngredientID===r.IngredientID)?.IngredientName||r.IngredientID)}</td><td>${esc({SALE:'制作耗用',INBOUND:'入库',LOSS:'损耗',ADJUST:'调整'}[r.Kind]||r.Kind)}</td><td>${esc(r.Delta)}</td><td>${esc(r.Note)}</td></tr>`).join('')}</tbody></table></div></div>`;
}
const views={menu,orders,queue,products,stock};
function landingView(){
  if(!state.actor)return 'welcome';
  if(can('MANAGE'))return 'sales';
  return can('MAKE')&&!can('CASHIER')?'queue':'menu';
}
async function navigate(view){state.view=view;header();await views[view]();}
async function refreshIdentity(){const me=await api('/me');state.actor=me.actor;state.csrf=me.csrf_token;header();}
async function submitOrder(){
  if(!state.actor){auth();return;}
  let payload={items:state.cart.map(i=>({product_id:i.ProductID,quantity:i.quantity,sugar:i.sugar,temperature:i.temperature}))};
  if(can('CASHIER')){const linked=$('#customer-mode').value==='member';const opt=$('#opt-in')?.value;if(linked&&(!state.member||!opt))throw new Error('请先确认关联会员，并选择本单积分意愿。');payload={...payload,member_id:linked?state.member.MemberID:null,points_opt_in:linked&&opt==='yes'};}
  const d=await api(can('CASHIER')?'/staff/orders':'/orders','POST',payload);state.cart=[];state.member=null;notice('订单已提交，原料已预留。');await navigate('orders');await detail(d.order_id);
}
async function editOrder(oid){
  const d=await api('/orders/'+oid);state.edit=d;
  const catalog=(await api('/catalog')).items;
  state.catalog=catalog;
  modal('编辑待支付订单',`<form id="edit-order-form" data-id="${oid}"><p class="hint">原有行保留成交单价；新加入的商品使用当前售价。</p><div id="edit-lines">${d.items.map(i=>editLine(i.ProductID,i.Quantity,i.LineNumber,i.ProductName,i.CupSize)).join('')}</div><button type="button" class="secondary" data-action="add-edit-line">+ 新增明细</button><div class="divider"></div><button>保存订单</button></form>`);
}
function editLine(pid,qty=1,line=null,name='',size=''){return `<div class="recipe-row edit-line" ${line?`data-line="${line}"`:''}><select aria-label="商品" ${line?'disabled':''}>${line?`<option value="${pid}">${esc(name)} · ${esc(size)}</option>`:state.catalog.map(i=>`<option value="${i.ProductID}" ${i.ProductID===pid?'selected':''}>${esc(i.ProductName)} · ${esc(i.CupSize)}</option>`).join('')}</select><input aria-label="杯数" type="number" min="1" max="99" required value="${qty}"><button type="button" class="danger" data-action="remove-edit-line" aria-label="移除明细">×</button></div>`;}
document.addEventListener('click',async event=>{
  const b=event.target.closest('button');if(!b||b.disabled)return;
  try{
    if(b.dataset.view){await navigate(b.dataset.view);return;}
    if(b.dataset.add){
      addCartProduct(state.catalog.find(p => p.ProductID === Number(b.dataset.add)));
      return;
    }
    if(b.dataset.quantity!==undefined){
      const item = state.cart[Number(b.dataset.quantity)];
      item.quantity = Math.max(1, Math.min(cartLineLimit, item.quantity + Number(b.dataset.delta)));
      renderCartItems();
      return;
    }
    if(b.dataset.remove!==undefined){state.cart.splice(Number(b.dataset.remove),1);renderCartItems();return;}
    if(b.dataset.order){await detail(Number(b.dataset.order));return;}
    if(b.dataset.product){await productEditor(Number(b.dataset.product));return;}
    if(b.dataset.editOrder){await editOrder(Number(b.dataset.editOrder));return;}
    if(b.dataset.cancel){await cancellationDialog(Number(b.dataset.cancel));return;}
    if(b.dataset.pay||b.dataset.reconcile){
      const oid=Number(b.dataset.pay||b.dataset.reconcile);
      const operation=b.dataset.pay?'pay':'reconcile';
      b.disabled=true;
      const result=await api(`/orders/${oid}/${operation}`,'POST',{});
      await navigate('orders');await detail(oid);notice(paymentFeedback(result,operation),result.payment_status==='FAILED');
      return;
    }
    if(b.dataset.orderAction){if(b.dataset.orderAction==='handover'&&!confirm('请核对订单，确认顾客已领取全部饮品。'))return;b.disabled=true;await api(`/staff/orders/${b.dataset.id}/${b.dataset.orderAction}`,'POST');close();await navigate(state.view);notice('订单已更新。');return;}
    const action=b.dataset.action;
    if(b.dataset.portal){close();auth(false,b.dataset.portal);return;}
    if(b.dataset.category!==undefined){state.category=b.dataset.category;await menu();return;}
    if(action==='close')close();
    if(action==='login'||action==='register'){close();auth(action==='register');}
    if(action==='logout'){await api('/auth/logout','POST');state.cart=[];state.member=null;await refreshIdentity();await navigate('welcome');}
    if(action==='submit-order'){b.disabled=true;await submitOrder();}
    if(action==='lookup')modal('识别并关联会员','<form id="lookup-form"><label>完整会员号或联系方式<input name="term" required maxlength="80"></label><button>查找会员</button></form><div id="lookup-result"></div>');
    if(action==='confirm-member'){state.member=JSON.parse(b.dataset.member);close();renderCart();notice('本单已关联会员，请确认积分意愿。');}
    if(action==='new-member')modal('柜台会员建档','<form id="member-form"><label>称呼<input name="name" required maxlength="40"></label><label>联系方式<input name="phone" required maxlength="20"></label><label class="checkbox"><input name="consent" type="checkbox" required>顾客同意建立会员并关联本单</label><button>建立会员</button><p class="hint">此处只建立会员资料，不建立网页登录密码。</p></form>');
    if(action==='new-product')await productEditor(null);
    if(action==='add-recipe')$('#recipe-rows').insertAdjacentHTML('beforeend',recipeRow(null));
    if(action==='remove-recipe'||action==='remove-edit-line')b.parentElement.remove();
    if(action==='add-edit-line')$('#edit-lines').insertAdjacentHTML('beforeend',editLine(null));
    if(action==='new-ingredient')modal('新增物料','<form id="ingredient-form"><label>物料名称<input name="name" required maxlength="60"></label><label>计量单位<input name="unit" required maxlength="10"></label><label>原料品类<input name="group" maxlength="20" placeholder="如鲜果或茶底"></label><label>补货目标<input name="target" type="number" min="0" step=".001" value="0"></label><button>创建零库存物料</button></form>');
    if(action==='receipt')modal('登记原料入库',`<form id="receipt-form"><label>物料<select name="ingredient_id">${state.ingredients.map(i=>`<option value="${i.IngredientID}">${esc(i.IngredientName)} · ${esc(i.Unit)}</option>`).join('')}</select></label><label>入库量<input name="quantity" type="number" min=".001" step=".001" required></label><label>原因 / 凭据<input name="note" required maxlength="200"></label><button>确认入库并记录流水</button></form>`);
  }catch(e){notice(e.message,true);}finally{if(b.isConnected)b.disabled=false;}
});
document.addEventListener('change', event => {
  const control = event.target;
  if(control.dataset.cart !== undefined) changeCartOption(control);
  if(control.id === 'customer-mode'){
    if(control.value === 'guest') state.member = null;
    $('#member-controls').hidden = control.value !== 'member';
  }
});
document.addEventListener('submit',async event=>{
  event.preventDefault();const f=event.target,b=$('button:not([type="button"])',f);const data=Object.fromEntries(new FormData(f));if(b)b.disabled=true;
  try{
    if(f.id==='cancel-order-form'){
      const oid=Number(f.dataset.id);
      const result=await api(`/orders/${oid}/cancel`,'POST',{reason:data.reason.trim()});
      await navigate('orders');
      await detail(oid);
      notice(paymentFeedback(result,'cancel'),result.payment_status==='FAILED');
      return;
    }
    if(f.id==='auth-form'){
      if(f.dataset.register==='true')await api('/auth/enroll','POST',data);
      const d=await api('/auth/login','POST',{...data,portal:state.portal});
      state.actor=d.actor;state.csrf=d.csrf_token;state.cart=[];state.member=null;
      close();await navigate(landingView());notice('欢迎回来。');
    }
    if(f.id==='lookup-form'){const d=await api('/staff/member-lookup','POST',data);$('#lookup-result').innerHTML=d.items.length?d.items.map(m=>`<div class="cart-row"><p>${esc(m.DisplayName)} · ${esc(m.MemberCode)}<br><small>${esc(m.Phone)}</small></p><button data-action="confirm-member" data-member="${esc(JSON.stringify(m))}">已核验顾客，确认关联本单</button></div>`).join(''):'<p class="hint">未找到会员，可先确认信息或建立会员。</p>';}
    if(f.id==='member-form'){data.consent=f.elements.consent.checked;const d=await api('/staff/members','POST',data);state.member={MemberID:d.MemberID,DisplayName:data.name};close();renderCart();notice('会员已建立，请选择本单积分意愿。');}
    if(f.id==='product-form'){data.active=f.elements.active?.checked||false;data.category_id=data.category_id?Number(data.category_id):null;const pid=f.dataset.id;const d=await api('/admin/products'+(pid?'/'+pid:''),pid?'PATCH':'POST',data);close();await products();await productEditor(d.ProductID);notice('商品已保存。');}
    if(f.id==='recipe-form'){const items=[...f.querySelectorAll('.recipe-row')].map(r=>({ingredient_id:Number($('select',r).value),quantity:$('input',r).value}));await api(`/admin/products/${f.dataset.id}/recipe`,'PUT',{items});notice('配方已保存。');}
    if(f.id==='receipt-form'){data.ingredient_id=Number(data.ingredient_id);await api('/admin/stock/receipts','POST',data);close();await navigate('stock');notice('入库已记录。');}
    if(f.id==='ingredient-form'){data.group=data.group||'其他';data.target=data.target||'0';await api('/admin/ingredients','POST',data);close();await navigate('stock');notice('物料已创建，当前库存为零。');}
    if(f.id==='edit-order-form'){const items=[...f.querySelectorAll('.edit-line')].map(r=>{const line=r.dataset.line?Number(r.dataset.line):null;const old=state.edit.items.find(i=>i.LineNumber===line);return {product_id:Number($('select',r).value),quantity:Number($('input',r).value),sugar:old?.Sugar||'半糖',temperature:old?.Temperature||'少冰',...(line?{line_number:line}:{})};});await api(`/orders/${f.dataset.id}/items`,'PUT',{revision:state.edit.order.Revision,items});close();await detail(Number(f.dataset.id));notice('明细及预留已更新。');}
  }catch(e){
    if(f.id==='auth-form'&&e.code==='MEMBER_PROFILE_REQUIRED'&&!f.elements.phone){
      f.insertAdjacentHTML('afterbegin','<label>首次登录称呼<input name="name" required maxlength="40"></label><label>联系方式<input name="phone" required maxlength="20"></label>');
    }
    if($('#form-error',f))$('#form-error',f).textContent=e.message;else notice(e.message,true);
  }finally{if(b.isConnected)b.disabled=false;}
});
