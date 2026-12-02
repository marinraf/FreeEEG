"""
Live electrode-contact dashboard for a FreeEEG board, standard library only.

Connect the computer to the board's WiFi access point, then:

    python3 client/FreeEEG/util/contact.py

A browser tab opens with one tile per input: the 8 channels, REF and BIAS,
refreshed every 0.5 s.

    green  in contact
    red    active in the web config but not in contact
    grey   not active in the web config (powered down / not an electrode)
    ?      cannot be told from the data (REF and BIAS only)

How each state is worked out:
  * Channels: the board's lead-off flags (when "lead-off detection" is on in
    the web config) plus saturation. A channel is red if it is flagged in more
    than half of the packets of the window, or saturated in more than 20 % of
    its samples.
  * REF and BIAS have no comparator of their own, so they are inferred:
      - any channel green -> REF and BIAS are both in contact (a detached REF
        saturates every channel, a detached BIAS lets the lead-off current
        pull the body to the rail and flags every channel);
      - every channel saturated but none flagged -> REF off;
      - every channel flagged but none saturated -> BIAS off;
      - anything else (e.g. everything in the air) -> "?".

The active channels and gains are read from http://<board>/config before
streaming starts (the board only serves HTTP while it is not measuring).
Changes made on the web page while this runs are picked up on the next run.
"""
import argparse
import json
import socket
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from .probe import parse_compact, VREF, ADC_MAX
except ImportError:  # run as a plain script
    from probe import parse_compact, VREF, ADC_MAX

N_CH = 8
WINDOW_S = 0.5
FLAG_FRAC = 0.5  # flagged in more than this fraction of packets -> off
SAT_FRAC = 0.2   # saturated in more than this fraction of samples -> off
MODE_NAMES = {-1: "powered down", 0: "normal", 1: "shorted", 2: "bias meas",
              3: "MVDD", 4: "temperature", 5: "test signal", 6: "bias drp", 7: "bias drn"}


def fetch_config(ip, sock, dev):
    """Stops any running stream (HTTP is off while measuring) and reads
    /config. Returns the parsed JSON or None."""
    sock.sendto(b"stop", dev)
    for _ in range(3):
        time.sleep(0.5)
        try:
            with urllib.request.urlopen(f"http://{ip}/config", timeout=2) as r:
                return json.loads(r.read())
        except (OSError, ValueError):
            pass
    return None


