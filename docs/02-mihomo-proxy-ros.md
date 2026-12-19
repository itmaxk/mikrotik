# mihomo-proxy-ros

Используется установщик и образ проекта **Medium1992/mihomo-proxy-ros**:

- https://github.com/Medium1992/mihomo-proxy-ros
- связанные репозитории списков: `Medium1992/MikroTik_DNS_FWD`, `Medium1992/MikroTik_IPlist`
- версия на момент настройки: `mihomo=v1.19.35`, `hev_socks5_tunnel=2.21.0`, `byedpi=v0.17.3`,
  `zapret=v72.13`, `zapret2=v1.0.9` (файл `VERSIONS` репозитория).
- также проверялись релизы GitHub: актуальный на 12.12.2026 — `v1.19.35`.

## Контейнер

- Имя: `mihomo-proxy-ros`, comment: `MihomoProxyRoS`.
- Образ: `ghcr.io/medium1992/mihomo-proxy-ros:latest`, `os=linux`, `arch=arm`, privileged.
- Root-dir: `/usb1-part1/Containers/MihomoProxyRoS`.
- Интерфейс: veth `MihomoProxyRoS`.
  - адрес контейнера: `<MIHOMO_VETH_CONTAINER_IP>` (из подсети `<MIHOMO_VETH_SUBNET>`);
  - gateway: `<MIHOMO_VETH_ROUTER_IP>`;
  - на интерфейсе роутера добавлен адрес `<MIHOMO_VETH_ROUTER_IP>`.
- Монтирование: `/mihomo` → `/root/.config/mihomo` (rw). Внутри — каталоги `awg`, `proxies`,
  `proxies_mount`, `rule_set_list`, `rules`, `ui`, `openvpn`, `trusttunnel`, `cache.db`, `.ui_url`.
- `start-on-boot=yes`, `logging=no`, `restart-policy=no`.
- Контейнер добавлен в interface-list `Containers` и `InAccept`.

## Как работает маршрутизация

1. RouterOS DNS имеет именованный forwarder `MihomoProxyRoS` на `<MIHOMO_VETH_CONTAINER_IP>`
   и тысячи статических FWD-записей с `forward-to=MihomoProxyRoS` (проксируемые домены).
2. Для таких доменов DNS-ответы приходят от mihomo (fake-IP из `<FAKE_IP_RANGE>`).
3. В основной таблице маршрутизации есть маршрут fake-IP диапазона через `<MIHOMO_VETH_CONTAINER_IP>`.
4. Правила mangle установщика помечают LAN-соединения и направляют их в таблицу `MihomoProxyRoS`.
5. Контейнер сам решает, какой proxy-group/провайдер использовать (или `DIRECT`).

Статические DNS FWD-записи создаются скриптами установщика `FWD_update` и `FWD_update_RU`
из ресурсов GitHub (`MikroTik_DNS_FWD`). Они добавляют запись только если её ещё нет
(`:if ([:len [find name="..."] ] = 0)`), поэтому уже существующие записи можно точечно
редактировать (например, сменить `forward-to`), и обновление не перезапишет изменение.
Удалять записи не рекомендуется — при следующем обновлении они могут быть созданы заново.

## Санитизированный список ENV контейнера

Значения хранятся в `/container/envs` в списке `MihomoProxyRoS`. Секреты и персональные данные
не включены.

