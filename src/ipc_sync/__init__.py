__version__ = "0.1.0.post1"

from ._env import SYS
from ._file_lock import FileLock

if SYS == "nt":
    from ._win import AccessRight, Mutex, Semaphore
elif SYS == "posix":
    from ._posix import Mutex, Semaphore

__all__ = ["FileLock", "Mutex", "Semaphore"]

if SYS == "nt":
    __all__ += ["AccessRight"]
