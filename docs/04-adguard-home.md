# AdGuard Home

## Назначение

Локальный DNS-фильтр для блокировки рекламы и трекеров без влияния на контейнер mihomo.
Работает в отдельном контейнере на своём veth, чтобы не занимать порт 53 на IP роутера
и не конфликтовать с DNS mihomo.

## Контейнер

- Образ: `adguard/adguardhome:latest` (ARM, `os=linux`, `arch=arm` определяется RouterOS автоматически).
- Имя: `adguardhome:latest`, comment: `AdGuardHome`.
- Root-dir: `/usb1-part1/Containers/AdGuardHome`.
- veth `AdGuardHome`:
  - контейнер: `<ADGUARD_VETH_CONTAINER_IP>` (подсеть `<ADGUARD_VETH_SUBNET>`);
  - gateway: `<ADGUARD_VETH_ROUTER_IP>`;
  - на роутере на veth добавлен адрес `<ADGUARD_VETH_ROUTER_IP>`;
  - интерфейс добавлен в interface-list `Containers` и `InAccept`, чтобы трафик AdGuard
    (включая upstream DoH) не попадал под правила mangle mihomo.
- Монтирования (данные на USB, чтобы не заполнять внутреннюю flash):
  - `/usb1-part1/AdGuardHome/conf/` → `/opt/adguardhome/conf/`;
  - `/usb1-part1/AdGuardHome/work/` → `/opt/adguardhome/work/`.
- `start-on-boot=yes`, `logging=yes`.
- Порты внутри контейнера: DNS `53/udp+tcp`, веб-интерфейс `3000/tcp`.
- Первичная настройка выполнена через API первого запуска
  `POST http://<ADGUARD_VETH_CONTAINER_IP>:3000/control/install/configure`
  (web `0.0.0.0:3000`, dns `0.0.0.0:53`, логин `admin`, пароль задавался при настройке;
  пароль в репозиторий не включён).
- Команда добавления контейнера в RouterOS (после создания veth/адресов/монтирований):

```routeros
/container/add remote-image="adguard/adguardhome:latest" interface=AdGuardHome \
  root-dir="/usb1-part1/Containers/AdGuardHome" mountlists=AdGuardHome \
  start-on-boot=yes logging=yes comment="AdGuardHome"
```

**Грабли:** каталог `root-dir` нельзя создавать заранее — RouterOS создаёт его сам
(иначе `root-dir ... already exists`). Каталоги `conf` и `work` создаются отдельно и
подключаются через mountlists.

## Настройки AdGuard Home

| Параметр | Значение |
|---|---|
| `dns.upstream_mode` | `load_balance` |
| `dns.upstream_dns` | `https://8.8.8.8/dns-query`, `https://8.8.4.4/dns-query`, `https://1.1.1.1/dns-query`, `https://1.0.0.1/dns-query`, `https://94.140.14.14/dns-query` |
| `dns.fallback_dns` | `9.9.9.9`, `1.1.1.1` |
| `dns.bootstrap_dns` | `9.9.9.9`, `1.1.1.1` |
| `dns.upstream_timeout` | `5` |
| `dns.blocking_mode` | `null_ip` (заблокированные A → `0.0.0.0`) |
| `dns.ratelimit` | `20` |
| `dns.ratelimit_whitelist` | `<ADGUARD_VETH_ROUTER_IP>` (все запросы от RouterOS приходят с его IP) |
| `dns.cache_enabled` / `cache_size` | `true` / `4194304` |
| `dns.dnssec_enabled` | `true` |
| `dns.disable_ipv6` | `false` |
| `dns.resolve_clients` | `true` |
| `dns.use_private_ptr_resolvers` | `true` |
| `dns.hostsfile_enabled` | `true` |
| `dns.handle_ddr` | `true` |
| `filtering.filtering_enabled` | `true` |
| `filtering.safebrowsing_enabled` | **`false`** (см. грабли ниже) |
| `filtering.parental_enabled` | `false` |
| `filtering.safe_search.enabled` | `false` |
| `dhcp` | выключен |
| `querylog.enabled` | `true` |
| `statistics.enabled` | `true` |
| `web.address` | `0.0.0.0:3000` |