| Ключ | Значение / описание |
|---|---|
| `GROUP` | `YouTube,Telegram,Discord,META,SuperCell,AI,Twitch,Apple,VPN` |
| `VPN_TYPE` | `fallback` — автоматический выбор первого живого узла очереди |
| `VPN_USE` | `SUB_LINK1,SUB_LINK2` — провайдеры подписок в единой очереди |
| `VPN_FILTER` | regex-очередь узлов через обратный апостроф (`` ` ``); имена узлов не публикуются, см. [09-vpn-failover.md](09-vpn-failover.md) |
| `AI_PROXIES`, `TELEGRAM_PROXIES`, `DISCORD_PROXIES`, `META_PROXIES`, `SUPERCELL_PROXIES`, `TWITCH_PROXIES`, `APPLE_PROXIES`, `GLOBAL_PROXIES` | `VPN` — группа `VPN` первым вариантом в селекторе |
| `*_DEFAULT_SELECTED` | `VPN` — выбор по умолчанию, если в `cache.db` ещё нет сохранённого выбора |
| `YOUTUBE_PROXIES` | `VPN` — добавить группу `VPN` вариантом в селектор `YouTube` |
| `YOUTUBE_USE` | `BYEDPI` — провайдер `BYEDPI` в группе `YouTube` |
| `YOUTUBE_DEFAULT_SELECTED` | `BYEDPI` — `YouTube` по умолчанию использует `BYEDPI` |
| `AI_AS` | `AS399358,AS60808` |
| `AI_GEOSITE` | `category-ai-!cn,openai,google-gemini,anthropic` |
| `AI_IPCIDR` | `216.73.216.0/22` |
| `AI_SUFFIX` | заполняется через `/vpn` (конкретные домены не публикуются) |
| `APPLE_GEOIP` | URL `geoip/apple.mrs` из MetaCubeX/meta-rules-dat |
| `APPLE_GEOSITE` | `apple` |
| `DISCORD_GEOIP` | `discord` |
| `DISCORD_GEOSITE` | `discord` |
| `META_AS` | `AS32934,AS54115,AS63293` |
| `META_GEOIP` | `facebook` |
| `META_GEOSITE` | `meta` |
| `META_IPCIDR` | список CIDR (из установленных списков; не персональные данные) |
| `SUPERCELL_GEOSITE` | `supercell` |
| `TELEGRAM_AS` | `AS62041,AS59930,AS62014,AS211157,AS44907` |
| `TELEGRAM_GEOIP` | `telegram` |
| `TELEGRAM_GEOSITE` | `telegram` |
| `TELEGRAM_IPCIDR` | список CIDR |
| `TWITCH_GEOSITE` | `twitch` |
| `YOUTUBE_GEOSITE` | `youtube` |
| `BYEDPI_CMD` | параметры обхода DPI (строка из установщика) |
| `FAKE_IP_FILTER1` | `DOMAIN,www.youtube.com,real-ip` |
| `FAKE_IP_FILTER2` | `RULE-SET,META_ruleset,real-ip` |
| `FAKE_IP_RANGE` | `<FAKE_IP_RANGE>` (диапазон fake-IP) |
| `FAKE_IP_TTL` | `10` |
| `LOG_LEVEL` | `error` |
| `NAMESERVER_POLICY` | правила DNS-политики для tmdb/meta (Quad9 DoH) |
| `RULES1` | `AND,((NETWORK,udp),(DST-PORT,443)),REJECT` (блокировка QUIC) |
| `RULE_SET2_BASE64` | сгенерированный установщиком rule-set `META_ruleset` (большое значение, не дублируется) |
| `SNIFFER_SKIP_DST_ADDRESS` | список исключений сниффера (`rule-set:...`, CIDR) |
| `LINK0`/`LINK1` | пусто / не используется |
| `SUB_LINK1` | **`<REDACTED>`** — персональная ссылка на подписку, в репозиторий не включена |
| `SUB_LINK2` | **`<REDACTED>`** — вторая подписка, в репозиторий не включена |
| `SUB_LINK2_HEADERS` | заголовки запроса второй подписки, значения не публикуются |
| `SUB_LINK2_EXCLUDE_FILTER` | regex для исключения служебных псевдо-узлов второй подписки |
| `SUB_LINK2_OVERRIDE_EXPR` | очистка имён узлов второй подписки от метаданных |
| `HOSTNAME` | фактическое имя хоста в документацию не включено |

Первый запуск установщика также настраивает `/mihomo/proxies` с провайдерами подписки;
содержимое подписки и узлы — персональные данные, не публикуются.

## Failover VPN по своей очереди

Группа `VPN` типа `fallback` использует провайдеры `SUB_LINK1` и `SUB_LINK2`
в единой очереди и заданный в `VPN_FILTER` порядок узлов. `fallback` выбирает
первый живой узел из этого порядка; обычные узлы добавляются catch-all
шаблоном, а узлы «Обход» оставлены в конце. Группы `AI`, `Telegram`,
`Discord`, `META`, `SuperCell`, `Twitch`, `Apple` и `GLOBAL` содержат `VPN`
первым вариантом и переключены на него.

`YouTube` остаётся `Selector` с вариантами `VPN` и `BYEDPI`; по умолчанию
выбран `BYEDPI`. Если `BYEDPI` работает медленно, `YouTube` можно вручную
переключить на `VPN` в WebUI или через API.

Подробная инструкция, формат `VPN_FILTER`, проверка и откат:
[docs/09-vpn-failover.md](09-vpn-failover.md).

## Встроенная веб-панель (порт 80)

- URL: `http://<MIHOMO_VETH_CONTAINER_IP>/`
- Доступ по HTTP Basic Auth. По умолчанию `admin` / `admin` — **сменить пароль**:
  *Инструменты → Пароль вебки* формирует md5-хеш и команды для env `BASIC_AUTH_HASH`.
  Если `BASIC_AUTH_HASH` удалить и перезапустить контейнер, вернётся пароль по умолчанию.
- Панель обслуживается busybox httpd внутри контейнера, раздаёт статику и CGI из `/www`.
- Панель **не меняет работающий контейнер напрямую**: правки ENV — черновик в
  `/dev/shm/mihomo-ui/draft.json` (tmpfs). Файлы (rule-set, AWG, proxies_mount и т.д.)
  сохраняются на диск сразу, но ядро читает их только при старте.
- Кнопка **«Команды MikroTik»** показывает сводку изменений (секреты скрыты) и генерирует
  команды `/container/envs/add|set|remove`, `/ip dns static`, `/ip firewall address-list`,
  а также `/container/stop` + задержку + `/container/start`.
- ENV читаются контейнером один раз при запуске: без перезапуска изменения не применятся.
- Карточка **«Добавить сайт»** на Обзоре:
  - принимает URL/домен, IPv4 или подсеть;
  - для домена добавляет значение в `<GROUP>_SUFFIX` (DOMAIN-SUFFIX) или `<GROUP>_DOMAIN`;
  - для IP/CIDR добавляет в `<GROUP>_IPCIDR` и формирует записи address-list;
  - для `DIRECT`/`REJECT` формирует правило `RULESxx`;
  - генерирует DNS FWD-запись `/ip dns static ... type=FWD forward-to=MihomoProxyRoS address-list=MihomoProxyRoS ...`;
  - при удалении домена из поля генерирует команду удаления соответствующей FWD-записи.
- Ограничение панели: она не поднимает новую DNS-запись выше wildcard-правил. Если добавляемый
  домен является поддоменом уже существующей wildcard-записи (например, `mail.ru`, `yandex.ru`,
  `vk.com`), запись может быть перекрыта — нужно вручную выполнить
  `/ip dns static move [find where name="..." type=FWD] destination=0`.

## Mihomo API/UI (порт 9090)

- API: `http://<MIHOMO_VETH_CONTAINER_IP>:9090`
- UI: `http://<MIHOMO_VETH_CONTAINER_IP>:9090/ui/`
- Полезные методы:
  - `/version` — версия ядра;
  - `/configs` — текущий конфиг;
  - `/proxies` — группы и выбранные узлы;
  - `/rules` — список правил (rule-set отображаются как `RuleSet <name> -> <group>`);
  - `/providers/rules` — провайдеры правил; для кастомных правил группы здесь видно
    `payload` (например, `AI_custom_rules` содержит `DOMAIN-SUFFIX,...` и `IP-CIDR,...`);
  - `/connections` — активные соединения (может быть большим; содержит не-ASCII имена узлов).

## Кастомные правила через env

Для группы `<GROUP>` установщик поддерживает env:

- `<GROUP>_DOMAIN` — точные `DOMAIN`;
- `<GROUP>_SUFFIX` — `DOMAIN-SUFFIX` (домен и все поддомены);
- `<GROUP>_KEYWORD` — `DOMAIN-KEYWORD`;
- `<GROUP>_IPCIDR` — `IP-CIDR`;
- `<GROUP>_SRCIPCIDR` — `SRC-IP-CIDR`;
- `<GROUP>_PRIORITY` — приоритет в списке правил;
- `<GROUP>_DSCP` — DSCP-метка.

Внутри контейнера эти значения собираются в inline rule-provider `<GROUP>_custom_rules`
(`entrypoint.sh`), а в `/rules` отображается одна строка `RuleSet <GROUP>_custom_rules -> <GROUP>`.
Проверять добавление домена нужно в `/providers/rules` (payload) или по фактическому DNS-ответу.

## Проверка состояния

```routeros
/container print brief
/container print detail where comment="MihomoProxyRoS"
/ip dns print
/ip dns static print count-only where forward-to="MihomoProxyRoS"
```

На клиенте:

```powershell
curl.exe http://<MIHOMO_VETH_CONTAINER_IP>:9090/version
Resolve-DnsName <проверяемый-домен> -Type A -Server <ROUTER_LAN_IP>
# для проксируемого домена должен быть адрес из <FAKE_IP_RANGE>
```

**Грабли:** при изменении `/ip dns servers` RouterOS автоматически показывает у контейнеров
`default-dns` равным текущему DNS роутера. Если контейнер перезапустить в этот момент, он
получит этот DNS по умолчанию. После настройки AdGuard Home контейнер mihomo при перезапуске
видит `default-dns=<ADGUARD_VETH_CONTAINER_IP>`; при недоступности AdGuard это может влиять на
сервисы контейнера, которым нужен системный DNS (сам mihomo использует свои nameserver-настройки).
