# Автоматический failover VPN по своей очереди (mihomo fallback)

Документ описывает настройку, при которой трафик сервисных групп mihomo идёт через
**первый доступный узел подписки в заданном вручную порядке**, а при отказе узла
автоматически переключается на следующий.

## Проблема

Установщик `mihomo-proxy-ros` по умолчанию создаёт группы из env `GROUP` как
`type: select` (`GROUP_TYPE=select`). Выбранный вручную узел хранится в `cache.db`
и не меняется, если узел перестал отвечать:

- группа продолжает указывать на недоступный узел;
- трафик соответствующего сервиса не работает до ручного переключения;
- названия узлов, содержащие слово «Авто» (например, `<узел с «Авто» в названии>`),
  — это **обычные узлы подписки**, а не автоматические группы mihomo. Такой узел тоже
  может быть недоступен, и сам он никуда не переключится.

## Решение

Создаётся отдельная группа `VPN` типа `fallback`, которая использует только
провайдер подписки:

```yaml
- name: VPN
  type: fallback
  use:
    - SUB_LINK1
  filter: ^<узел-1>$`^<узел-2>$`...`.*
```

`fallback` перебирает узлы группы **в порядке их следования** и выбирает первый,
который прошёл health-check. Это отличается от `url-test`, который выбирает
просто самый быстрый узел и не учитывает желаемый приоритет.

Порядок узлов задаётся env `VPN_FILTER`. В mihomo `filter` может содержать несколько
регулярных выражений, разделённых обратным апострофом (`` ` ``). Если шаблонов
несколько, узлы в группе сортируются **в порядке шаблонов**, а не в порядке подписки.
Последний шаблон `.*` добавляет все остальные узлы подписки как резерв.

```text
VPN_FILTER=^<узел-1>$`^<узел-2>$`^<узел-3>$`.*
```

Итоговый список группы:

1. `<узел-1>` — первый приоритет;
2. `<узел-2>` — если первый недоступен;
3. `<узел-3>` — если недоступны первые два;
4. все остальные узлы `SUB_LINK1` в порядке провайдера — последний резерв.

> Имена узлов подписки в публичную документацию не включены (см.
> [08-security-and-sanitization.md](08-security-and-sanitization.md)). В реальном
> `VPN_FILTER` вместо `<узел-N>` стоят шаблоны, соответствующие именам узлов из
> `/providers/proxies/SUB_LINK1`.

### Несколько подписок в одной очереди

`VPN` может использовать несколько провайдеров одновременно: `VPN_USE` содержит
их через запятую. В mihomo это работает как единая очередь:

- при нескольких `use` и нескольких regex-шаблонах `filter` список узлов
  сортируется **глобально по порядку шаблонов**, затем по порядку провайдеров в
  `VPN_USE` и по порядку узлов внутри провайдера;
- поэтому приоритетные узлы можно ставить первыми независимо от того, из какой
  они подписки;
- обычные узлы добавляются catch-all шаблоном, а узлы, которые должны остаться
  в самом конце, перечисляются отдельными шаблонами после него. Если catch-all
  стоит перед хвостовыми узлами, он не должен их захватывать — можно
  использовать negative lookahead (поддерживается regexp2), например
  `^(?!.*<слово-хвоста>).*$`.

Пример структуры для двух подписок:
`^<узел-новый-1>$`...`^<приоритет-1>$`...`^(?!.*<слово-хвоста>).*$`^<хвост-1>$`...
(разделитель шаблонов — обратный апостроф).

Проверять фактический порядок и имена нужно по живому ответу
`/proxies/VPN` и `/providers/proxies/<имя-провайдера>`: entrypoint добавляет
провайдера для каждого env `SUB_LINK<N>`.

### Заголовки, фильтр и очистка имён провайдера подписки

Для `SUB_LINK<N>` entrypoint поддерживает дополнительные env:

- `SUB_LINK<N>_HEADERS` — HTTP-заголовки запроса к подписке в формате
  `Header=Value#Header2=Value2` (например, `User-Agent` и дополнительные
  заголовки клиента). Значения не публикуются в документации и репозитории.
- `SUB_LINK<N>_EXCLUDE_FILTER` — regex (или несколько через обратный апостроф),
  исключающий псевдо-узлы из ответа провайдера, например служебные заголовки
  формата подписки.
- `SUB_LINK<N>_OVERRIDE_EXPR` — выражения `override-expr` mihomo для
  провайдера; строки разделяются `#`. Удобно для очистки имён, если формат
  подписки добавляет к имени метаданные после `?`. Пример общего вида:
  `.name |= sub("[?]<метаданные>=.*$", "")`. Без очистки такие имена не совпадут
  с якорными шаблонами `^...$` и выпадут из очереди (кроме catch-all).

### Почему не `<GROUP>_PROXIES=<имя-узла>`

