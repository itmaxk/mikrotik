#!/usr/bin/env python3
"""Add a website/domain to the MikroTik mihomo-proxy-ros VPN routing.

Reads RouterOS credentials from ~/.config/opencode/opencode.json (mikrotik MCP server).
Requires paramiko (available in the MikroTik MCP virtualenv).
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import paramiko

# Windows console / pipe may default to a legacy code page; force UTF-8 output.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

CONTAINER_COMMENT = "MihomoProxyRoS"
ENV_LIST = "MihomoProxyRoS"
DNS_FORWARD = "MihomoProxyRoS"
DNS_ADDR_LIST = "MihomoProxyRoS"
MIHOMO_API = os.environ.get("MIHOMO_API_URL", "http://<MIHOMO_VETH_CONTAINER_IP>:9090")
DEFAULT_GROUP = "AI"
DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"
)


def esc(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")


def load_env():
    cfg_path = Path(os.environ.get("USERPROFILE") or str(Path.home())) / ".config" / "opencode" / "opencode.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    env = cfg["mcp"]["servers"]["mikrotik"]["environment"]
    return env["MIKROTIK_HOST"], env["MIKROTIK_USERNAME"], env["MIKROTIK_PASSWORD"]


def connect():
    host, user, password = load_env()
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        host,
        username=user,
        password=password,
        look_for_keys=False,
        allow_agent=False,
        timeout=10,
    )
    return client


def ros(client, command: str, check: bool = True) -> str:
    _, stdout, stderr = client.exec_command(command, timeout=90)
    out = stdout.read().decode("utf-8", errors="replace").strip()
    err = stderr.read().decode("utf-8", errors="replace").strip()
    bad = err or "failure:" in out or "syntax error" in out or "bad command" in out or "no such item" in out
    if check and bad:
        raise RuntimeError(f"RouterOS error: {out or err}")
    return out


def parse_domain(site: str, exact: bool) -> str:
    raw = site.strip()
    if not raw:
        raise ValueError("пустой адрес сайта")
    if "://" not in raw:
        raw = "http://" + raw
    parsed = urllib.parse.urlparse(raw)
    host = parsed.hostname
    if not host:
        raise ValueError(f"не удалось определить домен из '{site}'")
    host = host.strip().rstrip(".").lower()
    if re.match(r"^\d+\.\d+\.\d+\.\d+$", host):
        raise ValueError("IP-адреса пока не поддерживаются, передайте домен сайта")
    try:
        host = host.encode("idna").decode("ascii")
    except Exception as exc:
        raise ValueError(f"некорректный домен '{host}': {exc}") from exc
    if not exact and host.startswith("www.") and host.count(".") >= 2:
        host = host[4:]
    if not DOMAIN_RE.match(host):
        raise ValueError(f"некорректный домен '{host}'")
    return host


def get_group(client) -> list[str]:
    out = ros(client, f':put [/container/envs get [find list="{esc(ENV_LIST)}" key="GROUP"] value]')
    return [g.strip() for g in out.split(",") if g.strip()]


def get_env_value(client, key: str) -> str | None:
    cmd = (
        f'{{ :local e [/container/envs find list="{esc(ENV_LIST)}" key="{esc(key)}"]; '
        f':if ([:len $e] > 0) do={{ :put ("VALUE:" . [/container/envs get $e value]) }} else={{ :put "MISSING" }} }}'
    )
    out = ros(client, cmd)
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("VALUE:"):
            return line[len("VALUE:"):]
    return None


def get_dns_fwd(client, domain: str) -> list[tuple[str, str]]:
    cmd = (
        f'{{ :local ids [/ip dns static find where name="{esc(domain)}" type=FWD]; '
        f':foreach i in=$ids do={{ :put ("DNS:" . [/ip dns static get $i forward-to] . "|" . [/ip dns static get $i disabled]) }} }}'
    )
    out = ros(client, cmd)
    res = []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("DNS:"):
            parts = line[4:].split("|", 1)
            res.append((parts[0], parts[1] if len(parts) > 1 else ""))
    return res


def api_json(path: str):
    with urllib.request.urlopen(MIHOMO_API + path, timeout=10) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def wait_mihomo_ready(timeout: float = 45.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            api_json("/version")
            return True
        except Exception:
            time.sleep(1)
    return False


def provider_has_rule(group: str, domain: str, exact: bool) -> bool:
    try:
        data = api_json("/providers/rules")
    except Exception:
        return False
    providers = data.get("providers") if isinstance(data, dict) else None
    if not isinstance(providers, dict):
        return False
    name = f"{group}_custom_rules"
    provider = providers.get(name) or providers.get(name.lower()) or providers.get(name.upper())
    if not provider:
        return False
    want = f"DOMAIN,{domain}" if exact else f"DOMAIN-SUFFIX,{domain}"
    payload = provider.get("payload") or []
    return any(str(item).strip().lower() == want.lower() for item in payload)


def resolve_via_router(client, host: str) -> str:
    cmd = f':put [:resolve "{esc(host)}"]'
    try:
        return ros(client, cmd, check=False).strip()
    except Exception:
        return ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Добавить сайт через VPN (mihomo-proxy-ros) на MikroTik")
    parser.add_argument("site", help="URL или домен сайта, например https://www.example.com/")
    parser.add_argument("--group", default=DEFAULT_GROUP, help="Группа mihomo (по умолчанию AI)")
    parser.add_argument("--exact", action="store_true", help="Только точный домен (DOMAIN), без поддоменов")
    parser.add_argument("--dry-run", action="store_true", help="Показать план без изменений")
    parser.add_argument("--no-restart", action="store_true", help="Не перезапускать контейнер")
    args = parser.parse_args()

    try:
        domain = parse_domain(args.site, args.exact)
    except ValueError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2

    client = connect()
    try:
        groups = get_group(client)
        canonical = next((g for g in groups if g.lower() == args.group.strip().lower()), None)
        if not canonical:
            print(f"Ошибка: группа '{args.group}' не найдена. Доступные группы: {', '.join(groups)}", file=sys.stderr)
            return 2
        group = canonical
        prefix = group.replace("-", "_").upper()
        env_key = f"{prefix}_DOMAIN" if args.exact else f"{prefix}_SUFFIX"
        rule_label = "DOMAIN" if args.exact else "DOMAIN-SUFFIX"
        rule_text = f"{rule_label},{domain}"

        old_val = get_env_value(client, env_key)
        existing_domains = []
        if old_val:
            existing_domains = [x.strip() for x in old_val.split(",") if x.strip()]
        domain_lower = domain.lower()
        already_in_env = any(x.lower() == domain_lower for x in existing_domains)
        new_val = old_val or ""
        if not already_in_env:
            new_val = domain if not old_val else old_val.rstrip(",") + "," + domain

        dns_entries = get_dns_fwd(client, domain)
        dns_ok = bool(dns_entries) and all(
            fwd == DNS_FORWARD and disabled.lower() in ("false", "no", "") for fwd, disabled in dns_entries
        )

        print(f"Домен: {domain}")
        print(f"Группа: {group} ({env_key})")
        print(f"Правило: {rule_text} -> {group}")
        if already_in_env:
            print(f"ENV: уже содержит {domain} ({env_key}={old_val})")
        else:
            print(f"ENV: будет {'добавлено' if old_val is None else 'обновлено'} {env_key}={new_val}")
        if dns_ok:
            print(f"DNS FWD: уже настроен на {DNS_FORWARD}")
        elif dns_entries:
            print(f"DNS FWD: будет обновлён (сейчас: {dns_entries})")
        else:
            print(f"DNS FWD: будет добавлен {domain} -> {DNS_FORWARD}")

        if args.dry_run:
            print("Dry-run: изменения не применялись.")
            return 0

        env_changed = False
        if not already_in_env:
            if old_val is None:
                cmd = (
                    f'/container/envs/add list="{esc(ENV_LIST)}" key="{esc(env_key)}" '
                    f'value="{esc(new_val)}"'
                )
            else:
                cmd = (
                    f'/container/envs/set [find list="{esc(ENV_LIST)}" key="{esc(env_key)}"] '
                    f'value="{esc(new_val)}"'
                )
            ros(client, cmd)
            env_changed = True
            print(f"ENV: обновлено {env_key}={new_val}")

        match_sub = "no" if args.exact else "yes"
        if dns_ok:
            # Убедиться, что запись не перекрыта более ранним wildcard-правилом.
            cmd_move = (
                f'{{ :local ids [/ip dns static find where name="{esc(domain)}" type=FWD]; '
                f':foreach i in=$ids do={{ /ip dns static move $i destination=0 }} }}'
            )
            ros(client, cmd_move, check=False)
            print("DNS FWD: без изменений")
        else:
            if dns_entries:
                cmd = (
                    f'/ip dns static set [find where name="{esc(domain)}" type=FWD] '
                    f'forward-to="{DNS_FORWARD}" address-list="{DNS_ADDR_LIST}" disabled=no '
                    f'match-subdomain={match_sub} comment="{esc(group)}"'
                )
            else:
                cmd = (
                    f'/ip dns static add name="{esc(domain)}" type=FWD forward-to="{DNS_FORWARD}" '
                    f'address-list="{DNS_ADDR_LIST}" match-subdomain={match_sub} comment="{esc(group)}"'
                )
            ros(client, cmd)
            cmd_move = (
                f'{{ :local ids [/ip dns static find where name="{esc(domain)}" type=FWD]; '
                f':foreach i in=$ids do={{ /ip dns static move $i destination=0 }} }}'
            )
            ros(client, cmd_move, check=False)
            print("DNS FWD: настроен")

        ros(client, "/ip dns cache flush", check=False)

        need_restart = env_changed or (not provider_has_rule(group, domain, args.exact))
        if need_restart and args.no_restart:
            print("Контейнер: перезапуск пропущен (--no-restart); изменения env применятся позже")
        elif need_restart:
            print("Контейнер: перезапуск mihomo-proxy-ros...")
            ros(client, f'/container/stop [find where comment="{CONTAINER_COMMENT}"]')
            time.sleep(5)
            ros(client, f'/container/start [find where comment="{CONTAINER_COMMENT}"]')
            if wait_mihomo_ready(45):
                print("Контейнер: запущен")
            else:
                print("Предупреждение: mihomo API не ответил после перезапуска", file=sys.stderr)
            time.sleep(1)
            ros(client, "/ip dns cache flush", check=False)
        else:
            print("Контейнер: перезапуск не требуется")

        rule_ok = provider_has_rule(group, domain, args.exact)
        probe_host = domain if args.exact else "www." + domain
        resolved = resolve_via_router(client, probe_host)
        fake_ok = resolved.startswith("198.18.") or resolved.startswith("198.19.")
        print(f"Проверка правила {group}_custom_rules: {'OK' if rule_ok else 'НЕ НАЙДЕНО'}")
        print(f"Проверка DNS {probe_host}: {resolved or 'нет ответа'} {'(fake-IP, OK)' if fake_ok else '(ожидался 198.18.x.x)'}")
        if not rule_ok or not fake_ok:
            print("Внимание: проверка не полностью успешна. Проверьте контейнер и DNS вручную.", file=sys.stderr)
            return 1
        print("Готово: сайт добавлен в маршрутизацию через VPN.")
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
