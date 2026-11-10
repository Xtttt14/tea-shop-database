import secrets
from dataclasses import dataclass
from flask import session, g
from .db import unit_of_work
from .errors import require


@dataclass
class Actor:
    id: int
    kind: str
    member: int | None
    employee: int | None
    name: str
    permissions: set

    def can(self, permission):
        return permission in self.permissions

    def demand(self, permission):
        require(self.can(permission), '没有执行此操作的权限', 'FORBIDDEN', 403)

    def role(self, permission=None):
        if self.can('MANAGE'):
            return 'manager'
        if self.kind == 'CUSTOMER':
            return 'member'
        return 'maker' if permission == 'MAKE' else 'cashier'


def actor(optional=False):
    account_id = session.get('account_id')
    if not account_id:
        require(optional, '请先登录', 'UNAUTHENTICATED', 401)
        return None
    if getattr(g,'authenticated_actor',None) is not None and g.authenticated_actor.id==account_id:
        return g.authenticated_actor
    with unit_of_work('auth') as repo:
        row = repo.one('actor', account_id)
        require(row and row['IsActive'] and (row['AccountType'] != 'EMPLOYEE' or row['EmployeeActive']),
                '账号已停用，请重新登录', 'UNAUTHENTICATED', 401)
        permissions = {r['PermissionCode'] for r in repo.run('permissions', account_id)}
        ticket=secrets.token_hex(32)
        repo.run('issue_ticket',account_id,ticket)
        g.access_ticket=ticket
        g.business_role='CUSTOMER' if row['AccountType']=='CUSTOMER' else ('MANAGER' if 'MANAGE' in permissions else 'STAFF')
        g.actor_account_id=account_id
    g.authenticated_actor=Actor(account_id, row['AccountType'], row['MemberID'], row['EmployeeID'], row['DisplayName'], permissions)
    return g.authenticated_actor


def csrf_token():
    if 'csrf' not in session:
        session['csrf'] = secrets.token_urlsafe(32)
    return session['csrf']
