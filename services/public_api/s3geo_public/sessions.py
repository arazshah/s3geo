import hashlib
import json
import secrets
from datetime import datetime,timedelta,timezone
from cryptography.fernet import Fernet,InvalidToken

def safe_return_path(path):
    if not path or not path.startswith('/') or path.startswith('//') or '\\' in path or any(ord(ch)<32 for ch in path) or path.startswith('/api/'):
        return '/account'
    return path

class Sessions:
    def __init__(self,store,key):
        self.store=store;self.cipher=Fernet(key.encode())
    @staticmethod
    def digest(cookie):return hashlib.sha256(cookie.encode()).hexdigest()
    def decode(self,value):
        try:return json.loads(self.cipher.decrypt(value).decode())
        except (InvalidToken,ValueError,TypeError):return None
    def encode(self,value):return self.cipher.encrypt(json.dumps(value).encode()).decode()
    def create(self,value,owner=None,seconds=28800):
        cookie=secrets.token_urlsafe(32)
        with self.store.connection() as c:
            c.execute('INSERT INTO web_sessions(digest,owner_id,value,expires_at) VALUES (%s,%s,%s,%s)',
                (self.digest(cookie),owner,self.encode(value),datetime.now(timezone.utc)+timedelta(seconds=seconds)))
        return cookie
    def read(self,cookie):
        if not cookie:return None
        with self.store.connection() as c:
            row=c.execute('SELECT value FROM web_sessions WHERE digest=%s AND expires_at>now()',(self.digest(cookie),)).fetchone()
            return self.decode(row['value']) if row else None
    def consume(self,cookie):
        if not cookie:return None
        with self.store.connection() as c:
            row=c.execute('DELETE FROM web_sessions WHERE digest=%s AND expires_at>now() RETURNING value',(self.digest(cookie),)).fetchone()
            return self.decode(row['value']) if row else None
    def revoke(self,cookie):
        if cookie:
            with self.store.connection() as c:c.execute('DELETE FROM web_sessions WHERE digest=%s',(self.digest(cookie),))
    def refreshed(self,cookie,refresh):
        # Serialize refresh-token rotation for simultaneous browser requests.
        with self.store.connection() as c:
            row=c.execute('SELECT value FROM web_sessions WHERE digest=%s AND expires_at>now() FOR UPDATE',(self.digest(cookie),)).fetchone()
            if not row:return None
            value=self.decode(row['value'])
            value=refresh(value) if value is not None else None
            if value is None:
                c.execute('DELETE FROM web_sessions WHERE digest=%s',(self.digest(cookie),));return None
            c.execute('UPDATE web_sessions SET value=%s WHERE digest=%s',(self.encode(value),self.digest(cookie)))
            return value
