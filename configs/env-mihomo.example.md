# Санитизированный пример ENV контейнера mihomo-proxy-ros

Источник: `/container/envs` RouterOS, список `MihomoProxyRoS`.
Секреты и персональные данные заменены/исключены.

```text
GROUP=YouTube,Telegram,Discord,META,SuperCell,AI,Twitch,Apple,VPN
AI_AS=AS399358,AS60808
AI_DEFAULT_SELECTED=VPN
AI_GEOSITE=category-ai-!cn,openai,google-gemini,anthropic
AI_IPCIDR=216.73.216.0/22
AI_PROXIES=VPN
AI_SUFFIX=<домены, добавленные через /vpn>
APPLE_DEFAULT_SELECTED=VPN
APPLE_GEOIP=https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo-lite/geoip/apple.mrs
APPLE_GEOSITE=apple
APPLE_PROXIES=VPN
BYEDPI_CMD=<строка параметров ByeDPI из установщика>
DISCORD_DEFAULT_SELECTED=VPN
DISCORD_GEOIP=discord
DISCORD_GEOSITE=discord
DISCORD_PROXIES=VPN
FAKE_IP_FILTER1=DOMAIN,www.youtube.com,real-ip
FAKE_IP_FILTER2=RULE-SET,META_ruleset,real-ip
FAKE_IP_RANGE=<FAKE_IP_RANGE>
FAKE_IP_TTL=10
GLOBAL_DEFAULT_SELECTED=VPN
GLOBAL_PROXIES=VPN
LINK1=
LOG_LEVEL=error
META_AS=AS32934,AS54115,AS63293
META_DEFAULT_SELECTED=VPN
META_GEOIP=facebook
META_GEOSITE=meta
META_IPCIDR=<CIDR-список из установленных списков>
META_PROXIES=VPN
NAMESERVER_POLICY=<DNS-политики для tmdb/meta из установщика>
RULES1=AND,((NETWORK,udp),(DST-PORT,443)),REJECT
RULE_SET2_BASE64=<сгенерированный rule-set META_ruleset; значение не включено>
SNIFFER_SKIP_DST_ADDRESS=<исключения сниффера из установщика>
SUB_LINK1=<REDACTED: персональная ссылка на подписку>
SUB_LINK2=<REDACTED: вторая персональная ссылка на подписку>
SUB_LINK2_EXCLUDE_FILTER=<regex исключения служебных псевдо-узлов>
SUB_LINK2_HEADERS=<заголовки запроса подписки; значения не публикуются>
SUB_LINK2_OVERRIDE_EXPR=.name |= sub("[?]<метаданные>=.*$", "")
SUPERCELL_DEFAULT_SELECTED=VPN
SUPERCELL_GEOSITE=supercell
SUPERCELL_PROXIES=VPN
TELEGRAM_AS=AS62041,AS59930,AS62014,AS211157,AS44907
TELEGRAM_DEFAULT_SELECTED=VPN
TELEGRAM_GEOIP=telegram
TELEGRAM_GEOSITE=telegram
TELEGRAM_IPCIDR=<CIDR-список>
TELEGRAM_PROXIES=VPN
TWITCH_DEFAULT_SELECTED=VPN
TWITCH_GEOSITE=twitch
TWITCH_PROXIES=VPN
VPN_FILTER=^<узел-1>$`^<узел-2>$`.*
VPN_TYPE=fallback
VPN_USE=SUB_LINK1,SUB_LINK2
YOUTUBE_DEFAULT_SELECTED=BYEDPI
YOUTUBE_GEOSITE=youtube
YOUTUBE_PROXIES=VPN
YOUTUBE_USE=BYEDPI
```

`VPN_FILTER` содержит очередь узлов подписок: шаблоны разделены обратным апострофом,
порядок шаблонов = приоритет, последний catch-all добавляет остальные обычные узлы.
Реальные имена узлов в публичный пример не включены; формат и проверка описаны в
[docs/09-vpn-failover.md](../docs/09-vpn-failover.md).

`YouTube` по умолчанию использует `BYEDPI`, а группа `VPN` добавлена в его селектор
для ручного переключения при медленной работе `BYEDPI`. `BYEDPI` — это провайдер
(узел `BYEDPI`), поэтому он задаётся через `YOUTUBE_USE=BYEDPI`, а не через
`YOUTUBE_PROXIES`.

Команды управления (шаблон):

```routeros
/container/envs print detail where list="MihomoProxyRoS"
/container/envs add list="MihomoProxyRoS" key="<KEY>" value="<VALUE>"
/container/envs set [find list="MihomoProxyRoS" key="<KEY>"] value="<VALUE>"
```

Не коммитить реальные значения `SUB_LINK*`, `LINK*` и ключи прокси в публичный репозиторий.
