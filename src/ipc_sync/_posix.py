import ctypes.util
import operator
import os
import sys
from ctypes import CDLL, c_char_p, c_int, c_uint, c_void_p

from ._base import BaseMutex, BaseSemaphore

libc = CDLL(ctypes.util.find_library("c"), use_errno=True)

libc.sem_open.restype = c_void_p
# sem_open is variadic. Apple ARM64 passes mode and value differently from fixed arguments.
libc.sem_open.argtypes = [c_char_p, c_int]

libc.sem_wait.argtypes = [c_void_p]
libc.sem_post.argtypes = [c_void_p]

libc.sem_close.argtypes = [c_void_p]
libc.sem_unlink.argtypes = [c_char_p]


def _as_uint(value: int) -> int:
    number = operator.index(value)
    if not 0 <= number <= c_uint(-1).value:
        raise OverflowError("Semaphore argument out of range for unsigned int")
    return number


class Semaphore(BaseSemaphore):
    def __init__(self, name: str, create: bool, init_val: int = 1, mode: int = 0o644):
        if create:
            mode = _as_uint(mode)
            init_val = _as_uint(init_val)
        super().__init__(name, create, init_val)

        if create:
            # ctypes only checks the fixed arguments of this variadic function.
            handle = libc.sem_open(
                self._name.encode("utf-8"),
                os.O_CREAT | os.O_EXCL,
                c_uint(mode),
                c_uint(init_val),
            )
        else:
            handle = libc.sem_open(self._name.encode("utf-8"), 0)

        # SEM_FAILED is (sem_t *)-1 on macOS and NULL on Linux with glibc.
        if handle == c_void_p(-1).value or (handle is None and sys.platform != "darwin"):
            raise OSError(
                ctypes.get_errno(),
                f"Failed to {'create' if create else 'open'} named semaphore '{self._name}'",
            )

        # Darwin may return descriptor 0 as a valid handle. Reserve None for closed.
        self._sem = 0 if handle is None else handle

    def _handle(self) -> int:
        if self._sem is None:
            raise ValueError("Semaphore is closed")
        return self._sem

    def wait(self):
        if libc.sem_wait(self._handle()) == -1:
            raise OSError(ctypes.get_errno(), "sem_wait failed")

    def post(self):
        if libc.sem_post(self._handle()) == -1:
            raise OSError(ctypes.get_errno(), "sem_post failed")

    def close(self):
        if self._sem is not None:
            if libc.sem_close(self._sem) == -1:
                raise OSError(ctypes.get_errno(), "sem_close failed")
            self._sem = None

    def unlink(self):
        if libc.sem_unlink(self._name.encode("utf-8")) == -1:
            raise OSError(ctypes.get_errno(), "sem_unlink failed")


class Mutex(BaseMutex):
    """
    Posix does not offer named mutex, so we use named semaphore with init_val 1
    instead
    """

    def __init__(self, name: str, create: bool, mode: int = 0o644):
        self._mtx = Semaphore(name, create, 1, mode)

    def acquire(self):
        self._mtx.wait()

    def release(self):
        self._mtx.post()

    def close(self):
        self._mtx.close()

    def unlink(self):
        self._mtx.unlink()
