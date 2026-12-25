__version__ = "0.2.0"

from ._env import SYS
from ._file_lock import FileLock

if SYS == "nt":
    from ._win import AccessRight, Mutex, Semaphore
elif SYS == "posix":
    from ._posix import Mutex, Semaphore

__all__ = ["FileLock", "Mutex", "Semaphore"]

if SYS == "nt":
    __all__ += ["AccessRight"]
