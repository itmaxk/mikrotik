# Добавление сайтов в маршрутизацию через VPN (mihomo-proxy-ros)

Чтобы произвольный сайт шёл через прокси mihomo, нужны **две вещи**:

1. правило в конфиге mihomo: `<GROUP>_SUFFIX=<домен>` (env контейнера) — создаёт
   rule-provider `<GROUP>_custom_rules` с `DOMAIN-SUFFIX,<домен>`;
2. DNS FWD-запись на роутере: `<домен>` → `forward-to=MihomoProxyRoS`, чтобы DNS-запрос
   попадал в mihomo и возвращал fake-IP из `<FAKE_IP_RANGE>`.

Без второго пункта браузер получит реальный IP через AdGuard/другой resolver и трафик
пойдёт мимо mihomo. Без первого пункта DNS вернёт fake-IP, но mihomo не будет знать,
что домен нужно отправить в прокси-группу (сработает `MATCH,DIRECT`).

## Ручной способ

Пример для домена `example.com` и группы `AI` (для другой группы замените префикс
`AI_` на `YOUTUBE_`, `TELEGRAM_`, `META`, `DISCORD`, `TWITCH`, `APPLE`, `SUPERCELL`):

1. Добавить env (если `AI_SUFFIX` уже есть — дописать через запятую):

```routeros
# если переменной ещё нет
/container/envs/add list="MihomoProxyRoS" key="AI_SUFFIX" value="example.com"

# если уже есть
/container/envs/set [find list="MihomoProxyRoS" key="AI_SUFFIX"] value="существующий-домен,example.com"
```

Для точного совпадения только с одним именем используйте `AI_DOMAIN` (DOMAIN) вместо
`AI_SUFFIX` (DOMAIN-SUFFIX).

2. Добавить DNS FWD-запись:

```routeros
/ip dns static add name="example.com" type=FWD forward-to="MihomoProxyRoS" \
  address-list="MihomoProxyRoS" match-subdomain=yes comment="AI"
```

Если запись с таким именем уже есть — обновить её `forward-to="MihomoProxyRoS"` и `disabled=no`.
Обязательно поднять запись выше wildcard-правил (например `mail.ru`, `yandex.ru`, `vk.com`):

```routeros
{ :local ids [/ip dns static find where name="example.com" type=FWD]; \
  :foreach i in=$ids do={ /ip dns static move $i destination=0 } }
```

3. Очистить кэш и перезапустить контейнер (env читается только при старте):

```routeros
/ip dns cache flush
/container/stop [find where comment="MihomoProxyRoS"]
:delay 5s
/container/start [find where comment="MihomoProxyRoS"]
```

4. Проверить:

```routeros
:put [:resolve "www.example.com"]
# должен вернуться адрес из <FAKE_IP_RANGE>, а не реальный IP
```

Проверка правила в mihomo API:

```powershell
curl.exe http://<MIHOMO_VETH_CONTAINER_IP>:9090/providers/rules
# в providers.<GROUP>_custom_rules.payload должно быть "DOMAIN-SUFFIX,example.com"
```

Проверка через VPN: `https://example.com` должен открываться; в `http://<MIHOMO_VETH_CONTAINER_IP>:9090/connections`
(или UI) соединение идёт через группу `AI`/выбранный узел.

## Встроенная веб-панель mihomo-proxy-ros (порт 80)

- URL: `http://<MIHOMO_VETH_CONTAINER_IP>/`, basic auth по умолчанию `admin` / `admin` —
  сменить пароль в *Инструменты → Пароль вебки* (env `BASIC_AUTH_HASH`).
- На **Обзоре** карточка **«Добавить сайт»**: вставить URL/домен или IP/подсеть, выбрать группу
  либо `DIRECT`/`REJECT`. Панель формирует черновик ENV и команды RouterOS.
- Панель **не применяет изменения сама**: нужно нажать **«Команды MikroTik»**, скопировать
  сгенерированные команды (там будут `/container/envs/add|set`, `/ip dns static`, затем
  `/container/stop` + `:delay 5s` + `/container/start`) и вставить в терминал RouterOS.
