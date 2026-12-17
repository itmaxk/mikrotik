# DNS и DoH: история, проверки и текущая схема

## Исходные настройки установщика mihomo-proxy-ros

Установщик `mihomo-proxy-ros` прописывает:

```routeros
/ip dns set allow-remote-requests=yes cache-max-ttl=1d cache-size=15000KiB \
  doh-max-concurrent-queries=500 doh-max-server-connections=10 \
  servers=9.9.9.9 use-doh-server=https://9.9.9.9/dns-query verify-doh-cert=yes
```

Также создаются именованные forwarders:

| Имя | Назначение |
|---|---|
| `MihomoProxyRoS` | DNS контейнера mihomo (для проксируемых доменов) |
| `Google` | DoH `https://8.8.8.8/dns-query` |
| `CloudFlare` | DoH `https://1.1.1.1/dns-query` |
| `Quad9` | DoH `https://9.9.9.9/dns-query` |
| `Yandex_DoH` | DoH `https://77.88.8.88/dns-query` |
| `XBOX` / `XBOX-DOH` | DNS для Xbox |
| `Yandex` | обычный DNS `77.88.8.8,77.88.8.1` |
| `Google8` | обычный DNS `8.8.8.8` |

## Проверка DoH-серверов на RouterOS 7.25.3

Проверка выполнялась через `/tool fetch` с произвольным DNS-запросом
(`https://<ip>/dns-query?dns=<base64-запрос>`). Для health-check использовался
`check-certificate=no`, так как `/tool fetch` в RouterOS не имеет встроенного CA-хранилища
и с `check-certificate=yes` падает с `SSL: ssl: no trusted CA certificate found (6)`.
Сам DoH при этом работает с `verify-doh-cert=yes`.

**Рабочие DoH-эндпоинты (проверены):**

- `https://8.8.8.8/dns-query`
- `https://8.8.4.4/dns-query`
- `https://1.1.1.1/dns-query`
- `https://1.0.0.1/dns-query`
- `https://94.140.14.14/dns-query` (AdGuard DNS, фильтрующий)

**Не работавшие:**

- `https://9.9.9.9/dns-query` — HTTP 505, требует HTTP/2 (RouterOS 7.25.3 не подходит);
- `https://77.88.8.88/dns-query`;
- `https://208.67.222.222/dns-query`.

**Грабли RouterOS:** при установленном `use-doh-server` список `servers` игнорируется.
Эмпирически проверено: пока задан DoH, обычные `servers` не используются как fallback.

## История: первый вариант failover (удалён)

Сначала был написан скрипт `dns-failover`, который раз в минуту проверял DoH-эндпоинты
и переключал `/ip dns` по цепочке:

1. `https://8.8.8.8/dns-query`
2. `https://8.8.4.4/dns-query`
3. `https://1.1.1.1/dns-query`
4. `https://1.0.0.1/dns-query`
5. `https://94.140.14.14/dns-query`
6. обычный DNS: `use-doh-server=""`, `servers=9.9.9.9,1.1.1.1`

При восстановлении любого верхнего сервера возвращался на `8.8.8.8`.
Цепочка была проверена имитацией блокировки через blackhole-маршруты `DNS_FAILOVER_TEST`
(по одному добавлялись/удалялись).

После внедрения AdGuard Home этот скрипт и планировщик были удалены с роутера, чтобы не
конфликтовать с AdGuard (он возвращал `use-doh-server` и пускал запросы мимо фильтра).
Исходник сохранён в [scripts/archive/dns-failover.rsc](../scripts/archive/dns-failover.rsc).

## Текущая схема DNS

1. LAN-клиенты получают по DHCP DNS `<ROUTER_LAN_IP>`.
2. RouterOS DNS (`/ip dns`):
   - `servers=<ADGUARD_VETH_CONTAINER_IP>`;
   - `use-doh-server=""`;
   - `verify-doh-cert=yes` (остаётся в конфиге, но не используется без DoH);
   - `allow-remote-requests=yes`, `cache-size=15000KiB`, `cache-max-ttl=1d`,
     `max-concurrent-queries=100`, `query-server-timeout=2s`, `query-total-timeout=10s`,
     `doh-max-server-connections=10`, `doh-max-concurrent-queries=500`, `doh-timeout=5s`.
3. Статические FWD-записи:
   - проксируемые домены → `forward-to=MihomoProxyRoS` (DNS контейнера mihomo, fake-IP);
   - рекламные домены → `forward-to=AdGuardHome` (DNS контейнера AdGuard Home);
   - российские домены из ресурсов установщика → `forward-to=Yandex`.
4. Остальные домены RouterOS отправляет в AdGuard Home.
5. AdGuard Home резолвит их через DoH-цепочку:
   `8.8.8.8 → 8.8.4.4 → 1.1.1.1 → 1.0.0.1 → 94.140.14.14`, fallback из
   `https://.../dns-query` → plain `9.9.9.9`, `1.1.1.1`; bootstrap `9.9.9.9`, `1.1.1.1`;
   режим `load_balance`; `upstream_timeout=5`; DNS cache 4MB.

Если контейнер AdGuard Home останавливается, скрипт `adguard-failover` переключает RouterOS на
прямой DoH `https://8.8.8.8/dns-query` — см. [docs/05-adguard-failover.md](05-adguard-failover.md).

## Проверки

```routeros
/ip dns print
/ip dns forwarders print detail
:put [:resolve "<домен>"]
```

```powershell
Resolve-DnsName <домен> -Type A -Server <ROUTER_LAN_IP>
```
