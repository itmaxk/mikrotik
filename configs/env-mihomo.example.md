# Санитизированный пример ENV контейнера mihomo-proxy-ros

Источник: `/container/envs` RouterOS, список `MihomoProxyRoS`.
Секреты и персональные данные заменены/исключены.

```text
GROUP=YouTube,Telegram,Discord,META,SuperCell,AI,Twitch,Apple
AI_AS=AS399358,AS60808
AI_GEOSITE=category-ai-!cn,openai,google-gemini,anthropic
AI_IPCIDR=216.73.216.0/22
AI_SUFFIX=<домены, добавленные через /vpn>
APPLE_GEOIP=https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo-lite/geoip/apple.mrs
APPLE_GEOSITE=apple
BYEDPI_CMD=<строка параметров ByeDPI из установщика>
DISCORD_GEOIP=discord
DISCORD_GEOSITE=discord
FAKE_IP_FILTER1=DOMAIN,www.youtube.com,real-ip
FAKE_IP_FILTER2=RULE-SET,META_ruleset,real-ip
FAKE_IP_RANGE=<FAKE_IP_RANGE>
FAKE_IP_TTL=10
LINK1=
LOG_LEVEL=error
META_AS=AS32934,AS54115,AS63293
META_GEOIP=facebook
META_GEOSITE=meta
META_IPCIDR=<CIDR-список из установленных списков>
NAMESERVER_POLICY=<DNS-политики для tmdb/meta из установщика>
RULES1=AND,((NETWORK,udp),(DST-PORT,443)),REJECT
RULE_SET2_BASE64=<сгенерированный rule-set META_ruleset; значение не включено>
SNIFFER_SKIP_DST_ADDRESS=<исключения сниффера из установщика>
SUB_LINK1=<REDACTED: персональная ссылка на подписку>
SUPERCELL_GEOSITE=supercell
TELEGRAM_AS=AS62041,AS59930,AS62014,AS211157,AS44907
TELEGRAM_GEOIP=telegram
TELEGRAM_GEOSITE=telegram
TELEGRAM_IPCIDR=<CIDR-список>
TWITCH_GEOSITE=twitch
YOUTUBE_GEOSITE=youtube
```

Команды управления (шаблон):

```routeros
/container/envs print detail where list="MihomoProxyRoS"
/container/envs add list="MihomoProxyRoS" key="<KEY>" value="<VALUE>"
/container/envs set [find list="MihomoProxyRoS" key="<KEY>"] value="<VALUE>"
```

Не коммитить реальные значения `SUB_LINK*`, `LINK*` и ключи прокси в публичный репозиторий.
