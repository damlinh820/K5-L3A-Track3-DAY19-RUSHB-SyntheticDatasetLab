"""One command: tests -> pilot -> main dataset -> stats -> red-team.   python run_all.py"""
import subprocess
import sys

steps = [
    [sys.executable, "-m", "unittest", "tests.test_env"],
    [sys.executable, "generate.py", "--n-tasks", "10", "--attempts", "3", "--temperature", "0.8", "--seed", "0", "--out-dir", "data/pilot"],
    [sys.executable, "generate.py", "--attempts", "6", "--temperature", "0.8", "--seed", "0", "--out-dir", "data"],
    [sys.executable, "stats.py", "--dir", "data/pilot"],
    [sys.executable, "stats.py", "--dir", "data"],
    [sys.executable, "redteam.py"],
]
for s in steps:
    print(">>", " ".join(s[1:]))
    if subprocess.run(s).returncode:
        sys.exit("step failed")
