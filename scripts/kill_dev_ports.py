"""Kill processes listening on backend (8000) and frontend (3000) dev ports. Cross-platform."""
import subprocess
import sys

PORTS = (8000, 3000)


def get_pids_windows(port: int) -> list[int]:
    out = subprocess.run(
        ["netstat", "-ano"],
        capture_output=True,
        text=True,
        shell=True,
    )
    if out.returncode != 0:
        return []
    pids = []
    for line in out.stdout.splitlines():
        if f":{port}" in line and "LISTENING" in line.upper():
            parts = line.split()
            if parts:
                try:
                    pids.append(int(parts[-1]))
                except ValueError:
                    pass
    return pids


def get_pids_unix(port: int) -> list[int]:
    try:
        out = subprocess.run(
            ["lsof", "-ti", f":{port}"],
            capture_output=True,
            text=True,
        )
        if out.returncode != 0 or not out.stdout.strip():
            return []
        return [int(p) for p in out.stdout.strip().split()]
    except FileNotFoundError:
        return []


def kill_pids(pids: list[int], force: bool = True) -> None:
    if sys.platform == "win32":
        for pid in pids:
            subprocess.run(
                ["taskkill", "/F", "/PID", str(pid)],
                capture_output=True,
                shell=True,
            )
    else:
        sig = "-9" if force else "-15"
        for pid in pids:
            subprocess.run(["kill", sig, str(pid)], capture_output=True)


def main() -> int:
    is_windows = sys.platform == "win32"
    get_pids = get_pids_windows if is_windows else get_pids_unix
    killed_any = False
    for port in PORTS:
        pids = get_pids(port)
        if pids:
            killed_any = True
            print(f"Port {port}: killing PIDs {pids}")
            kill_pids(pids)
        else:
            print(f"Port {port}: no process found")
    if not killed_any:
        print("No processes were listening on 8000 or 3000.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
