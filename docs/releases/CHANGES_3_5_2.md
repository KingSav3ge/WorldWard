# WorldWard 3.5.2 Pre-Alpha

Joined on 29 November 2026 from user-approved exact commits.

| Component | Commit |
| --- | --- |
| Engine | 3ce1915b2ab389fe288c55316c1f5f260361b414 |
| App | e87e968802fc72bc476f5b962342a97424175ddf (pin only) |
| Catalog | 7ef54aba82d292f1a487e0253d8479abdc78dfda (content unchanged) |

## Python included for Windows

- `tools/package_windows.py` builds `WorldWard-<version>-Windows.zip` with the
  official CPython 3.13.17 for Windows (NuGet package `python`, Python Software
  Foundation), pinned by SHA-512, in `runtime/python`.
- `tools/fetch_windows_python.cmd` adds the same Python to an existing
  WorldWard folder, such as a git checkout, after checking its SHA-512.
- The launcher now looks for `runtime\python\python.exe` first and still
  requires Python 3.12 or newer. Without it, it falls back to an installed
  Python as before.

Not executed on Windows: the launcher and fetch script are untested on a real
Windows machine. All twelve functional Alpha gates remain unqualified.
