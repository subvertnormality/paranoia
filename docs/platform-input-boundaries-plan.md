Single-user local MCP, trusted OS and Python/CLI, repository and fetched bytes and source URLs untrusted. Guard public HTTP(S) capture against DNS answers changing across resolutions, not hostile local processes or code execution. Caller lineage strings can be accidentally malformed. Concurrent captures up to current worker limit, tens to hundreds of sources, minutes. False acceptance of private destinations or writes outside state directory high impact; recoverable block acceptable.
C1: #205 keep the exact existing Linux address cap and Windows Job Object. On Darwin query current virtual size via the system Mach ABI and allow existing size plus the 512 MiB growth budget, fail closed on error, real subprocess test for allowed modest and rejected large allocation. Mac native run must be distinguished from Linux test.
C2: #44 apply one portable literal lineage filename validator before all public uses and in shared state path construction. Keep existing ordinary IDs, reject separators, drive/stream syntax, controls, glob metacharacters and special filenames. No hostile race hardening. Test pre-provider rejection and state guard.
C3: #45 retain urllib HTTP semantics and TLS hostname validation. Direct HTTP/HTTPS connection only to per-request vetted public socket addresses, no second DNS for connect and no implicit proxy that resolves origin on behalf of capture. Every redirect validates target; preserve SEC/403 and budgets. Test transport by ordinary happy path and a refused destination using controlled stubs, no real private connections. Run real HTTPS capture and tests before PR. Docs describe limits.

The capture consumer for C1 and C3 is verified PLAN and arbitration research.
The state consumer for C2 is tracked PLAN, tracked CODE, and bound rebut.
The maintainer owns the combined-revision check before merge.

The PLAN review required observing actual vetted destinations on initial,
redirect and 403 paths, proving malformed lineage rejection before filesystem
operations, and using a native Darwin worker for platform evidence.
The implementation must use the scheme-specific port and preserve explicit
ports. The [Mach task info header](https://github.com/apple/darwin-xnu/blob/main/osfmk/mach/task_info.h)
defines the basic ABI used by the Darwin worker.