Почему `blocking_mode: null_ip`: hosts-правила (например, AdAway `127.0.0.1 ad.mail.ru`)
давали ответ `127.0.0.1`, а после перевода через именованный forwarder RouterOS такие ответы
не приводили к блокировке ожидаемым образом. С `null_ip` все заблокированные A-запросы
возвращают `0.0.0.0`, и RouterOS корректно отдаёт их клиентам.

`ratelimit_whitelist`: поскольку RouterOS DNS пересылает все запросы в AdGuard со своего
адреса `<ADGUARD_VETH_ROUTER_IP>`, лимит запросов по IP клиента надо исключить для этого адреса,
иначе возможны отбрасывания при активной нагрузке.

## Включённые фильтры

| Фильтр | Правил | URL |
|---|---:|---|
| AdGuard DNS filter | 206 889 | `https://adguardteam.github.io/HostlistsRegistry/assets/filter_1.txt` |
| AdAway Default Blocklist | 6 540 | `https://adguardteam.github.io/HostlistsRegistry/assets/filter_2.txt` |
| AdGuard Russian filter | 12 263 | `https://filters.adtidy.org/extension/ublock/filters/7.txt` |
| RU AdList: Adservers | 7 776 | `https://raw.githubusercontent.com/easylist/ruadlist/master/advblock/adservers.txt` |
| RU AdList: Counters | 1 824 | `https://raw.githubusercontent.com/easylist/ruadlist/master/cntblock.txt` |

Итого ~235 292 активных правила. Интервал обновления — 24 часа.
Список доменов `easylist-downloads.adblockplus.org` из сети не открывался (timeout/reset),
поэтому используются зеркала `raw.githubusercontent.com/easylist/ruadlist`.

**Грабли:** больше списков = больше памяти и CPU. L009 имеет 512 МБ RAM; при 235 тыс. правил
AdGuard Home занимает ~56 МБ, свободной памяти остаётся ~80–110 МБ. Не добавлять тяжёлые списки
без необходимости (например, AdGuard Tracking Protection — ~551 тыс. строк, 19 МБ).

## Пользовательские правила (custom rules)

Файл: [scripts/adguard-custom-rules.txt](../scripts/adguard-custom-rules.txt).

Добавлены для рекламных/трекерных доменов mail.ru и рекламных сетей:
`ad.mail.ru`, `ads.mail.ru`, `alt-ad.mail.ru`, `ad4.mail.ru`, `an.mail.ru`,
`top-fwz1.mail.ru`, `r0.mail.ru`, `r1.mail.ru`, `rs.mail.ru`, `reklama.mail.ru`,
`relap.mail.ru`, `t.mail.ru`, `1l-hit.mail.ru`, `adfox.ru`, `adriver.ru`.

## Интеграция с RouterOS

1. Именованный forwarder:

```routeros
/ip dns forwarders add name="AdGuardHome" dns-servers="<ADGUARD_VETH_CONTAINER_IP>"
```

2. Основной DNS роутера переключён на AdGuard:

```routeros
/ip dns set servers="<ADGUARD_VETH_CONTAINER_IP>" use-doh-server="" verify-doh-cert=yes
/ip dns cache flush
```

3. Статические FWD-записи для рекламных поддоменов mail.ru/Яндекса переведены на
`forward-to=AdGuardHome` и подняты в начало списка `/ip dns static` (важно из-за wildcard-записей
`mail.ru`, `yandex.ru`). Полный список доменов и шаблон команд:
[configs/routeros-static-dns-adblock.rsc](../configs/routeros-static-dns-adblock.rsc).
Стандартные функции блокировки выполняет сам AdGuard (фильтры + custom rules), а FWD-записи
нужны, чтобы RouterOS не отправлял эти домены в Yandex/другой resolver в обход AdGuard.

4. Веб-интерфейс доступен из LAN через NAT на адрес роутера:

