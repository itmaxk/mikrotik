# Автоматический резерв DNS при недоступности AdGuard Home

## Зачем

Если контейнер AdGuard Home остановлен или недоступен, RouterOS DNS с `servers=<ADGUARD_IP>`
не сможет резолвить домены, не уходящие в mihomo. Скрипт `adguard-failover` автоматически
переключает `/ip dns` на прямой DoH `8.8.8.8`, а при восстановлении AdGuard возвращает
фильтрацию.

## Скрипт

Шаблон: [scripts/adguard-failover.rsc](../scripts/adguard-failover.rsc)
(замените `<ADGUARD_VETH_CONTAINER_IP>` перед установкой).

Логика:

- каждые **15 секунд** (scheduler `adguard-failover`, `start-time=startup`, `interval=15s`)
  проверяется `GET http://<ADGUARD_VETH_CONTAINER_IP>:3000/login.html` с таймаутом 3 сек;
- если HTTP 200:
  - если текущий `use-doh-server` не пуст → переключить обратно:
    `/ip dns set use-doh-server="" servers=<ADGUARD_VETH_CONTAINER_IP>`;
  - очистить DNS-кэш;
  - лог: `DNS failover: AdGuard Home recovered, switched back to <ADGUARD_IP>`;
- если проверка не прошла:
  - если текущий `use-doh-server` не `https://8.8.8.8/dns-query` → переключить на резерв:
    `/ip dns set use-doh-server="https://8.8.8.8/dns-query" servers=9.9.9.9,1.1.1.1 verify-doh-cert=yes`;
  - очистить DNS-кэш;
  - лог: `DNS failover: AdGuard Home unavailable, switched to DoH https://8.8.8.8/dns-query`.

Политика скрипта: `read,write,policy,test`; comment/имя: `adguard-failover`.

## Установка

```routeros
/system script add name="adguard-failover" policy=read,write,policy,test \
  comment="AdGuard DNS failover" source="<содержимое scripts/adguard-failover.rsc>"
/system scheduler add name="adguard-failover" start-time=startup interval=15s \
  on-event="/system/script/run adguard-failover" \
  policy=read,write,policy,test comment="AdGuard DNS failover"
```

## Проверка

```routeros
/system script print detail where name="adguard-failover"
/system scheduler print detail where name="adguard-failover"
/log print where message~"DNS failover"
```

Сымитировать отказ:

```routeros
/container/stop [find where comment="AdGuardHome"]
# подождать 15-20 секунд
/ip dns print
# use-doh-server: https://8.8.8.8/dns-query, servers: 9.9.9.9, 1.1.1.1

/container/start [find where comment="AdGuardHome"]
# подождать 15-20 секунд
/ip dns print
# servers=<ADGUARD_VETH_CONTAINER_IP>, use-doh-server пустой
```

## Что проверено

- При остановке AdGuard в течение ~15–20 секунд RouterOS переходил на
  `use-doh-server=https://8.8.8.8/dns-query`, `servers=9.9.9.9,1.1.1.1`.
- Во время остановки AdGuard:
  - обычные домены (`example.com`, `github.com`, `ghcr.io`) резолвились;
  - проксируемые домены по-прежнему получали fake-IP через mihomo;
  - панель/API mihomo (`http://<MIHOMO_VETH_CONTAINER_IP>:9090/version`) отвечали.
- После запуска AdGuard DNS возвращался на `servers=<ADGUARD_VETH_CONTAINER_IP>`,
  блокировка рекламы восстанавливалась.

## Ограничения и грабли

- Проверка идёт только по HTTP `login.html`, а не по реальному DNS-запросу. Если AdGuard
  работает, но его DNS-подсистема деградировала (как было с Safe Browsing), скрипт не переключится.
  Для повышения надёжности можно добавить в проверку тестовый DNS-запрос через API/локальный
  резолвер, но текущая реализация намеренно простая.
- В резервном режиме реклама временно не фильтруется (работает прямой DoH).
- Записи `/ip dns static` с `forward-to=AdGuardHome` (рекламные домены) при остановленном
  AdGuard могут не отвечать/таймаутиться — это только рекламные поддомены, основные сайты
  работают через mihomo/Yandex/резервный DoH.
- Планировщик включён с `start-time=startup`; после перезагрузки роутера он запускается сразу.
- После перезапуска контейнера AdGuard Home нужно дать ему несколько секунд на старт DNS;
  скрипт сам вернёт режим при первом успешном ответе.
