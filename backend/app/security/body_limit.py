"""ASGI body cap applied before FastAPI or Pydantic parses a request."""
import json


class BodyLimitMiddleware:
    def __init__(self, app, max_bytes: int = 4_000_000):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] not in ('POST', 'PUT', 'PATCH', 'DELETE'):
            return await self.app(scope, receive, send)
        headers = {k.lower(): v for k, v in scope.get('headers', ())}
        claimed = headers.get(b'content-length')
        if claimed is not None:
            try:
                value = int(claimed)
                if value < 0 or str(value).encode() != claimed:
                    raise ValueError()
            except ValueError:
                return await self._reject(send, 400, 'INVALID_CONTENT_LENGTH')
            if value > self.max_bytes:
                return await self._reject(send, 413, 'REQUEST_TOO_LARGE')
        chunks = []
        total = 0
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            if message['type'] != 'http.request':
                continue
            part = message.get('body', b'')
            total += len(part)
            if total > self.max_bytes:
                return await self._reject(send, 413, 'REQUEST_TOO_LARGE')
            chunks.append(part)
            if not message.get('more_body', False):
                break
        body = b''.join(chunks)
        delivered = False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {'type': 'http.request', 'body': body, 'more_body': False}
            return {'type': 'http.disconnect'}
        return await self.app(scope, replay, send)

    async def _reject(self, send, status, code):
        raw = json.dumps({'code': code, 'message': 'request body rejected'}).encode()
        await send({'type': 'http.response.start', 'status': status,
                    'headers': [(b'content-type', b'application/json'),
                                (b'x-content-type-options',b'nosniff'),
                                (b'cache-control',b'no-store'),
                                (b'content-length', str(len(raw)).encode())]})
        await send({'type': 'http.response.body', 'body': raw})