class Monitor:
    def __init__(self, cfg, labels, ref_label, bias_label, default_gain):
        self.cfg = cfg
        self.labels = labels
        self.ref_label = ref_label
        self.bias_label = bias_label
        self.default_gain = default_gain
        self.lock = threading.Lock()
        self.state = {"waiting": True}
        self.reset_window()

    def reset_window(self):
        self.samples = []  # rows of compact samples
        self.flags = []    # loff_p per packet (None if not sent)

    def add_packet(self, samples, loff_p):
        self.samples.extend(samples)
        self.flags.append(loff_p)

    def channels_layout(self, n_compact):
        """[(channel index, compact column or None, mode, gain)] for CH1-8."""
        if self.cfg is not None:
            out, col = [], 0
            for i, ch in enumerate(self.cfg["channels"][:N_CH]):
                mode = ch["mode"]
                out.append((i, None if mode == -1 else col, mode, ch["gain"]))
                if mode != -1:
                    col += 1
            return out
        # No config: assume the first n_compact channels are electrodes.
        return [(i, i if i < n_compact else None, 0 if i < n_compact else -1,
                 self.default_gain) for i in range(N_CH)]

    def compute(self, last_rx):
        cfg = self.cfg
        rows, flags = self.samples, self.flags
        n_compact = len(rows[0]) if rows else 0
        flags_sent = any(f is not None for f in flags)
        lead_off = cfg["lead_off"] if cfg is not None else flags_sent
        comm_ref = cfg["comm_ref"] if cfg is not None else True

        tiles, electrodes = [], []
        for i, col, mode, gain in self.channels_layout(n_compact):
            pin = 2 * i + 1
            tile = {"name": self.labels[i] or f"CH{i + 1}",
                    "sub": f"CH{i + 1} · pin {pin}", "state": "off", "detail": ""}
            if mode != 0:
                tile["detail"] = MODE_NAMES.get(mode, f"mode {mode}")
                tiles.append(tile)
                continue
            vals = [r[col] for r in rows if col is not None and col < len(r)]
            if not vals:
                tile.update(state="unknown", detail="no data")
                tiles.append(tile)
                continue
            sat = sum(1 for v in vals if abs(v) >= ADC_MAX - 1) / len(vals)
            fl = [f >> i & 1 for f in flags if f is not None]
            flagged = lead_off and fl and sum(fl) / len(fl) > FLAG_FRAC
            saturated = sat > SAT_FRAC
            mean = sum(vals) / len(vals)
            rms = (sum((v - mean) ** 2 for v in vals) / len(vals)) ** 0.5
            rms_uv = rms * VREF / (gain * ADC_MAX) * 1e6
            if flagged or saturated:
                why = "no contact" if flagged else "saturated"
                tile.update(state="bad", detail=why)
            else:
                tile.update(state="good", detail=f"{rms_uv:,.0f} µV rms")
            electrodes.append({"flagged": bool(flagged), "saturated": saturated,
                               "good": not (flagged or saturated)})
            tiles.append(tile)

        any_good = any(e["good"] for e in electrodes)
        all_sat_unflagged = electrodes and all(e["saturated"] and not e["flagged"] for e in electrodes)
        all_flag_unsat = electrodes and all(e["flagged"] and not e["saturated"] for e in electrodes)

        ref = {"name": self.ref_label, "sub": "REF · pin 17", "state": "off", "detail": ""}
        bias = {"name": self.bias_label, "sub": "BIAS · pin 18", "state": "off", "detail": ""}
        if not electrodes:
            ref["detail"] = bias["detail"] = "no normal channel"
        else:
            if not comm_ref:
                ref["detail"] = "common reference off"
            elif any_good:
                ref.update(state="good", detail="inferred")
            elif all_sat_unflagged:
                ref.update(state="bad", detail="all saturated")
            else:
                ref.update(state="unknown", detail="cannot tell")
            if not lead_off:
                bias.update(state="unknown", detail="turn on lead-off detection")
            elif any_good:
                bias.update(state="good", detail="inferred")
            elif all_flag_unsat:
                bias.update(state="bad", detail="all without contact")
            else:
                bias.update(state="unknown", detail="cannot tell")

        notes = []
        if cfg is None:
            notes.append("Could not read the board configuration: assuming the first "
                         f"{n_compact} channels are in normal mode.")
        if not lead_off:
            notes.append("Lead-off detection is off in the web config: "
                         "only saturated channels are detected.")
        stale = time.time() - last_rx > 2.0
        if stale:
            notes.append("No data from the board. Is this computer on the FreeEEG WiFi?")
        return {"waiting": False, "stale": stale, "top": [bias, ref], "channels": tiles,
                "notes": notes, "rate": round(len(rows) / WINDOW_S)}

    def update(self, last_rx):
        st = self.compute(last_rx)
        with self.lock:
            self.state = st
        self.reset_window()

    def get(self):
        with self.lock:
            return self.state


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FreeEEG contact</title>
<style>
  :root { --bg:#111418; --fg:#f1f3f4; --muted:#9aa0a6;
          --good:#1e8e3e; --bad:#d93025; --off:#3c4043; }
  * { box-sizing:border-box; }
  body { margin:0; padding:16px; background:var(--bg); color:var(--fg);
         font:16px/1.3 -apple-system, system-ui, sans-serif; }
  h1 { font-size:18px; font-weight:600; margin:0 0 12px; color:var(--muted); }
  .grid { display:grid; gap:12px; margin-bottom:12px; }
  .top { grid-template-columns:repeat(2, 1fr); }
  .chs { grid-template-columns:repeat(4, 1fr); }
  @media (max-width:640px) { .chs { grid-template-columns:repeat(2, 1fr); } }
  .tile { border-radius:14px; padding:16px; min-height:120px; display:flex;
          flex-direction:column; justify-content:space-between;
          border:3px solid transparent; transition:background .2s; }
  .good { background:var(--good); }
  .bad  { background:var(--bad); }
  .off  { background:var(--off); color:var(--muted); }
  .unknown { background:transparent; border:3px dashed var(--muted); color:var(--muted); }
  .name { font-size:40px; font-weight:700; }
  .sub { font-size:13px; opacity:.85; }
  .status { font-size:20px; font-weight:700; }
  .detail { font-size:13px; opacity:.9; }
  .stale .tile { opacity:.35; }
  .notes p { background:#3c2a00; color:#fdd663; border-radius:8px; padding:8px 12px; margin:6px 0; }
  .legend { color:var(--muted); font-size:13px; display:flex; gap:16px; flex-wrap:wrap; }
  .legend span::before { content:""; display:inline-block; width:12px; height:12px;
                         border-radius:3px; margin-right:6px; vertical-align:-1px; }
  .lg::before { background:var(--good); } .lb::before { background:var(--bad); }
  .lo::before { background:var(--off); } .lu::before { border:2px dashed var(--muted); }
</style></head><body>
<h1>FreeEEG · electrode contact <span id="rate"></span></h1>
<div id="notes" class="notes"></div>
<div id="main">
  <div id="top" class="grid top"></div>
  <div id="chs" class="grid chs"></div>
</div>
<div class="legend">
  <span class="lg">in contact</span><span class="lb">active, no contact</span>
  <span class="lo">not active in the web config</span><span class="lu">cannot tell</span>
</div>
<script>
const WORD = {good:"OK", bad:"BAD", off:"NOT ACTIVE", unknown:"?"};
function esc(s) { const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
function tile(t) {
  return `<div class="tile ${t.state}"><div><div class="name">${esc(t.name)}</div>
    <div class="sub">${esc(t.sub)}</div></div><div><div class="status">${WORD[t.state]}</div>
    <div class="detail">${esc(t.detail)}</div></div></div>`;
}
async function tick() {
  try {
    const s = await (await fetch("/state", {cache:"no-store"})).json();
    if (s.waiting) {
      document.getElementById("notes").innerHTML = "<p>Connecting to the board…</p>";
    } else {
      document.getElementById("top").innerHTML = s.top.map(tile).join("");
      document.getElementById("chs").innerHTML = s.channels.map(tile).join("");
      document.getElementById("notes").innerHTML = s.notes.map(n => `<p>${esc(n)}</p>`).join("");
      document.getElementById("main").className = s.stale ? "stale" : "";
      document.getElementById("rate").textContent = s.stale ? "" : `· ${s.rate} samples/s`;
    }
  } catch (e) {
    document.getElementById("notes").innerHTML = "<p>contact.py is not running.</p>";
  }
}
tick(); setInterval(tick, 500);
</script></body></html>
"""


def serve(monitor, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/state":
                body, ctype = json.dumps(monitor.get()).encode(), "application/json"
            else:
                body, ctype = PAGE.encode(), "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    ap = argparse.ArgumentParser(description="FreeEEG live electrode-contact dashboard")
    ap.add_argument("--ip", default="192.168.4.1")
    ap.add_argument("--port", type=int, default=69, help="board UDP port")
    ap.add_argument("--http-port", type=int, default=8765, help="local port for the page")
    ap.add_argument("--labels", default="F7,F8,O1,O2,CPz",
                    help="comma-separated electrode names for CH1..CH8 (blank keeps CHn)")
    ap.add_argument("--ref", default="Fp2", help="name of the REF electrode")
    ap.add_argument("--bias", default="Fp1", help="name of the BIAS electrode")
    ap.add_argument("-g", "--gain", type=int, default=24,
                    help="gain to assume if the board config cannot be read")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    labels = (args.labels.split(",") + [""] * N_CH)[:N_CH]
    labels = [l.strip() for l in labels]

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("", 6969))
    sock.settimeout(0.1)
    dev = (args.ip, args.port)

    print(f"Reading the configuration from http://{args.ip}/config ...")
    cfg = fetch_config(args.ip, sock, dev)
    if cfg is None:
        print("  could not read it; assuming the first channels in the packets are electrodes.")
    else:
        active = [f"CH{i + 1}" for i, c in enumerate(cfg["channels"]) if c["mode"] == 0]
        print(f"  normal channels: {', '.join(active) or 'none'}; "
              f"common reference {'on' if cfg['comm_ref'] else 'off'}; "
              f"lead-off detection {'on' if cfg['lead_off'] else 'off'}")

    monitor = Monitor(cfg, labels, args.ref, args.bias, args.gain)
    httpd = serve(monitor, args.http_port)
    url = f"http://127.0.0.1:{args.http_port}/"
    print(f"Dashboard at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)

    def start():
        sock.sendto(f"time {time.time():.6f}".encode(), dev)  # the board has no clock battery
        sock.sendto(b"start", dev)

    start()
    last_rx = time.time()
    last_start = time.time()
    next_update = time.time() + WINDOW_S
    try:
        while True:
            try:
                data, _ = sock.recvfrom(65535)
                parsed = parse_compact(data)
                if parsed is not None:
                    samples, loff_p, _ = parsed
                    monitor.add_packet(samples, loff_p)
                    last_rx = time.time()
            except socket.timeout:
                pass
            now = time.time()
            if now >= next_update:
                next_update += WINDOW_S
                if now - next_update > WINDOW_S:  # fell behind (e.g. laptop slept)
                    next_update = now + WINDOW_S
                monitor.update(last_rx)
            # Board rebooted or the "start" was lost: ask again.
            if now - last_rx > 3.0 and now - last_start > 3.0:
                start()
                last_start = now
    except KeyboardInterrupt:
        pass
    finally:
        sock.sendto(b"stop", dev)
        sock.close()
        httpd.shutdown()
        print("\n'stop' sent.")


if __name__ == "__main__":
    main()
