"""Generate procedure guards from a fixed registry, never from HTTP input."""
import re


def guard(name, query):
    if name=='catalog' or query.roles==('auth',):
        return ''
    code='EXEC app.AssertAccess;\n'
    params=set(re.findall(r'@(\w+)',query.params))
    if 'actor' in params:
        code+="IF @actor<>app.ActorID() THROW 57203,'Actor mismatch',1;\n"
    if 'member' in params:
        code+="IF USER_NAME()='tea_app_member' AND ISNULL(@member,-1)<>app.ActorMemberID() THROW 57203,'Member mismatch',1;\n"
    oid='@order' if 'order' in params else ('@id' if name in ('order_lock','order_read','order_status') else None)
    if name in ('order_read',):
        oid=None  # The query itself returns no foreign row.
    if oid:
        code+=f"IF USER_NAME()='tea_app_member' AND {oid} IS NOT NULL AND NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID={oid} AND MemberID=app.ActorMemberID()) THROW 57205,'Order not owned by actor',1;\n"
    if name=='order_insert':
        code+="IF USER_NAME()='tea_app_member' AND (@channel<>'ONLINE' OR @employee IS NOT NULL) THROW 57203,'Invalid customer channel',1;\n"
        code+="IF USER_NAME()<>'tea_app_member' AND (@channel<>'COUNTER' OR @employee<>(SELECT EmployeeID FROM app.AppAccount WHERE AccountID=app.ActorID())) THROW 57203,'Invalid counter actor',1;\n"
    if name in ('item_insert','item_delete','order_amount','context_update'):
        code+="IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder WHERE OrderID=@order AND Status='PENDING') OR EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@order AND Status IN('PENDING','VERIFYING','SUCCESS')) THROW 57204,'Order is not editable',1;\n"
    if name=='order_status':
        code+="""IF NOT ((USER_NAME() IN('tea_app_member','tea_app_cashier','tea_app_manager') AND
         ((@before='PENDING' AND @after IN('PAID','CANCELLED')) OR (@before='PAID' AND @after='CANCELLED')))
         OR (USER_NAME() IN('tea_app_maker','tea_app_manager') AND (@before='MAKING' AND @after='READY'))
         OR (USER_NAME() IN('tea_app_cashier','tea_app_manager') AND @before='READY' AND @after='COMPLETED'))
         THROW 57203,'Role cannot perform this transition',1;
        IF @after IN('PAID','MAKING','READY','COMPLETED') AND NOT EXISTS(SELECT 1 FROM dbo.Payment p JOIN dbo.SalesOrder o ON o.OrderID=p.OrderID WHERE p.OrderID=@id AND p.Kind='PAY' AND p.Status='SUCCESS' AND p.Amount=o.Payable) THROW 57204,'Successful payment required',1;
        IF @after='CANCELLED' AND EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@id AND Status='RESERVED') THROW 57204,'Release reservations first',1;
        IF @after='CANCELLED' AND @before='PAID' AND NOT EXISTS(SELECT 1 FROM dbo.Payment WHERE OrderID=@id AND Kind='REFUND' AND Status='SUCCESS') THROW 57204,'Successful refund required',1;
        IF @after='MAKING' AND EXISTS(SELECT 1 FROM dbo.StockReservation WHERE OrderID=@id AND Status<>'CONSUMED') THROW 57204,'Consume reservations first',1;
        """
    if name=='member_points':
        code+="""IF NOT EXISTS(SELECT 1 FROM dbo.SalesOrder o JOIN app.OrderContext c ON c.OrderID=o.OrderID
        WHERE o.OrderID=@order AND o.MemberID=@member AND o.Status='COMPLETED' AND c.PointsOptIn=1 AND c.PointsAwardSnapshot=@award AND @award>0)
        THROW 57204,'Point award does not match completed order decision',1;\n"""
    if name=='payment_result':
        code+="IF USER_NAME()='tea_app_member' AND NOT EXISTS(SELECT 1 FROM dbo.Payment p JOIN dbo.SalesOrder o ON o.OrderID=p.OrderID WHERE p.PaymentID=@id AND o.MemberID=app.ActorMemberID()) THROW 57203,'Payment not owned by actor',1;\n"
    return "IF USER_NAME()<>'tea_app_auth' BEGIN\n"+code+'END;\n' if 'auth' in query.roles else code


def procedure_sql(name,query):
    return f'CREATE OR ALTER PROCEDURE app.{name} {query.params} AS BEGIN SET NOCOUNT ON; {guard(name,query)}{query.sql}; END'