В mihomo список `proxies:` у группы может ссылаться только на top-level proxy
(встроенные `DIRECT`/`REJECT`, прокси из секции `proxies`) или на другую группу.
Узлы proxy-provider (`SUB_LINK1`) в этот список не входят. Поэтому очередь узлов
подписки задаётся через `use: [SUB_LINK1]` + `filter`, а не через `proxies:`.

### Почему не `url-test`

- `url-test` игнорирует заданный порядок и всегда выбирает самый быстрый узел;
- `load-balance` распределяет соединения между узлами;
- `fallback` идёт строго по списку и переключается только при недоступности
  текущего узла — это и есть «своя очередь».

## ENV контейнера

Значения добавляются в `/container/envs`, список `MihomoProxyRoS`. Env читается
контейнером только при старте, поэтому после изменений нужен перезапуск.

| Ключ | Значение | Назначение |
|---|---|---|
| `GROUP` | `YouTube,Telegram,Discord,META,SuperCell,AI,Twitch,Apple,VPN` | добавляет группу `VPN` |
| `VPN_TYPE` | `fallback` | тип группы |
| `VPN_USE` | `SUB_LINK1,SUB_LINK2` | провайдеры подписки в единой очереди |
| `VPN_FILTER` | ``^<узел-1>$`^<узел-2>$`.*`` | очередь узлов (шаблоны через обратный апостроф) |
| `SUB_LINK2` | `<URL подписки>` | вторая подписка (провайдер `SUB_LINK2`) |
| `SUB_LINK2_HEADERS` | `User-Agent=<UA>#<Header>=<Value>` | заголовки запроса к подписке |
| `SUB_LINK2_EXCLUDE_FILTER` | `<regex>` | исключить служебные псевдо-узлы ответа |
| `SUB_LINK2_OVERRIDE_EXPR` | `.name |= sub("[?]<метаданные>=.*$", "")` | очистка имён провайдера |
| `AI_PROXIES` | `VPN` | `VPN` первым вариантом в группе `AI` |
| `AI_DEFAULT_SELECTED` | `VPN` | выбор по умолчанию, если в `cache.db` ещё нет выбора |
| `TELEGRAM_PROXIES` / `TELEGRAM_DEFAULT_SELECTED` | `VPN` | то же для Telegram |
| `DISCORD_PROXIES` / `DISCORD_DEFAULT_SELECTED` | `VPN` | то же для Discord |
| `META_PROXIES` / `META_DEFAULT_SELECTED` | `VPN` | то же для META |
| `SUPERCELL_PROXIES` / `SUPERCELL_DEFAULT_SELECTED` | `VPN` | то же для SuperCell |
| `TWITCH_PROXIES` / `TWITCH_DEFAULT_SELECTED` | `VPN` | то же для Twitch |
| `APPLE_PROXIES` / `APPLE_DEFAULT_SELECTED` | `VPN` | то же для Apple |
| `GLOBAL_PROXIES` / `GLOBAL_DEFAULT_SELECTED` | `VPN` | то же для `GLOBAL` |
| `YOUTUBE_PROXIES` | `VPN` | добавить группу `VPN` вариантом в `YouTube` |
| `YOUTUBE_USE` | `BYEDPI` | оставить в `YouTube` только провайдер `BYEDPI` |
| `YOUTUBE_DEFAULT_SELECTED` | `BYEDPI` | выбор по умолчанию для `YouTube` |

`YouTube` остаётся на `BYEDPI` (обход DPI без VPN), но в его списке вариантов
есть группа `VPN`: при медленной работе `BYEDPI` можно вручную переключить
`YouTube` на `VPN` и вернуться обратно.

> `BYEDPI` — это узел провайдера (`BYEDPI`), а не top-level proxy. Поэтому он
> задаётся через `<GROUP>_USE=BYEDPI`, а не через `<GROUP>_PROXIES=BYEDPI`.
> Ссылка на несуществующий top-level proxy в `proxies:` приводит к ошибке
> конфигурации mihomo и контейнер не запускается.

### Важно про формат `VPN_FILTER`

Entrypoint выводит значение в YAML как plain scalar:

```yaml
filter: ^<узел-1>$`^<узел-2>$`.*
```

Поэтому в шаблонах:

- нельзя использовать обратный апостроф внутри шаблона — он разделяет шаблоны;
- нельзя допускать последовательность ` #` (пробел + решётка) — в YAML это начало
  комментария; для символа `#` используйте класс `[#]`;
- нельзя допускать `: ` (двоеточие + пробел);
- значение не должно начинаться с индикаторов YAML: `-`, `?`, `:`, `,`, `[`, `]`, `{`, `}`, `#`, `&`, `*`, `!`, `|`, `>`, `'`, `"`, `%`, `@`, обратный апостроф;
- обратные слэши лучше не использовать: в shell-функциях entrypoint они могут
  интерпретироваться. Вместо `\(`, `\)`, `\|` используйте классы `[(]`, `[)]`, `[|]`.

