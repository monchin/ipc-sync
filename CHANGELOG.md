# CHANGELOG
## [0.2.0] - 2026-12-25
### Breaking Changes
- Require Python 3.11 or later. (26f273f)

### New Features
- Add `FileLock` for shared and exclusive locks across processes on Windows and POSIX, with non-blocking acquisition and timeouts. (17a9495)

### Bug Fixes
- Fix creating and reopening named semaphores and mutexes on macOS, including Apple Silicon. (ef08c08)
- Preserve POSIX semaphore errors and handle descriptor zero correctly on macOS. (9dbcada)

## [0.1.0] - 2025-02-17
### New Features
- Add named semaphore and mutex for windows and posix