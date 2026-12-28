'use strict';

const updateAssistant = (() => {
  const root = document.querySelector('#ask');
  const panel = root.querySelector('#ask-panel');
  const toggle = root.querySelector('#ask-open');
  const log = root.querySelector('#ask-log');
  const form = root.querySelector('form');
  const input = root.querySelector('input');
  const send = form.querySelector('button');
  const clear = root.querySelector('#ask-clear');
  let identity, suggestions, busy = false;

  function show(open) {
    panel.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? '收起门店查询' : '打开门店查询');
    if (!root.hidden) (open ? input : toggle).focus({preventScroll:true});
  }

  function reset() {
    input.value = '';
    log.innerHTML = '<div class="ask-intro"><strong>今天想查点什么？</strong><p>用平时说话的方式提问，或试试下面的问题。</p></div>';
    for (const question of suggestions) {
      const button = document.createElement('button');
      button.textContent = question;
      button.addEventListener('click', () => {
        if (!busy) { input.value = question; form.requestSubmit(); }
      });
      log.append(button);
    }
  }

  toggle.onclick = () => show(panel.hidden);
  root.querySelector('#ask-close').onclick = () => show(false);
  clear.onclick = () => { reset(); input.focus(); };
  root.addEventListener('keydown', e => { if (e.key === 'Escape') show(false); });
  root.addEventListener('click', e => e.stopPropagation());

  function render(data) {
    const head = data.columns.map(c => '<th>'+esc(c)+'</th>').join('');
    const rows = data.rows.map(row => '<tr>'+row.map(v => '<td>'+esc(v ?? '—')+'</td>').join('')+'</tr>').join('');
    const table = rows ? '<div class="ask-table"><table><thead><tr>'+head+'</tr></thead><tbody>'+rows+'</tbody></table></div>' : '<p>没有符合条件的记录。</p>';
    return '<small>'+esc(data.scope)+'</small>'+table+
      (data.truncated ? '<small>仅展示前 50 行，请缩小范围。</small>' : '')+
      '<details><summary>查看生成的 SQL</summary><pre>'+esc(data.sql)+'</pre></details>';
  }

  form.addEventListener('submit', async e => {
    e.preventDefault();
    e.stopPropagation();
    const question = input.value.trim();
    if (!question || busy || root.hidden) return;
    if (!log.querySelector('.ask-question')) log.replaceChildren();
    const ask = document.createElement('div');
    ask.className = 'ask-question';
    ask.textContent = question;
    const answer = document.createElement('div');
    answer.className = 'ask-answer';
    answer.textContent = '正在查询门店数据…';
    log.append(ask, answer);
    log.scrollTop = log.scrollHeight;
    input.value = '';
    send.disabled = clear.disabled = busy = true;
    try {
      const data = await api('/staff/ask','POST',{question});
      if (answer.isConnected) answer.innerHTML = render(data);
    } catch (error) {
      answer.textContent = error.message;
      answer.classList.add('ask-error');
      if (answer.isConnected && !input.value) input.value = question;
    } finally {
      send.disabled = clear.disabled = busy = false;
      if (answer.isConnected) log.scrollTop = ask.offsetTop - 12;
    }
  });

  return actor => {
    const next = actor?.kind === 'EMPLOYEE' && ['MANAGE','MAKE','CASHIER'].some(can)
      ? actor.id + '/' + actor.permissions.join(',') : null;
    if (next === identity) return;
    identity = next;
    root.hidden = !next;
    panel.hidden = true;
    toggle.setAttribute('aria-expanded','false');
    toggle.setAttribute('aria-label','打开门店查询');
    log.replaceChildren();
    input.value = '';
    if (!next) return;
    suggestions = [];
    if (can('MANAGE')) suggestions.push('近 7 天销量最高的 5 款饮品','哪些原料需要补货？','今天完成了多少单，营业额多少？');
    if (can('MAKE')) suggestions.push('现在还有多少杯待制作？');
    if (can('CASHIER')) suggestions.push('最近 100 笔订单中有多少单待取餐？');
    suggestions.push('哪些在售饮品目前可以点单？');
    reset();
  };
})();
