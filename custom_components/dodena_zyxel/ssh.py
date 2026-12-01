import asyncio
import re
import asyncssh
PROMPT = re.compile(r'(?:^|\n)Router>\s*$')
ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')
MORE = re.compile(r'--\s*More\s*--', re.I)
ERROR = re.compile(r'Parse error|command not found|session is not found|ERROR:', re.I)

def clean(s):
    return ANSI.sub('', s).replace('\r\n', '\n').replace('\r', '\n')

async def read_prompt(proc, timeout=45):
    async def collect():
        raw = ''
        pages = 0
        while True:
            chunk = await proc.stdout.read(4096)
            if not chunk:
                raise EOFError('SSH shell closed before prompt')
            raw += chunk
            if len(raw) > 2_000_000:
                raise ValueError('Response too large')
            visible = clean(raw)
            count = len(MORE.findall(visible))
            if count > pages:
                if count > 100:
                    raise ValueError('Too many pages')
                pages = count
                proc.stdin.write(' ')
                await proc.stdin.drain()
            if PROMPT.search(visible):
                return visible
    return await asyncio.wait_for(collect(), timeout)

class SSH:
    def __init__(self, data):
        self.data = data
        self.conn = self.proc = None
        self.lock = asyncio.Lock()
        self.closing = False

    async def close(self):
        self.closing = True
        # Interrupt a pending read; serialize final cleanup with run().
        if self.conn:
            self.conn.close()
        async with self.lock:
            await self._close_connection()

    async def _close_connection(self):
        if self.conn:
            self.conn.close()
            try:
                await asyncio.wait_for(self.conn.wait_closed(), 5)
            except asyncio.TimeoutError:
                self.conn.abort()
        self.conn = self.proc = None

    async def run(self, commands):
        async with self.lock:
            if self.closing:
                raise RuntimeError("SSH session is closing")
            try:
                if self.conn is None or self.conn.is_closed():
                    await self._close_connection()
                    key = asyncssh.import_public_key(self.data['host_key'])
                    self.conn = await asyncssh.connect(self.data['host'], port=self.data['port'], username=self.data['username'], password=self.data['password'], known_hosts=([key], [], []), preferred_auth=['keyboard-interactive','password'], kbdint_auth=True, password_auth=True, client_keys=[], agent_path=None, login_timeout=20, keepalive_interval=15, keepalive_count_max=3)
                    if self.closing:
                        raise RuntimeError("SSH session is closing")
                    self.proc = await asyncio.wait_for(self.conn.create_process(term_type='vt100', term_size=(120,40), encoding='utf-8'), 20)
                    await read_prompt(self.proc)
                result = {}
                for cmd in commands:
                    if self.closing:
                        raise RuntimeError("SSH session is closing")
                    self.proc.stdin.write(cmd+'\n')
                    await self.proc.stdin.drain()
                    output = await read_prompt(self.proc, 20)
                    if ERROR.search(output):
                        raise ValueError('CLI error: '+cmd)
                    result[cmd] = output
                return result
            except BaseException:
                await self._close_connection()
                raise
