'use strict';
// Management controls share the same request/CSRF/error handling as the core app.
const originalStock=stock;
stock=async function(){
  await originalStock();
  $('#content .panel .section-title .actions').insertAdjacentHTML('beforeend','<button class="secondary" data-maintain="adjust">登记损耗 / 盘点</button>');
  const table=$('#content .panel table');
  $('thead tr',table).insertAdjacentHTML('beforeend','<th>操作</th>');
  [...table.querySelectorAll('tbody tr')].forEach((row,index)=>{
    row.insertAdjacentHTML('beforeend',`<td><button class="quiet" data-delete-ingredient="${state.ingredients[index].IngredientID}">安全删除</button></td>`);
  });
};
views.stock=stock;
const originalProductEditor=productEditor;
productEditor=async function(pid){
  await originalProductEditor(pid);
  if(pid)$('#dialog-content').insertAdjacentHTML('beforeend',`<div class="divider"></div><button class="danger" data-delete-product="${pid}">安全删除未使用商品</button><p class="hint">仅限已下架、没有订单或活动引用的商品；历史商品请保留下架。</p>`);
};
function adjustForm(){
  modal('库存损耗与盘点',`<form id="adjust-stock-form"><label>物料<select name="ingredient_id">${state.ingredients.map(i=>`<option value="${i.IngredientID}">${esc(i.IngredientName)} · ${esc(i.Unit)}</option>`).join('')}</select></label><label>业务类型<select name="kind" id="adjust-kind"><option value="LOSS">损耗：登记减少数量</option><option value="ADJUST">盘点：录入实际现存量</option></select></label><label><span id="adjust-value-label">损耗量</span><input name="value" type="number" min=".001" step=".001" required></label><label>原因 / 核验依据<input name="note" required maxlength="200"></label><button>确认调整并保留流水</button><p class="hint">调整后现存不能低于已预留量。盘点差额写入调整流水，不覆盖历史账本。</p></form>`);
}
document.addEventListener('change',e=>{
  if(e.target.id==='adjust-kind'){
    const adjust=e.target.value==='ADJUST';
    $('#adjust-value-label').textContent=adjust?'实际现存量':'损耗量';
    $('#adjust-stock-form input[name=value]').min=adjust?'0':'.001';
  }
});
document.addEventListener('click',async e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.maintain==='adjust'){adjustForm();return;}
  const product=b.dataset.deleteProduct,ingredient=b.dataset.deleteIngredient;
  if(!product&&!ingredient)return;
  const reason=prompt('请输入删除原因。只有未被引用的临时记录可以删除，历史数据将保留。');
  if(!reason)return;
  b.disabled=true;
  try{
    await api(`/admin/${product?'products':'ingredients'}/${product||ingredient}`,'DELETE',{reason});
    close();await navigate(product?'products':'stock');notice('未使用记录已安全删除。');
  }catch(error){notice(error.message,true);}finally{if(b.isConnected)b.disabled=false;}
});
document.addEventListener('submit',async e=>{
  if(e.target.id!=='adjust-stock-form')return;
  e.preventDefault();const f=e.target,b=$('button',f),data=Object.fromEntries(new FormData(f));
  data.ingredient_id=Number(data.ingredient_id);
  data[data.kind==='LOSS'?'quantity':'target']=data.value;delete data.value;b.disabled=true;
  try{await api('/admin/stock/adjustments','POST',data);close();await navigate('stock');notice('库存调整及流水已保存。');}
  catch(error){notice(error.message,true);}finally{if(b.isConnected)b.disabled=false;}
});
