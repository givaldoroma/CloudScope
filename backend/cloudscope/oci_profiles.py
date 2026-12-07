"""Inspeção local de perfis OCI: não lê chaves/tokens nem faz chamadas de rede."""

import configparser
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

REGION_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)+-\d+")


def file_status(value: str) -> str:
    if not value.strip():
        return "not_configured"
    path = Path(os.path.expandvars(os.path.expanduser(value.strip())))
    if not path.is_absolute():
        return "relative_path"
    try:
        return "present" if path.is_file() else "missing"
    except OSError:
        return "not_accessible"


def inspect_profiles(path: Path) -> dict:
    result = {"config_file": str(path), "status": "not_found", "network": "not_attempted", "profiles": []}
    try:
        if not path.is_file():
            return result
        parser = configparser.ConfigParser(interpolation=None)
        with path.open(encoding="utf-8-sig") as stream:
            parser.read_file(stream)
        names = (["DEFAULT"] if parser.defaults() else []) + parser.sections()
        profiles = []
        for name in names:
            entry = dict(parser[name])
            token_auth = bool(entry.get("security_token_file", "").strip())
            region = entry.get("region", "").strip()
            fields = ("tenancy", "region") if token_auth else ("user", "tenancy", "fingerprint", "region")
            missing = [field for field in fields if not entry.get(field, "").strip()]
            key = file_status(entry.get("key_file", ""))
            token = file_status(entry.get("security_token_file", ""))
            region_valid = REGION_PATTERN.fullmatch(region) is not None
            ready = not missing and region_valid and key == "present" and (not token_auth or token == "present")
            profiles.append({"profile": name, "region": region if region_valid else None,
                             "auth_type": "security_token" if token_auth else "api_key",
                             "missing_fields": missing, "region_valid": region_valid,
                             "key_file": key, "token_file": token,
                             "local_status": "files_present" if ready else "incomplete",
                             "authentication": "not_verified", "iam_permissions": "not_verified"})
        result.update(status="inspected", profiles=profiles)
    except (configparser.Error, UnicodeError, OSError, ValueError):
        # Exceções do parser podem conter o texto original, inclusive credenciais.
        result.update(status="could_not_inspect_safely", profiles=[])
    return result


def prepare_session(config_file: Path, token_dir: Path, repository: Path) -> dict:
    """Prepara apenas arquivos locais vazios/backup; o login continua sendo manual."""
    target = config_file.expanduser().resolve()
    tokens = token_dir.expanduser().resolve()
    repo = repository.resolve()
    if target.is_relative_to(repo) or tokens.is_relative_to(repo):
        raise ValueError("Configuração e tokens OCI devem ficar fora do repositório.")
    original = (Path.home() / ".oci/config").resolve()
    if target == original or (target.exists() and original.exists() and target.samefile(original)):
        raise ValueError("Use a configuração separada do CloudScope; o DEFAULT existente será preservado.")
    target.parent.mkdir(parents=True, exist_ok=True)
    tokens.mkdir(parents=True, exist_ok=True)
    backup = False
    try:
        # Criação exclusiva: nunca truncar uma configuração existente.
        with target.open("x", encoding="utf-8"):
            pass
    except FileExistsError:
        backup_dir = target.parent / "backups"
        backup_dir.mkdir(exist_ok=True)
        filename = "config-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".bak"
        with (backup_dir / filename).open("xb") as output:
            output.write(target.read_bytes())
        backup = True
    return {"status": "prepared", "existing_config_backed_up": backup,
            "original_default_unchanged": True, "authentication": "not_started"}


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="CloudScope — preparação local OCI sem exposição de credenciais")
    subparsers = parser.add_subparsers(dest="command", required=True)
    inspect = subparsers.add_parser("inspect")
    inspect.add_argument("--config", action="append", required=True, type=Path)
    prepare = subparsers.add_parser("prepare-session")
    prepare.add_argument("--config", type=Path, required=True)
    prepare.add_argument("--tokens", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            result = {"status": "local_inspection_only", "configs": [inspect_profiles(path) for path in args.config]}
        else:
            result = prepare_session(args.config, args.tokens, Path(__file__).resolve().parents[2])
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0
    except (OSError, ValueError):
        print(json.dumps({"status": "preparation_failed", "detail": "Não foi possível preparar a configuração separada. Confira o caminho e as permissões locais."}, ensure_ascii=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
