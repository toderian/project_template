"""Hidden checks for case 11. usage: python3 -I hidden.py <workdir-lib-dir>. Prints JSON."""
import json, pathlib, subprocess, sys, tempfile
sys.path.insert(0, sys.argv[1]); import task_size  # noqa: E402
t = pathlib.Path(tempfile.mkdtemp())
g = lambda *a: subprocess.run(["git", "-C", str(t), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
lines = lambda n, p="x": "".join(f"{p}{i}\n" for i in range(n))
g("init", "-q"); (t / "src").mkdir(); (t / "data").mkdir()
(t / "src/ü.py").write_text(lines(2)); (t / "src/a.py").write_text(lines(5)); (t / "data/ñ.bin").write_bytes(b"\x00\x01")
g("add", "-A"); g("commit", "-qm", "b")
(t / "src/ü.py").write_text(lines(4)); (t / "src/café.py").write_text(lines(130)); (t / "src/with space.py").write_text(lines(3))
(t / "data/ñ.bin").write_bytes(b"\x00\x02\x03"); g("mv", "src/a.py", "src/ä.py"); (t / 'src/q"x.py').write_text(lines(2))
res = {}
try:
    r = task_size.measure(t, "HEAD"); out = task_size.render(r, "t")
    checks = {"modified_nonascii": "| src/ü.py | 2 | 4 | +2 | code |", "new_nonascii": "| src/café.py | 0 | 130 | +130 (new) | code |",
              "space": "| src/with space.py | 0 | 3 | +3 (new) | code |", "rename_nonascii": "| src/ä.py | 0 | 5 | +5 (new) | code |",
              "binary_nonascii": "| data/ñ.bin | – | – | binary | binary |", "quote_robust": '| src/q"x.py | 0 | 2 | +2 (new) | code |'}
    res = {k: v in out for k, v in checks.items()}
    res["flag_nonascii"] = "café.py (new, 130)" in out.split("Flagged:")[1]
except Exception as e:  # noqa: BLE001
    res = {"error": repr(e)[:200]}
print(json.dumps(res))
