# MikroTik L009UiGS — доработки, настройки и грабли

Публичная техническая документация по настройке домашнего роутера MikroTik L009UiGS-2HaxD:
RouterOS, контейнеры `mihomo-proxy-ros` и `AdGuard Home`, DNS/DoH, автоматический failover DNS,
блокировка рекламы, добавление сайтов в маршрутизацию через VPN и автоматический failover VPN
по собственной очереди узлов.

> **Важно:** репозиторий очищен от персональных данных. Все внутренние адреса, учётные данные,
> серийные номера, MAC-адреса, ссылки на личные подписки и индивидуальные домены заменены
> плейсхолдерами или не включены. Подробности — в [docs/08-security-and-sanitization.md](docs/08-security-and-sanitization.md).

## Плейсхолдеры

Перед применением шаблонов из `configs/` и `scripts/` замените плейсхолдеры на свои значения:

| Плейсхолдер | Что означает |
|---|---|
| `<ROUTER_LAN_IP>` | IP роутера в LAN (шлюз и DNS для клиентов) |
| `<LAN_SUBNET>` | Подсеть LAN |
| `<MIHOMO_VETH_SUBNET>` | Подсеть veth контейнера mihomo |
| `<MIHOMO_VETH_ROUTER_IP>` | IP роутера на veth mihomo |
| `<MIHOMO_VETH_CONTAINER_IP>` | IP контейнера mihomo |
| `<ADGUARD_VETH_SUBNET>` | Подсеть veth контейнера AdGuard Home |
| `<ADGUARD_VETH_ROUTER_IP>` | IP роутера на veth AdGuard Home |
| `<ADGUARD_VETH_CONTAINER_IP>` | IP контейнера AdGuard Home |
| `<FAKE_IP_RANGE>` | Диапазон fake-IP mihomo из env `FAKE_IP_RANGE` |
| `<GROUP>` | Имя группы mihomo (`AI`, `YouTube`, `Telegram` и т.д.) |

Публичные адреса DNS-сервисов (`8.8.8.8`, `1.1.1.1`, `9.9.9.9`, `94.140.14.14` и т.п.) оставлены
как есть — это параметры публичных сервисов, а не персональные данные.

## Архитектура

```text
LAN-клиенты
   │  DNS (53)
   ▼
RouterOS DNS (<ROUTER_LAN_IP>)
   ├─ статические FWD-записи MihomoProxyRoS ──► контейнер mihomo-proxy-ros
   │                                              (fake-IP, маршрутизация через прокси)
   ├─ статические FWD-записи AdGuardHome ─────► контейнер AdGuard Home
   │                                              (блокировка рекламы, фильтры)
   └─ остальные домены: upstream <ADGUARD_VETH_CONTAINER_IP> (53)
                                                  │
                                                  ▼
                                     AdGuard Home (фильтрация + DoH-цепочка)
                                                  │
                                                  ▼
                                 8.8.8.8 → 8.8.4.4 → 1.1.1.1 → 1.0.0.1 → 94.140.14.14
                                 fallback: 9.9.9.9, 1.1.1.1

Состояние AdGuard проверяет скрипт adguard-failover (каждые 15 секунд):
  AdGuard доступен   → RouterOS DNS: servers=<ADGUARD_VETH_CONTAINER_IP>, use-doh-server=""
  AdGuard недоступен → RouterOS DNS: use-doh-server=https://8.8.8.8/dns-query, servers=9.9.9.9,1.1.1.1
```

## Содержание

- [docs/01-routeros-and-firmware.md](docs/01-routeros-and-firmware.md) — железо, RouterOS, прошивка, USB, контейнеры.
- [docs/02-mihomo-proxy-ros.md](docs/02-mihomo-proxy-ros.md) — контейнер mihomo, env, панель, DNS FWD, скрипты установщика.
- [docs/03-dns-and-doh-history.md](docs/03-dns-and-doh-history.md) — история DNS/DoH, проверенные серверы, старый failover.
- [docs/04-adguard-home.md](docs/04-adguard-home.md) — AdGuard Home, фильтры, блокировка рекламы, интеграция с RouterOS.
- [docs/05-adguard-failover.md](docs/05-adguard-failover.md) — автоматический резерв DNS при остановке AdGuard.
- [docs/06-vpn-site-routing.md](docs/06-vpn-site-routing.md) — добавление сайтов через VPN вручную, через панель и через `/vpn`.
- [docs/07-troubleshooting-gotchas.md](docs/07-troubleshooting-gotchas.md) — симптомы, причины и решения (грабли).
- [docs/08-security-and-sanitization.md](docs/08-security-and-sanitization.md) — что исключено из репозитория и меры безопасности.
- [docs/09-vpn-failover.md](docs/09-vpn-failover.md) — автоматический failover VPN по своей очереди (mihomo fallback).

## Файлы

- `configs/` — примеры настроек и шаблоны команд RouterOS.
- `scripts/` — RouterOS-скрипты и пользовательские правила AdGuard.
- `opencode/` — скилл `vpn` и slash-команда `/vpn` для OpenCode.

## Краткая хронология доработок

1. Восстановлены DNS/DoH настройки установщика mihomo-proxy-ros, проверены DoH-серверы на RouterOS 7.25.3.
2. Сделан скрипт цепочки DoH на RouterOS (позже заменён на AdGuard Home).
3. Обновлена прошивка RouterBOARD до версии RouterOS и выполнена перезагрузка.
4. Установлен контейнер AdGuard Home на отдельном veth, настроены фильтры и блокировка рекламы.
5. DNS роутера переведён на AdGuard Home; добавлены правила для рекламных доменов mail.ru/Яндекса,
   исправлено перекрытие wildcard-записями.
6. Добавлен автоматический failover DNS при недоступности AdGuard Home.
7. Исправлена проблема Safe Browsing в AdGuard Home, ломавшая DNS.
8. Добавлено добавление сайтов через VPN: вручную, через веб-панель mihomo-proxy-ros и через скилл `/vpn`.
9. Настроен автоматический failover VPN: группа `VPN` типа `fallback` с собственной очередью узлов подписки; сервисные группы и `GLOBAL` переключены на неё.
