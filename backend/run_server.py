"""Servidor local de processo único; sem reload e sem exposição à rede."""

import argparse
from pathlib import Path

import uvicorn

from cloudscope.api import create_app

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=8000)
parser.add_argument("--store", type=Path, required=True)
parser.add_argument("--instance-id", required=True)
args = parser.parse_args()
uvicorn.run(create_app(args.store, instance_id=args.instance_id), host="127.0.0.1", port=args.port, workers=1)
