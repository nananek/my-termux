#!/data/data/com.termux/files/usr/bin/python3
"""Python workaround for okc-ssh-agent on Termux.

Speaks enough of ssh-agent's CLI to start as a daemon, and forwards the
ssh-agent protocol between the local Unix socket and OkcAgent's TCP port.
"""
import argparse
import os
import select
import socket
import subprocess
import threading


def load_token():
    token = os.environ.get("OKC_AGENT_TOKEN")
    if token is None:
        with open(os.path.expanduser("~/.config/okcagent/token"), encoding="utf-8") as f:
            token = f.read()
    token = token.strip()
    if not token:
        raise SystemExit("OkcAgent token is empty")
    return token


def relay(client, app):
    client.setblocking(False)
    app.setblocking(False)
    socks = [client, app]
    while socks:
        readable, _, _ = select.select(socks, [], [])
        for src in readable:
            dst = app if src is client else client
            try:
                data = src.recv(65536)
            except OSError:
                data = b""
            if not data:
                socks.remove(src)
                try:
                    dst.shutdown(socket.SHUT_WR)
                except OSError:
                    pass
                if socks:
                    continue
                break
            try:
                dst.sendall(data)
            except OSError:
                socks.remove(src)
                break


def handle(client, token):
    tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp.bind(("127.0.0.1", 0))
    tcp.listen(1)
    tcp.settimeout(10)
    port = tcp.getsockname()[1]
    subprocess.Popen(
        [
            "am", "broadcast",
            "-n", "org.ddosolitary.okcagent/.SshProxyReceiver",
            "--ei", "org.ddosolitary.okcagent.extra.SSH_PROTO_VER", "0",
            "--ei", "org.ddosolitary.okcagent.extra.PROXY_PORT", str(port),
            "--es", "org.ddosolitary.okcagent.extra.TOKEN", token,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        app, _ = tcp.accept()
    except socket.timeout:
        client.close()
        tcp.close()
        return
    tcp.close()
    try:
        relay(client, app)
    finally:
        client.close()
        app.close()


def serve(listener, token):
    while True:
        try:
            client, _ = listener.accept()
        except OSError:
            break
        threading.Thread(target=handle, args=(client, token), daemon=True).start()


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("-a", "--bind", dest="addr")
    parser.add_argument("-D", action="store_true")
    parser.add_argument("-d", action="store_true")
    parser.add_argument("-s", "--bash", action="store_true")
    parser.add_argument("-c", "--csh", action="store_true")
    args, _ = parser.parse_known_args()

    token = load_token()
    tmpdir = os.environ.get("TMPDIR") or os.path.join(
        os.environ.get("PREFIX", "/tmp"), "tmp"
    )
    path = args.addr or os.path.join(tmpdir, "okc-ssh-agent.sock")

    try:
        os.unlink(path)
    except FileNotFoundError:
        pass

    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(path)
    os.chmod(path, 0o600)
    listener.listen(32)

    if not args.D and not args.d:
        pid = os.fork()
        if pid > 0:
            print(f'SSH_AUTH_SOCK="{path}"; export SSH_AUTH_SOCK;')
            print(f"SSH_AGENT_PID={pid}; export SSH_AGENT_PID;")
            print(f"echo Agent pid {pid};")
            return
        os.setsid()
        devnull = os.open(os.devnull, os.O_RDWR)
        os.dup2(devnull, 0)
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)

    try:
        serve(listener, token)
    finally:
        listener.close()


if __name__ == "__main__":
    main()
