import asyncio
from contextlib import suppress
import errno
import re
import time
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

# Periodic renewal avoids firmware-dependent session lifetime limits.
# Rotate only between complete command batches.
SESSION_MAX_AGE = 25 * 60


class CLIError(ValueError):
    """The shell returned a prompt, but rejected the command."""


def retryable(exc):
    """Only transport failures; never retry trust, authentication or CLI errors."""
    lost = getattr(asyncssh, 'ConnectionLost', None)
    for name in ('PermissionDenied', 'HostKeyNotVerifiable'):
        kind = getattr(asyncssh, name, None)
        if isinstance(kind, type) and isinstance(exc, kind):
            return False
    return (isinstance(exc, (ConnectionError, EOFError, TimeoutError))
            or (isinstance(lost, type) and isinstance(exc, lost))
            or (isinstance(exc, OSError) and exc.errno in {
                errno.ECONNABORTED, errno.ECONNRESET, errno.ECONNREFUSED,
                errno.EPIPE, errno.ETIMEDOUT, errno.EHOSTUNREACH, errno.ENETUNREACH}))


def read_only_batch(commands):
    from .const import FAST, SLOW, NTP
    from .traffic_parser import COMMANDS
    return bool(commands) and all(cmd in (*FAST, *SLOW, NTP, *COMMANDS) for cmd in commands)


class SSH:
    def __init__(self, data):
        self.data = data
        self.conn = self.proc = None
        self.lock = asyncio.Lock()
        self.closing = False
        self.opened_at = None
        self.generation = 0
        self.interruptions = 0
        self.reconnections = 0
        self.last_error = None
        self._recovery_pending = False

    @property
    def connected(self):
        return bool(not self.closing and self.conn is not None
                    and not self.conn.is_closed() and self.proc is not None)

    def snapshot(self):
        return {'ssh_status': 'connected' if self.connected else 'disconnected',
                'ssh_interruptions': self.interruptions,
                'ssh_reconnections': self.reconnections,
                'ssh_last_error': self.last_error}

    def _record_failure(self, exc):
        self.last_error = type(exc).__name__
        if retryable(exc):
            self.interruptions += 1
            self._recovery_pending = True

    async def close(self):
        self.closing = True
        if self.conn is not None:
            with suppress(Exception):
                self.conn.close()
        async with self.lock:
            await self._close_connection()

    async def _close_connection(self):
        conn = self.conn
        self.conn = self.proc = None
        self.opened_at = None
        if conn is not None:
            try:
                conn.close()
                await asyncio.wait_for(conn.wait_closed(), 5)
            except asyncio.CancelledError:
                with suppress(Exception):
                    conn.abort()
                raise
            except Exception:
                # Cleanup must not mask the error that triggered it.
                with suppress(Exception):
                    conn.abort()

    async def _connect(self):
        key = asyncssh.import_public_key(self.data['host_key'])
        self.conn = await asyncssh.connect(
            self.data['host'], port=self.data['port'],
            username=self.data['username'], password=self.data['password'],
            known_hosts=([key], [], []),
            preferred_auth=['keyboard-interactive', 'password'],
            kbdint_auth=True, password_auth=True, client_keys=[], agent_path=None,
            login_timeout=20, keepalive_interval=15, keepalive_count_max=3)
        if self.closing:
            raise RuntimeError('SSH session is closing')
        self.proc = await asyncio.wait_for(self.conn.create_process(
            term_type='vt100', term_size=(120, 40), encoding='utf-8'), 20)
        await read_prompt(self.proc)
        self.opened_at = time.monotonic()
        self.generation += 1

    async def _ensure_connection(self):
        if self.conn is not None and not self.connected:
            self._record_failure(EOFError())
            await self._close_connection()
        if (self.connected and self.opened_at is not None
                and time.monotonic() - self.opened_at >= SESSION_MAX_AGE):
            await self._close_connection()
        if not self.connected:
            await self._connect()

    async def _run_batch(self, commands):
        await self._ensure_connection()
        result = {}
        for cmd in commands:
            if self.closing:
                raise RuntimeError('SSH session is closing')
            self.proc.stdin.write(cmd + '\n')
            await self.proc.stdin.drain()
            output = await read_prompt(self.proc, 20)
            if re.search(r'session is not found', output, re.I):
                raise EOFError('SSH shell session expired')
            if ERROR.search(output):
                raise CLIError('CLI error: ' + cmd)
            result[cmd] = output
        return result

    async def run(self, commands):
        commands = tuple(commands)
        async with self.lock:
            if self.closing:
                raise RuntimeError('SSH session is closing')
            for attempt in range(2):
                try:
                    result = await self._run_batch(commands)
                except BaseException as exc:
                    if isinstance(exc, Exception) and not self.closing:
                        self._record_failure(exc)
                    # A CLI rejection with a complete prompt is synchronized.
                    # Keep the shell so another supported read can succeed.
                    if not isinstance(exc, CLIError) or self.closing:
                        await self._close_connection()
                    if (attempt or self.closing or not retryable(exc)
                            or not read_only_batch(commands)):
                        raise
                    # Discard partial output. Replay the entire read-only batch
                    # on a new pinned session; never replay arbitrary commands.
                    continue
                if self._recovery_pending:
                    self.reconnections += 1
                    self._recovery_pending = False
                return result
