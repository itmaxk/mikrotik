---
name: VPN Site Router
description: Добавить сайт/домен в маршрутизацию через VPN (mihomo-proxy-ros на MikroTik): env-переменная группы, DNS FWD запись, перезапуск контейнера и проверка. Использовать по запросу добавить сайт через VPN/прокси или по команде /vpn.
---

# Добавление сайта через VPN (mihomo-proxy-ros)

Задача: сайт должен резолвиться через DNS mihomo (fake-IP из `<FAKE_IP_RANGE>`) и его трафик шёл
через прокси-группу mihomo, не затрагивая AdGuard Home, failover и остальные настройки.

> Это публичная санитизированная копия скилла. В рабочей копии на роутере/ПК значения
> `MIHOMO_API_URL`, путь к Python и внутренние адреса уже заданы локально.
> В этой копии перед использованием задайте переменную окружения `MIHOMO_API_URL`
> (например, `http://<MIHOMO_VETH_CONTAINER_IP>:9090`) и используйте Python из конфигурации
> MikroTik MCP (в нём установлен paramiko).

## Быстрый способ (рекомендуется)

Запусти скрипт из этой папки скилла:

```powershell
$env:MIHOMO_API_URL = "http://<MIHOMO_VETH_CONTAINER_IP>:9090"
& "<PYTHON_С_PARAMIKO>" "<папка_скилла>\scripts\vpn_add.py" "<сайт>" --group "<группа>"
```

- `<сайт>` — URL или домен, например `https://www.example.com/` или `example.com`.
- `--group` — группа mihomo; по умолчанию `AI`. Доступные группы бери из env `GROUP` контейнера
  (в документированной конфигурации: `YouTube`, `Telegram`, `Discord`, `META`, `SuperCell`, `AI`,
  `Twitch`, `Apple`).
- `--exact` — если нужен только точный домен (`DOMAIN`), без поддоменов.
- `--dry-run` — показать план без изменений.
- `--no-restart` — не перезапускать контейнер (обычно не нужно).

Скрипт сам:
1. нормализует URL в домен (убирает `https://`, путь и `www.` для suffix-режима);
2. добавляет домен в env-переменную `<ГРУППА>_SUFFIX` (или `<ГРУППА>_DOMAIN` при `--exact`)
   через `/container/envs/add|set`, сохраняя существующие значения через запятую;
3. создаёт/обновляет `/ip dns static` запись
   `type=FWD forward-to=MihomoProxyRoS address-list=MihomoProxyRoS match-subdomain=yes comment="<ГРУППА>"`
   и поднимает её в начало списка, чтобы её не перекрыло wildcard-правило;
4. очищает DNS-кэш RouterOS;
5. перезапускает контейнер `mihomo-proxy-ros` (`stop` → 5 сек → `start`) и ждёт готовности API;
6. проверяет, что в `MIHOMO_API_URL/providers/rules` в провайдере `<ГРУППА>_custom_rules`
   появилось правило `DOMAIN-SUFFIX,<домен>` (или `DOMAIN,<домен>`), и что `:resolve` через
   роутер возвращает адрес из fake-IP диапазона.

После запуска сообщи пользователю результат: домен, группа, что изменено, результаты проверки.
Если скрипт вернул ошибку — разберись и исправь (см. ручной способ ниже).

## Ручной способ (если скрипт недоступен или нужна нестандартная правка)

Подключение к RouterOS: хост/логин/пароль лежат в `~/.config/opencode/opencode.json`
(`mcp.servers.mikrotik.environment`). Можно использовать `tools.mikrotik` или SSH-хелпер.

1. Проверь группы и текущее значение env:

```routeros
/container/envs print detail where key="AI_SUFFIX"
:put [/container/envs get [find list="MihomoProxyRoS" key="GROUP"] value]
```

2. Добавь/обнови env (для другой группы замени `AI` на её имя в верхнем регистре):

```routeros
# если переменной ещё нет:
/container/envs/add list="MihomoProxyRoS" key="AI_SUFFIX" value="example.com"

# если уже есть — допиши через запятую:
/container/envs/set [find list="MihomoProxyRoS" key="AI_SUFFIX"] value="existing.example,example.com"
```

Для точного домена используй `AI_DOMAIN` вместо `AI_SUFFIX`.

3. Добавь DNS FWD запись:

```routeros
/ip dns static add name="example.com" type=FWD forward-to="MihomoProxyRoS" \
  address-list="MihomoProxyRoS" match-subdomain=yes comment="AI"
```

Если запись с таким именем уже есть — обнови её `forward-to="MihomoProxyRoS"` и `disabled=no`.
Обязательно подними запись выше wildcard-правил (например `mail.ru`, `yandex.ru`, `vk.com`),
иначе она может не сработать:

```routeros
{ :local ids [/ip dns static find where name="example.com" type=FWD]; \
  :foreach i in=$ids do={ /ip dns static move $i destination=0 } }
```

4. Очисти кэш и перезапусти контейнер:

```routeros
/ip dns cache flush
/container/stop [find where comment="MihomoProxyRoS"]
:delay 5s
/container/start [find where comment="MihomoProxyRoS"]
```

5. Проверь:

```routeros
:put [:resolve "www.example.com"]
```

Должен вернуться адрес из `<FAKE_IP_RANGE>`. Также можно открыть
`http://<MIHOMO_VETH_CONTAINER_IP>:9090/providers/rules` и убедиться, что в
`<ГРУППА>_custom_rules` есть `DOMAIN-SUFFIX,example.com`.

На клиенте при необходимости сбрось локальный кэш Windows (`ipconfig /flushdns`) и Chrome
(`chrome://net-internals/#dns` → Clear host cache, `#sockets` → Flush socket pools,
проверить `chrome://settings/security` → Secure DNS).

## Важно

- Не трогай AdGuard Home, скрипт `adguard-failover` и существующие правила mihomo — только
  добавляй новую переменную и DNS FWD запись.
- Перезапуск `mihomo-proxy-ros` кратковременно прерывает прокси-трафик.
- Если сайт не открывается после добавления, проверь: правило попало в `<ГРУППА>_custom_rules`
  в `/providers/rules`, DNS возвращает fake-IP, контейнер `RUNNING`, в логах контейнера нет
  ошибок конфигурации.