- ENV читаются только при старте контейнера; правки — черновик в `/dev/shm/mihomo-ui/draft.json`.
- Ограничение: панель не поднимает новую DNS-запись выше wildcard-правил; для поддоменов
  `mail.ru`/`yandex.ru`/`vk.com` и т.п. нужно вручную `move ... destination=0`.

## Скилл `/vpn` для OpenCode

Локально в `~/.config/opencode`:
- `skills/vpn/SKILL.md`
- `skills/vpn/scripts/vpn_add.py`
- `commands/vpn.md`

Использование в TUI:

```text
/vpn https://www.example.com/
/vpn https://www.example.com/ YouTube
```

Скилл `vpn` делает всё автоматически:
1. нормализует URL/домен (убирает `www.` для suffix-режима);
2. дописывает домен в `<GROUP>_SUFFIX` (или `_DOMAIN` при `--exact`);
3. добавляет/обновляет `/ip dns static` FWD-запись и поднимает её наверх (`move destination=0`);
4. очищает DNS-кэш;
5. перезапускает `mihomo-proxy-ros` (stop → 5 сек → start) и ждёт готовности API;
6. проверяет наличие правила в `<GROUP>_custom_rules` и fake-IP в ответе RouterOS DNS.

Санитизированные копии для репозитория лежат в `opencode/`:
- [opencode/skills/vpn/SKILL.md](../opencode/skills/vpn/SKILL.md)
- [opencode/skills/vpn/scripts/vpn_add.py](../opencode/skills/vpn/scripts/vpn_add.py)
- [opencode/commands/vpn.md](../opencode/commands/vpn.md)

В копии для репозитория адрес mihomo API задаётся переменной окружения `MIHOMO_API_URL`
(по умолчанию содержит плейсхолдер `<MIHOMO_VETH_CONTAINER_IP>`), чтобы не публиковать
внутренние адреса.

Опции скрипта: `--group <GROUP>`, `--exact`, `--dry-run`, `--no-restart`.

## Почему Chrome не сразу подхватывает сайт

RouterOS очищает свой кэш, но у Chrome и Windows свои кэши:

1. **Собственный DNS-кэш Chrome** — старый реальный IP может жить до истечения TTL.
2. **Secure DNS (DoH) в Chrome** (`chrome://settings/security`) — Chrome резолвит домены
   сам через Google/Cloudflare в обход RouterOS и AdGuard, поэтому fake-IP не приходит.
   Нужно выключить Secure DNS или выбрать «DNS текущего провайдера».
3. **Пул сокетов/keep-alive/QUIC** — открытая вкладка продолжает использовать старое соединение.
4. **Кэш Windows** — `ipconfig /flushdns` сам по себе Chrome не чистит.

После `/vpn`:

```powershell
ipconfig /flushdns
```

В Chrome:
- `chrome://net-internals/#dns` → **Clear host cache**
- `chrome://net-internals/#sockets` → **Flush socket pools**
- закрыть вкладки сайта / `chrome://restart`
- проверить `chrome://settings/security` (Secure DNS)

Проверка, что проблема не на роутере:

```powershell
Resolve-DnsName www.example.com -Server <ROUTER_LAN_IP>
# должен вернуть адрес из <FAKE_IP_RANGE>
```

## Удаление сайта

1. Убрать домен из значения `<GROUP>_SUFFIX` (или удалить ключ, если значение стало пустым).
2. Удалить/отключить DNS FWD-запись:

```routeros
/ip dns static remove [find where name="example.com" type=FWD forward-to="MihomoProxyRoS"]
```

3. Очистить кэш и перезапустить контейнер:

```routeros
/ip dns cache flush
/container/stop [find where comment="MihomoProxyRoS"]
:delay 5s
/container/start [find where comment="MihomoProxyRoS"]
```

## Другие типы целей

- **IP/подсеть**: добавляется в `<GROUP>_IPCIDR`; RouterOS должна пометить соединение через
  `/ip firewall address-list` (`MihomoProxyRoS`), панель генерирует такие команды.
- **DIRECT/REJECT**: правило `RULESxx` (или `<GROUP>` с `DIRECT`); для `DIRECT` DNS FWD не
  нужен, для `REJECT` — по логике панели домен также отправляется в mihomo.
