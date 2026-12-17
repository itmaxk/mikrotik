# Грабли и troubleshooting

## Таблица симптомов

| Симптом | Причина | Решение |
|---|---|---|
| Сайты не открываются, Chrome пишет `DNS_PROBE_FINISHED_BAD_CONFIG` | В AdGuard Home был включён Safe Browsing; запросы к `https://family.adguard-dns.com/dns-query` падали по таймауту, AdGuard перестал отвечать на DNS | Отключить Safe Browsing (`PUT /control/safebrowsing {"enabled": false}`), очистить кэш AdGuard и RouterOS; проверить `/log print where topics~"container" and message~"adguardhome"` |
| `lenta.ru` и другие сайты не открываются, хотя AdGuard UI доступен | DNS-деградация AdGuard при живом HTTP-интерфейсе; failover-скрипт проверяет только HTTP | Устранить причину в AdGuard (см. Safe Browsing), очистить кэши; при необходимости усилить health-check |
| Рекламный домен `ad.mail.ru` резолвится в реальный IP, хотя `check_host` в AdGuard говорит Filtered | В `/ip dns static` wildcard `mail.ru` с `match-subdomain=yes` и `forward-to=Yandex` стоит выше точной записи и перехватывает запрос | Перевести запись на `forward-to=AdGuardHome`, поднять в начало: `/ip dns static move [find where name="ad.mail.ru" type=FWD] destination=0`; очистить кэш |
| Запись добавлена в `/ip dns static`, но не работает | Порядок статических записей RouterOS: первая подходящая выигрывает; wildcard `mail.ru`, `yandex.ru`, `vk.com` перекрывает поддомены | `move ... destination=0` для нужной записи (в шаблоне AdGuardHome-записей это делается циклом) |
| Сайт добавлен в `/vpn`, но Chrome не идёт через прокси | Chrome держит свой DNS-кэш/Secure DNS/пул сокетов; Windows кэширует DNS | `ipconfig /flushdns`; в Chrome: `chrome://net-internals/#dns` → Clear host cache, `#sockets` → Flush socket pools; отключить Secure DNS; перезапустить вкладки/браузер |
| Новый сайт резолвится в реальный IP после добавления | Не создана DNS FWD-запись на `MihomoProxyRoS` или контейнер не перезапущен после изменения env | Проверить `/ip dns static print detail where name="..."`; перезапустить `mihomo-proxy-ros`; очистить кэш |
| Правило есть в env, но `/rules` mihomo показывает только `RuleSet <GROUP>_custom_rules -> <GROUP>` | Mihomo упаковывает `XXX_DOMAIN`/`XXX_SUFFIX` в inline rule-provider; отдельной строки `DOMAIN-SUFFIX` в `/rules` нет | Смотреть `/providers/rules` → `providers.<GROUP>_custom_rules.payload`; там должен быть `DOMAIN-SUFFIX,...` |
| `/container/add ... arch=arm` → `bad parameter arch` | RouterOS 7.25.3 сам определяет архитектуру из манифеста образа | Убрать `arch`/`os` из команды `/container/add` |
| `/container/add ... root-dir=...` → `root-dir ... already exists` | Каталог root-dir был создан заранее | Не создавать root-dir вручную; отдельно создавать только каталоги для mount (`conf`/`work`) |
| `/tool fetch ... check-certificate=yes` → `SSL: ssl: no trusted CA certificate found (6)` | У RouterOS `/tool fetch` нет встроенного CA-хранилища | Для health-проверок использовать `check-certificate=no`; для реального DoH оставить `verify-doh-cert=yes` |
| DoH `https://9.9.9.9/dns-query` не работает, HTTP 505 | Quad9 требует HTTP/2, RouterOS 7.25.3 не поддерживает | Использовать Google/Cloudflare/AdGuard DoH |
| `servers` не работает при включённом `use-doh-server` | RouterOS игнорирует список `servers`, пока задан DoH | Помнить при проектировании failover; в резервном режиме использовать DoH или очищать `use-doh-server` |
| После остановки AdGuard не работает DNS | Нет резерва; static FWD на AdGuardHome для рекламных доменов не отвечает | Установлен `adguard-failover` с интервалом 15s; в резервном режиме реклама не фильтруется, рекламные домены могут таймаутить |
| AdGuard Home не запускается/не отвечает после переустановки | Не смонтированы `conf`/`work` или не созданы каталоги на USB; занят порт/неверный veth | Проверить `/container print detail`, `/log print where topics~"container"`; каталоги `/usb1-part1/AdGuardHome/{conf,work}`; veth и IP |
| `blocking_mode=default` даёт `127.0.0.1` для hosts-правил, RouterOS forwarder не блокирует | Особенность hosts-правил (AdAway `127.0.0.1 ...`) | В AdGuard Home выставить `blocking_mode=null_ip` (A → `0.0.0.0`) |
| AdGuard фильтрует не все запросы из LAN | Все запросы от RouterOS приходят с одного IP, срабатывает ratelimit | Добавить `<ADGUARD_VETH_ROUTER_IP>` в `ratelimit_whitelist` |
| Фильтры-списки не скачиваются | `easylist-downloads.adblockplus.org` недоступен из сети (timeout/reset) | Использовать raw.githubusercontent.com/easylist/ruadlist (`advblock/adservers.txt`, `cntblock.txt`) и официальные URL AdGuard |
| После перезагрузки роутера/контейнера правила не применились | ENV читаются контейнером только при старте | Выполнять `/container/stop` → `:delay 5s` → `/container/start` |
| Обновление RouterBOARD firmware не применилось | `routerboard upgrade` требует перезагрузки | `/system routerboard upgrade` → `/system reboot` → проверить `/system routerboard print` |
| Высокий CPU load ~90–100%, мало свободной RAM | mihomo-proxy-ros потребляет много CPU; AdGuard Home ~56 МБ; 512 МБ RAM | Не добавлять тяжёлые фильтры/лишние списки; следить за `/system resource print`, `/container print detail`; при нехватке ресурсов уменьшить списки |
| Контейнер mihomo после рестарта получил `default-dns=<ADGUARD_IP>` | RouterOS подставляет текущий `/ip dns servers` как default-dns контейнеров | Учитывать при диагностике; основной DNS mihomo использует свои nameserver-настройки; при недоступности AdGuard работает failover RouterOS |
| Панель mihomo на порту 80 просит логин | Включён HTTP Basic Auth; по умолчанию `admin`/`admin` | Войти `admin`/`admin` и сменить пароль в *Инструменты → Пароль вебки* (env `BASIC_AUTH_HASH`) |
| Не удаётся применить локальные переменные в нескольких строках CLI RouterOS | В интерактивном CLI RouterOS каждая строка может выполняться отдельно; `:local` не сохраняется между строками | Оборачивать в один блок `{ ...; ... }` или запускать как `/system script`; Python-хелперы используют однострочные блоки |
| `find where list="..." key="..."` возвращает пусто | Синтаксис RouterOS для двух условий в `find` | Использовать `find list="MihomoProxyRoS" key="AI_SUFFIX"` (как в UI) или отдельные проверки |
| DNS после смены env применяется не сразу у клиента | Клиент/браузер кэширует старый ответ | Очистить кэш RouterOS, Windows (`ipconfig /flushdns`), Chrome (net-internals + sockets); подождать TTL |

