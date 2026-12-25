"""在 Linux 上用真实 Mihomo 比较两份展开后的配置。
用法：python3 compare.py mihomo geo目录 old.json new.json 样本.json 输出.json
只听 127.0.0.1，出口全是 REJECT。"""
import json, os, random, re, socket, struct, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def varint(b, i):
    n = s = 0
    while True:
        n |= (b[i] & 127) << s; s += 7; i += 1
        if b[i - 1] < 128:
            return n, i


def fields(b):
    i = 0
    while i < len(b):
        k, i = varint(b, i)
        if k & 7 == 0:
            v, i = varint(b, i)
        elif k & 7 == 2:
            n, i = varint(b, i); v = b[i:i + n]; i += n
        else:
            raise ValueError("geosite.dat 格式不符")
        yield k >> 3, v


def geosite(path, wanted, count):
    """每个分类取若干域名：完整域名原样，后缀加上 www."""
    rnd, out = random.Random(7), {}
    for _, site in fields(Path(path).read_bytes()):
        code, rows = None, []
        for k, v in fields(site):
            if k == 1:
                code = v.decode().lower()
                if code not in wanted:
                    break
            elif k == 2:
                rows.append(v)
        if code in wanted:
            names = []
            for r in rows:
                d = dict(fields(r))
                if d.get(1, 0) in (2, 3):
                    names.append(("" if d[1] == 3 else "www.") + d[2].decode())
            out[code] = sorted(rnd.sample(names, min(count, len(names))))
    return out


class Core:
    def __init__(self, binary, geo, conf):
        self.dir = tempfile.TemporaryDirectory(prefix="policy-cmp-")
        for f in ("geosite.dat", "geoip.dat", "country.mmdb"):
            os.symlink(os.path.abspath(os.path.join(geo, f)), os.path.join(self.dir.name, f))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]
        conf = dict(conf, **{"mixed-port": self.port, "bind-address": "127.0.0.1"})
        path = os.path.join(self.dir.name, "config.yaml")
        Path(path).write_text(json.dumps(conf, ensure_ascii=False), encoding="utf-8")
        self.log = open(os.path.join(self.dir.name, "log"), "w+", encoding="utf-8")
        self.proc = subprocess.Popen([binary, "-d", self.dir.name, "-f", path], stdout=self.log, stderr=self.log)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), 1).close(); return
            except OSError:
                if self.proc.poll() is not None:
                    break
                time.sleep(0.2)
        text = Path(self.log.name).read_text(encoding="utf-8")[-800:]
        self.close(); raise RuntimeError("内核没有启动：" + text)

    def close(self):
        self.proc.terminate(); self.proc.wait(10); self.log.close(); self.dir.cleanup()

    def tcp(self, host, port, src):
        with socket.create_connection(("127.0.0.1", self.port), 5, (src, 0)) as s:
            s.sendall(f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n".encode())
            try:
                s.recv(64); s.sendall(b"x"); s.recv(64)
            except OSError:
                pass

    def udp(self, ip, port, src, sport):
        with socket.create_connection(("127.0.0.1", self.port), 5, (src, 0)) as s, \
                socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); u.bind((src, sport))
            s.sendall(b"\x05\x01\x00"); s.recv(2)
            s.sendall(b"\x05\x03\x00\x01\0\0\0\0\0\0"); r = s.recv(10)
            u.sendto(b"\0\0\0\x01" + socket.inet_aton(ip) + struct.pack(">H", port) + b"x", ("127.0.0.1", struct.unpack(">H", r[8:10])[0]))
            time.sleep(0.05)

    def results(self):
        time.sleep(3); out = {}
        text = Path(self.log.name).read_text(encoding="utf-8")
        for m in re.finditer(r'\[(TCP|UDP)\] ([\d.]+):(\d+)\S* --> (\S+) (?:match (.+?) using|doesn\'t match any rule using) (.+?)\[REJECT\]', text):
            net, src, sport, dst, rule, group = m.groups()
            key = f"{net} {src}{':' + sport if net == 'UDP' and sport == '3074' else ''} {dst}"
            out[key] = [group, rule or "MATCH"]
        return out, text


def run(binary, geo, conf, tcp, udp):
    core = Core(binary, geo, conf)
    try:
        with ThreadPoolExecutor(16) as pool:
            list(pool.map(lambda x: core.tcp(*x), tcp))
        for x in udp:
            core.udp(*x)
        return core.results()
    finally:
        core.close()


if __name__ == "__main__":
    binary, geo, old, new, samples, output = sys.argv[1:]
    old, new, samples = (json.loads(Path(f).read_text(encoding="utf-8")) for f in (old, new, samples))
    sites = geosite(os.path.join(geo, "geosite.dat"), set(samples["geosite"]), samples["count"])
    domains = sorted({d for v in sites.values() for d in v} | set(samples["domains"]))
    tcp = [(d, 443, "127.0.0.1") for d in domains] + [tuple(x) for x in samples["tcp"]]
    udp = [tuple(x) for x in samples["udp"]]
    with ThreadPoolExecutor(2) as pool:
        (a, la), (b, lb) = pool.map(lambda c: run(binary, geo, c, tcp, udp), (old, new))
    print("样本", len(tcp) + len(udp), "旧命中", len(a), "新命中", len(b), "分类缺数据", sorted(set(samples["geosite"]) - set(sites)))
    if len(a) != len(b) or len(a) < len(tcp) * 0.98:
        print("记录不全，日志片段：", la[-600:])
    Path(output).write_text(json.dumps({"old": a, "new": b, "sites": sites}, ensure_ascii=False), encoding="utf-8")
