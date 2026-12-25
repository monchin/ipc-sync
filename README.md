# ipc-sync
Cross-platform utils for IPC (inter-processing communication) in Python

You can create a named IPC tool like semaphore or mutex here. Onced you created here, you can use it everywhere in your computer. You can also just open a named IPC tool and use it if it has been created somewhere else before.
## Installation

Requires Python 3.11 or later.

```bash
pip install ipc-sync
```
## Usage
### Semaphore
A named semaphore is offered.
```python
from ipc_sync import Semaphore

sem = Semaphore("/test_sem", create = True, init_val = 1)
## or if it has been created somewhere else before
# sem = Semaphore("/test_sem", create = False)
with sem.guard():
    ... # critical section
## or if you don't want to use "with" syntax
# sem.wait()
# try:
#     ... # critical section
# finally:
#     sem.post()

sem.close()
sem.unlink() # if you want to delete the semaphore. 
             # Don't do this if you are using it somewhere else.
```
Once you created a named semaphore, you can use it in c/cpp like
```c
#ifdef _WIN32
#define Semaphore HANDLE
Semaphore sem = OpenSemaphore(SEMAPHORE_ALL_ACCESS, FALSE, "/test_sem");
#else
#include <semaphore.h>
#define Semaphore sem_t
Semaphore sem = sem_open("/test_sem", 0);
#endif
```
### Mutex
A named mutex is offered.

Note that as posix does not offer named mutex, we use named semaphore with init_val 1 instead.
```python
from ipc_sync import Mutex

mtx = Mutex("/test_mtx", create = True)
## or if it has been created somewhere else before
# mtx = Mutex("/test_mtx", create = False)
with mtx.guard():
    ... # critical section
## or if you don't want to use "with" syntax
# mtx.acquire()
# try:
#     ... # critical section
# finally:
#     mtx.release()

mtx.close()
mtx.unlink() # if you want to delete the mutex. 
             # Don't do this if you are using it somewhere else.
```

### FileLock

Use a dedicated file to coordinate readers and writers across local processes.
All callers must use the same file. Create its parent directory first.

```python
from ipc_sync import FileLock

with FileLock("watcher.lock"):
    ...  # one writer

with FileLock("watcher.lock", shared=True):
    ...  # multiple readers can hold the lock together
```

For a status check, open an existing lock file without creating one.
A missing file raises `FileNotFoundError`.

```python
reader = FileLock("watcher.lock", shared=True, create=False)
if reader.acquire(blocking=False):
    try:
        ...  # no writer holds the lock
    finally:
        reader.release()
```

`acquire()` waits by default. Pass `blocking=False` for an immediate attempt or
`timeout=2.5` to wait up to 2.5 seconds. Both return `False` on contention
once the wait expires. Use a separate instance for each concurrent caller.
The lock is non-reentrant. `with lock.guard():` also works.

The lock uses `flock` on POSIX and `LockFileEx` on the first byte on Windows.
Keep the file in place. Unlocking closes the handle and leaves the file intact.
After a process exits, the OS releases its lock once all handles to that open
file description are closed. Avoid passing a held lock across a fork.