## Диагностические команды RouterOS

```routeros
# версии и ресурсы
/system resource print
/system package print
/system routerboard print

# контейнеры
/container print brief
/container print detail where comment="AdGuardHome"
/container print detail where comment="MihomoProxyRoS"
/log print where topics~"container" and message~"adguardhome"
/log print where topics~"container" and message~"mihomo-proxy-ros"

# DNS
/ip dns print
/ip dns forwarders print detail
/ip dns static print detail where name="<домен>"
/ip dns static print count-only where forward-to="AdGuardHome"
/ip dns static print count-only where forward-to="MihomoProxyRoS"
:put [:resolve "<домен>"]

# failover
/log print where message~"DNS failover"
/system scheduler print brief where name="adguard-failover"

# сеть
/interface veth print detail
/ip address print
/ip firewall nat print detail
/ip firewall mangle print detail
/ip route print detail
```

## Диагностика на клиенте

```powershell
Resolve-DnsName <домен> -Type A -Server <ROUTER_LAN_IP>
curl.exe -sS http://<MIHOMO_VETH_CONTAINER_IP>:9090/version
curl.exe -sS -u <логин>:<пароль> http://<ROUTER_LAN_IP>:3000/control/status
```

В Chrome:
- `chrome://net-internals/#dns` — посмотреть/очистить host cache;
- `chrome://net-internals/#sockets` — сбросить пул сокетов;
- `chrome://settings/security` — проверить Secure DNS.