```routeros
/ip firewall nat add chain=dstnat action=dst-nat \
  to-addresses="<ADGUARD_VETH_CONTAINER_IP>" to-ports=3000 \
  protocol=tcp in-interface-list=LAN dst-address="<ROUTER_LAN_IP>" dst-port=3000 \
  comment="AdGuardHome web UI"
```

Правило ограничено `in-interface-list=LAN`, чтобы порт 3000 не был доступен из WAN.
Открывается по `http://<ROUTER_LAN_IP>:3000`.

## Проверка фильтрации

```routeros
:put [:resolve "doubleclick.net"]
# 0.0.0.0 или NXDOMAIN
```

```powershell
Resolve-DnsName doubleclick.net -Type A -Server <ROUTER_LAN_IP>
Resolve-DnsName ad.mail.ru -Type A -Server <ROUTER_LAN_IP>
# 0.0.0.0
```

API AdGuard Home (basic auth `admin:<пароль>`):

- `GET /control/status`
- `GET /control/dns_info`
- `GET /control/filtering/status`
- `GET /control/filtering/check_host?name=<домен>`
- `POST /control/filtering/add_url`
- `POST /control/filtering/set_url`
- `POST /control/filtering/refresh`
- `POST /control/filtering/set_rules`
- `POST /control/dns_config`
- `PUT /control/safebrowsing`
- `POST /control/cache_clear`
- `GET /control/querylog`

## Грабли

### Safe Browsing сломал весь DNS

В какой-то момент в AdGuard Home оказался включён **Safe Browsing** (`safebrowsing_enabled: true`).
Он начал массово ходить на `https://family.adguard-dns.com/dns-query` (запросы вида
`<hash>.sb.dns.adguard.com`), но этот адрес из сети был недоступен — в логах контейнера
появились тысячи ошибок `context deadline exceeded`. AdGuard перестал нормально отвечать на
DNS-запросы: сайты не открывались с `DNS_PROBE_FINISHED_BAD_CONFIG`, при этом веб-интерфейс
AdGuard продолжал отвечать `200`.

Решение: отключить Safe Browsing (`PUT /control/safebrowsing {"enabled": false}`), очистить
кэш AdGuard и RouterOS. В документации зафиксировано, что включать Safe Browsing при недоступном
`family.adguard-dns.com` нельзя.

Скрипт `adguard-failover` проверяет только HTTP-доступность веб-интерфейса, поэтому такую
«DNS-деградацию при живом UI» он не поймает. Для диагностики смотреть логи контейнера в RouterOS:
`/log print where topics~"container" and message~"adguardhome"`.

### Перекрытие wildcard-записями

В `/ip dns static` установщик mihomo создаёт wildcard-записи `mail.ru`, `yandex.ru`, `vk.com`
и др. с `match-subdomain=yes` и `forward-to=Yandex`. В RouterOS статические DNS-записи
просматриваются по порядку: первая подходящая запись выигрывает. Поэтому:
- добавленная позже точная запись `ad.mail.ru` может не срабатывать, если выше стоит `mail.ru`;
- решение: перевести нужные записи на `forward-to=AdGuardHome` и поднять их наверх:
  `/ip dns static move <id> destination=0` (в скрипте/шаблоне — цикл по
  `forward-to="AdGuardHome"`).

После правки очистить `/ip dns cache flush`; клиенты могут держать старый ответ в своём кэше.

### Память и CPU

- AdGuard Home ~56 МБ RAM; mihomo-proxy-ros ~140 МБ; всего 512 МБ.
- В логах контейнера не должно быть постоянного потока ошибок upstream — это признак проблем
  с внешним DNS/фильтрами.
- При переполнении памяти/зависании контейнера предусмотрен fallback DNS (см. следующий документ).

### Прочее

- AdGuard Home при первом запуске отдавал `302` на `/install.html`; настройка выполнена через
  `/control/install/configure`.
- `blocking_mode=null_ip` выбран для совместимости с RouterOS forwarder (см. выше).
- Для доступа к веб-интерфейсу с LAN используется dst-nat только для `in-interface-list=LAN`;
  не открывать порт 3000 наружу.
- Данные AdGuard Home (querylog, stats, filters) лежат на USB в `/usb1-part1/AdGuardHome/work`.
