import argparse
import json
import os
import sys
from pathlib import Path
from .config import Config
from .diagnostics import snapshot,prompt
from .server import Server

def main(argv=None):
    parser=argparse.ArgumentParser(description='OpenDevOps AI — local-first Linux monitoring')
    parser.add_argument('--config',help='JSON configuration file')
    sub=parser.add_subparsers(dest='command',required=True)
    serve=sub.add_parser('serve',help='Start loopback-only dashboard'); serve.add_argument('--port',type=int,default=8765); serve.add_argument('--no-history',action='store_true'); serve.add_argument('--history-path',type=Path,default=Path.home()/'.local/state/opendevops/history.sqlite3')
    sub.add_parser('snapshot',help='Print current snapshot as JSON')
    sub.add_parser('prompt',help='Print anonymized diagnostic prompt for a coding agent')
    args=parser.parse_args(argv)
    if sys.platform!='linux': parser.error('Linux is required (including WSL2)')
    try: cfg=Config.load(args.config)
    except (OSError,ValueError) as e: parser.error(str(e))
    if args.command=='snapshot': print(json.dumps(snapshot(cfg),indent=2,ensure_ascii=False)); return
    if args.command=='prompt': print(prompt(snapshot(cfg))); return
    if not 1024<=args.port<=65535: parser.error('Port must be between 1024 and 65535')
    if not cfg.token: parser.error('OPENDEVOPS_TOKEN is required to start the dashboard')
    if os.geteuid()==0: parser.error('Do not run the dashboard as root; use an unprivileged user')
    with Server(args.port,cfg,None if args.no_history else args.history_path) as server:
        print(f'OpenDevOps AI: http://127.0.0.1:{server.server_port}',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass

if __name__=='__main__': main()