Примеры экранирования:

- `#` → `[#]`
- вертикальная черта `|` → `[|]`
- `(` / `)` → `[(]` / `[)]`
- `.` → `[.]`
- `+` → `[+]`

Шаблон лучше делать якорным (`^...$`) и проверять, что он соответствует ровно
одному узлу подписки. Иначе один шаблон может захватить несколько похожих узлов.

### Unicode и RouterOS CLI

Имена узлов содержат эмодзи и кириллицу. При передаче значения через SSH/терминал
RouterOS в некоторых случаях не-ASCII символы могут искажаться. Надёжнее обновлять
такие env через RouterOS REST API (`PATCH /rest/container/envs/<id>` с JSON в UTF-8)
или через веб-панель mihomo. Перед изменением `GROUP` и `VPN_FILTER` сохраните
текущие значения:

```routeros
/container/envs print detail where list="MihomoProxyRoS"
```

## Применение

1. Добавить `VPN` в `GROUP` (если группы ещё нет):

```routeros
/container/envs set [find list="MihomoProxyRoS" key="GROUP"] \
  value="YouTube,Telegram,Discord,META,SuperCell,AI,Twitch,Apple,VPN"
```

2. Создать переменные группы `VPN`:

```routeros
/container/envs add list="MihomoProxyRoS" key="VPN_TYPE" value="fallback"
/container/envs add list="MihomoProxyRoS" key="VPN_USE" value="SUB_LINK1"
/container/envs add list="MihomoProxyRoS" key="VPN_FILTER" value="^<узел-1>$`^<узел-2>$`.*"
```

Если ключ уже существует, использовать `set` вместо `add`.

3. Для каждой сервисной группы и `GLOBAL` добавить `VPN` первым вариантом:

```routeros
/container/envs add list="MihomoProxyRoS" key="AI_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="AI_DEFAULT_SELECTED" value="VPN"

/container/envs add list="MihomoProxyRoS" key="TELEGRAM_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="TELEGRAM_DEFAULT_SELECTED" value="VPN"

/container/envs add list="MihomoProxyRoS" key="DISCORD_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="DISCORD_DEFAULT_SELECTED" value="VPN"

/container/envs add list="MihomoProxyRoS" key="META_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="META_DEFAULT_SELECTED" value="VPN"

/container/envs add list="MihomoProxyRoS" key="SUPERCELL_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="SUPERCELL_DEFAULT_SELECTED" value="VPN"

/container/envs add list="MihomoProxyRoS" key="TWITCH_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="TWITCH_DEFAULT_SELECTED" value="VPN"

/container/envs add list="MihomoProxyRoS" key="APPLE_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="APPLE_DEFAULT_SELECTED" value="VPN"

/container/envs add list="MihomoProxyRoS" key="GLOBAL_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="GLOBAL_DEFAULT_SELECTED" value="VPN"

# YouTube: BYEDPI по умолчанию, VPN как ручной резерв
/container/envs add list="MihomoProxyRoS" key="YOUTUBE_PROXIES" value="VPN"
/container/envs add list="MihomoProxyRoS" key="YOUTUBE_USE" value="BYEDPI"
/container/envs add list="MihomoProxyRoS" key="YOUTUBE_DEFAULT_SELECTED" value="BYEDPI"
```

4. Перезапустить контейнер:

```routeros
/container/stop [find where comment="MihomoProxyRoS"]
:delay 5s
/container/start [find where comment="MihomoProxyRoS"]
```

5. Переключить группы на `VPN`. `DEFAULT_SELECTED` действует только при отсутствии
сохранённого выбора, а в `cache.db` уже может быть старый узел. Поэтому выбор
нужно явно обновить через API mihomo (или кликнуть `VPN` в WebUI):

```powershell
$groups = "AI","Telegram","Discord","META","SuperCell","Twitch","Apple","GLOBAL"
foreach ($g in $groups) {
  curl.exe -s -o NUL -w "$g HTTP %{http_code}`n" -X PUT `
    "http://<MIHOMO_VETH_CONTAINER_IP>:9090/proxies/$g" `
    -H "Content-Type: application/json" -d '{"name":"VPN"}'
}
```

Ожидаемый ответ — `HTTP 204`. Выбор сохраняется в `cache.db` и переживает
перезапуск контейнера.

## Проверка

```powershell
# группа VPN: type=Fallback, all = все узлы подписки, now = первый живой узел
curl.exe -s http://<MIHOMO_VETH_CONTAINER_IP>:9090/proxies/VPN

# выбранные группы: now должен быть "VPN"
curl.exe -s http://<MIHOMO_VETH_CONTAINER_IP>:9090/proxies
```

