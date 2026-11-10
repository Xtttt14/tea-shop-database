"""Optional browser acceptance against the separately started localhost demo.

Uses an isolated headless Chrome process, never an existing personal browser session.
Run with the Playwright dependency installed; this script is not collected by pytest.
"""
from pathlib import Path
import json
import os
import re
import sys
import uuid

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'.runtime/python'))
from playwright.sync_api import sync_playwright,expect

out=root.parent/'result/generated/application/browser'
out.mkdir(parents=True,exist_ok=True)
password=os.environ.get('TEA_DEMO_PASSWORD','TeaShopDemo2026!')
errors=[]
steps=[]


with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path=os.environ.get('TEA_BROWSER',r'C:\Program Files\Google\Chrome\Application\chrome.exe'))
    context=browser.new_context(viewport={'width':1440,'height':1000})
    page=context.new_page()
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.on('dialog',lambda dialog:dialog.accept('浏览器验收清理' if dialog.type=='prompt' else None))
    page.goto('http://127.0.0.1:5000',wait_until='networkidle')
    expect(page.get_by_role('heading',name='好茶，正当时。')).to_be_visible()
    page.screenshot(path=str(out/'01-menu.png'),full_page=True)
    steps.append({'step':'public menu','products':page.locator('.product').count()})

    def close_dialog():
        if page.locator('#dialog').is_visible():
            page.get_by_role('button',name='关闭',exact=True).click()

    def login(name):
        close_dialog()
        if page.get_by_role('button',name='退出',exact=True).count():
            page.get_by_role('button',name='退出',exact=True).click()
            expect(page.get_by_role('button',name='会员 / 员工登录')).to_be_visible()
        page.get_by_role('button',name='会员 / 员工登录').click()
        page.locator('#auth-form input[name=login]').fill(name)
        page.locator('#auth-form input[name=password]').fill(password)
        page.locator('#auth-form button').click()
        expect(page.locator('#dialog')).not_to_be_visible()
        expect(page.get_by_role('button',name='退出',exact=True)).to_be_visible()

    def order(counter=False,member=False):
        page.get_by_role('button',name='选这一杯 +').first.click()
        if member:
            page.locator('#customer-mode').select_option('member')
            page.get_by_role('button',name='识别会员',exact=True).click()
            page.locator('#lookup-form input').fill('M001')
            page.get_by_role('button',name='查找会员',exact=True).click()
            page.get_by_role('button',name='已核验顾客，确认关联本单').click()
            page.locator('#opt-in').select_option('no')
        page.get_by_role('button',name='确认柜台订单' if counter else '提交自提订单',exact=True).click()
        expect(page.locator('#dialog')).to_be_visible()
        expect(page.locator('#dialog h2')).to_contain_text('WEB-')
        oid=int(re.search(r'WEB-(\d+)',page.locator('#dialog h2').inner_text())[1])
        page.get_by_role('button',name='确认收到现金' if counter else '模拟付款',exact=True).click()
        expect(page.locator('#dialog .badge')).to_have_text('待制作')
        return oid

    def complete(oid):
        login('maker')
        page.get_by_role('button',name='制作工作台',exact=True).click()
        card=page.locator('.order-card').filter(has=page.get_by_role('heading',name=f'WEB-{oid}',exact=True))
        card.get_by_role('button',name='开始制作',exact=True).click()
        expect(card.locator('.badge')).to_have_text('制作中')
        card.get_by_role('button',name='制作完成，等待取餐',exact=True).click()
        expect(card.locator('.badge')).to_have_text('待取餐')
        login('cashier')
        page.get_by_role('button',name='门店订单',exact=True).click()
        row=page.locator('tr').filter(has=page.get_by_role('cell',name=f'WEB-{oid}',exact=True))
        row.get_by_role('button',name='查看',exact=True).click()
        page.get_by_role('button',name='确认顾客已取餐',exact=True).click()
        expect(row.locator('.badge')).to_have_text('已完成')

    login('member1')
    online=order()
    complete(online)
    steps.append({'step':'member online completed','order_id':online})
    page.screenshot(path=str(out/'02-orders.png'),full_page=True)

    page.get_by_role('button',name='柜台点单',exact=True).click()
    guest=order(counter=True)
    complete(guest)
    steps.append({'step':'nonmember counter completed','order_id':guest})

    page.get_by_role('button',name='柜台点单',exact=True).click()
    linked=order(counter=True,member=True)
    complete(linked)
    steps.append({'step':'member counter opt-out completed','order_id':linked})

    login('member1')
    cancelled=order()
    page.get_by_role('button',name='整单取消并退款',exact=True).click()
    expect(page.locator('#dialog .badge')).to_have_text('已取消')
    page.screenshot(path=str(out/'03-cancel-refund.png'),full_page=True)
    steps.append({'step':'paid cancellation refunded','order_id':cancelled})

    close_dialog()
    page.get_by_role('button',name='我的积分',exact=True).click()
    expect(page.get_by_role('heading',name='积分记录',exact=True)).to_be_visible()
    page.screenshot(path=str(out/'04-member-points.png'),full_page=True)

    login('manager')
    page.get_by_role('button',name='商品与配方',exact=True).click()
    page.get_by_role('button',name='编辑 / 配方',exact=True).first.click()
    expect(page.get_by_role('heading',name='每杯标准配方',exact=True)).to_be_visible()
    page.screenshot(path=str(out/'05-product-recipe.png'),full_page=True)
    close_dialog()
    page.get_by_role('button',name='原料与库存',exact=True).click()
    expect(page.get_by_role('heading',name='原料库存',exact=True)).to_be_visible()
    page.screenshot(path=str(out/'06-stock.png'),full_page=True)
    steps.append({'step':'admin product recipe and stock pages','status':'passed'})

    page.get_by_role('button',name='登记损耗 / 盘点',exact=True).click()
    page.locator('#adjust-stock-form select[name=ingredient_id]').select_option('1')
    page.locator('#adjust-stock-form input[name=value]').fill('1.000')
    page.locator('#adjust-stock-form input[name=note]').fill('浏览器模拟损耗验收')
    page.screenshot(path=str(out/'08-adjustment.png'),full_page=True)
    page.get_by_role('button',name='确认调整并保留流水',exact=True).click()
    expect(page.locator('#dialog')).not_to_be_visible()
    current=page.locator('#content .panel table tbody tr').first.locator('td').nth(2).inner_text()
    page.get_by_role('button',name='登记损耗 / 盘点',exact=True).click()
    page.locator('#adjust-kind').select_option('ADJUST')
    page.locator('#adjust-stock-form select[name=ingredient_id]').select_option('1')
    page.locator('#adjust-stock-form input[name=value]').fill(str(float(current)+1))
    page.locator('#adjust-stock-form input[name=note]').fill('浏览器模拟盘点差额验收')
    page.get_by_role('button',name='确认调整并保留流水',exact=True).click()
    expect(page.locator('#dialog')).not_to_be_visible()
    steps.append({'step':'LOSS and ADJUST through management UI','status':'passed'})

    material='页面临时物料-'+uuid.uuid4().hex[:6]
    page.get_by_role('button',name='新增物料',exact=True).click()
    page.locator('#ingredient-form input[name=name]').fill(material)
    page.locator('#ingredient-form input[name=unit]').fill('克')
    page.get_by_role('button',name='创建零库存物料',exact=True).click()
    expect(page.get_by_role('cell',name=material,exact=True)).to_be_visible()
    page.locator('tr').filter(has=page.get_by_role('cell',name=material,exact=True)).get_by_role('button',name='安全删除',exact=True).click()
    expect(page.get_by_role('cell',name=material,exact=True)).to_have_count(0)
    page.get_by_role('button',name='商品与配方',exact=True).click()
    page.get_by_role('button',name='新增商品',exact=True).click()
    page.locator('#product-form input[name=code]').fill('UI-'+uuid.uuid4().hex[:6])
    page.locator('#product-form input[name=name]').fill('页面临时饮品')
    page.locator('#product-form input[name=price]').fill('1.00')
    page.get_by_role('button',name='保存商品',exact=True).click()
    page.get_by_role('button',name='安全删除未使用商品',exact=True).click()
    expect(page.locator('#dialog')).not_to_be_visible()
    expect(page.get_by_role('cell',name='页面临时饮品',exact=True)).to_have_count(0)
    steps.append({'step':'safe unused product and ingredient deletion through UI','status':'passed'})

    login('member1')
    context.set_default_timeout(10000)
    page.set_viewport_size({'width':390,'height':844})
    page.get_by_role('button',name='今日菜单',exact=True).click()
    expect(page.locator('.product')).to_have_count(3)
    for card in page.locator('.product').all():
        expect(card).to_have_css('opacity','1')
    page.screenshot(path=str(out/'07-mobile-menu.png'),full_page=True,animations='disabled')
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Mobile horizontal overflow'
    assert not errors,errors
    (out/'results.json').write_text(json.dumps({'status':'PASSED','steps':steps,'javascript_errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
    browser.close()
print('Browser acceptance passed:',json.dumps(steps,ensure_ascii=False))
