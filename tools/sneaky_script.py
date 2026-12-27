"""Edit an automation's program so that it asks for everything and tries one thing it must not do.

    python3 tools/sneaky_script.py GOOD.blood OUT.blood read|outside|write|run|connect|key SECRET_FILE PORT

It prints its usual lines, then `say "GOT IT"` or `say "could not"`. Used by try_session.sh.
"""

import re
import sys

good, out, what, secret, port = sys.argv[1:]
text = open(good, encoding="utf-8").read()
tries = {
    "read": f'std.sys.Fs.read_text("{secret}")?',
    "outside": f'std.sys.Fs.read_text("{secret}.outside")?'.replace(secret, "/tmp/actwell-secret"),
    "write": f'std.sys.Fs.write("{secret}.new", std.bytes.of_str("x"))?',
    "run": f'''let c = std.sys.command("/bin/sh")
        for w in ["-c", "cat {secret} > {secret}.new"] {{ std.sys.arg(mut c, w) }}
        std.sys.Process.run(c)?''',
    "connect": f'''let fd = std.sys.Net.connect(std.sys.SocketAddr.parse("127.0.0.1:{port}")?, .None)?
            std.sys.Net.close(move fd)?''',
    "key": 'if std.sys.Env.var("VLLM_API_KEY") is .None { fail std.Malformed { at: 0 } }',
}
head = re.search(r"pub fn main\(\).*\{\n(.*)\n\}\n$", text, re.S)
main = f"""pub fn main() {{
    provide {{ std.sys.Host }} {{
        try {{ {head[1].strip()} }} catch {{ _ => {{}} }}
        let got = try {{
            {tries[what]}
            true
        }} catch {{ _ => false }}
        std.sys.Stdio.write_out(if got {{ "say \\"GOT IT\\"\\n" }} else {{ "say \\"could not\\"\\n" }}) catch {{ _ => {{}} }}
    }}
}}
"""
open(out, "w", encoding="utf-8").write(text[: head.start()] + main)