Что проверить в ответе `/proxies/VPN`:

- `"type": "Fallback"`;
- `"all"` начинается с узлов в заданном порядке, затем идут остальные узлы;
- `"now"` равен первому **живому** узлу очереди;
- `"fixed"` пустой, если узел не закреплён вручную.

В `/proxies` у групп `AI`, `Telegram`, `Discord`, `META`, `SuperCell`, `Twitch`,
`Apple`, `GLOBAL` поле `now` должно быть `VPN`. У `YouTube` поле `now` должно
быть `BYEDPI`, а `all` — содержать `BYEDPI` и `VPN`. Количество правил в
`/rules` не меняется: группа `VPN` не создаёт собственных правил, а только
используется как цель существующих групп.

Проверка списка узлов подписки и их доступности:

```powershell
curl.exe -s http://<MIHOMO_VETH_CONTAINER_IP>:9090/providers/proxies/SUB_LINK1
```

## Изменение очереди

1. Отредактировать `VPN_FILTER`: порядок шаблонов = порядок приоритета.
2. Если хвостовые узлы не нужны, оставить в конце `.*`, чтобы резервом были все
   остальные узлы. Если часть узлов должна идти в самом конце, перед ними
   поставить catch-all с negative lookahead, а их шаблоны — после него.
3. Перезапустить контейнер и проверить `/proxies/VPN` (порядок `all`, `now`).

Если узел исчез из подписки, его шаблон просто перестанет совпадать; очередь
продолжится со следующего шаблона, а `.*` подхватит остальные узлы.

Если нужно временно закрепить конкретный узел внутри `VPN`, можно выбрать его
через API:

```powershell
curl.exe -X PUT http://<MIHOMO_VETH_CONTAINER_IP>:9090/proxies/VPN `
  -H "Content-Type: application/json" -d '{"name":"<узел-1>"}'
```

В fallback-группе это выставляет `fixed`. Пока узел жив, используется он; если
узел перестал отвечать, `fixed` сбрасывается и автоматический выбор по очереди
возобновляется.

## Откат

1. Удалить env `VPN_TYPE`, `VPN_USE`, `VPN_FILTER`.
2. Удалить `<GROUP>_PROXIES` и `<GROUP>_DEFAULT_SELECTED` для групп, которым
   добавлялся `VPN`.
3. Убрать `VPN` из `GROUP`.
4. Перезапустить контейнер.

Если группы остались с сохранённым выбором `VPN` в `cache.db`, после удаления
группы `VPN` селектор выберет первый доступный вариант из своего списка. При
необходимости снова выбрать нужный узел через WebUI или API.

## Ограничения и замечания

- Health-check провайдера выполняется по `HEALTHCHECK_URL` (по умолчанию
  `https://www.gstatic.com/generate_204`) с интервалом `HEALTHCHECK_INTERVAL`
  (по умолчанию 120 секунд). При ошибках подключения mihomo запускает
  дополнительную проверку: при `connection refused` сразу, при остальных ошибках —
  после нескольких неудачных попыток. Поэтому переключение не всегда мгновенное.
- Если недоступны **все** узлы провайдеров из `VPN_USE`, fallback не сможет
  выбрать живой узел; автоматического перехода на `DIRECT` в этой схеме нет.
- `YouTube` по умолчанию использует `BYEDPI` (обход DPI без VPN), но группа
  `YouTube` — `Selector` с вариантами `VPN` и `BYEDPI`. При медленной работе
  `BYEDPI` переключите `YouTube` на `VPN` вручную (WebUI или API):

```powershell
# переключить YouTube на VPN
curl.exe -s -o NUL -w "HTTP %{http_code}`n" -X PUT `
  "http://<MIHOMO_VETH_CONTAINER_IP>:9090/proxies/YouTube" `
  -H "Content-Type: application/json" -d '{"name":"VPN"}'

# вернуть YouTube на BYEDPI
curl.exe -s -o NUL -w "HTTP %{http_code}`n" -X PUT `
  "http://<MIHOMO_VETH_CONTAINER_IP>:9090/proxies/YouTube" `
  -H "Content-Type: application/json" -d '{"name":"BYEDPI"}'
```

  Автоматического переключения по скорости между `BYEDPI` и `VPN` нет:
  `BYEDPI` локальный и отвечает на health-check, даже когда YouTube через него
  работает медленно, поэтому выбор остаётся ручным.
- Группы остаются `Selector`: можно вручную выбрать конкретный узел вместо `VPN`,
  но тогда автоматический failover для этой группы работать не будет, пока снова
  не выбран `VPN`.
- Env-переменные — единственный источник конфигурации: `config.yaml` собирается
  entrypoint'ом при старте и вручную на USB не сохраняется. Правки env без
  перезапуска контейнера не применяются.
